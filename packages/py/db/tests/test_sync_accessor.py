"""L'accessor de ``sync`` : une ligne par service (oblyk | 8a.nu), mise à jour à chaque synchro."""

import asyncio

import pytest
from db import metadata
from db.accessors.sync import enregistrer, pour_service
from db.models.sync import Sync
from sqlalchemy import create_engine
from sqlmodel import Session


class SessionAsync:
    """Enveloppe async minimale d'une ``Session`` synchrone, pour les tests hors Postgres."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, objet: object) -> None:
        self._session.add(objet)

    async def commit(self) -> None:
        self._session.commit()

    async def refresh(self, objet: Sync) -> None:
        self._session.refresh(objet)

    async def execute(self, statement):  # type: ignore[no-untyped-def]
        return self._session.execute(statement)


@pytest.fixture
def session() -> SessionAsync:
    engine = create_engine("sqlite://")
    metadata.create_all(engine)
    with Session(engine) as session:
        yield SessionAsync(session)


def test_enregistrer_cree_puis_met_a_jour_la_ligne_du_service(session: SessionAsync) -> None:
    async def scenario() -> tuple[Sync, Sync]:
        premiere = await enregistrer(
            session, service="oblyk", mode="auto", statut="ok", details={"importes": 3}
        )
        deuxieme = await enregistrer(
            session, service="oblyk", mode="auto", statut="ok", details={"importes": 5}
        )
        return premiere, deuxieme

    premiere, deuxieme = asyncio.run(scenario())
    assert premiere.id == deuxieme.id  # une seule ligne par service
    relue = asyncio.run(pour_service(session, "oblyk"))
    assert relue is not None
    assert relue.details == {"importes": 5}
    assert relue.dernier_sync_at is not None
    assert relue.dernier_sync_at.tzinfo is not None
    assert relue.statut == "ok"
    assert relue.mode == "auto"


def test_pour_service_renvoie_none_si_jamais_synchronise(session: SessionAsync) -> None:
    assert asyncio.run(pour_service(session, "8a.nu")) is None


def test_les_services_ne_se_melangent_pas(session: SessionAsync) -> None:
    async def scenario() -> tuple[Sync | None, Sync | None]:
        await enregistrer(session, service="oblyk", mode="auto", statut="ok")
        return await pour_service(session, "oblyk"), await pour_service(session, "8a.nu")

    oblyk, huit_a = asyncio.run(scenario())
    assert oblyk is not None and oblyk.service == "oblyk"
    assert huit_a is None
