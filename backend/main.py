"""FastAPI application factory and browser entry points."""

from __future__ import annotations

from fastapi import FastAPI

from backend.api.routes import detection, health, statistics, video, violations
from backend.config import Settings
from backend.database.repository import Repository


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create the API-only app and initialize its local SQLite schema."""
    app_settings = settings or Settings()
    app_settings.prepare_directories()
    app = FastAPI(
        title="ITS Wrong-Lane Detection API",
        description="A configurable starter API for traffic video analysis.",
        version="0.1.0",
    )
    app.state.settings = app_settings
    app.state.repository = Repository(app_settings.database_path)
    app.state.repository.initialize()

    app.include_router(health.router, prefix="/api")
    app.include_router(video.router, prefix="/api")
    app.include_router(detection.router, prefix="/api")
    app.include_router(violations.router, prefix="/api")
    app.include_router(statistics.router, prefix="/api")

    return app


app = create_app()
