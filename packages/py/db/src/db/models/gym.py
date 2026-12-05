"""``Gym`` : salle de grimpe avec son état du jour saisi manuellement (fréquentation, sections fermées, Kilter)."""

from typing import Any

from sqlalchemy import JSON, Column
from sqlmodel import Field, SQLModel


class Gym(SQLModel, table=True):
    __tablename__ = "gym"

    id: int | None = Field(default=None, primary_key=True)
    nom: str
    # {"frequentation": ..., "sections_fermees": [...], "kilter_disponible": bool, ...}
    etat_du_jour: dict[str, Any] = Field(
        default_factory=dict, sa_column=Column(JSON, nullable=False)
    )
