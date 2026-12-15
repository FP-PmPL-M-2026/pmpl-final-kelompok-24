"""FR tests untuk progress: FR-14..17 lewat command root `progress`.

Display command (read-only): angka dari calc.progress(), tidak ada mutasi db.
"""
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from perfect_grade import db

from components.fr._harness import expect_error, expect_ok, session

run, conn = session("fr_progress")
db.add_course(conn, "SC101", "Score Course", 80)
db.set_components(conn, "SC101", [
    {"name": "Tugas", "weight": 40, "count": 4},
    {"name": "Quiz", "weight": 30, "count": 2},
    {"name": "Presensi", "weight": 10, "count": 16, "kind": "attendance"},
    {"name": "EAS", "weight": 20, "count": 1},
])
db.add_score(conn, "SC101", "Tugas", {"title": "T1", "score": 90})
db.add_score(conn, "SC101", "Tugas", {"title": "T2", "score": 80})
db.add_score(conn, "SC101", "Tugas", {"title": "T3", "score": 70})
db.add_score(conn, "SC101", "Quiz", {"title": "Q1", "score": 85})
for i in range(14):
    db.add_score(conn, "SC101", "Presensi", {"title": f"P{i + 1}", "score": 100})
for i in range(2):
    db.add_score(conn, "SC101", "Presensi", {"title": f"P{15 + i}", "score": 0})

# course tipis: 2 nilai -> prediksi ditahan (thin)
db.add_course(conn, "ST", "Starter", 85)
db.set_components(conn, "ST", [
    {"name": "Tugas", "weight": 40, "count": 4},
    {"name": "EAS", "weight": 60, "count": 1},
])
db.add_score(conn, "ST", "Tugas", {"title": "T1", "score": 90})
db.add_score(conn, "ST", "Tugas", {"title": "T2", "score": 95})

# course terkunci: satu-satunya item tercatat di bawah target
db.add_course(conn, "SL", "Locked", 80)
db.set_components(conn, "SL", [{"name": "Semua", "weight": 100, "count": 1}])
db.add_score(conn, "SL", "Semua", {"title": "Final", "score": 10})

# course kosong: ada komponen, belum ada nilai
db.add_course(conn, "SE2", "Empty Course", 90)
db.set_components(conn, "SE2", [
    {"name": "Tugas", "weight": 40, "count": 4},
    {"name": "EAS", "weight": 60, "count": 1},
])


def test_progress_overview_lists_all_courses():
    r = run("progress")
    expect_ok(r, "Progress mu sejauh ini")
    assert "Score Course" in r.output and "Starter" in r.output
    assert "█" in r.output and "░" in r.output  # bar terrender


def test_progress_overall_bullet_present():
    expect_ok(run("progress"), "●")


def test_progress_detail_shows_core_metrics():
    r = run("progress", "SC101")
    expect_ok(r, "Progress (SC101) Score Course")
    assert "Terkumpul" in r.output and "Sisa Target" in r.output
    assert "Perkiraan" in r.output and "Breakdown" in r.output


def test_progress_detail_withholds_prediction_when_thin():
    r = run("progress", "ST")
    expect_ok(r, "data belum cukup")
    assert "Perkiraan" not in r.output  # prediksi ditahan selagi thin


def test_progress_locked_dead_shows_infinity():
    expect_ok(run("progress", "SL"), "± ∞ rata-rata penilaian")


def test_progress_attendance_summary():
    expect_ok(run("progress", "SC101"), "14/16 hadir (2 absen)")


def test_progress_empty_course():
    expect_ok(run("progress", "SE2"), "(belum ada data)")


def test_progress_unknown_course_rejected():
    expect_error(run("progress", "GONE"), "tidak ditemukan")


def test_progress_db_level_course_scores():
    scores = db.get_course_scores(conn, "SC101")
    assert len(scores) == 20
    assert all(isinstance(s, db.ScoreModel) for s in scores)
    assert db.get_course_scores(conn, "GONE") == []
