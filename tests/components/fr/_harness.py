"""Shared harness untuk FR tests: db terpisah, CliRunner, stub prompt interaktif."""
import atexit
import gc
import os
import tempfile
from unittest.mock import patch

from typer.testing import CliRunner

import perfect_grade.app as app_mod
from perfect_grade import cli as cli_mod, db
from perfect_grade.commands import components as components_mod
from perfect_grade.utils import AppError

runner = CliRunner()


def fresh_db(prefix: str) -> str:
    """File db terpisah di Temp; menolak keras kalau menunjuk ./grades.db user."""
    path = os.path.join(tempfile.gettempdir(), f"pg_test_{prefix}.db")
    assert os.path.abspath(path) != os.path.abspath("./grades.db")
    if os.path.exists(path):
        os.remove(path)
    return path

def cleanup(path: str) -> None:
    gc.collect()
    try:
        os.remove(path)
    except PermissionError:
        pass  # shell / shutdown membersihkan sisanya

def make_run(db_path: str):
    def run(*args):
        return runner.invoke(app_mod.app, ["--db", db_path, *args])
    return run

def session(prefix: str):
    """db test + runner + conn siap pakai; file db dibersihkan otomatis di akhir."""
    tmp = fresh_db(prefix)
    conn = db.connect(tmp)

    def _teardown():
        conn.close()
        cleanup(tmp)

    atexit.register(_teardown)
    return make_run(tmp), conn

def expect_ok(r, text: str) -> None:
    assert r.exit_code == 0, (r.exit_code, r.output)
    assert text in r.output, (text, r.output)

def expect_error(r, text: str) -> None:
    """AppError: exit 1, pesan ada di output atau di exception."""
    assert r.exit_code == 1, (r.exit_code, r.output)
    assert text in (r.output + str(r.exception or "")), (text, r.output, r.exception)

def expect_usage_error(r) -> None:
    """Validasi typer/click gagal: exit 2."""
    assert r.exit_code == 2, (r.exit_code, r.output)

def expect_app_error(fn, *args, text: str = "", **kw) -> None:
    """Panggil fn langsung (db level) dan pastikan AppError dengan pesan yang tepat."""
    try:
        fn(*args, **kw)
        raise AssertionError(f"expected AppError from {fn.__name__}{args}")
    except AppError as e:
        if text:
            assert text in e.message, (text, e.message)

def stub_confirm(value):
    return patch.object(cli_mod, "confirm", return_value=value)

def stub_text(*answers):
    return patch.object(cli_mod, "text", side_effect=list(answers))

def stub_combobox(*answers):
    return patch.object(cli_mod, "combobox", side_effect=list(answers))


def stub_select(*answers):
    return patch.object(cli_mod, "select", side_effect=list(answers))

def patch_collector(specs):
    """Collector interaktif tidak bisa jalan di non-tty -> patch dengan specs tetap."""
    return patch.object(components_mod, "_collect_components", lambda: specs)
