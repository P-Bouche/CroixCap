"""statuts choisie/ecartee sur seance

Revision ID: 7c1e4a9b2d83
Revises: 3f9a1c2d4b5e
Create Date: 2026-12-08 10:00:00.000000

Ticket #34 : ``Seance.statut`` accueille « choisie » et « ecartee » (choisir_seance pose
« choisie » et écarte les autres proposées du jour au lieu de les supprimer). La colonne est une
chaîne libre : aucun DDL requis, cette révision ne fait que tracer la décision.
"""

revision = "7c1e4a9b2d83"
down_revision = "3f9a1c2d4b5e"
branch_labels = None
depends_on = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
