"""Unit tests for CONTRACT.md schema, strict models, Rules 1-8, and fail-fast errors."""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path
from typing import Any

import pytest

from smart_elevator.contract import (
    ContractValidationError,
    FloorRange,
    OutputCsvRow,
    Request,
    Response,
    expand_floors,
    parse_elevator_state,
    parse_output_csv_row,
    parse_request,
    parse_response,
    parse_simulation_config,
)

EXAMPLE_CONFIG_PATH = Path(__file__).resolve().parents[2] / "data" / "example.config.json"


def _load_example_dict() -> dict[str, Any]:
    return json.loads(EXAMPLE_CONFIG_PATH.read_text(encoding="utf-8"))


def test_parse_example_config_valid() -> None:
    """Reference Ariel Tower config from CONTRACT.md parses with exact floor sets."""
    raw = EXAMPLE_CONFIG_PATH.read_text(encoding="utf-8")
    cfg = parse_simulation_config(raw)

    assert cfg.seed == 42
    assert cfg.building.name == "Ariel Tower"
    assert cfg.building.all_floors() == frozenset(range(-2, 21))

    e1 = cfg.building.get_elevator("E1")
    e2 = cfg.building.get_elevator("E2")
    assert e1 is not None and e2 is not None
    assert e1.served_floors() == frozenset(range(-2, 21))
    assert e2.served_floors() == frozenset([0, *range(10, 21)])
    assert cfg.building.eligible_elevators(0, 15) == [e1, e2]
    assert cfg.building.eligible_elevators(-1, 5) == [e1]


def test_reject_additional_properties_at_every_level() -> None:
    """Unknown keys must be rejected everywhere (additionalProperties: false)."""
    base = _load_example_dict()

    for mutator in [
        lambda d: d.update({"extra_root": 1}),
        lambda d: d["building"].update({"extra_building": "x"}),
        lambda d: d["building"]["metadata"].update({"extra_meta": True}),
        lambda d: d["building"]["elevators"][0].update({"extra_elev": 2}),
        lambda d: d["building"]["elevators"][0]["boarding_time_s"].update({"extra_bt": 0}),
    ]:
        data = copy.deepcopy(base)
        mutator(data)
        with pytest.raises(ContractValidationError):
            parse_simulation_config(data)


def test_reject_booleans_and_non_finite_numbers() -> None:
    """Booleans in numeric/integer fields and NaN/Inf must be rejected."""
    data = _load_example_dict()
    data["seed"] = True
    with pytest.raises(ContractValidationError):
        parse_simulation_config(data)

    with pytest.raises(ContractValidationError):
        parse_request({"request_id": "R1", "time_s": False, "src": 0, "dst": 5})

    with pytest.raises(ContractValidationError):
        parse_request({"request_id": "R1", "time_s": float("nan"), "src": 0, "dst": 5})

    with pytest.raises(ContractValidationError):
        parse_request({"request_id": "R1", "time_s": float("inf"), "src": 0, "dst": 5})


def test_rule1_duplicate_elevator_ids() -> None:
    """Rule 1: Duplicate elevator.id values must be rejected."""
    data = _load_example_dict()
    data["building"]["elevators"][1]["id"] = "E1"
    with pytest.raises(ContractValidationError, match="Duplicate elevator id"):
        parse_simulation_config(data)


def test_rule2_elevator_floors_subset_of_building() -> None:
    """Rule 2: Elevator floors outside building.floors must be rejected."""
    data = _load_example_dict()
    data["building"]["elevators"][1]["floors"] = [0, 10, 99]
    with pytest.raises(ContractValidationError, match="outside building"):
        parse_simulation_config(data)


def test_rule3_initial_floor_in_elevator_floors() -> None:
    """Rule 3: initial_floor outside elevator's served floors must be rejected."""
    data = _load_example_dict()
    data["building"]["elevators"][1]["initial_floor"] = 5
    with pytest.raises(ContractValidationError, match="initial_floor"):
        parse_simulation_config(data)


def test_rule4_floor_range_max_ge_min_and_single_floor() -> None:
    """Rule 4: FloorRange max < min fails; min == max and negative basements succeed."""
    assert expand_floors(FloorRange(min=-2, max=-2)) == frozenset({-2})
    assert expand_floors([-1, 0, 3]) == frozenset({-1, 0, 3})

    data = _load_example_dict()
    data["building"]["floors"] = {"min": 10, "max": 2}
    with pytest.raises(ContractValidationError, match="max"):
        parse_simulation_config(data)

    data2 = _load_example_dict()
    data2["building"]["elevators"][1]["floors"] = [0, 10, 10]
    with pytest.raises(ContractValidationError):
        parse_simulation_config(data2)


def test_rule5_boarding_time_min_le_mean() -> None:
    """Rule 5: boarding_time_s.min > mean must be rejected."""
    data = _load_example_dict()
    data["building"]["elevators"][0]["boarding_time_s"] = {"mean": 1.0, "std": 0.2, "min": 1.5}
    with pytest.raises(ContractValidationError, match="min"):
        parse_simulation_config(data)


def test_rule6_request_src_ne_dst_and_reachability() -> None:
    """Rule 6: src == dst fails; disjoint express floor pair fails against building."""
    cfg = parse_simulation_config(_load_example_dict())

    with pytest.raises(ContractValidationError):
        parse_request({"request_id": "R1", "time_s": 0, "src": 3, "dst": 3}, cfg.building)

    # Create a zoned building where E1 serves 0..5 and E2 serves 0, 10..15 (nobody serves 5 -> 12)
    zoned = _load_example_dict()
    zoned["building"]["elevators"][0]["floors"] = {"min": 0, "max": 5}
    zoned["building"]["elevators"][1]["floors"] = [0, 10, 11, 12]
    zoned_cfg = parse_simulation_config(zoned)

    with pytest.raises(ContractValidationError, match="Rule 6"):
        parse_request({"request_id": "R2", "time_s": 1.0, "src": 5, "dst": 12}, zoned_cfg.building)


def test_rule7_lobby_floor_in_building() -> None:
    """Rule 7: lobby_floor outside building.floors must be rejected."""
    data = _load_example_dict()
    data["building"]["metadata"]["lobby_floor"] = 50
    with pytest.raises(ContractValidationError, match="lobby_floor"):
        parse_simulation_config(data)


def test_rule8_response_matches_request_and_eligible_elevator() -> None:
    """Rule 8: Response must match request_id and assign an elevator serving src & dst."""
    cfg = parse_simulation_config(_load_example_dict())
    req = Request(request_id="R1", time_s=1.0, src=0, dst=5)

    # E2 only serves [0, 10..20], not floor 5
    with pytest.raises(ContractValidationError, match="Rule 8"):
        parse_response({"request_id": "R1", "elevator_id": "E2"}, req, cfg.building)

    # Mismatched request_id
    with pytest.raises(ContractValidationError, match="Rule 8"):
        parse_response({"request_id": "R999", "elevator_id": "E1"}, req, cfg.building)

    resp = parse_response({"request_id": "R1", "elevator_id": "E1"}, req, cfg.building)
    assert resp == Response(request_id="R1", elevator_id="E1")


def test_elevator_state_optional_sensors_and_express_bounds() -> None:
    """ElevatorState allows omitted sensors and express transit floor, rejects bad queue."""
    cfg = parse_simulation_config(_load_example_dict())

    # E2 is express [0, 10..20] passing floor 5 in transit
    st = parse_elevator_state(
        {"elevator_id": "E2", "time_s": 4.5, "floor": 5, "queue": [0, 15]},
        building=cfg.building,
    )
    assert st.persons is None and st.load_kg is None

    # Unknown elevator_id rejected
    with pytest.raises(ContractValidationError, match="unknown elevator_id"):
        parse_elevator_state(
            {"elevator_id": "E99", "time_s": 0.0, "floor": 0, "queue": []},
            building=cfg.building,
        )

    # Floor outside building rejected
    with pytest.raises(ContractValidationError, match="building floors"):
        parse_elevator_state(
            {"elevator_id": "E2", "time_s": 1.0, "floor": 99, "queue": []},
            building=cfg.building,
        )

    # Unserved stop in E2's queue rejected
    with pytest.raises(ContractValidationError, match="unserved stops"):
        parse_elevator_state(
            {"elevator_id": "E2", "time_s": 1.0, "floor": 10, "queue": [5]},
            building=cfg.building,
        )


def test_output_csv_row_event_floor_consistency() -> None:
    """OutputCsvRow enforces floor == src for ASSIGN/PICKUP and floor == dst for DROPOFF."""
    row = parse_output_csv_row(
        {
            "request_id": "R1",
            "time_s": 5.1,
            "src": 0,
            "dst": 7,
            "elevator_id": "E1",
            "event": "PICKUP",
            "floor": 0,
        }
    )
    assert isinstance(row, OutputCsvRow)

    with pytest.raises(ContractValidationError):
        parse_output_csv_row(
            {
                "request_id": "R1",
                "time_s": 5.1,
                "src": 0,
                "dst": 7,
                "elevator_id": "E1",
                "event": "DROPOFF",
                "floor": 0,
            }
        )


def test_fail_fast_diagnostics_and_zero_http_gui_dependencies() -> None:
    """Malformed JSON/types fail fast with field info; contract imports zero HTTP/GUI libs."""
    with pytest.raises(ContractValidationError, match="Invalid JSON"):
        parse_simulation_config("{not valid json")

    with pytest.raises(ContractValidationError, match="additional_bad_key"):
        parse_request({"request_id": "R1", "time_s": 0, "src": 0, "dst": 1, "additional_bad_key": 1})

    import ast
    from pathlib import Path

    forbidden = ("fastapi", "starlette", "uvicorn", "httpx", "http.server", "tkinter")
    pkg_dir = Path(__file__).resolve().parents[2] / "src" / "smart_elevator" / "contract"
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
