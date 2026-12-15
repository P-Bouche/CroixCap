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
from sqlalchemy import UniqueConstraint, create_engine, insert
from sqlmodel import Session, select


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
    async def flush(self) -> None:
        self._session.flush()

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


def test_le_schema_impose_voie_plus_date_uniques() -> None:
    """Ticket #49 : la clé d'idempotence (voie, date) est une contrainte d'unicité base,
    pas seulement une vérification applicative."""
    contraintes = {
        tuple(c.columns.keys())
        for c in metadata.tables["ticklist"].constraints
        if isinstance(c, UniqueConstraint)
    }
    assert ("voie", "date") in contraintes


def test_deux_inserts_directs_de_la_meme_cle_levent_une_integrity_error(
    session: SessionAsync,
) -> None:
    """Ticket #49 : sans passer par l'accessor, la base elle-même refuse le doublon."""
    from sqlalchemy.exc import IntegrityError

    valeurs = {
        "voie": "La Bleu",
        "lieu": "BlocParty",
        "date": date(2026, 12, 7),
        "realisation": "croix",
    }
    session._session.execute(insert(Ticklist).values(**valeurs))
    session._session.commit()
    with pytest.raises(IntegrityError):
        session._session.execute(insert(Ticklist).values(**valeurs))
        session._session.commit()


def test_ajouter_concurrent_renvoie_lentree_existante_sans_doublon(
    session: SessionAsync, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Ticket #49 : deux requêtes concurrentes sur la même clé (voie, date) — la fenêtre
    de course est simulée (le SELECT ne voit pas la ligne insérée entre-temps) ; la
    contrainte base lève ``IntegrityError``, ``ajouter`` l'attrape et retourne l'entrée
    existante : une seule ligne, le premier enregistrement gagne."""
    import asyncio

    import db.accessors.ticklist as accessor

    session._session.execute(
        insert(Ticklist).values(
            voie="La Bleu",
            lieu="BlocParty",
            date=date(2026, 12, 7),
            realisation="croix",
        )
    )
    session._session.commit()
    existante = session._session.execute(
        select(Ticklist).where(Ticklist.voie == "La Bleu")
    ).scalars().first()

    vrai_select = accessor.select
    appels = 0

    def select_aveugle(*args, **kwargs):  # type: ignore[no-untyped-def]
        nonlocal appels
        appels += 1
        if appels == 1:
            return vrai_select(Ticklist).where(Ticklist.voie == "__aucune__")
        return vrai_select(*args, **kwargs)

    monkeypatch.setattr(accessor, "select", select_aveugle)
    entree = nouvelle_entree(
        voie="La Bleu", lieu="BlocParty", date=date(2026, 12, 7), realisation="flash"
    )
    res = asyncio.run(ajouter(session, entree))
    assert res.id == existante.id
    assert res.realisation == "croix"  # le premier enregistrement gagne
    assert len(asyncio.run(lister(session))) == 1
def test_ajouter_sans_validation_flush_sans_commit(session: SessionAsync) -> None:
    """Ticket #52 : ``valider=False`` laisse la transaction à l'appelant — flush seul,
    l'id est posé mais rien n'est commité (import Oblyk en une seule transaction)."""
    import asyncio

    class SessionComptant(SessionAsync):
        def __init__(self, s: Session) -> None:
            super().__init__(s)
            self.commits = 0

        async def commit(self) -> None:
            self.commits += 1
            await super().commit()

    comptant = SessionComptant(session._session)
    entree = nouvelle_entree(
        voie="La Grise", lieu="Annot", date=date(2026, 12, 7), realisation="croix"
    )
    persistee = asyncio.run(ajouter(comptant, entree, valider=False))
    assert persistee.id is not None  # flush : l'id est posé sans commit
    assert comptant.commits == 0
