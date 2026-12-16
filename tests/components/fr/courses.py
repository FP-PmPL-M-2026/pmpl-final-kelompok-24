"""FR tests (black box, via CLI) untuk command courses: FR-01 s/d FR-05.

Prompt interaktif di-stub (patch) supaya suite bisa jalan di non-tty.
"""
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from perfect_grade import db

from components.fr._harness import (
    expect_error, expect_ok, expect_usage_error,
    session, stub_combobox, stub_confirm, stub_text,
)

run, conn = session("fr_courses")

# ---------------------------------------------------------------- FR-01

def test_fr01_add_with_flags():
    with stub_confirm(False):  # add selalu menawarkan setup di akhir
        r = run("courses", "add", "--code", "IF101", "--name", "Basis Data", "--target", "85")
    expect_ok(r, "Added course")
    c = db.get_single_course(conn, "IF101")
    assert c.name == "Basis Data" and c.target == 85


def test_fr01_add_duplicate_code_rejected():
    r = run("courses", "add", "--code", "IF101", "--name", "Duplikat", "--target", "70")
    expect_error(r, "sudah terdaftar")


def test_fr01_target_overflow_rejected():
    r = run("courses", "add", "--code", "OV1", "--name", "x", "--target", "101")
    expect_usage_error(r)


def test_fr01_target_underflow_rejected():
    r = run("courses", "add", "--code", "UN1", "--name", "x", "--target", "-1")
    expect_usage_error(r)


def test_fr01_target_not_a_number_rejected():
    r = run("courses", "add", "--code", "NA1", "--name", "x", "--target", "abc")
    expect_usage_error(r)


# ---------------------------------------------------------------- FR-02

def test_fr02_add_without_flags_is_interactive():
    with stub_text("IF102", "Pemrograman Dasar", "90"), stub_confirm(False):
        r = run("courses", "add")
    expect_ok(r, "Added course (IF102)")
    assert db.get_single_course(conn, "IF102").target == 90


def test_fr02_empty_flag_falls_back_to_prompt():
    with stub_text("IF103", "Interaksi Manusia Komputer", "80"), stub_confirm(False):
        r = run("courses", "add", "--code", "", "--name", "")
    expect_ok(r, "Added course (IF103)")


# ---------------------------------------------------------------- FR-03

def test_fr03_list_shows_course_and_component_summary():
    db.set_components(conn, "IF101", [
        {"name": "Tugas", "weight": 40, "count": 4},
        {"name": "Exam", "weight": 60, "count": 1},
    ])
    r = run("courses", "list")
    expect_ok(r, "IF101")
    assert "Tugas 40% x4" in r.output and "Exam 60% x1" in r.output, r.output


def test_fr03_list_on_empty_db_shows_hint():
    run_empty, _ = session("fr_courses_empty")
    expect_ok(run_empty("courses", "list"), "Belum ada course")


# ---------------------------------------------------------------- FR-04

def test_fr04_update_with_flags():
    r = run("courses", "update", "IF101", "--name", "Basis Data Lanjut", "--target", "88")
    expect_ok(r, "Updated course")
    c = db.get_single_course(conn, "IF101")
    assert c.name == "Basis Data Lanjut" and c.target == 88


def test_fr04_update_unknown_course_rejected():
    expect_error(run("courses", "update", "GONE", "--name", "x"), "tidak ditemukan")


def test_fr04_update_target_overflow_rejected():
    expect_usage_error(run("courses", "update", "IF101", "--target", "150"))


# ---------------------------------------------------------------- FR-05

def test_fr05_remove_without_force_asks_confirmation():
    with stub_confirm(False):
        r = run("courses", "remove", "IF103")
    expect_ok(r, "Dibatalkan")
    assert db.get_single_course(conn, "IF103") is not None  # masih ada


def test_fr05_remove_with_force():
    r = run("courses", "remove", "IF103", "--force")
    expect_ok(r, "Removed course")
    assert db.get_single_course(conn, "IF103") is None


def test_fr05_remove_unknown_course_rejected():
    expect_error(run("courses", "remove", "GONE", "--force"), "tidak ditemukan")

def test_update_no_args_picks_course_via_combobox():
    # stub_text me-replace cli.text sepenuhnya: default parameter nya tidak jalan,
    # jadi nama harus diisi eksplisit (kosong = "" mentah, bukan fallback ke nama lama).
    with stub_combobox("IF101"), stub_text("Basis Data Lanjut", "92"):
        r = run("courses", "update")
    expect_ok(r, "Updated course")
    assert db.get_single_course(conn, "IF101").target == 92

def test_remove_no_args_picks_course_via_combobox():
    db.add_course(conn, "DELME", "Hapus Aku", 60)
    with stub_combobox("DELME"):
        r = run("courses", "remove", "--force")
    expect_ok(r, "Removed course")
    assert db.get_single_course(conn, "DELME") is None

def test_remove_no_args_confirm_declined_keeps_course():
    db.add_course(conn, "KEEPME", "Tetap Ada", 60)
    with stub_combobox("KEEPME"), stub_confirm(False):
        r = run("courses", "remove")
    expect_ok(r, "Dibatalkan")
    assert db.get_single_course(conn, "KEEPME") is not None
