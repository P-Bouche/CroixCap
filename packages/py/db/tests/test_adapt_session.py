"""Le workflow ``adapt_session``, vérifié sur une base SQLite en mémoire seedée.

Seam testé : ``db.workflows.adapt_session.adapt_session`` / ``choisir_adaptation`` /
``blocage_canonique`` / ``blocages_suggeres``. Schéma : ``blocage ──> règles du cycle ──>
2-3 adaptations (une seule variable change à la fois)``, le choix étant enregistré dans la
``Seance`` (champs ``blocages`` + ``adaptation_choisie``). Règles encodées telles quelles :
substitution par un bloc de même domaine, volume réduit même structure en cas de fatigue,
pompe >= 8/10 = repos allongé, calibrage sur les bleus jamais les rouges.
"""

from datetime import UTC, datetime

import pytest
from db.models.cycle_module import CycleModule
from db.models.exercise_db import ExerciseDB
from db.models.gym import Gym
from db.models.seance import Seance
from db.seed import seed
from db.workflows.adapt_session import (
    BLOC_KILTER,
    adapt_session,
    blocage_canonique,
    blocages_suggeres,
    choisir_adaptation,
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


def _seance_du_jour_choisie(session: Session) -> Seance:
    proposition = propose_session(session, maintenant=MAINTENANT)
    return choisir_seance(session, proposition.options[0].seance_id)


def _structure_de_base(session: Session, seance: Seance) -> list[str]:
    gym = session.get(Gym, seance.gym_id)
    base = ["Échauffement technique", "4x4"]
    if gym.etat_du_jour.get("kilter_disponible"):
        base.append(BLOC_KILTER)
    base.append("Descente + étirements")
    return base


def test_kilter_indisponible_propose_un_bloc_alternatif_de_meme_domaine(session: Session) -> None:
    seance = _seance_du_jour_choisie(session)
    base = _structure_de_base(session, seance)
    domaine_kilter = session.exec(
        select(ExerciseDB).where(ExerciseDB.nom == BLOC_KILTER)
    ).one().domaine_radar

    proposition = adapt_session(session, seance_id=seance.id, blocage="kilter_indisponible")

    assert proposition.blocage == "kilter_indisponible"
    assert 2 <= len(proposition.adaptations) <= 3
    # Au moins une adaptation substitue le bloc Kilter par un exercice de même domaine radar.
    substituts = [
        ex
        for a in proposition.adaptations
        for ex in set(a.exercices) - set(base)
    ]
    assert substituts, "aucune adaptation ne substitue le bloc Kilter"
    for ex in substituts:
        domaine = session.exec(select(ExerciseDB).where(ExerciseDB.nom == ex)).one().domaine_radar
        assert domaine == domaine_kilter
    # Le blocage est enregistré dans la séance dès la déclaration.
    assert "kilter_indisponible" in session.get(Seance, seance.id).blocages


def test_fatigue_7_sur_10_reduit_le_volume_en_gardant_la_meme_structure(session: Session) -> None:
    seance = _seance_du_jour_choisie(session)
    base = set(_structure_de_base(session, seance))

    proposition = adapt_session(
        session, seance_id=seance.id, blocage="fatigue", niveau_fatigue=7
    )

    assert 2 <= len(proposition.adaptations) <= 3
    reduit = next(
        (a for a in proposition.adaptations if set(a.exercices) == base and "3x4" in a.titre),
        None,
    )
    assert reduit is not None, "fatigue 7/10 doit proposer un volume réduit (3x4), même structure"
    assert "7/10" in reduit.description


def test_pompe_a_8_sur_10_propose_le_repos_allonge(session: Session) -> None:
    seance = _seance_du_jour_choisie(session)

    proposition = adapt_session(
        session, seance_id=seance.id, blocage="fatigue", niveau_fatigue=8
    )

    assert any("repos allongé" in a.description for a in proposition.adaptations)


def test_texte_libre_est_interprete_en_blocage_canonique(session: Session) -> None:
    seance = _seance_du_jour_choisie(session)

    assert blocage_canonique("Le kilter est en panne") == "kilter_indisponible"
    assert blocage_canonique("trop de monde, la salle est pleine") == "foule"
    assert blocage_canonique("la section bleue est fermée") == "section_fermee"
    assert blocage_canonique("je suis claqué, fatigue") == "fatigue"
    assert blocage_canonique("il pleut sur Annot") == "meteo"
    with pytest.raises(ValueError):
        blocage_canonique("je ne sais pas quoi faire")

    proposition = adapt_session(session, seance_id=seance.id, texte_libre="Le kilter est en panne")
    assert proposition.blocage == "kilter_indisponible"


def test_chips_contextuels_a_la_salle_du_jour(session: Session) -> None:
    blocparty = session.exec(select(Gym).where(Gym.nom == "BlocParty")).one()
    suggères = blocages_suggeres(blocparty)

    assert "kilter_indisponible" in suggères  # BlocParty est équipée d'un Kilter
    assert "meteo" not in suggères  # salle intérieure
    assert {"foule", "section_fermee", "fatigue"} <= set(suggères)

    annot = Gym(nom="Annot", etat_du_jour={"exterieur": True, "kilter_disponible": False})
    session.add(annot)
    session.commit()
    suggères_annot = blocages_suggeres(annot)
    assert "meteo" in suggères_annot  # falaise : la météo est un blocage classique
    assert "kilter_indisponible" not in suggères_annot  # pas de Kilter à Annot


def test_choisir_adaptation_enregistre_le_choix_dans_la_seance(session: Session) -> None:
    seance = _seance_du_jour_choisie(session)
    proposition = adapt_session(session, seance_id=seance.id, blocage="kilter_indisponible")

    choisir_adaptation(session, seance.id, 0)

    rechargee = session.get(Seance, seance.id)
    assert rechargee.adaptation_choisie == proposition.adaptations[0].titre
    assert "kilter_indisponible" in rechargee.blocages
    with pytest.raises(ValueError):
        choisir_adaptation(session, seance.id, 99)


def test_chaque_adaptation_ne_change_qu_une_seule_variable(session: Session) -> None:
    seance = _seance_du_jour_choisie(session)
    base = set(_structure_de_base(session, seance))

    for blocage in ["kilter_indisponible", "foule", "section_fermee", "fatigue", "meteo"]:
        proposition = adapt_session(
            session, seance_id=seance.id, blocage=blocage, niveau_fatigue=7
        )
        assert 2 <= len(proposition.adaptations) <= 3, blocage
        for adaptation in proposition.adaptations:
            # Une seule variable : au plus un bloc remplacé/ajouté/retiré, ou un paramètre.
            assert len(base ^ set(adaptation.exercices)) <= 2, (blocage, adaptation.titre)
            assert adaptation.variable
