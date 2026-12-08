"""rentabilidade: ativo total e patrimônio líquido por organização e lucro líquido do ciclo

Cria bases_patrimoniais (valores do balanço da organização numa data de referência, base do
ROA e do ROE) e a coluna ciclos_produtivos.lucro_liquido_rs, informada pelo gestor no ciclo
encerrado.

Só cria o que faltar (conferido pelo inspetor), como as migrações anteriores.

Revision ID: 0013
Revises: 0012
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0013"
down_revision: Union[str, Sequence[str], None] = "0012"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    inspetor = sa.inspect(op.get_bind())
    if "bases_patrimoniais" not in inspetor.get_table_names():
        op.create_table(
            "bases_patrimoniais",
            sa.Column("id", sa.UUID(), server_default=sa.text("(gen_random_uuid())"), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
            sa.Column("organizacao_id", sa.UUID(), nullable=False),
            sa.Column("data_referencia", sa.Date(), nullable=False),
            sa.Column("ativo_total_rs", sa.Numeric(14, 2), nullable=False),
            sa.Column("patrimonio_liquido_rs", sa.Numeric(14, 2), nullable=False),
            sa.Column("observacao", sa.String(200), nullable=True),
            sa.ForeignKeyConstraint(["organizacao_id"], ["organizacoes.id"]),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("organizacao_id", "data_referencia", name="uq_base_patrimonial_data"),
        )
        op.create_index("ix_bases_patrimoniais_organizacao_id", "bases_patrimoniais", ["organizacao_id"])

    colunas = {c["name"] for c in inspetor.get_columns("ciclos_produtivos")}
    if "lucro_liquido_rs" not in colunas:
        with op.batch_alter_table("ciclos_produtivos") as batch:
            batch.add_column(sa.Column("lucro_liquido_rs", sa.Numeric(12, 2), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("ciclos_produtivos") as batch:
        batch.drop_column("lucro_liquido_rs")
    op.drop_table("bases_patrimoniais")
