"""ROA e ROE do ciclo (RF-019, RN-014): base patrimonial da organização e lucro líquido informado."""

from datetime import date, timedelta

import pytest

DATA_FINAL = "2026-10-10"
# a sessão de testes compartilha a organização do gestor: estas são as únicas bases criadas
BASE_ANTES = "2026-10-09"
BASE_DEPOIS = "2026-10-11"


def _encerrar(client, gestor, ciclo_id, data, receita=25_000):
    r = client.post(f"/api/v1/ciclos/{ciclo_id}/biometrias/",
                    json={"data_medicao": "2026-08-15", "quantidade_amostrada": 50, "peso_medio_g": 20},
                    headers=gestor)
    assert r.status_code == 201, r.text
    r = client.post(f"/api/v1/ciclos/{ciclo_id}/encerrar",
                    json={"data_despesca_real": data, "biomassa_colhida_kg": 1000, "receita_real_rs": receita},
                    headers=gestor)
    assert r.status_code == 200, r.text


@pytest.fixture(scope="module")
def bases(client, gestor):
    criadas = []
    for data, ativo, patrimonio in ((BASE_ANTES, 220_000, 110_000), (BASE_DEPOIS, 1_000_000, 500_000)):
        r = client.post("/api/v1/bases-patrimoniais",
                        json={"data_referencia": data, "ativo_total_rs": ativo, "patrimonio_liquido_rs": patrimonio},
                        headers=gestor)
        assert r.status_code == 201, r.text
        criadas.append(r.json())
    return criadas


def _rentabilidade(client, gestor, ciclo_id):
    r = client.get(f"/api/v1/ciclos/{ciclo_id}/financeiro", headers=gestor)
    assert r.status_code == 200, r.text
    return r.json()["rentabilidade"]


def test_roa_roe_usam_a_base_ate_a_despesca_e_o_lucro_informado(client, gestor, novo_ciclo, bases):
    ciclo = novo_ciclo()  # custo das PLs: R$ 3.000
    _encerrar(client, gestor, ciclo["id"], DATA_FINAL)

    rent = _rentabilidade(client, gestor, ciclo["id"])
    assert rent["base_data_referencia"] == BASE_ANTES  # a de depois da despesca não vale
    assert rent["lucro_operacional_rs"] == 22_000.0  # 25.000 − 3.000
    assert (rent["roa_operacional_pct"], rent["roe_operacional_pct"]) == (10.0, 20.0)
    assert (rent["roa_liquido_pct"], rent["roe_liquido_pct"]) == (None, None)
    assert rent["entradas_faltantes"] == ["lucro_liquido"]

    r = client.put(f"/api/v1/ciclos/{ciclo['id']}/lucro-liquido", json={"lucro_liquido_rs": 18_000}, headers=gestor)
    assert r.status_code == 200, r.text
    rent = r.json()["rentabilidade"]
    assert (rent["lucro_liquido_rs"], rent["roa_liquido_pct"], rent["roe_liquido_pct"]) == (18_000.0, 8.18, 16.36)
    assert rent["entradas_faltantes"] == []

    r = client.put(f"/api/v1/ciclos/{ciclo['id']}/lucro-liquido", json={"lucro_liquido_rs": None}, headers=gestor)
    assert r.json()["rentabilidade"]["roa_liquido_pct"] is None


def test_sem_base_ate_a_despesca_os_indicadores_ficam_indisponiveis(client, gestor, novo_ciclo, bases):
    ciclo = novo_ciclo()
    _encerrar(client, gestor, ciclo["id"], "2026-08-20")  # antes de toda base cadastrada

    rent = _rentabilidade(client, gestor, ciclo["id"])
    assert rent["base_data_referencia"] is None
    assert rent["roa_operacional_pct"] is None and rent["roe_operacional_pct"] is None
    assert rent["entradas_faltantes"] == ["base_patrimonial", "lucro_liquido"]


def test_lucro_liquido_so_no_ciclo_encerrado(client, gestor, novo_ciclo):
    ciclo = novo_ciclo()
    r = client.put(f"/api/v1/ciclos/{ciclo['id']}/lucro-liquido", json={"lucro_liquido_rs": 1000}, headers=gestor)
    assert r.status_code == 409


def test_base_patrimonial_valida_data_e_permissao(client, gestor, campo, bases):
    amanha = (date.today() + timedelta(days=1)).isoformat()
    corpo = {"data_referencia": amanha, "ativo_total_rs": 1, "patrimonio_liquido_rs": 1}
    assert client.post("/api/v1/bases-patrimoniais", json=corpo, headers=gestor).status_code == 400
    corpo["data_referencia"] = BASE_ANTES
    assert client.post("/api/v1/bases-patrimoniais", json=corpo, headers=gestor).status_code == 409
    assert client.post("/api/v1/bases-patrimoniais", json=corpo, headers=campo).status_code == 403
    assert client.get("/api/v1/bases-patrimoniais", headers=campo).status_code == 403

    datas = [b["data_referencia"] for b in client.get("/api/v1/bases-patrimoniais", headers=gestor).json()]
    assert datas.index(BASE_DEPOIS) < datas.index(BASE_ANTES)  # mais recente primeiro


def test_valores_acima_da_coluna_dao_422(client, gestor, novo_ciclo):
    corpo = {"data_referencia": "2020-01-01", "ativo_total_rs": 1e12, "patrimonio_liquido_rs": 1}
    assert client.post("/api/v1/bases-patrimoniais", json=corpo, headers=gestor).status_code == 422
    ciclo = novo_ciclo()
    r = client.put(f"/api/v1/ciclos/{ciclo['id']}/lucro-liquido", json={"lucro_liquido_rs": 1e10}, headers=gestor)
    assert r.status_code == 422
