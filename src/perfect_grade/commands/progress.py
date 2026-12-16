"""Command progress: ringkasan antar course + detail satu course (FR-14..17).

Semua angka dari calc.progress(); modul ini cuma memetakan metrik ke tier
UI (ikon/warna) dan merender nya. Helper render khusus progress tinggal di
sini, bukan di commands/utils (hanya helper lintas command yang ke sana).
"""
import typer

from typing import Annotated

from rich.text import Text

from .. import calc, db
from ..utils import console, get_app_context, format_number
from .utils import course_or_error


# Ikon & warna per tier UI; tier diturunkan dari metrik calc lewat _tier().
ICON = {
    "safe": ("🎉", "bold green"),   # already secured
    "close": ("🔥", "cyan"),        # in progress, chance >= 50%
    "chase": ("🏃", "yellow"),      # in progress, 5% <= chance < 50%
    "dead": ("💀", "red"),          # not reachable / chance < 5%
    "empty": ("⚪", "dim"),         # belum ada nilai
    "thin": ("⌛", "dim"),          # ada data tapi < MIN_SAMPLES
}
FILL_COLOR = {"chase": "yellow", "dead": "red"}  # khusus yellow/red, bar fill ikut warna
BAR_CELLS = 40       # bar detail: 1 sel = 2.5%
OVERVIEW_CELLS = 20  # bar overview: 1 sel = 5%


def _pct(value: float) -> int:
    """Round down float number"""
    return int(value)


def _tier(p: calc.ProgressResult) -> str:
    """Petakan metrik calc ke tier UI (ikon/warna)."""
    if p.status == "not enough data":
        return "empty"
    if p.status == "thin":
        return "thin"
    if p.status == "already secured":
        return "safe"
    if p.status == "not reachable":
        return "dead"
    
    chance = p.chance
    if chance is not None and chance >= 0.50:
        return "close"
    if chance is not None and chance < 0.05:
        return "dead"
    
    return "chase"


def _overall(tiers: list[str]) -> str:
    aman = cooked = n_data = 0
    for tier in tiers:
        if tier == "empty":
            continue
        
        n_data += 1
        if tier in ("safe", "close"):
            aman += 1
        elif tier == "dead":
            cooked += 1
    
    if n_data == 0:
        return "empty"
    if cooked == 0 and aman / n_data >= 0.9:
        return "safe"
    if aman / n_data > 0.5:
        return "close"
    if cooked / n_data > 0.5:
        return "dead"
    
    return "chase"


def _segments(earned_pct: int, target: float, cells: int) -> list[tuple[str, int]]:
    """Segment builder untuk bar"""
    step = 100 / cells
    fill = min(cells, max(0, round(earned_pct / step)))
    mark = min(cells - 1, max(0, round(target / step)))
    
    segs: list[tuple[str, int]] = []
    for i in range(cells):
        kind = "mark" if i == mark else ("fill" if i < fill else "void")
        if segs and segs[-1][0] == kind:
            prev, n = segs[-1]
            segs[-1] = (kind, n + 1)
        else:
            segs.append((kind, 1))
    
    return segs


def _bar(earned_pct: int, target: float, cells: int, tier: str) -> Text:
    """Bar ██|██░░; fill kuning/merah hanya untuk chase/dead, sisanya polos."""
    chars = {"fill": "█", "void": "░", "mark": "│"}
    t = Text()
    for kind, n in _segments(earned_pct, target, cells):
        chunk = chars[kind] * n
        if kind == "fill" and tier in FILL_COLOR:
            t.append(chunk, style=FILL_COLOR[tier])
        else:
            t.append(chunk, style="dim" if kind != "fill" else "")
    
    return t


def _comp_bar(share_pct: float) -> Text:
    """Bar breakdown: isi = poin komponen yang sudah terkumpul dari 100,
    yaitu total nilai dibagi maksimal komponen (mis. 1 dari 16 item
    bernilai 100 -> 100/16 = 6.25), per 5%."""
    fill = min(OVERVIEW_CELLS, max(0, round(share_pct / 5)))
    t = Text("[")
    t.append("\u2014" * fill, style="bold")
    t.append(" " * (OVERVIEW_CELLS - fill) + "]")
    
    return t


def progress_cmd(
    ctx: typer.Context,
    code: Annotated[str | None, typer.Argument(help="Course code untuk detail. ex: SE")] = None,
) -> None:
    app_ctx = get_app_context(ctx)
    if code is None:
        _overview(app_ctx.conn)
        return
    
    course = course_or_error(app_ctx.conn, code)
    _detail(app_ctx.conn, course)


def _overview(conn) -> None:
    courses = db.list_courses(conn)
    if not courses:
        console.print("Belum ada course. Tambah dulu pakai [cyan]courses add[/cyan].")
        return
    
    rows = []
    for course in courses:
        comps = db.get_components(conn, course.code)
        scores = db.get_course_scores(conn, course.code)
        rows.append((course, calc.progress(comps, scores, course.target)))
    
    tiers = [_tier(p) for _, p in rows]
    _, color = ICON[_overall(tiers)]
    width = max(len(c.name) for c, _ in rows)
    
    head = Text()
    head.append("● ", style=color)
    head.append("Progress mu sejauh ini:", style="bold")
    console.print(head)
    console.print()
    
    for course, p in rows:
        tier = _tier(p)
        emoji, color = ICON[tier]
        earned_pct = _pct(p.earned)
        t = Text("  ")
        t.append(f"{course.name:<{width}}")
        t.append("  ")
        t.append(_bar(earned_pct, p.target, OVERVIEW_CELLS, tier))
        t.append("  ")
        if tier == "empty":
            t.append(f"{emoji} ", style=color)
            t.append("(belum ada data)", style="dim")
        else:
            t.append(f"{emoji} ")
            t.append(str(earned_pct), style=color)
            t.append(f"/{format_number(p.target)}%")
        console.print(t)
    
    console.print()


def _detail(conn, course) -> None:
    comps = db.get_components(conn, course.code)
    scores = db.get_course_scores(conn, course.code)
    p = calc.progress(comps, scores, course.target)
    tier = _tier(p)
    emoji, color = ICON[tier]
    earned_pct = _pct(p.earned)
    recorded = sum(c.recorded for c in p.components)
    total = sum(c.count for c in p.components)
    
    head = Text("")
    head.append("● ", style=color)
    head.append("Progress ")
    head.append(f"({course.code}) {course.name}", style="cyan")
    head.append(":")
    console.print(head)
    
    console.print(Text("\n  ").append_text(_bar(earned_pct, p.target, BAR_CELLS, tier)))
    
    left = Text("  ")
    if tier == "empty":
        left.append(f"{emoji} ", style=color)
        left.append("(belum ada data)", style="dim")
    else:
        left.append(f"{emoji} ")
        left.append(str(earned_pct), style=color)
        left.append(f"/{format_number(p.target)}%")
    right = f"{recorded}/{total}"
    pad = max(1, 2 + BAR_CELLS - left.cell_len - len(right))
    left.append(" " * pad + right, style="dim")
    console.print(left)
    
    console.print(f"\n Terkumpul    {earned_pct}% ({recorded}/{total} item)")
    if tier == "empty":
        console.print(" Sisa Target  [dim]\u2014[/dim]")
    elif tier == "thin":
        console.print(" Sisa Target  [dim]\u2014 (data belum cukup)[/dim]")
    elif tier == "safe":
        console.print(" Sisa Target  [dim](tidak ada 🎉)[/dim]")
    elif p.needed is None:
        console.print(" Sisa Target  [red]± ∞ rata-rata penilaian[/red]")
    else:
        tone = FILL_COLOR.get(tier, "")
        val = f"± {format_number(p.needed)} rata-rata penilaian"
        console.print(f" Sisa Target  [{tone}]{val}[/]" if tone else f" Sisa Target  {val}")
    
    if p.projected is not None and tier != "thin":
        console.print(f" Perkiraan    nilai akhir ~{format_number(p.projected)}")
    
    for comp in comps:
        summary = calc.attendance_summary(comp, scores)
        if summary is not None:
            hadir, absen = summary
            extra = "" if absen == 0 else f" ([red]{absen} absen[/red])"
            console.print(f" Presensi     {hadir}/{comp.count} hadir{extra}")
    
    console.print("\n Breakdown:")
    if not comps:
        console.print("  [dim](belum ada komponen)[/dim]")
        return
    
    width = max(len(prog.name) for prog in p.components)
    for prog, model in zip(p.components, comps):  # breakdown urutannya sama dgn comps
        cmean = calc.mean([s for s in scores if s.component_id == model.id])
        share = 100 * prog.earned / prog.weight  # poin terkumpul komponen, dari 100
        t = Text("  ")
        t.append(f"{prog.name:<{width}}")
        t.append(f"  ({prog.recorded}/{prog.count})".ljust(9))
        t.append(_comp_bar(share))
        t.append("  ")
        t.append(format_number(cmean) if cmean is not None else "\u2014")
        console.print(t)
    
    console.print()
