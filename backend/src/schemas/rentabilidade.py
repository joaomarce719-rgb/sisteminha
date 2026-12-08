"""SAD Carcinicultura — Schemas da base patrimonial e da rentabilidade (ROA e ROE) do ciclo."""

from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, Field


class BasePatrimonialCreate(BaseModel):
    data_referencia: date
    # limites de Numeric(14, 2)
    ativo_total_rs: float = Field(..., gt=0, lt=1e12)
    patrimonio_liquido_rs: float = Field(..., gt=0, lt=1e12)
    observacao: str | None = Field(None, max_length=200)


class BasePatrimonialResponse(BaseModel):
    id: UUID
    data_referencia: date
    ativo_total_rs: float
    patrimonio_liquido_rs: float
    observacao: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


class LucroLiquidoUpdate(BaseModel):
    # None apaga o valor informado; limites de Numeric(12, 2)
    lucro_liquido_rs: float | None = Field(..., gt=-1e10, lt=1e10)


class RentabilidadeCiclo(BaseModel):
    """ROA e ROE do ciclo; cada indicador vem None quando falta a sua entrada (RN-014)."""

    # base usada: a mais recente com data até a despesca final (ou até hoje, ciclo aberto)
    base_data_referencia: date | None
    ativo_total_rs: float | None
    patrimonio_liquido_rs: float | None
    # lucro operacional = lucro realizado (receita das vendas − custos lançados)
    lucro_operacional_rs: float
    lucro_liquido_rs: float | None
    roa_operacional_pct: float | None
    roe_operacional_pct: float | None
    roa_liquido_pct: float | None
    roe_liquido_pct: float | None
    entradas_faltantes: list[str]
