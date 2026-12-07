"""cotation par lieu + calibrage signé par exercice

Revision ID: c4d81f2a9b07
Revises: e7a3b9c1d5f2
Create Date: 2026-12-08 12:00:00.000000

Ticket #37 (docs/lieux-connus.md, règle actée) : ``Gym`` gagne ``representation``
(couleur | grade), ``echelle`` (french, usa_bouldering, …) et ``n_max`` optionnel (max salle,
repli ``Profile.n_max``) ; ``ExerciseDB`` gagne ``cotations_sous_max`` signé (négatif = N−k,
positif = N+k), jamais de constante globale.
"""

import sqlalchemy as sa
from alembic import op

revision = "c4d81f2a9b07"
down_revision = "e7a3b9c1d5f2"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "gym",
        sa.Column(
            "representation", sa.String(), nullable=False, server_default="grade"
        ),
    )
    op.add_column(
        "gym",
        sa.Column("echelle", sa.String(), nullable=False, server_default="french"),
    )
    op.add_column("gym", sa.Column("n_max", sa.String(), nullable=True))
    op.add_column(
        "exercise_db",
        sa.Column(
            "cotations_sous_max", sa.Integer(), nullable=False, server_default="0"
        ),
    )


def downgrade() -> None:
    op.drop_column("exercise_db", "cotations_sous_max")
    op.drop_column("gym", "n_max")
    op.drop_column("gym", "echelle")
    op.drop_column("gym", "representation")
