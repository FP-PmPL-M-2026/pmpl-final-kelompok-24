"""Kalkulasi nilai: fungsi murni tanpa SQL / I/O, biar gampang diuji terpisah.

Definisi (bobot dalam persen, lihat docs/04_design.md bagian 4):
- bobot item komponen c = c.weight / c.count
- earned    = poin terkumpul (dari 100) = sum(score * bobot_item / 100)
- remaining = bobot item yang belum tercatat, sebagai fraksi dari 100 (0..1)
- needed    = (target - earned) / remaining -> rata-rata (%) yang harus diraih
  di seluruh penilaian sisa agar tepat mencapai target; None bila tidak ada
  penilaian tersisa.
"""
import statistics
from statistics import NormalDist
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .db import ComponentModel, ScoreModel

SPREAD_MIN = 8.0  # spread minimum: nilai seragam tidak boleh bikin overconfident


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
    """Klasifikasi kondisi target sesuai tabel design. needed None = belum ada data.

    Catatan: kasus remaining 0 dengan earned < target adalah edge yang akan
    dibedakan di lapisan progress (bagian kedua calc).
    """
    if needed_pct is None:
        return "not enough data"
    if needed_pct <= 0:
        return "already secured"
    if needed_pct > 100:
        return "not reachable"
    
    return "in progress"
