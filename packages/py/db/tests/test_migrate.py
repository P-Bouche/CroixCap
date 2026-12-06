"""The in-process migration helpers behind the API's startup behavior (bug #20).

No live Postgres needed: the config is checked on disk, and the at-head probe is pointed at a
port nothing listens on, which must answer ``False`` without raising.
"""

import asyncio
from pathlib import Path

import env.db
from alembic.script import ScriptDirectory

from db.migrate import alembic_config, schema_at_head


def test_the_config_points_at_this_projects_migration_set() -> None:
    config = alembic_config()
    script_location = Path(config.get_main_option("script_location") or "")
    assert (script_location / "env.py").is_file()
    assert set(ScriptDirectory.from_config(config).get_heads())


def test_a_database_that_cannot_be_reached_is_not_at_head(monkeypatch) -> None:
    monkeypatch.setattr(
        env.db.env, "database_url", "postgresql+asyncpg://postgres:postgres@127.0.0.1:1/postgres"
    )
    assert asyncio.run(schema_at_head()) is False
