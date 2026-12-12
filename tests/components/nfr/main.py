"""NFR-01: perintah harus < 1 detik pada db berisi >= 1000 entries.

Data fake digenerate ke db TERPISAH di Temp, lalu diuji lewat --db:
  1. courses list              (CLI)
  2. komponen 2 course         (db level get_components x 2 course;
                                belum ada command list komponen -> swap ke CLI
                                begitu command-nya ada)

Generator: per batch 10 course, masing-masing 50% chance memakai komponen
set A (Tugas 10, Quiz 20, ETS 30, Final 40) atau set B (Presensi 5
[attendance], Tugas 15, Quiz 20, Praktikum 30, Final Project 30), lalu
sebagian item diisi skor acak (state tidak harus lengkap). Seed ditetapkan
agar hasil reproducible.
"""
import os
import random
import sys
import time

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from perfect_grade import db

from components.fr._harness import session

GROUPS = 10        # 10 batch x 10 course = 100 course (~> 1000 entries)
SEED = 42
LIMIT_SECONDS = 1.0
MIN_ENTRIES = 1000

SET_A = [
    ("Tugas", 10, 4, "score"),
    ("Quiz", 20, 2, "score"),
    ("ETS", 30, 1, "score"),
    ("Final", 40, 1, "score"),
]
SET_B = [
    ("Presensi", 5, 16, "attendance"),
    ("Tugas", 15, 4, "score"),
    ("Quiz", 20, 2, "score"),
    ("Praktikum", 30, 2, "score"),
    ("Final Project", 30, 1, "score"),
]
NAMES = [
    "Basis Data", "Jaringan Komputer", "Pemrograman Web", "Struktur Data",
    "Sistem Operasi", "Kecerdasan Buatan", "Rekayasa Perangkat Lunak",
    "Grafika Komputer", "Kriptografi", "Machine Learning",
]

run, conn = session("nfr01")


def generate(conn, groups: int) -> list[str]:
    """Isi course + komponen + skor acak; balikkan daftar kode course."""
    rng = random.Random(SEED)
    codes = []
    for g in range(groups):
        for i in range(10):
            code = f"IF{g}{i:02d}"
            codes.append(code)
            conn.execute(
                "INSERT INTO courses (code, name, target) VALUES (?, ?, ?)",
                (code, f"{NAMES[i]} {g + 1}", rng.randint(70, 95)),
            )
            comps = SET_A if rng.random() < 0.5 else SET_B
            for cname, weight, count, kind in comps:
                cur = conn.execute(
                    "INSERT INTO components (course_code, name, weight, count, kind) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (code, cname, weight, count, kind),
                )
                filled = rng.randint(0, count)  # tidak harus lengkap
                for k in range(filled):
                    if kind == "attendance":
                        score = 100 if rng.random() < 0.85 else 0
                        title = f"P{k + 1}"
                    else:
                        score = rng.randint(40, 100)
                        title = f"Item{k + 1}"
                    conn.execute(
                        "INSERT INTO scores (component_id, title, score, is_estimate) "
                        "VALUES (?, ?, ?, ?)",
                        (cur.lastrowid, title, score, 1 if rng.random() < 0.2 else 0),
                    )
    conn.commit()
    return codes


_codes = generate(conn, GROUPS)
_entries = conn.execute(
    "SELECT (SELECT COUNT(*) FROM courses) + (SELECT COUNT(*) FROM components) "
    "+ (SELECT COUNT(*) FROM scores)"
).fetchone()[0]


def test_nfr01_dataset_meets_1000_entries():
    assert _entries >= MIN_ENTRIES, f"entries {_entries} < premise NFR-01 ({MIN_ENTRIES})"


def test_nfr01_courses_list_under_1s():
    t0 = time.perf_counter()
    r = run("courses", "list")
    dt = time.perf_counter() - t0
    assert r.exit_code == 0, (r.output, r.exception)
    assert dt < LIMIT_SECONDS, f"courses list: {dt * 1000:.0f} ms >= {int(LIMIT_SECONDS * 1000)} ms"


def test_nfr01_two_course_components_under_1s():
    t0 = time.perf_counter()
    for code in _codes[:2]:
        db.get_components(conn, code)
    dt = time.perf_counter() - t0
    assert dt < LIMIT_SECONDS, f"komponen 2 course: {dt * 1000:.0f} ms >= {int(LIMIT_SECONDS * 1000)} ms"
