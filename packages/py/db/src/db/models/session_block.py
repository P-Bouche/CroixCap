"""``SessionBlock`` : unité interchangeable composant une séance, avec variantes et conditions de substitution."""

from sqlalchemy import JSON, Column
from sqlmodel import Field, SQLModel


class SessionBlock(SQLModel, table=True):
    __tablename__ = "session_block"

    id: int | None = Field(default=None, primary_key=True)
    nom: str
    description: str = ""
    variantes: list[str] = Field(
        default_factory=list, sa_column=Column(JSON, nullable=False)
    )
    conditions_substitution: list[str] = Field(
        default_factory=list, sa_column=Column(JSON, nullable=False)
    )
