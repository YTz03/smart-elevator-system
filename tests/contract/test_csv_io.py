"""Unit tests for UTF-8 requests.csv and output.csv readers and writers."""

from __future__ import annotations

import io
import json
from pathlib import Path

import pytest

from smart_elevator.contract import (
    ContractValidationError,
    OutputCsvRow,
    Request,
    parse_simulation_config,
    read_output_csv,
    read_requests_csv,
    write_output_csv,
    write_requests_csv,
)

EXAMPLE_CONFIG_PATH = Path(__file__).resolve().parents[2] / "data" / "example.config.json"


def test_requests_csv_round_trip_and_auto_sort(tmp_path: Path) -> None:
    """requests.csv sorts ascending by (time_s, request_id) on both write and read."""
    reqs = [
        Request(request_id="R2", time_s=9.85, src=0, dst=12),
        Request(request_id="R10", time_s=3.10, src=0, dst=7),
        Request(request_id="R1", time_s=3.10, src=-1, dst=5),
    ]
    csv_path = tmp_path / "requests.csv"
    write_requests_csv(reqs, csv_path)

    loaded = read_requests_csv(csv_path)
    assert [r.request_id for r in loaded] == ["R1", "R10", "R2"]
    assert loaded[0].src == -1 and loaded[0].dst == 5

    # Also auto-sorts unsorted CSV input on read
    unsorted_csv = io.StringIO(
        "request_id,time_s,src,dst\n"
        "R3,10.0,1,2\n"
        "R1,2.5,0,4\n"
    )
    sorted_loaded = read_requests_csv(unsorted_csv)
    assert [r.request_id for r in sorted_loaded] == ["R1", "R3"]


def test_empty_header_only_csv_files() -> None:
    """Header-only requests.csv and output.csv return empty lists."""
    assert read_requests_csv(io.StringIO("request_id,time_s,src,dst\n")) == []
    assert read_output_csv(io.StringIO("request_id,time_s,src,dst,elevator_id,event,floor\n")) == []


def test_requests_csv_rejects_bad_headers_duplicates_and_rule6(tmp_path: Path) -> None:
    """Invalid headers, duplicate IDs, non-int floors, and Rule 6 failures raise errors."""
    with pytest.raises(ContractValidationError, match="invalid header"):
        read_requests_csv(io.StringIO("id,time_s,src,dst\nR1,1.0,0,5\n"))

    with pytest.raises(ContractValidationError, match="duplicate request_id"):
        read_requests_csv(
            io.StringIO("request_id,time_s,src,dst\nR1,1.0,0,5\nR1,2.0,1,4\n")
        )

    with pytest.raises(ContractValidationError, match="invalid integer"):
        read_requests_csv(io.StringIO("request_id,time_s,src,dst\nR1,1.0,0.5,5\n"))

    cfg = parse_simulation_config(json.loads(EXAMPLE_CONFIG_PATH.read_text(encoding="utf-8")))
    bad_path = tmp_path / "bad_req.csv"
    bad_path.write_text("request_id,time_s,src,dst\nR1,1.0,0,99\n", encoding="utf-8")
    with pytest.raises(ContractValidationError, match="Rule 6"):
        read_requests_csv(bad_path, building=cfg.building)


def test_output_csv_round_trip_with_assign_only_and_validation(tmp_path: Path) -> None:
    """output.csv preserves completed and ASSIGN-only rows and rejects bad floor/headers."""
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
            request_id="R2", time_s=6.00, src=0, dst=10, elevator_id="E2", event="ASSIGN", floor=0
        ),
    ]
    out_path = tmp_path / "output.csv"
    write_output_csv(rows, out_path)
    loaded = read_output_csv(out_path)
    assert loaded == rows

    with pytest.raises(ContractValidationError):
        read_output_csv(
            io.StringIO(
                "request_id,time_s,src,dst,elevator_id,event,floor\n"
                "R1,5.10,0,7,E1,DROPOFF,0\n"
            )
        )
