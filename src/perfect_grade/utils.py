from typer import Context as TyperContext
from sqlite3 import Connection as SQLConnection

from rich.console import Console
from rich.table import Table

from dataclasses import dataclass
from typing import Literal, cast

console = Console()

class AppError(Exception):
    def __init__(self, message: str):
        self.message = message
        super().__init__(message)



@dataclass
class AppContext:
    conn: SQLConnection

def get_app_context(ctx: TyperContext) -> AppContext:
    return cast(AppContext, ctx.obj)



def format_number(value) -> str:
    """Show 75.0 as 75 and 67.5 as 67.5."""
    text = f"{value:.2f}".rstrip("0").rstrip(".")
    return text or "0"



@dataclass
class CourseModel:
    code: str
    name: str
    target: float

@dataclass
class ComponentModel:
    id: int
    course_code: str
    name: str
    weight: int
    count: int
    kind: Literal["score", "attendance"] = "score"

@dataclass
class ScoreModel:
    id: int
    component_id: int
    title: str
    score: float
    is_estimate: bool

def render_courses(courses: list[CourseModel]) -> Table:
    table = Table(show_header=True, header_style="bold")
    table.add_column("code", style="cyan", no_wrap=True)
    table.add_column("name")
    table.add_column("target", justify="right")
    for course in courses:
        table.add_row(course.code, course.name, format_number(course.target))
    return table