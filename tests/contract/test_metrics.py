"""Unit tests for shared SimulationMetrics calculation over OutputCsvRow sequences."""

from __future__ import annotations

import pytest

from smart_elevator.contract import (
    ContractValidationError,
    OutputCsvRow,
    compute_metrics,
)


def test_compute_metrics_contract_example_and_unboarded() -> None:
    """Exact wait/ride/total math on CONTRACT.md R1 plus ASSIGN-only unboarded count."""
    rows = [
        OutputCsvRow(
            request_id="R1", time_s=3.10, src=0, dst=7, elevator_id="E1", event="ASSIGN", floor=0
        ),
        OutputCsvRow(
            request_id="R1", time_s=5.10, src=0, dst=7, elevator_id="E1", event="PICKUP", floor=0
        ),
        OutputCsvRow(
            request_id="R1", time_s=22.22, src=0, dst=7, elevator_id="E1", event="DROPOFF", floor=7
        ),
        OutputCsvRow(
            request_id="R2", time_s=4.00, src=0, dst=12, elevator_id="E2", event="ASSIGN", floor=0
        ),
    ]
    metrics = compute_metrics(rows)

    assert metrics.completed_count == 1
    assert metrics.unboarded_count == 1
    assert metrics.wait_time_s.avg == pytest.approx(2.00)
    assert metrics.ride_time_s.avg == pytest.approx(17.12)
    assert metrics.total_time_s.avg == pytest.approx(19.12)
    assert metrics.total_time_s.max == pytest.approx(19.12)


def test_compute_metrics_empty_and_multi_request_aggregates() -> None:
    """Empty input returns zeros; multiple requests compute exact avg and max."""
    empty = compute_metrics([])
    assert empty.completed_count == 0
    assert empty.unboarded_count == 0
    assert empty.total_time_s.avg == 0.0 and empty.total_time_s.max == 0.0

    rows = [
        OutputCsvRow(
            request_id="R1", time_s=0.0, src=0, dst=5, elevator_id="E1", event="ASSIGN", floor=0
        ),
        OutputCsvRow(
            request_id="R1", time_s=2.0, src=0, dst=5, elevator_id="E1", event="PICKUP", floor=0
        ),
        OutputCsvRow(
            request_id="R1", time_s=10.0, src=0, dst=5, elevator_id="E1", event="DROPOFF", floor=5
        ),
        OutputCsvRow(
            request_id="R2", time_s=1.0, src=0, dst=8, elevator_id="E1", event="ASSIGN", floor=0
        ),
        OutputCsvRow(
            request_id="R2", time_s=5.0, src=0, dst=8, elevator_id="E1", event="PICKUP", floor=0
        ),
        OutputCsvRow(
            request_id="R2", time_s=21.0, src=0, dst=8, elevator_id="E1", event="DROPOFF", floor=8
        ),
    ]
    metrics = compute_metrics(rows)
    assert metrics.completed_count == 2
    assert metrics.wait_time_s.avg == pytest.approx(3.0)
    assert metrics.wait_time_s.max == pytest.approx(4.0)
    assert metrics.ride_time_s.avg == pytest.approx(12.0)
    assert metrics.ride_time_s.max == pytest.approx(16.0)
    assert metrics.total_time_s.avg == pytest.approx(15.0)
    assert metrics.total_time_s.max == pytest.approx(20.0)


def test_compute_metrics_rejects_invalid_sequences_duplicates_and_negative_times() -> None:
    """Malformed event sequences, duplicate events, and backward timestamps fail fast."""
    # PICKUP without ASSIGN
    with pytest.raises(ContractValidationError, match="Invalid event sequence"):
        compute_metrics(
            [
                OutputCsvRow(
                    request_id="R1",
                    time_s=1.0,
                    src=0,
                    dst=5,
                    elevator_id="E1",
                    event="PICKUP",
                    floor=0,
                )
            ]
        )

    # Duplicate event
    with pytest.raises(ContractValidationError, match="Duplicate event"):
        compute_metrics(
            [
                OutputCsvRow(
                    request_id="R1",
                    time_s=1.0,
                    src=0,
                    dst=5,
                    elevator_id="E1",
                    event="ASSIGN",
                    floor=0,
                ),
                OutputCsvRow(
                    request_id="R1",
                    time_s=2.0,
                    src=0,
                    dst=5,
                    elevator_id="E1",
                    event="ASSIGN",
                    floor=0,
                ),
            ]
        )

    # Non-chronological timestamps (PICKUP < ASSIGN)
    with pytest.raises(ContractValidationError, match="Non-chronological"):
        compute_metrics(
            [
                OutputCsvRow(
                    request_id="R1",
                    time_s=5.0,
                    src=0,
                    dst=5,
                    elevator_id="E1",
                    event="ASSIGN",
                    floor=0,
                ),
                OutputCsvRow(
                    request_id="R1",
                    time_s=2.0,
                    src=0,
                    dst=5,
                    elevator_id="E1",
                    event="PICKUP",
                    floor=0,
                ),
                OutputCsvRow(
                    request_id="R1",
                    time_s=10.0,
                    src=0,
                    dst=5,
                    elevator_id="E1",
                    event="DROPOFF",
                    floor=5,
                ),
            ]
        )
