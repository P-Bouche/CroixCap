"""Le workflow ``end_of_cycle_review`` (ticket #6), vérifié sur une base SQLite en mémoire seedée.

Seam testé : ``db.workflows.end_of_cycle.terminer_cycle`` / ``cycle_termine`` /
``recommander_module_suivant``. Fin de cycle détectée quand le plan macro actif atteint sa
``date_fin`` ; la transition est **bloquée sans radar re-neté** (15 axes, 4 domaines, 0-5), puis le
module suivant est recommandé selon l'évolution du radar et un nouveau ``PlanMacro`` + ``CycleModule``
sont écrits.
"""

from datetime import UTC, date, datetime
from typing import Any

import pytest
from db import metadata
from db.models.cycle_module import CycleModule
from db.models.plan_macro import PlanMacro
from db.models.profile import Profile
from db.seed import RADAR_PAUL, seed
from db.workflows.end_of_cycle import cycle_termine, recommander_module_suivant, terminer_cycle
from db.workflows.propose_session import seance_du_jour
from sqlalchemy import create_engine
from sqlmodel import Session, select

# Le plan macro seedé se termine le 2026-12-31 : après cette date, le cycle est terminé.
AVANT_FIN = datetime(2026, 12, 5, 18, 0, tzinfo=UTC)
APRES_FIN = datetime(2027, 1, 5, 18, 0, tzinfo=UTC)


@pytest.fixture
def session() -> Session:
    engine = create_engine("sqlite://")
    metadata.create_all(engine)
    with Session(engine) as session:
        seed(session)
        yield session


def _radar_degrade(domaine: str, note: int = 1) -> dict[str, dict[str, int]]:
    radar: dict[str, dict[str, int]] = {
        d: dict(axes) for d, axes in RADAR_PAUL.items()  # type: ignore[misc]
    }
    radar[domaine] = {axe: note for axe in radar[domaine]}
    return radar


def test_la_transition_de_cycle_est_bloquee_sans_radar_re_note(session: Session) -> None:
    """Critère du ticket : fin de cycle détectée mais radar non re-neté → ValueError, rien n'écrit."""
    assert cycle_termine(session, APRES_FIN) is True
    plans_avant = len(session.exec(select(PlanMacro)).all())

    with pytest.raises(ValueError, match="[Rr]adar"):
        terminer_cycle(session, radar=None, maintenant=APRES_FIN)

    profil = session.exec(select(Profile)).one()
    assert profil.radar == RADAR_PAUL  # inchangé
    assert len(session.exec(select(PlanMacro)).all()) == plans_avant
    assert len(session.exec(select(CycleModule)).all()) == 1


def test_la_transition_est_bloquee_avant_la_fin_du_cycle(session: Session) -> None:
    assert cycle_termine(session, AVANT_FIN) is False
    with pytest.raises(ValueError, match="pas terminé"):
        terminer_cycle(session, radar=_radar_degrade("Mental"), maintenant=AVANT_FIN)


def test_un_radar_mal_forme_est_refuse_avant_toute_ecriture(session: Session) -> None:
    radar_incomplet: dict[str, Any] = {"Physique": {"endurance": 3}}
    with pytest.raises(ValueError, match="radar"):
        terminer_cycle(session, radar=radar_incomplet, maintenant=APRES_FIN)
    assert session.exec(select(Profile)).one().radar == RADAR_PAUL


def test_fin_de_cycle_re_note_le_radar_recommande_le_module_suivant_et_met_a_jour_le_plan(
    session: Session,
) -> None:
    """Le domaine le plus dégradé du nouveau radar gagne le module suivant (Mental → mental)."""
    nouveau_radar = _radar_degrade("Mental", note=1)

    revue = terminer_cycle(session, radar=nouveau_radar, maintenant=APRES_FIN)

    assert revue.cycle_termine is True
    assert revue.module_suivant == "mental"
    profil = session.exec(select(Profile)).one()
    assert profil.radar == nouveau_radar
    plan_suivant = session.exec(
        select(PlanMacro).where(PlanMacro.date_debut > date(2026, 12, 31))
    ).one()
    assert plan_suivant.date_debut == date(2027, 1, 1)
    assert (plan_suivant.date_fin - plan_suivant.date_debut).days == 42  # un bloc = 6 semaines
    assert revue.nom_plan_suivant == plan_suivant.nom
    module = session.exec(
        select(CycleModule).where(CycleModule.plan_macro_id == plan_suivant.id)
    ).one()
    assert module.nom == "mental"
    assert module.palier_actuel == "1"


def test_recommander_module_suivant_suit_l_evolution_du_radar() -> None:
    ancien = _radar_degrade("Physique", note=4)
    nouveau = _radar_degrade("Physique", note=2)  # Physique en chute libre
    assert recommander_module_suivant(ancien, nouveau) == "force"
    # Physique remonte, tout le reste est plat : la moyenne la plus basse gagne (Tactique → technique).
    assert recommander_module_suivant(nouveau, ancien) == "technique"


def test_le_badge_de_seance_du_jour_signale_la_fin_de_cycle(session: Session) -> None:
    assert seance_du_jour(session, maintenant=AVANT_FIN).fin_de_cycle is False
    assert seance_du_jour(session, maintenant=APRES_FIN).fin_de_cycle is True
