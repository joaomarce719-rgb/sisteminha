"""SAD Carcinicultura — Rotas Administrativas e Governança (RF-002, RF-003, RF-014)."""

import secrets
from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from src.database import get_db
from src.services.audit import registrar_auditoria, snapshot
from src.models.enums import RoleUsuario
from src.models.organizacao import Organizacao
from src.models.propriedade import Propriedade
from src.models.usuario import Usuario
from src.models.viveiro import Viveiro
from src.schemas.auth import UsuarioCreate, UsuarioResponse, UsuarioUpdate
from src.routers.auth import excluir_usuario_por_id, verificar_alvo_gerenciavel
from src.services.auth_service import has_role, hash_password, is_superadmin, require_superadmin

router = APIRouter(prefix="/api/v1/admin", tags=["Administração & Governança"])


# ── Schemas de Administração ──────────────────────────────────
class FazendaAdminCreate(BaseModel):
    nome: str = Field(..., min_length=2, max_length=120)
    localizacao: str | None = Field(None, max_length=255)
    area_total_ha: float | None = Field(None, gt=0)
    organizacao_id: UUID | None = None  # fazenda numa organização existente
    organizacao_nome: str | None = Field(None, max_length=120)  # ou cria uma organização nova
    identificador: str | None = Field(None, max_length=30)

    @model_validator(mode="after")
    def _uma_organizacao(self):
        if bool(self.organizacao_id) == bool(self.organizacao_nome):
            raise ValueError("Informe organizacao_id ou organizacao_nome (só um).")
        return self


class FazendaAdminResponse(BaseModel):
    id: UUID
    organizacao_id: UUID | None = None
    nome: str
    localizacao: str | None = None
    area_total_ha: float | None = None
    status_ativo: bool
    total_viveiros: int
    organizacao_nome: str | None = None
    codigo_organizacao: str | None = None  # código que os funcionários usam no cadastro
    created_at: datetime


class MetricasGlobaisAdmin(BaseModel):
    total_usuarios: int
    gestores: int
    operadores_campo: int
    vigias: int
    usuarios_ativos: int
    usuarios_bloqueados: int
    total_fazendas: int
    fazendas_ativas: int
    area_total_ha: float
    total_viveiros: int


class AprovarUsuarioRequest(BaseModel):
    papel: RoleUsuario = RoleUsuario.CAMPO
    ativo: bool = True
    # Somente superadmin: organização para cadastros ainda sem vínculo
    organizacao_id: UUID | None = None


class GestorAdminCreate(BaseModel):
    nome_completo: str = Field(..., min_length=2, max_length=120)
    email: str = Field(..., min_length=5, max_length=120)
    senha: str = Field(..., min_length=6, max_length=128)
    telefone_emergencia: str | None = Field(None, max_length=20)
    organizacao_id: UUID


class GestorAdminResponse(BaseModel):
    id: UUID
    nome_completo: str
    email: str
    papel: RoleUsuario
    telefone_emergencia: str | None = None
    ativo: bool
    organizacao_id: UUID | None = None
    organizacao_nome: str | None = None
    created_at: datetime


class OperadorCreate(BaseModel):
    nome_completo: str = Field(..., min_length=2, max_length=120)
    email: str = Field(..., min_length=5, max_length=120)
    senha: str = Field(..., min_length=6, max_length=128)
    papel: RoleUsuario = RoleUsuario.CAMPO
    telefone_emergencia: str | None = Field(None, max_length=20)


# ── 1. Métricas Globais do Sistema ────────────────────────────
@router.get("/metricas-globais", response_model=MetricasGlobaisAdmin)
def obter_metricas_globais(
    db: Session = Depends(get_db),
    _user=Depends(require_superadmin),
):
    """Retorna visão consolidada da governança da plataforma."""
    usuarios = db.scalars(select(Usuario)).all()
    propriedades = db.scalars(select(Propriedade)).all()
    viveiros_count = db.scalar(select(func.count(Viveiro.id))) or 0

    total_usuarios = len(usuarios)
    gestores = sum(1 for u in usuarios if u.papel == RoleUsuario.GESTOR)
    operadores_campo = sum(1 for u in usuarios if u.papel == RoleUsuario.CAMPO)
    vigias = sum(1 for u in usuarios if u.papel == RoleUsuario.VIGIA)
    usuarios_ativos = sum(1 for u in usuarios if u.ativo)
    usuarios_bloqueados = sum(1 for u in usuarios if not u.ativo)

    total_fazendas = len(propriedades)
    fazendas_ativas = sum(1 for p in propriedades if p.status_ativo)
    area_total_ha = sum(p.area_total_ha or 0.0 for p in propriedades)

    return MetricasGlobaisAdmin(
        total_usuarios=total_usuarios,
        gestores=gestores,
        operadores_campo=operadores_campo,
        vigias=vigias,
        usuarios_ativos=usuarios_ativos,
        usuarios_bloqueados=usuarios_bloqueados,
        total_fazendas=total_fazendas,
        fazendas_ativas=fazendas_ativas,
        area_total_ha=round(area_total_ha, 2),
        total_viveiros=viveiros_count,
    )


# ── 2. Gestão de Fazendas (Propriedades / Tenants) ────────────
@router.get("/fazendas", response_model=list[FazendaAdminResponse])
def listar_fazendas_admin(
    db: Session = Depends(get_db),
    _user=Depends(require_superadmin),
):
    """Lista todas as fazendas da plataforma com estatísticas operacionais."""
    props = db.scalars(select(Propriedade).order_by(Propriedade.nome)).all()
    resultado = []
    for p in props:
        total_v = db.scalar(select(func.count(Viveiro.id)).where(Viveiro.propriedade_id == p.id)) or 0
        org_nome = p.organizacao.nome if p.organizacao else None
        resultado.append(
            FazendaAdminResponse(
                id=p.id,
                organizacao_id=p.organizacao_id,
                nome=p.nome,
                localizacao=p.localizacao,
                area_total_ha=p.area_total_ha,
                status_ativo=p.status_ativo,
                total_viveiros=total_v,
                organizacao_nome=org_nome,
                codigo_organizacao=p.organizacao.identificador if p.organizacao else None,
                created_at=p.created_at,
            )
        )
    return resultado


@router.post("/fazendas", response_model=FazendaAdminResponse, status_code=status.HTTP_201_CREATED)
def criar_fazenda_admin(
    payload: FazendaAdminCreate,
    db: Session = Depends(get_db),
    _user=Depends(require_superadmin),
):
    """Cadastra ou aprova uma nova fazenda/propriedade na plataforma."""
    # Obter ou criar organização associada
    if payload.organizacao_id:
        org = db.get(Organizacao, payload.organizacao_id)
        if org is None:
            raise HTTPException(status_code=404, detail="Organização não encontrada.")
    else:
        org = Organizacao(
            nome=payload.organizacao_nome,
            identificador=payload.identificador or secrets.token_hex(4).upper(),
            status_ativo=True,
        )
        db.add(org)
        db.flush()

    nova_fazenda = Propriedade(
        organizacao_id=org.id,
        nome=payload.nome,
        localizacao=payload.localizacao,
        area_total_ha=payload.area_total_ha,
        status_ativo=True,
    )
    db.add(nova_fazenda)
    db.flush()
    db.refresh(nova_fazenda)
    registrar_auditoria(db, "CRIAR", "Propriedade", nova_fazenda.id, _user, dados_novos=snapshot(nova_fazenda))

    return FazendaAdminResponse(
        id=nova_fazenda.id,
        organizacao_id=org.id,
        nome=nova_fazenda.nome,
        localizacao=nova_fazenda.localizacao,
        area_total_ha=nova_fazenda.area_total_ha,
        status_ativo=nova_fazenda.status_ativo,
        total_viveiros=0,
        organizacao_nome=org.nome,
        codigo_organizacao=org.identificador,
        created_at=nova_fazenda.created_at,
    )


@router.post("/organizacoes/{org_id}/novo-codigo")
def gerar_novo_codigo_organizacao(
    org_id: UUID,
    db: Session = Depends(get_db),
    _user=Depends(require_superadmin),
):
    """Troca o código de cadastro da organização; o anterior deixa de valer para novos cadastros."""
    org = db.get(Organizacao, org_id)
    if org is None:
        raise HTTPException(status_code=404, detail="Organização não encontrada.")
    anterior = org.identificador
    org.identificador = secrets.token_hex(4).upper()
    db.flush()
    registrar_auditoria(
        db, "NOVO_CODIGO", "Organizacao", org.id, _user,
        dados_anteriores={"identificador": anterior}, dados_novos={"identificador": org.identificador},
    )
    return {"organizacao_id": org.id, "codigo_organizacao": org.identificador}


@router.put("/fazendas/{fazenda_id}/status", response_model=FazendaAdminResponse)
def alternar_status_fazenda(
    fazenda_id: UUID,
    db: Session = Depends(get_db),
    _user=Depends(require_superadmin),
):
    """Ativa, aprova ou suspende uma fazenda na plataforma."""
    fazenda = db.get(Propriedade, fazenda_id)
    if not fazenda:
        raise HTTPException(status_code=404, detail="Fazenda não encontrada.")

    fazenda.status_ativo = not fazenda.status_ativo
    db.add(fazenda)
    db.flush()
    registrar_auditoria(
        db, "ATUALIZAR", "Propriedade", fazenda.id, _user,
        {"status_ativo": not fazenda.status_ativo}, {"status_ativo": fazenda.status_ativo},
    )

    total_v = db.scalar(select(func.count(Viveiro.id)).where(Viveiro.propriedade_id == fazenda.id)) or 0
    org_nome = fazenda.organizacao.nome if fazenda.organizacao else None

    return FazendaAdminResponse(
        id=fazenda.id,
        nome=fazenda.nome,
        localizacao=fazenda.localizacao,
        area_total_ha=fazenda.area_total_ha,
        status_ativo=fazenda.status_ativo,
        total_viveiros=total_v,
        organizacao_nome=org_nome,
        created_at=fazenda.created_at,
    )


# ── 3. Gestão e Aprovação de Usuários (Método 1 Mantido) ───────
@router.post("/usuarios", response_model=UsuarioResponse, status_code=201)
def criar_usuario(
    payload: UsuarioCreate,
    db: Session = Depends(get_db),
    _user=Depends(has_role([RoleUsuario.GESTOR])),
):
    """Cria novo usuário com perfil definido (Método 1, somente GESTOR)."""
    exists = db.execute(select(Usuario).where(Usuario.email == payload.email))
    if exists.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email já cadastrado.",
        )

    senha_bruta = payload.senha or payload.password
    if not senha_bruta or len(senha_bruta) < 6:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Informe uma senha com pelo menos 6 caracteres.",
        )
    user = Usuario(
        nome_completo=payload.nome_completo,
        email=payload.email,
        senha_hash=hash_password(senha_bruta),
        papel=payload.papel,
        telefone_emergencia=payload.telefone_emergencia,
        organizacao_id=_user.organizacao_id,
        ativo=True,
    )
    db.add(user)
    db.flush()
    db.refresh(user)
    registrar_auditoria(db, "CRIAR", "Usuario", user.id, _user, dados_novos=snapshot(user))
    return user


@router.get("/usuarios", response_model=list[UsuarioResponse])
def listar_usuarios(
    db: Session = Depends(get_db),
    _user=Depends(has_role([RoleUsuario.GESTOR])),
):
    """Lista os usuários da organização (superadmin vê todos, inclusive cadastros sem vínculo)."""
    query = select(Usuario).order_by(Usuario.nome_completo)
    if not is_superadmin(_user):
        query = query.where(Usuario.organizacao_id == _user.organizacao_id)
    return db.scalars(query).all()


@router.put("/usuarios/{user_id}", response_model=UsuarioResponse)
def atualizar_usuario(
    user_id: UUID,
    payload: UsuarioUpdate,
    db: Session = Depends(get_db),
    _user=Depends(has_role([RoleUsuario.GESTOR])),
):
    """Atualiza dados/perfil de um usuário (somente GESTOR)."""
    user = db.get(Usuario, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="Usuário não encontrado.")
    verificar_alvo_gerenciavel(user, _user)

    antes = snapshot(user)
    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(user, field, value)

    db.add(user)
    db.flush()
    db.refresh(user)
    registrar_auditoria(db, "ATUALIZAR", "Usuario", user.id, _user, antes, snapshot(user))
    return user


@router.put("/usuarios/{user_id}/aprovar", response_model=UsuarioResponse)
def aprovar_usuario(
    user_id: UUID,
    payload: AprovarUsuarioRequest,
    db: Session = Depends(get_db),
    _user=Depends(has_role([RoleUsuario.GESTOR])),
):
    """Aprova e ativa o usuário, definindo seu papel operacional oficial."""
    user = db.get(Usuario, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="Usuário não encontrado.")
    verificar_alvo_gerenciavel(user, _user)

    antes = snapshot(user)
    if user.organizacao_id is None:
        user.organizacao_id = (
            payload.organizacao_id if is_superadmin(_user) and payload.organizacao_id else _user.organizacao_id
        )
    user.papel = payload.papel
    user.ativo = payload.ativo
    db.add(user)
    db.flush()
    db.refresh(user)
    registrar_auditoria(db, "APROVAR", "Usuario", user.id, _user, antes, snapshot(user))
    return user


# Sem caracteres que se confundem na tela (I/l/1, O/0) nem símbolos: a senha é lida e digitada à mão.
_ALFABETO_SENHA_TEMPORARIA = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnpqrstuvwxyz23456789"


def gerar_senha_temporaria(tamanho: int = 12) -> str:
    return "".join(secrets.choice(_ALFABETO_SENHA_TEMPORARIA) for _ in range(tamanho))


@router.post("/usuarios/{user_id}/resetar-senha")
def resetar_senha(
    user_id: UUID,
    db: Session = Depends(get_db),
    _user=Depends(has_role([RoleUsuario.GESTOR])),
):
    """Gera uma senha temporária aleatória, exibida uma única vez ao GESTOR (somente GESTOR)."""
    user = db.get(Usuario, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="Usuário não encontrado.")
    verificar_alvo_gerenciavel(user, _user)

    senha_temporaria = gerar_senha_temporaria()
    user.senha_hash = hash_password(senha_temporaria)
    db.add(user)
    db.flush()
    registrar_auditoria(db, "RESETAR_SENHA", "Usuario", user.id, _user)
    return {
        "detail": f"Senha de {user.nome_completo} redefinida. Repasse a senha temporária ao usuário.",
        "senha_temporaria": senha_temporaria,
    }


@router.delete("/usuarios/{user_id}", status_code=204)
def excluir_usuario(
    user_id: UUID,
    db: Session = Depends(get_db),
    _user=Depends(has_role([RoleUsuario.GESTOR])),
):
    """Remove permanentemente um usuário (somente GESTOR)."""
    excluir_usuario_por_id(db, user_id, _user)
    return None


# ── 4. Gestão de Usuários Administrativos (Exclusivo Superadmin) ───
@router.get("/gestores", response_model=list[GestorAdminResponse])
def listar_gestores_admin(
    db: Session = Depends(get_db),
    _user=Depends(require_superadmin),
):
    """Lista todos os gestores administrativos com suas fazendas associadas."""
    gestores = db.scalars(
        select(Usuario).where(Usuario.papel == RoleUsuario.GESTOR).order_by(Usuario.nome_completo)
    ).all()
    resultado = []
    for g in gestores:
        org_nome = g.organizacao.nome if g.organizacao else None
        resultado.append(
            GestorAdminResponse(
                id=g.id,
                nome_completo=g.nome_completo,
                email=g.email,
                papel=g.papel,
                telefone_emergencia=g.telefone_emergencia,
                ativo=g.ativo,
                organizacao_id=g.organizacao_id,
                organizacao_nome=org_nome,
                created_at=g.created_at,
            )
        )
    return resultado


@router.post("/gestores", response_model=GestorAdminResponse, status_code=status.HTTP_201_CREATED)
def criar_gestor_admin(
    payload: GestorAdminCreate,
    db: Session = Depends(get_db),
    _user=Depends(require_superadmin),
):
    """Cria um novo usuário administrativo (Gestor de Fazenda) vinculado a uma organização/fazenda."""
    exists = db.execute(select(Usuario).where(Usuario.email == payload.email))
    if exists.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email já cadastrado.",
        )

    org = db.get(Organizacao, payload.organizacao_id)
    if org is None:
        raise HTTPException(status_code=404, detail="Organização não encontrada.")
    org_id, org_nome = org.id, org.nome

    user = Usuario(
        nome_completo=payload.nome_completo,
        email=payload.email,
        senha_hash=hash_password(payload.senha),
        papel=RoleUsuario.GESTOR,
        telefone_emergencia=payload.telefone_emergencia,
        organizacao_id=org_id,
        ativo=True,
    )
    db.add(user)
    db.flush()
    db.refresh(user)
    registrar_auditoria(db, "CRIAR", "Usuario", user.id, _user, dados_novos=snapshot(user))

    return GestorAdminResponse(
        id=user.id,
        nome_completo=user.nome_completo,
        email=user.email,
        papel=user.papel,
        telefone_emergencia=user.telefone_emergencia,
        ativo=user.ativo,
        organizacao_id=user.organizacao_id,
        organizacao_nome=org_nome,
        created_at=user.created_at,
    )


# ── 5. Gestão de Operadores Normais de Campo (Método 1 Mantido) ───
@router.get("/operadores", response_model=list[UsuarioResponse])
def listar_operadores_campo(
    db: Session = Depends(get_db),
    _user=Depends(has_role([RoleUsuario.GESTOR])),
):
    """Lista apenas operadores normais de campo e vigias."""
    operadores = db.scalars(
        select(Usuario)
        .where(
            Usuario.papel.in_([RoleUsuario.CAMPO, RoleUsuario.VIGIA]),
            Usuario.organizacao_id == _user.organizacao_id,
        )
        .order_by(Usuario.nome_completo)
    ).all()
    return list(operadores)


@router.post("/operadores", response_model=UsuarioResponse, status_code=status.HTTP_201_CREATED)
def criar_operador_normal(
    payload: OperadorCreate,
    db: Session = Depends(get_db),
    _user=Depends(has_role([RoleUsuario.GESTOR])),
):
    """Cria colaborador normal de campo ou vigia (Método 1 para gestor da fazenda)."""
    exists = db.execute(select(Usuario).where(Usuario.email == payload.email))
    if exists.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email já cadastrado.",
        )

    papel = payload.papel if payload.papel in [RoleUsuario.CAMPO, RoleUsuario.VIGIA] else RoleUsuario.CAMPO

    user = Usuario(
        nome_completo=payload.nome_completo,
        email=payload.email,
        senha_hash=hash_password(payload.senha),
        papel=papel,
        telefone_emergencia=payload.telefone_emergencia,
        organizacao_id=_user.organizacao_id,
        ativo=True,
    )
    db.add(user)
    db.flush()
    db.refresh(user)
    registrar_auditoria(db, "CRIAR", "Usuario", user.id, _user, dados_novos=snapshot(user))
    return user
