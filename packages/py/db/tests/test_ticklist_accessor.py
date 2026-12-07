"""Les accessors du carnet de croix (``db.accessors.ticklist``), vérifiés sans Postgres.

Seams testés : ``nouvelle_entree`` (la distinction croix / flash du glossaire, rejetée sinon),
``ajouter`` et ``lister`` (persistance et ordre antéchronologique), sur une base SQLite en
mémoire enveloppée dans un adaptateur async minimal fidèle à l'interface ``AsyncSession``
(``execute``, pas ``exec``) — c'est ce qui a permis au 500 de passer inaperçu.
"""

from datetime import date

import pytest
from db import metadata
from db.accessors.ticklist import ajouter, lister, nouvelle_entree
from db.models.ticklist import Ticklist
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

    async def refresh(self, objet: Ticklist) -> None:
        self._session.refresh(objet)

    async def execute(self, statement):  # type: ignore[no-untyped-def]
        # Interface AsyncSession réelle : pas de .exec() (bug du 500 sur GET /api/v1/ticklist).
        return self._session.execute(statement)


@pytest.fixture
def session() -> SessionAsync:
    engine = create_engine("sqlite://")
    metadata.create_all(engine)
    with Session(engine) as session:
        yield SessionAsync(session)


def test_nouvelle_entree_accepte_une_croix() -> None:
    entree = nouvelle_entree(
        voie="La Bleu",
        lieu="BlocParty",
        date=date(2026, 12, 7),
        realisation="croix",
        note="après 3 essais",
    )
    assert entree.realisation == "croix"
    assert entree.voie == "La Bleu"
    assert entree.lieu == "BlocParty"
    assert entree.date == date(2026, 12, 7)
    assert entree.note == "après 3 essais"


def test_nouvelle_entree_accepte_un_flash() -> None:
    entree = nouvelle_entree(
        voie="La Verte", lieu="Annot", date=date(2026, 12, 6), realisation="flash"
    )
    assert entree.realisation == "flash"
    assert entree.note == ""


@pytest.mark.parametrize("realisation", ["redpoint", "envoi", "à vue", "", "CROIX"])
def test_nouvelle_entree_rejette_toute_autre_realisation(realisation: str) -> None:
    with pytest.raises(ValueError, match="croix | flash"):
        nouvelle_entree(
            voie="La Rouge",
            lieu="BlocParty",
            date=date(2026, 12, 7),
            realisation=realisation,
        )


def test_ajouter_persiste_entree_avec_un_id(session: SessionAsync) -> None:
    import asyncio

    entree = nouvelle_entree(
        voie="La Bleu", lieu="BlocParty", date=date(2026, 12, 7), realisation="croix"
    )
    persistee = asyncio.run(ajouter(session, entree))
    assert persistee.id is not None


def test_lister_renvoie_les_entrees_les_plus_recentes_dabord(
    session: SessionAsync,
) -> None:
    import asyncio

    async def scenario() -> list[Ticklist]:
        await ajouter(
            session,
            nouvelle_entree(
                voie="Ancienne",
                lieu="BlocParty",
                date=date(2026, 11, 1),
                realisation="flash",
            ),
        )
        await ajouter(
            session,
            nouvelle_entree(
                voie="Recente",
                lieu="Annot",
                date=date(2026, 12, 7),
                realisation="croix",
                note=" dure ",
            ),
        )
        await ajouter(
            session,
            nouvelle_entree(
                voie="Milieu",
                lieu="BlocParty",
                date=date(2026, 12, 1),
                realisation="croix",
            ),
        )
        return await lister(session)

    entrees = asyncio.run(scenario())
    assert [e.voie for e in entrees] == ["Recente", "Milieu", "Ancienne"]
    assert entrees[0].realisation == "croix"
    assert entrees[2].realisation == "flash"


def test_ajouter_est_idempotent_sur_la_cle_voie_plus_date(session: SessionAsync) -> None:
    """La clé d'idempotence de la synchro Oblyk est (voie, date) : rejouer le même push
    ne crée pas de doublon, l'entrée existante est retournée telle quelle."""
    import asyncio

    async def scenario() -> tuple[Ticklist, Ticklist, list[Ticklist]]:
        premiere = await ajouter(
            session,
            nouvelle_entree(
                voie="La Bleu", lieu="BlocParty", date=date(2026, 12, 7), realisation="croix"
            ),
        )
        rejouee = await ajouter(
            session,
            nouvelle_entree(
                voie="La Bleu", lieu="BlocParty", date=date(2026, 12, 7), realisation="flash"
            ),
        )
        return premiere, rejouee, await lister(session)

    premiere, rejouee, entrees = asyncio.run(scenario())
    assert rejouee.id == premiere.id
    assert rejouee.realisation == "croix"  # le premier enregistrement gagne
    assert len(entrees) == 1


def test_ajouter_distinct_si_la_date_differente(session: SessionAsync) -> None:
    import asyncio

    async def scenario() -> list[Ticklist]:
        await ajouter(
            session,
            nouvelle_entree(
                voie="La Bleu", lieu="BlocParty", date=date(2026, 12, 6), realisation="flash"
            ),
        )
        await ajouter(
            session,
            nouvelle_entree(
                voie="La Bleu", lieu="BlocParty", date=date(2026, 12, 7), realisation="croix"
            ),
        )
        return await lister(session)

    entrees = asyncio.run(scenario())
    assert len(entrees) == 2
