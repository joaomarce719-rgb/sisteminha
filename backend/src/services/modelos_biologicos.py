"""SAD Carcinicultura — Módulo de Cálculo Biológico (crescimento, sobrevivência, biomassa).

Nomes e assinaturas seguem a "Especificação Técnica de Implementação — Módulos do SAD" para
que o texto do TCC cite as funções como estão. Unidades: peso em g, biomassa em kg, tempo em
dias de cultivo e sobrevivência como fração decimal (0–1).
"""

from __future__ import annotations

import math
import warnings
from dataclasses import dataclass

import numpy as np
from scipy.optimize import OptimizeWarning, curve_fit

FONTE_AJUSTADO = "ajustado"
FONTE_LITERATURA = "literatura"
MIN_PONTOS_AJUSTE = 3


@dataclass(frozen=True)
class GrowthParams:
    """Parâmetros de von Bertalanffy: peso assintótico (g), taxa de crescimento (1/dia) e t0 (dia)."""

    L_inf: float
    k: float
    t0: float
    fonte: str = FONTE_LITERATURA


@dataclass(frozen=True)
class SurvivalParams:
    """Sobrevivência inicial (fração) e taxa de decaimento diária."""

    s0: float
    lambda_: float
    fonte: str = FONTE_LITERATURA


@dataclass(frozen=True)
class BiometryPoint:
    day: float
    weight_g: float


@dataclass(frozen=True)
class SurvivalPoint:
    day: float
    survival: float  # fração 0–1


# shortcut: valores provisórios (≈ 20 g aos 90 dias, 30 g aos 140; 70% de sobrevivência aos 120 dias),
# não vêm de uma referência; trocar pelos de literatura de L. vannamei citados no TCC I.
LITERATURA_CRESCIMENTO = GrowthParams(L_inf=40.0, k=0.0175, t0=0.0, fonte=FONTE_LITERATURA)
LITERATURA_SOBREVIVENCIA = SurvivalParams(s0=1.0, lambda_=0.003, fonte=FONTE_LITERATURA)


def _vb(t, L_inf, k, t0):
    return L_inf * (1.0 - np.exp(-k * (t - t0))) ** 3


def weight_von_bertalanffy(t_days: float, params: GrowthParams) -> float:
    """Peso projetado (g) no dia t_days: W(t) = L_inf × (1 − e^(−k×(t − t0)))³."""
    if t_days <= params.t0:
        return 0.0
    return float(_vb(t_days, params.L_inf, params.k, params.t0))


def weight_linear(t_days: float, w0: float, growth_rate_g_per_day: float) -> float:
    """Fallback / conferência de sanidade: W(t) = w0 + taxa × t."""
    return w0 + growth_rate_g_per_day * t_days


def fit_growth_params(biometry: list[BiometryPoint]) -> GrowthParams:
    """Ajusta L_inf, k e t0 às biometrias com curve_fit; com menos de 3 pontos (ou sem convergência)
    devolve os parâmetros de literatura."""
    pontos = [p for p in biometry if p.weight_g > 0]
    if len(pontos) < MIN_PONTOS_AJUSTE:
        return LITERATURA_CRESCIMENTO
    dias = np.array([p.day for p in pontos], dtype=float)
    pesos = np.array([p.weight_g for p in pontos], dtype=float)
    p0 = [max(pesos.max() * 1.5, LITERATURA_CRESCIMENTO.L_inf), LITERATURA_CRESCIMENTO.k, 0.0]
    limites = ([pesos.max(), 1e-4, -60.0], [250.0, 0.2, float(dias.min())])
    p0[2] = min(0.0, float(dias.min()) - 1.0)  # curve_fit exige x0 dentro dos limites
    try:
        with warnings.catch_warnings():  # covariância indefinida com poucos pontos não invalida o ajuste
            warnings.simplefilter("ignore", OptimizeWarning)
            (L_inf, k, t0), _ = curve_fit(_vb, dias, pesos, p0=p0, bounds=limites, maxfev=20_000)
    except (RuntimeError, ValueError):
        return LITERATURA_CRESCIMENTO
    return GrowthParams(L_inf=float(L_inf), k=float(k), t0=float(t0), fonte=FONTE_AJUSTADO)


def _exp(t, s0, lambda_):
    return s0 * np.exp(-lambda_ * t)


def survival_rate(t_days: float, params: SurvivalParams) -> float:
    """Fração sobrevivente no dia t_days: S(t) = s0 × e^(−λ×t)."""
    return float(params.s0 * math.exp(-params.lambda_ * max(t_days, 0.0)))


def fit_survival_params(survival_series: list[SurvivalPoint]) -> SurvivalParams:
    """Ajusta s0 e λ à série de sobrevivência; mesmo fallback de literatura do crescimento."""
    if len(survival_series) < MIN_PONTOS_AJUSTE:
        return LITERATURA_SOBREVIVENCIA
    dias = np.array([p.day for p in survival_series], dtype=float)
    sobrev = np.array([p.survival for p in survival_series], dtype=float)
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", OptimizeWarning)
            (s0, lambda_), _ = curve_fit(
                _exp, dias, sobrev, p0=[0.99, LITERATURA_SOBREVIVENCIA.lambda_], bounds=([0.01, 0.0], [1.0, 0.1])
            )
    except (RuntimeError, ValueError):
        return LITERATURA_SOBREVIVENCIA
    return SurvivalParams(s0=float(s0), lambda_=float(lambda_), fonte=FONTE_AJUSTADO)


def biomass_kg(density_per_m2: float, area_m2: float, avg_weight_g: float, survival: float) -> float:
    """Biomassa (kg) = densidade × área × sobrevivência × peso médio / 1000."""
    return density_per_m2 * area_m2 * survival * avg_weight_g / 1000.0


def mape_pct(reais: list[float], previstos: list[float]) -> float:
    """Erro percentual absoluto médio (%), usado na validação externa contra a biometria seguinte."""
    pares = [(r, p) for r, p in zip(reais, previstos) if r]
    return 100.0 * sum(abs(r - p) / abs(r) for r, p in pares) / len(pares)
