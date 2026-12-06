"""Shared simulation metrics calculation over OutputCsvRow sequences."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from smart_elevator.contract.exceptions import ContractValidationError
from smart_elevator.contract.models import OutputCsvRow


@dataclass(frozen=True)
class RequestMetrics:
    """Timing breakdown for a single completed passenger request."""

    request_id: str
    elevator_id: str
    assign_time_s: float
    pickup_time_s: float
    dropoff_time_s: float
    wait_time_s: float
    ride_time_s: float
    total_time_s: float


@dataclass(frozen=True)
class MetricStats:
    """Aggregate average and maximum statistics for a timing metric."""

    avg: float
    max: float


@dataclass(frozen=True)
class SimulationMetrics:
    """Aggregate metrics across all completed and unboarded requests in output.csv."""

    completed_count: int
    unboarded_count: int
    wait_time_s: MetricStats
    ride_time_s: MetricStats
    total_time_s: MetricStats
    per_request: list[RequestMetrics]


def _summarize(values: list[float]) -> MetricStats:
    if not values:
        return MetricStats(avg=0.0, max=0.0)
    return MetricStats(avg=sum(values) / len(values), max=max(values))


def compute_metrics(rows: Sequence[OutputCsvRow]) -> SimulationMetrics:
    """Compute wait, ride, and total journey metrics from `output.csv` rows.

    - Completed requests (`ASSIGN`, `PICKUP`, `DROPOFF`) contribute to timing stats.
    - `ASSIGN`-only requests (full-elevator re-requests) increment `unboarded_count`.
    - Duplicate events, inconsistent `(src, dst, elevator_id)`, negative durations, or
      invalid partial sequences raise `ContractValidationError`.
    """
    grouped: dict[str, dict[str, OutputCsvRow]] = {}
    for row in rows:
        events = grouped.setdefault(row.request_id, {})
        if row.event in events:
            raise ContractValidationError(
                f"Duplicate event '{row.event}' for request_id '{row.request_id}'"
            )
        events[row.event] = row

    per_request: list[RequestMetrics] = []
    unboarded_count = 0

    for req_id, events in grouped.items():
        event_keys = set(events.keys())

        if event_keys == {"ASSIGN"}:
            unboarded_count += 1
            continue

        if event_keys != {"ASSIGN", "PICKUP", "DROPOFF"}:
            raise ContractValidationError(
                f"Invalid event sequence for request_id '{req_id}': {sorted(event_keys)}"
            )

        assign_row = events["ASSIGN"]
        pickup_row = events["PICKUP"]
        dropoff_row = events["DROPOFF"]

        tuples = {
            (r.src, r.dst, r.elevator_id)
            for r in (assign_row, pickup_row, dropoff_row)
        }
        if len(tuples) != 1:
            raise ContractValidationError(
                f"Inconsistent (src, dst, elevator_id) across events for '{req_id}'"
            )

        assign_t = float(assign_row.time_s)
        pickup_t = float(pickup_row.time_s)
        dropoff_t = float(dropoff_row.time_s)

        wait_t = pickup_t - assign_t
        ride_t = dropoff_t - pickup_t
        total_t = dropoff_t - assign_t

        if wait_t < 0 or ride_t < 0 or total_t < 0:
            raise ContractValidationError(
                f"Non-chronological timestamps for request_id '{req_id}': "
                f"ASSIGN={assign_t}, PICKUP={pickup_t}, DROPOFF={dropoff_t}"
            )

        per_request.append(
            RequestMetrics(
                request_id=req_id,
                elevator_id=assign_row.elevator_id,
                assign_time_s=assign_t,
                pickup_time_s=pickup_t,
                dropoff_time_s=dropoff_t,
                wait_time_s=wait_t,
                ride_time_s=ride_t,
                total_time_s=total_t,
            )
        )

    return SimulationMetrics(
        completed_count=len(per_request),
        unboarded_count=unboarded_count,
        wait_time_s=_summarize([m.wait_time_s for m in per_request]),
        ride_time_s=_summarize([m.ride_time_s for m in per_request]),
        total_time_s=_summarize([m.total_time_s for m in per_request]),
        per_request=per_request,
    )
