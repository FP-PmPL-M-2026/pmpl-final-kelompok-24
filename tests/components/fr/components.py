"""FR tests untuk komponen: FR-06, FR-07, FR-08, FR-13, FR-23, FR-24.

Dua lapis:
- db level  -> aturan validasi (total 100, bobot bulat, duplikat, kind, dll)
               diuji langsung, karena jalur CLI-nya interaktif.
- CLI level -> black box lewat CliRunner; prompt di-stub (patch).
"""
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from perfect_grade import db

from components.fr._harness import (
    cleanup, expect_app_error, expect_error, expect_ok,
    fresh_db, make_run, patch_collector, session, stub_combobox, stub_confirm, stub_text,
)

run, conn = session("fr_components")
db.add_course(conn, "CS101", "Computer Science", 80)

# ---------------------------------------------------------------- FR-06 (db level)

def test_fr06_set_components_normal():
    saved = db.set_components(conn, "CS101", [
        {"name": "Tugas", "weight": 10, "count": 4},
        {"name": "Quiz", "weight": 20, "count": 2},
        {"name": "ETS", "weight": 30, "count": 1},
        {"name": "Final", "weight": 40, "count": 1},
    ])
    assert [c.name for c in saved] == ["Tugas", "Quiz", "ETS", "Final"]
    assert all(isinstance(c, db.ComponentModel) for c in saved)
    assert db.get_components(conn, "CS101")[0].weight == 10


def test_fr06_weight_must_be_whole_number_above_zero():
    # overflow/underflow: 0, negatif, dan desimal semua ditolak
    expect_app_error(db.set_components, conn, "CS101",
                     [{"name": "A", "weight": 0, "count": 1},
                      {"name": "B", "weight": 100, "count": 1}], text="di atas 0")
    expect_app_error(db.set_components, conn, "CS101",
                     [{"name": "A", "weight": -5, "count": 1},
                      {"name": "B", "weight": 100, "count": 1}], text="di atas 0")
    expect_app_error(db.set_components, conn, "CS101",
                     [{"name": "A", "weight": 12.5, "count": 1},
                      {"name": "B", "weight": 100, "count": 1}], text="bilangan bulat")


def test_fr06_count_must_be_positive_integer():
    expect_app_error(db.set_components, conn, "CS101",
                     [{"name": "A", "weight": 50, "count": 0},
                      {"name": "B", "weight": 50, "count": 1}], text="minimal 1")
    expect_app_error(db.set_components, conn, "CS101",
                     [{"name": "A", "weight": 50, "count": "abc"},
                      {"name": "B", "weight": 50, "count": 1}], text="bilangan bulat")


def test_fr06_setup_replaces_existing_components():
    new_specs = [{"name": "Tugas", "weight": 100, "count": 2, "kind": "score"}]
    with patch_collector(new_specs), stub_confirm(True):
        r = run("components", "setup", "CS101")
    expect_ok(r, "Saved 1 components for CS101 (Computer Science)")
    assert [c.name for c in db.get_components(conn, "CS101")] == ["Tugas"]


# ---------------------------------------------------------------- FR-07 (db level)

def test_fr07_total_must_be_exactly_100():
    # underflow dan overflow sama-sama ditolak, tanpa toleransi
    expect_app_error(db.set_components, conn, "CS101",
                     [{"name": "A", "weight": 99, "count": 1}], text="harus tepat 100%")
    expect_app_error(db.set_components, conn, "CS101",
                     [{"name": "A", "weight": 101, "count": 1}], text="harus tepat 100%")
    expect_app_error(db.set_components, conn, "CS101",
                     [{"name": "A", "weight": 50, "count": 1},
                      {"name": "B", "weight": 49, "count": 1}], text="harus tepat 100%")


def test_fr07_setup_rejects_wrong_total_via_cli():
    with patch_collector([{"name": "A", "weight": 99, "count": 1}]), stub_confirm(True):
        r = run("components", "setup", "CS101")
    expect_error(r, "harus tepat 100%")


# ---------------------------------------------------------------- FR-13 (db level)

def test_fr13_duplicate_component_names_rejected():
    expect_app_error(db.set_components, conn, "CS101",
                     [{"name": "A", "weight": 50, "count": 1},
                      {"name": "A", "weight": 50, "count": 1}], text="lebih dari satu kali")


# ---------------------------------------------------------------- FR-24 (db level)

def test_fr24_attendance_kind_saved():
    db.set_components(conn, "CS101", [
        {"name": "Presensi", "weight": 5, "count": 16, "kind": "attendance"},
        {"name": "Tugas", "weight": 15, "count": 4},
        {"name": "Quiz", "weight": 20, "count": 2},
        {"name": "Praktikum", "weight": 30, "count": 2},
        {"name": "Final Project", "weight": 30, "count": 1},
    ])
    assert db.get_single_component(conn, "CS101", "Presensi").kind == "attendance"


def test_fr24_invalid_kind_rejected():
    expect_app_error(db.set_components, conn, "CS101",
                     [{"name": "A", "weight": 50, "count": 1, "kind": "quiz"},
                      {"name": "B", "weight": 50, "count": 1}], text="kind harus")


# ---------------------------------------------------------------- FR-08 (db level)

def test_fr08_update_component_fields():
    db.set_components(conn, "CS101", [
        {"name": "Tugas", "weight": 40, "count": 4},
        {"name": "Exam", "weight": 60, "count": 1},
    ])
    u = db.update_component(conn, "CS101", "Tugas", weight=30, count=3, kind="attendance")
    assert (u.weight, u.count, u.kind) == (30, 3, "attendance")
    expect_app_error(db.update_component, conn, "CS101", "Tugas", text="Tidak ada yang diupdate")
    expect_app_error(db.update_component, conn, "CS101", "NOPE", weight=10, text="tidak ada di")
    expect_app_error(db.update_component, conn, "CS101", "Tugas", kind="quiz", text="kind harus")


def test_fr08_count_cannot_go_below_recorded_scores():
    comp = db.get_single_component(conn, "CS101", "Tugas")
    for i in range(2):
        conn.execute(
            "INSERT INTO scores (component_id, title, score) VALUES (?, ?, 90)",
            (comp.id, f"Item{i + 1}"),
        )
    conn.commit()
    expect_app_error(db.update_component, conn, "CS101", "Tugas", count=1,
                     text="tidak boleh lebih kecil")
    assert db.update_component(conn, "CS101", "Tugas", count=3).count == 3  # >= tercatat boleh


def test_delete_components_wipes_and_returns_count():
    n = db.delete_components(conn, "CS101")
    assert n == 2 and db.get_components(conn, "CS101") == []
    assert db.delete_components(conn, "GONE") == 0


# ---------------------------------------------------------------- FR-23 / FR-08 (CLI level)

def test_fr23_add_then_auto_setup_saves_components():
    specs = [
        {"name": "Tugas", "weight": 40, "count": 4, "kind": "score"},
        {"name": "Exam", "weight": 60, "count": 1, "kind": "score"},
    ]
    with patch_collector(specs), stub_confirm(True):
        r = run("courses", "add", "--code", "CL101", "--name", "Comp Lab", "--target", "77")
    expect_ok(r, "Saved 2 components for CL101 (Comp Lab)")
    assert len(db.get_components(conn, "CL101")) == 2


def test_fr08_component_update_with_flags():
    r = run("components", "update", "CL101", "--name", "Tugas", "--weight", "60", "--count", "3", "--kind", "score")
    expect_ok(r, "Updated component")
    c = db.get_single_component(conn, "CL101", "Tugas")
    assert (c.weight, c.count, c.kind) == (60, 3, "score")


def test_fr08_component_unbalanced_total_gets_note():
    r = run("components", "update", "CL101", "--name", "Tugas", "--weight", "90")
    expect_ok(r, "bukan 100%")  # 90+60=110 -> note, bukan error (sesuai desain)
    run("components", "update", "CL101", "--name", "Tugas", "--weight", "100")  # pulihkan


def test_fr08_component_invalid_weight_zero_rejected():
    expect_error(run("components", "update", "CL101", "--name", "Tugas", "--weight", "0"), "di atas 0")


def test_fr08_component_invalid_kind_rejected():
    expect_error(run("components", "update", "CL101", "--name", "Tugas", "--kind", "quiz"), "kind harus")


def test_fr08_component_unknown_rejected():
    expect_error(run("components", "update", "CL101", "--name", "NOPE", "--weight", "10"), "tidak ada di")


def test_fr06_setup_cancelled_keeps_existing():
    before = [c.name for c in db.get_components(conn, "CL101")]
    with stub_confirm(False):
        r = run("components", "setup", "CL101")
    expect_ok(r, "Dibatalkan")
    after = [c.name for c in db.get_components(conn, "CL101")]
    assert after == before, (before, after)  # tidak berubah apa pun


# ---------------------------------------------------------------- components list / add / remove

def test_db_add_component_unknown_course_rejected():
    expect_app_error(db.add_component, conn, "GONE",
                     {"name": "X", "weight": 10, "count": 1}, text="belum terdaftar")


def test_components_list_shows_components():
    db.add_course(conn, "CA101", "Algoritma", 85)
    db.set_components(conn, "CA101", [
        {"name": "Tugas", "weight": 40, "count": 4},
        {"name": "Exam", "weight": 60, "count": 1},
    ])
    r = run("components", "list", "CA101")
    expect_ok(r, "Tugas")
    assert "40%" in r.output and "60%" in r.output, r.output


def test_components_list_empty_shows_hint():
    db.add_course(conn, "CA102", "Jaringan Komputer", 80)
    expect_ok(run("components", "list", "CA102"), "Belum ada komponen")


def test_components_list_unknown_course_rejected():
    expect_error(run("components", "list", "GONE"), "tidak ditemukan")


def test_components_add_with_flags_note_under_100():
    r = run("components", "add", "CA102", "--name", "Tugas", "--weight", "40", "--count", "4", "--kind", "score")
    expect_ok(r, "Added component")
    c = db.get_single_component(conn, "CA102", "Tugas")
    assert (c.weight, c.count, c.kind) == (40, 4, "score")
    assert "bukan 100%" in r.output  # total 40 < 100 -> note


def test_components_add_reaching_100_no_note():
    r = run("components", "add", "CA102", "--name", "Exam", "--weight", "60", "--count", "1", "--kind", "score")
    expect_ok(r, "Added component")
    assert "bukan 100%" not in r.output  # total pas 100 -> tanpa note


def test_components_add_over_100_rejected():
    expect_error(run("components", "add", "CA102", "--name", "Extra", "--weight", "1",
                     "--count", "1", "--kind", "score"), "melebihi 100")


def test_components_add_duplicate_name_rejected():
    expect_error(run("components", "add", "CA102", "--name", "Tugas", "--weight", "10",
                     "--count", "1", "--kind", "score"), "sudah ada")


def test_components_add_interactive_full_flow():
    db.add_course(conn, "CA103", "Sistem Operasi", 90)
    with stub_text("Praktikum", "30", "2"), stub_confirm(True):
        r = run("components", "add", "CA103")
    expect_ok(r, "Added component")
    c = db.get_single_component(conn, "CA103", "Praktikum")
    assert (c.weight, c.count, c.kind) == (30, 2, "attendance")


def test_components_add_invalid_kind_rejected():
    expect_error(run("components", "add", "CA103", "--name", "Lab", "--weight", "10",
                     "--count", "1", "--kind", "quiz"), "kind harus")


def test_components_add_unknown_course_rejected():
    expect_error(run("components", "add", "GONE", "--name", "X", "--weight", "10", "--count", "1"),
                 "tidak ditemukan")


def test_components_remove_with_force():
    r = run("components", "remove", "CA103", "--name", "Praktikum", "--force")
    expect_ok(r, "Removed component")
    assert db.get_single_component(conn, "CA103", "Praktikum") is None
    assert "bukan 100%" in r.output  # total 0 -> note


def test_components_remove_without_force_asks_confirmation():
    with stub_confirm(False):
        r = run("components", "remove", "CA102", "--name", "Exam")
    expect_ok(r, "Dibatalkan")
    assert db.get_single_component(conn, "CA102", "Exam") is not None  # masih ada


def test_components_remove_unknown_rejected():
    expect_error(run("components", "remove", "CA102", "--name", "NOPE", "--force"), "tidak ada di")


def test_components_update_no_args_picks_via_combobox():
    with stub_combobox("CA102", "Tugas"):
        r = run("components", "update", "--weight", "10")
    expect_ok(r, "Updated component")
    assert db.get_single_component(conn, "CA102", "Tugas").weight == 10


def test_components_remove_combobox_then_confirm_declined():
    with stub_combobox("CA102", "Exam"), stub_confirm(False):
        r = run("components", "remove")
    expect_ok(r, "Dibatalkan")
    assert db.get_single_component(conn, "CA102", "Exam") is not None


def test_components_remove_no_args_picks_via_combobox():
    with stub_combobox("CA102", "Exam"):
        r = run("components", "remove", "--force")
    expect_ok(r, "Removed component")
    assert db.get_single_component(conn, "CA102", "Exam") is None


def test_components_update_course_without_components_rejected():
    p = fresh_db("components_nocomp")
    try:
        runner = make_run(p)
        with stub_confirm(False):
            r = runner("courses", "add", "--code", "EMPTY2", "--name", "Kosong", "--target", "70")
        expect_ok(r, "Added course")
        with stub_combobox("EMPTY2"):
            expect_error(runner("components", "update"), "Belum ada komponen")
    finally:
        cleanup(p)
