"""Command untuk mencatat presensi per pertemuan."""

import typer
from typing import Annotated

from .. import db, cli
from ..utils import console, AppError, get_app_context
from .utils import course_or_error, pick_course, week_validator


def attend(
    ctx: typer.Context,
    code: Annotated[str | None, typer.Argument(help="Course code. ex: IF")] = None,
    week: Annotated[int | None, typer.Argument(min=1, help="Nomor pertemuan. ex: 1")] = None,
) -> None:
    app_ctx = get_app_context(ctx)

    # Course kosong -> dipilih lewat combobox.
    code = pick_course(app_ctx.conn, code, "Presensi course yang mana?")

    # Memastikan course tersedia.
    course_or_error(app_ctx.conn, code)

    # Mencari komponen attendance.
    components = [
        comp for comp in db.get_components(app_ctx.conn, code)
        if comp.kind == "attendance"
    ]

    if not components:
        raise AppError(
            f"Belum ada komponen presensi di [cyan]{code}[/cyan]."
        )

    if len(components) > 1:
        raise AppError(
            f"Terdapat lebih dari satu komponen presensi di [cyan]{code}[/cyan]."
        )

    component = components[0]

    # Minggu kosong -> ditanyakan dengan validasi 1..jumlah item.
    if week is None:
        week = int(cli.text(
            f"Pertemuan ke berapa untuk [cyan]{component.name}[/cyan]?",
            placeholder=f"1-{component.count}",
            validate=week_validator(component.count),
        ))

    # Memastikan nomor pertemuan tidak melebihi jumlah item (week eksplisit).
    if week > component.count:
        raise AppError(
            f"Pertemuan maksimal untuk [cyan]{component.name}[/cyan] "
            f"adalah {component.count}."
        )

    # Meminta pengguna memilih status kehadiran.
    status = cli.select(
        f"Bagaimana status presensi pertemuan ke-{week}?",
        [
            ("Hadir", 100),
            ("Absen", 0),
        ],
    )

    title = f"P{week}"

    # Memeriksa apakah presensi minggu ini sudah pernah dicatat.
    scores = db.get_scores(app_ctx.conn, component.id)
    existing = next(
        (score for score in scores if score.title == title),
        None,
    )

    with cli.spinner("Menyimpan presensi") as sp:
        if existing is not None:
            db.update_score(
                app_ctx.conn,
                existing.id,
                score=status,
            )
            message = f"Updated presensi {title}: {'Hadir' if status == 100 else 'Absen'}"
        else:
            db.add_score(
                app_ctx.conn,
                code,
                component.name,
                {
                    "title": title,
                    "score": status,
                    "is_estimate": False,
                },
            )
            message = f"Added presensi {title}: {'Hadir' if status == 100 else 'Absen'}"

        sp.succeed(message)
