"""note libre sur seance (séance réalisée hors app)

Revision ID: a1b2c3d4e5f6
Revises: f0a91c3e5b27
Create Date: 2026-12-10 23:00:00.000000

Vague 3 (#78, docs/PRODUCT.md, intention 3) : ``Seance`` gagne ``note`` (texte libre du CR /
ressenti de la séance faite sans l'app), chaîne vide par défaut.
"""

import sqlalchemy as sa
from alembic import op

revision = "a1b2c3d4e5f6"
down_revision = "f0a91c3e5b27"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "seance",
        sa.Column("note", sa.String(), nullable=False, server_default=""),
    )


def downgrade() -> None:
    op.drop_column("seance", "note")
