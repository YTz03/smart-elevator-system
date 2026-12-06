"""Tests for RemoteAllocatorClient parity with local simulator and fault handling."""

from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from smart_elevator.allocator import SmartDestinationDispatchAllocator
from smart_elevator.api import RemoteAllocatorClient, RemoteAllocatorError, create_app
from smart_elevator.contract import (
    AllocationError,
    ContractValidationError,
    ElevatorState,
    Request,
    parse_simulation_config,
)
from smart_elevator.generator import GeneratorOptions, generate_requests
from smart_elevator.simulator import BuildingSimulator

EXAMPLE_CONFIG_PATH = Path(__file__).resolve().parents[2] / "data" / "example.config.json"


def _ariel_config():
    return parse_simulation_config(json.loads(EXAMPLE_CONFIG_PATH.read_text(encoding="utf-8")))


def test_remote_client_produces_identical_simulation_to_in_process() -> None:
    """BuildingSimulator + RemoteAllocatorClient matches in-process Smart DD bit-for-bit."""
    cfg = _ariel_config()
    requests = generate_requests(cfg, GeneratorOptions(num_requests=25, duration_s=40.0))

    local_res = BuildingSimulator(cfg, SmartDestinationDispatchAllocator()).run(requests)

    app = create_app()
    with TestClient(app) as test_client, RemoteAllocatorClient(
        "http://testserver",
        algorithm="smart_dd",
        http_client=test_client,
    ) as remote_client:
        remote_res = BuildingSimulator(cfg, remote_client).run(requests)
        assert remote_client.session_id is not None

    # After context exit, remote session is cleaned up
    assert app.state.session_manager.active_count() == 0
    assert remote_res.events == local_res.events
    assert remote_res.metrics == local_res.metrics
    assert remote_res.re_request_count == local_res.re_request_count


def test_remote_client_validation_and_error_handling() -> None:
    """Invalid args fail fast; timeout, HTTP errors, and bad JSON raise RemoteAllocatorError."""
    with pytest.raises(ContractValidationError):
        RemoteAllocatorClient("ftp://invalid")
    with pytest.raises(ContractValidationError):
        RemoteAllocatorClient("http://localhost:8001", timeout_s=0)

    cfg = _ariel_config()

    # Uninitialized calls raise RemoteAllocatorError (subclass of AllocationError)
    uninit = RemoteAllocatorClient("http://localhost:8001")
    with pytest.raises(RemoteAllocatorError):
        uninit.update_state(ElevatorState(elevator_id="E1", time_s=0.0, floor=0, queue=[]))
    with pytest.raises(RemoteAllocatorError):
        uninit.allocate(Request(request_id="R1", time_s=0.0, src=0, dst=5))
    uninit.close()

    # Timeout error
    def _timeout_handler(_request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out")

    with (
        httpx.Client(transport=httpx.MockTransport(_timeout_handler)) as hc,
        pytest.raises(RemoteAllocatorError, match="timed out"),
    ):
        RemoteAllocatorClient("http://mock", http_client=hc).init(cfg)

    # Non-2xx error
    def _error_500(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, json={"error": {"code": "BOOM", "message": "server down"}})

    with (
        httpx.Client(transport=httpx.MockTransport(_error_500)) as hc,
        pytest.raises(RemoteAllocatorError, match="HTTP 500"),
    ):
        RemoteAllocatorClient("http://mock", http_client=hc).init(cfg)

    # Malformed allocate response fails contract check and wraps in RemoteAllocatorError
    def _bad_allocate(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/allocator/sessions":
            return httpx.Response(201, json={"session_id": "abc"})
        if request.url.path.endswith("/init"):
            return httpx.Response(200, json={"initialized": True})
        if request.url.path.endswith("/allocate"):
            return httpx.Response(200, json={"bad": "payload"})
        return httpx.Response(200, json={"status": "closed"})

    with httpx.Client(transport=httpx.MockTransport(_bad_allocate)) as hc:
        client = RemoteAllocatorClient("http://mock", http_client=hc)
        client.init(cfg)
        with pytest.raises(AllocationError, match="invalid contract Response"):
            client.allocate(Request(request_id="R1", time_s=0.0, src=0, dst=5))
        client.close()
