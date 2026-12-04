"""F3: días de teletrabajo actuales (línea base). Las filas que ya existen quedan con 0.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("trabajadores") as t:
        t.add_column(sa.Column("dias_teletrabajo_actuales", sa.Integer(), nullable=False, server_default="0"))


def downgrade() -> None:
    with op.batch_alter_table("trabajadores") as t:
        t.drop_column("dias_teletrabajo_actuales")
