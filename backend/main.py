from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import get_settings
from app.core.database import init_db
from app.api import auth, datasets, chat, workspaces, ml, reports

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Import all models so they are registered with Base
    import app.models  # noqa: F401
    await init_db()
    print(f"DataVox {settings.APP_VERSION} started - DB tables created")
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="Plateforme SaaS d'Intelligence Analytique Augmentee par Agents IA",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Routes — v1 API
API_V1 = "/api/v1"
app.include_router(auth.router, prefix=f"{API_V1}/auth", tags=["Auth"])
app.include_router(workspaces.router, prefix=f"{API_V1}/workspaces", tags=["Workspaces"])
app.include_router(datasets.router, prefix=f"{API_V1}/datasets", tags=["Datasets"])
app.include_router(chat.router, prefix=f"{API_V1}/chat", tags=["Chat"])
app.include_router(ml.router, prefix=f"{API_V1}/ml", tags=["Machine Learning"])
app.include_router(reports.router, prefix=f"{API_V1}/reports", tags=["Reports"])

# Backward-compatible routes (without /v1)
app.include_router(auth.router, prefix="/api/auth", tags=["Auth"], include_in_schema=False)
app.include_router(workspaces.router, prefix="/api/workspaces", tags=["Workspaces"], include_in_schema=False)
app.include_router(datasets.router, prefix="/api/datasets", tags=["Datasets"], include_in_schema=False)
app.include_router(chat.router, prefix="/api/chat", tags=["Chat"], include_in_schema=False)
app.include_router(ml.router, prefix="/api/ml", tags=["Machine Learning"], include_in_schema=False)
app.include_router(reports.router, prefix="/api/reports", tags=["Reports"], include_in_schema=False)


@app.get("/api/health")
@app.get("/api/v1/health", include_in_schema=False)
async def health_check():
    return {"status": "healthy", "app": settings.APP_NAME, "version": settings.APP_VERSION}
