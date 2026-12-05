"""croixcap fondation

Revision ID: 3f9a1c2d4b5e
Revises:
Create Date: 2026-12-05 10:00:00.000000

Baseline du domaine CroixCap : les 9 tables du design approuvé
(docs/2026-12-04-app-escalade-design.md) avec leurs relations.
"""

import sqlalchemy as sa
from alembic import op

revision = "3f9a1c2d4b5e"
down_revision = None
branch_labels = ("croixcap",)
depends_on = None


def upgrade() -> None:
    op.create_table(
        "plan_macro",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("nom", sa.String(), nullable=False),
        sa.Column("date_debut", sa.Date(), nullable=False),
        sa.Column("date_fin", sa.Date(), nullable=False),
        sa.Column("jalons", sa.JSON(), nullable=False),
        sa.Column("objectifs", sa.JSON(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "gym",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("nom", sa.String(), nullable=False),
        sa.Column("etat_du_jour", sa.JSON(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "cycle_module",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("nom", sa.String(), nullable=False),
        sa.Column("description", sa.String(), nullable=False),
        sa.Column("plan_macro_id", sa.Integer(), nullable=True),
        sa.Column("regles_progression", sa.JSON(), nullable=False),
        sa.Column("palier_actuel", sa.String(), nullable=False),
        sa.ForeignKeyConstraint(["plan_macro_id"], ["plan_macro.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "seance",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("date", sa.DateTime(timezone=True), nullable=False),
        sa.Column("statut", sa.String(), nullable=False),
        sa.Column("cycle_module_id", sa.Integer(), nullable=False),
        sa.Column("gym_id", sa.Integer(), nullable=False),
        sa.Column("palier", sa.String(), nullable=True),
        sa.Column("chutes", sa.Integer(), nullable=False),
        sa.Column("pompe_par_serie", sa.JSON(), nullable=False),
        sa.Column("repos_reels_minutes", sa.Integer(), nullable=True),
        sa.Column("blocages", sa.JSON(), nullable=False),
        sa.Column("adaptation_choisie", sa.String(), nullable=False),
        sa.Column("duree_minutes", sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(["cycle_module_id"], ["cycle_module.id"]),
        sa.ForeignKeyConstraint(["gym_id"], ["gym.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "profile",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("nom", sa.String(), nullable=False),
        sa.Column("objectif_principal", sa.String(), nullable=False),
        sa.Column("objectifs_secondaires", sa.JSON(), nullable=False),
        sa.Column("n_max", sa.String(), nullable=False),
        sa.Column("n_a_vue", sa.String(), nullable=False),
        sa.Column("radar", sa.JSON(), nullable=False),
        sa.Column("plus", sa.String(), nullable=False),
        sa.Column("moins", sa.String(), nullable=False),
        sa.Column("attentes_lundis", sa.String(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "session_block",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("nom", sa.String(), nullable=False),
        sa.Column("description", sa.String(), nullable=False),
        sa.Column("variantes", sa.JSON(), nullable=False),
        sa.Column("conditions_substitution", sa.JSON(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "exercise_db",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("nom", sa.String(), nullable=False),
        sa.Column("type", sa.String(), nullable=False),
        sa.Column("domaine_radar", sa.String(), nullable=False),
        sa.Column("equipement", sa.String(), nullable=False),
        sa.Column("source", sa.String(), nullable=False),
        sa.Column("difficulte", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "ticklist",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("voie", sa.String(), nullable=False),
        sa.Column("lieu", sa.String(), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("realisation", sa.String(), nullable=False),
        sa.Column("note", sa.String(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "sync",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("service", sa.String(), nullable=False),
        sa.Column("mode", sa.String(), nullable=False),
        sa.Column("dernier_sync_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("statut", sa.String(), nullable=False),
        sa.Column("details", sa.JSON(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )


def downgrade() -> None:
    op.drop_table("sync")
    op.drop_table("ticklist")
    op.drop_table("exercise_db")
    op.drop_table("session_block")
    op.drop_table("profile")
    op.drop_table("seance")
    op.drop_table("cycle_module")
    op.drop_table("gym")
    op.drop_table("plan_macro")
