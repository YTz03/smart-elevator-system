"""Parity and end-to-end HTTP tests for the zero-dependency ESP32 MicroPython allocator."""

from __future__ import annotations

import ast
import json
import sys
import threading
from pathlib import Path

import httpx

from smart_elevator.allocator import SmartDestinationDispatchAllocator
from smart_elevator.api.client import RemoteAllocatorClient
from smart_elevator.contract import (
    ElevatorState,
    Request,
    Response,
    SimulationConfig,
    parse_simulation_config,
)
from smart_elevator.generator import GeneratorOptions, generate_requests
from smart_elevator.simulator import BuildingSimulator

REPO_ROOT = Path(__file__).resolve().parents[2]
ESP32_DIR = REPO_ROOT / "esp32"
EXAMPLE_CONFIG_PATH = REPO_ROOT / "data" / "example.config.json"

if str(ESP32_DIR) not in sys.path:
    sys.path.insert(0, str(ESP32_DIR))

from http_server import create_server_socket, serve_forever
from smart_dd_esp import SmartDDEspAllocator


class _EspAllocatorAdapter:
    """Adapts `SmartDDEspAllocator` (plain dicts) to `AllocatorProtocol` for simulator parity."""

    def __init__(self) -> None:
        self._inner = SmartDDEspAllocator()

    def init(self, config: SimulationConfig) -> None:
        self._inner.init(config.model_dump(mode="json", exclude_none=True))

    def update_state(self, state: ElevatorState) -> None:
        self._inner.update_state(state.model_dump(mode="json", exclude_none=True))

    def allocate(self, request: Request) -> Response:
        raw = self._inner.allocate(request.model_dump(mode="json", exclude_none=True))
        return Response(request_id=raw["request_id"], elevator_id=raw["elevator_id"])


def _ariel_config(seed: int = 42) -> SimulationConfig:
    raw = json.loads(EXAMPLE_CONFIG_PATH.read_text(encoding="utf-8"))
    raw["seed"] = seed
    return parse_simulation_config(raw)


def _office_config(num_cars: int = 3, seed: int = 11) -> SimulationConfig:
    raw = json.loads(EXAMPLE_CONFIG_PATH.read_text(encoding="utf-8"))
    raw["seed"] = seed
    raw["building"]["floors"] = {"min": 0, "max": 20}
    base_e = raw["building"]["elevators"][0]
    base_e["floors"] = {"min": 0, "max": 20}
    raw["building"]["elevators"] = [
        {
            **base_e,
            "id": f"E{i + 1}",
            "initial_floor": int(i * 20 / max(1, num_cars - 1)) if num_cars > 1 else 0,
        }
        for i in range(num_cars)
    ]
    return parse_simulation_config(raw)


def test_esp32_smart_dd_has_zero_third_party_imports() -> None:
    """ESP32 modules must import only MicroPython-safe stdlib modules."""
    allowed = {"math", "json", "socket", "gc", "time", "smart_dd_esp"}
    for fname in ("smart_dd_esp.py", "http_server.py"):
        tree = ast.parse((ESP32_DIR / fname).read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert alias.name in allowed, f"{fname} must not import {alias.name}"
            elif isinstance(node, ast.ImportFrom) and node.module:
                assert node.module in allowed, f"{fname} must not import {node.module}"


def test_esp32_smart_dd_exact_parity_with_pc_allocator() -> None:
    """SmartDDEspAllocator produces 100% identical events & metrics to SmartDestinationDispatchAllocator."""
    cases = [
        (_ariel_config(42), GeneratorOptions(num_requests=50, duration_s=120.0)),
        (
            _office_config(3, 11),
            GeneratorOptions(
                num_requests=100,
                duration_s=60.0,
                lobby_ratio=0.95,
                lobby_depart_ratio=0.95,
            ),
        ),
        (
            _office_config(3, 12),
            GeneratorOptions(
                num_requests=100,
                duration_s=60.0,
                lobby_ratio=0.95,
                lobby_depart_ratio=0.05,
            ),
        ),
    ]
    for cfg, opts in cases:
        reqs = generate_requests(cfg, opts)
        pc_res = BuildingSimulator(cfg, SmartDestinationDispatchAllocator()).run(reqs)
        esp_res = BuildingSimulator(cfg, _EspAllocatorAdapter()).run(reqs)
        assert esp_res.events == pc_res.events
        assert esp_res.metrics == pc_res.metrics
        assert esp_res.re_request_count == pc_res.re_request_count

    # 30-passenger burst test
    burst_cfg = _office_config(2, 42)
    burst_cfg.building.elevators[1].initial_floor = 0
    burst = [
        Request(request_id=f"B{i:02d}", time_s=round(0.05 * i, 3), src=0, dst=10)
        for i in range(30)
    ]
    pc_burst = BuildingSimulator(burst_cfg, SmartDestinationDispatchAllocator()).run(burst)
    esp_burst = BuildingSimulator(burst_cfg, _EspAllocatorAdapter()).run(burst)
    assert esp_burst.events == pc_burst.events
    assert esp_burst.metrics == pc_burst.metrics

    # Omitted-sensor (persons=None, load_kg=None) parity
    pc_none = SmartDestinationDispatchAllocator()
    esp_none = _EspAllocatorAdapter()
    pc_none.init(burst_cfg)
    esp_none.init(burst_cfg)
    for i in range(16):
        q = [0, 10] if i > 0 else []
        pc_none.update_state(ElevatorState(elevator_id="E1", time_s=float(i) * 0.05, floor=0, queue=q))
        pc_none.update_state(ElevatorState(elevator_id="E2", time_s=float(i) * 0.05, floor=0, queue=q))
        esp_none.update_state(ElevatorState(elevator_id="E1", time_s=float(i) * 0.05, floor=0, queue=q))
        esp_none.update_state(ElevatorState(elevator_id="E2", time_s=float(i) * 0.05, floor=0, queue=q))
        req = Request(request_id=f"N{i}", time_s=float(i) * 0.05, src=0, dst=10)
        assert esp_none.allocate(req) == pc_none.allocate(req)


def test_esp32_http_server_end_to_end_with_remote_allocator_client() -> None:
    """ESP32 HTTP server works end-to-end with RemoteAllocatorClient and matches local smart_dd."""
    sock = create_server_socket(host="127.0.0.1", port=0)
    port = sock.getsockname()[1]
    stop = False
    thread = threading.Thread(
        target=serve_forever,
        args=(sock, lambda: stop),
        daemon=True,
    )
    thread.start()
    base_url = f"http://127.0.0.1:{port}"

    try:
        health = httpx.get(f"{base_url}/api/health", timeout=5.0)
        assert health.status_code == 200
        assert health.json()["algorithm"] == "smart_dd"

        for cfg, opts in [
            (_ariel_config(42), GeneratorOptions(num_requests=50, duration_s=120.0)),
            (
                _office_config(3, 11),
                GeneratorOptions(
                    num_requests=60,
                    duration_s=60.0,
                    lobby_ratio=0.95,
                    lobby_depart_ratio=0.95,
                ),
            ),
        ]:
            reqs = generate_requests(cfg, opts)
            local_res = BuildingSimulator(cfg, SmartDestinationDispatchAllocator()).run(reqs)
            with RemoteAllocatorClient(base_url, algorithm="smart_dd", timeout_s=10.0) as client:
                remote_res = BuildingSimulator(cfg, client).run(reqs)
            assert remote_res.events == local_res.events
            assert remote_res.metrics == local_res.metrics
            assert remote_res.re_request_count == local_res.re_request_count
    finally:
        stop = True
        thread.join(timeout=3.0)
        sock.close()
