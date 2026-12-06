"""JSON Schema and semantic contract validators (CONTRACT.md)."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator
from pydantic import ValidationError

from smart_elevator.contract.exceptions import ContractValidationError
from smart_elevator.contract.models import (
    Building,
    ElevatorState,
    OutputCsvRow,
    Request,
    Response,
    SimulationConfig,
)

_SCHEMA_PATH = Path(__file__).with_name("elevator-contract.schema.json")


@lru_cache(maxsize=1)
def load_contract_schema() -> dict[str, Any]:
    """Load the authoritative Draft 2020-12 contract JSON Schema."""
    with _SCHEMA_PATH.open("r", encoding="utf-8") as fh:
        return json.load(fh)


@lru_cache(maxsize=16)
def _get_validator(def_name: str | None) -> Draft202012Validator:
    root_schema = load_contract_schema()
    if def_name is None:
        return Draft202012Validator(root_schema)
    defs = root_schema.get("$defs", {})
    if def_name not in defs:
        raise ContractValidationError(f"Unknown schema definition '{def_name}'")
    sub_schema = {
        "$schema": root_schema["$schema"],
        "$ref": f"#/$defs/{def_name}",
        "$defs": defs,
    }
    return Draft202012Validator(sub_schema)


def validate_against_schema(data: dict[str, Any], def_name: str | None = None) -> None:
    """Validate `data` against root SimulationConfig or `#/$defs/{def_name}`."""
    if not isinstance(data, dict):
        raise ContractValidationError("Expected a JSON object")
    validator = _get_validator(def_name)
    errors = sorted(validator.iter_errors(data), key=lambda err: list(err.path))
    if errors:
        first = errors[0]
        path = ".".join(str(part) for part in first.absolute_path) or "<root>"
        raise ContractValidationError(
            f"Schema validation failed at '{path}': {first.message}"
        )


def _decode_json(raw: str | dict[str, Any]) -> dict[str, Any]:
    if isinstance(raw, dict):
        return raw
    if not isinstance(raw, str):
        raise ContractValidationError(
            f"Expected JSON string or dict, got {type(raw).__name__}"
        )
    try:
        decoded = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ContractValidationError(f"Invalid JSON: {exc}") from exc
    if not isinstance(decoded, dict):
        raise ContractValidationError("Expected a JSON object")
    return decoded


def parse_simulation_config(raw: str | dict[str, Any]) -> SimulationConfig:
    """Validate JSON Schema + semantic Rules 1-5 & 7 and return SimulationConfig."""
    data = _decode_json(raw)
    validate_against_schema(data, None)
    try:
        return SimulationConfig.model_validate(data)
    except ValidationError as exc:
        raise ContractValidationError(str(exc)) from exc


def parse_request(
    raw: str | dict[str, Any], building: Building | None = None
) -> Request:
    """Validate a Request payload against schema and (optionally) building Rule 6."""
    data = _decode_json(raw)
    validate_against_schema(data, "Request")
    try:
        req = Request.model_validate(data)
    except ValidationError as exc:
        raise ContractValidationError(str(exc)) from exc

    if building is not None:
        validate_request_for_building(req, building)
    return req


def parse_response(
    raw: str | dict[str, Any],
    request: Request | None = None,
    building: Building | None = None,
) -> Response:
    """Validate a Response payload against schema and (optionally) Rule 8."""
    data = _decode_json(raw)
    validate_against_schema(data, "Response")
    try:
        resp = Response.model_validate(data)
    except ValidationError as exc:
        raise ContractValidationError(str(exc)) from exc

    if request is not None and building is not None:
        validate_response_for_request(resp, request, building)
    return resp


def parse_elevator_state(
    raw: str | dict[str, Any], building: Building | None = None
) -> ElevatorState:
    """Validate an ElevatorState payload against schema and (optionally) building bounds."""
    data = _decode_json(raw)
    validate_against_schema(data, "ElevatorState")
    try:
        state = ElevatorState.model_validate(data)
    except ValidationError as exc:
        raise ContractValidationError(str(exc)) from exc

    if building is not None:
        validate_elevator_state_for_building(state, building)
    return state


def parse_output_csv_row(raw: str | dict[str, Any]) -> OutputCsvRow:
    """Validate an OutputCsvRow payload against schema and event-floor rules."""
    data = _decode_json(raw)
    validate_against_schema(data, "OutputCsvRow")
    try:
        return OutputCsvRow.model_validate(data)
    except ValidationError as exc:
        raise ContractValidationError(str(exc)) from exc


def validate_request_for_building(request: Request, building: Building) -> None:
    """Enforce CONTRACT.md Section 13 Rule 6: at least one elevator serves src and dst."""
    if not building.eligible_elevators(request.src, request.dst):
        raise ContractValidationError(
            f"Rule 6 violation: Request '{request.request_id}' ({request.src} -> {request.dst}) "
            "cannot be served by any single elevator in the building"
        )


def validate_response_for_request(
    response: Response, request: Request, building: Building
) -> None:
    """Enforce CONTRACT.md Section 13 Rule 8: response matches request and eligible elevator."""
    if response.request_id != request.request_id:
        raise ContractValidationError(
            f"Rule 8 violation: Response request_id '{response.request_id}' "
            f"does not match Request request_id '{request.request_id}'"
        )
    elevator = building.get_elevator(response.elevator_id)
    if elevator is None:
        raise ContractValidationError(
            f"Rule 8 violation: Response references unknown elevator_id '{response.elevator_id}'"
        )
    if not elevator.serves(request.src, request.dst):
        raise ContractValidationError(
            f"Rule 8 violation: Assigned elevator '{elevator.id}' does not serve both "
            f"src={request.src} and dst={request.dst}"
        )


def validate_elevator_state_for_building(
    state: ElevatorState, building: Building
) -> None:
    """Validate ElevatorState against building: known elevator, building floor, served queue."""
    elevator = building.get_elevator(state.elevator_id)
    if elevator is None:
        raise ContractValidationError(
            f"ElevatorState references unknown elevator_id '{state.elevator_id}'"
        )
    building_floors = building.all_floors()
    if state.floor not in building_floors:
        raise ContractValidationError(
            f"ElevatorState floor ({state.floor}) for '{state.elevator_id}' "
            "is not in building floors"
        )
    served = elevator.served_floors()
    bad_stops = [stop for stop in state.queue if stop not in served]
    if bad_stops:
        raise ContractValidationError(
            f"ElevatorState queue for '{state.elevator_id}' contains unserved stops: {bad_stops}"
        )
