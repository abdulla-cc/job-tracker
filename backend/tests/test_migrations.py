"""Alembic migrations: fresh install, upgrading a pre-Alembic database, and no drift.

Each test runs migrate.py / alembic in a subprocess with its own DATABASE_URL,
because database.py reads the URL once at import time.
"""
import os
import sqlite3
import subprocess
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]


def run(args, db_path):
    env = {**os.environ, "DATABASE_URL": f"sqlite:///{db_path}"}
    return subprocess.run(
        [sys.executable, *args], cwd=BACKEND, env=env, capture_output=True, text=True
    )


def alembic(args, db_path):
    return run(["-m", "alembic", *args], db_path)


def version(db_path):
    with sqlite3.connect(db_path) as conn:
        return conn.execute("select version_num from alembic_version").fetchone()[0]


def test_fresh_database_gets_full_schema(tmp_path):
    db = tmp_path / "fresh.db"
    result = run(["migrate.py"], db)
    assert result.returncode == 0, result.stderr
    check = alembic(["check"], db)
    assert check.returncode == 0, check.stdout + check.stderr  # models == migrations


def test_pre_alembic_database_is_stamped_and_keeps_data(tmp_path):
    db = tmp_path / "legacy.db"
    # Build the schema the way the old create_all() startup did, with a row in it
    setup = run(
        ["-c", "import models; from sqlmodel import SQLModel; from database import engine; "
               "SQLModel.metadata.create_all(engine)"],
        db,
    )
    assert setup.returncode == 0, setup.stderr
    with sqlite3.connect(db) as conn:
        conn.execute(
            "insert into user (email, hashed_password, created_at) "
            "values ('old@example.com', 'x', '2026-01-01 00:00:00')"
        )

    first = run(["migrate.py"], db)
    assert first.returncode == 0, first.stderr
    assert "stamping baseline" in first.stdout
    second = run(["migrate.py"], db)  # every later deploy
    assert second.returncode == 0, second.stderr
    assert "stamping" not in second.stdout

    with sqlite3.connect(db) as conn:
        assert conn.execute("select email from user").fetchall() == [("old@example.com",)]
    assert alembic(["check"], db).returncode == 0


def test_downgrade_and_upgrade_round_trip(tmp_path):
    db = tmp_path / "trip.db"
    assert run(["migrate.py"], db).returncode == 0
    head = version(db)
    assert alembic(["downgrade", "base"], db).returncode == 0
    assert alembic(["upgrade", "head"], db).returncode == 0
    assert version(db) == head
