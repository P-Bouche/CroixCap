"""Les accessors de ``profile`` : lecture/mise à jour du Profile (mono-utilisateur v1, ADR 0003)
et la vue d'ensemble du cycle pour l'écran « Cycle & plan macro » (ticket #36).

Seam testé : ``db.accessors.profile`` sur une base SQLite en mémoire seedée.
"""

from datetime import UTC, datetime

import pytest
from db import metadata
from db.accessors.profile import lire_profil, maj_profil, valider_radar, vue_cycle
from db.models.profile import Profile
from db.seed import RADAR_PAUL, seed
from sqlalchemy import create_engine
from sqlmodel import Session, select

MAINTENANT = datetime(2026, 12, 7, 18, 0, tzinfo=UTC)


@pytest.fixture
def session() -> Session:
    engine = create_engine("sqlite://")
    metadata.create_all(engine)
    with Session(engine) as session:
        yield session


def test_lire_profil_retourne_le_seul_profile(session: Session) -> None:
    seed(session)
    profil = lire_profil(session)
    assert "Paul" in profil.nom
    assert profil.n_max == "7a"
    assert profil.radar == RADAR_PAUL


def test_lire_profil_leve_sans_profile(session: Session) -> None:
    with pytest.raises(ValueError, match="seed"):
        lire_profil(session)


def test_maj_profil_met_a_jour_en_place_sans_creer_de_ligne(session: Session) -> None:
    seed(session)
    maj_profil(
        session,
        objectif_principal="Passer 7b en bloc",
        objectifs_secondaires=["Tenir le carnet de croix à jour"],
        n_max="7a+",
        n_a_vue="7a",
        radar=RADAR_PAUL,
        plus="Régularité",
        moins="Pompe en fin de cycle",
    )
    assert len(session.exec(select(Profile)).all()) == 1
    profil = lire_profil(session)
    assert profil.objectif_principal == "Passer 7b en bloc"
    assert profil.n_max == "7a+"
    assert profil.n_a_vue == "7a"
    assert profil.objectifs_secondaires == ["Tenir le carnet de croix à jour"]
    assert profil.plus == "Régularité"
    assert profil.moins == "Pompe en fin de cycle"


def test_maj_profil_refuse_un_radar_mal_forme_et_ne_touche_rien(session: Session) -> None:
    seed(session)
    radar_invalide = {"Physique": {"endurance": 6}}
    with pytest.raises(ValueError, match="radar"):
        maj_profil(
            session,
            objectif_principal="X",
            objectifs_secondaires=[],
            n_max="7a",
            n_a_vue="6c+",
            radar=radar_invalide,
            plus="",
            moins="",
        )
    assert lire_profil(session).n_max == "7a"


@pytest.mark.parametrize(
    "radar",
    [
        {"Physique": {}},  # domaine manquant
        {**RADAR_PAUL, "Inconnu": {"axe": 3}},  # domaine en trop
        {domaine: {**axes, "axe_en_trop": 3} for domaine, axes in RADAR_PAUL.items()},  # 19 axes
        {domaine: {**axes, "endurance": 9} for domaine, axes in RADAR_PAUL.items()},  # note > 5
    ],
)
def test_valider_radar_refuse_les_formes_non_conformes(radar: dict) -> None:
    with pytest.raises(ValueError, match="radar"):
        valider_radar(radar)


def test_valider_radar_accepte_les_15_axes_0_a_5_des_4_domaines() -> None:
    valider_radar(RADAR_PAUL)


def test_vue_cycle_donne_le_module_actif_le_plan_et_le_badge(session: Session) -> None:
    seed(session)
    vue = vue_cycle(session, MAINTENANT)
    assert vue.module.nom == "resi"
    assert vue.module.palier_actuel == "1"
    assert vue.plan is not None and vue.plan.nom.startswith("Cycle resi")
    assert vue.palier_propose == "1"  # aucune séance réalisée : le palier ne monte pas
    assert vue.recuperation_restante_minutes == 0
    assert vue.repos_allonge is False
