from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from backend.app.api import (
    competitive,
    dashboard,
    generation,
    items,
    quality,
    dictionary,
    reviews,
    settings,
    transfer,
)
from backend.app.database import engine
from backend.app.settings import get_settings


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    get_settings().backup_dir.mkdir(parents=True, exist_ok=True)
    app.state.engine = engine
    yield


def create_app() -> FastAPI:
    config = get_settings()
    app = FastAPI(
        title="cultura-local",
        version="1.1.0",
        description="Memoria y entrenamiento adaptativo local-first.",
        lifespan=lifespan,
    )
    app.state.engine = engine
    app.add_middleware(
        CORSMiddleware,
        allow_origins=config.cors_origin_list,
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(dashboard.router, prefix="/api")
    app.include_router(items.router, prefix="/api")
    app.include_router(reviews.router, prefix="/api")
    app.include_router(transfer.router, prefix="/api")
    app.include_router(settings.router, prefix="/api")
    app.include_router(competitive.router, prefix="/api")
    app.include_router(generation.router, prefix="/api")
    app.include_router(generation.ollama_router, prefix="/api")
    app.include_router(quality.router, prefix="/api")
    app.include_router(dictionary.router, prefix="/api")

    @app.get("/api/health")
    def health() -> dict[str, str]:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return {"status": "ok", "database": "connected", "mode": "local-first"}

    dist = config.frontend_dist
    if dist.is_dir():
        assets = dist / "assets"
        if assets.is_dir():
            app.mount("/assets", StaticFiles(directory=assets), name="assets")

        @app.get("/{path:path}", include_in_schema=False)
        def spa(path: str) -> FileResponse:
            requested = (dist / path).resolve()
            if requested.is_file() and dist.resolve() in requested.parents:
                return FileResponse(requested)
            return FileResponse(dist / "index.html")

    else:

        @app.get("/", include_in_schema=False)
        def development_hint() -> dict[str, str]:
            return {
                "message": "Frontend no compilado. Ejecutá scripts/dev.ps1 o scripts/dev.sh.",
                "api_docs": "/docs",
            }

    return app


app = create_app()
