---

description: "Task list for Building Physics & Discrete-Event Simulator (003-simulator)"
---

# Tasks: Building Physics & Discrete-Event Simulator

**Input**: Design documents from `/specs/003-simulator/`

**Prerequisites**: `plan.md`, `spec.md`, `research.md`, `data-model.md`, `contracts/public-api.md`, `quickstart.md`

**Tests**: Included per Constitution Principle V (Component-by-Component Verification).

## Format: `[ID] [P?] [Story] Description`

---

## Phase 1: Setup

- [X] T001 Create simulator test package initializer in `tests/simulator/__init__.py`

---

## Phase 2: Foundational (Options & Allocator Boundary)

- [X] T002 [P] Implement validated `SimulatorOptions` (`SimulatorOptions.avg_person_weight_kg`, `SimulatorOptions.weight_spread_ratio`, `SimulatorOptions.max_re_requests_per_passenger`) per `specs/003-simulator/data-model.md` in `src/smart_elevator/simulator/options.py`
- [X] T003 [P] Implement `AllocatorProtocol` (`init`, `update_state`, `allocate`) and `ValidatingAllocatorAdapter` (enforcing `validate_elevator_state_for_building` and Rule 8 `validate_response_for_request`) per `specs/003-simulator/contracts/public-api.md` in `src/smart_elevator/simulator/protocol.py`
- [X] T004 [P] Implement `FirstEligibleStubAllocator` for standalone simulator testing in `src/smart_elevator/simulator/stub.py` (depends on T003)

**Checkpoint**: Options and contract-enforcing allocator boundary ready.

---

## Phase 3: User Story 2 - Exact Kinematics & Per-Car LOOK Scheduling (Priority: P1)

**Goal**: Implement exact symmetric `CONTRACT.md` kinematics (`travel_time_s`, `position_at_time`) and per-elevator `ElevatorCar` state machine with directional LOOK stop ordering and live `ElevatorState` projection.

**Independent Test**: Verify analytical travel times and mid-leg positions, plus LOOK queue ordering (including `2->3` with `[3, 5, 7]` + `4->5` -> `[3, 4, 5, 7]`) and express transit floors.

- [X] T005 [P] [US2] Implement exact `CONTRACT.md` Section 7 `travel_time_s` and continuous `position_at_time` in `src/smart_elevator/simulator/kinematics.py` per `specs/003-simulator/contracts/public-api.md`
- [X] T006 [US2] Implement `CarStatus`, `PassengerRecord` (`PassengerRecord.base_request_id`, `PassengerRecord.request`, `PassengerRecord.weight_kg`, `PassengerRecord.retry_count`), and `ElevatorCar` (`ElevatorCar.spec`, `ElevatorCar.status`, `ElevatorCar.current_floor`, `ElevatorCar.direction`, `ElevatorCar.leg_start_floor`, `ElevatorCar.leg_target_floor`, `ElevatorCar.leg_start_time`, `ElevatorCar.leg_arrive_time`, `ElevatorCar.waiting`, `ElevatorCar.onboard`) with directional LOOK scheduling, committed-leg locking, `floor_at`, `projected_queue`, and `to_elevator_state` per `specs/003-simulator/data-model.md` in `src/smart_elevator/simulator/car.py` (depends on T005)
- [X] T007 [P] [US2] Add unit tests for triangular/trapezoidal `travel_time_s` and mid-leg `position_at_time` in `tests/simulator/test_kinematics.py` (depends on T005)
- [X] T008 [P] [US2] Add unit tests for LOOK stop ordering (including `2->3` with `[3, 5, 7]` + new `4->5` -> `[3, 4, 5, 7]`), committed-leg locking, `src`-before-`dst` ordering, and express mid-transit `ElevatorState.floor` in `tests/simulator/test_look_car.py` (depends on T006)

**Checkpoint**: Kinematics and per-car LOOK scheduling independently verified.

---

## Phase 4: User Stories 1 & 3 - Discrete-Event Engine, Capacity Limits & Full-Car Re-Requests (Priority: P1) 🎯 MVP

**Goal**: Run chronological `heapq` event simulation (`ARRIVE_FLOOR`, `DOORS_OPENED`, `DOORS_CLOSED`, `REQUEST_ARRIVAL`) with live `ElevatorState` updates, deterministic seeded weights & clamped-normal boarding, and `<base_id>_retry<k>` full-elevator re-requests.

**Independent Test**: Verify online live `ElevatorState` updates during motion, exact door/boarding timestamps, and capacity-triggered `<base_id>_retry1` re-requests.

- [X] T009 [US1] Implement `SimulationResult` (`SimulationResult.events`, `SimulationResult.metrics`, `SimulationResult.re_request_count`) and `BuildingSimulator` discrete-event `heapq` loop (`ARRIVE_FLOOR`, `DOORS_OPENED`, `DOORS_CLOSED`, `REQUEST_ARRIVAL`) with seeded passenger weights, clamped-normal boarding/alighting durations, live `ElevatorState` pushes, and Rule 6/8 validation per `specs/003-simulator/data-model.md` and `specs/003-simulator/contracts/public-api.md` in `src/smart_elevator/simulator/engine.py` (depends on T002, T003, T006)
- [X] T010 [US3] Implement capacity-checked boarding (`max_persons`, `max_weight_kg`, empty-car single-passenger allowance) and `<base_id>_retry<k>` full-elevator re-requests with `max_re_requests_per_passenger` cap inside `BuildingSimulator` in `src/smart_elevator/simulator/engine.py` (depends on T009)

**Checkpoint**: Core discrete-event simulation and full-car re-requests complete.

---

## Phase 5: User Story 4 - `output.csv` Export, Metrics, Public Exports & Verification (Priority: P2)

**Goal**: Export valid `output.csv`, compute `SimulationMetrics` via `001-contract`, finalize public exports, and verify all tests and lint checks inside Docker.

**Independent Test**: Run `BuildingSimulator.run_to_csv` end-to-end, read back with `read_output_csv`, and verify determinism and `compute_metrics`.

- [X] T011 [US4] Implement `BuildingSimulator.run_to_csv` using `smart_elevator.contract.write_output_csv` and wire sorted `__all__` public exports in `src/smart_elevator/simulator/__init__.py` (depends on T010)
- [X] T012 [US4] Add end-to-end tests in `tests/simulator/test_engine.py` covering online live `ElevatorState`, exact door/boarding timestamps, arrivals while doors are opening/closing at `src`, `max_persons` & `max_weight_kg` re-requests (`<base_id>_retry1`, `unboarded_count`, retry cap error), empty request stream, express elevator runs, `output.csv` round-trip, determinism, Rule 6/8 rejection, and zero HTTP/GUI dependencies (depends on T004, T011)
- [X] T013 Run `uv run pytest -v` and `uv run ruff check src/smart_elevator/simulator tests/simulator` inside `smart-elevator-dev` Docker container per `specs/003-simulator/quickstart.md` (depends on T007, T008, T012)
