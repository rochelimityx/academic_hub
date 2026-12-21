import os
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware


def _normalize_proxy_env() -> None:
    """Normalize desktop 'socks://' proxy URLs (e.g. GNOME/Ubuntu) to 'socks5://' for httpx."""
    for key in (
        "ALL_PROXY",
        "all_proxy",
        "HTTP_PROXY",
        "http_proxy",
        "HTTPS_PROXY",
        "https_proxy",
    ):
        val = os.environ.get(key)
        if val and val.strip().lower().startswith("socks://"):
            os.environ[key] = "socks5://" + val.strip()[len("socks://"):]


_normalize_proxy_env()

from app.api.routes import ai, drive, jobs, papers, venues
from app.core.config import settings
from app.db.database import init_db


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        settings.frontend_url,
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health_check() -> dict[str, str]:
    return {
        "status": "ok",
        "service": settings.app_name,
        "version": settings.app_version,
    }


app.include_router(venues.router, prefix="/api")
app.include_router(papers.router, prefix="/api")
app.include_router(jobs.router, prefix="/api")
app.include_router(drive.router, prefix="/api")
app.include_router(ai.router, prefix="/api")
