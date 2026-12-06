# Data Model: Building Physics & Discrete-Event Simulator (`003-simulator`)

**Date**: 2026-12-06  
**Feature**: `003-simulator`  
**Spec**: [`spec.md`](spec.md)

---

## 1. `SimulatorOptions` (`options.py`)

Validated external simulation parameters (invalid values raise `ContractValidationError`).

| Field | Type | Default | Constraints |
| :--- | :--- | :--- | :--- |
| `SimulatorOptions.avg_person_weight_kg` | `float` | `75.0` | Finite non-bool number `> 0.0`. |
| `SimulatorOptions.weight_spread_ratio` | `float` | `0.5` | Finite non-bool number in `[0.0, 1.0)`. Passenger weights are sampled uniformly in `[avg * (1 - spread), avg * (1 + spread)]`. |
| `SimulatorOptions.max_re_requests_per_passenger` | `int` | `20` | Non-bool integer `>= 0`. Exceeding this cap on full-elevator retries raises `AllocationError`. |

---

## 2. Runtime Simulation Entities (`car.py` & `engine.py`)

### `CarStatus`
- `CarStatus = Literal["IDLE", "MOVING", "DOORS_OPENING", "DOORS_CLOSING"]`

### `PassengerRecord`
- `base_request_id: str` — Original `request_id` (used to form `<base_id>_retry<k>`).
- `request: Request` — Active `Request` (updated on re-request).
- `weight_kg: float` — Deterministic sampled weight (`kg`).
- `retry_count: int` — Number of full-elevator retries so far (`0` initially).

### `ElevatorCar`
Maintains physical state and LOOK schedule for one `Elevator`:
- `spec: Elevator`
- `status: CarStatus` (starts `"IDLE"`)
- `current_floor: int` (starts `spec.initial_floor`)
- `direction: int` (`-1`, `0`, or `+1`, starts `0`)
- `leg_start_floor: int`, `leg_target_floor: int`, `leg_start_time: float`, `leg_arrive_time: float`
- `waiting: list[PassengerRecord]` (assigned, not yet boarded)
- `onboard: list[PassengerRecord]` (currently inside cabin)
- **Key State Transitions**:
  - `IDLE` + new assignment: if next target is `current_floor` → `DOORS_OPENING`; else → `MOVING` (commits `leg_target_floor`).
  - `MOVING` + `ARRIVE_FLOOR` at `leg_arrive_time`: updates `current_floor = leg_target_floor` → `DOORS_OPENING` (`ARRIVE + door_open_s`).
  - `DOORS_OPENING` + `DOORS_OPENED`: logs `DROPOFF` (alighting) and `PICKUP` (boarding up to `max_persons` and `max_weight_kg`; unboarded passengers issue `<base_id>_retry<k>`), accumulates boarding/alighting durations → `DOORS_CLOSING` (`doors_opened_t + service_s + door_close_s`).
  - `DOORS_CLOSING` + `DOORS_CLOSED`: selects next LOOK stop; if any → `MOVING` (or `DOORS_OPENING` if a newly arrived passenger is waiting at `current_floor`); else `IDLE` (`direction = 0`).
- **Telemetry Projection**:
  - `floor_at(time_s, building_floors) -> int`: returns `current_floor` when not `MOVING`; when `MOVING`, computes continuous position via `position_at_time` and returns the last passed integer floor in `building_floors`.
  - `projected_queue() -> list[int]`: returns LOOK-ordered upcoming served stops (locking `leg_target_floor` at index `0` when `MOVING`).
  - `to_elevator_state(time_s, building_floors) -> ElevatorState`: builds validated `ElevatorState(elevator_id, time_s, floor, queue, persons=len(onboard), load_kg=round(sum(weights), 1))`.

### `SimulationResult`
- `events: list[OutputCsvRow]` — Chronologically sorted (`(time_s, request_id)`) simulation events.
- `metrics: SimulationMetrics` — Computed via `smart_elevator.contract.compute_metrics(events)`.
- `re_request_count: int` — Total full-elevator re-requests issued during the run.
