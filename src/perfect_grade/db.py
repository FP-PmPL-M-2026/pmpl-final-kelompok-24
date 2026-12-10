import sqlite3
from pathlib import Path

from .utils import AppError, CourseModel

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



def get_course(conn, code: str) -> CourseModel | None:
    cursor = conn.execute("SELECT code, name, target FROM courses WHERE code = ?", (code,))
    row = cursor.fetchone()
    return CourseModel(**dict(row)) if row else None

def add_course(conn, code: str, name: str, target: int) -> CourseModel:
    code = code.strip()
    name = name.strip()
    try:
        conn.execute(
            "INSERT INTO courses (code, name, target) VALUES (?, ?, ?)",
            (code, name, target),
        )
        conn.commit()
    except sqlite3.IntegrityError:
        raise AppError(f"Course ini sudah terdaftar. Gunakan kode lain atau [cyan]courses update {code}[/cyan] jika ingin mengupdate data course ini.")
    return CourseModel(code=code, name=name, target=target)

def list_courses(conn) -> list[CourseModel]:
    cursor = conn.execute("SELECT code, name, target FROM courses ORDER BY code")
    return [CourseModel(**dict(row)) for row in cursor.fetchall()]

def update_course(conn, code: str, name: str | None = None, target: int | None = None) -> CourseModel:
    course = get_course(conn, code)
    if course is None:
        raise AppError(
            f"Course [cyan]{code}[/cyan] belum terdaftar. "
            "Gunakan [cyan]courses add[/cyan] untuk menambahkannya."
        )
    if name is not None:
        name = name.strip()
        if not name:
            raise AppError("Nama course tidak boleh kosong.")
        conn.execute("UPDATE courses SET name = ? WHERE code = ?", (name, code))
    if target is not None:
        conn.execute("UPDATE courses SET target = ? WHERE code = ?", (target, code))
    conn.commit()
    return CourseModel(
        code=code,
        name=name if name is not None else course.name,
        target=target if target is not None else course.target,
    )

def remove_course(conn, code: str) -> bool:
    cursor = conn.execute("DELETE FROM courses WHERE code = ?", (code,))
    conn.commit()
    return cursor.rowcount > 0