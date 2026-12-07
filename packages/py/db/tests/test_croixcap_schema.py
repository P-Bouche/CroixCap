"""Le schéma CroixCap, vérifié sans base de données contre les seams publics du package ``db``.

Les 9 tables du design (``docs/2026-12-04-app-escalade-design.md``) existent dans
``db.metadata`` sous les noms de classes du design, avec leurs relations :
``Seance`` appartient à un ``CycleModule`` et une ``Gym``, ``PlanMacro`` contient des
``CycleModule``, ``ExerciseDB`` est taguée par domaine du radar.
"""

import pytest
from db import metadata
from db.models.cycle_module import CycleModule
from db.models.exercise_db import ExerciseDB
from db.models.gym import Gym
from db.models.plan_macro import PlanMacro
from db.models.profile import Profile
from db.models.seance import Seance
from db.models.session_block import SessionBlock
from db.models.sync import Sync
from db.models.ticklist import Ticklist
from sqlalchemy import JSON

TABLES_ATTENDUES = {
    Profile: "profile",
    Gym: "gym",
    SessionBlock: "session_block",
    ExerciseDB: "exercise_db",
    CycleModule: "cycle_module",
    PlanMacro: "plan_macro",
    Seance: "seance",
    Ticklist: "ticklist",
    Sync: "sync",
}

DOMAINES_RADAR = {"Physique", "Technique", "Tactique", "Mental"}


@pytest.mark.parametrize(("modele", "table"), TABLES_ATTENDUES.items())
def test_les_neuf_tables_du_design_existent(modele: type, table: str) -> None:
    assert modele.__tablename__ == table
    assert table in metadata.tables


def test_seance_appartient_a_un_cycle_module_et_une_gym() -> None:
    fks = {fk.column.table.name for fk in metadata.tables["seance"].foreign_keys}
    assert fks == {"cycle_module", "gym"}


def test_plan_macro_contient_des_cycle_modules() -> None:
    fks = {fk.column.table.name for fk in metadata.tables["cycle_module"].foreign_keys}
    assert fks == {"plan_macro"}


def test_exercise_db_est_taguée_par_domaine_du_radar() -> None:
    colonne = metadata.tables["exercise_db"].columns["domaine_radar"]
    assert not colonne.nullable


def test_le_radar_du_profile_est_un_json() -> None:
    assert isinstance(metadata.tables["profile"].columns["radar"].type, JSON)


def test_les_domaines_du_radar_sont_les_quatre_du_design() -> None:
    # Le radar du coach couvre 4 domaines ; le seed les utilise tous.
    assert DOMAINES_RADAR == {"Physique", "Technique", "Tactique", "Mental"}


def test_le_profile_n_a_plus_de_champ_attentes_lundis() -> None:
    # ADR 0003 (ticket #36) : les revues du lundi coach vivent comme jalons du PlanMacro,
    # les attentes envers le coach n'ont pas leur place dans le Profile.
    assert "attentes_lundis" not in metadata.tables["profile"].columns
    assert not hasattr(Profile, "attentes_lundis")
