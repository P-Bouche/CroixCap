"""Run or verify this project's Alembic migrations from inside a running process.

The API applies them at startup in dev and only checks them in production (bug #20); the CLI's
``migrations`` command drives the same set through ``alembic upgrade heads``. ``heads``, not
``head``: each table-owning capability ships its baseline as an independent branch, so the set
may have several heads.
"""

from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from env.db import env
from sqlalchemy import pool, text
from sqlalchemy.ext.asyncio import create_async_engine


def alembic_config() -> Config:
    """An Alembic config for this project's migration set, resolvable from any process cwd."""
    # <project>/src/db/migrate.py -> <project>
    project = Path(__file__).resolve().parents[2]
    config = Config(str(project / "alembic.ini"))
    # script_location and prepend_sys_path are relative to the db project in alembic.ini,
    # but Alembic resolves them against the process cwd, which is not that project here.
    config.set_main_option("script_location", str(project / "src" / "db" / "migrations"))
    config.set_main_option("prepend_sys_path", str(project / "src"))
    return config


def upgrade_heads() -> None:
    """Apply every migration branch up to ``heads``. Blocks; migrations/env.py runs its own asyncio.run."""
    command.upgrade(alembic_config(), "heads")


async def schema_at_head() -> bool:
    """Whether the database's recorded Alembic revisions are exactly the migration set's heads.

    Never raises: an unreachable database or a missing ``alembic_version`` table (a database the
    migrations never ran on) both mean not at head, which fails readiness rather than the probe.
    """
    scripts = ScriptDirectory.from_config(alembic_config())
    heads = set(scripts.get_heads())
    engine = create_async_engine(env.async_database_url, poolclass=pool.NullPool)
    try:
        async with engine.connect() as connection:
            current = set((await connection.execute(text("SELECT version_num FROM alembic_version"))).scalars())
    except Exception:
        return False
    finally:
        await engine.dispose()
    return current == heads
