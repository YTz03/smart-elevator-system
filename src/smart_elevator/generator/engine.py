"""Deterministic time-based destination-dispatch request auto-generator."""

from __future__ import annotations

import random
from pathlib import Path
from typing import TextIO

from smart_elevator.contract import (
    ContractValidationError,
    Request,
    SimulationConfig,
    validate_request_for_building,
    write_requests_csv,
)
from smart_elevator.generator.options import GeneratorOptions


def resolve_request_count(
    config: SimulationConfig,
    options: GeneratorOptions | None = None,
) -> int:
    """Determine how many requests to generate.

    Uses `options.num_requests` when provided; otherwise falls back to
    `min(options.default_cap, metadata.occupants)` if `occupants` is set,
    or `options.default_fallback_count` when omitted.
    """
    opts = options or GeneratorOptions()
    if opts.num_requests is not None:
        return opts.num_requests
    metadata = config.building.metadata
    if metadata is not None and metadata.occupants is not None:
        return min(opts.default_cap, metadata.occupants)
    return opts.default_fallback_count


def _generate_timestamps(
    rng: random.Random,
    count: int,
    options: GeneratorOptions,
) -> list[float]:
    start_s = 0.5 if options.duration_s >= 0.5 else 0.0
    span_s = options.duration_s - start_s

    if options.arrival_mode == "uniform":
        times = [round(rng.uniform(start_s, options.duration_s), 2) for _ in range(count)]
        times.sort()
        return times

    # Conditioned homogeneous Poisson process: normalized cumulative exponential gaps
    gaps = [rng.expovariate(1.0) for _ in range(count + 1)]
    total = sum(gaps)
    cumulative = 0.0
    times = []
    for gap in gaps[:count]:
        cumulative += gap
        t = start_s + (cumulative / total) * span_s
        times.append(round(t, 2))
    times.sort()
    return times


def _sample_trip_floors(
    rng: random.Random,
    served_floors: list[int],
    lobby_floor: int | None,
    options: GeneratorOptions,
) -> tuple[int, int]:
    if lobby_floor is not None and lobby_floor in served_floors and rng.random() < options.lobby_ratio:
        other_floors = [f for f in served_floors if f != lobby_floor]
        other = rng.choice(other_floors)
        if rng.random() < options.lobby_depart_ratio:
            return lobby_floor, other
        return other, lobby_floor
    src, dst = rng.sample(served_floors, 2)
    return src, dst


def generate_requests(
    config: SimulationConfig,
    options: GeneratorOptions | None = None,
) -> list[Request]:
    """Generate a deterministic, Rule-6-compliant list of passenger Requests."""
    opts = options or GeneratorOptions()
    count = resolve_request_count(config, opts)
    if count == 0:
        return []

    eligible_elevators = [
        sorted(elev.served_floors())
        for elev in config.building.elevators
        if len(elev.served_floors()) >= 2
    ]
    if not eligible_elevators:
        raise ContractValidationError(
            "Building has no elevator serving at least 2 distinct floors; "
            f"cannot generate {count} requests"
        )

    rng = random.Random(config.seed)
    lobby_floor = (
        config.building.metadata.lobby_floor
        if config.building.metadata is not None
        else None
    )

    timestamps = _generate_timestamps(rng, count, opts)
    requests: list[Request] = []
    for idx, time_s in enumerate(timestamps, start=1):
        floors = rng.choice(eligible_elevators)
        src, dst = _sample_trip_floors(rng, floors, lobby_floor, opts)
        req = Request(request_id=f"R{idx}", time_s=time_s, src=src, dst=dst)
        validate_request_for_building(req, config.building)
        requests.append(req)

    requests.sort(key=lambda r: (r.time_s, r.request_id))
    return requests


def generate_requests_to_csv(
    config: SimulationConfig,
    destination: Path | str | TextIO,
    options: GeneratorOptions | None = None,
) -> list[Request]:
    """Generate deterministic requests and write them as UTF-8 `requests.csv`."""
    requests = generate_requests(config, options)
    write_requests_csv(requests, destination, building=config.building)
    return requests
