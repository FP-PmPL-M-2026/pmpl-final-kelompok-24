"""Helper bersama antar modul command: guard course, note bobot, validator prompt."""
from typing import Callable

from .. import cli, db
from ..utils import console, AppError


def course_or_error(conn, code: str):
    """Ambil course atau raise AppError dengan saran courses list."""
    course = db.get_single_course(conn, code)
    if course is None:
        raise AppError(
            f"Course [cyan]{code}[/cyan] tidak ditemukan. "
            "Gunakan [cyan]courses list[/cyan] untuk melihat course yang terdaftar."
        )
    
    return course

def total_note(conn, code: str) -> None:
    """Note kalau total bobot komponen course tidak 100 (dipakai add/update/remove)."""
    total = sum(c.weight for c in db.get_components(conn, code))
    if total != 100:
        console.print(f"Note: total bobot [cyan]{code}[/cyan] sekarang [bold red]{total}%[/], bukan 100%.")


def weight_validator(remaining: int) -> Callable[[str], str | bool]:
    """Validator prompt bobot: bilangan bulat 0-100 dan tidak melebihi sisa."""
    def check(w) -> str | bool:
        if not w.isdigit():
            return "Bobot harus bilangan bulat."
        if not 0 <= int(w) <= 100:
            return "Bobot harus antara 0 dan 100."
        if int(w) > remaining:
            return f"Bobot melebihi sisa ({remaining}%)."
        
        return True
    
    return check


def count_validator(c) -> str | bool:
    """Validator prompt jumlah item: bilangan bulat minimal 1."""
    return "Jumlah item harus bilangan bulat minimal 1." if not c.isdigit() or int(c) < 1 else True


def score_validator(v) -> str | bool:
    """Validator prompt nilai: angka 0-100 (boleh desimal)."""
    return (
        "Nilai nya harus angka." if not v.replace(".", "", 1).isdigit()
        else "Nilai harus antara 0 dan 100." if not 0 <= float(v) <= 100
        else True
    )


def week_validator(max_week: int) -> Callable[[str], str | bool]:
    """Validator prompt nomor pertemuan: bilangan bulat 1 sampai max_week."""
    def check(w) -> str | bool:
        if not w.isdigit():
            return "Nomor pertemuan harus bilangan bulat."
        if not 1 <= int(w) <= max_week:
            return f"Nomor pertemuan harus antara 1 dan {max_week}."
        return True
    return check


def pick_course(conn, code: str | None, question: str = "Course yang mana?") -> str:
    """Code apa adanya; kalau kosong, combobox pencarian course (pre-fetch sekali, filter in-memory)."""
    if code:
        return code
    courses = db.list_courses(conn)
    if not courses:
        raise AppError("Belum ada course. Tambah dulu pakai [cyan]courses add[/cyan].")
    return cli.combobox(
        question,
        [(f"{c.code} {c.name}", c.code) for c in courses],
        placeholder="ex. SE, atau nama course",
    )


def pick_component(conn, code: str, name: str | None, question: str = "Komponen yang mana?") -> str:
    """Nama komponen apa adanya; kalau kosong, combobox daftar komponen course."""
    if name:
        return name
    comps = db.get_components(conn, code)
    if not comps:
        raise AppError(
            f"Belum ada komponen di [cyan]{code}[/cyan]. "
            f"Atur pakai [cyan]components setup {code}[/cyan]."
        )
    return cli.combobox(
        question,
        [(f"{c.name} {c.weight}% x{c.count}", c.name) for c in comps],
    )
