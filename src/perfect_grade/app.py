import typer

from typing import Annotated, Optional

from . import db, cli
from .utils import (
    console, AppError,
    AppContext, get_app_context,
    format_number, components_summary
)



app = typer.Typer()
courses_app = typer.Typer(help="Add, list, update or delete courses.")
components_app = typer.Typer(help="Setup, list, add, update or delete components of a course.")
app.add_typer(courses_app, name="courses")
app.add_typer(components_app, name="components")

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
                validate=lambda w: (
                    "Bobot harus bilangan bulat." if not w.isdigit()
                    else "Bobot harus antara 0 dan 100." if not 0 <= int(w) <= 100
                    else f"Bobot melebihi sisa ({100 - total}%)." if int(w) > 100 - total
                    else True
                ),
            ))

            count = int(cli.text(
                f"Jumlah item untuk [cyan]{name}[/cyan]?",
                placeholder="ex. 4 (tugas) atau 16 (pertemuan)",
                validate=lambda c: (
                    "Jumlah item harus bilangan bulat minimal 1." if not c.isdigit() or int(c) < 1
                    else True
                ),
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
    code: Annotated[str, typer.Argument(help="Course code. ex: SE")],
    name: Annotated[str | None, typer.Option("--name", help="Course name baru.")] = None,
    target: Annotated[int | None, typer.Option("--target", help="Grade target baru. (0-100)", min=0, max=100)] = None,
) -> None:
    app_ctx = get_app_context(ctx)
    course = db.get_single_course(app_ctx.conn, code)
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
    code: Annotated[str, typer.Argument(help="Course code. ex: SE")],
    force: Annotated[bool, typer.Option("--force", help="Skip confirmation.")] = False,
) -> None:
    app_ctx = get_app_context(ctx)
    course = db.get_single_course(app_ctx.conn, code)
    if course is None:
        raise AppError(f"Course [cyan]{code}[/cyan] tidak ditemukan. Gunakan [cyan]courses list[/cyan] untuk melihat course yang terdaftar.")

    if not force:
        question = f"Hapus course [cyan]({course.code}) {course.name}[/cyan] beserta seluruh komponen dan nilai nya?"
        if not cli.confirm(question, default=False):
            console.print("Dibatalkan.")
            return

    with cli.spinner("Menghapus course") as sp:
        db.remove_course(app_ctx.conn, code)
        sp.succeed(f"Removed course [cyan]({course.code}) {course.name}[/cyan]")


def _total_note(conn, code: str) -> None:
    """Note kalau total bobot komponen course tidak 100 (dipakai add/update/remove)."""
    total = sum(c.weight for c in db.get_components(conn, code))
    if total != 100:
        console.print(f"Note: total bobot [cyan]{code}[/cyan] sekarang [bold red]{total}%[/], bukan 100%.")


@components_app.command("list")
def components_list(
    ctx: typer.Context,
    code: Annotated[str, typer.Argument(help="Course code. ex: SE")],
) -> None:
    app_ctx = get_app_context(ctx)
    if db.get_single_course(app_ctx.conn, code) is None:
        raise AppError(f"Course [cyan]{code}[/cyan] tidak ditemukan. Gunakan [cyan]courses list[/cyan] untuk melihat course yang terdaftar.")

    comps = db.get_components(app_ctx.conn, code)
    if not comps:
        console.print(f"Belum ada komponen di [cyan]{code}[/cyan]. Atur pakai [cyan]components setup {code}[/cyan].")
        return
    values = [[c.name, f"{c.weight}%", str(c.count), c.kind] for c in comps]
    cli.render_list(["Nama", "Bobot", "Item", "Tipe"], values)


@components_app.command("add")
def components_add(
    ctx: typer.Context,
    code: Annotated[str, typer.Argument(help="Course code. ex: SE")],
    name: Annotated[str | None, typer.Option("--name", help="Component name. ex: Tugas")] = None,
    weight: Annotated[int | None, typer.Option("--weight", help="Bobot dalam persen (bilangan bulat).")] = None,
    count: Annotated[int | None, typer.Option("--count", help="Jumlah item.")] = None,
    kind: Annotated[str | None, typer.Option("--kind", help="score / attendance.")] = None,
) -> None:
    app_ctx = get_app_context(ctx)
    if db.get_single_course(app_ctx.conn, code) is None:
        raise AppError(f"Course [cyan]{code}[/cyan] tidak ditemukan. Gunakan [cyan]courses list[/cyan] untuk melihat course yang terdaftar.")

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
            validate=lambda w: (
                "Bobot harus bilangan bulat." if not w.isdigit()
                else "Bobot harus antara 0 dan 100." if not 0 <= int(w) <= 100
                else f"Bobot melebihi sisa ({remaining}%)." if int(w) > remaining
                else True
            ),
        ))
    if count is None:
        count = int(cli.text(
            f"Jumlah item untuk [cyan]{name}[/cyan]?",
            placeholder="ex. 4 (tugas) atau 16 (pertemuan)",
            validate=lambda c: (
                "Jumlah item harus bilangan bulat minimal 1." if not c.isdigit() or int(c) < 1
                else True
            ),
        ))
    if kind is None:
        kind = "attendance" if cli.confirm("Apakah komponen ini untuk hitung presensi (hadir/absen)?", default=False) else "score"

    with cli.spinner("Menambahkan komponen") as sp:
        added = db.add_component(app_ctx.conn, code, {"name": name, "weight": weight, "count": count, "kind": kind})
        sp.succeed(f"Added component [cyan]{added.name}[/cyan] di [cyan]{code}[/cyan] - {added.weight}% x{added.count} ({added.kind})")

    _total_note(app_ctx.conn, code)



@components_app.command("setup")
def components_setup(
    ctx: typer.Context,
    code: Annotated[str, typer.Argument(help="Course code. ex: SE")],
) -> None:
    app_ctx = get_app_context(ctx)
    course = db.get_single_course(app_ctx.conn, code)
    if course is None:
        raise AppError(f"Course [cyan]{code}[/cyan] tidak ditemukan. Gunakan [cyan]courses list[/cyan] untuk melihat course yang terdaftar.")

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
    code: Annotated[str, typer.Argument(help="Course code. ex: SE")],
    name: Annotated[str, typer.Option("--name", help="Component name. ex: Tugas")],
    weight: Annotated[int | None, typer.Option("--weight", help="Bobot baru dalam persen (bilangan bulat).")] = None,
    count: Annotated[int | None, typer.Option("--count", help="Jumlah item baru.")] = None,
    kind: Annotated[str | None, typer.Option("--kind", help="score / attendance.")] = None,
) -> None:
    app_ctx = get_app_context(ctx)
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
            validate=lambda c: (
                "Jumlah item harus bilangan bulat minimal 1." if not c.isdigit() or int(c) < 1
                else True
            ),
        ))
        kind = "attendance" if cli.confirm("Apakah komponen ini untuk hitung presensi (hadir/absen)?", default=False) else "score"

    with cli.spinner("Mengupdate komponen") as sp:
        updated = db.update_component(app_ctx.conn, code, name, weight=weight, count=count, kind=kind)
        sp.succeed(f"Updated component [cyan]{updated.name}[/cyan] di [cyan]{code}[/cyan] - {updated.weight}% x{updated.count} ({updated.kind})")

    _total_note(app_ctx.conn, code)


@components_app.command("remove")
def components_remove(
    ctx: typer.Context,
    code: Annotated[str, typer.Argument(help="Course code. ex: SE")],
    name: Annotated[str, typer.Option("--name", help="Component name. ex: Tugas")],
    force: Annotated[bool, typer.Option("--force", help="Skip confirmation.")] = False,
) -> None:
    app_ctx = get_app_context(ctx)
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

    _total_note(app_ctx.conn, code)




@app.command("add")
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
    course = db.get_single_course(app_ctx.conn, code)
    if course is None:
        raise AppError(f"Course [cyan]{code}[/cyan] tidak ditemukan. Gunakan [cyan]courses list[/cyan] untuk melihat course yang terdaftar.")
    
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
            validate=lambda v: (
                "Nilai nya harus angka." if not v.replace(".", "", 1).isdigit()
                else "Nilai harus antara 0 dan 100." if not 0 <= float(v) <= 100
                else True
            )
        )
    
    with cli.spinner("Mencatat nilai") as sp:
        added = db.add_score(app_ctx.conn, code, comp.name, {"title": title, "score": score, "is_estimate": estimate})
        est = " (est)" if added.is_estimate else ""
        sp.succeed(f"Added score [cyan]{added.title}[/cyan] - {format_number(added.score)}{est} di [cyan]{comp.name} ({code})[/cyan]")


@app.command("update")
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
            validate=lambda v: (
                "Nilai nya harus angka." if not v.replace(".", "", 1).isdigit()
                else "Nilai harus antara 0 dan 100." if not 0 <= float(v) <= 100
                else True
            )
        )
        title = cli.text("Judul baru?", default=current.title)
        estimate = 1 if cli.confirm("Tandai sebagai perkiraan?", default=current.is_estimate) else 0
    
    with cli.spinner("Mengupdate nilai") as sp:
        updated = db.update_score(app_ctx.conn, score_id, score=score, title=title,
                                  is_estimate=None if estimate is None else bool(estimate))
        est = " (est)" if updated.is_estimate else ""
        sp.succeed(f"Updated score [cyan]{updated.title}[/cyan] - {format_number(updated.score)}{est} (ID {updated.id})")


@app.command("remove")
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


@app.command("scores")
def scores_list(
    ctx: typer.Context,
    code: Annotated[str | None, typer.Argument(help="Filter by course code.")] = None,
) -> None:
    app_ctx = get_app_context(ctx)
    if code is not None and db.get_single_course(app_ctx.conn, code) is None:
        raise AppError(f"Course [cyan]{code}[/cyan] tidak ditemukan. Gunakan [cyan]courses list[/cyan] untuk melihat course yang terdaftar.")
    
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
