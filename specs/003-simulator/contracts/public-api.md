# Public API Contract: `smart_elevator.simulator` (`003-simulator`)

**Date**: 2026-12-06  
**Feature**: `003-simulator`

All public symbols are re-exported from `smart_elevator.simulator.__init__`.

---

## 1. Allocator Boundary (`protocol.py`)

| Symbol | Signature / Methods | Behavior |
| :--- | :--- | :--- |
| `AllocatorProtocol` | `init(config: SimulationConfig) -> None`<br>`update_state(state: ElevatorState) -> None`<br>`allocate(request: Request) -> Response` | Structural `Protocol` matching `CONTRACT.md` and Constitution Principle II. |
| `ValidatingAllocatorAdapter` | Wraps `AllocatorProtocol` | Validates every outgoing `ElevatorState` (`validate_elevator_state_for_building`) and incoming `Response` (`validate_response_for_request` — Rule 8). |

---

## 2. Kinematics (`kinematics.py`)

| Function | Signature | Behavior |
| :--- | :--- | :--- |
| `travel_time_s` | `(distance_floors: int, elevator: Elevator) -> float` | Exact symmetric trapezoidal/triangular travel time per `CONTRACT.md` Section 7 (`0.0` if `distance_floors == 0`). |
| `position_at_time` | `(start_floor: int, target_floor: int, elapsed_s: float, elevator: Elevator) -> float` | Exact continuous fractional floor position at `elapsed_s` along a symmetric acceleration/cruise/deceleration leg. |

---

## 3. Options & Simulator Engine (`options.py`, `engine.py`, `stub.py`)

| Symbol | Signature | Behavior & Errors |
| :--- | :--- | :--- |
| `SimulatorOptions` | `avg_person_weight_kg=75.0`, `weight_spread_ratio=0.5`, `max_re_requests_per_passenger=20` | Validated options dataclass; raises `ContractValidationError` on invalid bounds/types. |
| `SimulationResult` | `events: list[OutputCsvRow]`, `metrics: SimulationMetrics`, `re_request_count: int` | Immutable run summary. |
| `BuildingSimulator` | `BuildingSimulator(config: SimulationConfig, allocator: AllocatorProtocol, options: SimulatorOptions \| None = None)`<br>`.run(requests: Sequence[Request]) -> SimulationResult`<br>`.run_to_csv(requests: Sequence[Request], destination: Path \| str \| TextIO) -> SimulationResult` | Validates requests (Rule 6) & unique `request_id`s, runs discrete-event simulation with LOOK scheduling, exact kinematics, seeded boarding/weights, full-car re-requests, and returns `SimulationResult` (writing `output.csv` in `run_to_csv`). |
| `FirstEligibleStubAllocator` | Implements `AllocatorProtocol` | Minimal first-eligible-elevator stub for standalone simulator testing. |
