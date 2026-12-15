"""``Protocole`` : le protocole personnel de Paul, **artefact versionné** (Vague 4, #78→#80).

Contrat (``docs/PRODUCT.md`` § « Mise en place du protocole personnel », Temps 3) : « mon protocole »
est visible, éditable, **versionné**, jamais implicite ; chaque valeur affiche sa provenance
(défaut de littérature, résultat de test, ou choix personnel — en cas de conflit, le choix personnel
gagne). Toute écriture crée une **nouvelle version** : aucune mise à jour en place, jamais de
suppression (ADR 002 : le macro est validé par l'utilisateur).
"""

from datetime import UTC, datetime

from sqlalchemy import JSON, Column, DateTime, Index
from sqlmodel import Field, SQLModel


class Protocole(SQLModel, table=True):
    __tablename__ = "protocole"
    __table_args__ = (Index("ix_protocole_version", "version", unique=True),)

    id: int | None = Field(default=None, primary_key=True)
    version: int
    # Valeurs du protocole : niveau de départ, objectif daté, calendrier, valeurs des grilles,
    # contraintes dures… en JSON libre.
    valeurs: dict = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    # Provenance par clé de valeur : "litterature" | "test" | "personnel".
    provenance: dict = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC),
        sa_column=Column(DateTime(timezone=True), nullable=False),
    )
