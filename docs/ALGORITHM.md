# Elevator Allocation Algorithms
## Smart Destination Dispatch (`smart_dd`) & Baselines

**Version:** 3.0  
**Module:** `src/smart_elevator/allocator/`  
**Default Algorithm:** `smart_dd` ([smart_dd.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/src/smart_elevator/allocator/algorithms/smart_dd.py))  
**Edge Port:** [smart_dd_esp.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/esp32/smart_dd_esp.py) (zero-dependency MicroPython for ESP32-C6)

---

## 1. Allocator Architecture & Lifecycle

Every allocator implements `BaseAllocator` ([base.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/src/smart_elevator/allocator/base.py)):

1. **`init(config: SimulationConfig)`** — Caches building geometry, per-elevator kinematic specs, served floor sets, and initial car states.
2. **`update_state(state: ElevatorState)`** — Syncs live car telemetry (`time_s`, `floor`, `queue`, optional `persons`, `load_kg`). Missing (`None`) optional sensor fields are safely normalized via `_safe_persons` and `_safe_load_kg`.
3. **`allocate(request: Request) -> Response`** — Filters to Rule-8-eligible elevators (those serving both `src` and `dst`), scores each candidate, records the assignment in internal state (`_record_assignment`), and returns `Response(request_id=..., elevator_id=...)`.

### Auto-Discovery (`registry.py`)
`AlgorithmRegistry` ([registry.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/src/smart_elevator/allocator/registry.py)) registers built-in algorithms (`smart_dd`, `fcfs`, `scan`), supports programmatic `register_algorithm()`, and automatically discovers drop-in `*.py` allocator plugins in `src/smart_elevator/allocator/algorithms/` or an optional `--plugins-dir` (supporting `init` or `configure`).

---

## 2. Smart Destination Dispatch (`smart_dd` v3)

`SmartDestinationDispatchAllocator` evaluates **Passenger-Level Multi-Wave Trajectory Simulation** on every eligible elevator $e$.

### 2.1 Passenger-Level State Reconciliation
Because `update_state()` reports `persons = len(car.onboard)` (excluding waiting passengers already assigned to that car), `SmartDestinationDispatchAllocator` tracks:
- **`_waiting[eid]`** — Assigned `(src, dst)` pairs not yet picked up, reconciled across `update_state()` by detecting serviced floors (including when a floor re-appears later in `queue`), even when `persons` / `load_kg` are omitted (`None`).
- **`_onboard_dsts[eid]`** — Tracked destinations of onboard passengers, reconciled against `state.persons` (or capped at `elev.max_persons` when `persons is None`).

### 2.2 Multi-Wave LOOK Trajectory Simulation (`_simulate_trajectory`)
For each eligible car $e$, `_simulate_trajectory` simulates the virtual LOOK sweep (`_pick_look_next`) before and after inserting `(request.src, request.dst)`:
1. Locks `queue[0]` when the car is mid-leg (`queue[0] != floor`).
2. Computes exact CONTRACT.md Section 7 symmetric kinematics (`_estimate_travel_s`), `door_open_s`, `door_close_s`, and exact per-passenger alighting/boarding action counts (`boarding_time_s.mean`).
3. Enforces `max_persons` and `max_weight_kg` (using `assumed_person_weight_kg * weight_safety_factor`) along the simulated trajectory—keeping overflow passengers in `v_waiting` so wave-2 wait times are modeled directly.

### 2.3 Cost Function & Tunable Parameters
Each candidate elevator $e$ is scored by:

$$\text{Cost}(e) = T_{\text{journey}}(e) + w_m \cdot \Delta_{\text{marginal}}(e) + w_k \cdot \Delta_{\text{makespan}}(e) + P_{\text{capacity}}(e) + P_{\text{sector}}(e) + P_{\text{zone}}(e)$$

| Parameter | Default | Description |
|---|---|---|
| `full_capacity_penalty_s` | `500.0` | Overflow penalty when an assignment causes a car to exceed `max_persons` or `max_weight_kg` (scaled down to `0.20x` during full peak-regime sectoring to preserve zone isolation). |
| `load_pressure_threshold` | `0.7` | Load/occupancy ratio threshold above which smooth pressure applies. |
| `load_pressure_weight_s` | `15.0` | Multiplier for excess load ratio above `load_pressure_threshold`. |
| `assumed_person_weight_kg` | `75.0` | Assumed weight per pending passenger. |
| `weight_safety_factor` | `1.05` | Safety multiplier applied to `assumed_person_weight_kg` for weight-limit checks. |
| `marginal_delay_weight` ($w_m$) | `0.40` | Weight on added dropoff delay to existing tracked passengers. |
| `makespan_weight` ($w_k$) | `0.35` | Weight on added trajectory completion time (`new_end - old_end`). |
| `up_peak_sector_penalty_s` | `300.0` | Adaptive destination-band mismatch penalty during concentrated origin bursts (`up_peak`). |
| `down_peak_sector_penalty_s` | `300.0` | Adaptive origin-band mismatch penalty during concentrated destination bursts (`down_peak`). |
| `zone_scarcity_weight_s` | `12.0` | Opportunity cost for tying up an elevator that exclusively serves floors other cars cannot reach. |

### 2.4 Why Two Same-Floor Passengers Can Be Split Across Idle Cars
When two passengers at the same floor request *different* destinations (e.g., `0 -> 1` and `0 -> 2`) while two idle elevators (`E1`, `E2`) are both available at floor `0`:
- Assigning both to `E1` forces `0 -> 2` to wait through `E1`'s extra door open/close and boarding cycle at floor `1`, increasing both `T_journey` and `marginal_delay`.
- Splitting them (`0 -> 1` on `E1`, `0 -> 2` on `E2`) delivers both non-stop with zero intermediate door delay.
- When two passengers share the same destination—or when a car is already committed and closer—the trajectory simulation naturally batches them while respecting `max_persons` and `max_weight_kg`.

---

## 3. Baseline Algorithms

| Key | Class | File | Strategy |
|---|---|---|---|
| **`fcfs`** | `FCFSAllocator` | [fcfs.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/src/smart_elevator/allocator/algorithms/fcfs.py) | Picks the eligible elevator with the shortest active queue, breaking ties by distance to `src`. |
| **`scan`** | `SCANAllocator` | [scan.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/src/smart_elevator/allocator/algorithms/scan.py) | Classic directional elevator sweep: prefers cars already moving toward `src` in the passenger's requested travel direction, falling back by directional distance and queue depth. |

---

## 4. Verified Benchmark Results

### 4.1 Built-in Seed-42 Benchmarks (`avg_total_time_s`, lower is better)
| Scenario | Traffic | `smart_dd` | `fcfs` | `scan` |
|---|---|---|---|---|
| **Ariel Tower** | 50 req / 120 s (uniform) | **117.86 s** (`0` retries) | 133.85 s (`0` retries) | 174.14 s (`2` retries) |
| **Ariel Tower** | 20 req / 30 s (uniform) | **95.47 s** (`0` retries) | 98.90 s (`0` retries) | 101.36 s (`0` retries) |
| **3-Car Office** | 60 req / 60 s (uniform) | **127.79 s** (`0` retries) | 149.81 s (`1` retry) | 140.61 s (`1` retry) |

### 4.2 14-Scenario Held-Out Multi-Seed Evaluation (`seeds 11..20`, True End-to-End `final DROPOFF - initial ASSIGN`)
- **Overall Mean across 14 scenarios** (light, normal, heavy, up-peak, down-peak, interfloor, heterogeneous express+local, 6-car 30F highrise):
  - **`smart_dd`:** **`157.77 s`** (`15.8` avg retries) — **wins all 14/14 scenarios**
  - **`fcfs`:** `180.36 s` (`smart_dd` is **12.5% faster**)
  - **`scan`:** `206.87 s` (`smart_dd` is **23.7% faster**)
- **30-Passenger Lobby Burst** (`0 -> 10` in `1.5 s`, two 13-person cars at floor `0`): `smart_dd` splits **`15 / 15`** with **`4` retries** (minimum possible for 30 riders on 26 total seats).

Reproduce anytime with the built-in benchmark CLI:
```bash
docker compose exec -T dev uv run python -m smart_elevator.allocator --config data/example.config.json --all --num-requests 50 --duration-s 120
```

---

## 5. ESP32-C6 MicroPython Edge Port

[smart_dd_esp.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/esp32/smart_dd_esp.py) implements the exact same `smart_dd` v3 algorithm with zero external dependencies (plain `dict`/`list`/`set`/`math`) for `ESP32-C6-WROOM-1` MicroPython `v1.29.0`. Parity tests in [test_esp32_allocator.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/tests/esp32/test_esp32_allocator.py) verify **100% identical** event sequences and metrics against `SmartDestinationDispatchAllocator`.
