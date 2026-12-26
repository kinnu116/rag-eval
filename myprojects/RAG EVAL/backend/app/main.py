from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from backend.app.core.config import settings
from backend.app.core.database import engine, Base
from backend.app.api.projects import router as projects_router
from backend.app.api.analysis import router as analysis_router
from backend.app.api.datasets import router as datasets_router
from backend.app.api.adapters import router as adapters_router
from backend.app.api.processes import router as processes_router
from backend.app.api.evaluations import router as evaluations_router

# Import all models so SQLAlchemy creates their tables
from backend.app.models import Project, ProjectAnalysis, RagAdapter, RagProcess, EvalRun, EvalCaseResult  # noqa: F401
from backend.app.models.dataset import Dataset, DatasetVersion, TestCase  # noqa: F401

# Ensure tables exist (creates new Phase 2 tables without touching Phase 1)
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title=settings.PROJECT_NAME,
    description="Automated RAG Evaluation Platform Backend",
    version="0.4.0"
)

# CORS configuration for Vite frontend
origins = [
    settings.FRONTEND_ORIGIN,
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:3000"
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Healthcheck
@app.get("/api/health", tags=["system"])
async def health_check():
    return {
        "status": "healthy",
        "service": settings.PROJECT_NAME,
        "version": "0.4.0",
        "phase": "4"
    }

# Register all API routes
app.include_router(projects_router, prefix=settings.API_V1_STR)
app.include_router(analysis_router, prefix=settings.API_V1_STR)
app.include_router(datasets_router, prefix=settings.API_V1_STR)
app.include_router(adapters_router, prefix=settings.API_V1_STR)
app.include_router(processes_router, prefix=settings.API_V1_STR)
app.include_router(evaluations_router, prefix=settings.API_V1_STR)
