"""Parity test ensuring esp32/smart_dd.py matches PC SmartDestinationDispatchAllocator."""

from __future__ import annotations

import importlib.util
from pathlib import Path

from smart_elevator.allocator.algorithms.smart_dd import SmartDestinationDispatchAllocator
from smart_elevator.contract import (
    ElevatorState,
    Request,
    Response,
    SimulationConfig,
    parse_simulation_config,
)
from smart_elevator.generator import generate_requests
from smart_elevator.simulator import BuildingSimulator

REPO_ROOT = Path(__file__).resolve().parents[2]
ESP32_SMART_DD_PATH = REPO_ROOT / "esp32" / "smart_dd.py"
EXAMPLE_CONFIG_PATH = REPO_ROOT / "data" / "example.config.json"


def _load_esp32_allocator_cls():
    spec = importlib.util.spec_from_file_location("esp32_smart_dd", ESP32_SMART_DD_PATH)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.SmartDDAllocator


class _Esp32Adapter:
    """Wraps esp32/smart_dd.py (raw JSON dicts) in AllocatorProtocol for parity testing."""

    def __init__(self) -> None:
        self._inner = _load_esp32_allocator_cls()()

    def init(self, config: SimulationConfig) -> None:
        self._inner.init(config.model_dump(mode="json", exclude_none=True))

    def update_state(self, state: ElevatorState) -> None:
        self._inner.update_state(state.model_dump(mode="json", exclude_none=True))

    def allocate(self, request: Request) -> Response:
        raw = self._inner.allocate(request.model_dump(mode="json", exclude_none=True))
        return Response.model_validate(raw)


def test_esp32_smart_dd_matches_pc_smart_dd_identically() -> None:
    """Verify esp32/smart_dd.py makes 100% identical assignments to PC smart_dd.py.

    - Sent to: esp32.smart_dd.SmartDDAllocator vs SmartDestinationDispatchAllocator
    - Input: data/example.config.json + deterministic generated requests
    - Expected Output: Identical OutputCsvRow sequence (assignments, pickups, dropoffs)
    """
    config = parse_simulation_config(EXAMPLE_CONFIG_PATH.read_text(encoding="utf-8"))
    requests = generate_requests(config)

    pc_rows = BuildingSimulator(config, SmartDestinationDispatchAllocator()).run(requests)
    esp_rows = BuildingSimulator(config, _Esp32Adapter()).run(requests)

    assert esp_rows == pc_rows
