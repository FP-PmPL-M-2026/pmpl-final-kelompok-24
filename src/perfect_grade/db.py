import sqlite3
from pathlib import Path

from .utils import AppError

SCHEMA = """
CREATE TABLE IF NOT EXISTS courses (
    code   TEXT PRIMARY KEY,
    name   TEXT NOT NULL,
    target REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS components (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    course_code TEXT NOT NULL REFERENCES courses(code) ON DELETE CASCADE,
    name        TEXT NOT NULL,
    weight      INTEGER NOT NULL,
    count       INTEGER NOT NULL,
    kind        TEXT NOT NULL DEFAULT 'score',
    UNIQUE (course_code, name)
);

CREATE TABLE IF NOT EXISTS scores (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    component_id INTEGER NOT NULL REFERENCES components (id) ON DELETE CASCADE,
    title        TEXT NOT NULL,
    score        REAL NOT NULL,
    is_estimate  INTEGER NOT NULL DEFAULT 0,
    UNIQUE (component_id, title)
);
"""

def connect(path: str | None = None) -> sqlite3.Connection:
    conn: sqlite3.Connection
    
    try:
        conn = sqlite3.connect(Path(path or "./grades.db"))
    except sqlite3.OperationalError:
        raise AppError(
            "Aplikasi tidak dapat dibuka karena terjadi kesalahan (db_conn). " +
            (
                "Cek apakah path --db sudah valid dan coba lagi." 
                if path else "Silahkan coba lagi."
            )
        )

    try:
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.executescript(SCHEMA)
        
        return conn
    except sqlite3.OperationalError:
        raise AppError(
            "Aplikasi tidak dapat dibuka karena terjadi kesalahan (db_schema). " +
            "Silahkan coba lagi."
        )

def check_course(conn, code: str) -> bool:
    cursor = conn.execute("SELECT 1 FROM courses WHERE code = ?", (code,))
    return cursor.fetchone() is not None

def add_course(conn, code: str, name: str, target: int) -> dict:
    try:
        conn.execute(
            "INSERT INTO courses (code, name, target) VALUES (?, ?, ?)",
            (code.strip(), name.strip(), target),
        )
        conn.commit()
    except sqlite3.IntegrityError:
        raise AppError(f"Course ini sudah terdaftar. Gunakan kode lain atau [cyan]courses update {code}[/cyan] jika ingin mengupdate data course ini.")
    return {"code": code, "name": name, "target": target}