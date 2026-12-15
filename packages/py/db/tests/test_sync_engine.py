"""Le moteur synchrone des workflows sync (séance) — bug du 500 sur POST /api/v1/seance/du-jour.

``get_engine().sync_engine`` reste adossé au driver asyncpg, qui ne sait pas faire d'IO
synchrone (MissingGreenlet). Le moteur sync doit passer par un vrai driver sync (psycopg).
"""

from db import get_sync_engine
from env.db import env


def test_sync_database_url_strips_the_asyncpg_driver() -> None:
    assert not env.sync_database_url.startswith("postgresql+asyncpg://")
    assert env.sync_database_url.startswith("postgresql://")


def test_get_sync_engine_uses_a_sync_driver() -> None:
    # Crée le moteur sans ouvrir de connexion : assert sur le driver, pas sur le réseau.
    assert get_sync_engine().url.drivername in {"postgresql", "postgresql+psycopg"}
