"""Config validation, request generation, simulation, and CSV replay routes."""

from __future__ import annotations

import io
from pathlib import Path
from typing import Annotated, Any

from fastapi import APIRouter, Body, Request

from smart_elevator.allocator import DEFAULT_ALGORITHM, list_algorithms
from smart_elevator.api.schemas import (
    ApiError,
    GenerateRequestsPayload,
    GenerateRequestsResponse,
    ReplayPayload,
    ReplayResponse,
    SimulatePayload,
    SimulateResponse,
    SimulationTargetResult,
    UnknownAlgorithmError,
    ValidateConfigResponse,
)
from smart_elevator.contract import (
    ContractValidationError,
    SimulationConfig,
    compute_metrics,
    expand_floors,
    parse_request,
    parse_simulation_config,
    read_output_csv,
    read_requests_csv,
    write_output_csv,
    write_requests_csv,
)
from smart_elevator.contract import (
    Request as ElevatorRequest,
)
from smart_elevator.generator import GeneratorOptions, generate_requests
from smart_elevator.simulator import BuildingSimulator

router = APIRouter(prefix="/api", tags=["simulation"])


def _resolve_simulation_requests(
    payload: SimulatePayload,
    config: SimulationConfig,
) -> tuple[list[ElevatorRequest], str]:
    if payload.requests is not None and payload.requests_csv is not None:
        raise ApiError(
            "REQUEST_VALIDATION_ERROR",
            "Provide either 'requests' or 'requests_csv', not both",
            status_code=422,
        )

    if payload.requests is not None:
        parsed = [
            parse_request(item, building=config.building)
            for item in payload.requests
        ]
        parsed.sort(key=lambda r: (r.time_s, r.request_id))
    elif payload.requests_csv is not None:
        parsed = read_requests_csv(
            io.StringIO(payload.requests_csv),
            building=config.building,
        )
    else:
        gen_opts = (
            payload.generator_options.to_options()
            if payload.generator_options is not None
            else GeneratorOptions()
        )
        parsed = generate_requests(config, gen_opts)

    csv_buf = io.StringIO()
    write_requests_csv(parsed, csv_buf, building=config.building)
    return parsed, csv_buf.getvalue()


@router.post("/validate-config", response_model=ValidateConfigResponse)
def validate_config(payload: Annotated[dict[str, Any], Body()]) -> ValidateConfigResponse:
    """Validate a raw `CONTRACT.md` `SimulationConfig` JSON object."""
    config = parse_simulation_config(payload)
    return ValidateConfigResponse(
        valid=True,
        building_name=config.building.name,
        seed=config.seed,
        elevator_count=len(config.building.elevators),
        floors=sorted(expand_floors(config.building.floors)),
    )


@router.post("/generate-requests", response_model=GenerateRequestsResponse)
def generate_requests_endpoint(
    payload: GenerateRequestsPayload,
) -> GenerateRequestsResponse:
    """Generate a deterministic request stream and inline `requests.csv`."""
    config = parse_simulation_config(payload.config)
    opts = (
        payload.generator_options.to_options()
        if payload.generator_options is not None
        else GeneratorOptions()
    )
    requests = generate_requests(config, opts)
    csv_buf = io.StringIO()
    write_requests_csv(requests, csv_buf, building=config.building)
    return GenerateRequestsResponse(
        count=len(requests),
        requests=requests,
        requests_csv=csv_buf.getvalue(),
    )


@router.post("/simulate", response_model=SimulateResponse)
def simulate_endpoint(payload: SimulatePayload, request: Request) -> SimulateResponse:
    """Run local and/or remote allocators side-by-side and return inline CSVs + metrics."""
    config = parse_simulation_config(payload.config)
    requests, requests_csv = _resolve_simulation_requests(payload, config)

    remote_targets = payload.remote_allocators
    if payload.algorithms is None:
        local_keys = [DEFAULT_ALGORITHM] if not remote_targets else []
    else:
        local_keys = [k.strip().lower() for k in payload.algorithms if k.strip()]

    if not local_keys and not remote_targets:
        raise ApiError(
            "REQUEST_VALIDATION_ERROR",
            "At least one local algorithm or remote allocator target is required",
            status_code=422,
        )

    plugins_dir: Path | None = request.app.state.plugins_dir
    entries_by_key = {e.key: e for e in list_algorithms(plugins_dir=plugins_dir)}
    selected_entries = []
    for key in local_keys:
        entry = entries_by_key.get(key)
        if entry is None:
            available = ", ".join(entries_by_key.keys())
            raise UnknownAlgorithmError(
                f"Unknown algorithm '{key}'. Available algorithms: {available}"
            )
        selected_entries.append(entry)

    sim_opts = (
        payload.simulator_options.to_options()
        if payload.simulator_options is not None
        else None
    )

    results: list[SimulationTargetResult] = []
    for entry in selected_entries:
        sim_res = BuildingSimulator(config, entry.factory(), options=sim_opts).run(requests)
        out_buf = io.StringIO()
        write_output_csv(sim_res.events, out_buf)
        results.append(
            SimulationTargetResult(
                key=entry.key,
                display_name=entry.display_name,
                source="local",
                metrics=sim_res.metrics,
                re_request_count=sim_res.re_request_count,
                events=sim_res.events,
                output_csv=out_buf.getvalue(),
            )
        )

    client_factory = request.app.state.remote_client_factory
    for target in remote_targets:
        with client_factory(
            target.base_url,
            algorithm=target.algorithm,
            timeout_s=target.timeout_s,
        ) as client:
            sim_res = BuildingSimulator(config, client, options=sim_opts).run(requests)
        out_buf = io.StringIO()
        write_output_csv(sim_res.events, out_buf)
        results.append(
            SimulationTargetResult(
                key=f"remote:{target.name}",
                display_name=target.name,
                source="remote",
                metrics=sim_res.metrics,
                re_request_count=sim_res.re_request_count,
                events=sim_res.events,
                output_csv=out_buf.getvalue(),
            )
        )

    return SimulateResponse(
        building_name=config.building.name,
        seed=config.seed,
        request_count=len(requests),
        requests_csv=requests_csv,
        results=results,
    )


@router.post("/replay", response_model=ReplayResponse)
def replay_endpoint(payload: ReplayPayload) -> ReplayResponse:
    """Validate an uploaded `output.csv` against `config` and return metrics + replay events."""
    config = parse_simulation_config(payload.config)
    rows = read_output_csv(io.StringIO(payload.output_csv))

    elev_floors = {
        elev.id: set(expand_floors(elev.floors))
        for elev in config.building.elevators
    }
    for idx, row in enumerate(rows, start=1):
        if row.elevator_id not in elev_floors:
            raise ContractValidationError(
                f"output.csv event {idx} ({row.request_id}): unknown elevator_id '{row.elevator_id}'"
            )
        if row.src == row.dst:
            raise ContractValidationError(
                f"output.csv event {idx} ({row.request_id}): src and dst cannot be equal ({row.src})"
            )
        served = elev_floors[row.elevator_id]
        for label, floor in (("src", row.src), ("dst", row.dst), ("floor", row.floor)):
            if floor not in served:
                raise ContractValidationError(
                    f"output.csv event {idx} ({row.request_id}): {label} floor {floor} "
                    f"is not served by elevator '{row.elevator_id}'"
                )

    metrics = compute_metrics(rows)
    ordered = sorted(rows, key=lambda r: r.time_s)
    return ReplayResponse(
        building_name=config.building.name,
        seed=config.seed,
        event_count=len(ordered),
        metrics=metrics,
        events=ordered,
    )
