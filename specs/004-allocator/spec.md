# Feature Specification: Allocation Algorithms & Benchmark Suite

**Feature Branch**: `004-allocator`

**Created**: 2026-12-06

**Status**: Implemented & Optimized (2026-12-09)

**Input**: User description: "Pure online elevator allocation algorithms (FCFS and SCAN baselines plus Smart Destination-Dispatch optimizer) strictly implementing the contract interface, with pluggable registry and side-by-side benchmark comparison"

## Clarifications

### Session 2026-12-06

- Q: How should the Smart Destination-Dispatch (DD) algorithm score each candidate elevator? → A: Trajectory Insertion Cost — estimate real trip seconds using each elevator's speed, acceleration, door timings, boarding mean, projected route, marginal delay to existing passengers, and capacity penalty.
- Q: How should the algorithm registry discover and load allocation algorithms? → A: Built-in registry (`fcfs`, `scan`, `smart_dd`) + programmatic registration + optional drop-in plugin folder discovery (e.g., `algorithms/`).
- Q: Should `004-allocator` include a standalone CLI benchmark command? → A: Yes, include a runnable CLI benchmark command that evaluates all selected algorithms on the same config and requests and prints a side-by-side metrics table.
- Q: Which algorithm should be the default when none is explicitly selected? → A: Smart Destination-Dispatch (`smart_dd`) is the default algorithm across the registry and CLI (with explicit options available to select baselines or compare all algorithms side-by-side).

### Session 2026-12-09 (Optimality Audit & v3 Upgrade)

- Audited `smart_dd.py` across 14 multi-seed traffic scenarios and 30-passenger burst stress tests, identifying 4 flaws: (1) pending-passenger capacity blindness across `update_state()` causing `30/0` lobby herding, (2) boarding action double-counting on newly inserted stops, (3) `shared_bonus_s` over-rewarding crowded lobby cars and ignoring stop order, and (4) unweighted `marginal_delay_s` with zero makespan or peak-regime awareness.
- Upgraded `SmartDestinationDispatchAllocator` to v3: passenger-level `_waiting` / `_onboard_dsts` reconciliation (including omitted `persons=None` telemetry), multi-wave LOOK trajectory simulation (`_simulate_trajectory`), balanced `marginal_delay_weight=0.40` + `makespan_weight=0.35`, adaptive up-peak/down-peak sectoring (`up_peak_sector_penalty_s=300.0`, `down_peak_sector_penalty_s=300.0`), and exclusive-floor scarcity (`zone_scarcity_weight_s=12.0`).
- Verified `smart_dd` wins 14/14 held-out scenarios (`seeds 11..20`), achieving `-12.5%` lower true end-to-end journey time than `fcfs` and `-23.7%` lower than `scan`, with 15/15 burst splits (`4` retries).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Contract-Compliant Allocators & Standard Baselines (Priority: P1)

Any simulator (ours, a classmate's, or a future hardware adapter) initializes an allocation algorithm with `SimulationConfig`, streams live `ElevatorState` updates, and submits online `Request` calls requiring an immediate, binding `Response` (`elevator_id`). The system provides clean baseline strategies—**FCFS (Shortest Queue)** and **SCAN (Directional Nearest-Car)**—that strictly honor Rule 8, update their internal stop queues immediately upon assignment, and safely tolerate omitted optional telemetry fields (`persons`, `load_kg`).

**Why this priority**: Baseline algorithms are required to verify end-to-end simulator integration and establish reproducible reference scores before evaluating smart optimization.

**Independent Test**: Can be fully tested by driving each baseline through `init`, `update_state`, and `allocate` on both standard and zoned/express buildings (including `ElevatorState` payloads with `persons` and `load_kg` omitted) and verifying 100% Rule 8 compliance and deterministic outputs.

**Acceptance Scenarios**:

1. **Given** a valid `SimulationConfig` and a `Request(src, dst)`, **When** any baseline allocator is invoked, **Then** it immediately returns a `Response` whose `elevator_id` serves both `src` and `dst` (Rule 8) and updates its internal model of that elevator's pending stops.
2. **Given** an `ElevatorState` report where optional `persons` or `load_kg` fields are omitted, **When** `update_state` and `allocate` are called, **Then** every baseline executes cleanly without failing on missing sensor fields.
3. **Given** a request processed by FCFS (Shortest Queue) vs. SCAN (Directional Nearest-Car), **When** choosing among multiple eligible cars, **Then** FCFS favors the car with the fewest active stops (breaking ties by distance to `src`) and SCAN favors the car that will reach `src` soonest along its current sweep direction.

---

### User Story 2 - Smart Destination-Dispatch (DD) Optimizer (Priority: P1)

To minimize total passenger journey time (`DROPOFF - ASSIGN`)—the primary optimization objective of Ex3—the Smart Destination-Dispatch allocator uses **Trajectory Insertion Cost** scoring. Using full destination knowledge `(src, dst)`, each elevator's physical parameters (speed, acceleration, door timings, boarding mean, capacity limits), and live `ElevatorState`, it estimates the new passenger's predicted journey time plus the marginal added delay to existing assigned stops—naturally grouping compatible destinations, leveraging faster express cars when advantageous, and penalizing full or near-full cars.

**Why this priority**: Delivering a measurably superior Destination-Dispatch algorithm is the core algorithmic goal of the assignment.

**Independent Test**: Can be fully tested by running the Smart DD allocator against FCFS and SCAN on realistic multi-elevator workloads (such as `Ariel Tower` mixed and lobby-peak traffic) in `003-simulator` and verifying lower average total journey time (`DROPOFF - ASSIGN`).

**Acceptance Scenarios**:

1. **Given** two eligible cars where one is already heading to `src` and/or `dst` in the same direction and another is empty further away, **When** Smart DD scores both candidates, **Then** it groups compatible trips onto the car that minimizes overall journey time impact rather than naively dispatching an empty car when batching is faster.
2. **Given** one car at or near `max_persons` / `max_weight_kg` and another eligible car with available capacity, **When** Smart DD allocates a new request, **Then** it penalizes or avoids the full car to prevent full-elevator re-requests.
3. **Given** a heterogeneous building with local and faster express elevators (such as `Ariel Tower`), **When** a trip is eligible for both, **Then** Smart DD accounts for each elevator's actual speed, acceleration, and door timings rather than assuming all cars move at the same speed.

---

### User Story 3 - Pluggable Algorithm Registry & Fair Side-by-Side Benchmarking (Priority: P2)

A user, benchmark script, or future GUI discovers available allocation algorithms by name—from the built-in registry (`fcfs`, `scan`, `smart_dd`), programmatic registration, or an optional drop-in plugin directory—and runs all of them side-by-side (via library API or standalone CLI) on the exact same building (`SimulationConfig`), random `seed`, and generated `Request` stream. The benchmark produces comparable metrics—wait time (`PICKUP - ASSIGN`), ride time (`DROPOFF - PICKUP`), total journey time (`DROPOFF - ASSIGN`), and unboarded re-requests—for every algorithm.

**Why this priority**: Fair, automated side-by-side benchmarking provides verifiable evidence for the assignment report and prepares clean data for the API and GUI layers.

**Independent Test**: Can be fully tested by running the benchmark runner on `Ariel Tower` with all registered algorithms (`FCFS`, `SCAN`, `Smart DD`) and verifying deterministic, comparable `SimulationMetrics` sorted or labeled clearly by algorithm name.

**Acceptance Scenarios**:

1. **Given** the algorithm registry, **When** algorithms are listed or looked up by key/name, **Then** all built-in baselines and Smart DD are available and any valid custom algorithm matching the contract interface can be registered.
2. **Given** a `SimulationConfig` and `Request` stream, **When** benchmarked across multiple algorithms, **Then** each algorithm runs on an identical copy of the inputs in `003-simulator` and produces reproducible wait, ride, total journey, and re-request metrics.

---

### Edge Cases

- **Omitted optional telemetry (`persons`, `load_kg`)**: All allocators must treat `persons = None` or `load_kg = None` safely (e.g., falling back to safe defaults without crashing or assuming zero capacity).
- **Zoned / express buildings**: Even when an idle car is closer to `src`, an allocator must never pick an elevator that does not serve both `src` and `dst`.
- **All eligible cars full**: If every eligible elevator is currently at capacity, the allocator must still return a valid eligible `Response` (selecting the best least-loaded/soonest-relieved eligible car rather than failing).
- **Consecutive `allocate` calls between `update_state` refreshes**: Per `CONTRACT.md` Section 10, an allocator must update its internal queue/load projection immediately upon returning `Response` so rapid bursts of requests do not all pile onto the same car before the next `update_state`.
- **Uninitialized or unservable calls**: Calling `allocate` or `update_state` before `init`, or requesting a `(src, dst)` pair with zero eligible elevators, must fail fast with an explicit allocation error.
- **Deterministic tie-breaking**: Equal-score candidates must break ties deterministically (e.g., by elevator order/ID) so repeated runs are 100% reproducible.
- **Optional plugin folder edge cases**: If an optional drop-in plugin directory does not exist or contains non-algorithm files, built-in algorithms (`fcfs`, `scan`, `smart_dd`) still load cleanly without failing.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Every allocation algorithm MUST implement the pure contract interface (`init(SimulationConfig)`, `update_state(ElevatorState)`, `allocate(Request) -> Response`) and contain zero dependencies on HTTP servers, web frameworks, simulator internals, or GUI toolkits.
- **FR-002**: Every `Response` returned by `allocate(Request)` MUST satisfy `CONTRACT.md` Rule 8 (`response.request_id == request.request_id`, and `elevator_id` exists and serves both `src` and `dst`).
- **FR-003**: Upon returning a `Response`, every allocator MUST immediately update its internal state projection (e.g., pending stops) per `CONTRACT.md` Section 10, and MUST reconcile its internal model whenever `update_state(ElevatorState)` arrives.
- **FR-004**: All allocators MUST handle `ElevatorState` safely when optional `persons` or `load_kg` fields are omitted (`None`).
- **FR-005**: The component MUST provide at least two standard baseline algorithms: **FCFS (Shortest Queue)** and **SCAN (Directional Nearest-Car)**.
- **FR-006**: The component MUST provide a **Smart Destination-Dispatch** algorithm using Trajectory Insertion Cost scoring—estimating the new passenger's journey time plus marginal delay to existing assigned stops from `(src, dst)`, elevator kinematics/door/boarding parameters, building metadata hints, capacity limits, and live `ElevatorState`.
- **FR-007**: All allocation decisions and tie-breaking MUST be 100% deterministic for a given sequence of `init`, `update_state`, and `allocate` calls.
- **FR-008**: Calling `allocate` or `update_state` prior to `init`, or passing a request with no eligible elevator, MUST raise an explicit `AllocationError`.
- **FR-009**: The component MUST provide an algorithm registry supporting built-in algorithms (`fcfs`, `scan`, `smart_dd`), defaulting to `smart_dd` when no algorithm is explicitly specified, programmatic registration, and optional drop-in plugin directory discovery without coupling callers to concrete classes.
- **FR-010**: The component MUST provide both a headless benchmark comparison utility and a standalone CLI command (defaulting to `smart_dd` when no algorithm list is specified, with an option to run specific algorithms or `--all` side-by-side) that evaluate algorithms on identical `SimulationConfig` and `Request` streams and report wait, ride, total journey, completed, and re-request metrics.

### Key Entities

- **Allocator**: Any pure algorithm conforming to `init`, `update_state`, and `allocate`.
- **AlgorithmRegistry**: Lookup and discovery catalog mapping algorithm identifiers/names to allocator factories.
- **BenchmarkEntry**: Per-algorithm comparison record pairing algorithm name with its `SimulationMetrics` and `re_request_count`.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% of allocators (`FCFS`, `SCAN`, `Smart DD`) pass `003-simulator` end-to-end runs with zero Rule 8 errors across both uniform and zoned/express buildings (including `Ariel Tower`), and with omitted `persons`/`load_kg` telemetry.
- **SC-002**: Repeated benchmark runs with identical `SimulationConfig` and `Request` workloads produce 100% identical assignments and `SimulationMetrics`.
- **SC-003**: On multi-elevator Destination-Dispatch benchmarks (e.g., `Ariel Tower` with 50–100 passengers), `Smart DD` achieves lower average total journey time (`DROPOFF - ASSIGN`) than both `FCFS` and `SCAN`.
- **SC-004**: All core `allocator/` modules import zero HTTP, web framework, simulator-engine, or GUI packages (benchmark helper cleanly separates from pure allocator classes).
- **SC-005**: All automated unit and benchmark tests pass cleanly inside the `smart-elevator-dev` Docker container before starting Component #5 (`api`).

## Assumptions

- HTTP exposure of `init` / `update_state` / `allocate` and remote allocator clients belong to Component #5 (`005-api`).
- Visual side-by-side 3D/2D comparison dashboards belong to Component #6 (`006-gui`).
- Pure allocator implementations (`FCFS`, `SCAN`, `Smart DD`) do not import `smart_elevator.simulator.engine` directly (only the optional benchmark runner coordinates `simulator` + `allocator`, or `benchmarks` lives cleanly isolated).
