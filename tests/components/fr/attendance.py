"""FR tests untuk presensi: FR-25 (command attend).

CLI level -> black box lewat CliRunner; pilihan Hadir/Absen di-stub (patch).
Aturan db level (kind attendance, skor presensi 0/100) sudah tercakup di
components.py dan scores.py, jadi di sini fokusnya alur attend.
"""
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from perfect_grade import db
from perfect_grade.commands.utils import week_validator

from components.fr._harness import (
    expect_error, expect_ok, expect_usage_error,
    session, stub_combobox, stub_select, stub_text,
)

run, conn = session("fr_attendance")
db.add_course(conn, "AT101", "Attendance Course", 75)
db.set_components(conn, "AT101", [
    {"name": "Presensi", "weight": 10, "count": 4, "kind": "attendance"},
    {"name": "Tugas", "weight": 90, "count": 2},
])


def presensi(code: str = "AT101", name: str = "Presensi"):
    return db.get_single_component(conn, code, name)


def test_fr25_attend_hadir_saves_100():
    with stub_select(100):
        r = run("attend", "AT101", "1")
    expect_ok(r, "Added presensi P1: Hadir")
    s = db.get_scores(conn, presensi().id)
    assert len(s) == 1 and s[0].title == "P1" and s[0].score == 100


def test_fr25_attend_absen_saves_0():
    with stub_select(0):
        r = run("attend", "AT101", "2")
    expect_ok(r, "Added presensi P2: Absen")
    s = db.get_scores(conn, presensi().id)
    p2 = next(x for x in s if x.title == "P2")
    assert p2.score == 0


def test_fr25_reattend_updates_not_duplicates():
    # P1 sudah tercatat Hadir; attend lagi minggu sama -> update, bukan baris baru
    with stub_select(0):
        r = run("attend", "AT101", "1")
    expect_ok(r, "Updated presensi P1: Absen")
    s = db.get_scores(conn, presensi().id)
    assert len(s) == 2  # P1 + P2, tidak bertambah
    assert next(x for x in s if x.title == "P1").score == 0


def test_week_validator_rules():
    # prompt minggu kosong: bulat, dan 1 <= week <= jumlah item
    check = week_validator(4)
    assert check("abc") == "Nomor pertemuan harus bilangan bulat."
    assert check("0") == "Nomor pertemuan harus antara 1 dan 4."
    assert check("5") == "Nomor pertemuan harus antara 1 dan 4."
    assert check("4") is True


def test_attend_no_args_prompts_course_and_week():
    # [CODE] kosong -> combobox; [WEEK] kosong -> prompt tervalidasi
    with stub_combobox("AT101"), stub_text("3"), stub_select(100):
        r = run("attend")
    expect_ok(r, "Added presensi P3: Hadir")
    s = db.get_scores(conn, presensi().id)
    assert next(x for x in s if x.title == "P3").score == 100


def test_fr25_week_beyond_count_rejected():
    expect_error(run("attend", "AT101", "5"), "Pertemuan maksimal")


def test_fr25_week_must_be_positive():
    expect_usage_error(run("attend", "AT101", "0"))


def test_fr25_unknown_course_rejected():
    expect_error(run("attend", "GONE", "1"), "tidak ditemukan")


def test_fr25_course_without_attendance_component_rejected():
    db.add_course(conn, "AT103", "Tanpa Presensi", 70)
    expect_error(run("attend", "AT103", "1"), "Belum ada komponen presensi")


def test_fr25_multiple_attendance_components_rejected():
    db.add_course(conn, "AT102", "Double Presensi", 70)
    db.set_components(conn, "AT102", [
        {"name": "Presensi", "weight": 5, "count": 4, "kind": "attendance"},
        {"name": "Presensi Lab", "weight": 5, "count": 4, "kind": "attendance"},
        {"name": "Tugas", "weight": 90, "count": 2},
    ])
    # error muncul sebelum prompt apa pun, jadi tidak butuh stub
    expect_error(run("attend", "AT102", "1"), "lebih dari satu")
