from typer import Context as TyperContext
from sqlite3 import Connection as SQLConnection

from rich.console import Console

from dataclasses import dataclass
from typing import cast

console = Console()

class AppError(Exception):
    def __init__(self, message: str):
        self.message = message
        super().__init__(message)



@dataclass
class AppContext:
    conn: SQLConnection

def get_app_context(ctx: TyperContext) -> AppContext:
    return cast(AppContext, ctx.obj)



def format_number(value) -> str:
    """Show 75.0 as 75 and 67.5 as 67.5."""
    text = f"{value:.2f}".rstrip("0").rstrip(".")
    return text or "0"



def components_summary(comps, code: str) -> str:
    """Ringkasan komponen satu course untuk kolom list, ex: Tugas 40% x4."""
    return ", ".join(f"{c.name} {c.weight}% x{c.count}" for c in comps) \
        or f"(belum ada data)"