"""Open two interactive CLI sessions on one disposable MySQL database."""

import os
import subprocess
import sys
from concurrent.futures import Future
from contextlib import closing, contextmanager
from pathlib import Path
from threading import Thread
from uuid import uuid4

ASSETS = Path(__file__).resolve().parent
CORE = ASSETS.parent / "core"
core_source = str(CORE / "src")
if core_source not in sys.path:
    sys.path.insert(0, core_source)

from database import connector


def open_panel(schema, panel):
    return subprocess.Popen(
        ["conhost.exe", "powershell.exe", "-NoProfile", "-File",
         str(ASSETS / "Run-Competition.ps1"), "-Panel", str(panel)],
        cwd=ASSETS.parent, env={**os.environ, "MYSQL_DATABASE": schema, "CINEMA_PYTHON": sys.executable},
        creationflags=subprocess.CREATE_NEW_CONSOLE,
    )


@contextmanager
def trial_schema():
    schema = "cinema_trial_" + uuid4().hex
    db = connector()
    if db is None:
        raise RuntimeError("Could not connect to MySQL.")
    with closing(db), db.cursor(buffered=True) as cursor:
        db.autocommit = True
        cursor.execute(f"CREATE DATABASE `{schema}` CHARACTER SET utf8mb4")
        try:
            db.database = schema
            for filename in ("schema.sql", "data.sql"):
                cursor.execute((CORE / filename).read_text(encoding="utf-8"))
                while cursor.nextset():
                    pass
            yield schema
        finally:
            db.ping(reconnect=True)
            cursor.execute(f"DROP DATABASE `{schema}`")


def run_sessions(ready):
    try:
        with trial_schema() as schema:
            panels = []
            try:
                for panel in (1, 2):
                    panels.append(open_panel(schema, panel))
                ready.set_result(None)
            finally:
                for panel in panels:
                    panel.wait()
    except Exception as error:
        if ready.done():
            raise
        ready.set_exception(error)


def launch_terminals():
    ready = Future()
    Thread(target=run_sessions, args=(ready,), name="cinema-trial").start()
    ready.result()


if __name__ == "__main__":
    launch_terminals()
