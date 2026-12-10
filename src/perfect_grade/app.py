import typer

from sqlite3 import Connection as SQLConnection

from typing import Annotated, Optional

from . import db
from .utils import console, AppError



class AppContext(typer.Context):
    conn: SQLConnection

app = typer.Typer()
courses_app = typer.Typer(help="Add, list, update or delete courses.")
app.add_typer(courses_app, name="courses")

@app.callback()
def root(
    ctx: AppContext,
    db_path: Annotated[
        str | None, 
        typer.Option("--db",
            help="Path ke SQLite database (default: ./grades.db).")
    ] = None
) -> None:
    ctx.conn = db.connect(db_path)

@app.command()
def test(ctx: AppContext, name: Annotated[str, typer.Option("--name")]) -> None:
    if (name == "crash"): raise AppError("Crash!")
    console.print(f"Hello, {name}!")

def main() -> int:
    try:
        app()
        return 0

    except AppError as exc:
        console.print(f"[bold red]Error:[/] {exc}")
        return 1

    except Exception:
        console.print("[bold red]Unexpected internal error.[/]")
        raise