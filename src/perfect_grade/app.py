import typer

from typing import Annotated

from . import db
from .commands import attendance, components, courses, csv, progress, scores
from .utils import console, AppError, AppContext

app = typer.Typer()
app.add_typer(courses.courses_app, name="courses")
app.add_typer(components.components_app, name="components")

app.command("add")(scores.add_score)
app.command("update")(scores.update_score)
app.command("remove")(scores.remove_score)
app.command("scores")(scores.scores_list)
app.command("progress")(progress.progress_cmd)
app.command("attend")(attendance.attend)
app.command("export")(csv.export_csv)
app.command("import")(csv.import_csv)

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
