"""Correções da revisão da branch: insumos, compras, usos, encerramento, povoamento, preparo e "hoje"."""

from datetime import date, timedelta
from uuid import UUID

from tests.conftest import planejar_e_povoar, unico

HOJE = date.today().isoformat()
ONTEM = (date.today() - timedelta(days=1)).isoformat()
ANTEONTEM = (date.today() - timedelta(days=2)).isoformat()


def _insumo(client, gestor, **extra):
    r = client.post("/api/v1/insumos/", json={"nome": unico("Cal"), "unidade_uso": "kg", **extra}, headers=gestor)
    assert r.status_code == 201, r.text
    return r.json()


def _comprar(client, gestor, insumo_id, data=HOJE, quantidade=100, valor=300):
    r = client.post(f"/api/v1/insumos/{insumo_id}/compras",
                    json={"data_compra": data, "quantidade": quantidade, "valor_total_rs": valor,
                          "retroativo": data != HOJE}, headers=gestor)
    assert r.status_code == 201, r.text
    return r.json()


def _usar(client, gestor, ciclo_id, insumo_id, data=HOJE, fase="CULTIVO", quantidade=10):
    return client.post(f"/api/v1/ciclos/{ciclo_id}/usos-insumo",
                       json={"insumo_id": insumo_id, "data_uso": data, "quantidade": quantidade, "fase": fase,
                             "retroativo": data != HOJE}, headers=gestor)


def _finalizar(ciclo_id, despesca=None):
    from src.database import SessionLocal
    from src.models.ciclo_produtivo import CicloProdutivo
    from src.models.enums import StatusCiclo

    with SessionLocal() as db:
        ciclo = db.get(CicloProdutivo, UUID(ciclo_id))
        ciclo.status = StatusCiclo.FINALIZADO
        ciclo.data_despesca_real = despesca or date.today()
        db.commit()


def _custos(client, gestor, ciclo_id, insumo):
    r = client.get(f"/api/v1/ciclos/{ciclo_id}/custos/", headers=gestor)
    assert r.status_code == 200, r.text
    return [c for c in r.json() if insumo["nome"] in c["descricao"]]


def test_mudar_categoria_do_insumo_reprocessa_os_custos(client, gestor, novo_ciclo):
    insumo = _insumo(client, gestor, categoria="OUTROS")
    ciclo = novo_ciclo()
    _comprar(client, gestor, insumo["id"])
    assert _usar(client, gestor, ciclo["id"], insumo["id"]).status_code == 201
    novo_nome = unico("Calcario")
    r = client.put(f"/api/v1/insumos/{insumo['id']}", json={"categoria": "PROBIOTICOS_QUIMICOS", "nome": novo_nome},
                   headers=gestor)
    assert r.status_code == 200, r.text
    [custo] = _custos(client, gestor, ciclo["id"], {"nome": novo_nome})
    assert custo["categoria"] == "PROBIOTICOS_QUIMICOS"


def test_corrigir_compra_antiga_sem_mudar_a_data_nao_pede_retroativo(client, gestor):
    insumo = _insumo(client, gestor)
    compra = _comprar(client, gestor, insumo["id"], data=ONTEM)
    url = f"/api/v1/insumos/{insumo['id']}/compras/{compra['id']}"
    r = client.put(url, json={"data_compra": ONTEM, "quantidade": 120, "valor_total_rs": 360}, headers=gestor)
    assert r.status_code == 200, r.text
    # mudar a data para outro dia passado continua pedindo a marca
    r = client.put(url, json={"data_compra": ANTEONTEM, "quantidade": 120, "valor_total_rs": 360}, headers=gestor)
    assert r.status_code == 422 and "retroativo" in r.json()["detail"]


def test_corrigir_uso_antigo_sem_mudar_a_data_nao_pede_retroativo(client, gestor, novo_ciclo):
    insumo = _insumo(client, gestor)
    ciclo = novo_ciclo()
    _comprar(client, gestor, insumo["id"], data=ANTEONTEM)
    uso = _usar(client, gestor, ciclo["id"], insumo["id"], data=ONTEM).json()
    url = f"/api/v1/ciclos/{ciclo['id']}/usos-insumo/{uso['id']}"
    corpo = {"insumo_id": insumo["id"], "data_uso": ONTEM, "quantidade": 20, "fase": "CULTIVO"}
    assert client.put(url, json=corpo, headers=gestor).status_code == 200
    assert client.put(url, json={**corpo, "data_uso": ANTEONTEM}, headers=gestor).status_code == 422


def test_impacto_e_exclusao_da_compra_contam_ciclos_encerrados(client, gestor, novo_ciclo):
    insumo = _insumo(client, gestor)
    ciclo = novo_ciclo()
    compra = _comprar(client, gestor, insumo["id"], data=ANTEONTEM)
    assert _usar(client, gestor, ciclo["id"], insumo["id"], data=ONTEM).status_code == 201
    _finalizar(ciclo["id"])
    base = f"/api/v1/insumos/{insumo['id']}/compras/{compra['id']}"
    assert client.get(f"{base}/impacto", headers=gestor).json() == {"ciclos_encerrados": 1}
    assert client.delete(base, headers=gestor).json() == {"ciclos_encerrados_recalculados": 1}


def test_corrigir_compra_informa_ciclos_encerrados_recalculados(client, gestor, novo_ciclo):
    insumo = _insumo(client, gestor)
    ciclo = novo_ciclo()
    compra = _comprar(client, gestor, insumo["id"], data=ANTEONTEM)
    assert _usar(client, gestor, ciclo["id"], insumo["id"], data=ONTEM).status_code == 201
    _finalizar(ciclo["id"])
    r = client.put(f"/api/v1/insumos/{insumo['id']}/compras/{compra['id']}",
                   json={"data_compra": ANTEONTEM, "quantidade": 100, "valor_total_rs": 500}, headers=gestor)
    assert r.status_code == 200 and r.json()["ciclos_encerrados_recalculados"] == 1


def test_encerrar_com_data_diferente_da_ultima_despesca_final_da_422(client, gestor, novo_ciclo):
    ciclo = novo_ciclo()
    url = f"/api/v1/ciclos/{ciclo['id']}"
    client.post(f"{url}/biometrias/", json={"data_medicao": "2026-09-01", "quantidade_amostrada": 50,
                                            "peso_medio_g": 20}, headers=gestor)
    r = client.post(f"{url}/vendas", json={"data_venda": ONTEM, "retroativo": True, "tipo": "DESPESCA_FINAL",
                                           "biomassa_kg": 100, "peso_medio_g": 20, "valor_total_rs": 2500},
                    headers=gestor)
    assert r.status_code == 201, r.text
    r = client.post(f"{url}/encerrar", json={"data_despesca_real": HOJE}, headers=gestor)
    assert r.status_code == 422 and "corrija a data na venda" in r.json()["detail"]
    r = client.post(f"{url}/encerrar", json={"data_despesca_real": ONTEM}, headers=gestor)
    assert r.status_code == 200 and r.json()["data_despesca_real"] == ONTEM


def test_povoar_sem_custo_de_pl_nao_cria_custo_zerado(client, gestor, novo_viveiro):
    ciclo = planejar_e_povoar(client, gestor, novo_viveiro()["id"], custo_pl=0)
    custos = client.get(f"/api/v1/ciclos/{ciclo['id']}/custos/", headers=gestor).json()
    assert [c for c in custos if c["categoria"] == "POS_LARVAS"] == []


def test_uso_do_preparo_nao_volta_ao_ciclo_anterior_do_viveiro(client, gestor, novo_viveiro):
    viveiro_id = novo_viveiro()["id"]
    anterior = planejar_e_povoar(client, gestor, viveiro_id, data_povoamento="2026-06-01")
    _finalizar(anterior["id"], date(2026, 8, 1))
    r = client.post("/api/v1/ciclos/", json={"viveiro_id": viveiro_id, "data_povoamento": "2026-09-01"},
                    headers=gestor)
    assert r.status_code == 201, r.text
    novo = r.json()
    insumo = _insumo(client, gestor)
    _comprar(client, gestor, insumo["id"], data="2026-05-01")
    dentro_do_anterior = _usar(client, gestor, novo["id"], insumo["id"], data="2026-07-15", fase="PREPARO")
    assert dentro_do_anterior.status_code == 422 and "ciclo anterior" in dentro_do_anterior.json()["detail"]
    assert _usar(client, gestor, novo["id"], insumo["id"], data="2026-08-10", fase="PREPARO").status_code == 201


def test_hoje_da_fazenda_na_api(client):
    from src.services.regras_data import hoje_da_fazenda

    r = client.get("/api/v1/config/hoje")
    assert r.status_code == 200
    assert r.json() == {"data": hoje_da_fazenda().isoformat(), "fuso": "America/Sao_Paulo"}


def test_venda_com_preco_kg_antigo_da_422(client, gestor, novo_ciclo):
    ciclo = novo_ciclo()
    r = client.post(f"/api/v1/ciclos/{ciclo['id']}/vendas",
                    json={"data_venda": HOJE, "tipo": "DESBASTE", "biomassa_kg": 100, "peso_medio_g": 20,
                          "valor_total_rs": 2000, "preco_kg": 20}, headers=gestor)
    assert r.status_code == 422
