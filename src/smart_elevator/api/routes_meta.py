"""Metadata and catalog discovery routes (`/api/health`, `/api/algorithms`, `/api/presets`)."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi import APIRouter, Request

from smart_elevator.allocator import DEFAULT_ALGORITHM, list_algorithms
from smart_elevator.api.schemas import (
    AlgorithmInfo,
    AlgorithmsResponse,
    HealthResponse,
    PresetInfo,
    PresetsResponse,
)
from smart_elevator.contract import parse_simulation_config

router = APIRouter(prefix="/api", tags=["meta"])


@router.get("/health", response_model=HealthResponse)
def get_health(request: Request) -> HealthResponse:
    """Return service health and active session count."""
    sessions = request.app.state.session_manager
    return HealthResponse(
        status="ok",
        service="smart-elevator-api",
        default_algorithm=DEFAULT_ALGORITHM,
        active_sessions=sessions.active_count(),
    )


@router.get("/algorithms", response_model=AlgorithmsResponse)
def get_algorithms(request: Request) -> AlgorithmsResponse:
    """List all registered and discovered allocation algorithms."""
    plugins_dir: Path | None = request.app.state.plugins_dir
    entries = list_algorithms(plugins_dir=plugins_dir)
    return AlgorithmsResponse(
        default_algorithm=DEFAULT_ALGORITHM,
        algorithms=[
            AlgorithmInfo(
                key=entry.key,
                display_name=entry.display_name,
                is_default=(entry.key == DEFAULT_ALGORITHM),
            )
            for entry in entries
        ],
    )


@router.get("/presets", response_model=PresetsResponse)
def get_presets(request: Request) -> PresetsResponse:
    """Return the built-in reference building preset (`Ariel Tower`)."""
    preset_path: Path = request.app.state.preset_path
    raw = json.loads(preset_path.read_text(encoding="utf-8"))
    cfg = parse_simulation_config(raw)
    return PresetsResponse(
        presets=[
            PresetInfo(
                id="ariel_tower",
                name=cfg.building.name,
                config=cfg.model_dump(mode="json", exclude_none=True),
            )
        ]
    )
