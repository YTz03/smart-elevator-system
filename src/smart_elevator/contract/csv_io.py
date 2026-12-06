"""UTF-8 CSV readers and writers for requests.csv and output.csv (CONTRACT.md Sections 11-12)."""

from __future__ import annotations

import csv
import math
import re
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path
from typing import TextIO

from pydantic import ValidationError

from smart_elevator.contract.exceptions import ContractValidationError
from smart_elevator.contract.models import Building, OutputCsvRow, Request
from smart_elevator.contract.validator import validate_request_for_building

REQUESTS_CSV_HEADER: tuple[str, ...] = ("request_id", "time_s", "src", "dst")
OUTPUT_CSV_HEADER: tuple[str, ...] = (
    "request_id",
    "time_s",
    "src",
    "dst",
    "elevator_id",
    "event",
    "floor",
)

_INT_RE = re.compile(r"^[+-]?\d+$")


@contextmanager
def _open_text(
    path_or_stream: Path | str | TextIO, mode: str
) -> Iterator[TextIO]:
    if isinstance(path_or_stream, (Path, str)):
        with Path(path_or_stream).open(mode, encoding="utf-8", newline="") as fh:
            yield fh
    else:
        yield path_or_stream


def _parse_strict_int(raw: str, field_name: str, row_num: int) -> int:
    value = raw.strip()
    if not _INT_RE.match(value):
        raise ContractValidationError(
            f"CSV row {row_num}: invalid integer for '{field_name}': {raw!r}"
        )
    return int(value)


def _parse_strict_float(raw: str, field_name: str, row_num: int) -> float:
    value = raw.strip()
    if not value:
        raise ContractValidationError(
            f"CSV row {row_num}: missing number for '{field_name}'"
        )
    try:
        parsed = float(value)
    except ValueError as exc:
        raise ContractValidationError(
            f"CSV row {row_num}: invalid number for '{field_name}': {raw!r}"
        ) from exc
    if not math.isfinite(parsed):
        raise ContractValidationError(
            f"CSV row {row_num}: non-finite number for '{field_name}': {raw!r}"
        )
    return parsed


def _check_header(
    reader: Iterator[list[str]], expected: tuple[str, ...], label: str
) -> None:
    try:
        header = next(reader)
    except StopIteration as exc:
        raise ContractValidationError(f"{label} is empty (missing header row)") from exc
    if tuple(header) != expected:
        raise ContractValidationError(
            f"{label} invalid header: expected {list(expected)}, got {header}"
        )


def read_requests_csv(
    path_or_stream: Path | str | TextIO,
    building: Building | None = None,
) -> list[Request]:
    """Read `requests.csv`, validate all rows, and return auto-sorted by (time_s, request_id)."""
    requests: list[Request] = []
    seen_ids: set[str] = set()

    with _open_text(path_or_stream, "r") as fh:
        reader = csv.reader(fh, delimiter=",")
        _check_header(reader, REQUESTS_CSV_HEADER, "requests.csv")

        for row_num, row in enumerate(reader, start=2):
            if len(row) != len(REQUESTS_CSV_HEADER):
                raise ContractValidationError(
                    f"requests.csv row {row_num}: expected {len(REQUESTS_CSV_HEADER)} "
                    f"columns, got {len(row)}"
                )
            req_id, time_raw, src_raw, dst_raw = row
            if req_id in seen_ids:
                raise ContractValidationError(
                    f"requests.csv row {row_num}: duplicate request_id '{req_id}'"
                )
            seen_ids.add(req_id)

            try:
                req = Request(
                    request_id=req_id,
                    time_s=_parse_strict_float(time_raw, "time_s", row_num),
                    src=_parse_strict_int(src_raw, "src", row_num),
                    dst=_parse_strict_int(dst_raw, "dst", row_num),
                )
            except ValidationError as exc:
                raise ContractValidationError(
                    f"requests.csv row {row_num}: {exc}"
                ) from exc

            if building is not None:
                validate_request_for_building(req, building)

            requests.append(req)

    requests.sort(key=lambda r: (r.time_s, r.request_id))
    return requests


def write_requests_csv(
    requests: Sequence[Request],
    path_or_stream: Path | str | TextIO,
    building: Building | None = None,
) -> None:
    """Validate and write requests to UTF-8 `requests.csv` sorted by (time_s, request_id)."""
    seen_ids: set[str] = set()
    for req in requests:
        if req.request_id in seen_ids:
            raise ContractValidationError(
                f"Duplicate request_id '{req.request_id}' in requests"
            )
        seen_ids.add(req.request_id)
        if building is not None:
            validate_request_for_building(req, building)

    ordered = sorted(requests, key=lambda r: (r.time_s, r.request_id))
    with _open_text(path_or_stream, "w") as fh:
        writer = csv.writer(fh, delimiter=",", lineterminator="\n")
        writer.writerow(REQUESTS_CSV_HEADER)
        for req in ordered:
            writer.writerow([req.request_id, req.time_s, req.src, req.dst])


def read_output_csv(path_or_stream: Path | str | TextIO) -> list[OutputCsvRow]:
    """Read and validate `output.csv` rows."""
    rows: list[OutputCsvRow] = []

    with _open_text(path_or_stream, "r") as fh:
        reader = csv.reader(fh, delimiter=",")
        _check_header(reader, OUTPUT_CSV_HEADER, "output.csv")

        for row_num, row in enumerate(reader, start=2):
            if len(row) != len(OUTPUT_CSV_HEADER):
                raise ContractValidationError(
                    f"output.csv row {row_num}: expected {len(OUTPUT_CSV_HEADER)} "
                    f"columns, got {len(row)}"
                )
            req_id, time_raw, src_raw, dst_raw, elev_id, event, floor_raw = row
            try:
                parsed = OutputCsvRow(
                    request_id=req_id,
                    time_s=_parse_strict_float(time_raw, "time_s", row_num),
                    src=_parse_strict_int(src_raw, "src", row_num),
                    dst=_parse_strict_int(dst_raw, "dst", row_num),
                    elevator_id=elev_id,
                    event=event,  # type: ignore[arg-type]
                    floor=_parse_strict_int(floor_raw, "floor", row_num),
                )
            except ValidationError as exc:
                raise ContractValidationError(
                    f"output.csv row {row_num}: {exc}"
                ) from exc

            rows.append(parsed)

    return rows


def write_output_csv(
    rows: Sequence[OutputCsvRow],
    path_or_stream: Path | str | TextIO,
) -> None:
    """Write `OutputCsvRow` records to UTF-8 `output.csv` preserving order."""
    with _open_text(path_or_stream, "w") as fh:
        writer = csv.writer(fh, delimiter=",", lineterminator="\n")
        writer.writerow(OUTPUT_CSV_HEADER)
        for row in rows:
            writer.writerow(
                [
                    row.request_id,
                    row.time_s,
                    row.src,
                    row.dst,
                    row.elevator_id,
                    row.event,
                    row.floor,
                ]
            )
