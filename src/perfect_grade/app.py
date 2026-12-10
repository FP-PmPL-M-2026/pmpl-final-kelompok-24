import typer

from typing import Annotated, Optional

from . import db, cli
from .utils import console, AppError, AppContext, get_app_context

app = typer.Typer()
courses_app = typer.Typer(help="Add, list, update or delete courses.")
app.add_typer(courses_app, name="courses")

@app.callback()
def root(
    ctx: typer.Context,
    db_path: Annotated[
        str | None, 
        typer.Option("--db",
            help="Path ke SQLite database (default: ./grades.db).")
    ] = None
) -> None:
    ctx.obj = AppContext(conn=db.connect(db_path))

@courses_app.command("add")
def courses_add(
    ctx: typer.Context,
    code: Annotated[str | None, typer.Option("--code", help="Course code. ex: SE")] = None,
    name: Annotated[str | None, typer.Option("--name", help="Course name.")] = None,
    target: Annotated[int | None, typer.Option("--target", help="Grade target. (0-100)", min=0, max=100)] = None,
) -> None:
    app_ctx = get_app_context(ctx)
    
    if not code:
        code = cli.text(
            "Apa ID/kode course mu?", 
            placeholder="ex. SE (any short name, selama kode nya unik)", 
            validate=lambda c: len(c) > 0 or "Code is required."
        )

    if db.check_course(app_ctx.conn, code):
        raise AppError(f"Course ini sudah terdaftar. Gunakan kode lain atau [cyan]courses update {code}[/cyan] jika ingin mengupdate data course ini.")
    
    if not name:
        name = cli.text(
            "Apa nama course mu?", 
            placeholder="ex. Software Engineering",
            validate=lambda n: len(n) > 0 or "Name is required."
        )
    if not target:
        target = int(cli.text(
            "Berapa target nilai yang kamu incar?", 
            placeholder="0-100, ex. 85", 
            validate=lambda t: (
                "Target nya harus angka." if not t.replace(".", "", 1).isdigit()
                else "Target harus antara 0 dan 100." if not 0 <= float(t) <= 100
                else True
            )
        ))
    
    with cli.spinner("Menambahkan course") as sp:
        db.add_course(app_ctx.conn, code, name, target)
        sp.succeed(f"Added course [cyan]({code}) {name}[/cyan]")

    if not cli.confirm("Lanjut set grading components?"):
        return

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