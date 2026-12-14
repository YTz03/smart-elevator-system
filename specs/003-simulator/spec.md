# Feature Specification: Building Physics & Discrete-Event Simulator

**Feature Branch**: `003-simulator`

**Created**: 2026-12-06

**Status**: Implemented

**Input**: User description: "Building physics and discrete-event elevator simulator conforming to CONTRACT.md: exact symmetric kinematics, door open/close timings, seeded normal boarding times, capacity limits with full-elevator re-requests, live ElevatorState updates, and output.csv + metrics generation"

## Clarifications

### Session 2026-12-06

- Q: How should each elevator choose which assigned floor to visit next? → A: Directional sweep (LOOK) — keep moving in the current direction serving both assigned pickups and onboard dropoffs along the way before reversing.
- Q: How should the simulator assign a weight (kg) to each passenger for `max_weight_kg` checks? → A: Seeded uniform random within `±50%` of `avg_person_weight_kg` (default `75.0 kg`, i.e., `37.5–112.5 kg`), deterministic from `SimulationConfig.seed`.
- Q: If an elevator is already moving between two floors when a new request is assigned to it, how should it react? → A: Finish moving to its current committed next stop first, then incorporate the newly assigned stop into its LOOK plan from there.
- Q: When a passenger meets a full elevator and creates a new `Request`, how should the new `request_id` be named? → A: Suffix format `<base_id>_retry<k>` (e.g., `R5_retry1`, `R5_retry2`) with a configurable safety cap defaulting to max `20` retries per passenger.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Online Discrete-Event Building Simulation & Allocator Interface (Priority: P1)

Given a validated building configuration, a chronological stream of passenger requests, and any contract-compliant allocator, the simulator advances a discrete-event clock starting from `t = 0.0`. At each request's arrival time, the simulator notifies the allocator of live elevator telemetry (`ElevatorState`) and dispatches the `Request` online, immediately receiving and validating a `Response` (Rule 8) before scheduling the assigned elevator to serve that passenger.

**Why this priority**: True online simulation—where elevators move, pick up, and drop off in real time as new requests arrive—is essential so allocators receive accurate live positions, queues, and cabin loads instead of stale `t = 0` snapshots.

**Independent Test**: Can be fully tested using a simple stub allocator by running multi-request scenarios across one or more elevators and verifying that `ElevatorState` updates reflect live floor positions, active stop queues, and current passenger/weight loads at every allocation decision.

**Acceptance Scenarios**:

1. **Given** a valid `SimulationConfig`, a list of requests, and a contract-compliant allocator, **When** a simulation starts, **Then** the simulator initializes the allocator once with `SimulationConfig` before sending any requests and reports initial `ElevatorState` at `t = 0.0` for every elevator.
2. **Given** a request arriving while elevators are in motion or serving other floors, **When** the simulation clock reaches `request.time_s`, **Then** the allocator receives up-to-date `ElevatorState` (`floor`, `queue`, `persons`, `load_kg`) reflecting the true state at `request.time_s` before `allocate(request)` is called.
3. **Given** an allocator returning a `Response` with an unknown `elevator_id`, a mismatched `request_id`, or an elevator that does not serve both `src` and `dst`, **When** the response is validated, **Then** the simulator fails fast with a contract validation error (Rule 8).

---

### User Story 2 - Exact Kinematics, Doors & Deterministic Boarding (Priority: P1)

Each elevator physically moves between floors using the contract's symmetric constant-acceleration/deceleration velocity profile (trapezoidal for long trips, triangular for short trips) with zero uncontracted noise. At each stop, the elevator opens its doors (`door_open_s`), lets alighting passengers exit first, boards waiting passengers, draws each passenger's boarding/alighting duration from a seeded clamped-normal distribution (`max(min, N(mean, std))`), and closes its doors (`door_close_s`) before departing.

**Why this priority**: Exact shared physics from `CONTRACT.md` Section 7 ensures fair, reproducible algorithm benchmarks across teams and produces accurate `PICKUP` and `DROPOFF` timestamps.

**Independent Test**: Can be fully tested with single-passenger trips of short (triangular) and long (trapezoidal) distances, verifying exact analytical travel times, door-open event timestamps (`PICKUP` and `DROPOFF`), and seeded boarding durations.

**Acceptance Scenarios**:

1. **Given** an elevator with `max_speed = v_max` and `acceleration = a` traveling distance `d = |f2 - f1|`, **When** `d >= v_max^2 / a`, **Then** travel time equals `d / v_max + v_max / a` (trapezoidal); when `d < v_max^2 / a`, **Then** travel time equals `2 * sqrt(d / a)` (triangular).
2. **Given** an elevator arriving at a stop at time `t_arrive`, **When** doors finish opening, **Then** `PICKUP` and `DROPOFF` events for that stop are logged at `t_arrive + door_open_s`, alighting durations are accumulated before boarding durations, and departure occurs after `door_close_s`.
3. **Given** an express elevator (such as `E2` skipping floors `1..9`) moving between `0` and `15`, **When** telemetry is reported mid-transit, **Then** `floor` reflects the last integer building floor passed (even if skipped by that express car) and `queue` contains only stops in that elevator's served floors.

---

### User Story 3 - Cabin Capacity Limits & Full-Elevator Re-Requests (Priority: P1)

During boarding at a stop, each passenger checks both `max_persons` and `max_weight_kg`. If an assigned elevator arrives full (cannot fit another person or would exceed `max_weight_kg`), the waiting passenger does not board and immediately issues a new `Request` with a new unique `request_id` at the door-open timestamp to be re-allocated online, leaving the original request with only its `ASSIGN` row in `output.csv`.

**Why this priority**: Enforcing cabin capacity and the contract's full-elevator re-request rule prevents unrealistic infinite-capacity cars and ensures `output.csv` and `SimulationMetrics` accurately capture re-requests.

**Independent Test**: Can be fully tested by configuring an elevator with `max_persons = 1` (or tight `max_weight_kg`) and sending two simultaneous requests at the same floor, verifying that only the first boards, the second issues a new `Request` with a new `request_id` at the door-open timestamp, and `SimulationMetrics` reports `unboarded_count = 1` alongside the completed re-request.

**Acceptance Scenarios**:

1. **Given** an elevator at `max_persons` or `load_kg + passenger_weight > max_weight_kg` when doors open at `src`, **When** the waiting passenger attempts to board, **Then** they are denied boarding and immediately generate a new `Request` at that door-open `time_s` with `request_id` `<base_id>_retry<k>` (e.g., `R5_retry1`) and the same `(src, dst)`.
2. **Given** a re-requested passenger (within the configurable max retry cap, default `20`), **When** the new `Request` is dispatched to the allocator, **Then** it is logged with a fresh `ASSIGN` row and completes its own `PICKUP` and `DROPOFF`, while the original `request_id` remains `ASSIGN`-only (`unboarded_count`).

---

### User Story 4 - Contract-Compliant `output.csv`, Shared Metrics & Determinism (Priority: P2)

At the end of a simulation run, the simulator produces chronologically ordered `OutputCsvRow` records (`ASSIGN`, `PICKUP`, `DROPOFF`), optionally exports a valid `output.csv` file, computes `SimulationMetrics` through `001-contract`, and guarantees identical results across repeated runs with the same inputs.

**Why this priority**: Standardized `output.csv` logs and shared metrics allow fair comparison of algorithms and direct replay in the visual GUI.

**Independent Test**: Can be fully tested by running the same `SimulationConfig` and `requests` twice, comparing exported `output.csv` files byte-for-byte, reading them back with `001-contract`, and verifying `compute_metrics` succeeds with zero validation errors.

**Acceptance Scenarios**:

1. **Given** the same `SimulationConfig` (including `seed`), request stream, and deterministic allocator, **When** simulated twice, **Then** both runs produce identical `OutputCsvRow` sequences, identical `output.csv` files, and identical `SimulationMetrics`.
2. **Given** a completed simulation, **When** `output.csv` is written and read back through `001-contract`, **Then** all rows pass validation and `compute_metrics` produces exact wait, ride, total journey, and unboarded counts.

---

### Edge Cases

- **Empty request list**: Running with zero requests initializes the allocator, emits initial `ElevatorState`, and returns an empty `OutputCsvRow` list (and valid header-only `output.csv` if exported) with `completed_count = 0` and `unboarded_count = 0`.
- **Passenger arrives while assigned car is already at `src`**: If an elevator is already parked with closed doors at `src` when assigned, it opens doors (`door_open_s`), boards the passenger, and closes doors (`door_close_s`) before departing (`travel_time_s(0) = 0`). If its doors are already opening at `src`, the passenger boards when doors finish opening; if its doors are closing at `src`, it finishes closing and immediately re-opens doors to board them.
- **Simultaneous arrivals & tie-breaking**: Requests or events occurring at the exact same timestamp are processed deterministically in ascending `(time_s, request_id)` order.
- **Single passenger exceeding `max_weight_kg`**: An empty elevator (`persons == 0`) still allows a single passenger to board if `max_persons >= 1` so the simulation cannot deadlock on an unusually heavy single passenger.
- **Per-elevator stop ordering & mid-trip assignments**: Each elevator uses a directional LOOK sweep (serving assigned pickups and onboard dropoffs along its current travel direction before reversing, keeping each passenger's `src` before `dst`). When a new request is assigned while an elevator is already moving toward a committed stop, it completes that committed leg first and incorporates the new stop into its LOOK plan upon arrival.
- **Retry safety cap exceeded**: If a passenger exceeds `max_re_requests_per_passenger` (default `20`), the simulator fails fast with a clear error rather than looping indefinitely.
- **Invalid inputs or Rule 6 violations**: Supplying requests that violate Rule 6 against the building fails fast before/at simulation start with a contract validation error.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The simulator MUST accept any validated `SimulationConfig`, a sequence of `Request` objects (validated against `config.building` per Rule 6), and any allocator conforming to the 3-method contract interface (`init`, `update_state`, `allocate`).
- **FR-002**: The simulator MUST initialize the allocator once with `SimulationConfig` before dispatching any requests and send initial `ElevatorState` snapshots at `t = 0.0` for all elevators.
- **FR-003**: The simulator MUST run a chronological discrete-event loop from `t = 0.0`, pushing updated `ElevatorState` (`elevator_id`, `time_s`, `floor`, `queue`, `persons`, `load_kg`) to the allocator prior to every `allocate(request)` call and validating every returned `Response` against Rule 8.
- **FR-004**: Elevator travel times MUST implement the exact symmetric constant-acceleration/deceleration kinematics from `CONTRACT.md` Section 7 (`d / v_max + v_max / a` for `d >= v_max^2 / a`, and `2 * sqrt(d / a)` for `d < v_max^2 / a`) with zero uncontracted random noise on travel or door timings.
- **FR-005**: Mid-transit `ElevatorState.floor` MUST report the last integer building floor passed along the travel path, and `ElevatorState.queue` MUST contain only floors served by that elevator.
- **FR-006**: At every stop, the simulator MUST apply `door_open_s`, log `DROPOFF` / `PICKUP` events at the exact door-open timestamp, process alighting before boarding, draw each passenger's alighting and boarding time deterministically from `max(min, N(mean, std))` seeded by `SimulationConfig.seed`, and wait `door_close_s` before departing.
- **FR-007**: Passenger weights MUST be assigned deterministically using `SimulationConfig.seed` as a uniform random value within `±50%` of `avg_person_weight_kg` (default `75.0 kg`, range `37.5–112.5 kg`) so `max_weight_kg` and `load_kg` are tracked accurately.
- **FR-008**: During boarding, the simulator MUST enforce `max_persons` and `max_weight_kg` (allowing a single passenger into an empty car); any waiting passenger who cannot fit MUST NOT board and MUST immediately issue a new `Request` with `request_id` `<base_id>_retry<k>` at the door-open timestamp, leaving the original request as `ASSIGN`-only, and failing fast if `max_re_requests_per_passenger` (default `20`) is exceeded.
- **FR-009**: Each elevator MUST follow a deterministic directional LOOK stop-ordering policy (serving pickups and dropoffs along its current direction before reversing, keeping `src` before `dst`) and MUST complete any committed inter-floor leg before incorporating newly assigned stops into its LOOK plan.
- **FR-010**: The simulator MUST emit `OutputCsvRow` records (`ASSIGN`, `PICKUP`, `DROPOFF`) sorted chronologically, support exporting `output.csv` via `001-contract`, and return `SimulationMetrics` computed via `001-contract`.
- **FR-011**: Repeated runs with identical `SimulationConfig`, requests, and deterministic allocator MUST produce identical `OutputCsvRow` sequences, `output.csv` files, and `SimulationMetrics`.
- **FR-012**: The simulator MUST remain pure domain logic with zero dependencies on HTTP servers, web frameworks, concrete allocation algorithms, or GUI toolkits.

### Key Entities

- **SimulatorOptions**: External simulation parameters (`avg_person_weight_kg`, `weight_spread_ratio`, `max_re_requests_per_passenger`) outside `SimulationConfig`.
- **SimulationResult**: Output bundle pairing chronological `OutputCsvRow` records, computed `SimulationMetrics`, and any re-issued `Request` count.
- **AllocatorProtocol**: Abstract contract boundary (`init`, `update_state`, `allocate`) allowing any in-process or future remote/ESP32 allocator to plug into the simulator.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Analytical kinematics tests confirm `0.0` error (within floating-point precision) against `CONTRACT.md` Section 7 trapezoidal and triangular travel-time formulas across local and express elevators.
- **SC-002**: Repeated simulation runs with the same `SimulationConfig`, requests, and deterministic allocator produce 100% identical `OutputCsvRow` sequences and `output.csv` bytes.
- **SC-003**: Over-capacity scenarios (`max_persons` or `max_weight_kg` reached) cleanly trigger full-elevator re-requests with new unique `request_id` values and accurately report `unboarded_count > 0` and `completed_count` via `001-contract` metrics.
- **SC-004**: 100% of `ElevatorState` updates emitted during simulation pass `001-contract` building-level validation (`validate_elevator_state_for_building`), and 100% of `output.csv` outputs pass `read_output_csv` and `compute_metrics`.
- **SC-005**: All automated unit and integration tests for the simulator pass cleanly inside the isolated Docker environment before starting Component #4 (`allocator`).

## Assumptions

- Concrete allocation algorithms (FCFS, SCAN, Smart Destination Dispatch) belong to `004-allocator`; `003-simulator` will use simple test/stub allocators to verify its engine and contract boundary.
- HTTP transport (`api/`) and browser visualization (`gui/`) belong to `005-api` and `006-gui`.
- Pre-run elevator disabling (`disabled_elevator_ids`) is deferred for now per user request.
