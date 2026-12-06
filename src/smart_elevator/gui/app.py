"""FastAPI static asset mounting and unified GUI+API application factory."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from smart_elevator.api import create_app

STATIC_DIR: Path = Path(__file__).resolve().parent / "static"


def mount_gui(application: FastAPI) -> FastAPI:
    """Mount static GUI assets and `GET /` onto an existing `005-api` FastAPI app."""
    application.mount("/static", StaticFiles(directory=STATIC_DIR), name="gui-static")

    @application.get("/", include_in_schema=False)
    def serve_dashboard() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    return application


def create_gui_app(
    *,
    plugins_dir: Path | None = None,
    preset_path: Path | None = None,
    max_sessions: int = 128,
    session_ttl_s: float = 1800.0,
    remote_client_factory: Callable[..., Any] | None = None,
) -> FastAPI:
    """Create a combined FastAPI application serving both `005-api` and `006-gui`."""
    api_app = create_app(
        plugins_dir=plugins_dir,
        preset_path=preset_path,
        max_sessions=max_sessions,
        session_ttl_s=session_ttl_s,
        remote_client_factory=remote_client_factory,
    )
    return mount_gui(api_app)


app = create_gui_app()
