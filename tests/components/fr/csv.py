"""FR tests untuk export/import CSV: FR-18, FR-19, FR-20 (+ atomik NFR-04).

CLI level -> black box lewat CliRunner. File CSV uji ditaruh di Temp dan
dibersihkan di akhir tiap test; db target import selalu db fresh supaya
kegagalan tidak mengotori db session.
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from perfect_grade import db

from components.fr._harness import (
    cleanup, expect_error, expect_ok, fresh_db, make_run, session, stub_confirm,
)

run, conn = session("fr_csv")
db.add_course(conn, "CS101", "Computer Science", 80)
db.set_components(conn, "CS101", [
    {"name": "Tugas", "weight": 40, "count": 4},
    {"name": "Exam", "weight": 60, "count": 1},
])
db.add_score(conn, "CS101", "Tugas", {"title": "T1", "score": 85})
db.add_score(conn, "CS101", "Tugas", {"title": "T2", "score": 70, "is_estimate": True})
db.add_course(conn, "CS102", "Without Components", 70)

HEADER = "type,code,name,target,component,weight,count,kind,title,score,is_estimate"


def tmp_csv(name: str) -> str:
    return os.path.join(tempfile.gettempdir(), f"pg_test_{name}")


def write_csv(path: str, *lines: str) -> None:
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write("\n".join(lines) + "\n")


def drop(path: str) -> None:
    if os.path.exists(path):
        os.remove(path)

def test_export_courses_and_components():
    path = tmp_csv("export_basic.csv")
    try:
        r = run("export", path)
        expect_ok(r, "Exported 2 course, 2 komponen, 0 skor")
        content = open(path, encoding="utf-8").read()
        assert content.startswith(HEADER)
        # baris component: kolom name & target kosong utk type selain course
        assert "course,CS101,Computer Science,80.0," in content
        assert "component,CS101,,,Tugas,40,4,score,,," in content
        assert "T1" not in content  # tanpa --scores, skor tidak ikut
    finally:
        drop(path)

def test_export_with_scores_flag():
    path = tmp_csv("export_scores.csv")
    try:
        expect_ok(run("export", path, "--scores"), "Exported 2 course, 2 komponen, 2 skor")
        content = open(path, encoding="utf-8").read()
        assert "score,CS101,,,Tugas,,,,T1,85.0,0" in content
        assert "score,CS101,,,Tugas,,,,T2,70.0,1" in content
    finally:
        drop(path)

def test_export_course_filter():
    path = tmp_csv("export_filter.csv")
    try:
        expect_ok(run("export", path, "--course", "CS101"), "Exported 1 course")
        content = open(path, encoding="utf-8").read()
        assert "CS101" in content and "CS102" not in content
    finally:
        drop(path)


def test_export_unknown_course_rejected():
    expect_error(run("export", tmp_csv("x.csv"), "--course", "GONE"), "tidak ditemukan")


def test_export_without_courses_rejected():
    p = fresh_db("csv_export_empty")
    try:
        expect_error(make_run(p)("export", tmp_csv("empty.csv")), "Belum ada course")
    finally:
        cleanup(p)

def test_import_roundtrip_restores_everything():
    src = tmp_csv("roundtrip_src.csv")
    target = fresh_db("csv_roundtrip")
    try:
        expect_ok(run("export", src, "--scores"), "Exported")
        runner = make_run(target)
        with stub_confirm(True):
            r = runner("import", src)
        expect_ok(r, "Imported 2 course, 2 komponen, 2 skor")
        assert "Cek data berhasil" in r.output 

        conn2 = db.connect(target)
        assert {c.code: (c.name, c.target) for c in db.list_courses(conn)} == \
               {c.code: (c.name, c.target) for c in db.list_courses(conn2)}

        def rows(c):
            return [(r["course_code"], r["component"], r["title"], r["score"], r["is_estimate"])
                    for r in db.list_scores(c)]

        assert rows(conn) == rows(conn2)
        conn2.close()
    finally:
        cleanup(target)
        drop(src)

def test_import_conflict_overridden_after_confirmation():
    """Course yang beda isi ditimpa setelah user konfirmasi (preview ~)."""
    path = tmp_csv("import_override.csv")
    target = fresh_db("csv_override")
    try:
        conn2 = db.connect(target)
        db.add_course(conn2, "CS101", "Existing", 80)
        conn2.close()
        write_csv(path, HEADER,
                  "course,CS101,Duplicate,90,,,,,,,",
                  "course,NEW1,Brand New,80,,,,,,,")
        with stub_confirm(True):
            r = make_run(target)("import", path)
        expect_ok(r, "Imported 2 course")
        assert "~" in r.output and "override" in r.output
        conn2 = db.connect(target)
        overridden = db.get_single_course(conn2, "CS101")
        assert (overridden.name, overridden.target) == ("Duplicate", 90.0)
        assert db.get_single_course(conn2, "NEW1") is not None
        conn2.close()
    finally:
        cleanup(target)
        drop(path)

def test_import_unknown_type_rejected():
    path = tmp_csv("import_type.csv")
    try:
        write_csv(path, HEADER, "junk,CS101,x,80,,,,,,,")
        expect_error(run("import", path), "type harus course, component, atau score")
    finally:
        drop(path)

def test_import_bad_score_rejected_atomically():
    path = tmp_csv("import_score.csv")
    target = fresh_db("csv_score")
    try:
        write_csv(path, HEADER,
                  "course,IMP1,Import Course,80,,,,,,,",
                  "component,IMP1,,,Tugas,40,4,score,,,",
                  "score,IMP1,,,Tugas,,,,S1,abc,")
        expect_error(make_run(target)("import", path), "nilai harus angka")
        conn2 = db.connect(target)
        assert db.get_single_course(conn2, "IMP1") is None  # rollback seluruhnya
        conn2.close()
    finally:
        cleanup(target)
        drop(path)

def test_import_component_without_course_rejected():
    path = tmp_csv("import_orphan.csv")
    try:
        write_csv(path, HEADER, "component,NOPE,,,Tugas,40,4,score,,,")
        expect_error(run("import", path), "belum ada di file")
    finally:
        drop(path)

def test_import_missing_file_rejected():
    path = tmp_csv("does_not_exist.csv")
    drop(path)
    expect_error(run("import", path), "tidak bisa dibaca")

def test_import_header_only_rejected():
    path = tmp_csv("import_header_only.csv")
    try:
        write_csv(path, HEADER)
        expect_error(run("import", path), "tidak ada data")
    finally:
        drop(path)
def test_import_identical_rows_all_skipped():
    """Impor ulang file yang sama: semua baris = skip tanpa menulis."""
    src = tmp_csv("import_identical.csv")
    target = fresh_db("csv_identical")
    try:
        expect_ok(run("export", src, "--scores"), "Exported")
        runner = make_run(target)
        with stub_confirm(True):
            expect_ok(runner("import", src), "Imported 2 course, 2 komponen, 2 skor")
        with stub_confirm(True):
            r = runner("import", src)
        expect_ok(r, "Imported 0 course, 0 komponen, 0 skor")
        assert "6 sama" in r.output
    finally:
        cleanup(target)
        drop(src)

def test_import_declined_writes_nothing():
    """FR-28: jawaban No pada konfirmasi -> tidak ada data yang ditulis."""
    src = tmp_csv("import_decline.csv")
    target = fresh_db("csv_decline")
    try:
        expect_ok(run("export", src), "Exported")
        runner = make_run(target)
        with stub_confirm(False):
            r = runner("import", src)
        expect_ok(r, "dibatalkan")
        conn2 = db.connect(target)
        assert db.list_courses(conn2) == []
        conn2.close()
    finally:
        cleanup(target)
        drop(src)

def test_import_force_skips_check_preview_and_confirmation():
    """FR-27: --force langsung impor; prompt & preview tidak muncul."""
    src = tmp_csv("import_force.csv")
    target = fresh_db("csv_force")
    try:
        expect_ok(run("export", src, "--scores"), "Exported")
        conn2 = db.connect(target)
        db.add_course(conn2, "CS101", "Berubah", 99)  # konflik disengaja
        conn2.close()
        # tanpa stub confirm: bila --force masih mem-prompt, test pasti gagal
        r = make_run(target)("import", src, "--force")
        expect_ok(r, "Imported 2 course")
        assert "Cek data berhasil" not in r.output
        conn2 = db.connect(target)
        assert db.get_single_course(conn2, "CS101").name == "Computer Science"
        conn2.close()
    finally:
        cleanup(target)
        drop(src)

