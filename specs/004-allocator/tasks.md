---

description: "Task list for Allocation Algorithms & Benchmark Suite (004-allocator)"
---

# Tasks: Allocation Algorithms & Benchmark Suite

**Input**: Design documents from `/specs/004-allocator/`

**Prerequisites**: `plan.md`, `spec.md`, `research.md`, `data-model.md`, `contracts/public-api.md`, `quickstart.md`

**Tests**: Included per Constitution Principle V (Component-by-Component Verification).

## Format: `[ID] [P?] [Story] Description`

---

## Phase 1: Setup

- [X] T001 Create allocator test package initializer in `tests/allocator/__init__.py`

---

## Phase 2: Foundational (Shared Allocator Base)

- [X] T002 Implement `DEFAULT_ALGORITHM` and `BaseAllocator` (`BaseAllocator._config`, `BaseAllocator._states`, `BaseAllocator._pending_counts`, `init`, `update_state`, `allocate`, `_eligible_elevators`, `_safe_persons`, `_safe_load_kg`) with Rule 8 eligibility checks, `AllocationError` guards, and `None`-safe telemetry per `specs/004-allocator/data-model.md` in `src/smart_elevator/allocator/base.py`

**Checkpoint**: Shared contract-compliant allocator foundation ready.

---

## Phase 3: User Story 1 - Baseline Allocators: FCFS & SCAN (Priority: P1)

**Goal**: Provide pure `FCFSAllocator` and `SCANAllocator` baselines strictly honoring Rule 8 and immediate internal queue updates.

**Independent Test**: Verify Rule 8 compliance, `None`-safe telemetry, rapid burst updates, and deterministic behavior across `Ariel Tower` and standard buildings.

- [X] T003 [P] [US1] Implement `FCFSAllocator` (`ALGORITHM_KEY = "fcfs"`, shortest-queue + distance tie-break + immediate internal queue update) per `specs/004-allocator/data-model.md` in `src/smart_elevator/allocator/algorithms/fcfs.py` (depends on T002)
- [X] T004 [P] [US1] Implement `SCANAllocator` (`ALGORITHM_KEY = "scan"`, directional sweep distance + immediate LOOK internal queue update) per `specs/004-allocator/data-model.md` in `src/smart_elevator/allocator/algorithms/scan.py` (depends on T002)

**Checkpoint**: Baselines ready.

---

## Phase 4: User Story 2 - Smart Destination-Dispatch Optimizer (Priority: P1) 🎯 MVP

**Goal**: Minimize total passenger journey time (`DROPOFF - ASSIGN`) via Trajectory Insertion Cost scoring.

**Independent Test**: Run `SmartDestinationDispatchAllocator` against `FCFSAllocator` and `SCANAllocator` in `003-simulator` and verify lower average `DROPOFF - ASSIGN`.

- [X] T005 [US2] Implement `SmartDestinationDispatchAllocator` (`ALGORITHM_KEY = "smart_dd"`, citing `SmartDestinationDispatchAllocator.full_capacity_penalty_s`, `SmartDestinationDispatchAllocator.load_pressure_threshold`, `SmartDestinationDispatchAllocator.load_pressure_weight_s`, `SmartDestinationDispatchAllocator.assumed_person_weight_kg`) with Trajectory Insertion Cost scoring (local exact kinematics, LOOK route insertion, marginal delay to existing stops, capacity & load penalties) per `specs/004-allocator/data-model.md` in `src/smart_elevator/allocator/algorithms/smart_dd.py` (depends on T002)
- [X] T006 [US2] Add unit & simulator-backed tests for `FCFSAllocator`, `SCANAllocator`, and `SmartDestinationDispatchAllocator` (Rule 8, zoned/express `Ariel Tower`, `None` sensors, rapid bursts without `update_state`, all-cars-full fallback, uninitialized `AllocationError`, determinism, Smart DD beating baselines on `DROPOFF - ASSIGN`, zero HTTP/GUI/simulator imports in core allocators) in `tests/allocator/test_allocators.py` (depends on T003, T004, T005)

**Checkpoint**: Smart DD and all pure allocators independently verified.

---

## Phase 5: User Story 3 - Pluggable Registry, Headless Benchmark & CLI (Priority: P2)

**Goal**: Provide algorithm discovery/registry (defaulting to `smart_dd` and supporting drop-in plugins), headless `run_benchmark`, and `python -m smart_elevator.allocator` CLI.

**Independent Test**: Discover built-ins and drop-in plugins, run `run_benchmark` and CLI (default `smart_dd` and `--all`), and verify deterministic comparison outputs.

- [X] T007 [P] [US3] Implement `AlgorithmEntry` (`AlgorithmEntry.key`, `AlgorithmEntry.display_name`, `AlgorithmEntry.factory`), `AlgorithmRegistry` (`AlgorithmRegistry.default_key`), `discover_plugin_algorithms` (supporting `init` and `configure` plugins, gracefully handling missing dirs/non-plugin files), `register_algorithm`, `list_algorithms`, and `create_allocator` (defaulting to `"smart_dd"`) per `specs/004-allocator/data-model.md` and `specs/004-allocator/contracts/public-api.md` in `src/smart_elevator/allocator/registry.py` (depends on T003, T004, T005)
- [X] T008 [P] [US3] Implement `BenchmarkEntry` (`BenchmarkEntry.algorithm`, `BenchmarkEntry.display_name`, `BenchmarkEntry.metrics`, `BenchmarkEntry.re_request_count`), `run_benchmark` (defaulting to `[DEFAULT_ALGORITHM]`), and `format_benchmark_table` per `specs/004-allocator/data-model.md` and `specs/004-allocator/contracts/public-api.md` in `src/smart_elevator/allocator/benchmark.py` (depends on T007)
- [X] T009 [US3] Implement `argparse` CLI `main` (`--config`, `--requests`, `--algorithms`, `--all`, `--plugins-dir`, `--num-requests`, `--duration-s`, `--arrival-mode`, defaulting to `smart_dd`) in `src/smart_elevator/allocator/__main__.py` and wire sorted `__all__` public exports in `src/smart_elevator/allocator/__init__.py` (depends on T008)
- [X] T010 [P] [US3] Add registry and drop-in plugin discovery tests (default `smart_dd`, custom registration, `init` & `configure` plugins, missing/invalid plugin files, unknown algorithm `AllocationError`) in `tests/allocator/test_registry.py` (depends on T007)
- [X] T011 [P] [US3] Add benchmark and CLI tests (deterministic side-by-side results, `format_benchmark_table`, CLI default `smart_dd`, CLI `--all`, CLI `--requests`, error exit code) in `tests/allocator/test_benchmark_and_cli.py` (depends on T009)

**Checkpoint**: Registry, benchmarks, and CLI complete.

---

## Phase 6: Verification (Docker Gate)

- [X] T012 Run `uv run pytest -v`, `uv run ruff check src/smart_elevator/allocator tests/allocator`, and CLI smoke benchmarks (default `smart_dd` and `--all`) inside `smart-elevator-dev` Docker container per `specs/004-allocator/quickstart.md` (depends on T006, T010, T011)

---

## Phase 7: Optimality Audit & v3 Enhancements (2026-12-09)

- [X] T013 Upgrade `SmartDestinationDispatchAllocator` in `src/smart_elevator/allocator/algorithms/smart_dd.py` with passenger-level `_waiting`/`_onboard_dsts` reconciliation, multi-wave LOOK trajectory simulation (`_simulate_trajectory`), `marginal_delay_weight` + `makespan_weight`, adaptive up/down-peak sectoring, and exclusive-floor scarcity
- [X] T014 Add trajectory-model accuracy, 30-passenger burst capacity (with and without `persons` telemetry), and 5-regime held-out optimality tests in `tests/allocator/test_allocators.py`
- [X] T015 Verify 70/70 pytest tests, `ruff check`, and 14-scenario 10-seed held-out benchmarks (`-12.5%` vs `fcfs`, `-23.7%` vs `scan`, 14/14 wins)
