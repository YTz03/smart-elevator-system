"""Unit and simulator-backed tests for FCFS, SCAN, and Smart DD allocators."""

from __future__ import annotations

import ast
import json
from pathlib import Path

import pytest

from smart_elevator.allocator import (
    FCFSAllocator,
    SCANAllocator,
    SmartDestinationDispatchAllocator,
)
from smart_elevator.contract import (
    AllocationError,
    ContractValidationError,
    ElevatorState,
    Request,
    parse_simulation_config,
    validate_response_for_request,
)
from smart_elevator.generator import GeneratorOptions, generate_requests
from smart_elevator.simulator import BuildingSimulator

EXAMPLE_CONFIG_PATH = Path(__file__).resolve().parents[2] / "data" / "example.config.json"
ALLOCATOR_SRC_DIR = (
    Path(__file__).resolve().parents[2] / "src" / "smart_elevator" / "allocator"
)


def _ariel_config():
    return parse_simulation_config(json.loads(EXAMPLE_CONFIG_PATH.read_text(encoding="utf-8")))


@pytest.mark.parametrize(
    "algo_cls",
    [FCFSAllocator, SCANAllocator, SmartDestinationDispatchAllocator],
)
def test_rule8_none_sensors_bursts_and_all_full_fallback(algo_cls) -> None:
    """All allocators enforce Rule 8, handle None sensors, update bursts, and survive full cars."""
    cfg = _ariel_config()
    alloc = algo_cls()

    # Uninitialized calls must fail fast
    with pytest.raises(AllocationError):
        alloc.allocate(Request(request_id="R0", time_s=0.0, src=0, dst=5))

    alloc.init(cfg)

    # Omitted optional telemetry (persons=None, load_kg=None)
    alloc.update_state(
        ElevatorState(elevator_id="E1", time_s=1.0, floor=2, queue=[5])
    )
    alloc.update_state(
        ElevatorState(elevator_id="E2", time_s=1.0, floor=10, queue=[])
    )

    # Request (2 -> 5) can ONLY be served by E1 (E2 skips 2 and 5)
    req_local = Request(request_id="R1", time_s=1.5, src=2, dst=5)
    resp_local = alloc.allocate(req_local)
    validate_response_for_request(resp_local, req_local, cfg.building)
    assert resp_local.elevator_id == "E1"

    # Rapid burst without update_state still produces valid Rule 8 responses
    for i in range(2, 8):
        r = Request(request_id=f"R{i}", time_s=2.0, src=0, dst=10 + (i % 5))
        resp = alloc.allocate(r)
        validate_response_for_request(resp, r, cfg.building)

    # All eligible cars full -> still returns valid eligible Response
    alloc.update_state(
        ElevatorState(elevator_id="E1", time_s=5.0, floor=0, queue=[1], persons=13, load_kg=1000.0)
    )
    alloc.update_state(
        ElevatorState(elevator_id="E2", time_s=5.0, floor=0, queue=[12], persons=20, load_kg=1600.0)
    )
    r_full = Request(request_id="RF", time_s=5.5, src=0, dst=14)
    resp_full = alloc.allocate(r_full)
    validate_response_for_request(resp_full, r_full, cfg.building)

    # Unservable request (even if forced directly) raises AllocationError
    with pytest.raises(AllocationError):
        alloc.allocate(Request(request_id="RBAD", time_s=6.0, src=0, dst=99))


def test_smart_dd_invalid_options_and_determinism() -> None:
    """Invalid SmartDestinationDispatchAllocator options fail fast; runs are deterministic."""
    for kwargs in [
        {"full_capacity_penalty_s": -1.0},
        {"load_pressure_threshold": 1.5},
        {"load_pressure_weight_s": -2.0},
        {"assumed_person_weight_kg": 0.0},
    ]:
        with pytest.raises(ContractValidationError):
            SmartDestinationDispatchAllocator(**kwargs)

    cfg = _ariel_config()
    reqs = generate_requests(cfg, GeneratorOptions(num_requests=40, duration_s=40.0))
    res1 = BuildingSimulator(cfg, SmartDestinationDispatchAllocator()).run(reqs)
    res2 = BuildingSimulator(cfg, SmartDestinationDispatchAllocator()).run(reqs)
    assert res1.events == res2.events
    assert res1.metrics == res2.metrics


def test_smart_dd_beats_fcfs_and_scan_on_ariel_tower() -> None:
    """Smart DD achieves lower average total journey time (DROPOFF - ASSIGN) than baselines."""
    cfg = _ariel_config()
    reqs = generate_requests(cfg, GeneratorOptions(num_requests=50, duration_s=120.0))

    fcfs_res = BuildingSimulator(cfg, FCFSAllocator()).run(reqs)
    scan_res = BuildingSimulator(cfg, SCANAllocator()).run(reqs)
    dd_res = BuildingSimulator(cfg, SmartDestinationDispatchAllocator()).run(reqs)

    assert dd_res.metrics.completed_count == len(reqs)
    assert dd_res.metrics.total_time_s.avg < fcfs_res.metrics.total_time_s.avg
    assert dd_res.metrics.total_time_s.avg < scan_res.metrics.total_time_s.avg

    # Also verify on a 3-elevator office building where all 3 cars compete for every trip
    office_raw = json.loads(EXAMPLE_CONFIG_PATH.read_text(encoding="utf-8"))
    base_e = office_raw["building"]["elevators"][0]
    office_raw["building"]["elevators"] = [
        {**base_e, "id": "E1", "initial_floor": 0},
        {**base_e, "id": "E2", "initial_floor": 7},
        {**base_e, "id": "E3", "initial_floor": 15},
    ]
    office_cfg = parse_simulation_config(office_raw)
    office_reqs = generate_requests(office_cfg, GeneratorOptions(num_requests=60, duration_s=60.0))

    o_fcfs = BuildingSimulator(office_cfg, FCFSAllocator()).run(office_reqs)
    o_scan = BuildingSimulator(office_cfg, SCANAllocator()).run(office_reqs)
    o_dd = BuildingSimulator(office_cfg, SmartDestinationDispatchAllocator()).run(office_reqs)

    assert o_dd.metrics.completed_count == len(office_reqs)
    assert o_dd.metrics.total_time_s.avg < o_fcfs.metrics.total_time_s.avg
    assert o_dd.metrics.total_time_s.avg < o_scan.metrics.total_time_s.avg


def test_core_allocators_have_zero_simulator_http_gui_imports() -> None:
    """base.py and algorithms/*.py must import zero simulator, HTTP, or GUI modules."""
    forbidden_prefixes = (
        "smart_elevator.simulator",
        "smart_elevator.api",
        "smart_elevator.gui",
        "fastapi",
        "starlette",
        "uvicorn",
        "httpx",
        "http.server",
        "tkinter",
    )
    core_files = [
        ALLOCATOR_SRC_DIR / "base.py",
        *(sorted((ALLOCATOR_SRC_DIR / "algorithms").glob("*.py"))),
    ]
    for path in core_files:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                names = [node.module]
            else:
                continue
            for name in names:
                assert not name.startswith(forbidden_prefixes), (
                    f"{path.name} must not import {name}"
                )
