import typer

from typing import Annotated, Optional

from . import db, cli
from .utils import (
    console, AppError, 
    AppContext, get_app_context, 
    format_number, render_courses
)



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

    if db.get_course(app_ctx.conn, code):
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

@courses_app.command("list")
def courses_list(ctx: typer.Context) -> None:
    app_ctx = get_app_context(ctx)
    courses = db.list_courses(app_ctx.conn)
    if not courses:
        console.print("Belum ada course. Tambah dulu pakai [cyan]courses add[/cyan].")
        return
    console.print(render_courses(courses))

@courses_app.command("update")
def courses_update(
    ctx: typer.Context,
    code: str = typer.Argument(..., help="Course code. ex: SE"),
    name: Annotated[str | None, typer.Option("--name", help="Course name baru.")] = None,
    target: Annotated[int | None, typer.Option("--target", help="Grade target baru. (0-100)", min=0, max=100)] = None,
) -> None:
    app_ctx = get_app_context(ctx)
    course = db.get_course(app_ctx.conn, code)
    if course is None:
        raise AppError(f"Course [cyan]{code}[/cyan] tidak ditemukan. Gunakan [cyan]courses list[/cyan] untuk melihat course yang terdaftar.")

    if name is None and target is None:
        name = cli.text("Apa nama baru course mu?", default=course.name)
        target = int(cli.text(
            "Berapa target nilai yang kamu incar sekarang?",
            default=format_number(course.target),
            validate=lambda t: (
                "Target nya harus angka." if not t.replace(".", "", 1).isdigit()
                else "Target harus antara 0 dan 100." if not 0 <= float(t) <= 100
                else True
            )
        ))

    with cli.spinner("Mengupdate course") as sp:
        updated = db.update_course(app_ctx.conn, code, name=name, target=target)
        sp.succeed(f"Updated course [cyan]({updated.code}) {updated.name}[/cyan] - target {format_number(updated.target)}")

@courses_app.command("remove")
def courses_remove(
    ctx: typer.Context,
    code: str = typer.Argument(..., help="Course code. ex: SE"),
    force: Annotated[bool, typer.Option("--force", help="Skip confirmation.")] = False,
) -> None:
    app_ctx = get_app_context(ctx)
    course = db.get_course(app_ctx.conn, code)
    if course is None:
        raise AppError(f"Course [cyan]{code}[/cyan] tidak ditemukan. Gunakan [cyan]courses list[/cyan] untuk melihat course yang terdaftar.")

    if not force:
        question = f"Hapus course [cyan]({course.code}) {course.name}[/cyan] beserta seluruh komponen dan skor nya?"
        if not cli.confirm(question, default=False):
            console.print("Dibatalkan.")
            return

    with cli.spinner("Menghapus course") as sp:
        db.remove_course(app_ctx.conn, code)
        sp.succeed(f"Removed course [cyan]({course.code}) {course.name}[/cyan]")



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