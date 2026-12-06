"""FastAPI application factory, CORS configuration, and unified error handlers."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from smart_elevator.api.client import RemoteAllocatorClient
from smart_elevator.api.routes_allocator import router as allocator_router
from smart_elevator.api.routes_meta import router as meta_router
from smart_elevator.api.routes_simulation import router as simulation_router
from smart_elevator.api.schemas import (
    ApiError,
    RemoteAllocatorError,
    ServiceErrorDetail,
    ServiceErrorEnvelope,
)
from smart_elevator.api.sessions import SessionManager
from smart_elevator.contract import AllocationError, ContractValidationError

DEFAULT_PRESET_PATH: Path = Path(__file__).resolve().parents[3] / "data" / "example.config.json"


def _error_response(
    status_code: int,
    code: str,
    message: str,
    details: list[Any] | None = None,
) -> JSONResponse:
    envelope = ServiceErrorEnvelope(
        error=ServiceErrorDetail(code=code, message=message, details=details)
    )
    return JSONResponse(status_code=status_code, content=envelope.model_dump(mode="json"))


def create_app(
    *,
    plugins_dir: Path | None = None,
    preset_path: Path | None = None,
    max_sessions: int = 128,
    session_ttl_s: float = 1800.0,
    remote_client_factory: Callable[..., Any] | None = None,
) -> FastAPI:
    """Create and configure the `smart_elevator.api` FastAPI application."""
    application = FastAPI(
        title="Smart Elevator Allocation API",
        description=(
            "Open CONTRACT.md-compliant Allocator-as-a-Service and Simulation/Replay Gateway."
        ),
        version="0.1.0",
    )
    application.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    application.state.plugins_dir = plugins_dir
    application.state.preset_path = preset_path if preset_path is not None else DEFAULT_PRESET_PATH
    application.state.session_manager = SessionManager(
        plugins_dir=plugins_dir,
        max_sessions=max_sessions,
        session_ttl_s=session_ttl_s,
    )
    application.state.remote_client_factory = (
        remote_client_factory if remote_client_factory is not None else RemoteAllocatorClient
    )

    @application.exception_handler(ApiError)
    def _handle_api_error(_request: Request, exc: ApiError) -> JSONResponse:
        return _error_response(exc.status_code, exc.code, exc.message, exc.details)

    @application.exception_handler(RemoteAllocatorError)
    def _handle_remote_error(_request: Request, exc: RemoteAllocatorError) -> JSONResponse:
        return _error_response(exc.status_code, exc.code, exc.message, exc.details)

    @application.exception_handler(ContractValidationError)
    def _handle_contract_error(_request: Request, exc: ContractValidationError) -> JSONResponse:
        return _error_response(422, "CONTRACT_VALIDATION_ERROR", str(exc))

    @application.exception_handler(AllocationError)
    def _handle_allocation_error(_request: Request, exc: AllocationError) -> JSONResponse:
        return _error_response(422, "ALLOCATION_ERROR", str(exc))

    @application.exception_handler(RequestValidationError)
    def _handle_request_validation_error(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        return _error_response(
            422,
            "REQUEST_VALIDATION_ERROR",
            "Request payload validation failed",
            details=jsonable_encoder(exc.errors()),
        )

    application.include_router(meta_router)
    application.include_router(allocator_router)
    application.include_router(simulation_router)
    return application


app = create_app()
