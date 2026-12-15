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

    async def rollback(self) -> None:
        self._session.rollback()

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


def test_le_schema_impose_un_service_unique() -> None:
    """Ticket #49 : ``Sync.service`` est unique en base — une seule ligne par service."""
    assert metadata.tables["sync"].columns["service"].unique


def test_enregistrer_concurrent_ne_cree_qu_une_seule_ligne(
    session: SessionAsync, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Ticket #49 : deux upserts concurrents sur le même ``service`` — la fenêtre de
    course est simulée (le SELECT initial ne voit pas la ligne insérée entre-temps) ;
    la contrainte base lève ``IntegrityError``, ``enregistrer`` l'attrape, relit la
    ligne existante et la met à jour : une seule ligne."""
    from sqlalchemy import insert
    from sqlmodel import select

    import db.accessors.sync as accessor

    session._session.execute(
        insert(Sync).values(
            service="oblyk", mode="auto", statut="ok", details={"importes": 3}
        )
    )
    session._session.commit()
    existante = asyncio.run(pour_service(session, "oblyk"))

    vrai_pour_service = accessor.pour_service
    appels = 0

    async def pour_service_aveugle(s: SessionAsync, service: str) -> Sync | None:
        nonlocal appels
        appels += 1
        if appels == 1:
            return None
        return await vrai_pour_service(s, service)

    monkeypatch.setattr(accessor, "pour_service", pour_service_aveugle)
    res = asyncio.run(
        enregistrer(
            session, service="oblyk", mode="auto", statut="ko", details={"erreur": "timeout"}
        )
    )
    assert res.id == existante.id
    assert res.statut == "ko"
    assert res.details == {"erreur": "timeout"}

    async def compter() -> int:
        resultat = await session.execute(select(Sync))
        return len(resultat.scalars().all())

    assert asyncio.run(compter()) == 1
