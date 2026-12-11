"""table protocole versionné

Revision ID: b2c3d4e5f6a7
Revises: a1b2c3d4e5f6
Create Date: 2026-12-10 23:30:00.000000

Vague 4 (#80, docs/PRODUCT.md, Temps 3) : table ``protocole`` — le protocole personnel est un
artefact de première classe, versionné (une ligne par version, jamais de mise à jour en place),
avec provenance par valeur (littérature / test / personnel).
"""

import sqlalchemy as sa
from alembic import op

revision = "b2c3d4e5f6a7"
down_revision = "a1b2c3d4e5f6"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "protocole",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("valeurs", sa.JSON(), nullable=False),
        sa.Column("provenance", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_protocole_version", "protocole", ["version"], unique=True)


def downgrade() -> None:
    op.drop_index("ix_protocole_version", table_name="protocole")
    op.drop_table("protocole")
