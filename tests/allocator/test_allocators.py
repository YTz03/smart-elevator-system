"""Unit and simulator-backed tests for FCFS, SCAN, and Smart DD allocators."""

from __future__ import annotations

import ast
import json
import re
from pathlib import Path
from statistics import mean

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


def _ariel_config(seed: int = 42):
    raw = json.loads(EXAMPLE_CONFIG_PATH.read_text(encoding="utf-8"))
    raw["seed"] = seed
    return parse_simulation_config(raw)


def _office_config(num_cars: int = 3, seed: int = 42, max_floor: int = 20):
    raw = json.loads(EXAMPLE_CONFIG_PATH.read_text(encoding="utf-8"))
    raw["seed"] = seed
    raw["building"]["floors"] = {"min": 0, "max": max_floor}
    base_e = raw["building"]["elevators"][0]
    base_e["floors"] = {"min": 0, "max": max_floor}
    raw["building"]["elevators"] = [
        {
            **base_e,
            "id": f"E{i + 1}",
            "initial_floor": int(i * max_floor / max(1, num_cars - 1)) if num_cars > 1 else 0,
        }
        for i in range(num_cars)
    ]
    return parse_simulation_config(raw)


def _hetero_config(seed: int = 42):
    raw = json.loads(EXAMPLE_CONFIG_PATH.read_text(encoding="utf-8"))
    raw["seed"] = seed
    e1, e2 = raw["building"]["elevators"]
    raw["building"]["elevators"] = [
        {**e1, "id": "E1", "initial_floor": 0},
        {**e1, "id": "E2", "initial_floor": 5},
        {**e2, "id": "E3", "initial_floor": 0},
        {**e2, "id": "E4", "initial_floor": 15},
    ]
    return parse_simulation_config(raw)


def _true_e2e_avg_total_s(events) -> float:
    """Compute true end-to-end average journey time from initial ASSIGN to final DROPOFF."""
    first_assign: dict[str, float] = {}
    final_dropoff: dict[str, float] = {}
    for ev in events:
        base_id = re.sub(r"_retry\d+$", "", ev.request_id)
        if ev.event == "ASSIGN":
            if base_id not in first_assign or ev.time_s < first_assign[base_id]:
                first_assign[base_id] = ev.time_s
        elif ev.event == "DROPOFF":
            final_dropoff[base_id] = ev.time_s
    return mean(final_dropoff[k] - first_assign[k] for k in final_dropoff)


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
        {"marginal_delay_weight": -0.1},
        {"makespan_weight": -0.1},
        {"up_peak_sector_penalty_s": -1.0},
        {"down_peak_sector_penalty_s": -1.0},
        {"zone_scarcity_weight_s": -1.0},
        {"weight_safety_factor": 0.0},
    ]:
        with pytest.raises(ContractValidationError):
            SmartDestinationDispatchAllocator(**kwargs)

    cfg = _ariel_config()
    reqs = generate_requests(cfg, GeneratorOptions(num_requests=40, duration_s=40.0))
    res1 = BuildingSimulator(cfg, SmartDestinationDispatchAllocator()).run(reqs)
    res2 = BuildingSimulator(cfg, SmartDestinationDispatchAllocator()).run(reqs)
    assert res1.events == res2.events
    assert res1.metrics == res2.metrics


def test_smart_dd_accurate_trajectory_model_and_idle_split() -> None:
    """Trajectory simulator matches actual dropoff time and splits same-floor distinct trips."""
    cfg = _office_config(num_cars=2)
    cfg.building.elevators[1].initial_floor = 0

    # 1. Single passenger 0 -> 10 on idle car: predicted dropoff must match simulator within 1.0 s
    alloc = SmartDestinationDispatchAllocator()
    alloc.init(cfg)
    elev = cfg.building.elevators[0]
    st = ElevatorState(elevator_id=elev.id, time_s=0.0, floor=0, queue=[], persons=0, load_kg=0.0)
    _, pred_dropoff, _, ovf, _, _ = alloc._simulate_trajectory(
        elev, st, onboard_dsts=[], waiting=[], new_req=(0, 10)
    )
    assert ovf == 0
    sim_single = BuildingSimulator(cfg, SmartDestinationDispatchAllocator()).run(
        [Request(request_id="SINGLE", time_s=0.0, src=0, dst=10)]
    )
    actual_dropoff = next(e.time_s for e in sim_single.events if e.event == "DROPOFF")
    assert abs(pred_dropoff - actual_dropoff) < 1.0

    # 2. Two passengers at floor 0 going to different floors (1 and 2) with 2 idle cars at 0
    reqs_split = [
        Request(request_id="R1", time_s=0.0, src=0, dst=1),
        Request(request_id="R2", time_s=0.1, src=0, dst=2),
    ]
    sim_split = BuildingSimulator(cfg, SmartDestinationDispatchAllocator()).run(reqs_split)
    assigned_cars = {e.request_id: e.elevator_id for e in sim_split.events if e.event == "ASSIGN"}
    assert assigned_cars["R1"] != assigned_cars["R2"]


def test_smart_dd_burst_capacity_awareness_prevents_herding() -> None:
    """Smart DD balances lobby bursts across cars (even when optional sensors are omitted)."""
    cfg = _office_config(num_cars=2)
    cfg.building.elevators[1].initial_floor = 0

    # 1. 30 passengers 0 -> 10 in 1.5 s across two 13-person cars
    burst = [
        Request(request_id=f"B{i:02d}", time_s=round(0.05 * i, 3), src=0, dst=10)
        for i in range(30)
    ]
    res = BuildingSimulator(cfg, SmartDestinationDispatchAllocator()).run(burst)
    init_e1 = sum(
        1
        for e in res.events
        if e.event == "ASSIGN" and "_retry" not in e.request_id and e.elevator_id == "E1"
    )
    init_e2 = sum(
        1
        for e in res.events
        if e.event == "ASSIGN" and "_retry" not in e.request_id and e.elevator_id == "E2"
    )
    assert init_e1 <= 17 and init_e2 <= 17
    assert res.re_request_count <= 6

    # 2. Repeated update_state with persons=None, load_kg=None still tracks waiting capacity
    alloc = SmartDestinationDispatchAllocator()
    alloc.init(cfg)
    assigned: list[str] = []
    for i in range(15):
        alloc.update_state(ElevatorState(elevator_id="E1", time_s=float(i) * 0.05, floor=0, queue=[0, 10] if "E1" in assigned else []))
        alloc.update_state(ElevatorState(elevator_id="E2", time_s=float(i) * 0.05, floor=0, queue=[0, 10] if "E2" in assigned else []))
        resp = alloc.allocate(Request(request_id=f"N{i}", time_s=float(i) * 0.05, src=0, dst=10))
        assigned.append(resp.elevator_id)
    assert "E1" in assigned and "E2" in assigned


def test_smart_dd_beats_baselines_across_traffic_regimes() -> None:
    """Smart DD outperforms FCFS and SCAN across unseen seeds and diverse traffic regimes."""
    held_out_seeds = [11, 12, 13]
    regimes = [
        (
            "3C Up-Peak",
            lambda s: _office_config(3, s),
            GeneratorOptions(num_requests=100, duration_s=60.0, lobby_ratio=0.95, lobby_depart_ratio=0.95),
        ),
        (
            "3C Down-Peak",
            lambda s: _office_config(3, s),
            GeneratorOptions(num_requests=100, duration_s=60.0, lobby_ratio=0.95, lobby_depart_ratio=0.05),
        ),
        (
            "3C Interfloor",
            lambda s: _office_config(3, s),
            GeneratorOptions(num_requests=100, duration_s=60.0, lobby_ratio=0.0),
        ),
        (
            "4C Up-Peak Burst",
            lambda s: _office_config(4, s),
            GeneratorOptions(num_requests=120, duration_s=30.0, lobby_ratio=0.95, lobby_depart_ratio=0.95),
        ),
        (
            "4C Hetero Up-Peak",
            _hetero_config,
            GeneratorOptions(num_requests=120, duration_s=40.0, lobby_ratio=0.95, lobby_depart_ratio=0.95),
        ),
    ]

    for name, cfg_fn, opts in regimes:
        fcfs_t, scan_t, dd_t, dd_ret = [], [], [], []
        for seed in held_out_seeds:
            cfg = cfg_fn(seed)
            reqs = generate_requests(cfg, opts)
            r_fcfs = BuildingSimulator(cfg, FCFSAllocator()).run(reqs)
            r_scan = BuildingSimulator(cfg, SCANAllocator()).run(reqs)
            r_dd = BuildingSimulator(cfg, SmartDestinationDispatchAllocator()).run(reqs)
            assert r_dd.metrics.completed_count == len(reqs)
            fcfs_t.append(_true_e2e_avg_total_s(r_fcfs.events))
            scan_t.append(_true_e2e_avg_total_s(r_scan.events))
            dd_t.append(_true_e2e_avg_total_s(r_dd.events))
            dd_ret.append(r_dd.re_request_count)

        assert mean(dd_t) < mean(fcfs_t), f"{name}: smart_dd {mean(dd_t):.2f} >= fcfs {mean(fcfs_t):.2f}"
        assert mean(dd_t) < mean(scan_t), f"{name}: smart_dd {mean(dd_t):.2f} >= scan {mean(scan_t):.2f}"
        if name == "3C Up-Peak":
            assert mean(dd_ret) < 50
        if name == "4C Up-Peak Burst":
            assert mean(dd_t) <= mean(fcfs_t) * 0.95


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
