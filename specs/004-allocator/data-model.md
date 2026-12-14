# Data Model: Allocation Algorithms & Benchmark Suite (`004-allocator`)

**Date**: 2026-12-06  
**Feature**: `004-allocator`  
**Spec**: [`spec.md`](spec.md)

---

## 1. Constants & Base Allocator (`base.py`)

- `DEFAULT_ALGORITHM: str = "smart_dd"`
- `BaseAllocator`:
  - `_config: SimulationConfig | None` (initialized via `init(config)`)
  - `_states: dict[str, ElevatorState]` (defensive copy of `queue` per elevator)
  - `_pending_counts: dict[str, int]` (assignments made since last `update_state` for that elevator)
  - Helpers:
    - `_require_initialized() -> SimulationConfig` (raises `AllocationError` if not initialized)
    - `_eligible_elevators(request: Request) -> list[Elevator]` (raises `AllocationError` if empty)
    - `_safe_persons(state: ElevatorState) -> int` (`state.persons or 0`)
    - `_safe_load_kg(state: ElevatorState) -> float` (`float(state.load_kg or 0.0)`)

---

## 2. Built-In Allocators (`fcfs.py`, `scan.py`, `smart_dd.py`)

### `FCFSAllocator` (`ALGORITHM_KEY = "fcfs"`, `ALGORITHM_NAME = "FCFS (Shortest Queue)"`)
- Scores each eligible elevator by `(len(state.queue), abs(state.floor - request.src), index)`.
- Appends `request.src` and `request.dst` (if not already last) to internal `state.queue`.

### `SCANAllocator` (`ALGORITHM_KEY = "scan"`, `ALGORITHM_NAME = "SCAN (Directional Nearest-Car)"`)
- Determines current sweep direction from `state.floor` and `state.queue[0]` (`+1`, `-1`, or `0` idle).
- Estimates directional sweep distance to `request.src` (ahead in current direction vs. reversing at extreme stop in queue vs. opposite direction) and breaks ties by queue length and index.
- Inserts `(request.src, request.dst)` into internal LOOK-ordered `state.queue`.

### `SmartDestinationDispatchAllocator` (`ALGORITHM_KEY = "smart_dd"`, `ALGORITHM_NAME = "Smart DD (Trajectory Cost)"`)
Validated configuration parameters (invalid values raise `ContractValidationError`):

| Field | Type | Default | Constraints |
| :--- | :--- | :--- | :--- |
| `SmartDestinationDispatchAllocator.full_capacity_penalty_s` | `float` | `500.0` | Finite non-bool number `>= 0.0`. Added when an assignment causes a car to exceed `max_persons` or `max_weight_kg`. |
| `SmartDestinationDispatchAllocator.load_pressure_threshold` | `float` | `0.7` | Finite non-bool number in `[0.0, 1.0]`. Threshold above which soft load penalty applies. |
| `SmartDestinationDispatchAllocator.load_pressure_weight_s` | `float` | `15.0` | Finite non-bool number `>= 0.0`. Multiplier for excess load ratio above `load_pressure_threshold`. |
| `SmartDestinationDispatchAllocator.assumed_person_weight_kg` | `float` | `75.0` | Finite non-bool number `> 0.0`. Assumed weight for pending unassigned-telemetry passengers. |
| `SmartDestinationDispatchAllocator.marginal_delay_weight` | `float` | `0.40` | Finite non-bool number `>= 0.0`. Weight on added dropoff delay to existing tracked passengers. |
| `SmartDestinationDispatchAllocator.makespan_weight` | `float` | `0.35` | Finite non-bool number `>= 0.0`. Weight on added trajectory completion time (`new_end - old_end`). |
| `SmartDestinationDispatchAllocator.up_peak_sector_penalty_s` | `float` | `300.0` | Finite non-bool number `>= 0.0`. Destination-band mismatch penalty during concentrated origin bursts. |
| `SmartDestinationDispatchAllocator.down_peak_sector_penalty_s` | `float` | `300.0` | Finite non-bool number `>= 0.0`. Origin-band mismatch penalty during concentrated destination bursts. |
| `SmartDestinationDispatchAllocator.zone_scarcity_weight_s` | `float` | `12.0` | Finite non-bool number `>= 0.0`. Opportunity cost for tying up exclusive-floor elevators. |
| `SmartDestinationDispatchAllocator.weight_safety_factor` | `float` | `1.05` | Finite non-bool number `> 0.0`. Safety factor applied to `assumed_person_weight_kg` in trajectory capacity checks. |

Internal passenger & regime tracking state:
- `_waiting: dict[str, list[tuple[int, int]]]` — Assigned `(src, dst)` pairs awaiting pickup per elevator.
- `_onboard_dsts: dict[str, list[int]]` — Tracked onboard destinations reconciled across `update_state()`.
- `_prev_state: dict[str, ElevatorState]` — Previous telemetry snapshot for detecting serviced stops.
- `_served_bounds: dict[str, tuple[int, int]]` and `_exclusive_ratios: dict[str, float]` — Precomputed building coverage metadata.
- `_recent_reqs: deque[tuple[float, int, int]]` — Sliding `20.0 s` window for peak-regime detection.

---

## 3. Registry & Benchmark Entities (`registry.py`, `benchmark.py`)

### `AlgorithmEntry`
- `key: str` (normalized lowercase identifier, e.g. `"smart_dd"`)
- `display_name: str`
- `factory: Callable[[], AllocatorProtocol]`

### `AlgorithmRegistry`
- Pre-populated with `"fcfs"`, `"scan"`, `"smart_dd"`.
- `default_key: str = "smart_dd"`.

### `BenchmarkEntry`
- `BenchmarkEntry.algorithm: str` — Registry key or plugin name.
- `BenchmarkEntry.display_name: str` — Human-readable algorithm label.
- `BenchmarkEntry.metrics: SimulationMetrics` — Exact `001-contract` metrics from `BuildingSimulator`.
- `BenchmarkEntry.re_request_count: int` — Full-elevator retry count from `SimulationResult`.
