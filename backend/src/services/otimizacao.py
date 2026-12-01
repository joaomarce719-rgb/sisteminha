"""SAD Carcinicultura — Módulo de Otimização do dia de despesca (ΔV × dia).

Roda o módulo biológico (von Bertalanffy + sobrevivência) e o financeiro para cada dia candidato.
O método principal é a varredura em grade de dias inteiros; minimize_scalar só confere o ótimo,
pois o dia de despesca é discreto. Assinaturas conforme a especificação técnica dos módulos.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from scipy.optimize import minimize_scalar

from src.services.modelos_biologicos import (
    GrowthParams,
    SurvivalParams,
    survival_rate,
    weight_von_bertalanffy,
)


@dataclass(frozen=True)
class ScenarioResult:
    day: int
    weight_g: float
    biomass_kg: float
    revenue: float
    cost: float
    profit: float


@dataclass(frozen=True)
class CycleParams:
    """Tudo o que a otimização precisa de um ciclo, já extraído do banco."""

    growth: GrowthParams
    survival: SurvivalParams
    pos_larvas: int
    current_day: int
    accumulated_cost: float  # custos lançados até hoje (R$)
    daily_cost: float  # custo de manter o viveiro por mais um dia (R$/dia)
    price_per_kg: Callable[[float], float]  # preço (R$/kg) para um peso médio (g)
    sold_animals: int = 0  # animais já vendidos em desbastes
    realized_revenue: float = 0.0  # receita das vendas já feitas (R$)


@dataclass
class OptimizationResult:
    best_day: int
    best_delta_v: float
    series: list[tuple[int, float]] = field(default_factory=list)


# FCA, ROA e ROE já existem em decision_engine (calcular_fca, calcular_roa, calcular_roe).
def revenue(biomass_kg: float, price_per_kg: float) -> float:
    return biomass_kg * price_per_kg


def total_cost(feed_cost: float, other_costs: float) -> float:
    return feed_cost + other_costs


def profit(revenue: float, total_cost: float) -> float:
    return revenue - total_cost


def delta_v(result_a: ScenarioResult, result_b: ScenarioResult) -> float:
    """ΔV = lucro do cenário B − lucro do cenário A (B = despescar no dia candidato, A = hoje)."""
    return result_b.profit - result_a.profit


def scenario(day: float, cycle: CycleParams) -> ScenarioResult:
    """Cenário de despescar no dia `day` (≥ dia atual): peso, biomassa, receita, custo e lucro."""
    weight = weight_von_bertalanffy(day, cycle.growth)
    vivos = max(cycle.pos_larvas * survival_rate(day, cycle.survival) - cycle.sold_animals, 0.0)
    biomass = vivos * weight / 1000.0
    receita = revenue(biomass, cycle.price_per_kg(weight)) + cycle.realized_revenue
    custo = total_cost(cycle.accumulated_cost, cycle.daily_cost * max(day - cycle.current_day, 0.0))
    return ScenarioResult(
        day=round(day), weight_g=weight, biomass_kg=biomass, revenue=receita, cost=custo,
        profit=profit(receita, custo),
    )


def delta_v_objective(harvest_day: float, cycle: CycleParams) -> float:
    """ΔV de despescar em harvest_day em vez de hoje (função objetivo a maximizar)."""
    return delta_v(scenario(cycle.current_day, cycle), scenario(harvest_day, cycle))


def optimize_harvest_day_grid(cycle: CycleParams, day_range: range) -> OptimizationResult:
    """Varredura completa dos dias inteiros; empate fica com o dia mais cedo."""
    series = [(d, delta_v_objective(d, cycle)) for d in day_range]
    best_day, best = max(series, key=lambda p: (p[1], -p[0]))
    return OptimizationResult(best_day=best_day, best_delta_v=best, series=series)


def optimize_harvest_day_scalar(cycle: CycleParams, bounds: tuple[float, float]) -> OptimizationResult:
    """Confere o ótimo da grade com minimize_scalar (método bounded) sobre o dia contínuo."""
    res = minimize_scalar(lambda d: -delta_v_objective(d, cycle), bounds=bounds, method="bounded")
    best_day = int(round(res.x))
    return OptimizationResult(best_day=best_day, best_delta_v=delta_v_objective(best_day, cycle))
