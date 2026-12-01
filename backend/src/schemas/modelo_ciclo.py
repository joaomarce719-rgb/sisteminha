"""SAD Carcinicultura — Schemas dos modelos do ciclo (calibração, curva, otimização e risco fuzzy).

Taxas na API em percentual, como no resto do sistema; o núcleo de cálculo usa fração.
"""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ParametrosOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID | None = None  # None quando calculado na hora, sem calibração gravada
    l_inf: float
    k: float
    t0: float
    s0: float
    lambda_: float
    fonte_crescimento: str
    fonte_sobrevivencia: str
    pontos_crescimento: int
    pontos_sobrevivencia: int
    created_at: datetime | None = None


class PontoPeso(BaseModel):
    dia: int
    peso_g: float


class PontoSobrevivencia(BaseModel):
    dia: int
    sobrevivencia_pct: float


class CurvaCrescimentoOut(BaseModel):
    parametros: ParametrosOut
    dia_atual: int
    biometrias: list[PontoPeso]
    curva: list[PontoPeso]
    sobrevivencia_real: list[PontoSobrevivencia]
    sobrevivencia_curva: list[PontoSobrevivencia]


class PontoOtimizacao(BaseModel):
    dia: int
    delta_v_rs: float
    peso_g: float
    biomassa_kg: float
    receita_rs: float
    custo_rs: float
    lucro_rs: float


class OtimizacaoOut(BaseModel):
    dia_atual: int
    dia_otimo: int
    delta_v_max_rs: float
    dia_otimo_scalar: int
    delta_v_scalar_rs: float
    convergiu: bool  # grade e minimize_scalar a no máximo 1 dia
    serie: list[PontoOtimizacao]
    parametros: ParametrosOut
    premissas: list[str]


class RiscoFuzzyRequest(BaseModel):
    """Entradas informadas à mão; fora do universo das variáveis fuzzy é recusado (422)."""

    model_config = ConfigDict(extra="forbid")

    fca: float = Field(..., ge=0, le=3.0)
    desvio_sobrevivencia: float = Field(..., ge=-30, le=10, description="Real − projetada, em pontos percentuais")
    variacao_racao: float = Field(..., ge=-20, le=20, description="Consumo real vs. esperado, em %")


class RiscoFuzzyOut(BaseModel):
    score: float
    categoria: str  # BAIXO | MEDIO | ALTO
    fca: float
    desvio_sobrevivencia: float
    variacao_racao: float
    origem: str  # INFORMADO | CALCULADO
    premissas: list[str]
