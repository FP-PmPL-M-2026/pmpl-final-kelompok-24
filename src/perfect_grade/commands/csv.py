import csv
import typer

from typing import Annotated

from .. import cli, db
from ..utils import console, AppError, get_app_context
from .utils import course_or_error

COLUMNS = ["type", "code", "name", "target", "component", "weight", "count",
           "kind", "title", "score", "is_estimate"]



def _cell(row: dict, key: str) -> str:
    value = row.get(key)
    return "" if value is None else str(value).strip()

def _read_rows(path: str) -> list[dict]:
    try:
        with open(path, newline="", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            fields = reader.fieldnames or []
            missing = [c for c in COLUMNS if c not in fields]
            if missing:
                raise AppError(
                    f"Header [cyan]{path}[/cyan] tidak lengkap; "
                    f"kolom {', '.join(missing)} tidak ada."
                )
            extra = [c for c in fields if c not in COLUMNS]
            if extra:
                raise AppError(
                    f"Header [cyan]{path}[/cyan] punya kolom tak dikenal: {', '.join(extra)}."
                )
            rows = []
            for i, row in enumerate(reader, start=2):
                if all(v is None or str(v).strip() == "" for v in row.values()):
                    continue 
                row["_line"] = i
                rows.append(row)
    except OSError:
        raise AppError(f"File [cyan]{path}[/cyan] tidak bisa dibaca.")

    if not rows:
        raise AppError(f"[cyan]{path}[/cyan] tidak ada data.")
    return rows

def export_csv(
    ctx: typer.Context,
    file: Annotated[str, typer.Argument(help="Path file CSV tujuan. ex: nilai.csv")],
    course: Annotated[str | None, typer.Option("--course", help="Export satu course saja.")] = None,
    scores: Annotated[bool, typer.Option("--scores", help="Ikutkan skor tercatat.")] = False,
) -> None:
    app_ctx = get_app_context(ctx)
    courses = db.list_courses(app_ctx.conn)
    if course is not None:
        course_or_error(app_ctx.conn, course)
        courses = [c for c in courses if c.code == course]
    if not courses:
        raise AppError("Belum ada course untuk diexport. Tambah dulu pakai [cyan]courses add[/cyan].")

    rows = []
    for c in courses:
        rows.append({"type": "course", "code": c.code, "name": c.name, "target": c.target,
                     "component": "", "weight": "", "count": "", "kind": "",
                     "title": "", "score": "", "is_estimate": ""})
        for comp in db.get_components(app_ctx.conn, c.code):
            rows.append({"type": "component", "code": c.code, "component": comp.name,
                         "weight": comp.weight, "count": comp.count, "kind": comp.kind,
                         "name": "", "target": "", "title": "", "score": "", "is_estimate": ""})
            if scores:
                for s in db.get_scores(app_ctx.conn, comp.id):
                    rows.append({"type": "score", "code": c.code, "component": comp.name,
                                 "title": s.title, "score": s.score,
                                 "is_estimate": int(s.is_estimate),
                                 "name": "", "target": "", "weight": "", "count": "", "kind": ""})

    with cli.spinner("Mengekspor data") as sp:
        try:
            with open(file, "w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=COLUMNS)
                writer.writeheader()
                writer.writerows(rows)
        except OSError:
            raise AppError(f"File [cyan]{file}[/cyan] tidak bisa ditulis.")

        n_comp = sum(1 for r in rows if r["type"] == "component")
        n_score = sum(1 for r in rows if r["type"] == "score")
        sp.succeed(
            f"Exported {len(courses)} course, {n_comp} komponen, {n_score} skor "
            f"ke [cyan]{file}[/cyan]"
        )

def import_csv(
    ctx: typer.Context,
    file: Annotated[str, typer.Argument(help="Path file CSV hasil export.")],
    force: Annotated[bool, typer.Option("--force",
        help="Lewati pengecekan, preview, dan konfirmasi; langsung impor.")] = False,
) -> None:
    app_ctx = get_app_context(ctx)
    rows = _read_rows(file)

    if not force:
        with cli.spinner("Mengecek data") as sp:
            actions = db.plan_import(app_ctx.conn, rows)
            sp.succeed("Cek data berhasil!")

        _print_preview(actions)

        if not cli.confirm("Impor data ke aplikasi?", default=False):
            console.print("Impor dibatalkan; tidak ada data yang diubah.")
            return

    with cli.spinner("Mengimpor data") as sp:
        counts = db.import_data(app_ctx.conn, rows)
        sp.succeed(
            f"Imported {counts['courses']} course, {counts['components']} komponen, "
            f"{counts['scores']} skor dari [cyan]{file}[/cyan]"
        )


def _print_preview(actions: list[db.ImportAction]) -> None:
    """Tabel isi file + aksi tiap baris (+ baru, = sama, ~ override)."""
    marks = {"add": "+", "skip": "=", "overwrite": "~"}
    values = [[marks[a.action], str(a.line), a.rtype, _preview_cell(a)]
              for a in actions]
    cli.render_list(["Aksi", "Baris", "Tipe", "Isi"], values)

    n_add = sum(1 for a in actions if a.action == "add")
    n_skip = sum(1 for a in actions if a.action == "skip")
    n_over = sum(1 for a in actions if a.action == "overwrite")
    console.print(
        f"Ringkasan: {n_add} baru (+), {n_skip} sama (=), "
        f"{n_over} override (~) dari {len(actions)} baris."
    )


def _preview_cell(a: db.ImportAction) -> str:
    if a.action == "skip":
        return f"{a.path} (sudah sama di database)"
    if a.detail:
        return f"{a.path} \u2014 {a.detail}"
    return a.path
