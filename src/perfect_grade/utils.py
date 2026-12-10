from typer import Context as TyperContext
from sqlite3 import Connection as SQLConnection
from dataclasses import dataclass
from typing import cast
from rich.console import Console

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