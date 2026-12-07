"""profil sans attentes_lundis

Revision ID: e7a3b9c1d5f2
Revises: 7c1e4a9b2d83
Create Date: 2026-12-07 18:00:00.000000

Ticket #36 + ADR 0003 : le champ ``Profile.attentes_lundis`` est supprimé — les revues du
lundi coach vivent comme jalons dans ``PlanMacro``. La colonne est droppée : les attentes
envers le coach n'ont pas leur place dans l'app.
"""

import sqlalchemy as sa
from alembic import op

revision = "e7a3b9c1d5f2"
down_revision = "7c1e4a9b2d83"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_column("profile", "attentes_lundis")


def downgrade() -> None:
    op.add_column(
        "profile",
        sa.Column("attentes_lundis", sa.String(), nullable=False, server_default=""),
    )
