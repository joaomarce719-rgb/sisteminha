"""SAD Carcinicultura — Regras de consistência compartilhadas pelos registros de um ciclo."""

from datetime import date
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, object_session
from sqlalchemy.orm.exc import UnmappedInstanceError

from src.models.ciclo_produtivo import CicloProdutivo
from src.models.enums import FaseCusto, StatusCiclo
from src.models.etapa_preparo import EtapaPreparo
from src.services.regras_data import hoje_da_fazenda

# Um viveiro só pode ter um ciclo nestes estados ao mesmo tempo
STATUS_CICLO_ABERTO = (StatusCiclo.PLANEJADO, StatusCiclo.ATIVO, StatusCiclo.PAUSADO)


def obter_ciclo(db: Session, ciclo_id: UUID) -> CicloProdutivo:
    ciclo = db.get(CicloProdutivo, ciclo_id)
    if not ciclo:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ciclo não encontrado.")
    return ciclo


def ciclo_aberto_do_viveiro(
    db: Session, viveiro_id: UUID, exceto_id: UUID | None = None
) -> CicloProdutivo | None:
    query = select(CicloProdutivo).where(
        CicloProdutivo.viveiro_id == viveiro_id,
        CicloProdutivo.status.in_(STATUS_CICLO_ABERTO),
    )
    if exceto_id is not None:
        query = query.where(CicloProdutivo.id != exceto_id)
    return db.scalars(query.limit(1)).first()


def exigir_povoamento(ciclo: CicloProdutivo) -> None:
    """Métricas e recomendação dependem das pós-larvas, que só existem depois do povoamento."""
    if ciclo.quantidade_pos_larvas is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ciclo ainda em preparo: povoe o ciclo para calcular as métricas.",
        )


def _despesca_do_ciclo_anterior(ciclo: CicloProdutivo) -> date | None:
    """Data da despesca do último ciclo finalizado do mesmo viveiro antes deste; None se não houver."""
    try:
        db = object_session(ciclo)
    except UnmappedInstanceError:  # objeto que não veio do banco (testes unitários): sem ciclo anterior
        return None
    if db is None:
        return None
    return db.scalar(
        select(func.max(CicloProdutivo.data_despesca_real)).where(
            CicloProdutivo.viveiro_id == ciclo.viveiro_id,
            CicloProdutivo.id != ciclo.id,
            CicloProdutivo.status == StatusCiclo.FINALIZADO,
            CicloProdutivo.data_despesca_real <= ciclo.data_povoamento,
        )
    )


def validar_data_no_ciclo(
    ciclo: CicloProdutivo, data_registro: date, rotulo: str, fase: str = FaseCusto.CULTIVO.value
) -> None:
    """Rejeita datas anteriores ao povoamento (na fase PREPARO, as do ciclo anterior do viveiro) ou no futuro (RNF-008)."""
    if fase != FaseCusto.PREPARO and data_registro < ciclo.data_povoamento:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"{rotulo} não pode ser anterior ao povoamento ({ciclo.data_povoamento:%d/%m/%Y}).",
        )
    if fase == FaseCusto.PREPARO:
        fim_anterior = _despesca_do_ciclo_anterior(ciclo)
        if fim_anterior is not None and data_registro <= fim_anterior:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=f"{rotulo} é do ciclo anterior deste viveiro (despesca em {fim_anterior:%d/%m/%Y}): "
                "o preparo começa depois dela.",
            )
    if data_registro > hoje_da_fazenda():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"{rotulo} não pode estar no futuro.",
        )


def etapa_do_ciclo(db: Session, ciclo_id: UUID, etapa_id: UUID) -> EtapaPreparo:
    etapa = db.get(EtapaPreparo, etapa_id)
    if not etapa or etapa.ciclo_id != ciclo_id:
        raise HTTPException(status_code=404, detail="Etapa do preparo não encontrada.")
    return etapa
