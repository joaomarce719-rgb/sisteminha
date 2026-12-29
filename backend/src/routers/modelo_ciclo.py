"""SAD Carcinicultura — Rotas dos modelos do ciclo: calibrar, curva de crescimento, otimizar e risco fuzzy.

Na especificação técnica as rotas são /lotes/{id}/...; aqui o lote é o ciclo produtivo.
"""

from datetime import timedelta
from uuid import UUID

from fastapi import APIRouter, Body, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from src.database import get_db
from src.models.ciclo_produtivo import CicloProdutivo
from src.models.enums import RoleUsuario
from src.models.modelo_ciclo import AvaliacaoFuzzy, ResultadoOtimizacao
from src.routers.simulacao import _executar_simulacao
from src.schemas.modelo_ciclo import (
    CurvaCrescimentoOut,
    OtimizacaoOut,
    ParametrosOut,
    PontoOtimizacao,
    PontoPeso,
    PontoSobrevivencia,
    RiscoFuzzyOut,
    RiscoFuzzyRequest,
)
from src.services import decision_engine as de
from src.services.alimentacao import pontos_alimentares
from src.services.audit import registrar_auditoria, snapshot
from src.services.auth_service import has_role
from src.services.escopo import verificar_ciclo_da_organizacao
from src.services.fuzzy_risco import categoria_risco, evaluate_fuzzy_risk
from src.services.modelo_ciclo import (
    calibracao_vigente,
    calibrar,
    para_registro,
    parametros_out,
    serie_biometrias,
    serie_sobrevivencia,
)
from src.services.modelos_biologicos import (
    FONTE_LITERATURA,
    MIN_PONTOS_AJUSTE,
    survival_rate,
    weight_von_bertalanffy,
)
from src.services.otimizacao import (
    CycleParams,
    optimize_harvest_day_grid,
    optimize_harvest_day_scalar,
    scenario,
)
from src.services.populacao import animais_vendidos_ate, biomassa_vendida_kg, populacao_vigente, receita_realizada_rs
from src.services.precos import regra_da_organizacao, tabela_vigente
from src.services.regras_data import hoje_da_fazenda
from src.services.sobrevivencia import sobrevivencia_vigente

router = APIRouter(
    prefix="/api/v1/ciclos/{ciclo_id}",
    tags=["Modelos do ciclo"],
    dependencies=[Depends(verificar_ciclo_da_organizacao)],
)

DIAS_CURVA_ALEM_DE_HOJE = 60
MIN_DIAS_RACAO = 3  # dias com ração lançada na última semana para medir a variação de consumo


def _ciclo_povoado(db: Session, ciclo_id: UUID) -> CicloProdutivo:
    ciclo = db.get(CicloProdutivo, ciclo_id)
    if ciclo is None:
        raise HTTPException(status_code=404, detail="Ciclo não encontrado.")
    if not ciclo.quantidade_pos_larvas:
        raise HTTPException(status_code=400, detail="Ciclo ainda não povoado.")
    return ciclo


def _dia_atual(ciclo: CicloProdutivo) -> int:
    fim = ciclo.data_despesca_real or hoje_da_fazenda()
    return (fim - ciclo.data_povoamento).days


def _premissas_fonte(c) -> list[str]:
    p = []
    if c.growth.fonte == FONTE_LITERATURA:
        motivo = (
            "o ajuste às biometrias não convergiu" if c.pontos_crescimento >= MIN_PONTOS_AJUSTE
            else f"{c.pontos_crescimento} biometria(s); o ajuste pede {MIN_PONTOS_AJUSTE}"
        )
        p.append(f"Crescimento com parâmetros padrão provisórios, sem referência bibliográfica ({motivo}).")
    if c.survival.fonte == FONTE_LITERATURA:
        p.append(
            "Sobrevivência com parâmetros padrão provisórios, sem referência bibliográfica "
            "(menos de 3 estimativas na série)."
        )
    return p


@router.post("/calibrar", response_model=ParametrosOut)
def calibrar_ciclo(
    ciclo_id: UUID,
    db: Session = Depends(get_db),
    _user=Depends(has_role([RoleUsuario.GESTOR])),
):
    """Roda fit_growth_params + fit_survival_params sobre as biometrias do ciclo e grava o resultado."""
    ciclo = _ciclo_povoado(db, ciclo_id)
    registro = para_registro(ciclo.id, calibrar(ciclo))
    db.add(registro)
    db.flush()
    registrar_auditoria(db, "CALIBRAR_MODELO", "ParametrosCalibrados", registro.id, _user, dados_novos=snapshot(registro))
    return registro


@router.get("/curva-crescimento", response_model=CurvaCrescimentoOut)
def curva_crescimento(
    ciclo_id: UUID,
    db: Session = Depends(get_db),
    _user=Depends(has_role([RoleUsuario.GESTOR, RoleUsuario.CAMPO])),
):
    """Peso e sobrevivência projetados × tempo, com os pontos reais sobrepostos."""
    ciclo = _ciclo_povoado(db, ciclo_id)
    c = calibracao_vigente(db, ciclo)
    dia_atual = _dia_atual(ciclo)
    bio = serie_biometrias(ciclo)
    ultimo = max([dia_atual, *(int(p.day) for p in bio)])
    fim = ultimo if ciclo.data_despesca_real else ultimo + DIAS_CURVA_ALEM_DE_HOJE
    dias = range(0, fim + 1)
    return CurvaCrescimentoOut(
        parametros=ParametrosOut(**parametros_out(c)),
        dia_atual=dia_atual,
        biometrias=[PontoPeso(dia=int(p.day), peso_g=p.weight_g) for p in bio],
        curva=[PontoPeso(dia=d, peso_g=round(weight_von_bertalanffy(d, c.growth), 2)) for d in dias],
        sobrevivencia_real=[
            PontoSobrevivencia(dia=int(p.day), sobrevivencia_pct=round(p.survival * 100, 2))
            for p in serie_sobrevivencia(ciclo)
        ],
        sobrevivencia_curva=[
            PontoSobrevivencia(dia=d, sobrevivencia_pct=round(survival_rate(d, c.survival) * 100, 2)) for d in dias
        ],
    )


def _preco_com_borda(tabela: list[dict], regra: str):
    """Preço da tabela para o peso; fora das faixas (abaixo, acima ou num vão entre elas), o da borda
    da faixa mais próxima (premissa declarada)."""

    def preco(peso_g: float) -> float:
        p = de.buscar_preco_por_gramatura(peso_g, tabela, regra)
        if p is not None:
            return p
        f = min(tabela, key=lambda f: max(f["faixa_gramatura_min"] - peso_g, peso_g - f["faixa_gramatura_max"], 0.0))
        borda = min(max(peso_g, f["faixa_gramatura_min"]), f["faixa_gramatura_max"])
        return de.buscar_preco_por_gramatura(borda, [f], "PROPORCIONAL") or 0.0

    return preco


# POST, não GET como na especificação: a otimização grava os dois resultados (4.2.1)
@router.post("/otimizar", response_model=OtimizacaoOut)
def otimizar_despesca(
    ciclo_id: UUID,
    horizonte_dias: int = Query(60, ge=1, le=120),
    custo_diario_rs: float | None = Query(None, gt=0),
    db: Session = Depends(get_db),
    _user=Depends(has_role([RoleUsuario.GESTOR])),
):
    """Dia ótimo de despesca por varredura em grade, conferido com minimize_scalar; grava os dois."""
    # reaproveita as validações e o custo diário do simulador ΔV (ciclo ativo, biometria, preço, custos)
    base = _executar_simulacao(ciclo_id, 1, None, db, custo_diario_customizado=custo_diario_rs, persistir=False)
    ciclo = _ciclo_povoado(db, ciclo_id)
    c = calibracao_vigente(db, ciclo)
    org = ciclo.viveiro.organizacao_id
    tabela = tabela_vigente(db, org, hoje_da_fazenda())
    dia_atual = _dia_atual(ciclo)
    cycle = CycleParams(
        growth=c.growth, survival=c.survival, pos_larvas=ciclo.quantidade_pos_larvas, current_day=dia_atual,
        accumulated_cost=sum(float(x.valor_rs) for x in ciclo.custos_operacionais),
        daily_cost=base.custo_diario_rs, price_per_kg=_preco_com_borda(tabela, regra_da_organizacao(db, org)),
        sold_animals=animais_vendidos_ate(ciclo.vendas), realized_revenue=receita_realizada_rs(ciclo.vendas),
    )
    grade = optimize_harvest_day_grid(cycle, range(dia_atual, dia_atual + horizonte_dias + 1))
    escalar = optimize_harvest_day_scalar(cycle, (dia_atual, dia_atual + horizonte_dias))

    serie = []
    for dia, dv in grade.series:
        s = scenario(dia, cycle)
        serie.append(PontoOtimizacao(
            dia=dia, delta_v_rs=round(dv, 2), peso_g=round(s.weight_g, 2), biomassa_kg=round(s.biomass_kg, 2),
            receita_rs=round(s.revenue, 2), custo_rs=round(s.cost, 2), lucro_rs=round(s.profit, 2),
        ))
    registros = [
        ResultadoOtimizacao(ciclo_id=ciclo.id, metodo="grade", dia_otimo=grade.best_day,
                            delta_v_max=round(grade.best_delta_v, 2), serie=[p.model_dump() for p in serie]),
        ResultadoOtimizacao(ciclo_id=ciclo.id, metodo="scalar", dia_otimo=escalar.best_day,
                            delta_v_max=round(escalar.best_delta_v, 2)),
    ]
    db.add_all(registros)
    db.flush()
    for r in registros:
        registrar_auditoria(db, "OTIMIZAR_DESPESCA", "ResultadoOtimizacao", r.id, _user,
                            dados_novos={"metodo": r.metodo, "dia_otimo": r.dia_otimo, "delta_v_max": float(r.delta_v_max)})

    premissas = _premissas_fonte(c) + [
        "Peso pela curva de von Bertalanffy e população pela sobrevivência exponencial, desde o povoamento.",
        f"Custo diário de R$ {base.custo_diario_rs:,.2f} somado a cada dia após hoje.",
        "Peso fora das faixas da tabela de preços usa o preço da faixa mais próxima.",
    ]
    return OtimizacaoOut(
        dia_atual=dia_atual, dia_otimo=grade.best_day, delta_v_max_rs=round(grade.best_delta_v, 2),
        dia_otimo_scalar=escalar.best_day, delta_v_scalar_rs=round(escalar.best_delta_v, 2),
        convergiu=abs(grade.best_day - escalar.best_day) <= 1, serie=serie,
        parametros=ParametrosOut(**parametros_out(c)), premissas=premissas,
    )


def _entradas_do_ciclo(db: Session, ciclo: CicloProdutivo) -> tuple[float, float, float, list[str]]:
    """FCA, desvio de sobrevivência (p.p.) e variação de ração (%) a partir dos dados do ciclo."""
    biometrias = sorted(ciclo.biometrias, key=lambda b: b.data_medicao)
    if not biometrias:
        raise HTTPException(status_code=400, detail="Registre ao menos uma biometria para avaliar o risco.")
    premissas = []
    peso = float(biometrias[-1].peso_medio_g)
    taxa = sobrevivencia_vigente(ciclo.manejos_alimentares)
    pop = populacao_vigente(ciclo.quantidade_pos_larvas, taxa, ciclo.vendas)
    biomassa = de.calcular_biomassa_kg(pop, peso)
    racao_total = sum(m.quantidade_racao_kg for m in ciclo.manejos_alimentares)
    inicial = de.calcular_biomassa_kg(ciclo.quantidade_pos_larvas, ciclo.peso_medio_pl_g or 0.0)
    fca = de.calcular_fca(racao_total, biomassa, inicial, biomassa_vendida_kg(ciclo.vendas))
    if fca is None:
        fca = 0.0
        premissas.append("Sem ganho de biomassa ainda: FCA considerada 0.")

    c = calibracao_vigente(db, ciclo)
    projetada = survival_rate(_dia_atual(ciclo), c.survival) * 100
    desvio = taxa - projetada
    premissas += _premissas_fonte(c)

    hoje = ciclo.data_despesca_real or hoje_da_fazenda()
    semana = [m for m in ciclo.manejos_alimentares if hoje - timedelta(days=6) <= m.data_registro <= hoje]
    dias_com_racao = {m.data_registro for m in semana}
    esperado = de.calcular_racao_diaria(biomassa, peso, pontos_alimentares(ciclo, db))
    if len(dias_com_racao) >= MIN_DIAS_RACAO and esperado:
        # média só dos dias lançados: dia sem registro não é dia sem ração
        media = sum(m.quantidade_racao_kg for m in semana) / len(dias_com_racao)
        variacao = 100.0 * (media - esperado) / esperado
    else:
        variacao = 0.0
        premissas.append(
            f"Ração lançada em {len(dias_com_racao)} dia(s) dos últimos 7 (mínimo {MIN_DIAS_RACAO}): "
            "variação de consumo considerada 0."
        )
    premissas.append(
        f"Sobrevivência estimada {taxa:.1f}% × projetada {projetada:.1f}%; "
        "valores fora do universo fuzzy foram levados à borda."
    )
    return fca, desvio, variacao, premissas


@router.post("/risco-fuzzy", response_model=RiscoFuzzyOut)
def risco_fuzzy(
    ciclo_id: UUID,
    payload: RiscoFuzzyRequest | None = Body(None),
    db: Session = Depends(get_db),
    _user=Depends(has_role([RoleUsuario.GESTOR, RoleUsuario.CAMPO])),
):
    """Avalia o risco do lote; sem corpo, as entradas saem dos dados do ciclo."""
    ciclo = _ciclo_povoado(db, ciclo_id)
    if payload is not None:
        fca, desvio, variacao, premissas, origem = (
            payload.fca, payload.desvio_sobrevivencia, payload.variacao_racao, [], "INFORMADO"
        )
    else:
        fca, desvio, variacao, premissas = _entradas_do_ciclo(db, ciclo)
        origem = "CALCULADO"
    score = evaluate_fuzzy_risk(fca, desvio, variacao)
    categoria = categoria_risco(score)
    avaliacao = AvaliacaoFuzzy(
        ciclo_id=ciclo.id, fca=fca, desvio_sobrevivencia=desvio, variacao_racao=variacao,
        score_risco=score, categoria=categoria,
    )
    db.add(avaliacao)
    db.flush()
    registrar_auditoria(db, "AVALIAR_RISCO_FUZZY", "AvaliacaoFuzzy", avaliacao.id, _user, dados_novos=snapshot(avaliacao))
    return RiscoFuzzyOut(
        score=round(score, 1), categoria=categoria, fca=round(fca, 3), desvio_sobrevivencia=round(desvio, 2),
        variacao_racao=round(variacao, 2), origem=origem, premissas=premissas,
    )
