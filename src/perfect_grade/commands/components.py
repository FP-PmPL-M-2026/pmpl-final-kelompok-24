"""Command group components: setup, list, add, update, remove."""
import typer

from typing import Annotated

from .. import db, cli
from ..utils import console, AppError, get_app_context, format_number
from .utils import (
    count_validator, course_or_error, pick_component, pick_course, total_note, weight_validator,
)


components_app = typer.Typer(help="Setup, list, add, update or delete components of a course.")


def _collect_components() -> list[dict]:
    """Tanya komponen sampai total bobot tepat 100%, lalu minta konfirmasi."""
    while True:
        specs = []
        total = 0
        while True:
            label = "Nama komponen pertama?" if not specs else "Nama komponen berikutnya?"
            name = cli.text(label, placeholder="ex. Tugas, Kuis, ETS, EAS, Presensi")
            name = name.strip()
            if not name:
                console.print(f"Total baru [bold red]{total}%[/], harus tepat [cyan]100%[/] dulu.")
                continue

            if any(str(s["name"]).casefold() == name.casefold() for s in specs):
                console.print(f"Komponen [cyan]{name}[/cyan] sudah ada, pakai nama lain.")
                continue

            weight = int(cli.text(
                f"Bobot [cyan]{name}[/cyan] dalam persen? (sisa {100 - total})",
                placeholder="bilangan bulat, ex. 40",
                validate=weight_validator(100 - total),
            ))

            count = int(cli.text(
                f"Jumlah item untuk [cyan]{name}[/cyan]?",
                placeholder="ex. 4 (tugas) atau 16 (pertemuan)",
                validate=count_validator,
            ))
            kind = "attendance" if cli.confirm("Apakah komponen ini untuk hitung presensi (hadir/absen)?", default=False) else "score"

            specs.append({"name": name, "weight": weight, "count": count, "kind": kind})
            total += weight
            console.print(f"Added: {name} x{count} [dim]-[/dim] [cyan]{weight}[/cyan]%")
            console.print(f"Total: {total}% [dim]-[/dim] Sisa: [bold]{100 - total}%[/bold]\n")

            if total == 100:
                break

        console.print("[green]\u25cf[/green] Hasil komponen:")
        for spec in specs:
            kind_text = "([green]attendance[/green])" if spec["kind"] == "attendance" else "(score)"
            console.print(f"  {spec['name']} x{spec['count']} {kind_text} - [cyan]{spec['weight']}%[/cyan]")

        console.print("");
        if cli.confirm("Apakah komponen sudah benar?", default=True):
            return specs
        console.print("Oke, ulangi dari awal.\n")


@components_app.command("list")
def components_list(
    ctx: typer.Context,
    code: Annotated[str | None, typer.Argument(help="Course code. ex: SE")] = None,
) -> None:
    app_ctx = get_app_context(ctx)
    code = pick_course(app_ctx.conn, code, "Lihat komponen course yang mana?")
    course_or_error(app_ctx.conn, code)

    comps = db.get_components(app_ctx.conn, code)
    if not comps:
        console.print(f"Belum ada komponen di [cyan]{code}[/cyan]. Atur pakai [cyan]components setup {code}[/cyan].")
        return
    filled: dict[int, int] = {}
    for s in db.get_course_scores(app_ctx.conn, code):
        filled[s.component_id] = filled.get(s.component_id, 0) + 1

    values = [
        [c.name, f"{c.weight}%", str(c.count),
         f"{format_number(filled.get(c.id, 0) / c.count * 100)}%", c.kind]
        for c in comps
    ]
    cli.render_list(["Nama", "Bobot", "Item", "Terisi", "Tipe"], values)


@components_app.command("add")
def components_add(
    ctx: typer.Context,
    code: Annotated[str | None, typer.Argument(help="Course code. ex: SE")] = None,
    name: Annotated[str | None, typer.Option("--name", help="Component name. ex: Tugas")] = None,
    weight: Annotated[int | None, typer.Option("--weight", help="Bobot dalam persen (bilangan bulat).")] = None,
    count: Annotated[int | None, typer.Option("--count", help="Jumlah item.")] = None,
    kind: Annotated[str | None, typer.Option("--kind", help="score / attendance.")] = None,
) -> None:
    app_ctx = get_app_context(ctx)
    code = pick_course(app_ctx.conn, code, "Komponen baru untuk course yang mana?")
    course_or_error(app_ctx.conn, code)

    remaining = 100 - sum(c.weight for c in db.get_components(app_ctx.conn, code))
    if not name:
        name = cli.text(
            "Apa nama komponen barunya?",
            placeholder="ex. Tugas, Kuis, ETS, EAS, Presensi",
            validate=lambda n: len(n) > 0 or "Name is required."
        )
    if db.get_single_component(app_ctx.conn, code, name) is not None:
        raise AppError(
            f"Komponen [cyan]{name}[/cyan] sudah ada di [cyan]{code}[/cyan]. "
            f"Gunakan [cyan]components update {code} --name {name}[/cyan] untuk mengubahnya."
        )

    if weight is None:
        weight = int(cli.text(
            f"Bobot [cyan]{name}[/cyan] dalam persen? (sisa {remaining})",
            placeholder="bilangan bulat, ex. 40",
            validate=weight_validator(remaining),
        ))
    if count is None:
        count = int(cli.text(
            f"Jumlah item untuk [cyan]{name}[/cyan]?",
            placeholder="ex. 4 (tugas) atau 16 (pertemuan)",
            validate=count_validator,
        ))
    if kind is None:
        kind = "attendance" if cli.confirm("Apakah komponen ini untuk hitung presensi (hadir/absen)?", default=False) else "score"

    with cli.spinner("Menambahkan komponen") as sp:
        added = db.add_component(app_ctx.conn, code, {"name": name, "weight": weight, "count": count, "kind": kind})
        sp.succeed(f"Added component [cyan]{added.name}[/cyan] di [cyan]{code}[/cyan] - {added.weight}% x{added.count} ({added.kind})")

    total_note(app_ctx.conn, code)


@components_app.command("setup")
def components_setup(
    ctx: typer.Context,
    code: Annotated[str | None, typer.Argument(help="Course code. ex: SE")] = None,
) -> None:
    app_ctx = get_app_context(ctx)
    code = pick_course(app_ctx.conn, code, "Setup komponen course yang mana?")
    course = course_or_error(app_ctx.conn, code)

    existing = db.get_components(app_ctx.conn, code)
    if existing:
        console.print(f"Komponen [cyan]{code}[/cyan] saat ini:")
        for comp in existing:
            console.print(f"  [cyan]{comp.name}[/cyan] {comp.weight}% x{comp.count} ({comp.kind})")
        console.print("Setup ulang akan mengganti komponen dan [bold red]menghapus[/] seluruh data nilai.")
        if not cli.confirm("Lanjutkan?", default=False):
            console.print("Dibatalkan.")
            return

    specs = _collect_components()
    with cli.spinner("Menyimpan komponen") as sp:
        saved = db.set_components(app_ctx.conn, course.code, specs)
        sp.succeed(f"Saved {len(saved)} components for [cyan]{course.code} ({course.name})[/cyan]")


@components_app.command("update")
def components_update(
    ctx: typer.Context,
    code: Annotated[str | None, typer.Argument(help="Course code. ex: SE")] = None,
    name: Annotated[str | None, typer.Option("--name", help="Component name. ex: Tugas")] = None,
    weight: Annotated[int | None, typer.Option("--weight", help="Bobot baru dalam persen (bilangan bulat).")] = None,
    count: Annotated[int | None, typer.Option("--count", help="Jumlah item baru.")] = None,
    kind: Annotated[str | None, typer.Option("--kind", help="score / attendance.")] = None,
) -> None:
    app_ctx = get_app_context(ctx)
    code = pick_course(app_ctx.conn, code, "Update komponen di course yang mana?")
    course_or_error(app_ctx.conn, code)
    name = pick_component(app_ctx.conn, code, name, "Update komponen yang mana?")
    current = db.get_single_component(app_ctx.conn, code, name)
    if current is None:
        raise AppError(f"Komponen [cyan]{name}[/cyan] tidak ada di [cyan]{code}[/cyan]. Gunakan [cyan]components setup {code}[/cyan] untuk mengaturnya.")

    if weight is None and count is None and kind is None:
        weight = int(cli.text(
            f"Bobot baru untuk [cyan]{name}[/cyan]? (dalam persen)",
            default=str(current.weight),
            validate=lambda w: (
                "Bobot harus bilangan bulat 1-100." if not w.isdigit() or not 1 <= int(w) <= 100
                else True
            ),
        ))
        count = int(cli.text(
            "Jumlah item baru?",
            default=str(current.count),
            validate=count_validator,
        ))
        kind = "attendance" if cli.confirm("Apakah komponen ini untuk hitung presensi (hadir/absen)?", default=False) else "score"

    with cli.spinner("Mengupdate komponen") as sp:
        updated = db.update_component(app_ctx.conn, code, name, weight=weight, count=count, kind=kind)
        sp.succeed(f"Updated component [cyan]{updated.name}[/cyan] di [cyan]{code}[/cyan] - {updated.weight}% x{updated.count} ({updated.kind})")

    total_note(app_ctx.conn, code)


@components_app.command("remove")
def components_remove(
    ctx: typer.Context,
    code: Annotated[str | None, typer.Argument(help="Course code. ex: SE")] = None,
    name: Annotated[str | None, typer.Option("--name", help="Component name. ex: Tugas")] = None,
    force: Annotated[bool, typer.Option("--force", help="Skip confirmation.")] = False,
) -> None:
    app_ctx = get_app_context(ctx)
    code = pick_course(app_ctx.conn, code, "Hapus komponen di course yang mana?")
    course_or_error(app_ctx.conn, code)
    name = pick_component(app_ctx.conn, code, name, "Hapus komponen yang mana?")
    comp = db.get_single_component(app_ctx.conn, code, name)
    if comp is None:
        raise AppError(f"Komponen [cyan]{name}[/cyan] tidak ada di [cyan]{code}[/cyan]. Gunakan [cyan]components setup {code}[/cyan] untuk setup.")

    if not force:
        question = f"Hapus komponen [cyan]({code}) {comp.name}[/cyan] beserta seluruh data nilai?"
        if not cli.confirm(question, default=False):
            console.print("Dibatalkan.")
            return

    with cli.spinner("Menghapus komponen") as sp:
        db.remove_component(app_ctx.conn, code, comp.name)
        sp.succeed(f"Removed component [cyan]{comp.name}[/cyan] di [cyan]{code}[/cyan]")

    total_note(app_ctx.conn, code)
