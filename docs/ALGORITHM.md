# Elevator Allocation Algorithms
## Smart Destination Dispatch (`smart_dd`) & Baselines

**Version:** 2.0  
**Module:** `src/smart_elevator/allocator/`  
**Default Algorithm:** `smart_dd` ([smart_dd.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/src/smart_elevator/allocator/algorithms/smart_dd.py))

---

## 1. Allocator Architecture & Lifecycle

Every allocator implements `BaseAllocator` ([base.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/src/smart_elevator/allocator/base.py)):

1. **`init(building: BuildingConfig, initial_states: list[ElevatorState])`** — Caches building geometry (`floor_heights_m`), per-elevator kinematic specs, served floor sets, and initial car states.
2. **`update_state(timestamp_s: float, states: list[ElevatorState])`** — Syncs current simulation timestamp and online car telemetry (`current_floor`, `direction`, `door_state`, `passengers_count`, `load_kg`). Missing (`None`) optional sensor fields are safely normalized via `_safe_persons` and `_safe_load_kg`.
3. **`allocate(request: PassengerRequest) -> AllocateResponse`** — Filters to Rule-8-eligible elevators (those serving both `src_floor` and `dst_floor`), scores each candidate, records the assignment in internal pending state (`_record_assignment`), and returns `AllocateResponse(request_id=..., elevator_id=...)`.

### Auto-Discovery (`registry.py`)
`AlgorithmRegistry` ([registry.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/src/smart_elevator/allocator/registry.py)) registers built-in algorithms (`smart_dd`, `fcfs`, `scan`), automatically discovers any drop-in `BaseAllocator` subclass placed in `src/smart_elevator/allocator/algorithms/`, and supports external Python entry points.

---

## 2. Smart Destination Dispatch (`smart_dd`)

`SmartDestinationDispatchAllocator` evaluates **Trajectory Insertion Cost** on a simulated LOOK stop queue (`insert_look_stops` in [base.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/src/smart_elevator/allocator/base.py)) for every eligible elevator $e$.

### 2.1 Candidate Trajectory Simulation
For each eligible car $e$:
1. Estimate the baseline completion schedule of its current LOOK stop queue (`baseline_stop_times`).
2. Clone the queue and insert `(request.src_floor, request.dst_floor)` using `insert_look_stops` so stops remain ordered along the car's active sweep direction before reversing.
3. Compute the new schedule with kinematic travel times, door open/close times, and boarding delays (`new_stop_times`, `pickup_time_s`, `dropoff_time_s`).

### 2.2 Cost Function
Each candidate elevator $e$ is scored by:

$$\text{Cost}(e) = T_{\text{journey}}(e) + 0.15 \cdot \Delta_{\text{marginal}}(e) + P_{\text{capacity}}(e) - B_{\text{shared}}(e)$$

Where:
- **$T_{\text{journey}}(e) = t_{\text{dropoff}}(e) - t_{\text{request}}$** — Expected total time (wait + ride) for the incoming passenger.
- **$\Delta_{\text{marginal}}(e)$** — Sum of extra delay added to already-queued stops on elevator $e$ (`0.15` weight balances system-wide fairness against individual latency).
- **$P_{\text{capacity}}(e)$** — Capacity & load-pressure penalty:
  - `+500.0 s` (`full_capacity_penalty_s`) if estimated onboard + pending occupancy reaches `max_persons` or weight ratio (`load_kg + pending_persons * 75.0 kg` over `max_weight_kg`) reaches `1.0`.
  - Smooth quadratic/linear pressure above `70%` load (`load_pressure_threshold = 0.7`, `load_pressure_weight_s = 15.0`) to avoid saturating one car when another car is lightly loaded.
- **$B_{\text{shared}}(e) = 4.0\text{ s}$** (`shared_bonus_s`) — Applied only when car $e$ already has `src_floor` or `dst_floor` scheduled in its current queue, encouraging destination grouping (co-riders sharing stops without extra door cycles) while still splitting passengers across idle cars when a dedicated car yields a faster total journey.

### 2.3 Why Two Same-Floor Passengers Can Be Split Across Idle Cars
When two passengers at the same floor request *different* destinations (e.g., `0 -> 1` and `0 -> 2`) while two idle elevators (`E1`, `E2`) are both available at floor `0`:
- Assigning both to `E2` forces `0 -> 2` to wait through `E2`'s extra door open/close and boarding cycle at floor `1` (**avg total `14.90 s`, max `18.72 s`**).
- Splitting them (`0 -> 1` on `E2`, `0 -> 2` on `E1`) delivers both non-stop (**avg total `11.51 s`, max `13.07 s`**).
- When two passengers share the *same* destination (or when one car is already committed and closer), `shared_bonus_s` + saved travel time naturally groups them into one car.

---

## 3. Baseline Algorithms

| Key | Class | File | Strategy |
|---|---|---|---|
| **`fcfs`** | `FCFSAllocator` | [fcfs.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/src/smart_elevator/allocator/algorithms/fcfs.py) | Picks the eligible elevator with the earliest estimated completion/pickup queue time, ignoring marginal delay on existing passengers and destination grouping. |
| **`scan`** | `SCANAllocator` | [scan.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/src/smart_elevator/allocator/algorithms/scan.py) | Classic directional elevator sweep: prefers cars already moving toward `src_floor` in the passenger's requested travel direction, falling back by directional distance and queue depth. |

---

## 4. Verified Benchmark Results (`seed = 42`)

Measured via `SimulatorEngine` + `compute_metrics` (`avg_total_time_s`, lower is better):

| Scenario | Traffic | `smart_dd` | `fcfs` | `scan` |
|---|---|---|---|---|
| **Ariel Tower** | 50 req / 120 s (uniform) | **130.51 s** | 133.85 s | 174.14 s |
| **Ariel Tower** | 20 req / 30 s (uniform) | **95.47 s** | 98.90 s | 101.36 s |
| **3-Car Office** | 60 req / 60 s (uniform) | **124.42 s** | 149.81 s | 140.61 s |

Reproduce anytime with the built-in benchmark CLI:
```bash
docker compose exec -T dev uv run python -m smart_elevator.allocator
```
