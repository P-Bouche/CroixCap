"""Bug #20 : les migrations au démarrage — appliquées en dev, seulement vérifiées en prod.

Hors Postgres : le run Alembic et la sonde de schéma sont remplacés par des doubles, et la session
est une SQLite en mémoire (comme test_ticklist.py). Le test couvre le câblage (hook startup →
``GET /api/v1/ticklist`` = 200 liste vide, prod simulé → readiness 503 avec le message de
remédiation) ; Alembic contre un vrai Postgres est couvert par les suites pg du package db.
"""

import asyncio
import logging
from collections.abc import Iterator

import pytest
from conftest import build_app
from db import metadata
from fastapi import FastAPI
from fastapi.testclient import TestClient
from mistralai_capabilities.fastapi.hooks import FastAPIHooks
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool
from sqlmodel import Session
from test_ticklist import SessionAsync

from api.health.ready import migrations as ready_migrations
from api.lifespan.startup import migrations as startup_migrations
from api.routers.api.v1.ticklist import get_session


def _app_sqlite(hooks: FastAPIHooks) -> tuple[FastAPI, Session]:
    # StaticPool : une seule connexion partagée, sinon le thread du TestClient verrait une base vide.
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    metadata.create_all(engine)
    session = Session(engine)

    async def session_sqlite() -> Iterator[SessionAsync]:
        yield SessionAsync(session)

    app = build_app(hooks=hooks)
    app.dependency_overrides[get_session] = session_sqlite
    return app, session


def test_la_decouverte_de_hooks_cable_le_hook_migrations_et_la_sonde_readiness() -> None:
    # Bug #20, critère "jamais de 500" : le fix repose sur l'auto-découverte par FastAPIHooks.discover()
    # (api/main.py) — ce test épingle ce câblage pour que le fix ne soit pas inerte.
    discovered = FastAPIHooks.discover()
    assert "migrations" in [name for name, _ in discovered.startup_hooks]
    assert "migrations" in [name for name, _ in discovered.readiness_checks]


def test_en_dev_le_demarrage_migre_la_base_et_ticklist_repond_200_liste_vide(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("DEPLOYMENT_NAME", raising=False)
    migrated: list[bool] = []
    monkeypatch.setattr(startup_migrations, "upgrade_heads", lambda: migrated.append(True))
    hooks = FastAPIHooks(startup_hooks=(("migrations", startup_migrations.startup),))
    app, session = _app_sqlite(hooks)
    try:
        with TestClient(app) as client:
            assert migrated, "le hook startup doit appliquer les migrations en dev"
            res = client.get("/api/v1/ticklist")
            assert res.status_code == 200, res.text
            assert res.json() == []
    finally:
        session.close()


def test_en_dev_une_base_injoignable_fait_echouer_le_demarrage_avec_un_message_clair(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    # Bug #20, critère « échoue proprement avec un message clair » : en dev sans Postgres,
    # le démarrage doit échouer (pas de 500 sur les endpoints) mais en disant quoi faire.
    monkeypatch.delenv("DEPLOYMENT_NAME", raising=False)

    def _db_down() -> None:
        raise ConnectionRefusedError(111, "Connect call failed ('127.0.0.1', 5432)")

    monkeypatch.setattr(startup_migrations, "upgrade_heads", _db_down)
    with caplog.at_level(logging.ERROR), pytest.raises(ConnectionRefusedError):
        asyncio.run(startup_migrations.startup(FastAPI()))
    assert "DATABASE_URL" in caplog.text and "db:migrate" in caplog.text


def test_en_prod_simule_une_base_pas_a_jour_ne_migre_pas_et_logue_la_remediation(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    monkeypatch.setenv("DEPLOYMENT_NAME", "croixcap-worker")

    def _interdit() -> None:
        raise AssertionError("pas de migration automatique en prod")

    async def _pas_a_jour() -> bool:
        return False

    monkeypatch.setattr(startup_migrations, "upgrade_heads", _interdit)
    monkeypatch.setattr(startup_migrations, "schema_at_head", _pas_a_jour)
    with caplog.at_level(logging.ERROR):
        asyncio.run(startup_migrations.startup(FastAPI()))
    assert "nx run db:migrate" in caplog.text


def test_en_prod_simule_une_base_a_jour_ne_logue_aucune_remediation(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    monkeypatch.setenv("DEPLOYMENT_NAME", "croixcap-worker")

    async def _a_jour() -> bool:
        return True

    monkeypatch.setattr(startup_migrations, "schema_at_head", _a_jour)
    with caplog.at_level(logging.ERROR):
        asyncio.run(startup_migrations.startup(FastAPI()))
    assert "db:migrate" not in caplog.text


def test_en_prod_simule_une_base_pas_a_jour_fait_echouer_la_readiness_en_503(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def _pas_a_jour() -> bool:
        return False

    monkeypatch.setattr(ready_migrations, "check", _pas_a_jour)
    hooks = FastAPIHooks(readiness_checks=(("migrations", ready_migrations.check),))
    with TestClient(build_app(hooks=hooks)) as client:
        res = client.get("/api/health/ready")
    assert res.status_code == 503
    body = res.json()
    assert body["status"] == "not_ready"
    assert body["deps"]["migrations"]["reachable"] is False
