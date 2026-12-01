"""modelos do ciclo: parâmetros calibrados, resultados de otimização e avaliações fuzzy

Cria parametros_calibrados (von Bertalanffy e sobrevivência exponencial ajustados ou de
literatura), resultados_otimizacao (dia ótimo e ΔV máximo por método, grade com a série
ΔV × dia em JSON) e avaliacoes_fuzzy (histórico do fuzzy de risco do lote). Todas ligadas ao
ciclo, que faz o papel do "lote" da especificação técnica.

Só cria o que faltar (conferido pelo inspetor), como as migrações anteriores.

Revision ID: 0012
Revises: 0011
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0012"
down_revision: Union[str, Sequence[str], None] = "0011"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _comuns() -> list[sa.Column]:
    return [
        sa.Column("id", sa.UUID(), server_default=sa.text("(gen_random_uuid())"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("ciclo_id", sa.UUID(), nullable=False),
    ]


def _criar(nome: str, *colunas: sa.Column) -> None:
    if nome in sa.inspect(op.get_bind()).get_table_names():
        return
    op.create_table(
        nome,
        *_comuns(),
        *colunas,
        sa.ForeignKeyConstraint(["ciclo_id"], ["ciclos_produtivos.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(f"ix_{nome}_ciclo_id", nome, ["ciclo_id"])


def upgrade() -> None:
    _criar(
        "parametros_calibrados",
        sa.Column("l_inf", sa.Float(), nullable=False),
        sa.Column("k", sa.Float(), nullable=False),
        sa.Column("t0", sa.Float(), nullable=False),
        sa.Column("s0", sa.Float(), nullable=False),
        sa.Column("lambda_", sa.Float(), nullable=False),
        sa.Column("fonte_crescimento", sa.String(10), nullable=False),
        sa.Column("fonte_sobrevivencia", sa.String(10), nullable=False),
        sa.Column("pontos_crescimento", sa.Integer(), nullable=False),
        sa.Column("pontos_sobrevivencia", sa.Integer(), nullable=False),
    )
    _criar(
        "resultados_otimizacao",
        sa.Column("metodo", sa.String(10), nullable=False),
        sa.Column("dia_otimo", sa.Integer(), nullable=False),
        sa.Column("delta_v_max", sa.Numeric(12, 2), nullable=False),
        sa.Column("serie", sa.JSON(), nullable=True),
    )
    _criar(
        "avaliacoes_fuzzy",
        sa.Column("fca", sa.Float(), nullable=False),
        sa.Column("desvio_sobrevivencia", sa.Float(), nullable=False),
        sa.Column("variacao_racao", sa.Float(), nullable=False),
        sa.Column("score_risco", sa.Float(), nullable=False),
        sa.Column("categoria", sa.String(5), nullable=False),
    )


def downgrade() -> None:
    for nome in ("avaliacoes_fuzzy", "resultados_otimizacao", "parametros_calibrados"):
        op.drop_table(nome)
