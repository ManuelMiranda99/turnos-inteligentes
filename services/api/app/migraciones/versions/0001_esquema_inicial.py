"""Esquema inicial: empresas y trabajadores tal como los creaba create_all antes de F3 (D-06).

Las bases creadas con create_all se "adoptan" marcándolas en esta revisión (app/db.py: migrar).
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "empresas",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("nombre", sa.String(120), nullable=False),
        sa.Column("lat", sa.Float(), nullable=False),
        sa.Column("lon", sa.Float(), nullable=False),
    )
    op.create_table(
        "trabajadores",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("empresa_id", sa.Integer(), sa.ForeignKey("empresas.id", ondelete="CASCADE"), nullable=False),
        sa.Column("codigo", sa.String(40), nullable=False),
        sa.Column("zona", sa.String(80), nullable=False),
        sa.Column("lat", sa.Float(), nullable=False),
        sa.Column("lon", sa.Float(), nullable=False),
        sa.Column("salario_mensual", sa.Float(), nullable=False),
        sa.Column("hora_entrada", sa.String(5), nullable=False),
        sa.Column("ventana_inicio", sa.String(5), nullable=False),
        sa.Column("ventana_fin", sa.String(5), nullable=False),
        sa.Column("puede_teletrabajar", sa.Boolean(), nullable=False),
        sa.Column("dias_teletrabajo_max", sa.Integer(), nullable=False),
        sa.Column("area", sa.String(60), nullable=False),
    )
    op.create_index("ix_trabajadores_empresa_id", "trabajadores", ["empresa_id"])


def downgrade() -> None:
    op.drop_index("ix_trabajadores_empresa_id", table_name="trabajadores")
    op.drop_table("trabajadores")
    op.drop_table("empresas")
