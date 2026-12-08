"""SAD Carcinicultura — Ativo total e patrimônio líquido da organização (base do ROA e do ROE, RF-019)."""

import uuid
from datetime import date

from sqlalchemy import Date, ForeignKey, Numeric, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from src.database import Base
from src.models.base import AuditMixin


class BasePatrimonial(AuditMixin, Base):
    """Valores do balanço numa data; o ciclo usa a mais recente até a sua despesca final (ou hoje)."""

    __tablename__ = "bases_patrimoniais"
    __table_args__ = (UniqueConstraint("organizacao_id", "data_referencia", name="uq_base_patrimonial_data"),)

    organizacao_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("organizacoes.id"),
        nullable=False,
        index=True,
    )
    data_referencia: Mapped[date] = mapped_column(Date, nullable=False)
    ativo_total_rs: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False)
    patrimonio_liquido_rs: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False)
    observacao: Mapped[str | None] = mapped_column(String(200), nullable=True)
