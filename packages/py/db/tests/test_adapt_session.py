"""Le workflow ``adapt_session``, vérifié sur une base SQLite en mémoire seedée.

Seam testé : ``db.workflows.adapt_session.interpreter_blocage`` / ``blocages_contextuels`` /
``adapt_session`` / ``choisir_adaptation``. Un blocage déclaré en direct (texte libre du chat ou
raccourci 2 taps) est interprété en blocage canonique (kilter / foule / section fermée / fatigue /
météo), puis le workflow applique les règles de substitution du cycle actif : 2-3 adaptations, une
seule variable change à la fois, calibrage sur les bleus jamais les rouges.
"""

from datetime import UTC, datetime

import pytest
from db.models.exercise_db import ExerciseDB
from db.models.gym import Gym
from db.models.seance import Seance
from db.seed import seed
from db.workflows.adapt_session import (
    adapt_session,
    blocages_contextuels,
    choisir_adaptation,
    interpreter_blocage,
)
from db.workflows.propose_session import choisir_seance, propose_session
from sqlalchemy import create_engine
from sqlmodel import Session, select

MAINTENANT = datetime(2026, 12, 5, 18, 0, tzinfo=UTC)


@pytest.fixture
def session() -> Session:
    engine = create_engine("sqlite://")
    from db import metadata

    metadata.create_all(engine)
    with Session(engine) as session:
        seed(session)
        yield session


def _seance_choisie_avec_kilter(session: Session) -> Seance:
    """BlocParty est équipée du Kilter : on choisit l'option « 4x4 + bloc Kilter » du jour."""
    proposition = propose_session(session, maintenant=MAINTENANT)
    option = next(o for o in proposition.options if "Kilter" in o.titre)
    choisir_seance(session, option.seance_id)
    return session.get(Seance, option.seance_id)


def test_le_texte_libre_est_interprete_en_blocage_canonique() -> None:
    assert interpreter_blocage("kilter") == "kilter"
    assert interpreter_blocage("Le Kilter est pris, impossible de l'avoir") == "kilter"
    assert interpreter_blocage("Salle pleine, trop de monde") == "foule"
    assert interpreter_blocage("La section du fond est fermée") == "section_fermee"
    assert interpreter_blocage("Je suis fatigué, pompe 7/10") == "fatigue"
    assert interpreter_blocage("Il pleut, la falaise est trempée") == "meteo"
    with pytest.raises(ValueError):
        interpreter_blocage("j'ai oublié mes chaussons")


def test_les_chips_sont_contextuels_a_l_equipement_de_la_salle(session: Session) -> None:
    bloc_party = session.exec(select(Gym).where(Gym.nom == "BlocParty")).one()

    # BlocParty déclare un Kilter : le chip « Kilter indisponible » est proposé, pas « météo ».
    chips = blocages_contextuels(session, bloc_party.nom)
    assert "kilter" in chips
    assert "meteo" not in chips
    assert {"foule", "section_fermee", "fatigue"} <= set(chips)

    # Annot est une falaise : chip « météo », pas de chip Kilter (salle non équipée).
    session.add(Gym(nom="Annot", etat_du_jour={"falaise": True, "kilter_disponible": False}))
    session.commit()
    chips_annot = blocages_contextuels(session, "Annot")
    assert "meteo" in chips_annot
    assert "kilter" not in chips_annot


def test_kilter_indisponible_substitue_un_bloc_alternatif_de_meme_domaine(
    session: Session,
) -> None:
    seance = _seance_choisie_avec_kilter(session)

    adaptation = adapt_session(session, seance.id, interpreter_blocage("Kilter indisponible"))

    assert 2 <= len(adaptation.options) <= 3
    kilter_remplace = False
    for option in adaptation.options:
        assert "Bloc limité sur Kilter" not in option.exercices
        # Une seule variable change : le bloc technique Kilter est le seul à bouger.
        ajoutees = set(option.exercices) - {"Bloc limité sur Kilter"}
        assert len(ajoutees - {"Échauffement technique", "4x4", "Descente + étirements"}) <= 1
        for nom in ajoutees - {"Échauffement technique", "4x4", "Descente + étirements"}:
            exercice = session.exec(
                select(ExerciseDB).where(ExerciseDB.nom == nom)
            ).one()
            assert exercice.domaine_radar == "Technique"  # même domaine que le bloc Kilter
            assert exercice.equipement != "Kilter"
            kilter_remplace = True
    assert kilter_remplace
    # Le blocage déclaré est enregistré dans la séance dès la déclaration.
    assert session.get(Seance, seance.id).blocages == ["kilter"]


def test_fatigue_7_sur_10_propose_un_volume_reduit_meme_structure(session: Session) -> None:
    proposition = propose_session(session, maintenant=MAINTENANT)
    choisir_seance(session, proposition.options[0].seance_id)
    seance_id = proposition.options[0].seance_id

    adaptation = adapt_session(
        session, seance_id, interpreter_blocage("fatigué, 7/10")
    )

    assert 2 <= len(adaptation.options) <= 3
    volume_reduit = next(o for o in adaptation.options if "volume réduit" in o.titre)
    # Même structure : le 4x4 reste le bloc principal, même palier, calibré sur les bleus.
    assert "4x4" in volume_reduit.exercices
    assert f"palier {proposition.palier_propose}" in volume_reduit.titre
    assert "bleus" in volume_reduit.description and "rouges" in volume_reduit.description
    # Une seule variable change : le nombre de voies par série, rien d'autre.
    base = ["Échauffement technique", "4x4", "Descente + étirements"]
    for option in adaptation.options:
        assert len(set(base) ^ set(option.exercices)) <= 2


def test_choisir_adaptation_enregistre_le_choix_dans_la_seance(session: Session) -> None:
    seance = _seance_choisie_avec_kilter(session)
    adaptation = adapt_session(session, seance.id, "kilter")

    choisie = choisir_adaptation(session, seance.id, adaptation.options[0].titre)

    assert choisie.blocages == ["kilter"]
    assert choisie.adaptation_choisie == adaptation.options[0].titre
    en_base = session.get(Seance, seance.id)
    assert en_base.blocages == ["kilter"]
    assert en_base.adaptation_choisie == adaptation.options[0].titre


def test_les_adaptations_sont_ancrees_sur_exercisedb(session: Session) -> None:
    seance = _seance_choisie_avec_kilter(session)

    adaptation = adapt_session(session, seance.id, "kilter")

    noms_db = {e.nom for e in session.exec(select(ExerciseDB)).all()}
    for option in adaptation.options:
        assert set(option.exercices) <= noms_db
