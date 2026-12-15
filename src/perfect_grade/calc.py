import statistics
from dataclasses import dataclass
from statistics import NormalDist
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .db import ComponentModel, ScoreModel

# Configurasi untuk mencegah prediksi overconfidence di sample yg terlalu kecil
SPREAD_MIN = 8.0

# Configurasi minimal jumlah skor tercatat sebelum prediksi chance dianggap layak
MIN_SAMPLES = 3

def item_weight(comp: "ComponentModel") -> float:
    """Bobot satu item komponen (persen nilai akhir yang worth satu item)."""
    return comp.weight / comp.count


def earned(comps: list["ComponentModel"], scores: list["ScoreModel"]) -> float:
    """Poin terkumpul (dari 100) dari seluruh nilai tercatat."""
    weights = {c.id: item_weight(c) for c in comps}
    return sum(
        s.score * weights[s.component_id] / 100
        for s in scores if s.component_id in weights
    )


def remaining(comps: list["ComponentModel"], scores: list["ScoreModel"]) -> float:
    """Bobot item yang belum tercatat, sebagai fraksi dari 100 (0..1)."""
    recorded: dict[int, int] = {}
    for s in scores:
        recorded[s.component_id] = recorded.get(s.component_id, 0) + 1
    
    return sum(
        max(0, c.count - recorded.get(c.id, 0)) * item_weight(c)
        for c in comps
    ) / 100


def needed(target: float, earned_pts: float, remaining_frac: float) -> float | None:
    """Rata-rata (%) yang harus diraih di sisa penilaian agar tepat mencapai target.

    None berarti tidak ada penilaian tersisa (remaining 0).
    """
    if remaining_frac <= 0:
        return None
    
    return (target - earned_pts) / remaining_frac


def mean(scores: list["ScoreModel"]) -> float | None:
    """Rata-rata nilai tercatat; None kalau belum ada data."""
    if not scores:
        return None
    
    return sum(s.score for s in scores) / len(scores)


def spread(scores: list["ScoreModel"]) -> float:
    """Sebaran nilai: stdev sampel, minimal SPREAD_MIN."""
    if len(scores) < 2:
        return SPREAD_MIN
    
    return max(statistics.stdev(s.score for s in scores), SPREAD_MIN)


def chance(needed_pct: float, mean_pct: float, spread_pct: float) -> float:
    """Peluang target tercapai menurut model normal, di-clamp ke 0..1.

    needed <= 0 -> target sudah aman (1.0); needed > 100 -> mustahil (0.0),
    karena nilai maksimum tiap penilaian adalah 100.
    """
    if needed_pct <= 0:
        return 1.0
    if needed_pct > 100:
        return 0.0
    
    cdf = NormalDist(mu=mean_pct, sigma=spread_pct).cdf(needed_pct)
    return min(1.0, max(0.0, 1.0 - cdf))


def projected(earned_pts: float, remaining_frac: float, mean_pct: float) -> float:
    """Nilai akhir perkiraan: poin terkumpul + sisa diraih sesuai rata-rata."""
    return earned_pts + remaining_frac * mean_pct


def status(needed_pct: float | None) -> str:
    """Klasifikasi kondisi target sesuai tabel design; needed None = belum ada data.

    Kasus remaining 0 dibedakan sendiri oleh progress().
    """
    if needed_pct is None:
        return "not enough data"
    if needed_pct <= 0:
        return "already secured"
    if needed_pct > 100:
        return "not reachable"
    
    return "in progress"

@dataclass
class ComponentProgress:
    """Ringkasan satu komponen untuk breakdown progress."""

    name: str
    kind: str
    weight: int
    count: int
    recorded: int
    earned: float


@dataclass
class ProgressResult:
    """Seluruh metrik progress satu course; konsumen: command progress."""

    target: float
    earned: float
    remaining: float
    needed: float | None
    mean: float | None
    spread: float | None
    chance: float | None
    projected: float | None
    status: str
    components: list[ComponentProgress]


def component_recorded(comp: "ComponentModel", scores: list["ScoreModel"]) -> int:
    """Jumlah item komponen yang sudah tercatat."""
    return sum(1 for s in scores if s.component_id == comp.id)


def component_earned(comp: "ComponentModel", scores: list["ScoreModel"]) -> float:
    """Poin terkumpul dari satu komponen (dari 100)."""
    return sum(
        s.score * item_weight(comp) / 100
        for s in scores if s.component_id == comp.id
    )


def attendance_summary(comp: "ComponentModel", scores: list["ScoreModel"]) -> tuple[int, int] | None:
    """(hadir, absen) untuk komponen presensi; None untuk komponen biasa."""
    if comp.kind != "attendance":
        return None

    hadir = sum(1 for s in scores if s.component_id == comp.id and s.score > 0)
    absen = sum(1 for s in scores if s.component_id == comp.id and s.score == 0)

    return hadir, absen


def breakdown(comps: list["ComponentModel"], scores: list["ScoreModel"]) -> list[ComponentProgress]:
    """Ringkasan per komponen: jumlah tercatat dan poin terkumpul nya."""
    return [
        ComponentProgress(
            name=c.name, kind=c.kind, weight=c.weight, count=c.count,
            recorded=component_recorded(c, scores),
            earned=component_earned(c, scores),
        )
        for c in comps
    ]


def progress(comps: list["ComponentModel"], scores: list["ScoreModel"], target: float) -> ProgressResult:
    """Gabungkan seluruh metrik progress satu course (FR-14..17).

    Urutan keputusan status:
    - belum ada nilai             -> not enough data
    - semua item tercatat         -> already secured / not reachable (fakta,
                                     tidak terpengaruh MIN_SAMPLES)
    - needed <= 0 / needed > 100  -> already secured / not reachable (fakta)
    - skor tercatat < MIN_SAMPLES -> thin (zona probabilistik dengan data
                                     terlalu tipis; metrik tetap dihitung,
                                     UI yang menahan tampilan prediksi nya)
    - selain itu                  -> in progress + chance
    """
    earned_pts = earned(comps, scores)
    remaining_frac = remaining(comps, scores)
    needed_val = needed(target, earned_pts, remaining_frac)
    mean_val = mean(scores)
    spread_val = spread(scores) if mean_val is not None else None
    parts = breakdown(comps, scores)
    recorded_total = sum(c.recorded for c in parts)

    if mean_val is None:
        state, chance_val = "not enough data", None
    elif needed_val is None:
        state = "already secured" if earned_pts >= target else "not reachable"
        chance_val = 1.0 if state == "already secured" else 0.0
    elif needed_val <= 0:
        state, chance_val = "already secured", 1.0
    elif needed_val > 100:
        state, chance_val = "not reachable", 0.0
    elif recorded_total < MIN_SAMPLES:
        state, chance_val = "thin", chance(needed_val, mean_val, spread(scores))
    else:
        state = status(needed_val)
        chance_val = chance(needed_val, mean_val, spread(scores))

    return ProgressResult(
        target=target,
        earned=earned_pts,
        remaining=remaining_frac,
        needed=needed_val,
        mean=mean_val,
        spread=spread_val,
        chance=chance_val,
        projected=projected(earned_pts, remaining_frac, mean_val) if mean_val is not None else None,
        status=state,
        components=parts,
    )
