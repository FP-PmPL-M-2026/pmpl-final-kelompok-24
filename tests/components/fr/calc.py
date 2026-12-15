"""Unit tests calc.py

Angka mengikuti contoh docs/04_design.md bagian 4:
earned 48, remaining 40%, target 75 -> needed 67.5;
mean 72, spread 10, needed 67.5 -> chance ~67%.
"""
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from perfect_grade import calc
from perfect_grade.db import ComponentModel, ScoreModel


def comp(cid, name, weight, count, kind="score"):
    return ComponentModel(id=cid, course_code="X", name=name, weight=weight, count=count, kind=kind)


def score(cid, value, title="s"):
    return ScoreModel(id=0, component_id=cid, title=title, score=value, is_estimate=False)


# contoh design: C1 60% x2 (item 30) tercatat 80,80 -> earned 48; C2 40% x2 kosong -> remaining 0.40
def design_comps():
    return [comp(1, "C1", 60, 2), comp(2, "C2", 40, 2)]


def design_scores():
    return [score(1, 80, "a"), score(1, 80, "b")]


def test_item_weight():
    assert calc.item_weight(comp(1, "A", 60, 2)) == 30.0


def test_earned_matches_design_example():
    assert calc.earned(design_comps(), design_scores()) == 48.0


def test_earned_ignores_unknown_component():
    assert calc.earned(design_comps(), design_scores() + [score(99, 100)]) == 48.0


def test_remaining_matches_design_example():
    assert calc.remaining(design_comps(), design_scores()) == 0.40


def test_needed_design_example():
    assert calc.needed(75, 48, 0.40) == 67.5
    assert calc.needed(75, 48, 0) is None  # tidak ada penilaian tersisa


def test_mean_and_spread_floor():
    assert calc.mean(design_scores()) == 80.0
    assert calc.spread(design_scores()) == calc.SPREAD_MIN  # nilai identik -> stdev 0
    two = [score(1, 70), score(1, 90)]
    assert abs(calc.spread(two) - 14.1421) < 0.001  # stdev sampel 2 titik
    assert calc.spread([score(1, 70)]) == calc.SPREAD_MIN  # < 2 data


def test_chance_design_example_and_edges():
    assert abs(calc.chance(67.5, 72, 10) - 0.6736) < 0.005  # ~67% sesuai design
    assert calc.chance(0, 72, 10) == 1.0    # needed <= 0 -> aman
    assert calc.chance(-5, 72, 10) == 1.0
    assert calc.chance(101, 72, 10) == 0.0  # mustahil


def test_projected():
    assert calc.projected(48, 0.40, 80) == 80.0


def test_status_basic():
    assert calc.status(None) == "not enough data"
    assert calc.status(-1) == "already secured"
    assert calc.status(101) == "not reachable"
    assert calc.status(67.5) == "in progress"


def test_progress_in_progress():
    scores = design_scores() + [score(2, 70)]  # 3 data: lolos MIN_SAMPLES
    p = calc.progress(design_comps(), scores, 75)
    assert p.status == "in progress"
    assert p.earned == 62.0 and p.remaining == 0.20
    assert p.needed == 65.0
    assert abs(p.chance - 0.9276) < 0.005  # mean 76.67, spread 8 (floor)
    assert abs(p.projected - 77.3333) < 0.001  # earned + remaining * mean
    assert [c.name for c in p.components] == ["C1", "C2"]
    assert (p.components[0].recorded, p.components[0].earned) == (2, 48.0)
    assert p.components[1].recorded == 1


def test_progress_thin_withholds_confidence():
    # 2 data: metrik tetap dihitung, tapi statusnya thin (UI yang menahan prediksi)
    p = calc.progress(design_comps(), design_scores(), 75)
    assert p.status == "thin"
    assert p.needed == 67.5
    assert abs(p.chance - 0.9409) < 0.005  # mean 80, spread 8 (floor)


def test_progress_certainty_beats_thin():
    # kasus sudah-pasti tetap diputuskan walau datanya tipis
    secured = calc.progress(design_comps(), design_scores() + [score(2, 200 // 2)], 40)
    assert secured.status == "already secured"  # earned 63 >= 40, needed <= 0
    
    impossible = [score(1, 0), score(1, 0)]  # earned 0, sisa 40% -> needed 100+
    p = calc.progress([comp(1, "A", 60, 2), comp(2, "B", 40, 2)], impossible, 50)
    assert p.status == "not reachable"


def test_progress_not_enough_data():
    p = calc.progress(design_comps(), [], 75)
    assert p.status == "not enough data"
    assert p.chance is None and p.projected is None and p.mean is None


def test_progress_all_recorded_edges():
    below = design_scores() + [score(2, 10), score(2, 10)]   # earned 52 < 75
    p = calc.progress(design_comps(), below, 75)
    assert p.status == "not reachable" and p.chance == 0.0

    above = design_scores() + [score(2, 90), score(2, 100)]  # earned 86 >= 75
    p = calc.progress(design_comps(), above, 75)
    assert p.status == "already secured" and p.chance == 1.0


def test_attendance_summary():
    pres = comp(3, "Presensi", 5, 16, kind="attendance")
    scores = [score(3, 100, f"P{i}") for i in range(1, 15)] + [score(3, 0, "P15"), score(3, 0, "P16")]
    assert calc.attendance_summary(pres, scores) == (14, 2)
    assert calc.attendance_summary(comp(4, "Tugas", 40, 4), scores) is None
