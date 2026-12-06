"""Apply the Alembic migrations at startup in dev; in production, only check the schema is current.

Dev (``mistral dev``, no ``DEPLOYMENT_NAME``) migrates automatically, so a fresh database just
works (bug #20). Production never migrates on its own: a stale schema logs the remediation and
fails readiness through ``api.health.ready.migrations``, so the replica answers 503 on
``/api/health/ready`` instead of serving 500s with a traceback on the endpoints.
"""

import asyncio
import logging

from db import schema_at_head, upgrade_heads
from env.app import deployed_app_name
from fastapi import FastAPI

logger = logging.getLogger(__name__)


async def startup(_app: FastAPI) -> None:
    if deployed_app_name():
        if not await schema_at_head():
            logger.error(
                "database schema is not at head in production; "
                "apply the migrations with `nx run db:migrate` before serving traffic"
            )
    else:
        # Blocks while Alembic runs; off the event loop so startup stays responsive.
        try:
            await asyncio.to_thread(upgrade_heads)
        except Exception:
            # Startup still fails (serving without the schema would 500, bug #20), but with the
            # remediation instead of a raw driver traceback.
            logger.exception(
                "could not apply the migrations in dev; check that Postgres is running and "
                "DATABASE_URL points at it, then retry (or run `nx run db:migrate`)"
            )
            raise
        logger.info("database schema migrated to head")
