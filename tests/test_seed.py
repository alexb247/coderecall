"""seed.py must work against a database created before the archived column
existed — the case that broke: create_all never adds columns to existing
tables, so seeding an old database failed on insert until seed.py started
calling ensure_schema() itself. Runs in subprocesses so each step sees the
DATABASE_URL it is given, not the one this test session imported with."""
import os
import sqlite3
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]


def run_python(args, db_path):
    env = {**os.environ, "DATABASE_URL": f"sqlite:///{db_path}"}
    return subprocess.run(
        [sys.executable, *args], capture_output=True, text=True, env=env, cwd=REPO_ROOT
    )


def test_seed_migrates_a_pre_archived_column_database(tmp_path):
    db = tmp_path / "old.db"

    # build the current schema, then drop the archived column to recreate a
    # database from before that column shipped
    r = run_python(
        ["-c", "from app.database import Base, engine; import app.models; Base.metadata.create_all(engine)"],
        db,
    )
    assert r.returncode == 0, r.stderr
    con = sqlite3.connect(db)
    con.execute("ALTER TABLE problems DROP COLUMN archived")
    con.commit()
    con.close()

    r = run_python(["seed.py"], db)
    assert r.returncode == 0, r.stderr
    assert "Demo account ready" in r.stdout

    con = sqlite3.connect(db)
    columns = [row[1] for row in con.execute("PRAGMA table_info(problems)")]
    assert "archived" in columns
    seeded = con.execute("SELECT COUNT(*) FROM problems").fetchone()[0]
    con.close()
    assert seeded > 0


def test_seed_is_rerunnable(tmp_path):
    db = tmp_path / "fresh.db"
    for _ in range(2):
        r = run_python(["seed.py"], db)
        assert r.returncode == 0, r.stderr

    con = sqlite3.connect(db)
    users = con.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    first_run = con.execute("SELECT COUNT(*) FROM problems").fetchone()[0]
    con.close()
    assert users == 1  # re-running rebuilds the demo data, not a second account
    assert first_run > 0
