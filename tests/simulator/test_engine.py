"""End-to-end tests for BuildingSimulator discrete-event engine."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from smart_elevator.contract import (
    AllocationError,
    ContractValidationError,
    ElevatorState,
    Request,
    Response,
    SimulationConfig,
    parse_simulation_config,
    read_output_csv,
)
from smart_elevator.simulator import (
    BuildingSimulator,
    FirstEligibleStubAllocator,
    SimulatorOptions,
    travel_time_s,
)

EXAMPLE_CONFIG_PATH = Path(__file__).resolve().parents[2] / "data" / "example.config.json"


def _simple_config(
    *,
    max_persons: int = 10,
    max_weight_kg: float = 1000.0,
    num_elevators: int = 1,
    seed: int = 42,
    std: float = 0.0,
) -> SimulationConfig:
    elevs = []
    for idx in range(1, num_elevators + 1):
        elevs.append(
            {
                "id": f"E{idx}",
                "floors": {"min": 0, "max": 10},
                "initial_floor": 0,
                "max_weight_kg": max_weight_kg,
                "max_persons": max_persons,
                "door_open_s": 1.0,
                "door_close_s": 1.0,
                "max_speed_floors_per_s": 2.0,
                "acceleration_floors_per_s2": 1.0,
                "boarding_time_s": {"mean": 1.0, "std": std, "min": 0.5},
            }
        )
    return parse_simulation_config(
        {
            "seed": seed,
            "building": {
                "name": "TestTower",
                "floors": {"min": 0, "max": 10},
                "elevators": elevs,
            },
        }
    )


def test_single_passenger_exact_kinematics_and_door_timestamps() -> None:
    """Verify exact ASSIGN, PICKUP, and DROPOFF timestamps with zero uncontracted noise."""
    cfg = _simple_config()
    req = Request(request_id="R1", time_s=2.0, src=0, dst=10)
    sim = BuildingSimulator(cfg, FirstEligibleStubAllocator())
    res = sim.run([req])

    # Already at floor 0 -> door_open_s=1.0 -> PICKUP at 3.0
    # boarding=1.0, door_close=1.0 -> depart at 5.0
    # travel(10)=7.0 -> arrive 12.0 -> door_open=1.0 -> DROPOFF at 13.0
    assert [(e.event, e.time_s, e.floor) for e in res.events] == [
        ("ASSIGN", 2.0, 0),
        ("PICKUP", 3.0, 0),
        ("DROPOFF", 13.0, 10),
    ]
    assert res.re_request_count == 0
    assert res.metrics.completed_count == 1
    assert res.metrics.wait_time_s.avg == pytest.approx(1.0)
    assert res.metrics.ride_time_s.avg == pytest.approx(10.0)
    assert res.metrics.total_time_s.avg == pytest.approx(11.0)


def test_online_live_elevator_state_reported_during_motion() -> None:
    """Allocator receives live updated ElevatorState (floor, queue, persons, load_kg) online."""
    observed: list[tuple[str, list[ElevatorState]]] = []

    class RecordingAllocator(FirstEligibleStubAllocator):
        def allocate(self, request: Request) -> Response:
            observed.append((request.request_id, list(self.states.values())))
            return super().allocate(request)

    cfg = _simple_config()
    reqs = [
        Request(request_id="R1", time_s=0.0, src=0, dst=10),
        Request(request_id="R2", time_s=5.0, src=4, dst=8),
    ]
    BuildingSimulator(cfg, RecordingAllocator()).run(reqs)

    assert len(observed) == 2
    # At t=5.0, R1 already boarded (persons=1, load_kg > 0) and car is moving up past floor 0
    r2_id, r2_states = observed[1]
    assert r2_id == "R2"
    st = r2_states[0]
    assert st.persons == 1
    assert st.load_kg is not None and st.load_kg > 0
    assert st.floor > 0
    assert st.queue == [10]


def test_capacity_max_persons_triggers_retry_and_completes() -> None:
    """Second passenger meeting max_persons=1 issues R2_retry1 and completes on next trip."""
    cfg = _simple_config(max_persons=1)
    reqs = [
        Request(request_id="R1", time_s=0.0, src=0, dst=4),
        Request(request_id="R2", time_s=0.0, src=0, dst=2),
    ]
    res = BuildingSimulator(cfg, FirstEligibleStubAllocator()).run(reqs)

    assert res.re_request_count == 1
    assert res.metrics.completed_count == 2
    assert res.metrics.unboarded_count == 1
    ids = {e.request_id for e in res.events}
    assert ids == {"R1", "R2", "R2_retry1"}

    r2_events = [e for e in res.events if e.request_id == "R2"]
    assert len(r2_events) == 1 and r2_events[0].event == "ASSIGN"


def test_capacity_max_weight_triggers_retry_and_empty_car_heavy_guard() -> None:
    """max_weight_kg triggers retry when second person exceeds limit; single heavy person still boards."""
    cfg = _simple_config(max_persons=5, max_weight_kg=100.0)
    opts = SimulatorOptions(avg_person_weight_kg=80.0, weight_spread_ratio=0.0)
    reqs = [
        Request(request_id="R1", time_s=0.0, src=0, dst=3),
        Request(request_id="R2", time_s=0.0, src=0, dst=5),
    ]
    res = BuildingSimulator(cfg, FirstEligibleStubAllocator(), opts).run(reqs)
    assert res.re_request_count == 1
    assert res.metrics.unboarded_count == 1
    assert res.metrics.completed_count == 2

    # Single passenger heavier than max_weight_kg=100 still boards an empty car
    heavy_opts = SimulatorOptions(avg_person_weight_kg=150.0, weight_spread_ratio=0.0)
    heavy_res = BuildingSimulator(
        cfg,
        FirstEligibleStubAllocator(),
        heavy_opts,
    ).run([Request(request_id="R1", time_s=0.0, src=0, dst=3)])
    assert heavy_res.metrics.completed_count == 1
    assert heavy_res.re_request_count == 0


def test_retry_safety_cap_raises_allocation_error() -> None:
    """Exceeding max_re_requests_per_passenger raises AllocationError cleanly."""
    cfg = _simple_config(max_persons=1)
    opts = SimulatorOptions(max_re_requests_per_passenger=0)
    reqs = [
        Request(request_id="R1", time_s=0.0, src=0, dst=4),
        Request(request_id="R2", time_s=0.0, src=0, dst=2),
    ]
    with pytest.raises(AllocationError, match="max_re_requests_per_passenger"):
        BuildingSimulator(cfg, FirstEligibleStubAllocator(), opts).run(reqs)


def test_arrivals_while_doors_opening_and_closing_at_src() -> None:
    """Passengers arriving while doors are opening or closing at src board without getting lost."""
    cfg = _simple_config()
    # R1 arrives at 0.0, R2 at 0.5 (during DOORS_OPENING [0..1]) -> both board at 1.0 (service=2.0)
    # Doors finish closing at 1.0 + 2.0 + 1.0 = 4.0; R3 (arrived at 1.5) re-opens at 4.0 -> boards at 5.0
    reqs = [
        Request(request_id="R1", time_s=0.0, src=0, dst=5),
        Request(request_id="R2", time_s=0.5, src=0, dst=5),
        Request(request_id="R3", time_s=1.5, src=0, dst=5),
    ]
    res = BuildingSimulator(cfg, FirstEligibleStubAllocator()).run(reqs)
    assert res.metrics.completed_count == 3
    pickups = {e.request_id: e.time_s for e in res.events if e.event == "PICKUP"}
    assert pickups == {"R1": 1.0, "R2": 1.0, "R3": 5.0}


def test_empty_requests_determinism_express_and_csv_roundtrip(tmp_path: Path) -> None:
    """Empty run, Ariel Tower express run, determinism, and output.csv round-trip."""
    ariel = parse_simulation_config(json.loads(EXAMPLE_CONFIG_PATH.read_text(encoding="utf-8")))

    empty_res = BuildingSimulator(ariel, FirstEligibleStubAllocator()).run([])
    assert empty_res.events == []
    assert empty_res.metrics.completed_count == 0

    reqs = [
        Request(request_id="R1", time_s=0.5, src=0, dst=15),
        Request(request_id="R2", time_s=2.0, src=-2, dst=5),
        Request(request_id="R3", time_s=3.5, src=12, dst=0),
    ]
    out_csv = tmp_path / "output.csv"
    res1 = BuildingSimulator(ariel, FirstEligibleStubAllocator()).run_to_csv(reqs, out_csv)
    res2 = BuildingSimulator(ariel, FirstEligibleStubAllocator()).run(reqs)

    assert res1.events == res2.events
    assert res1.metrics == res2.metrics
    assert read_output_csv(out_csv) == res1.events
    assert res1.metrics.completed_count == 3


def test_rule6_and_rule8_failures_and_zero_http_gui_deps() -> None:
    """Invalid Rule 6 inputs and Rule 8 bad allocator responses fail fast; zero HTTP/GUI imports."""
    ariel = parse_simulation_config(json.loads(EXAMPLE_CONFIG_PATH.read_text(encoding="utf-8")))

    class BadAllocator(FirstEligibleStubAllocator):
        def allocate(self, request: Request) -> Response:
            # E2 does not serve floor 5
            return Response(request_id=request.request_id, elevator_id="E2")

    with pytest.raises(ContractValidationError, match="Rule 8"):
        BuildingSimulator(ariel, BadAllocator()).run(
            [Request(request_id="R1", time_s=0.0, src=0, dst=5)]
        )

    with pytest.raises(ContractValidationError, match="Rule 6"):
        BuildingSimulator(ariel, FirstEligibleStubAllocator()).run(
            [Request(request_id="R1", time_s=0.0, src=0, dst=99)]
        )

    # Verify invalid SimulatorOptions fail fast
    with pytest.raises(ContractValidationError):
        SimulatorOptions(avg_person_weight_kg=0)

    import ast
    from pathlib import Path

    # Confirm travel_time_s importable and zero HTTP/GUI dependencies
    assert travel_time_s(0, ariel.building.elevators[0]) == 0.0
    forbidden = ("fastapi", "starlette", "uvicorn", "httpx", "http.server", "tkinter")
    pkg_dir = Path(__file__).resolve().parents[2] / "src" / "smart_elevator" / "simulator"
    for py_file in pkg_dir.rglob("*.py"):
        tree = ast.parse(py_file.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                names = [node.module]
            else:
                continue
            assert all(not n.startswith(forbidden) for n in names)
