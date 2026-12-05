"""Le seed du domaine CroixCap, vérifié sur une base SQLite en mémoire.

Seam testé : ``db.seed.seed`` appliqué sur ``db.metadata``. Doit planter l'état de départ
de l'app : profil de Paul (radar 15 axes 0-5, N max / N à vue), salle BlocParty avec son
état du jour, module ``resi`` paliers 1→complet avec ses règles, plan macro nov.–déc. 2026
avec jalons (lundis coach, sorties Annot), et ~10 exercices ExerciseDB source « protocole perso ».
"""

from datetime import date

import pytest
from db import metadata
from db.models.cycle_module import CycleModule
from db.models.exercise_db import ExerciseDB
from db.models.gym import Gym
from db.models.plan_macro import PlanMacro
from db.models.profile import Profile
from db.seed import seed
from sqlalchemy import create_engine
from sqlmodel import Session, select

DOMAINES_RADAR = {"Physique", "Technique", "Tactique", "Mental"}


@pytest.fixture
def session() -> Session:
    engine = create_engine("sqlite://")
    metadata.create_all(engine)
    with Session(engine) as session:
        yield session


def test_le_seed_peuple_le_profil_de_paul(session: Session) -> None:
    seed(session)
    profil = session.exec(select(Profile)).one()
    assert "Paul" in profil.nom
    assert profil.n_max == "7a"
    assert profil.n_a_vue
    assert profil.objectif_principal
    radar = profil.radar
    assert set(radar) == DOMAINES_RADAR
    axes = [note for domaine in radar.values() for note in domaine.values()]
    assert len(axes) == 15
    assert all(isinstance(note, int) and 0 <= note <= 5 for note in axes)


def test_le_seed_enregistre_la_salle_blocparty_avec_son_etat_du_jour(
    session: Session,
) -> None:
    seed(session)
    gym = session.exec(select(Gym).where(Gym.nom == "BlocParty")).one()
    etat = gym.etat_du_jour
    assert "frequentation" in etat
    assert "sections_fermees" in etat
    assert "kilter_disponible" in etat


def test_le_seed_cree_le_module_resi_avec_paliers_et_regles(session: Session) -> None:
    seed(session)
    module = session.exec(select(CycleModule).where(CycleModule.nom == "resi")).one()
    assert module.palier_actuel == "1"
    regles = module.regles_progression
    assert regles["protocole"] == "4x4"
    assert regles["calibrage"] == "bleus, jamais les rouges"
    assert "complet" in regles["paliers"]
    assert module.plan_macro_id is not None


def test_le_seed_cree_le_plan_macro_nov_dec_2026_avec_jalons(session: Session) -> None:
    seed(session)
    plan = session.exec(select(PlanMacro)).one()
    assert plan.date_debut == date(2026, 11, 2)
    assert plan.date_fin == date(2026, 12, 31)
    jalons = " ".join(str(j) for j in plan.jalons).lower()
    assert "lundi" in jalons and "coach" in jalons
    assert "annot" in jalons


def test_le_seed_fournit_au_moins_dix_exercices_du_protocole_perso(
    session: Session,
) -> None:
    seed(session)
    exercices = session.exec(select(ExerciseDB)).all()
    assert len(exercices) >= 10
    assert all(ex.source == "protocole perso" for ex in exercices)
    assert {ex.domaine_radar for ex in exercices} <= DOMAINES_RADAR
    assert all(ex.nom and ex.type for ex in exercices)


def test_le_seed_est_idempotent(session: Session) -> None:
    seed(session)
    seed(session)
    assert len(session.exec(select(Profile)).all()) == 1
    assert len(session.exec(select(PlanMacro)).all()) == 1
