"""Alembic migrations create every table the models use.

Tests build their database with create_all, so a model added without a migration passes every
other test and only breaks on a real database (`no such table: ...` after `alembic upgrade head`).
"""

import os
import subprocess
import sys
from pathlib import Path

import sqlalchemy as sa

from app.db import Base

BACKEND = Path(__file__).resolve().parents[1]


def test_alembic_head_creates_every_model_table(tmp_path):
    url = f"sqlite:///{tmp_path / 'migrated.db'}"
    run = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=BACKEND, env={**os.environ, "DATABASE_URL": url}, capture_output=True, text=True,
    )
    assert run.returncode == 0, run.stderr[-2000:]
    tables = set(sa.inspect(sa.create_engine(url)).get_table_names())
    missing = set(Base.metadata.tables) - tables
    assert not missing, f"Tables without a migration: {sorted(missing)}"
