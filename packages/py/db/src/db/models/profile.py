"""``Profile`` : identité de Paul, objectifs, niveaux et radar du grimpeur (15 axes 0-5, 4 domaines)."""

from typing import Any

from sqlalchemy import JSON, Column
from sqlmodel import Field, SQLModel


class Profile(SQLModel, table=True):
    __tablename__ = "profile"

    id: int | None = Field(default=None, primary_key=True)
    nom: str
    objectif_principal: str
    objectifs_secondaires: list[str] = Field(
        default_factory=list, sa_column=Column(JSON, nullable=False)
    )
    n_max: str  # niveau le plus dur réalisé à ce jour
    n_a_vue: str  # niveau le plus dur réalisé en flash
    radar: dict[str, Any] = Field(
        default_factory=dict, sa_column=Column(JSON, nullable=False)
    )
    plus: str = ""
    moins: str = ""
    attentes_lundis: str = ""
