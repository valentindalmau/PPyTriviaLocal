"""Servidor aislado para las pruebas Playwright."""

import os

import uvicorn
from alembic import command
from alembic.config import Config
from backend.app import models

if __name__ == "__main__":
    _ = models
    command.upgrade(Config("alembic.ini"), "head")
    port = int(os.environ.get("CULTURA_E2E_PORT", "8010"))
    uvicorn.run(
        "backend.app.main:app",
        host="127.0.0.1",
        port=port,
        log_level="warning",
    )
