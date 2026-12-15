"""``PlanMacro`` : enchaînement de cycles sur plusieurs semaines, avec jalons et objectifs."""

from datetime import date
from typing import Any

from sqlalchemy import JSON, Column
from sqlmodel import Field, SQLModel


class PlanMacro(SQLModel, table=True):
    __tablename__ = "plan_macro"

    id: int | None = Field(default=None, primary_key=True)
    nom: str
    date_debut: date
    date_fin: date
    jalons: list[dict[str, Any]] = Field(
        default_factory=list, sa_column=Column(JSON, nullable=False)
    )
    objectifs: list[str] = Field(
        default_factory=list, sa_column=Column(JSON, nullable=False)
    )
