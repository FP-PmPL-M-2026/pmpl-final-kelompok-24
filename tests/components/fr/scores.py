"""FR tests untuk score/nilai: FR-09, FR-10, FR-11, FR-12 (+ tabel error design).

Dua lapis, pola sama dengan tests/components:
- db level  -> aturan validasi (0-100, duplikat judul, slot penuh, presensi 0/100)
- CLI level -> black box lewat CliRunner; command root `add/update/remove/scores`.
"""
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from perfect_grade import db

from components.fr._harness import (
    cleanup, expect_app_error, expect_error, expect_ok, expect_usage_error,
    fresh_db, make_run, session, stub_combobox, stub_confirm, stub_text,
)

run, conn = session("fr_scores")
db.add_course(conn, "SC101", "Score Course", 80)
db.set_components(conn, "SC101", [
    {"name": "Tugas", "weight": 25, "count": 4},
    {"name": "Quiz", "weight": 20, "count": 2},
    {"name": "ETS", "weight": 20, "count": 1},
    {"name": "Presensi", "weight": 5, "count": 16, "kind": "attendance"},
    {"name": "EAS", "weight": 10, "count": 1},
    {"name": "Lab", "weight": 20, "count": 20},  # slot lebar untuk test update/remove
])


def tugas() -> db.ComponentModel:
    return db.get_single_component(conn, "SC101", "Tugas")



def test_fr09_add_score_returns_model():
    added = db.add_score(conn, "SC101", "Tugas", {"title": "Tugas 1", "score": 85})
    assert isinstance(added, db.ScoreModel)
    assert (added.title, added.score, added.is_estimate) == ("Tugas 1", 85.0, False)
    assert added.component_id == tugas().id


def test_fr09_score_bounds_rejected():
    expect_app_error(db.add_score, conn, "SC101", "Tugas",
                     {"title": "X", "score": -1}, text="antara 0 dan 100")
    expect_app_error(db.add_score, conn, "SC101", "Tugas",
                     {"title": "X", "score": 100.5}, text="antara 0 dan 100")
    expect_app_error(db.add_score, conn, "SC101", "Tugas",
                     {"title": "X", "score": "abc"}, text="harus angka")

def test_fr09_title_required():
    expect_app_error(db.add_score, conn, "SC101", "Tugas",
                     {"title": "   ", "score": 80}, text="tidak boleh kosong")

def test_fr09_unknown_component_rejected():
    expect_app_error(db.add_score, conn, "SC101", "NOPE",
                     {"title": "X", "score": 80}, text="tidak ada di")

def test_fr09_unknown_course_rejected():
    expect_app_error(db.add_score, conn, "GONE", "Tugas",
                     {"title": "X", "score": 80}, text="belum terdaftar")

def test_fr10_estimate_flag_saved():
    added = db.add_score(conn, "SC101", "Tugas",
                         {"title": "Tugas 2", "score": 70, "is_estimate": True})
    assert added.is_estimate is True

def test_fr09_duplicate_title_suggests_update():
    expect_app_error(db.add_score, conn, "SC101", "Tugas",
                     {"title": "Tugas 1", "score": 90}, text="sudah tercatat")
    expect_app_error(db.add_score, conn, "SC101", "Tugas",
                     {"title": "Tugas 1", "score": 90}, text="update ")

def test_fr11_full_component_rejected():
    db.add_score(conn, "SC101", "Quiz", {"title": "Q1", "score": 80})
    db.add_score(conn, "SC101", "Quiz", {"title": "Q2", "score": 80})
    expect_app_error(db.add_score, conn, "SC101", "Quiz",
                     {"title": "Q3", "score": 80}, text="penuh")
    # pesan menyarankan cara nambah slot, sesuai tabel error design
    expect_app_error(db.add_score, conn, "SC101", "Quiz",
                     {"title": "Q3", "score": 80}, text="components update")

def test_fr11_attendance_only_accepts_0_or_100():
    expect_app_error(db.add_score, conn, "SC101", "Presensi",
                     {"title": "P1", "score": 50}, text="100 (hadir) atau 0 (absen)")
    db.add_score(conn, "SC101", "Presensi", {"title": "P1", "score": 100})
    db.add_score(conn, "SC101", "Presensi", {"title": "P2", "score": 0})
    pres = db.get_single_component(conn, "SC101", "Presensi")
    assert [s.score for s in db.get_scores(conn, pres.id)] == [100.0, 0.0]

def test_fr12_update_score_fields():
    added = db.add_score(conn, "SC101", "ETS", {"title": "ETS", "score": 60})
    u = db.update_score(conn, added.id, score=75, title="ETS revisi", is_estimate=True)
    assert (u.title, u.score, u.is_estimate) == ("ETS revisi", 75.0, True)

def test_fr12_update_requires_a_change():
    added = db.add_score(conn, "SC101", "EAS", {"title": "EAS", "score": 70})
    expect_app_error(db.update_score, conn, added.id, text="Tidak ada yang diupdate")

def test_fr12_update_unknown_id_rejected():
    expect_app_error(db.update_score, conn, 99999, score=80, text="tidak ditemukan")

def test_fr12_update_duplicate_title_rejected():
    db.add_score(conn, "SC101", "Lab", {"title": "Lab A", "score": 70})
    added = db.add_score(conn, "SC101", "Lab", {"title": "Lab B", "score": 70})
    expect_app_error(db.update_score, conn, added.id, title="Lab A", text="sudah dipakai")
    # judul sama dengan diri sendiri bukan duplikat
    assert db.update_score(conn, added.id, title="Lab B").title == "Lab B"

def test_fr12_update_empty_title_rejected():
    added = db.add_score(conn, "SC101", "Lab", {"title": "Lab C", "score": 70})
    expect_app_error(db.update_score, conn, added.id, title="  ", text="tidak boleh kosong")

def test_fr12_update_attendance_score_still_0_or_100():
    added = db.add_score(conn, "SC101", "Presensi", {"title": "P3", "score": 100})
    expect_app_error(db.update_score, conn, added.id, score=50, text="100 (hadir) atau 0 (absen)")

def test_fr12_remove_score_returns_bool():
    added = db.add_score(conn, "SC101", "Lab", {"title": "Tmp", "score": 50})
    assert db.remove_score(conn, added.id) is True
    assert db.remove_score(conn, added.id) is False
    assert db.get_single_score(conn, added.id) is None

def test_list_scores_joined_and_filtered():
    rows = db.list_scores(conn)
    assert rows and {"id", "course_code", "component", "title", "score", "is_estimate"} <= set(rows[0])
    assert all(r["course_code"] == "SC101" for r in db.list_scores(conn, "SC101"))
    assert db.list_scores(conn, "GONE") == []

def test_add_with_flags():
    r = run("add", "SC101", "Lab", "Lab CLI", "90")
    expect_ok(r, "Added score")
    assert "Lab CLI" in r.output

def test_add_with_estimate_flag():
    r = run("add", "SC101", "Lab", "Lab est", "65", "--estimate")
    expect_ok(r, "Added score")
    lab = db.get_single_component(conn, "SC101", "Lab")
    s = next(x for x in db.get_scores(conn, lab.id) if x.title == "Lab est")
    assert s.is_estimate is True

def test_add_interactive_fills_missing_values():
    with stub_text("Lab inter", "88"):
        r = run("add", "SC101", "Lab")
    expect_ok(r, "Added score")
    lab = db.get_single_component(conn, "SC101", "Lab")
    s = next(x for x in db.get_scores(conn, lab.id) if x.title == "Lab inter")
    assert s.score == 88.0

def test_add_no_args_picks_course_and_component_via_combobox():
    with stub_combobox("SC101", "Lab"), stub_text("Lab combo", "90"):
        r = run("add")
    expect_ok(r, "Added score")
    lab = db.get_single_component(conn, "SC101", "Lab")
    s = next(x for x in db.get_scores(conn, lab.id) if x.title == "Lab combo")
    assert s.score == 90.0

def test_add_without_any_course_rejected():
    p = fresh_db("scores_nocourse")
    try:
        expect_error(make_run(p)("add"), "Belum ada course")
    finally:
        cleanup(p)

def test_add_course_without_components_rejected():
    p = fresh_db("scores_nocomp")
    try:
        runner = make_run(p)
        with stub_confirm(False):  # courses add menawarkan setup di akhir
            r = runner("courses", "add", "--code", "EMPTY1", "--name", "Kosong", "--target", "70")
        expect_ok(r, "Added course")
        expect_error(runner("add", "EMPTY1"), "Belum ada komponen")
    finally:
        cleanup(p)

def test_add_duplicate_title_suggests_update():
    expect_error(run("add", "SC101", "Tugas", "Tugas 1", "90"), "sudah tercatat")

def test_add_full_component_rejected():
    expect_error(run("add", "SC101", "Quiz", "Q3", "80"), "penuh")

def test_add_unknown_course_rejected():
    expect_error(run("add", "GONE", "Tugas", "X", "80"), "tidak ditemukan")

def test_add_unknown_component_rejected():
    expect_error(run("add", "SC101", "NOPE", "X", "80"), "tidak ada di")

def test_add_invalid_score_rejected():
    expect_error(run("add", "SC101", "Tugas", "Bad", "120"), "antara 0 dan 100")

def test_update_with_flags():
    added = db.add_score(conn, "SC101", "Lab", {"title": "Up me", "score": 50})
    r = run("update", str(added.id), "--score", "72", "--title", "Up me 2", "--estimate", "1")
    expect_ok(r, "Updated score")
    u = db.get_single_score(conn, added.id)
    assert (u.title, u.score, u.is_estimate) == ("Up me 2", 72.0, True)

def test_update_estimate_only():
    added = db.add_score(conn, "SC101", "Lab",
                         {"title": "Est toggle", "score": 60, "is_estimate": True})
    r = run("update", str(added.id), "--estimate", "0")
    expect_ok(r, "Updated score")
    assert db.get_single_score(conn, added.id).is_estimate is False

def test_update_interactive_defaults():
    added = db.add_score(conn, "SC101", "Lab", {"title": "Inter up", "score": 60})
    with stub_text("77", "Inter up"), stub_confirm(True):
        r = run("update", str(added.id))
    expect_ok(r, "Updated score")
    u = db.get_single_score(conn, added.id)
    assert (u.score, u.is_estimate) == (77.0, True)

def test_update_unknown_id_rejected():
    expect_error(run("update", "99999", "--score", "80"), "tidak ditemukan")

def test_update_requires_score_id():
    expect_usage_error(run("update", "--score", "80"))

def test_remove_with_force():
    added = db.add_score(conn, "SC101", "Lab", {"title": "Del me", "score": 50})
    r = run("remove", str(added.id), "--force")
    expect_ok(r, "Removed score")
    assert db.get_single_score(conn, added.id) is None

def test_remove_without_force_asks_confirmation():
    added = db.add_score(conn, "SC101", "Lab", {"title": "Keep me", "score": 50})
    with stub_confirm(False):
        r = run("remove", str(added.id))
    expect_ok(r, "Dibatalkan")
    assert db.get_single_score(conn, added.id) is not None

def test_remove_unknown_id_rejected():
    expect_error(run("remove", "99999", "--force"), "tidak ditemukan")

def test_scores_list_shows_all():
    r = run("scores")
    expect_ok(r, "Tugas 1")
    assert "Komponen" in r.output  # header tabel

def test_scores_list_filtered_by_course():
    db.add_course(conn, "SCEMPTY", "Empty Course", 70)
    r = run("scores", "SC101")
    expect_ok(r, "Tugas 1")
    assert "SCEMPTY" not in r.output

def test_scores_list_empty_shows_hint():
    expect_ok(run("scores", "SCEMPTY"), "Belum ada nilai")

def test_scores_unknown_course_rejected():
    expect_error(run("scores", "GONE"), "tidak ditemukan")
