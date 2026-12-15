"""``Sync`` : état de synchronisation du carnet de croix (Oblyk en push auto, 8a.nu en export manuel)."""

from datetime import datetime
from typing import Any

from sqlalchemy import JSON, Column
from sqlmodel import Field, SQLModel


class Sync(SQLModel, table=True):
    __tablename__ = "sync"

    id: int | None = Field(default=None, primary_key=True)
    service: str = Field(unique=True)  # oblyk | 8a.nu — une seule ligne par service (ticket #49)
    mode: str  # auto | manuel
    dernier_sync_at: datetime | None = Field(default=None)
    statut: str = "ok"
    details: dict[str, Any] = Field(
        default_factory=dict, sa_column=Column(JSON, nullable=False)
    )
