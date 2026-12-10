"""F8: usuarios, dueño y empresa pública, y ubicación aproximada del trabajador (CSV por zona).

Las empresas que ya existen quedan sin dueño y privadas (publica = false); los trabajadores que ya
existen quedan con ubicacion_aproximada = false.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

FK_EMPRESA_USUARIO = "fk_empresas_usuario_id_usuarios"


def upgrade() -> None:
    op.create_table(
        "usuarios",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("correo", sa.String(length=254), nullable=False),
        sa.Column("hash_contrasena", sa.String(length=100), nullable=False),
        sa.Column("nombre_organizacion", sa.String(length=120), nullable=False),
        sa.Column("creado_en", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("usuarios") as t:
        t.create_index(t.f("ix_usuarios_correo"), ["correo"], unique=True)

    with op.batch_alter_table("empresas") as t:
        t.add_column(sa.Column("usuario_id", sa.Integer(), nullable=True))
        t.add_column(sa.Column("publica", sa.Boolean(), server_default=sa.false(), nullable=False))
        t.add_column(sa.Column("creado_en", sa.DateTime(timezone=True), nullable=True))
        t.create_index(t.f("ix_empresas_usuario_id"), ["usuario_id"], unique=False)
        t.create_foreign_key(FK_EMPRESA_USUARIO, "usuarios", ["usuario_id"], ["id"], ondelete="CASCADE")

    with op.batch_alter_table("trabajadores") as t:
        t.add_column(sa.Column("ubicacion_aproximada", sa.Boolean(), server_default=sa.false(), nullable=False))


def downgrade() -> None:
    with op.batch_alter_table("trabajadores") as t:
        t.drop_column("ubicacion_aproximada")

    with op.batch_alter_table("empresas") as t:
        t.drop_constraint(FK_EMPRESA_USUARIO, type_="foreignkey")
        t.drop_index(t.f("ix_empresas_usuario_id"))
        t.drop_column("creado_en")
        t.drop_column("publica")
        t.drop_column("usuario_id")

    with op.batch_alter_table("usuarios") as t:
        t.drop_index(t.f("ix_usuarios_correo"))
    op.drop_table("usuarios")
