"""SAD Carcinicultura — Ponto de entrada da aplicação FastAPI.

Registra todos os routers, configura CORS, e expõe a documentação
Swagger/OpenAPI em /docs e /redoc (RNF-06).
"""

import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.config import get_settings
from src.database import init_db, verificar_enums_do_banco
from src.services.regras_data import hoje_da_fazenda

# Importar modelos para que o metadata os registre
import src.models  # noqa: F401

from src.routers import (
    admin,
    alertas,
    auditoria,
    auth,
    bases_patrimoniais,
    biometrias,
    ciclos,
    custos,
    etapas_preparo,
    insumos,
    manejos,
    modelo_ciclo,
    organizacoes,
    precos,
    propriedades,
    rondas,
    simulacao,
    tabelas_alimentares,
    usos_insumo,
    vendas,
    viveiros,
)

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifecycle: cria tabelas no startup (dev)."""
    if settings.app_debug:
        init_db()
    await asyncio.to_thread(verificar_enums_do_banco)  # consulta síncrona: fora do event loop
    yield


app = FastAPI(
    title=settings.app_title,
    version=settings.app_version,
    description=(
        "Sistema de Apoio à Decisão Bioeconômico para Carcinicultura "
        "(Litopenaeus vannamei) — API REST com motor de inferência fuzzy "
        "e algoritmo preditivo ΔV para decisão de despesca."
    ),
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# ── CORS ─────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Routers ──────────────────────────────────────────
app.include_router(auth.router)
app.include_router(auth.users_router)
app.include_router(viveiros.router)
app.include_router(organizacoes.router)
app.include_router(propriedades.router)
app.include_router(ciclos.router)
app.include_router(biometrias.router)
app.include_router(biometrias.global_router)
app.include_router(manejos.router)
app.include_router(manejos.global_router)
app.include_router(custos.router)
app.include_router(custos.global_router)
app.include_router(insumos.router)
app.include_router(usos_insumo.router)
app.include_router(etapas_preparo.router)
app.include_router(vendas.router)
app.include_router(precos.router)
app.include_router(bases_patrimoniais.router)
app.include_router(simulacao.router)
app.include_router(simulacao.global_router)
app.include_router(modelo_ciclo.router)
app.include_router(rondas.router)
app.include_router(alertas.router)
app.include_router(tabelas_alimentares.router)
app.include_router(auditoria.router)
app.include_router(admin.router)


@app.get("/api/v1/config/hoje", tags=["Health"])
def hoje_na_fazenda():
    """Data de hoje e fuso da fazenda: o frontend usa o fuso para o "hoje" dos formulários bater com a API."""
    return {"data": hoje_da_fazenda(), "fuso": settings.fazenda_fuso_horario}


@app.get("/", tags=["Health"])
async def health_check():
    """Endpoint de verificação de saúde da API."""
    return {
        "status": "online",
        "sistema": "SAD Carcinicultura",
        "versao": settings.app_version,
    }
