"""Session-based Allocator-as-a-Service HTTP routes."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Body, Request

from smart_elevator.api.schemas import (
    SessionCreatePayload,
    SessionDeleteResponse,
    SessionInfoResponse,
    SessionInitResponse,
    SessionStateAckResponse,
)
from smart_elevator.api.sessions import SessionManager
from smart_elevator.contract import (
    parse_elevator_state,
    parse_request,
    parse_simulation_config,
)

router = APIRouter(prefix="/api/allocator", tags=["allocator"])


def _sessions(request: Request) -> SessionManager:
    return request.app.state.session_manager


@router.post("/sessions", response_model=SessionInfoResponse, status_code=201)
def create_session(
    request: Request,
    payload: Annotated[SessionCreatePayload | None, Body()] = None,
) -> SessionInfoResponse:
    """Create a new isolated allocator session (defaults to `smart_dd`)."""
    opts = payload if payload is not None else SessionCreatePayload()
    sess = _sessions(request).create_session(opts.algorithm)
    return SessionInfoResponse(
        session_id=sess.session_id,
        algorithm=sess.algorithm,
        display_name=sess.display_name,
        initialized=sess.initialized,
    )


@router.get("/sessions/{session_id}", response_model=SessionInfoResponse)
def get_session(session_id: str, request: Request) -> SessionInfoResponse:
    """Inspect metadata and initialization state for an active session."""
    sess = _sessions(request).get_session(session_id)
    return SessionInfoResponse(
        session_id=sess.session_id,
        algorithm=sess.algorithm,
        display_name=sess.display_name,
        initialized=sess.initialized,
    )


@router.post("/sessions/{session_id}/init", response_model=SessionInitResponse)
def init_session(
    session_id: str,
    request: Request,
    payload: Annotated[dict[str, Any], Body()],
) -> SessionInitResponse:
    """Initialize a session with a strict `CONTRACT.md` `SimulationConfig`."""
    config = parse_simulation_config(payload)
    sess = _sessions(request).init_session(session_id, config)
    return SessionInitResponse(
        session_id=sess.session_id,
        algorithm=sess.algorithm,
        initialized=True,
        building_name=config.building.name,
        elevator_count=len(config.building.elevators),
    )


@router.post("/sessions/{session_id}/update_state", response_model=SessionStateAckResponse)
def update_state(
    session_id: str,
    request: Request,
    payload: Annotated[dict[str, Any], Body()],
) -> SessionStateAckResponse:
    """Validate an `ElevatorState` update and forward it to the session allocator."""
    state = parse_elevator_state(payload)
    _sessions(request).update_state(session_id, state)
    return SessionStateAckResponse(
        status="ok",
        session_id=session_id,
        elevator_id=state.elevator_id,
        time_s=state.time_s,
    )


@router.post("/sessions/{session_id}/allocate")
def allocate(
    session_id: str,
    request: Request,
    payload: Annotated[dict[str, Any], Body()],
) -> dict[str, Any]:
    """Allocate a `Request` on an initialized session and return strict `Response` JSON."""
    req = parse_request(payload)
    resp = _sessions(request).allocate(session_id, req)
    return resp.model_dump(mode="json")


@router.delete("/sessions/{session_id}", response_model=SessionDeleteResponse)
def delete_session(session_id: str, request: Request) -> SessionDeleteResponse:
    """Close and remove an active allocator session."""
    _sessions(request).delete_session(session_id)
    return SessionDeleteResponse(status="closed", session_id=session_id)
