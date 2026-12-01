"""Módulos da especificação técnica: biológico, otimização, fuzzy de risco e rotas do ciclo.

Inclui a validação externa (4.2.2) com dados reais da Fazenda Saquinho: critério declarado
antes de rodar, MAPE < 10% na previsão da biometria seguinte.
"""

import math

import pytest

from src.services.fuzzy_risco import build_fuzzy_system, categoria_risco, evaluate_fuzzy_risk
from src.services.modelos_biologicos import (
    LITERATURA_CRESCIMENTO,
    LITERATURA_SOBREVIVENCIA,
    BiometryPoint,
    GrowthParams,
    SurvivalParams,
    SurvivalPoint,
    biomass_kg,
    fit_growth_params,
    fit_survival_params,
    mape_pct,
    survival_rate,
    weight_linear,
    weight_von_bertalanffy,
)
from src.services.otimizacao import (
    CycleParams,
    ScenarioResult,
    delta_v,
    delta_v_objective,
    optimize_harvest_day_grid,
    optimize_harvest_day_scalar,
)

# 7º ciclo, Viveiro 1 da Fazenda Saquinho (povoado em 09/04/2026): (dia de cultivo, peso médio g)
SAQUINHO_C7 = [
    (2, 4), (9, 7), (16, 11.5), (23, 12), (30, 15.2), (37, 17.2), (44, 19.2), (51, 21.2), (58, 24.2),
    (65, 25.9), (72, 28.5), (79, 29), (86, 31), (93, 32.5), (100, 33.3), (107, 36.3), (114, 37),
    (121, 37), (128, 38.5), (135, 40), (138, 39),
]
# 6º ciclo (povoado em 17/12/2025)
SAQUINHO_C6 = [(31, 5), (38, 7), (45, 9), (52, 11), (59, 12.5), (66, 16.21), (73, 18.5), (80, 20.5), (86, 21.5)]
MAPE_MAXIMO = 10.0


# ── Módulo biológico ────────────────────────────────────────


def test_von_bertalanffy_calculo_a_mao():
    p = GrowthParams(L_inf=40.0, k=0.02, t0=0.0)
    esperado = 40.0 * (1 - math.exp(-0.02 * 100)) ** 3  # 25,86 g
    assert weight_von_bertalanffy(100, p) == pytest.approx(esperado)
    assert weight_von_bertalanffy(0, p) == 0.0


def test_peso_linear():
    assert weight_linear(10, 2.0, 0.25) == pytest.approx(4.5)


def test_ajuste_recupera_parametros_conhecidos():
    real = GrowthParams(L_inf=42.0, k=0.018, t0=-5.0)
    pontos = [BiometryPoint(d, weight_von_bertalanffy(d, real)) for d in range(10, 130, 10)]
    p = fit_growth_params(pontos)
    assert p.fonte == "ajustado"
    assert p.L_inf == pytest.approx(42.0, rel=0.02)
    assert p.k == pytest.approx(0.018, rel=0.05)


def test_poucos_pontos_usa_literatura():
    assert fit_growth_params([BiometryPoint(30, 5), BiometryPoint(40, 8)]) == LITERATURA_CRESCIMENTO
    assert fit_survival_params([SurvivalPoint(30, 0.9)]) == LITERATURA_SOBREVIVENCIA


def test_sobrevivencia_exponencial_e_ajuste():
    p = SurvivalParams(s0=0.95, lambda_=0.004)
    assert survival_rate(50, p) == pytest.approx(0.95 * math.exp(-0.2))
    serie = [SurvivalPoint(d, survival_rate(d, p)) for d in range(10, 120, 15)]
    q = fit_survival_params(serie)
    assert q.fonte == "ajustado"
    assert q.s0 == pytest.approx(0.95, rel=0.01) and q.lambda_ == pytest.approx(0.004, rel=0.02)


def test_biomassa():
    # 25 PL/m² × 3.150 m² × 70% × 20 g = 1.102,5 kg
    assert biomass_kg(25, 3150, 20, 0.70) == pytest.approx(1102.5)


@pytest.mark.parametrize("serie", [SAQUINHO_C7, SAQUINHO_C6], ids=["7o_ciclo", "6o_ciclo"])
def test_validacao_externa_mape(serie):
    """Ajusta com as n primeiras biometrias e prevê a n+1 (a partir de 3 pontos)."""
    reais, previstos = [], []
    for n in range(3, len(serie)):
        p = fit_growth_params([BiometryPoint(d, w) for d, w in serie[:n]])
        dia, peso = serie[n]
        reais.append(peso)
        previstos.append(weight_von_bertalanffy(dia, p))
    assert mape_pct(reais, previstos) < MAPE_MAXIMO


# ── Financeiro e otimização ─────────────────────────────────


def _ciclo_exemplo(**kw) -> CycleParams:
    base = dict(
        growth=GrowthParams(L_inf=46.0, k=0.017, t0=-36.6), survival=SurvivalParams(1.0, 0.0025),
        pos_larvas=30_000, current_day=80, accumulated_cost=5_000.0, daily_cost=90.0,
        price_per_kg=lambda w: 18 + 0.4 * (w - 10),
    )
    return CycleParams(**{**base, **kw})


def test_delta_v_entre_cenarios():
    a = ScenarioResult(day=80, weight_g=25, biomass_kg=600, revenue=15_000, cost=5_000, profit=10_000)
    b = ScenarioResult(day=90, weight_g=28, biomass_kg=650, revenue=17_000, cost=5_900, profit=11_100)
    assert delta_v(a, b) == pytest.approx(1_100)


def test_delta_v_hoje_e_zero_e_custo_diario_pesa():
    ciclo = _ciclo_exemplo()
    assert delta_v_objective(80, ciclo) == pytest.approx(0.0)
    caro = _ciclo_exemplo(daily_cost=2_000.0)
    assert delta_v_objective(100, caro) < delta_v_objective(100, ciclo)


def test_grade_e_scalar_convergem():
    ciclo = _ciclo_exemplo()
    grade = optimize_harvest_day_grid(ciclo, range(80, 181))
    escalar = optimize_harvest_day_scalar(ciclo, (80, 180))
    assert abs(grade.best_day - escalar.best_day) <= 1
    assert len(grade.series) == 101
    assert grade.best_delta_v == max(dv for _, dv in grade.series)


def test_otimo_hoje_quando_esperar_so_custa():
    ciclo = _ciclo_exemplo(daily_cost=50_000.0)
    assert optimize_harvest_day_grid(ciclo, range(80, 121)).best_day == 80


# ── Fuzzy de risco ──────────────────────────────────────────

NEUTRO = dict(fca=0.5, surv_dev=5.0, feed_var=0.0)


def test_sistema_tem_27_regras():
    assert len(list(build_fuzzy_system().rules)) == 27


def test_tudo_bom_e_risco_baixo():
    assert categoria_risco(evaluate_fuzzy_risk(**NEUTRO)) == "BAIXO"


@pytest.mark.parametrize(
    "campo, valores, esperadas",
    [
        ("fca", (0.0, 1.4, 3.0), ("BAIXO", "MEDIO", "ALTO")),
        ("surv_dev", (10.0, -10.0, -30.0), ("BAIXO", "MEDIO", "ALTO")),
        ("feed_var", (0.0, 20.0, -20.0), ("BAIXO", "MEDIO", "ALTO")),
    ],
)
def test_extremos_de_cada_variavel_isolada(campo, valores, esperadas):
    for valor, esperada in zip(valores, esperadas):
        assert categoria_risco(evaluate_fuzzy_risk(**{**NEUTRO, campo: valor})) == esperada, (campo, valor)


def test_pior_caso_simultaneo():
    score = evaluate_fuzzy_risk(fca=3.0, surv_dev=-30.0, feed_var=-20.0)
    assert score > 80 and categoria_risco(score) == "ALTO"


def test_fora_do_universo_vai_para_a_borda():
    assert evaluate_fuzzy_risk(fca=5.0, surv_dev=5, feed_var=0) == pytest.approx(
        evaluate_fuzzy_risk(fca=3.0, surv_dev=5, feed_var=0)
    )


# ── Rotas (integração API ↔ banco) ──────────────────────────


def _ciclo_com_dados(client, gestor, novo_ciclo):
    ciclo = novo_ciclo(data_povoamento="2026-08-01", pls=200_000)
    url = f"/api/v1/ciclos/{ciclo['id']}"
    for dia, peso in (("2026-08-31", 6.0), ("2026-09-14", 9.0), ("2026-09-28", 12.0), ("2026-10-12", 14.5)):
        r = client.post(f"{url}/biometrias/", json={"data_medicao": dia, "quantidade_amostrada": 50, "peso_medio_g": peso},
                        headers=gestor)
        assert r.status_code == 201, r.text
    r = client.post(f"{url}/custos/", json={"data_lancamento": "2026-09-10", "categoria": "RACAO",
                                            "descricao": "Ração", "valor_rs": 8_000}, headers=gestor)
    assert r.status_code == 201, r.text
    return url


def test_calibrar_e_curva(client, gestor, campo, novo_ciclo):
    url = _ciclo_com_dados(client, gestor, novo_ciclo)
    r = client.post(f"{url}/calibrar", headers=gestor)
    assert r.status_code == 200, r.text
    p = r.json()
    assert p["fonte_crescimento"] == "ajustado" and p["pontos_crescimento"] == 4 and p["id"]

    r = client.get(f"{url}/curva-crescimento", headers=campo)
    assert r.status_code == 200, r.text
    curva = r.json()
    assert curva["parametros"]["id"] == p["id"]
    assert [b["peso_g"] for b in curva["biometrias"]] == [6.0, 9.0, 12.0, 14.5]
    assert curva["curva"][0]["dia"] == 0 and len(curva["curva"]) > curva["dia_atual"]

    assert client.post(f"{url}/calibrar", headers=campo).status_code == 403


def test_otimizar_grava_os_dois_metodos(client, gestor, novo_ciclo):
    url = _ciclo_com_dados(client, gestor, novo_ciclo)
    client.post(f"{url}/calibrar", headers=gestor)
    r = client.post(f"{url}/otimizar", params={"horizonte_dias": 40}, headers=gestor)
    assert r.status_code == 200, r.text
    o = r.json()
    assert len(o["serie"]) == 41 and o["serie"][0]["dia"] == o["dia_atual"]
    assert o["serie"][0]["delta_v_rs"] == 0
    assert o["delta_v_max_rs"] == max(p["delta_v_rs"] for p in o["serie"])
    assert o["convergiu"] is True


def test_simulador_usa_curva_calibrada(client, gestor, novo_ciclo):
    url = _ciclo_com_dados(client, gestor, novo_ciclo)
    antes = client.post(f"{url}/simular-despesca/", json={"dias_horizonte": 7}, headers=gestor).json()
    client.post(f"{url}/calibrar", headers=gestor)
    depois = client.post(f"{url}/simular-despesca/", json={"dias_horizonte": 7}, headers=gestor).json()
    assert any("von Bertalanffy" in p for p in depois["premissas"])
    assert not any("von Bertalanffy" in p for p in antes["premissas"])


def test_risco_fuzzy_informado_e_calculado(client, gestor, novo_ciclo):
    url = _ciclo_com_dados(client, gestor, novo_ciclo)
    r = client.post(f"{url}/risco-fuzzy", json={"fca": 3.0, "desvio_sobrevivencia": -30, "variacao_racao": -20},
                    headers=gestor)
    assert r.status_code == 200, r.text
    assert r.json()["categoria"] == "ALTO" and r.json()["origem"] == "INFORMADO"

    fora = client.post(f"{url}/risco-fuzzy", json={"fca": 4.0, "desvio_sobrevivencia": 0, "variacao_racao": 0},
                       headers=gestor)
    assert fora.status_code == 422

    r = client.post(f"{url}/risco-fuzzy", headers=gestor)
    assert r.status_code == 200, r.text
    assert r.json()["origem"] == "CALCULADO" and r.json()["categoria"] in {"BAIXO", "MEDIO", "ALTO"}


def test_modelos_respeitam_organizacao_e_papel(client, gestor, admin, login, vigia, novo_ciclo):
    from tests.conftest import unico

    url = _ciclo_com_dados(client, gestor, novo_ciclo)
    org = client.post("/api/v1/organizacoes/", json={"nome": "Fazenda M", "identificador": unico("ORGM")},
                      headers=admin)
    assert org.status_code == 201, org.text
    email = f"{unico('gestorm')}@x.com"
    r = client.post("/api/v1/admin/gestores", json={"nome_completo": "Gestor M", "email": email, "senha": "abc12345",
                                                    "organizacao_id": org.json()["id"]}, headers=admin)
    assert r.status_code == 201, r.text
    outro = login(email, "abc12345")
    assert client.post(f"{url}/calibrar", headers=outro).status_code == 404
    assert client.get(f"{url}/curva-crescimento", headers=outro).status_code == 404
    assert client.post(f"{url}/otimizar", headers=outro).status_code == 404
    assert client.post(f"{url}/risco-fuzzy", headers=outro).status_code == 404
    assert client.post(f"{url}/calibrar", headers=vigia).status_code == 403


# ── Correções da revisão ────────────────────────────────────


def test_biometria_nova_invalida_a_calibracao_no_simulador(client, gestor, novo_ciclo):
    url = _ciclo_com_dados(client, gestor, novo_ciclo)
    client.post(f"{url}/calibrar", headers=gestor)
    r = client.post(f"{url}/biometrias/", json={"data_medicao": "2026-10-20", "quantidade_amostrada": 50,
                                                "peso_medio_g": 15.0}, headers=gestor)
    assert r.status_code == 201, r.text
    sim = client.post(f"{url}/simular-despesca/", json={"dias_horizonte": 7}, headers=gestor).json()
    assert not any("von Bertalanffy" in p for p in sim["premissas"])
    curva = client.get(f"{url}/curva-crescimento", headers=gestor).json()
    assert curva["parametros"]["id"] is None and curva["parametros"]["pontos_crescimento"] == 5


def test_preco_no_vao_entre_faixas_usa_a_faixa_mais_proxima():
    from src.routers.modelo_ciclo import _preco_com_borda

    tabela = [
        {"faixa_gramatura_min": 10, "faixa_gramatura_max": 12, "preco_por_kg": 20},
        {"faixa_gramatura_min": 14, "faixa_gramatura_max": 30, "preco_por_kg": 30},
        {"faixa_gramatura_min": 30.01, "faixa_gramatura_max": 40, "preco_por_kg": 50},
    ]
    preco = _preco_com_borda(tabela, "PROPORCIONAL")
    assert preco(12.5) == 20  # perto da faixa 10–12
    assert preco(13.6) == 30  # perto da faixa 14–30, não a de 40 g
    assert preco(5) == 20 and preco(60) == 50


def test_variacao_de_racao_ignora_dias_sem_registro(client, gestor, novo_ciclo):
    from src.services.regras_data import hoje_da_fazenda

    url = _ciclo_com_dados(client, gestor, novo_ciclo)
    r = client.post(f"{url}/manejos-alimentares/", json={"data_registro": hoje_da_fazenda().isoformat(),
                                                         "quantidade_racao_kg": 1.0, "sobra_bandeja_nivel": "SEM_SOBRA"},
                    headers=gestor)
    assert r.status_code == 201, r.text
    risco = client.post(f"{url}/risco-fuzzy", headers=gestor).json()
    assert risco["variacao_racao"] == 0
    assert any("1 dia(s) dos últimos 7" in p for p in risco["premissas"])
