"""ROA e ROE do ciclo (RF-019, RN-014) sobre o lucro operacional e o lucro líquido informado."""

from datetime import date
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.models.base_patrimonial import BasePatrimonial
from src.models.ciclo_produtivo import CicloProdutivo
from src.models.enums import StatusCiclo
from src.services import decision_engine as de
from src.services.regras_data import hoje_da_fazenda


def base_vigente(db: Session, organizacao_id: UUID, ate: date) -> BasePatrimonial | None:
    """Base patrimonial mais recente com data de referência até `ate`."""
    return db.execute(
        select(BasePatrimonial)
        .where(BasePatrimonial.organizacao_id == organizacao_id, BasePatrimonial.data_referencia <= ate)
        .order_by(BasePatrimonial.data_referencia.desc())
        .limit(1)
    ).scalar_one_or_none()


def _pct(valor: float | None) -> float | None:
    return None if valor is None else round(valor, 2)


def rentabilidade_do_ciclo(db: Session, ciclo: CicloProdutivo, lucro_operacional: float) -> dict:
    """Campos de `RentabilidadeCiclo`. O lucro operacional é o realizado (parcial no ciclo aberto)."""
    finalizado = ciclo.status == StatusCiclo.FINALIZADO
    ate = ciclo.data_despesca_real if finalizado and ciclo.data_despesca_real else hoje_da_fazenda()
    base = base_vigente(db, ciclo.viveiro.organizacao_id, ate)
    ativo = float(base.ativo_total_rs) if base else None
    patrimonio = float(base.patrimonio_liquido_rs) if base else None
    lucro_liquido = float(ciclo.lucro_liquido_rs) if ciclo.lucro_liquido_rs is not None else None

    faltantes = []
    if base is None:
        faltantes.append("base_patrimonial")
    if lucro_liquido is None:
        faltantes.append("lucro_liquido")

    return {
        "base_data_referencia": base.data_referencia if base else None,
        "ativo_total_rs": ativo,
        "patrimonio_liquido_rs": patrimonio,
        "lucro_operacional_rs": round(lucro_operacional, 2),
        "lucro_liquido_rs": lucro_liquido,
        "roa_operacional_pct": _pct(de.calcular_roa(lucro_operacional, ativo)),
        "roe_operacional_pct": _pct(de.calcular_roe(lucro_operacional, patrimonio)),
        "roa_liquido_pct": _pct(de.calcular_roa(lucro_liquido, ativo)),
        "roe_liquido_pct": _pct(de.calcular_roe(lucro_liquido, patrimonio)),
        "entradas_faltantes": faltantes,
    }
