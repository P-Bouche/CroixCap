"""unicité base : ticklist (voie, date) et sync.service

Revision ID: f0a91c3e5b27
Revises: c4d81f2a9b07
Create Date: 2026-12-08 10:05:00.000000

Ticket #49 : l'idempotence du carnet de croix et l'upsert de ``sync`` n'étaient que
applicatifs (SELECT puis INSERT) ; un double-clic ou deux requêtes concurrentes
créaient des doublons. La base gagne désormais : contrainte d'unicité sur
``ticklist(voie, date)`` et ``sync(service)``, les accesseurs attrapent
l'``IntegrityError`` pour retourner la ligne existante.
"""

from alembic import op

revision = "f0a91c3e5b27"
down_revision = "c4d81f2a9b07"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_unique_constraint(
        "uq_ticklist_voie_date", "ticklist", ["voie", "date"]
    )
    op.create_unique_constraint("uq_sync_service", "sync", ["service"])


def downgrade() -> None:
    op.drop_constraint("uq_sync_service", "sync", type_="unique")
    op.drop_constraint("uq_ticklist_voie_date", "ticklist", type_="unique")
