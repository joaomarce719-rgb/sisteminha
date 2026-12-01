"""SAD Carcinicultura — Resultados dos modelos do ciclo (calibração, otimização e risco fuzzy).

Na especificação técnica estas tabelas apontam para `lotes.id`; aqui o lote é o ciclo produtivo.
"""

import uuid

from sqlalchemy import JSON, Float, ForeignKey, Integer, Numeric, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from src.database import Base
from src.models.base import AuditMixin


def _ciclo_fk() -> Mapped[uuid.UUID]:
    return mapped_column(
        UUID(as_uuid=True), ForeignKey("ciclos_produtivos.id", ondelete="CASCADE"), nullable=False, index=True
    )


class ParametrosCalibrados(AuditMixin, Base):
    """Saída de fit_growth_params + fit_survival_params; created_at é o calibrado_em."""

    __tablename__ = "parametros_calibrados"

    ciclo_id: Mapped[uuid.UUID] = _ciclo_fk()
    l_inf: Mapped[float] = mapped_column(Float, nullable=False)
    k: Mapped[float] = mapped_column(Float, nullable=False)
    t0: Mapped[float] = mapped_column(Float, nullable=False)
    s0: Mapped[float] = mapped_column(Float, nullable=False)
    lambda_: Mapped[float] = mapped_column(Float, nullable=False)
    fonte_crescimento: Mapped[str] = mapped_column(String(10), nullable=False)  # ajustado | literatura
    fonte_sobrevivencia: Mapped[str] = mapped_column(String(10), nullable=False)
    pontos_crescimento: Mapped[int] = mapped_column(Integer, nullable=False)
    pontos_sobrevivencia: Mapped[int] = mapped_column(Integer, nullable=False)


class ResultadoOtimizacao(AuditMixin, Base):
    """Um registro por método (grade ou scalar); a série ΔV × dia fica em `serie` (só na grade)."""

    __tablename__ = "resultados_otimizacao"

    ciclo_id: Mapped[uuid.UUID] = _ciclo_fk()
    metodo: Mapped[str] = mapped_column(String(10), nullable=False)
    dia_otimo: Mapped[int] = mapped_column(Integer, nullable=False)
    delta_v_max: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    serie: Mapped[list | None] = mapped_column(JSON, nullable=True)


class AvaliacaoFuzzy(AuditMixin, Base):
    """Histórico das avaliações do fuzzy de risco do lote."""

    __tablename__ = "avaliacoes_fuzzy"

    ciclo_id: Mapped[uuid.UUID] = _ciclo_fk()
    fca: Mapped[float] = mapped_column(Float, nullable=False)
    desvio_sobrevivencia: Mapped[float] = mapped_column(Float, nullable=False)
    variacao_racao: Mapped[float] = mapped_column(Float, nullable=False)
    score_risco: Mapped[float] = mapped_column(Float, nullable=False)
    categoria: Mapped[str] = mapped_column(String(5), nullable=False)
