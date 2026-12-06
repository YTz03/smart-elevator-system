---

description: "Task list for Shared Contract & Validation (001-contract)"
---

# Tasks: Shared Contract & Validation

**Input**: Design documents from `/specs/001-contract/`

**Prerequisites**: `plan.md` (required), `spec.md` (required), `research.md`, `data-model.md`, `contracts/public-api.md`, `quickstart.md`

**Tests**: Included per Constitution Principle V (Component-by-Component Verification).

**Organization**: Tasks are grouped by user story (`US1`–`US4`) to enable independent implementation and testing.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (`[US1]`, `[US2]`, `[US3]`, `[US4]`)
- Exact file paths included in every task

---

## Phase 1: Setup (Shared Assets & Test Layout)

**Purpose**: Extract authoritative schema & reference config from `CONTRACT.md` and initialize test package.

- [X] T001 Extract verbatim Draft 2020-12 JSON Schema into `src/smart_elevator/contract/elevator-contract.schema.json`
- [X] T002 [P] Extract verbatim `Ariel Tower` reference configuration into `data/example.config.json`
- [X] T003 [P] Create contract test package initializer in `tests/contract/__init__.py`

---

## Phase 2: Foundational (Exceptions, Strict Types & Schema Engine)

**Purpose**: Core primitives that all user stories depend on.

**⚠️ CRITICAL**: Must complete before User Story phases begin.

- [X] T004 Create domain exceptions (`SmartElevatorError`, `ContractValidationError`, `AllocationError`) in `src/smart_elevator/contract/exceptions.py`
- [X] T005 Implement `_StrictModel` (`extra="forbid"`), boolean-safe `StrictNumber` (finite float/int) in `src/smart_elevator/contract/models.py`, and `load_contract_schema` / `validate_against_schema` in `src/smart_elevator/contract/validator.py` (depends on T001, T004)

**Checkpoint**: Foundation ready — user story implementation can begin.

---

## Phase 3: User Story 1 - Validate Building & Simulation Configuration (Priority: P1) 🎯 MVP

**Goal**: Validate `SimulationConfig`, `Building`, `BuildingMetadata`, `Elevator`, `BoardingTime`, and `Floors` against Draft 2020-12 schema and Rules 1, 2, 3, 4, 5, and 7.

**Independent Test**: Load `data/example.config.json` (`Ariel Tower`) and verify acceptance; test rejection of unknown keys, booleans in numeric fields, and Rules 1–5 & 7.

- [X] T006 [US1] Implement `FloorRange` (`FloorRange.min`, `FloorRange.max`), `Floors`, `expand_floors`, `BoardingTime` (`BoardingTime.mean`, `BoardingTime.std`, `BoardingTime.min`), `Elevator` (`Elevator.id`, `Elevator.floors`, `Elevator.initial_floor`, `Elevator.max_weight_kg`, `Elevator.max_persons`, `Elevator.door_open_s`, `Elevator.door_close_s`, `Elevator.max_speed_floors_per_s`, `Elevator.acceleration_floors_per_s2`, `Elevator.boarding_time_s`), `BuildingMetadata` (`BuildingMetadata.building_type`, `BuildingMetadata.lobby_floor`, `BuildingMetadata.occupants`, `BuildingMetadata.timezone`, `BuildingMetadata.notes`), `Building` (`Building.name`, `Building.address`, `Building.floors`, `Building.metadata`, `Building.elevators`), and `SimulationConfig` (`SimulationConfig.seed`, `SimulationConfig.building`) per `specs/001-contract/data-model.md` in `src/smart_elevator/contract/models.py` (depends on T005)
- [X] T007 [US1] Implement `parse_simulation_config` in `src/smart_elevator/contract/validator.py` per `specs/001-contract/contracts/public-api.md` (depends on T006)
- [X] T008 [US1] Add unit tests for `SimulationConfig`, `Ariel Tower`, floor expansion, strict scalar types, and Rules 1, 2, 3, 4, 5, 7 in `tests/contract/test_models_and_rules.py` (depends on T007)

**Checkpoint**: User Story 1 (MVP) is independently functional and testable.

---

## Phase 4: User Story 2 - Validate Runtime Exchange Messages (Priority: P1)

**Goal**: Validate `Request`, `Response`, `ElevatorState`, and `OutputCsvRow` with Rules 6 & 8 and building-contextual `ElevatorState` floor/queue bounds.

**Independent Test**: Validate standalone and building-contextual `Request`, `Response`, `ElevatorState`, and `OutputCsvRow` payloads, including Rule 6, Rule 8, omitted sensors, and express transit floors.

- [X] T009 [US2] Implement `Request` (`Request.request_id`, `Request.time_s`, `Request.src`, `Request.dst`), `Response` (`Response.request_id`, `Response.elevator_id`), `ElevatorState` (`ElevatorState.elevator_id`, `ElevatorState.time_s`, `ElevatorState.floor`, `ElevatorState.queue`, `ElevatorState.persons`, `ElevatorState.load_kg`), `OutputEvent`, and `OutputCsvRow` (`OutputCsvRow.request_id`, `OutputCsvRow.time_s`, `OutputCsvRow.src`, `OutputCsvRow.dst`, `OutputCsvRow.elevator_id`, `OutputCsvRow.event`, `OutputCsvRow.floor`) per `specs/001-contract/data-model.md` in `src/smart_elevator/contract/models.py` (depends on T006)
- [X] T010 [US2] Implement `parse_request`, `parse_response`, `parse_elevator_state`, `parse_output_csv_row`, `validate_request_for_building`, `validate_response_for_request`, and `validate_elevator_state_for_building` in `src/smart_elevator/contract/validator.py` per `specs/001-contract/contracts/public-api.md` (depends on T009)
- [X] T011 [US2] Add unit tests for `Request` (Rule 6), `Response` (Rule 8), `ElevatorState` (optional sensors, transit floors, invalid queue stops), and `OutputCsvRow` consistency in `tests/contract/test_models_and_rules.py` (depends on T010)

**Checkpoint**: User Stories 1 and 2 are both independently functional and testable.

---

## Phase 5: User Story 3 - Read & Write Interoperable CSV Streams & Compute Metrics (Priority: P2)

**Goal**: Provide UTF-8 CSV readers/writers (`requests.csv` auto-sorted on read & write; `output.csv`) and shared `compute_metrics` supporting completed requests and `ASSIGN`-only re-requests.

**Independent Test**: Round-trip `requests.csv` (including unsorted inputs) and `output.csv`, and verify exact `wait_time_s`, `ride_time_s`, `total_time_s`, and `unboarded_count` outputs.

- [X] T012 [P] [US3] Implement `read_requests_csv`, `write_requests_csv`, `read_output_csv`, and `write_output_csv` in `src/smart_elevator/contract/csv_io.py` per `specs/001-contract/contracts/public-api.md` (depends on T010)
- [X] T013 [P] [US3] Implement `RequestMetrics` (`RequestMetrics.request_id`, `RequestMetrics.elevator_id`, `RequestMetrics.assign_time_s`, `RequestMetrics.pickup_time_s`, `RequestMetrics.dropoff_time_s`, `RequestMetrics.wait_time_s`, `RequestMetrics.ride_time_s`, `RequestMetrics.total_time_s`), `MetricStats` (`MetricStats.avg`, `MetricStats.max`), `SimulationMetrics` (`SimulationMetrics.completed_count`, `SimulationMetrics.unboarded_count`, `SimulationMetrics.wait_time_s`, `SimulationMetrics.ride_time_s`, `SimulationMetrics.total_time_s`, `SimulationMetrics.per_request`), and `compute_metrics` per `specs/001-contract/data-model.md` in `src/smart_elevator/contract/metrics.py` (depends on T009)
- [X] T014 [P] [US3] Add CSV I/O tests (round-trips, unsorted auto-sort, header-only empty CSVs, duplicate `request_id`, malformed headers/types, Rule 6) in `tests/contract/test_csv_io.py` (depends on T012)
- [X] T015 [P] [US3] Add metrics tests (`CONTRACT.md` `R1` math, multi-request avg/max, empty rows, `ASSIGN`-only unboarded count, invalid sequences) in `tests/contract/test_metrics.py` (depends on T013)

**Checkpoint**: User Stories 1, 2, and 3 are all independently functional and testable.

---

## Phase 6: User Story 4 & Polish (Fail-Fast Diagnostics & Public Exports)

**Purpose**: Finalize public package exports, verify fail-fast error messages, confirm zero HTTP/GUI dependencies, and pass all checks inside Docker.

- [X] T016 [US4] Export all public symbols and `__all__` in `src/smart_elevator/contract/__init__.py` per `specs/001-contract/contracts/public-api.md` (depends on T012, T013)
- [X] T017 [US4] Add fail-fast error message diagnostic assertions and zero HTTP/GUI dependency test in `tests/contract/test_models_and_rules.py` (depends on T016)
- [X] T018 Run `uv run pytest -v` and `uv run ruff check src/smart_elevator/contract tests/contract` inside `smart-elevator-dev` Docker container per `specs/001-contract/quickstart.md` (depends on T014, T015, T017)

---

## Dependencies & Execution Order

- **Phase 1 (Setup)** → **Phase 2 (Foundational)** → **Phase 3 (US1)** → **Phase 4 (US2)** → **Phase 5 (US3)** → **Phase 6 (US4 & Polish)**
- Parallel opportunities: `T002` & `T003` in Phase 1; `T012` & `T013` (and `T014` & `T015`) in Phase 5.
