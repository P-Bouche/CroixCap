"""``CycleModule`` : module d'entraînement (la règle), avec ses règles de progression et son palier actuel.

Un module appartient à un ``PlanMacro`` ; c'est la ``Seance`` (l'événement) qui le référence ensuite.
"""

from typing import Any

from sqlalchemy import JSON, Column
from sqlmodel import Field, SQLModel


class CycleModule(SQLModel, table=True):
    __tablename__ = "cycle_module"

    id: int | None = Field(default=None, primary_key=True)
    nom: str  # resi, force, technique, mental…
    description: str = ""
    plan_macro_id: int | None = Field(default=None, foreign_key="plan_macro.id")
    regles_progression: dict[str, Any] = Field(
        default_factory=dict, sa_column=Column(JSON, nullable=False)
    )
    palier_actuel: str = "1"  # de 1 à "complet"
