"""protocole.created_at en TIMESTAMP WITH TIME ZONE

Revision ID: 66cdf7778eef
Revises: b2c3d4e5f6a7
Create Date: 2026-12-11 00:00:00.000000

Le modèle ``Protocole`` stocke ``created_at`` via ``datetime.now(UTC)`` : la colonne doit être
``TIMESTAMP WITH TIME ZONE`` (``UTCDateTime`` côté Alembic), pas un ``TIMESTAMP`` nu.
"""

import sqlalchemy as sa
from alembic import op

revision = "66cdf7778eef"
down_revision = "b2c3d4e5f6a7"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column(
        "protocole",
        "created_at",
        type_=sa.DateTime(timezone=True),
        postgresql_using="created_at AT TIME ZONE 'UTC'",
    )


def downgrade() -> None:
    op.alter_column(
        "protocole",
        "created_at",
        type_=sa.DateTime(),
        postgresql_using="created_at AT TIME ZONE 'UTC'",
    )
