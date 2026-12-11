"""``Seance`` : séance prévue ou réalisée, porteuse de son compte rendu (l'événement)."""

from datetime import UTC, datetime

from sqlalchemy import JSON, Column
from sqlmodel import Field, SQLModel


class Seance(SQLModel, table=True):
    __tablename__ = "seance"

    id: int | None = Field(default=None, primary_key=True)
    date: datetime = Field(default_factory=lambda: datetime.now(UTC))
    statut: str = "proposee"  # proposee | choisie | ecartee | realisee
    cycle_module_id: int = Field(foreign_key="cycle_module.id")
    gym_id: int = Field(foreign_key="gym.id")
    palier: str | None = None
    chutes: int = 0
    pompe_par_serie: list[int] = Field(
        default_factory=list, sa_column=Column(JSON, nullable=False)
    )
    repos_reels_minutes: int | None = None
    blocages: list[str] = Field(
        default_factory=list, sa_column=Column(JSON, nullable=False)
    )
    adaptation_choisie: str = ""
    duree_minutes: int | None = None
    # Vague 3 (#78) : note libre du CR / ressenti (séance faite sans l'app, intention 3).
    note: str = ""
