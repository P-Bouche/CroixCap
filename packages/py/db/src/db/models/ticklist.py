"""``Ticklist`` : carnet de croix (voie, lieu, date, croix ou flash, note), synchronisé avec Oblyk."""

from datetime import date

from sqlalchemy import UniqueConstraint
from sqlmodel import Field, SQLModel


class Ticklist(SQLModel, table=True):
    __tablename__ = "ticklist"
    # Ticket #49 : la clé d'idempotence (voie, date) est garantie par la base.
    __table_args__ = (UniqueConstraint("voie", "date", name="uq_ticklist_voie_date"),)

    id: int | None = Field(default=None, primary_key=True)
    voie: str
    lieu: str  # salle (BlocParty) ou site de falaise (Annot)
    date: date
    realisation: str  # croix | flash
    note: str = ""
