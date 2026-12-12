import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from .utils import AppError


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



def get_single_course(conn, code: str) -> CourseModel | None:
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
    course = get_single_course(conn, code)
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




def _whole_weight(value, label: str) -> int:
    """Validasi satu bobot komponen: bilangan bulat di atas 0, balik sebagai int."""
    try:
        weight = float(value)
    except (TypeError, ValueError):
        raise AppError(f"{label}: bobot harus bilangan bulat.")
    
    if not weight.is_integer():
        raise AppError(f"{label}: bobot harus bilangan bulat.")
    
    weight = int(weight)
    if weight <= 0:
        raise AppError(f"{label}: bobot harus di atas 0.")
    
    return weight


def get_components(conn, course_code: str) -> list[ComponentModel]:
    cursor = conn.execute(
        "SELECT id, course_code, name, weight, count, kind FROM components "
        "WHERE course_code = ? ORDER BY id",
        (course_code,),
    )
    return [ComponentModel(**dict(row)) for row in cursor.fetchall()]

def get_single_component(conn, course_code: str, name: str) -> ComponentModel | None:
    cursor = conn.execute(
        "SELECT id, course_code, name, weight, count, kind FROM components "
        "WHERE course_code = ? AND name = ?",
        (course_code, name),
    )
    row = cursor.fetchone()
    return ComponentModel(**dict(row)) if row else None

def delete_components(conn, course_code: str) -> int:
    """Hapus seluruh komponen course; nilai tercatat ikut lewat cascade."""
    cursor = conn.execute("DELETE FROM components WHERE course_code = ?", (course_code,))
    conn.commit()
    return cursor.rowcount

def _clean_component(spec) -> dict:
    """Validasi satu spec komponen -> dict bersih {name, weight, count, kind}."""
    name = (spec.get("name") or "").strip()
    if not name:
        raise AppError("Nama komponen tidak boleh kosong.")
    
    weight = _whole_weight(spec.get("weight"), f"Komponen {name}")
    count = spec.get("count")
    
    if count is None:
        raise AppError(f"Komponen {name}: jumlah item harus bilangan bulat.")
    
    try:
        count = int(count)
    except (TypeError, ValueError):
        raise AppError(f"Komponen {name}: jumlah item harus bilangan bulat.")
    
    if count < 1:
        raise AppError(f"Komponen {name}: jumlah item minimal 1.")
    
    kind = spec.get("kind") or "score"
    if kind not in ("score", "attendance"):
        raise AppError(f"Komponen {name}: kind harus score atau attendance.")
    
    return {"name": name, "weight": weight, "count": count, "kind": kind}


def set_components(conn, course_code: str, specs: list[dict]) -> list[ComponentModel]:
    """Ganti seluruh komponen course (nilai tercatat ikut terhapus).

    specs: list of {"name", "weight", "count", "kind"?}. Total bobot harus
    tepat 100 (FR-07), nama tidak boleh duplikat (FR-13). Semua perubahan
    di-commit sekaligus agar tidak ada data setengah jadi (FR-04).
    """
    if get_single_course(conn, course_code) is None:
        raise AppError(
            f"Course [cyan]{course_code}[/cyan] belum terdaftar. "
            "Gunakan [cyan]courses add[/cyan] untuk menambahkannya."
        )

    seen = set()
    cleaned = []
    total = 0
    for spec in specs:
        item = _clean_component(spec)
        name = item["name"]
        if name in seen:
            raise AppError(f"Komponen [cyan]{name}[/cyan] muncul lebih dari satu kali.")
        
        seen.add(name)
        cleaned.append(item)
        total += item["weight"]

    if total != 100:
        raise AppError(f"Total bobot komponen {total}%, harus tepat 100%.")

    conn.execute("DELETE FROM components WHERE course_code = ?", (course_code,))
    for spec in cleaned:
        conn.execute(
            "INSERT INTO components (course_code, name, weight, count, kind) "
            "VALUES (?, ?, ?, ?, ?)",
            (course_code, spec["name"], spec["weight"], spec["count"], spec["kind"]),
        )
    
    conn.commit()
    return get_components(conn, course_code)

def add_component(conn, course_code: str, spec: dict) -> ComponentModel:
    """Tambah satu komponen baru; total bobot course tidak boleh melebihi 100."""
    if get_single_course(conn, course_code) is None:
        raise AppError(
            f"Course [cyan]{course_code}[/cyan] belum terdaftar. "
            "Gunakan [cyan]courses add[/cyan] untuk menambahkannya."
        )
    
    clean = _clean_component(spec)
    name = clean["name"]
    
    if get_single_component(conn, course_code, name) is not None:
        raise AppError(
            f"Komponen [cyan]{name}[/cyan] sudah ada di [cyan]{course_code}[/cyan]. "
            f"Gunakan [cyan]components update {course_code} --name {name}[/cyan] untuk mengubahnya."
        )
    
    total = sum(c.weight for c in get_components(conn, course_code))
    if total + clean["weight"] > 100:
        raise AppError(
            f"Total bobot [cyan]{course_code}[/cyan] akan jadi {total + clean['weight']}%, "
            "tidak boleh melebihi 100. Kecilkan bobot komponen lain dulu pakai "
            f"[cyan]components update {course_code}[/cyan]."
        )
    
    conn.execute(
        "INSERT INTO components (course_code, name, weight, count, kind) "
        "VALUES (?, ?, ?, ?, ?)",
        (course_code, name, clean["weight"], clean["count"], clean["kind"]),
    )
    conn.commit()
    
    added = get_single_component(conn, course_code, name)
    if added is None:  # additonal check. harus nya mustahil. kalau none, gg sih
        raise AppError(f"Komponen [cyan]{name}[/cyan] gagal tersimpan di [cyan]{course_code}[/cyan].")
    
    return added


def remove_component(conn, course_code: str, name: str) -> bool:
    """Hapus satu komponen; nilai tercatat nya ikut lewat cascade."""
    cursor = conn.execute(
        "DELETE FROM components WHERE course_code = ? AND name = ?",
        (course_code, name),
    )
    conn.commit()
    return cursor.rowcount > 0


def update_component(
    conn, course_code: str, name: str, weight=None, count=None,
    kind: str | None = None
) -> ComponentModel:
    """Ubah bobot / jumlah item / kind satu komponen; nilai tercatat tetap aman."""
    comp = get_single_component(conn, course_code, name)
    if comp is None:
        raise AppError(
            f"Komponen [cyan]{name}[/cyan] tidak ada di [cyan]{course_code}[/cyan]. "
            f"Gunakan [cyan]components setup {course_code}[/cyan] untuk mengaturnya."
        )
    
    if weight is None and count is None and kind is None:
        raise AppError("Tidak ada yang diupdate. Berikan --weight, --count, dan/atau --kind.")

    new_weight = comp.weight if weight is None else _whole_weight(weight, f"Komponen {name}")
    new_count = comp.count

    if count is not None:
        try:
            new_count = int(count)
        except (TypeError, ValueError):
            raise AppError(f"Komponen {name}: jumlah item harus bilangan bulat.")

        if new_count < 1:
            raise AppError(f"Komponen {name}: jumlah item minimal 1.")

        recorded = conn.execute(
            "SELECT COUNT(*) FROM scores WHERE component_id = ?", (comp.id,)
        ).fetchone()[0]
        if new_count < recorded:
            raise AppError(
                f"Komponen {name}: jumlah item tidak boleh lebih kecil dari "
                f"{recorded} nilai yang sudah tercatat."
            )
    
    new_kind = kind if kind is not None else comp.kind
    if new_kind not in ("score", "attendance"):
        raise AppError(f"Komponen {name}: kind harus score atau attendance.")

    conn.execute(
        "UPDATE components SET weight = ?, count = ?, kind = ? WHERE id = ?",
        (new_weight, new_count, new_kind, comp.id),
    )
    conn.commit()

    updated = get_single_component(conn, course_code, name)
    if updated is None:  # additonal check. harus nya mustahil. kalau none, gg sih
        raise AppError(f"Komponen [cyan]{name}[/cyan] tidak ada di [cyan]{course_code}[/cyan].")
    return updated
