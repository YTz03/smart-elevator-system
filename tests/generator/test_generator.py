"""Unit and integration tests for smart_elevator.generator."""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import pytest

from smart_elevator.contract import (
    ContractValidationError,
    parse_simulation_config,
    read_requests_csv,
    validate_request_for_building,
)
from smart_elevator.generator import (
    GeneratorOptions,
    generate_requests,
    generate_requests_to_csv,
    resolve_request_count,
)

EXAMPLE_CONFIG_PATH = Path(__file__).resolve().parents[2] / "data" / "example.config.json"


def _load_example_dict() -> dict:
    return json.loads(EXAMPLE_CONFIG_PATH.read_text(encoding="utf-8"))


def test_determinism_same_seed_vs_different_seed() -> None:
    """Identical seed produces identical requests; different seed produces different requests."""
    raw = _load_example_dict()
    cfg_a = parse_simulation_config(raw)
    raw_b = copy.deepcopy(raw)
    raw_b["seed"] = 99
    cfg_b = parse_simulation_config(raw_b)

    reqs_1 = generate_requests(cfg_a)
    reqs_2 = generate_requests(cfg_a)
    reqs_b = generate_requests(cfg_b)

    assert reqs_1 == reqs_2
    assert reqs_1 != reqs_b
    assert len(reqs_1) == 100
    assert [r.request_id for r in reqs_1[:3]] == ["R1", "R2", "R3"]
    assert all((reqs_1[i].time_s, reqs_1[i].request_id) <= (reqs_1[i + 1].time_s, reqs_1[i + 1].request_id) for i in range(len(reqs_1) - 1))


def test_count_fallback_and_explicit_override() -> None:
    """Fallback uses min(100, occupants) or 50 when omitted; num_requests overrides."""
    raw = _load_example_dict()
    # occupants = 900 -> 100
    assert resolve_request_count(parse_simulation_config(raw)) == 100

    # occupants = 12 -> 12
    raw_12 = copy.deepcopy(raw)
    raw_12["building"]["metadata"]["occupants"] = 12
    assert resolve_request_count(parse_simulation_config(raw_12)) == 12

    # occupants = 0 -> 0
    raw_0 = copy.deepcopy(raw)
    raw_0["building"]["metadata"]["occupants"] = 0
    cfg_0 = parse_simulation_config(raw_0)
    assert resolve_request_count(cfg_0) == 0
    assert generate_requests(cfg_0) == []

    # omitted metadata -> 50
    raw_no_meta = copy.deepcopy(raw)
    del raw_no_meta["building"]["metadata"]
    cfg_no_meta = parse_simulation_config(raw_no_meta)
    assert resolve_request_count(cfg_no_meta) == 50
    assert len(generate_requests(cfg_no_meta)) == 50

    # explicit num_requests overrides occupants
    cfg_900 = parse_simulation_config(raw)
    assert len(generate_requests(cfg_900, GeneratorOptions(num_requests=0))) == 0
    assert len(generate_requests(cfg_900, GeneratorOptions(num_requests=250))) == 250


def test_rule6_compliance_on_disjoint_zoned_building() -> None:
    """Even with disjoint zoned elevators, 100% of generated requests satisfy Rule 6."""
    raw = _load_example_dict()
    raw["building"]["elevators"][0]["floors"] = {"min": -2, "max": 5}
    raw["building"]["elevators"][1]["floors"] = [0, 10, 11, 12, 13, 14, 15]
    cfg = parse_simulation_config(raw)

    reqs = generate_requests(cfg, GeneratorOptions(num_requests=200, duration_s=120.0))
    assert len(reqs) == 200
    for req in reqs:
        assert req.src != req.dst
        validate_request_for_building(req, cfg.building)


def test_uniform_and_poisson_arrival_modes_and_short_duration() -> None:
    """Uniform and Poisson modes respect bounds, exact count, determinism, and short windows."""
    cfg = parse_simulation_config(_load_example_dict())

    uniform_reqs = generate_requests(
        cfg, GeneratorOptions(num_requests=40, duration_s=60.0, arrival_mode="uniform")
    )
    assert len(uniform_reqs) == 40
    assert all(0.5 <= r.time_s <= 60.0 for r in uniform_reqs)

    poisson_1 = generate_requests(
        cfg, GeneratorOptions(num_requests=40, duration_s=60.0, arrival_mode="poisson")
    )
    poisson_2 = generate_requests(
        cfg, GeneratorOptions(num_requests=40, duration_s=60.0, arrival_mode="poisson")
    )
    assert poisson_1 == poisson_2
    assert len(poisson_1) == 40
    assert all(0.5 <= r.time_s <= 60.0 for r in poisson_1)
    assert poisson_1 != uniform_reqs

    # Short duration_s < 0.5 uses [0.0, duration_s]
    short_reqs = generate_requests(cfg, GeneratorOptions(num_requests=10, duration_s=0.2))
    assert all(0.0 <= r.time_s <= 0.2 for r in short_reqs)


def test_lobby_traffic_presence() -> None:
    """With lobby_floor=0, roughly half of trips involve floor 0."""
    cfg = parse_simulation_config(_load_example_dict())
    reqs = generate_requests(cfg, GeneratorOptions(num_requests=200, duration_s=60.0))
    lobby_trips = sum(1 for r in reqs if r.src == 0 or r.dst == 0)
    assert 70 <= lobby_trips <= 150


def test_single_floor_building_and_invalid_options_fail_fast() -> None:
    """Single-floor building raises on count > 0; invalid options raise ContractValidationError."""
    single_floor_cfg = parse_simulation_config(
        {
            "seed": 1,
            "building": {
                "name": "OneFloor",
                "floors": {"min": 0, "max": 0},
                "elevators": [
                    {
                        "id": "E1",
                        "floors": [0],
                        "initial_floor": 0,
                        "max_weight_kg": 800,
                        "max_persons": 10,
                        "door_open_s": 1.0,
                        "door_close_s": 1.0,
                        "max_speed_floors_per_s": 1.0,
                        "acceleration_floors_per_s2": 0.5,
                        "boarding_time_s": {"mean": 1.0, "std": 0.1, "min": 0.3},
                    }
                ],
            },
        }
    )
    assert generate_requests(single_floor_cfg, GeneratorOptions(num_requests=0)) == []
    with pytest.raises(ContractValidationError, match="at least 2 distinct floors"):
        generate_requests(single_floor_cfg, GeneratorOptions(num_requests=5))

    for kwargs in [
        {"num_requests": -1},
        {"num_requests": True},
        {"duration_s": 0.0},
        {"duration_s": -5.0},
        {"duration_s": float("nan")},
        {"arrival_mode": "gaussian"},
        {"lobby_ratio": 1.5},
    ]:
        with pytest.raises(ContractValidationError):
            GeneratorOptions(**kwargs)


def test_csv_export_round_trip_and_zero_http_gui_dependencies(tmp_path: Path) -> None:
    """generate_requests_to_csv writes valid sorted CSV; generator has zero HTTP/GUI imports."""
    cfg = parse_simulation_config(_load_example_dict())
    out_path = tmp_path / "requests.csv"
    generated = generate_requests_to_csv(
        cfg, out_path, GeneratorOptions(num_requests=25, duration_s=30.0)
    )
    loaded = read_requests_csv(out_path, building=cfg.building)
    assert loaded == generated

    import ast

    forbidden = ("fastapi", "starlette", "uvicorn", "httpx", "http.server", "tkinter")
    pkg_dir = Path(__file__).resolve().parents[2] / "src" / "smart_elevator" / "generator"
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
