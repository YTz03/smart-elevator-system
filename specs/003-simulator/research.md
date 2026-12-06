# Research & Technical Decisions: Building Physics & Discrete-Event Simulator (`003-simulator`)

**Date**: 2026-12-06  
**Feature**: `003-simulator`  
**Spec**: [`spec.md`](spec.md)

---

## Decision 1: True Discrete-Event Priority Queue (`heapq`)

- **Decision**: Drive the simulation using a chronological `heapq` priority queue over `(time_s, event_priority, seq_id)` with event priorities `ARRIVE_FLOOR (1) -> DOORS_OPENED (2) -> DOORS_CLOSED (3) -> REQUEST_ARRIVAL (4)`.
- **Rationale**:
  - Processing physical completions (`ARRIVE_FLOOR`, `DOORS_OPENED`, `DOORS_CLOSED`) before `REQUEST_ARRIVAL` at the same timestamp ensures that when a new passenger request arrives at `t`, any elevator that just finished moving or boarding at `t` has already updated its `floor`, `queue`, `persons`, and `load_kg` before `update_state` and `allocate` are called.
  - True online stepping eliminates the two-phase stale-state bug where all requests were allocated at `t = 0` before any car moved.
- **Alternatives considered**:
  - *Fixed time-step ticking (e.g., `dt = 0.1s`)*: Introduces quantization error on `CONTRACT.md` kinematics and door timestamps, and wastes CPU during idle gaps.

---

## Decision 2: Exact `CONTRACT.md` Section 7 Kinematics & Continuous Position

- **Decision**: Implement `travel_time_s(distance_floors, elevator)` and `position_at_time(start_floor, target_floor, elapsed_s, elevator)` using exact symmetric constant acceleration/deceleration ($a$) capped at $v_{\max}$:
  - Critical distance $d_{\text{crit}} = v_{\max}^2 / a$.
  - Triangular ($d \le d_{\text{crit}}$): $t(d) = 2\sqrt{d / a}$, accelerating for $t_{\text{half}} = \sqrt{d / a}$ and symmetrically decelerating.
  - Trapezoidal ($d > d_{\text{crit}}$): $t(d) = \frac{d}{v_{\max}} + \frac{v_{\max}}{a}$, with acceleration time $t_{\text{acc}} = v_{\max} / a$, cruise time $t_{\text{cruise}} = (d - d_{\text{crit}}) / v_{\max}$, and symmetric deceleration.
  - During motion, compute continuous fractional floor position and derive the last passed integer floor inside `building.all_floors()` for `ElevatorState.floor`.
- **Rationale**: Exact compliance with `CONTRACT.md` Section 7 and Section 8 ("report the last floor the elevator passed during motion"), with zero uncontracted random noise.
- **Alternatives considered**:
  - *Adding Gaussian noise to travel/door times*: Violates `CONTRACT.md` Section 7 and breaks exact analytical verification.

---

## Decision 3: Directional LOOK Stop Scheduler with Committed-Leg Locking

- **Decision**: Each `ElevatorCar` selects its next stop and projects its `queue` using a directional **LOOK** sweep:
  - When `MOVING`, `queue[0]` remains locked to `leg_target_floor` (the committed stop).
  - Remaining stops are ordered by sweeping in the current direction (serving both waiting pickups and onboard dropoffs along the way) before reversing, while ensuring every waiting passenger's `src` is visited before their `dst` via a lightweight virtual sweep over `(waiting, onboard)`.
- **Rationale**: Matches real-world elevator behavior (no wasted empty trips to top/bottom building floors), handles newly assigned stops like `4 -> 5` while moving `2 -> 3` by ordering `[3, 4, 5, 7]`, and guarantees `ElevatorState.queue` only contains valid served floors in exact upcoming order.
- **Alternatives considered**:
  - *Dropoff-first*: Forces unnecessary detours past waiting passengers.
  - *Mid-shaft emergency braking*: Requires complex jerk/deceleration physics outside `CONTRACT.md`.

---

## Decision 4: Deterministic Seeded RNG Streams

- **Decision**: Use an isolated `random.Random(config.seed)` per simulation run for:
  - Passenger weight: `round(avg_person_weight_kg * rng.uniform(1 - spread, 1 + spread), 1)` (default `37.5–112.5 kg`).
  - Per-passenger boarding/alighting duration: `max(bt.min, rng.gauss(bt.mean, bt.std))` when `bt.std > 0`, else `bt.mean`.
- **Rationale**: Matches `CONTRACT.md` Section 4 & 7 determinism requirements across repeated runs.
- **Alternatives considered**: Global `random` state (non-isolated across tests).

---

## Decision 5: Clean `AllocatorProtocol` & Validating Boundary

- **Decision**: Define `AllocatorProtocol` (`init(SimulationConfig)`, `update_state(ElevatorState)`, `allocate(Request) -> Response`) per Constitution Principle II, wrapped by `ValidatingAllocatorAdapter` which validates outgoing `ElevatorState` via `validate_elevator_state_for_building` and incoming `Response` via `validate_response_for_request` (Rule 8). Include `FirstEligibleStubAllocator` in `simulator/stub.py` solely for simulator tests.
- **Rationale**: Keeps `simulator/` completely decoupled from `allocator/` and `api/` while guaranteeing every message across the boundary obeys `CONTRACT.md`.
- **Alternatives considered**: Importing `allocator/` directly inside `simulator/` (violates Constitution Principle II).
