# Public API Contract: `smart_elevator.contract` (`001-contract`)

**Date**: 2026-12-06  
**Feature**: `001-contract`

All public symbols are re-exported from `smart_elevator.contract.__init__`.

---

## 1. Schema & JSON Validation (`validator.py`)

| Function | Signature | Behavior & Errors |
| :--- | :--- | :--- |
| `load_contract_schema` | `() -> dict[str, Any]` | Loads `elevator-contract.schema.json` (Draft 2020-12). |
| `validate_against_schema` | `(data: dict[str, Any], def_name: str | None = None) -> None` | Validates `data` against root `SimulationConfig` (`def_name=None`) or `#/$defs/{def_name}`. Raises `ContractValidationError` with field path on failure. |
| `parse_simulation_config` | `(raw: str | dict[str, Any]) -> SimulationConfig` | Decodes JSON if `str`, runs schema validation + Rules 1, 2, 3, 4, 5, 7. Raises `ContractValidationError` on any violation. |
| `parse_request` | `(raw: str | dict[str, Any], building: Building | None = None) -> Request` | Validates `Request` schema + Rule 6 (`src != dst`; if `building` given, reachability). |
| `parse_response` | `(raw: str | dict[str, Any], request: Request | None = None, building: Building | None = None) -> Response` | Validates `Response` schema; if `request` and `building` given, enforces Rule 8. |
| `parse_elevator_state` | `(raw: str | dict[str, Any], building: Building | None = None) -> ElevatorState` | Validates `ElevatorState` schema; if `building` given, enforces `validate_elevator_state_for_building`. |
| `parse_output_csv_row` | `(raw: str | dict[str, Any]) -> OutputCsvRow` | Validates `OutputCsvRow` schema + event-floor consistency. |
| `validate_request_for_building` | `(request: Request, building: Building) -> None` | Enforces Rule 6 against `building`. |
| `validate_response_for_request` | `(response: Response, request: Request, building: Building) -> None` | Enforces Rule 8 (`request_id` match, elevator exists, serves both `src` and `dst`). |
| `validate_elevator_state_for_building` | `(state: ElevatorState, building: Building) -> None` | Verifies `elevator_id` exists in `building`, `state.floor in building.all_floors()`, and every stop in `state.queue` is in that elevator's `served_floors()`. |

---

## 2. CSV I/O (`csv_io.py`)

| Function | Signature | Behavior & Errors |
| :--- | :--- | :--- |
| `read_requests_csv` | `(path_or_stream: Path | str | TextIO, building: Building | None = None) -> list[Request]` | Reads UTF-8 CSV with exact header `request_id,time_s,src,dst`. Rejects malformed rows, duplicate `request_id`s, or Rule 6 violations (when `building` is given). Auto-sorts returned list ascending by `(time_s, request_id)`. |
| `write_requests_csv` | `(requests: Sequence[Request], path_or_stream: Path | str | TextIO, building: Building | None = None) -> None` | Validates unique `request_id`s (and Rule 6 if `building` given), sorts ascending by `(time_s, request_id)`, and writes UTF-8 CSV with exact header `request_id,time_s,src,dst`. |
| `read_output_csv` | `(path_or_stream: Path | str | TextIO) -> list[OutputCsvRow]` | Reads UTF-8 CSV with exact header `request_id,time_s,src,dst,elevator_id,event,floor`, validating each row via `OutputCsvRow`. |
| `write_output_csv` | `(rows: Sequence[OutputCsvRow], path_or_stream: Path | str | TextIO) -> None` | Writes UTF-8 CSV with exact header `request_id,time_s,src,dst,elevator_id,event,floor` preserving row order. |

---

## 3. Shared Metrics (`metrics.py`)

| Function | Signature | Behavior & Errors |
| :--- | :--- | :--- |
| `compute_metrics` | `(rows: Sequence[OutputCsvRow]) -> SimulationMetrics` | Groups rows by `request_id`. Completed (`ASSIGN`, `PICKUP`, `DROPOFF`) requests contribute to `wait_time_s`, `ride_time_s`, and `total_time_s` (`avg` and `max`). `ASSIGN`-only requests increment `unboarded_count`. Raises `ContractValidationError` on duplicate events per `request_id`, negative durations, or invalid partial sequences. |
