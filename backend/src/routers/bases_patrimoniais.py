"""SAD Carcinicultura — Ativo total e patrimônio líquido da organização (RF-019, somente GESTOR)."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from src.database import get_db
from src.models.base_patrimonial import BasePatrimonial
from src.models.enums import RoleUsuario
from src.schemas.rentabilidade import BasePatrimonialCreate, BasePatrimonialResponse
from src.services.audit import registrar_auditoria, snapshot
from src.services.auth_service import has_role
from src.services.escopo import org_do_usuario
from src.services.regras_data import hoje_da_fazenda

router = APIRouter(prefix="/api/v1/bases-patrimoniais", tags=["Rentabilidade"])


@router.get("", response_model=list[BasePatrimonialResponse])
def listar_bases(db: Session = Depends(get_db), _user=Depends(has_role([RoleUsuario.GESTOR]))):
    """Bases da organização, da mais recente para a mais antiga."""
    return db.execute(
        select(BasePatrimonial)
        .where(BasePatrimonial.organizacao_id == org_do_usuario(_user))
        .order_by(BasePatrimonial.data_referencia.desc())
    ).scalars().all()


@router.post("", response_model=BasePatrimonialResponse, status_code=201)
def criar_base(
    payload: BasePatrimonialCreate,
    db: Session = Depends(get_db),
    _user=Depends(has_role([RoleUsuario.GESTOR])),
):
    """Registra ativo total e patrimônio líquido numa data de referência."""
    if payload.data_referencia > hoje_da_fazenda():
        raise HTTPException(status_code=400, detail="A data de referência não pode ser futura.")
    org_id = org_do_usuario(_user)
    repetida = HTTPException(
        status_code=409,
        detail="Já existe ativo e patrimônio nesta data. Exclua o registro anterior para corrigir.",
    )
    if db.execute(
        select(BasePatrimonial.id).where(
            BasePatrimonial.organizacao_id == org_id,
            BasePatrimonial.data_referencia == payload.data_referencia,
        )
    ).first():
        raise repetida
    base = BasePatrimonial(**payload.model_dump(), organizacao_id=org_id)
    try:
        with db.begin_nested():  # duas gravações simultâneas na mesma data: a constraint decide
            db.add(base)
            db.flush()
    except IntegrityError:
        raise repetida from None
    db.refresh(base)
    registrar_auditoria(db, "CRIAR", "BasePatrimonial", base.id, _user, dados_novos=snapshot(base))
    return base


@router.delete("/{base_id}", status_code=204)
def excluir_base(
    base_id: UUID,
    db: Session = Depends(get_db),
    _user=Depends(has_role([RoleUsuario.GESTOR])),
):
    base = db.get(BasePatrimonial, base_id)
    if not base or base.organizacao_id != org_do_usuario(_user):
        raise HTTPException(status_code=404, detail="Registro de ativo e patrimônio não encontrado.")
    antes = snapshot(base)
    db.delete(base)
    db.flush()
    registrar_auditoria(db, "EXCLUIR", "BasePatrimonial", base_id, _user, antes)
