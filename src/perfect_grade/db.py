import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from .utils import AppError, format_number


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

@dataclass
class ImportAction:
    """Satu baris CSV yang sudah dinilai db: aksi apa yang akan dijalankan."""
    rtype: str                  # course | component | score
    line: int                   # nomor baris di file (header = baris 1)
    action: str                 # add | skip | overwrite
    path: str                   # CS101 | CS101/Tugas | CS101/Tugas/T1
    detail: str                 # deskripsi perubahan untuk preview; "" bila sama
    code: str = ""
    name: str = ""              # nama course / komponen
    target: float | None = None
    weight: int | None = None
    count: int | None = None
    kind: str | None = None
    title: str | None = None
    score: float | None = None
    is_estimate: int = 0
    db_id: int | None = None    # id baris existing untuk skip / overwrite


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
    if added is None:  # additional check. harus nya mustahil. kalau none, gg sih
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
    if updated is None:  # additional check. harus nya mustahil. kalau none, gg sih
        raise AppError(f"Komponen [cyan]{name}[/cyan] tidak ada di [cyan]{course_code}[/cyan].")
    return updated




def _score_model(row) -> ScoreModel:
    data = dict(row)
    data["is_estimate"] = bool(data["is_estimate"])
    return ScoreModel(**data)

def _clean_score_value(value, label: str = "Nilai") -> float:
    """Validasi satu nilai: angka 0-100, balik sebagai float."""
    try:
        score = float(value)
    except (TypeError, ValueError):
        raise AppError(f"{label}: nilai harus angka.")
    
    if not 0 <= score <= 100:
        raise AppError(f"{label}: nilai harus antara 0 dan 100.")
    
    return score


def get_scores(conn, component_id: int) -> list[ScoreModel]:
    cursor = conn.execute(
        "SELECT id, component_id, title, score, is_estimate FROM scores "
        "WHERE component_id = ? ORDER BY id",
        (component_id,),
    )
    return [_score_model(row) for row in cursor.fetchall()]

def get_single_score(conn, score_id: int) -> ScoreModel | None:
    cursor = conn.execute(
        "SELECT id, component_id, title, score, is_estimate FROM scores WHERE id = ?",
        (score_id,),
    )
    row = cursor.fetchone()
    return _score_model(row) if row else None

def list_scores(conn, course_code: str | None = None) -> list[dict]:
    """Daftar nilai tercatat (join course + komponen) untuk `scores [CODE]`."""
    query = (
        "SELECT s.id, c.code AS course_code, comp.name AS component, "
        "s.title, s.score, s.is_estimate "
        "FROM scores s "
        "JOIN components comp ON comp.id = s.component_id "
        "JOIN courses c ON c.code = comp.course_code"
    )
    params: tuple = ()
    if course_code is not None:
        query += " WHERE c.code = ?"
        params = (course_code,)
    
    query += " ORDER BY c.code, comp.id, s.id"
    return [dict(row) for row in conn.execute(query, params).fetchall()]


def add_score(conn, course_code: str, component_name: str, spec: dict) -> ScoreModel:
    """Catat satu nilai pada komponen course (FR-09 / FR-10).

    spec: {"title", "score", "is_estimate"?}. Judul tidak boleh duplikat
    dalam satu komponen, slot komponen tidak boleh penuh (FR-11), dan
    komponen presensi hanya menerima 100 (hadir) atau 0 (absen).
    """
    if get_single_course(conn, course_code) is None:
        raise AppError(
            f"Course [cyan]{course_code}[/cyan] belum terdaftar. "
            "Gunakan [cyan]courses add[/cyan] untuk menambahkannya."
        )
    
    comp = get_single_component(conn, course_code, component_name)
    if comp is None:
        raise AppError(
            f"Komponen [cyan]{component_name}[/cyan] tidak ada di [cyan]{course_code}[/cyan]. "
            f"Gunakan [cyan]components list {course_code}[/cyan] untuk melihat daftarnya."
        )
    
    title = (spec.get("title") or "").strip()
    if not title:
        raise AppError("Judul nilai tidak boleh kosong.")
    
    score = _clean_score_value(spec.get("score"), f"Nilai {title}")
    
    recorded = get_scores(conn, comp.id)
    clash = next((s for s in recorded if s.title == title), None)
    if clash is not None:
        raise AppError(
            f"Nilai [cyan]{title}[/cyan] sudah tercatat di [cyan]{comp.name}[/cyan]. "
            f"Gunakan [cyan]update {clash.id}[/cyan] untuk mengubahnya."
        )
    
    if len(recorded) >= comp.count:
        raise AppError(
            f"Komponen [cyan]{comp.name}[/cyan] penuh ({len(recorded)}/{comp.count} nilai). "
            f"Gunakan [cyan]components update {course_code} --name {comp.name} --count <n>[/cyan] "
            "untuk menambah slot item nya."
        )
    
    if comp.kind == "attendance" and score not in (0, 100):
        raise AppError(f"Komponen presensi [cyan]{comp.name}[/cyan]: nilai harus 100 (hadir) atau 0 (absen).")
    
    cursor = conn.execute(
        "INSERT INTO scores (component_id, title, score, is_estimate) VALUES (?, ?, ?, ?)",
        (comp.id, title, score, int(bool(spec.get("is_estimate") or False))),
    )
    conn.commit()
    
    added = get_single_score(conn, cursor.lastrowid)
    if added is None:  # additional check. harus nya mustahil. kalau none, gg sih
        raise AppError(f"Nilai [cyan]{title}[/cyan] gagal tersimpan di [cyan]{comp.name}[/cyan].")
    
    return added


def update_score(
    conn, score_id: int, score=None, title: str | None = None,
    is_estimate: bool | None = None
) -> ScoreModel:
    """Ubah nilai / judul / tanda perkiraan satu entri berdasarkan ID (FR-12)."""
    current = get_single_score(conn, score_id)
    if current is None:
        raise AppError(
            f"Nilai dengan ID [cyan]{score_id}[/cyan] tidak ditemukan. "
            "Gunakan [cyan]scores[/cyan] untuk melihat ID yang terdaftar."
        )
    
    if score is None and title is None and is_estimate is None:
        raise AppError("Tidak ada yang diupdate. Berikan --score, --title, dan/atau --estimate.")
    
    new_title = current.title
    if title is not None:
        new_title = title.strip()
        if not new_title:
            raise AppError("Judul nilai tidak boleh kosong.")
        
        clash = next(
            (s for s in get_scores(conn, current.component_id)
             if s.id != current.id and s.title == new_title),
            None,
        )
        if clash is not None:
            raise AppError(
                f"Judul [cyan]{new_title}[/cyan] sudah dipakai nilai ID [cyan]{clash.id}[/cyan] "
                "di komponen yang sama."
            )
    
    new_score = current.score
    if score is not None:
        new_score = _clean_score_value(score, f"Nilai {new_title}")
        kind = conn.execute(
            "SELECT kind FROM components WHERE id = ?", (current.component_id,)
        ).fetchone()[0]
        if kind == "attendance" and new_score not in (0, 100):
            raise AppError("Komponen presensi: nilai harus 100 (hadir) atau 0 (absen).")
    
    new_estimate = current.is_estimate if is_estimate is None else bool(is_estimate)
    
    conn.execute(
        "UPDATE scores SET title = ?, score = ?, is_estimate = ? WHERE id = ?",
        (new_title, new_score, int(new_estimate), current.id),
    )
    conn.commit()
    
    updated = get_single_score(conn, current.id)
    if updated is None:  # additional check. harus nya mustahil. kalau none, gg sih
        raise AppError(f"Nilai dengan ID [cyan]{score_id}[/cyan] gagal diupdate.")
    
    return updated


def remove_score(conn, score_id: int) -> bool:
    """Hapus satu nilai tercatat berdasarkan ID."""
    cursor = conn.execute("DELETE FROM scores WHERE id = ?", (score_id,))
    conn.commit()
    return cursor.rowcount > 0


def _same_value(a: float, b: float) -> bool:
    """Dua nilai float dianggap sama bila bedanya di bawah presisi tampilan."""
    return abs(a - b) < 1e-9


def plan_import(conn, rows: list[dict]) -> list[ImportAction]:
    return _classify_import(conn, rows)


def _classify_import(conn, rows: list[dict]) -> list[ImportAction]:
    """Nilai dan bandingkan tiap baris dengan isi database (read-only)."""
    actions: list[ImportAction] = []
    courses: set[str] = set()
    comps: dict[tuple[str, str], dict] = {}  # (code, nama) -> info file + db

    for row in rows:
        n = row.get("_line", "?")
        rtype = (row.get("type") or "").strip().lower()
        code = (row.get("code") or "").strip()

        if rtype == "course":
            if not code:
                raise AppError(f"Baris {n}: kode course tidak boleh kosong.")
            if code in courses:
                raise AppError(f"Baris {n}: course [cyan]{code}[/cyan] muncul lebih dari satu kali di file.")
            name = (row.get("name") or "").strip()
            if not name:
                raise AppError(f"Baris {n}: nama course tidak boleh kosong.")
            target = _clean_score_value(row.get("target"), f"Baris {n}: target")

            existing = get_single_course(conn, code)
            if existing is None:
                action = "add"
                detail = f"'{name}', target {format_number(target)}"
            elif existing.name == name and _same_value(existing.target, target):
                action, detail = "skip", ""
            else:
                action = "overwrite"
                detail = (
                    f"'{existing.name}', target {format_number(existing.target)}"
                    f" -> '{name}', target {format_number(target)}"
                )

            actions.append(ImportAction(
                rtype="course", line=n, action=action, path=code, detail=detail,
                code=code, name=name, target=target,
            ))
            courses.add(code)

        elif rtype == "component":
            if not code:
                raise AppError(f"Baris {n}: kode course tidak boleh kosong.")
            if code not in courses:
                raise AppError(
                    f"Baris {n}: course [cyan]{code}[/cyan] belum ada di file; "
                    "taruh baris course nya sebelum komponen."
                )
            try:
                clean = _clean_component({
                    "name": row.get("component"), "weight": row.get("weight"),
                    "count": row.get("count"), "kind": row.get("kind"),
                })
            except AppError as exc:
                raise AppError(f"Baris {n}: {exc.message}")
            if (code, clean["name"]) in comps:
                raise AppError(
                    f"Baris {n}: komponen [cyan]{clean['name']}[/cyan] muncul "
                    f"lebih dari satu kali di [cyan]{code}[/cyan]."
                )

            existing = get_single_component(conn, code, clean["name"])
            db_titles: dict[str, tuple[float, int, int]] = {}
            if existing is not None:
                for s in conn.execute(
                    "SELECT id, title, score, is_estimate FROM scores WHERE component_id = ?",
                    (existing.id,),
                ):
                    db_titles[s["title"]] = (s["score"], s["is_estimate"], s["id"])
                used = len(db_titles)
            else:
                used = 0

            if existing is None:
                action = "add"
                detail = f"weight {clean['weight']}, {clean['count']}x, {clean['kind']}"
            elif (existing.weight == clean["weight"]
                    and existing.count == clean["count"] and existing.kind == clean["kind"]):
                action, detail = "skip", ""
            else:
                if clean["count"] < used:
                    raise AppError(
                        f"Baris {n}: komponen [cyan]{clean['name']}[/cyan] dipakai "
                        f"{used} skor; jumlah item tidak boleh turun di bawah itu."
                    )
                action = "overwrite"
                detail = (
                    f"weight {existing.weight}, {existing.count}x, {existing.kind}"
                    f" -> weight {clean['weight']}, {clean['count']}x, {clean['kind']}"
                )

            comps[(code, clean["name"])] = {
                "db_id": existing.id if existing else None,
                "count": clean["count"], "kind": clean["kind"],
                "titles": set(), "db_titles": db_titles,
            }
            actions.append(ImportAction(
                rtype="component", line=n, action=action,
                path=f"{code}/{clean['name']}", detail=detail,
                code=code, name=clean["name"],
                weight=clean["weight"], count=clean["count"], kind=clean["kind"],
                db_id=existing.id if existing else None,
            ))

        elif rtype == "score":
            comp_name = (row.get("component") or "").strip()
            title = (row.get("title") or "").strip()
            if not code:
                raise AppError(f"Baris {n}: kode course tidak boleh kosong.")
            info = comps.get((code, comp_name))
            if info is None:
                raise AppError(
                    f"Baris {n}: komponen [cyan]{comp_name}[/cyan] belum ada di file "
                    f"untuk [cyan]{code}[/cyan]; taruh baris component nya dulu."
                )
            if not title:
                raise AppError(f"Baris {n}: judul nilai tidak boleh kosong.")
            if title in info["titles"]:
                raise AppError(
                    f"Baris {n}: nilai [cyan]{title}[/cyan] muncul lebih dari "
                    f"satu kali di [cyan]{comp_name}[/cyan]."
                )
            occupied = len(info["titles"] | set(info["db_titles"]))
            if occupied >= info["count"]:
                raise AppError(
                    f"Baris {n}: komponen [cyan]{comp_name}[/cyan] penuh "
                    f"({info['count']} item)."
                )
            score = _clean_score_value(row.get("score"), f"Baris {n}: nilai {title}")
            if info["kind"] == "attendance" and score not in (0, 100):
                raise AppError(
                    f"Baris {n}: komponen presensi [cyan]{comp_name}[/cyan]: "
                    "nilai harus 100 (hadir) atau 0 (absen)."
                )
            estimate = (row.get("is_estimate") or "").strip()
            if estimate not in ("", "0", "1"):
                raise AppError(f"Baris {n}: is_estimate harus 0 atau 1.")
            est = int(estimate == "1")

            db_score = info["db_titles"].get(title)
            if db_score is None:
                action = "add"
                detail = format_number(score) + (" (estimasi)" if est else "")
            elif _same_value(db_score[0], score) and db_score[1] == est:
                action, detail = "skip", ""
            else:
                action = "overwrite"
                old = format_number(db_score[0]) + (" (estimasi)" if db_score[1] else "")
                new = format_number(score) + (" (estimasi)" if est else "")
                detail = f"{old} -> {new}"

            actions.append(ImportAction(
                rtype="score", line=n, action=action,
                path=f"{code}/{comp_name}/{title}", detail=detail,
                code=code, name=comp_name, title=title,
                score=score, is_estimate=est,
                db_id=db_score[2] if db_score else None,
            ))
            info["titles"].add(title)

        else:
            raise AppError(f"Baris {n}: type harus course, component, atau score.")

    return actions


def import_data(conn, rows: list[dict]) -> dict:
    try:
        actions = _classify_import(conn, rows)
        counts = _write_import(conn, actions)

        conn.commit()
    except Exception:
        conn.rollback()
        raise

    return counts

def _write_import(conn, actions: list[ImportAction]) -> dict:
    counts = {"courses": 0, "components": 0, "scores": 0}
    comps: dict[tuple[str, str], dict] = {}  # (code, nama) -> {id, count, kind}

    for a in actions:
        if a.rtype == "course":
            if a.action == "skip":
                continue
            try:
                if a.action == "add":
                    conn.execute(
                        "INSERT INTO courses (code, name, target) VALUES (?, ?, ?)",
                        (a.code, a.name, a.target),
                    )
                else:
                    conn.execute(
                        "UPDATE courses SET name = ?, target = ? WHERE code = ?",
                        (a.name, a.target, a.code),
                    )
            except sqlite3.IntegrityError:
                raise AppError(f"Baris {a.line}: course [cyan]{a.code}[/cyan] sudah terdaftar di database.")
            counts["courses"] += 1

        elif a.rtype == "component":
            if a.action == "add":
                try:
                    cursor = conn.execute(
                        "INSERT INTO components (course_code, name, weight, count, kind) "
                        "VALUES (?, ?, ?, ?, ?)",
                        (a.code, a.name, a.weight, a.count, a.kind),
                    )
                except sqlite3.IntegrityError:
                    raise AppError(
                        f"Baris {a.line}: komponen [cyan]{a.name}[/cyan] "
                        f"sudah ada di [cyan]{a.code}[/cyan]."
                    )
                comp_id = cursor.lastrowid
            else:  # skip / overwrite: id existing sudah dicatat saat klasifikasi
                comp_id = a.db_id
                if a.action == "overwrite":
                    conn.execute(
                        "UPDATE components SET weight = ?, count = ?, kind = ? WHERE id = ?",
                        (a.weight, a.count, a.kind, comp_id),
                    )
            comps[(a.code, a.name)] = {"id": comp_id, "count": a.count, "kind": a.kind}
            if a.action != "skip":
                counts["components"] += 1

        elif a.rtype == "score":
            if a.action == "skip":
                continue
            info = comps[(a.code, a.name)]
            if a.action == "add":
                conn.execute(
                    "INSERT INTO scores (component_id, title, score, is_estimate) "
                    "VALUES (?, ?, ?, ?)",
                    (info["id"], a.title, a.score, a.is_estimate),
                )
            else:
                conn.execute(
                    "UPDATE scores SET score = ?, is_estimate = ? WHERE id = ?",
                    (a.score, a.is_estimate, a.db_id),
                )
            counts["scores"] += 1

    return counts


def get_course_scores(conn, course_code: str) -> list[ScoreModel]:
    """Seluruh skor tercatat satu course (join components), untuk agregasi progress."""
    cursor = conn.execute(
        "SELECT s.id, s.component_id, s.title, s.score, s.is_estimate "
        "FROM scores s JOIN components c ON c.id = s.component_id "
        "WHERE c.course_code = ? ORDER BY s.id",
        (course_code,),
    )
    return [_score_model(row) for row in cursor.fetchall()]
