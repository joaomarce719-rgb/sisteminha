"""SAD Carcinicultura — Módulo Fuzzy de risco do lote (scikit-fuzzy).

Segundo sistema fuzzy, ao lado do de sobrevivência (fuzzy_engine.py), conforme a especificação
técnica dos módulos. Entradas: FCA (0–3), desvio de sobrevivência real − projetada (−30 a +10
pontos percentuais) e variação do consumo de ração real vs. esperado (−20% a +20%). Saída:
risco_lote de 0 a 100, defuzzificado pelo centróide.

As faixas baixo/médio/alto de cada entrada são as da especificação, com sobreposição nas bordas
para nenhum valor ficar sem pertinência. As regras seguem o sentido zootécnico: o risco sobe
com FCA alta, com sobrevivência abaixo da projetada (desvio "baixo") e com queda de consumo
(variação "baixa"); consumo acima do esperado pesa menos (sobra e desperdício). A regra de cada
combinação é a pior severidade entre as três entradas, o que cobre as 27 combinações.
Obs.: a amostra de regras da especificação ("baixo, baixo, baixo → baixo") lê "baixo" do desvio
como bom, o que contradiz as faixas (−30% a −15% é perda grande); aqui vale o sentido das faixas.
"""

from __future__ import annotations

from functools import lru_cache
from itertools import product

import numpy as np
import skfuzzy as fuzz
from skfuzzy import control as ctrl

UNIVERSO_FCA = (0.0, 3.0)
UNIVERSO_DESVIO = (-30.0, 10.0)
UNIVERSO_RACAO = (-20.0, 20.0)

# severidade (0 = baixo risco, 1 = médio, 2 = alto) de cada conjunto de entrada
_SEVERIDADE = {
    "fca": {"baixo": 0, "medio": 1, "alto": 2},
    "desvio": {"baixo": 2, "medio": 1, "alto": 0},
    "racao": {"baixo": 2, "medio": 0, "alto": 1},
}
_RISCO = ("baixo", "medio", "alto")


def build_fuzzy_system() -> ctrl.ControlSystem:
    """Monta antecedentes, consequente, pertinências triangulares (trimf) e a base de 27 regras."""
    fca = ctrl.Antecedent(np.arange(0.0, 3.001, 0.01), "fca")
    desvio = ctrl.Antecedent(np.arange(-30.0, 10.001, 0.1), "desvio")
    racao = ctrl.Antecedent(np.arange(-20.0, 20.001, 0.1), "racao")
    risco = ctrl.Consequent(np.arange(0.0, 100.001, 0.5), "risco_lote")  # centróide é o padrão

    fca["baixo"] = fuzz.trimf(fca.universe, [0.0, 0.0, 1.2])
    fca["medio"] = fuzz.trimf(fca.universe, [1.0, 1.4, 1.8])
    fca["alto"] = fuzz.trimf(fca.universe, [1.6, 3.0, 3.0])
    desvio["baixo"] = fuzz.trimf(desvio.universe, [-30.0, -30.0, -12.0])
    desvio["medio"] = fuzz.trimf(desvio.universe, [-18.0, -10.0, -2.0])
    desvio["alto"] = fuzz.trimf(desvio.universe, [-8.0, 10.0, 10.0])
    racao["baixo"] = fuzz.trimf(racao.universe, [-20.0, -20.0, -2.0])
    racao["medio"] = fuzz.trimf(racao.universe, [-8.0, 0.0, 8.0])
    racao["alto"] = fuzz.trimf(racao.universe, [2.0, 20.0, 20.0])
    risco["baixo"] = fuzz.trimf(risco.universe, [0.0, 0.0, 35.0])
    risco["medio"] = fuzz.trimf(risco.universe, [30.0, 50.0, 70.0])
    risco["alto"] = fuzz.trimf(risco.universe, [65.0, 100.0, 100.0])

    regras = [
        ctrl.Rule(
            fca[f] & desvio[d] & racao[r],
            risco[_RISCO[max(_SEVERIDADE["fca"][f], _SEVERIDADE["desvio"][d], _SEVERIDADE["racao"][r])]],
        )
        for f, d, r in product(("baixo", "medio", "alto"), repeat=3)
    ]
    return ctrl.ControlSystem(regras)


@lru_cache(maxsize=1)
def _sistema() -> ctrl.ControlSystem:
    return build_fuzzy_system()


def nova_simulacao() -> ctrl.ControlSystemSimulation:
    return ctrl.ControlSystemSimulation(_sistema())


def _limitar(valor: float, universo: tuple[float, float]) -> float:
    return min(max(valor, universo[0]), universo[1])


def evaluate_fuzzy_risk(
    fca: float, surv_dev: float, feed_var: float, system: ctrl.ControlSystemSimulation | None = None
) -> float:
    """Score de risco (0–100). Valores fora do universo são levados à borda."""
    sim = system or nova_simulacao()
    sim.input["fca"] = _limitar(fca, UNIVERSO_FCA)
    sim.input["desvio"] = _limitar(surv_dev, UNIVERSO_DESVIO)
    sim.input["racao"] = _limitar(feed_var, UNIVERSO_RACAO)
    sim.compute()
    return float(sim.output["risco_lote"])


def categoria_risco(score: float) -> str:
    """Categoria pela faixa do score; nas sobreposições (30–35 e 65–70) o corte é o meio."""
    if score < 32.5:
        return "BAIXO"
    if score < 67.5:
        return "MEDIO"
    return "ALTO"
