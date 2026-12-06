# Research & Technical Decisions: Shared Contract & Validation (`001-contract`)

**Date**: 2026-12-06  
**Feature**: `001-contract`  
**Spec**: [`spec.md`](spec.md)

---

## Decision 1: Dual Validation (`jsonschema` Draft 2020-12 + Pydantic v2)

- **Decision**: Validate raw JSON payloads first against the verbatim `elevator-contract.schema.json` using `jsonschema.Draft202012Validator`, and then parse into strict Pydantic v2 models (`ConfigDict(extra="forbid")`) that enforce domain invariants and all 8 semantic validation rules from `CONTRACT.md` Section 13.
- **Rationale**:
  - `CONTRACT.md` provides an exact Draft 2020-12 JSON Schema with `$defs` (`SimulationConfig`, `Building`, `BuildingMetadata`, `Elevator`, `Floors`, `ElevatorState`, `Request`, `Response`, `RequestsCsvRow`, `OutputCsvRow`) and `additionalProperties: false` everywhere. Running `Draft202012Validator` guarantees 100% wire-level parity with classmates' tools.
  - Sub-definitions (`Request`, `Response`, `ElevatorState`, `OutputCsvRow`) can be validated directly by constructing a wrapper schema `{"$schema": ..., "$ref": f"#/$defs/{def_name}", "$defs": root_schema["$defs"]}` and caching validators per definition name.
  - Pydantic v2 then provides typed Python models, ergonomic helper methods (`served_floors()`, `eligible_elevators()`, etc.), and clean cross-field semantic validation.
- **Alternatives considered**:
  - *Pydantic-only validation*: Faster, but risks subtle schema divergence from Draft 2020-12 `oneOf` / `uniqueItems` / `exclusiveMinimum` rules in `CONTRACT.md`.
  - *`jsonschema`-only with plain `dict`s*: Forces every downstream component to use untyped dictionary lookups and re-implement floor expansion.

---

## Decision 2: Strict Scalar Typing (Rejecting Booleans as Numbers)

- **Decision**: Use Pydantic `StrictInt` for integer fields, `StrictFloat | StrictInt` for floating-point/number fields (plus finiteness checks against `NaN`/`Inf`), and `StrictStr` for string fields. Serialize models with `exclude_none=True` when emitting contract JSON.
- **Rationale**:
  - In Python, `isinstance(True, int)` is `True`, so standard `int`/`float` annotations would silently coerce `true` → `1` and `false` → `0` or `"42"` → `42`. JSON Schema Draft 2020-12 rejects booleans and strings in integer/number fields; `StrictInt` and `StrictFloat | StrictInt` match JSON Schema `"integer"` and `"number"` (allowing `0` as `0` or `0.0` while rejecting `bool` and `str`).
  - `CONTRACT.md` schemas forbid `null` for optional typed fields (`address`, `metadata`, `persons`, `load_kg`). Using `exclude_none=True` on serialization ensures omitted optional fields are absent from JSON rather than emitted as `null`.
- **Alternatives considered**:
  - *Default Pydantic coercion*: Would accept `"10"` or `true` in Python-dict validation paths, violating fail-fast strictness.

---

## Decision 3: Authoritative Schema & Example Asset Placement

- **Decision**: Bundle `elevator-contract.schema.json` directly inside `src/smart_elevator/contract/elevator-contract.schema.json` (loaded relative to the package via `Path(__file__).with_name(...)` / `importlib.resources`) and place the reference `Ariel Tower` configuration at `data/example.config.json`.
- **Rationale**:
  - Keeping the JSON Schema inside the Python package ensures schema validation works regardless of current working directory or editable/wheel installation.
  - Keeping `data/example.config.json` in `data/` provides a ready-to-use CLI, test, and GUI starting configuration without duplicating it in code.
- **Alternatives considered**:
  - *Loading `CONTRACT.md` at runtime and regex-extracting the JSON block*: Fragile and couples runtime code to markdown formatting.

---

## Decision 4: CSV Parsing & Auto-Sort Semantics (`csv_io.py`)

- **Decision**: Implement `read_requests_csv`, `write_requests_csv`, `read_output_csv`, and `write_output_csv` using Python's standard `csv` module with UTF-8 encoding (`newline=""`), comma delimiter, decimal dot, exact header verification, strict scalar parsing, duplicate `request_id` rejection in `requests.csv`, and deterministic ascending `(time_s, request_id)` sorting on both read and write of `requests.csv`.
- **Rationale**:
  - Per Clarification Session 2026-12-06, `requests.csv` auto-sorts unsorted inputs ascending by `(time_s, request_id)` on read and always writes in `(time_s, request_id)` order.
  - Strict integer parsing on `src`, `dst`, and `floor` rejects floats like `"1.5"` or booleans; strict finite float parsing on `time_s` rejects `NaN`/`Inf`; exact row column-count checks reject short or extra-column CSV lines.
  - Optional `building: Building | None = None` parameter on `read_requests_csv` and `write_requests_csv` enables Rule 6 reachability validation when a building context is available.
- **Alternatives considered**:
  - *`pandas` CSV I/O*: Unnecessary heavy dependency and prone to implicit type coercion (`NaN` handling, float-to-int casting).

---

## Decision 5: Shared Metrics Calculation (`metrics.py`)

- **Decision**: Centralize `compute_metrics(rows: Sequence[OutputCsvRow]) -> SimulationMetrics` inside `smart_elevator.contract` to compute per-request and aggregate (`count`, `avg`, `max`) wait time (`PICKUP - ASSIGN`), ride time (`DROPOFF - PICKUP`), and total journey time (`DROPOFF - ASSIGN`) across completed 3-event requests, while counting `ASSIGN`-only requests separately as `unboarded_count`.
- **Rationale**:
  - Per Clarification Session 2026-12-06, Simulator, Allocator benchmarks, and GUI must share one exact definition of metrics and full-elevator re-request accounting.
  - Grouping by `request_id` and validating event sequences (`ASSIGN` only → unboarded; `ASSIGN` + `PICKUP` + `DROPOFF` with non-decreasing timestamps → completed; any duplicate event, `PICKUP` without `ASSIGN`, `DROPOFF` without `PICKUP`, `ASSIGN+PICKUP` without `DROPOFF`, or negative duration → `ContractValidationError`) guarantees corrupted `output.csv` files fail fast.
- **Alternatives considered**:
  - *Computing metrics independently in `simulator/` and `gui/`*: Risks formula drift and inconsistent handling of unboarded re-requests.
