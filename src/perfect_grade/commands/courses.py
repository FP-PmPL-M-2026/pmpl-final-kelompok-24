"""Command group courses: add, list, update, remove."""
import typer

from typing import Annotated

from .. import db, cli
from ..utils import console, AppError, get_app_context, format_number, components_summary
from .components import components_setup
from .utils import course_or_error, pick_course


courses_app = typer.Typer(help="Add, list, update or delete courses.")


@courses_app.command("list")
def courses_list(ctx: typer.Context) -> None:
    app_ctx = get_app_context(ctx)
    courses = db.list_courses(app_ctx.conn)
    if not courses:
        console.print("Belum ada course. Tambah dulu pakai [cyan]courses add[/cyan].")
        return
    values = []
    for course in courses:
        comps = db.get_components(app_ctx.conn, course.code)
        values.append([
            course.code, course.name, format_number(course.target),
            components_summary(comps, course.code),
        ])
    cli.render_list(["Kode", "Nama Course", "Target", "Komponen"], values)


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

    if db.get_single_course(app_ctx.conn, code):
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
                else "Target harus antara 0 dan 100." if not 0 <= int(t) <= 100
                else True
            )
        ))

    with cli.spinner("Menambahkan course") as sp:
        db.add_course(app_ctx.conn, code, name, target)
        sp.succeed(f"Added course [cyan]({code}) {name}[/cyan]")

    if not cli.confirm("Lanjut set komponen penilaian?"):
        return
    components_setup(ctx, code)


@courses_app.command("update")
def courses_update(
    ctx: typer.Context,
    code: Annotated[str | None, typer.Argument(help="Course code. ex: SE")] = None,
    name: Annotated[str | None, typer.Option("--name", help="Course name baru.")] = None,
    target: Annotated[int | None, typer.Option("--target", help="Grade target baru. (0-100)", min=0, max=100)] = None,
) -> None:
    app_ctx = get_app_context(ctx)
    code = pick_course(app_ctx.conn, code, "Update course yang mana?")
    course = course_or_error(app_ctx.conn, code)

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
    code: Annotated[str | None, typer.Argument(help="Course code. ex: SE")] = None,
    force: Annotated[bool, typer.Option("--force", help="Skip confirmation.")] = False,
) -> None:
    app_ctx = get_app_context(ctx)
    code = pick_course(app_ctx.conn, code, "Hapus course yang mana?")
    course = course_or_error(app_ctx.conn, code)

    if not force:
        question = f"Hapus course [cyan]({course.code}) {course.name}[/cyan] beserta seluruh komponen dan nilai nya?"
        if not cli.confirm(question, default=False):
            console.print("Dibatalkan.")
            return

    with cli.spinner("Menghapus course") as sp:
        db.remove_course(app_ctx.conn, code)
        sp.succeed(f"Removed course [cyan]({course.code}) {course.name}[/cyan]")
