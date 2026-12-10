from rich.console import Console

console = Console()

class AppError(Exception):
    def __init__(self, message: str):
        self.message = message
        super().__init__(message)