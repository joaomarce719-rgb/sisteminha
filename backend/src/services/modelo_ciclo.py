"""SAD Carcinicultura — Liga o ciclo do banco ao módulo biológico (séries, calibração, parâmetros)."""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.models.ciclo_produtivo import CicloProdutivo
from src.models.modelo_ciclo import ParametrosCalibrados
from src.services.modelos_biologicos import (
    BiometryPoint,
    GrowthParams,
    SurvivalParams,
    SurvivalPoint,
    fit_growth_params,
    fit_survival_params,
)
from src.services.sobrevivencia import ordenar


@dataclass(frozen=True)
class Calibracao:
    growth: GrowthParams
    survival: SurvivalParams
    pontos_crescimento: int
    pontos_sobrevivencia: int
    id: UUID | None = None
    created_at: object = None


def serie_biometrias(ciclo: CicloProdutivo) -> list[BiometryPoint]:
    """(dia de cultivo, peso médio) de cada biometria."""
    return [
        BiometryPoint(day=(b.data_medicao - ciclo.data_povoamento).days, weight_g=float(b.peso_medio_g))
        for b in sorted(ciclo.biometrias, key=lambda b: b.data_medicao)
    ]


def serie_sobrevivencia(ciclo: CicloProdutivo) -> list[SurvivalPoint]:
    """Sobrevivência estimada (fração) em cada data de biometria: a do último manejo até a data.

    Datas sem manejo anterior ficam de fora (não há estimativa, só o 100% inicial).
    """
    manejos = [m for m in ordenar(ciclo.manejos_alimentares) if m.taxa_sobrevivencia_estimada_fuzzy is not None]
    pontos = []
    for b in sorted(ciclo.biometrias, key=lambda b: b.data_medicao):
        ate = [m for m in manejos if m.data_registro <= b.data_medicao]
        if ate:
            pontos.append(SurvivalPoint(
                day=(b.data_medicao - ciclo.data_povoamento).days,
                survival=ate[-1].taxa_sobrevivencia_estimada_fuzzy / 100.0,
            ))
    return pontos


def calibrar(ciclo: CicloProdutivo) -> Calibracao:
    bio, sob = serie_biometrias(ciclo), serie_sobrevivencia(ciclo)
    return Calibracao(fit_growth_params(bio), fit_survival_params(sob), len(bio), len(sob))


def para_registro(ciclo_id: UUID, c: Calibracao) -> ParametrosCalibrados:
    return ParametrosCalibrados(
        ciclo_id=ciclo_id, l_inf=c.growth.L_inf, k=c.growth.k, t0=c.growth.t0, s0=c.survival.s0,
        lambda_=c.survival.lambda_, fonte_crescimento=c.growth.fonte, fonte_sobrevivencia=c.survival.fonte,
        pontos_crescimento=c.pontos_crescimento, pontos_sobrevivencia=c.pontos_sobrevivencia,
    )


def ultima_calibracao(db: Session, ciclo_id: UUID) -> Calibracao | None:
    p = db.scalars(
        select(ParametrosCalibrados)
        .where(ParametrosCalibrados.ciclo_id == ciclo_id)
        .order_by(ParametrosCalibrados.created_at.desc())
        .limit(1)
    ).first()
    if p is None:
        return None
    return Calibracao(
        GrowthParams(p.l_inf, p.k, p.t0, p.fonte_crescimento),
        SurvivalParams(p.s0, p.lambda_, p.fonte_sobrevivencia),
        p.pontos_crescimento, p.pontos_sobrevivencia, p.id, p.created_at,
    )


def calibracao_atualizada(db: Session, ciclo: CicloProdutivo) -> Calibracao | None:
    """A última calibração gravada, se nenhuma biometria foi lançada ou editada depois dela."""
    c = ultima_calibracao(db, ciclo.id)
    if c is None:
        return None
    if any(max(b.created_at, b.updated_at) > c.created_at for b in ciclo.biometrias):
        return None
    return c


def calibracao_vigente(db: Session, ciclo: CicloProdutivo) -> Calibracao:
    """A calibração gravada ainda atual ou, sem ela, uma calculada na hora com os dados de agora."""
    return calibracao_atualizada(db, ciclo) or calibrar(ciclo)


def parametros_out(c: Calibracao) -> dict:
    return dict(
        id=c.id, l_inf=c.growth.L_inf, k=c.growth.k, t0=c.growth.t0, s0=c.survival.s0,
        lambda_=c.survival.lambda_, fonte_crescimento=c.growth.fonte, fonte_sobrevivencia=c.survival.fonte,
        pontos_crescimento=c.pontos_crescimento, pontos_sobrevivencia=c.pontos_sobrevivencia,
        created_at=c.created_at,
    )
