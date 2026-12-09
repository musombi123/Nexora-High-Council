import os
import subprocess
import sys
from pathlib import Path

from sqlalchemy import create_engine, inspect


def test_fresh_database_can_be_created_by_alembic_baseline(tmp_path):
    api_root = Path(__file__).resolve().parents[1]
    database_path = tmp_path / "fresh-council.sqlite"
    environment = os.environ.copy()
    environment["DATABASE_URL"] = f"sqlite:///{database_path.as_posix()}"
    result = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=api_root,
        env=environment,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr

    engine = create_engine(environment["DATABASE_URL"])
    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    assert "alembic_version" in tables
    assert "users" in tables
    assert "specialist_work_assignments" in tables
    assert "governance_notifications" in tables
    assert "notification_preferences" in tables
    assert "automation_policies" in tables
    assert "automation_job_runs" in tables
    assert "automation_policy_events" in tables
    assert "foundry_assignment_outbox" in tables
    assert "foundry_integration_cursors" in tables
    assert "foundry_integration_events" in tables
    engine.dispose()
