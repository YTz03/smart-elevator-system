"""Tests for session-based Allocator-as-a-Service HTTP endpoints."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from smart_elevator.api import SessionManager, create_app

EXAMPLE_CONFIG_PATH = Path(__file__).resolve().parents[2] / "data" / "example.config.json"


def _ariel_dict() -> dict:
    return json.loads(EXAMPLE_CONFIG_PATH.read_text(encoding="utf-8"))


def test_allocator_session_lifecycle_default_smart_dd_and_omitted_sensors() -> None:
    """Create (default smart_dd) -> init -> update_state (no sensors) -> allocate -> delete."""
    client = TestClient(create_app())

    # Create without body -> defaults to smart_dd
    r_create = client.post("/api/allocator/sessions")
    assert r_create.status_code == 201
    created = r_create.json()
    sid = created["session_id"]
    assert created["algorithm"] == "smart_dd"
    assert created["initialized"] is False

    # GET session metadata
    r_get = client.get(f"/api/allocator/sessions/{sid}")
    assert r_get.status_code == 200
    assert r_get.json()["session_id"] == sid

    # Init with Ariel Tower
    r_init = client.post(f"/api/allocator/sessions/{sid}/init", json=_ariel_dict())
    assert r_init.status_code == 200
    assert r_init.json()["initialized"] is True
    assert r_init.json()["building_name"] == "Ariel Tower"

    # update_state without optional persons/load_kg
    r_state = client.post(
        f"/api/allocator/sessions/{sid}/update_state",
        json={"elevator_id": "E1", "time_s": 1.0, "floor": 2, "queue": [5]},
    )
    assert r_state.status_code == 200
    assert r_state.json()["elevator_id"] == "E1"

    # Request (2 -> 5) can ONLY be served by E1 (Rule 8)
    r_alloc = client.post(
        f"/api/allocator/sessions/{sid}/allocate",
        json={"request_id": "R1", "time_s": 1.5, "src": 2, "dst": 5},
    )
    assert r_alloc.status_code == 200
    assert r_alloc.json() == {"request_id": "R1", "elevator_id": "E1"}

    # Delete session
    r_del = client.delete(f"/api/allocator/sessions/{sid}")
    assert r_del.status_code == 200
    assert r_del.json() == {"status": "closed", "session_id": sid}

    # Deleted session returns 404 SESSION_NOT_FOUND
    r_missing = client.get(f"/api/allocator/sessions/{sid}")
    assert r_missing.status_code == 404
    assert r_missing.json()["error"]["code"] == "SESSION_NOT_FOUND"


def test_session_isolation_limits_and_validation_errors() -> None:
    """Concurrent sessions stay isolated; invalid payloads and lifecycle states return 4xx."""
    app = create_app(max_sessions=2)
    client = TestClient(app)

    # Unknown algorithm -> 404 UNKNOWN_ALGORITHM
    r_bad_algo = client.post("/api/allocator/sessions", json={"algorithm": "does_not_exist"})
    assert r_bad_algo.status_code == 404
    assert r_bad_algo.json()["error"]["code"] == "UNKNOWN_ALGORITHM"

    s1 = client.post("/api/allocator/sessions", json={"algorithm": "fcfs"}).json()["session_id"]
    s2 = client.post("/api/allocator/sessions", json={"algorithm": "scan"}).json()["session_id"]

    # 3rd concurrent session exceeds max_sessions=2 -> 429 SESSION_LIMIT_REACHED
    r_limit = client.post("/api/allocator/sessions")
    assert r_limit.status_code == 429
    assert r_limit.json()["error"]["code"] == "SESSION_LIMIT_REACHED"

    # Calling update_state/allocate before init -> 409 SESSION_NOT_INITIALIZED
    r_uninit = client.post(
        f"/api/allocator/sessions/{s1}/allocate",
        json={"request_id": "R0", "time_s": 0.0, "src": 0, "dst": 5},
    )
    assert r_uninit.status_code == 409
    assert r_uninit.json()["error"]["code"] == "SESSION_NOT_INITIALIZED"

    # Init both sessions independently
    cfg1 = _ariel_dict()
    cfg2 = _ariel_dict()
    cfg2["building"]["elevators"] = [cfg2["building"]["elevators"][0]]
    assert client.post(f"/api/allocator/sessions/{s1}/init", json=cfg1).status_code == 200
    assert client.post(f"/api/allocator/sessions/{s2}/init", json=cfg2).status_code == 200

    # Extra property on SimulationConfig -> 422 CONTRACT_VALIDATION_ERROR
    bad_cfg = _ariel_dict()
    bad_cfg["extra_field"] = True
    r_bad_cfg = client.post(f"/api/allocator/sessions/{s1}/init", json=bad_cfg)
    assert r_bad_cfg.status_code == 422
    assert r_bad_cfg.json()["error"]["code"] == "CONTRACT_VALIDATION_ERROR"

    # Rule 6 unservable request (floor 99) -> 422 CONTRACT_VALIDATION_ERROR
    r_bad_req = client.post(
        f"/api/allocator/sessions/{s1}/allocate",
        json={"request_id": "R99", "time_s": 1.0, "src": 0, "dst": 99},
    )
    assert r_bad_req.status_code == 422
    assert r_bad_req.json()["error"]["code"] == "CONTRACT_VALIDATION_ERROR"

    # TTL eviction check via SessionManager clock
    now = 100.0
    mgr = SessionManager(session_ttl_s=5.0, clock=lambda: now)
    sess = mgr.create_session("smart_dd")
    assert mgr.active_count() == 1
    now = 110.0
    assert mgr.active_count() == 0
    assert sess.session_id not in mgr._sessions
