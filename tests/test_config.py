"""Startup configuration guards. These run the import in a subprocess so the
module-level checks fire in a clean interpreter, without disturbing the app
instance the API tests are using."""
import os
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
POSTGRES_URL = "postgres://user:pass@ep-example.neon.tech/coderecall"


def import_auth(env_overrides):
    env = {k: v for k, v in os.environ.items() if k not in ("SECRET_KEY", "DATABASE_URL")}
    env.update(env_overrides)
    return subprocess.run(
        [sys.executable, "-c", "import app.auth"],
        capture_output=True, text=True, env=env, cwd=REPO_ROOT,
    )


def test_postgres_without_secret_key_refuses_to_start():
    result = import_auth({"DATABASE_URL": POSTGRES_URL})
    assert result.returncode != 0
    assert "SECRET_KEY" in result.stderr


def test_postgres_with_secret_key_starts():
    result = import_auth({"DATABASE_URL": POSTGRES_URL, "SECRET_KEY": "s" * 48})
    assert result.returncode == 0, result.stderr


def test_sqlite_without_secret_key_keeps_dev_fallback(tmp_path):
    result = import_auth({"DATABASE_URL": f"sqlite:///{tmp_path}/dev.db"})
    assert result.returncode == 0, result.stderr
