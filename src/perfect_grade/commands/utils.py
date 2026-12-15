"""Helper bersama antar modul command: guard course, note bobot, validator prompt."""
from typing import Callable

from .. import db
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
