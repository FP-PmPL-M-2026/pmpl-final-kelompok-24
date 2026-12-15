"""Command nilai frekuensi tinggi: add, update, remove, scores.

Semua hidup di root (bukan sub-group) biar pendek; registrasi ke root app
dilakukan di app.py lewat app.command("...")(fn).
"""
import typer

from typing import Annotated

from .. import db, cli
from ..utils import console, AppError, get_app_context, format_number
from .utils import course_or_error, score_validator


def add_score(
    ctx: typer.Context,
    code: Annotated[str | None, typer.Argument(help="Course code. ex: SE")] = None,
    component: Annotated[str | None, typer.Argument(help="Component name. ex: Tugas")] = None,
    title: Annotated[str | None, typer.Argument(help="Item title. ex: Tugas 1, ETS, P5")] = None,
    score: Annotated[str | None, typer.Argument(help="Nilai 0-100. ex: 85")] = None,
    estimate: Annotated[bool, typer.Option("--estimate", help="Tandai sebagai perkiraan.")] = False,
) -> None:
    app_ctx = get_app_context(ctx)
    if not code:
        code = cli.text(
            "Nilai ini untuk course apa?",
            placeholder="ex. SE",
            validate=lambda c: len(c) > 0 or "Code is required."
        )
    course = course_or_error(app_ctx.conn, code)
    
    if not component:
        component = cli.text(
            f"Nilai untuk [cyan]{course.name}[/cyan] masuk komponen mana?",
            placeholder="ex. Tugas, Kuis, ETS, EAS, Presensi",
            validate=lambda n: len(n) > 0 or "Component is required."
        )
    comp = db.get_single_component(app_ctx.conn, code, component)
    if comp is None:
        raise AppError(f"Komponen [cyan]{component}[/cyan] tidak ada di [cyan]{code}[/cyan]. Gunakan [cyan]components list {code}[/cyan] untuk melihat daftarnya.")
    
    if not title:
        title = cli.text(
            "Judul item nya?",
            placeholder="ex. Tugas 1, ETS, P5",
            validate=lambda t: len(t) > 0 or "Title is required."
        )
    if score is None:
        score = cli.text(
            f"Nilai untuk [cyan]{title}[/cyan]?",
            placeholder="0-100, ex. 85",
            validate=score_validator,
        )
    
    with cli.spinner("Mencatat nilai") as sp:
        added = db.add_score(app_ctx.conn, code, comp.name, {"title": title, "score": score, "is_estimate": estimate})
        est = " (est)" if added.is_estimate else ""
        sp.succeed(f"Added score [cyan]{added.title}[/cyan] - {format_number(added.score)}{est} di [cyan]{comp.name} ({code})[/cyan]")


def update_score(
    ctx: typer.Context,
    score_id: Annotated[int, typer.Argument(help="Score ID dari perintah scores.")],
    score: Annotated[str | None, typer.Option("--score", help="Nilai baru (0-100).")] = None,
    title: Annotated[str | None, typer.Option("--title", help="Judul baru.")] = None,
    estimate: Annotated[int | None, typer.Option("--estimate", help="0 = nilai asli, 1 = perkiraan.", min=0, max=1)] = None,
) -> None:
    app_ctx = get_app_context(ctx)
    current = db.get_single_score(app_ctx.conn, score_id)
    if current is None:
        raise AppError(f"Nilai dengan ID [cyan]{score_id}[/cyan] tidak ditemukan. Gunakan [cyan]scores[/cyan] untuk melihat ID yang terdaftar.")
    
    if score is None and title is None and estimate is None:
        score = cli.text(
            "Nilai baru?",
            default=format_number(current.score),
            validate=score_validator,
        )
        title = cli.text("Judul baru?", default=current.title)
        estimate = 1 if cli.confirm("Tandai sebagai perkiraan?", default=current.is_estimate) else 0
    
    with cli.spinner("Mengupdate nilai") as sp:
        updated = db.update_score(app_ctx.conn, score_id, score=score, title=title,
                                  is_estimate=None if estimate is None else bool(estimate))
        est = " (est)" if updated.is_estimate else ""
        sp.succeed(f"Updated score [cyan]{updated.title}[/cyan] - {format_number(updated.score)}{est} (ID {updated.id})")


def remove_score(
    ctx: typer.Context,
    score_id: Annotated[int, typer.Argument(help="Score ID dari perintah scores.")],
    force: Annotated[bool, typer.Option("--force", help="Skip confirmation.")] = False,
) -> None:
    app_ctx = get_app_context(ctx)
    current = db.get_single_score(app_ctx.conn, score_id)
    if current is None:
        raise AppError(f"Nilai dengan ID [cyan]{score_id}[/cyan] tidak ditemukan. Gunakan [cyan]scores[/cyan] untuk melihat ID yang terdaftar.")
    
    if not force:
        if not cli.confirm(f"Hapus nilai [cyan]{current.title}[/cyan] (ID {current.id})?", default=False):
            console.print("Dibatalkan.")
            return
    
    with cli.spinner("Menghapus nilai") as sp:
        db.remove_score(app_ctx.conn, score_id)
        sp.succeed(f"Removed score [cyan]{current.title}[/cyan] (ID {current.id})")


def scores_list(
    ctx: typer.Context,
    code: Annotated[str | None, typer.Argument(help="Filter by course code.")] = None,
) -> None:
    app_ctx = get_app_context(ctx)
    if code is not None:
        course_or_error(app_ctx.conn, code)
    
    rows = db.list_scores(app_ctx.conn, code)
    if not rows:
        scope = f" di [cyan]{code}[/cyan]" if code else ""
        console.print(f"Belum ada nilai tercatat{scope}. Catat pakai [cyan]add[/cyan].")
        return
    
    values = [
        [str(r["id"]), r["course_code"], r["component"], r["title"],
         format_number(r["score"]), "\u2713" if r["is_estimate"] else ""]
        for r in rows
    ]
    cli.render_list(["ID", "Course", "Komponen", "Judul", "Nilai", "Est."], values)
