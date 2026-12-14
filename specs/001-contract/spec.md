# Feature Specification: Shared Contract & Validation

**Feature Branch**: `001-contract`

**Created**: 2026-12-06

**Status**: Implemented

**Input**: User description: "Shared class JSON/CSV contract models, Draft 2020-12 JSON Schema, CSV I/O for requests.csv and output.csv, and all 8 semantic validation rules per CONTRACT.md"

## Clarifications

### Session 2026-12-06

- Q: How should the contract reader handle a `requests.csv` file whose rows are not sorted by `(time_s, request_id)`? → A: Auto-sort silently on read and return rows sorted ascending by `(time_s, request_id)` (the writer also sorts ascending by `(time_s, request_id)`).
- Q: Should `001-contract` include a shared metrics calculator for `output.csv`, and how should it handle unboarded full-elevator re-requests (`ASSIGN`-only rows)? → A: Include a shared metrics calculator in `001-contract` that computes wait, ride, and total journey times over completed requests (`ASSIGN`, `PICKUP`, `DROPOFF`) and counts `ASSIGN`-only rows separately as unboarded/re-requested.
- Q: How strictly should `ElevatorState` validate `floor` and `queue` against a `Building`? → A: Verify `elevator_id` exists in the building, `floor` is within `building.floors` (allowing express cars to report intermediate passed floors), and every stop in `queue` is within that elevator's served `floors`.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Validate Building & Simulation Configuration (Priority: P1)

Any team member or external tool provides a simulation configuration describing the random seed, the building (name, optional address, floor set, optional metadata), and one or more elevators (served floors, initial floor, capacity limits, door timings, kinematics, and boarding-time distribution). The contract component validates both the structural schema and all configuration-level semantic rules so downstream components can trust every setting before a run starts.

**Why this priority**: Every downstream component (request generator, building simulator, allocation algorithms, API, and GUI) depends on a single, unambiguous, validated configuration as its starting point.

**Independent Test**: Can be fully tested by feeding valid configurations (including the reference `Ariel Tower` configuration with mixed local and express elevators) and invalid configurations (unknown keys, duplicate elevator IDs, invalid floor bounds, invalid initial floors, invalid boarding-time bounds, invalid lobby floor) into the configuration validator and verifying exact pass/fail outcomes.

**Acceptance Scenarios**:

1. **Given** a valid configuration matching `CONTRACT.md` (such as `Ariel Tower` with range floors `-2..20` on `E1` and explicit express list `[0, 10..20]` on `E2`), **When** the configuration is validated, **Then** it is accepted and exposes the building, elevators, and expanded floor sets for each entity.
2. **Given** a configuration containing any unknown property at any nesting level, **When** the configuration is validated, **Then** it is rejected because unknown keys are strictly forbidden.
3. **Given** a configuration that violates any configuration semantic rule (duplicate `elevator.id`, elevator floors outside `building.floors`, `initial_floor` not in the elevator's `floors`, `min > max` in a range, `boarding_time_s.min > mean`, or `lobby_floor` not in `building.floors`), **When** the configuration is validated, **Then** it is rejected with a clear error identifying the violated rule.

---

### User Story 2 - Validate Runtime Exchange Messages (Priority: P1)

During an online simulation or hardware/network integration, the simulator (or edge device) and allocation algorithm exchange `Request`, `Response`, and `ElevatorState` messages. The contract component validates every incoming and outgoing message against both the structural schema and request/response semantic rules so incompatible or illegal assignments are caught immediately.

**Why this priority**: Runtime interoperability between our simulator and classmates' allocators (and vice versa) fails unless every exchanged message obeys the exact shared format and reachability constraints.

**Independent Test**: Can be fully tested independently by validating standalone and building-contextualized `Request`, `Response`, and `ElevatorState` payloads, including optional telemetry fields omitted and ineligible elevator assignments rejected.

**Acceptance Scenarios**:

1. **Given** a `Request` with `src != dst` and at least one elevator in the building serving both `src` and `dst`, **When** validated against the building, **Then** it is accepted.
2. **Given** a `Request` where `src == dst` or where no single elevator serves both `src` and `dst` (even if different elevators serve `src` and `dst` separately), **When** validated, **Then** it is rejected (Rule 6).
3. **Given** a `Response` whose `request_id` matches the `Request` and whose `elevator_id` exists in the building and serves both `src` and `dst`, **When** validated against the request and building, **Then** it is accepted; otherwise it is rejected (Rule 8).
4. **Given** an `ElevatorState` with `elevator_id`, `time_s >= 0`, integer `floor`, and integer `queue`—with optional `persons` and `load_kg` either provided or omitted—**When** validated, **Then** it is accepted; when validated against a building, `elevator_id` must exist in the building, `floor` must be in `building.floors` (permitting express cars in transit to report intermediate passed floors), and every stop in `queue` must be in that elevator's served `floors`.

---

### User Story 3 - Read & Write Interoperable CSV Streams & Compute Metrics (Priority: P2)

A request generator produces `requests.csv` and a simulator produces `output.csv` for downstream metric calculation, benchmarking, and visual replay. The contract component reads and writes both CSV formats in strict compliance with `CONTRACT.md` Sections 11 and 12—auto-sorting `requests.csv` on read and write—and provides a shared metrics calculation over `output.csv` rows.

**Why this priority**: CSV files are the persisted interchange format between generators, simulators, metric evaluators, and GUI replay across all teams, and a shared metrics calculation guarantees consistent scoring across all algorithms.

**Independent Test**: Can be fully tested by writing and reading back `requests.csv` and `output.csv` files (including unsorted `requests.csv` inputs and `ASSIGN`-only unboarded rows in `output.csv`), verifying exact headers, deterministic `(time_s, request_id)` sorting, event-floor consistency, and exact metric outputs (`PICKUP - ASSIGN`, `DROPOFF - PICKUP`, `DROPOFF - ASSIGN`, plus unboarded/re-requested count).

**Acceptance Scenarios**:

1. **Given** a collection of valid requests or a `requests.csv` file in arbitrary row order, **When** read or written as `requests.csv`, **Then** the file uses UTF-8 encoding, comma delimiters, decimal dots, the exact header `request_id,time_s,src,dst`, and yields rows sorted ascending by `(time_s, request_id)` with lossless values.
2. **Given** a `requests.csv` file with duplicate `request_id` values, missing/extra/reordered columns, or requests violating Rule 6 against a provided building, **When** read and validated, **Then** it is rejected with a clear error.
3. **Given** simulation output rows with header `request_id,time_s,src,dst,elevator_id,event,floor` containing completed requests (`ASSIGN`, `PICKUP`, `DROPOFF` with `ASSIGN`/`PICKUP` at `src` and `DROPOFF` at `dst`) and optionally `ASSIGN`-only unboarded/re-requested entries, **When** read, written, or passed to the shared metrics calculator, **Then** all rows are preserved accurately and wait time (`PICKUP - ASSIGN`), ride time (`DROPOFF - PICKUP`), and total journey time (`DROPOFF - ASSIGN`) are computed over completed requests while `ASSIGN`-only entries are counted separately as unboarded/re-requested.

---

### User Story 4 - Actionable Fail-Fast Validation Errors (Priority: P3)

When a user, classmate tool, or test suite supplies malformed JSON, an invalid CSV, a wrong unit/type, an unknown property, or a semantic rule violation, the contract component fails immediately with an explicit, human-readable message rather than silently ignoring extra fields or coercing invalid data.

**Why this priority**: Fast, pinpointed diagnostics save debugging time when integrating components across teams or testing edge cases.

**Independent Test**: Can be tested by passing malformed payloads of each failure category and verifying that validation fails immediately with an informative error message naming the offending field or rule.

**Acceptance Scenarios**:

1. **Given** malformed text, wrong field types (including booleans supplied where integers or numbers are expected), out-of-range numbers, or unknown keys, **When** any contract parser validates the input, **Then** validation fails immediately with a descriptive error naming the field or path.

---

### Edge Cases

- **Negative and zero floors**: Basement floors (e.g., `-2`, `-1`) and ground floor (`0`) are valid in both range `{min, max}` and explicit floor lists.
- **Single-floor definitions**: A range with `min == max` or an explicit list with a single floor is structurally valid for `Floors`, though no request can have `src != dst` if no elevator serves at least two distinct floors.
- **Zoned / express elevators**: A building may have local and express elevators serving different floor subsets; a request `(src, dst)` is only valid if at least *one* single elevator serves both `src` and `dst` (transfers are not supported by the contract).
- **Duplicate floors in explicit list**: Explicit floor arrays with duplicate integers (e.g., `[0, 1, 1]`) or empty arrays (`[]`) must be rejected.
- **Boundary numeric constraints**: `time_s == 0`, `door_open_s == 0`, `door_close_s == 0`, `boarding_time_s.std == 0`, `boarding_time_s.min == 0`, `occupants == 0`, `persons == 0`, and `load_kg == 0` are valid; `max_weight_kg <= 0`, `max_speed_floors_per_s <= 0`, `acceleration_floors_per_s2 <= 0`, `boarding_time_s.mean <= 0`, and `max_persons < 1` must be rejected.
- **Boolean values in numeric fields**: Booleans (`true`/`false`) must never be accepted for integer or floating-point fields such as `seed`, `floors`, or `time_s`.
- **Optional fields**: Omitted optional fields (`address`, `metadata`, `metadata.*`, `ElevatorState.persons`, `ElevatorState.load_kg`) must be accepted, whereas explicit `null` values for typed fields must be rejected per schema.
- **Empty CSV files**: A `requests.csv` or `output.csv` containing only the valid header row and zero data rows is valid and yields an empty collection.
- **Malformed CSV headers or rows**: Wrong column names, missing columns, extra columns, wrong column order, non-numeric floor/time values, or `output.csv` rows where `ASSIGN`/`PICKUP` `floor != src` or `DROPOFF` `floor != dst` must be rejected.
- **Unsorted `requests.csv` on read**: A `requests.csv` file whose rows are out of `(time_s, request_id)` order must be accepted and returned sorted ascending by `(time_s, request_id)`.
- **Express elevator passing non-served floors in `ElevatorState`**: When validating `ElevatorState` against a `Building`, a `floor` within `building.floors` (even if skipped by an express car) is valid, whereas any stop in `queue` outside that elevator's served `floors` must be rejected.
- **Unboarded/re-requested rows in `output.csv`**: Requests that have only an `ASSIGN` row (full-elevator re-request) must be counted separately as unboarded/re-requested by the metrics calculator rather than causing an error, whereas invalid partial sequences (such as `PICKUP` without `ASSIGN` or `DROPOFF` without `PICKUP`) must be rejected.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The contract component MUST provide the authoritative Draft 2020-12 JSON Schema (`elevator-contract.schema.json`) and reference example configuration (`Ariel Tower`) matching `CONTRACT.md` with `additionalProperties: false` enforced on every object definition.
- **FR-002**: The contract component MUST validate `SimulationConfig` payloads, requiring `seed` (integer) and `building` (`Building`), and rejecting any unknown keys.
- **FR-003**: The contract component MUST validate `Floors` in both supported representations—inclusive range `{min, max}` with `max >= min` (Rule 4) and non-empty unique integer array—and provide deterministic expansion to the exact set of integer floors.
- **FR-004**: The contract component MUST validate `Building` (`name`, optional `address`, `floors`, optional `metadata` with optional `building_type` in `{office, residential, hotel, hospital, mixed}`, `lobby_floor`, `occupants >= 0`, `timezone`, `notes`, and non-empty `elevators`) and enforce:
  - **Rule 1**: All `elevator.id` values within the building are unique.
  - **Rule 2**: Each elevator's served floors are a subset of `building.floors`.
  - **Rule 7**: If `building.metadata.lobby_floor` is provided, it is included in `building.floors`.
- **FR-005**: The contract component MUST validate `Elevator` static attributes (`id`, `floors`, `initial_floor`, `max_weight_kg > 0`, `max_persons >= 1`, `door_open_s >= 0`, `door_close_s >= 0`, `max_speed_floors_per_s > 0`, `acceleration_floors_per_s2 > 0`, and `boarding_time_s` with `mean > 0`, `std >= 0`, `min >= 0`) and enforce:
  - **Rule 3**: `initial_floor` is included in that elevator's `floors`.
  - **Rule 5**: `boarding_time_s.min <= boarding_time_s.mean`.
- **FR-006**: The contract component MUST validate `Request` (`request_id` non-empty, `time_s >= 0`, integer `src`, integer `dst`) and enforce **Rule 6**: `src != dst` always, and when validated against a `Building`, at least one elevator serves both `src` and `dst`.
- **FR-007**: The contract component MUST validate `Response` (`request_id`, `elevator_id`) and, when validated against a `Request` and `Building`, enforce **Rule 8**: `Response.request_id` matches `Request.request_id`, `Response.elevator_id` exists in the building, and that elevator serves both `Request.src` and `Request.dst`.
- **FR-008**: The contract component MUST validate `ElevatorState` (`elevator_id`, `time_s >= 0`, integer `floor`, integer array `queue`, optional `persons >= 0`, optional `load_kg >= 0`) and, when validated against a `Building`, verify that `elevator_id` exists in the building, `floor` is in `building.floors`, and every stop in `queue` is in that elevator's served `floors`.
- **FR-009**: The contract component MUST read and write `requests.csv` in UTF-8 with comma separators and decimal dots using the exact header `request_id,time_s,src,dst`, rejecting malformed headers/rows or duplicate `request_id` values, optionally checking Rule 6 against a `Building`, auto-sorting rows ascending by `(time_s, request_id)` on both read and write.
- **FR-010**: The contract component MUST read and write `output.csv` in UTF-8 with comma separators and decimal dots using the exact header `request_id,time_s,src,dst,elevator_id,event,floor`, validating `event` in `{ASSIGN, PICKUP, DROPOFF}`, enforcing that `ASSIGN`/`PICKUP` rows have `floor == src` and `DROPOFF` rows have `floor == dst`, and permitting `ASSIGN`-only rows representing unboarded full-elevator re-requests alongside completed 3-event requests.
- **FR-011**: The contract component MUST preserve consistent contract units across all representations: `time_s` in seconds from `t = 0` (`>= 0`), integer floors, speed in `floors/s`, acceleration in `floors/s²`, and weight in `kg`.
- **FR-012**: Every validation or parsing failure MUST raise an explicit, descriptive domain error identifying the offending field, schema path, or violated rule without silently dropping unknown keys or accepting invalid data.
- **FR-013**: The contract component MUST expose zero dependencies on HTTP servers, web frameworks, or GUI toolkits.
- **FR-014**: The contract component MUST provide a shared metrics calculation over `output.csv` rows that computes per-request and aggregate (count, average, max) wait time (`PICKUP - ASSIGN`), ride time (`DROPOFF - PICKUP`), and total journey time (`DROPOFF - ASSIGN`) across all completed requests (`ASSIGN`, `PICKUP`, `DROPOFF`), reports the count of `ASSIGN`-only unboarded/re-requested entries separately, and rejects invalid partial event sequences (such as `PICKUP` without `ASSIGN` or `DROPOFF` without `PICKUP`).

### Key Entities

- **SimulationConfig**: Root configuration pairing a deterministic `seed` with a `Building` specification.
- **Building**: Named multi-story structure defined by its `Floors`, optional `BuildingMetadata`, and one or more `Elevator` units.
- **BuildingMetadata**: Optional structured hints (`building_type`, `lobby_floor`, `occupants`, `timezone`, `notes`) with no freeform keys.
- **Floors**: Set of integer floors expressed either as an inclusive `{min, max}` range or a non-empty list of unique integers.
- **Elevator**: Single elevator car with its served `Floors`, `initial_floor`, capacity (`max_weight_kg`, `max_persons`), door timings (`door_open_s`, `door_close_s`), kinematics (`max_speed_floors_per_s`, `acceleration_floors_per_s2`), and `BoardingTime`.
- **BoardingTime**: Normal distribution parameters (`mean`, `std`, `min`) for single-passenger boarding/alighting duration.
- **Request**: Online destination-dispatch call (`request_id`, `time_s`, `src`, `dst`) representing one passenger.
- **Response**: Allocator's binding assignment (`request_id`, `elevator_id`) selecting an eligible elevator.
- **ElevatorState**: Dynamic telemetry snapshot (`elevator_id`, `time_s`, `floor`, `queue`, optional `persons`, optional `load_kg`).
- **OutputCsvRow**: Single logged simulation event (`request_id`, `time_s`, `src`, `dst`, `elevator_id`, `event`, `floor`).
- **SimulationMetrics**: Summary of completed request count, unboarded/re-requested (`ASSIGN`-only) count, and wait, ride, and total journey time statistics derived from `OutputCsvRow` records.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% of the reference payloads in `CONTRACT.md` (including the `Ariel Tower` configuration, `Request`, `Response`, `ElevatorState`, `requests.csv`, and `output.csv` examples) pass validation and round-trip without data loss.
- **SC-002**: 100% of negative test cases covering unknown keys (`additionalProperties: false`), type errors, and all 8 semantic validation rules in `CONTRACT.md` Section 13 are rejected with clear, rule-specific error messages.
- **SC-003**: Both reading (including unsorted inputs) and writing `requests.csv` yield deterministic `(time_s, request_id)` order, and reading/writing `output.csv` preserves all rows and exact column headers without data loss.
- **SC-004**: The shared metrics calculator computes exact wait (`PICKUP - ASSIGN`), ride (`DROPOFF - PICKUP`), and total journey (`DROPOFF - ASSIGN`) times for 100% of completed requests in any valid `output.csv`, and accurately separates `ASSIGN`-only unboarded/re-requested entries.
- **SC-005**: All automated verification tests for the contract component execute and pass cleanly inside the isolated project environment before any work begins on Component #2 (`generator`).

## Assumptions

- `CONTRACT.md` at the repository root is the single authoritative specification for all field names, types, units, JSON Schema rules, CSV headers, and the 8 semantic validation rules.
- Because `CONTRACT.md` sets `additionalProperties: false` everywhere, strict rejection of extra keys applies equally to `SimulationConfig`, `Building`, `BuildingMetadata`, `Elevator`, `BoardingTime`, `ElevatorState`, `Request`, `Response`, and `OutputCsvRow`.
- Traffic generation, elevator physics simulation, allocation algorithms, HTTP endpoints, and visual GUI rendering are out of scope for `001-contract` and belong to subsequent components (`002-generator` through `006-gui`).
