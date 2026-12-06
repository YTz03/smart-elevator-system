# Research & Technical Decisions: Allocation Algorithms & Benchmark Suite (`004-allocator`)

**Date**: 2026-12-06  
**Feature**: `004-allocator`  
**Spec**: [`spec.md`](spec.md)

---

## Decision 1: Self-Contained Pure Allocators (Zero Simulator/HTTP/GUI Coupling)

- **Decision**: `base.py`, `fcfs.py`, `scan.py`, and `smart_dd.py` import ONLY `smart_elevator.contract` and Python stdlib (`math`, `dataclasses`). `smart_dd.py` computes travel time using a small local `_estimate_travel_s` helper rather than importing `smart_elevator.simulator`. Only `benchmark.py` and `__main__.py` orchestrate `BuildingSimulator` + `generate_requests`.
- **Rationale**: Keeps the allocation algorithms 100% pure, portable to any classmate's simulator, and ready for `005-api` or future ESP32/microcontroller deployment without pulling simulator internals.
- **Alternatives considered**: Importing `simulator.kinematics` inside `smart_dd.py` (creates an unnecessary dependency from `allocator/` onto `simulator/`).

---

## Decision 2: Trajectory Insertion Cost for `SmartDestinationDispatchAllocator`

- **Decision**: Score each eligible elevator using a physics-based **Trajectory Insertion Cost**:
  1. Reconstruct the car's predicted LOOK stop timeline from `state.floor`, `state.queue`, and `Elevator` physical parameters (`max_speed_floors_per_s`, `acceleration_floors_per_s2`, `door_open_s`, `door_close_s`, `boarding_time_s.mean`), locking `queue[0]` when non-empty.
  2. Insert `(request.src, request.dst)` into the car's LOOK route (respecting `src` before `dst`, collapsing shared stops at `src` and `dst` without extra door cycles).
  3. Compute `new_passenger_journey_s` (predicted `DROPOFF - ASSIGN` for the new request) **plus** `marginal_delay_s` (extra delay added to all downstream stops already in `queue`) **plus** `capacity_penalty` (large penalty `500.0s` when `effective_persons >= max_persons` or `effective_load_kg > max_weight_kg`, and smooth load pressure above `70%` capacity).
- **Rationale**: Directly optimizes the Ex3 objective function (`DROPOFF - ASSIGN`) across all passengers, naturally groups compatible destinations onto the same car, leverages faster express cars (`Ariel Tower` `E2`), and avoids full-car re-requests.
- **Alternatives considered**: Fixed heuristic bonus/penalty points (less accurate across heterogeneous elevators with different speeds, door times, and capacities).

---

## Decision 3: Immediate Internal Projection & Safe `None` Telemetry

- **Decision**: Maintain a shared `BaseAllocator` base class that:
  - Copies `state.queue` defensively on `update_state(state)` and resets per-car pending-assignment counts since the last telemetry refresh.
  - Updates the chosen car's internal queue and pending-assignment count immediately inside `allocate(request)` per `CONTRACT.md` Section 10.
  - Treats `state.persons is None` as `0` and `state.load_kg is None` as `0.0` (while adding pending unrefreshed assignments), so classmates' simulators without weight/person sensors never crash.
- **Rationale**: Prevents bursty request streams from piling onto one elevator between `update_state` calls and guarantees `None`-safe operation.
- **Alternatives considered**: Requiring `persons` and `load_kg` (violates `CONTRACT.md` Section 8 where both are optional).

---

## Decision 4: Built-In Registry (`DEFAULT_ALGORITHM = "smart_dd"`) + Drop-In Plugins

- **Decision**: Provide `AlgorithmRegistry` pre-loaded with `"fcfs"`, `"scan"`, and `"smart_dd"`, setting `DEFAULT_ALGORITHM = "smart_dd"`. Support programmatic `register_algorithm` and optional `discover_plugin_algorithms(plugins_dir)` scanning `*.py` files. Wrap any external plugin that uses `configure(...)` instead of `init(...)` via a tiny compatibility adapter so friends'/Omer's `algorithms/*.py` files work seamlessly.
- **Rationale**: Defaults to the smart algorithm everywhere per user preference while making side-by-side comparison with baselines and external plugins effortless.
- **Alternatives considered**: Requiring manual `--algorithms` flag on every run (inconvenient for daily use).

---

## Decision 5: Headless Benchmark Runner & CLI (`python -m smart_elevator.allocator`)

- **Decision**: Implement `run_benchmark(config, requests, ...)` and `format_benchmark_table(entries)` in `benchmark.py`, plus `python -m smart_elevator.allocator` in `__main__.py` (defaulting to `smart_dd`, with `--algorithms a,b` or `--all`, optional `--requests <csv>` or auto-generation via `002-generator`, and optional `--plugins-dir`).
- **Rationale**: Gives one-command reproducible benchmarking for the final report and tests.
- **Alternatives considered**: Separate benchmark script outside the package (harder to test and reuse from `api/`/`gui/`).
