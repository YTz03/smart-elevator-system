# Implementation Plan: Allocation Algorithms & Benchmark Suite

**Branch**: `004-allocator` | **Date**: 2026-12-06 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/004-allocator/spec.md`

## Summary

Implement `smart_elevator.allocator` with pure, contract-compliant online allocation algorithms—**FCFS (`fcfs`)**, **SCAN (`scan`)**, and **Smart Destination-Dispatch (`smart_dd`, default)** using Trajectory Insertion Cost—alongside a pluggable `AlgorithmRegistry` (with optional drop-in plugin folder discovery), a headless `run_benchmark` runner, and a `python -m smart_elevator.allocator` CLI. Core allocator modules depend strictly on `smart_elevator.contract` with zero HTTP, simulator, or GUI imports.

## Technical Context

**Language/Version**: Python 3.12 (inside `smart-elevator-dev` Docker container)  
**Primary Dependencies**: `smart_elevator.contract` (core allocators); `smart_elevator.generator` + `smart_elevator.simulator` (orchestrated only inside `benchmark.py` / `__main__.py`); Python stdlib (`math`, `dataclasses`, `importlib.util`, `inspect`, `argparse`)  
**Storage**: Optional CLI input `requests.csv` / `config.json`  
**Testing**: `pytest>=8.3,<9` + `ruff>=0.7` (executed strictly inside `smart-elevator-dev`)  
**Target Platform**: Linux Docker container (`python:3.12-slim`)  
**Project Type**: Pure Python domain library + benchmark CLI (`smart_elevator.allocator`)  
**Performance Goals**: Sub-millisecond `allocate(Request)` decisions; sub-second multi-algorithm benchmark runs  
**Constraints**: Zero HTTP/web/GUI dependencies; pure allocator modules import zero simulator internals; `smart_dd` is default everywhere  
**Scale/Scope**: `src/smart_elevator/allocator/` (`base.py`, `algorithms/` with `fcfs.py`, `scan.py`, `smart_dd.py`, `registry.py`, `benchmark.py`, `__main__.py`, `__init__.py`) and `tests/allocator/`

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle / Gate | Pre-Design | Post-Design | Notes |
| :--- | :--- | :--- | :--- |
| **I. Strict Shared Contract Compliance** | PASS | PASS | Pure `init`, `update_state`, `allocate`; Rule 8 enforced; `None`-safe optional telemetry. |
| **II. Clean Component Isolation & Open API** | PASS | PASS | Core allocators import only `contract/`; zero HTTP/GUI deps; only `benchmark.py` runs `simulator`. |
| **III. Docker-Only Execution Environment** | PASS | PASS | All `pytest`, `ruff`, and CLI checks execute inside `smart-elevator-dev`. |
| **IV. Determinism & Exact Kinematics** | PASS | PASS | 100% deterministic scoring & tie-breaking; `smart_dd` models exact `CONTRACT.md` kinematics. |
| **V. Component-by-Component Verification** | PASS | PASS | Benchmarks `smart_dd` against `fcfs` and `scan` on total journey time (`DROPOFF - ASSIGN`). |
| **Mandatory 6-Step Spec-Kit Cycle** | PASS | PASS | Executed `/speckit-specify` → `/speckit-clarify` → `/speckit-plan`; next `/speckit-tasks` → `/speckit-analyze` → `/speckit-implement`. |

## Project Structure

### Documentation (this feature)

```text
specs/004-allocator/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── checklists/
│   └── requirements.md
├── contracts/
│   └── public-api.md
└── tasks.md
```

### Source Code (repository root)

```text
src/smart_elevator/allocator/
├── __init__.py                  # Public exports (DEFAULT_ALGORITHM = "smart_dd")
├── base.py                      # BaseAllocator (Rule 8 filtering, None-safe telemetry, init checks)
├── algorithms/
│   ├── __init__.py              # Exports FCFSAllocator, SCANAllocator, SmartDestinationDispatchAllocator
│   ├── fcfs.py                  # FCFSAllocator (shortest queue baseline)
│   ├── scan.py                  # SCANAllocator (directional nearest-car baseline)
│   └── smart_dd.py              # SmartDestinationDispatchAllocator (Trajectory Insertion Cost)
├── registry.py                  # AlgorithmRegistry & automatic algorithms/ + plugin discovery
├── benchmark.py                 # BenchmarkEntry, run_benchmark, format_benchmark_table
└── __main__.py                  # CLI entry point (python -m smart_elevator.allocator)

tests/allocator/
├── __init__.py
├── test_allocators.py           # FCFS, SCAN, Smart DD unit tests, Rule 8, None sensors, Smart DD > baselines
├── test_registry.py             # Default smart_dd, registration, drop-in plugin discovery, isolation
└── test_benchmark_and_cli.py    # Headless benchmark determinism, table formatting, CLI tests
```

**Structure Decision**: Keep pure allocation algorithms (`base`, `fcfs`, `scan`, `smart_dd`) completely decoupled from `simulator` and `generator`, while placing multi-algorithm orchestration cleanly in `benchmark.py` and `__main__.py`.

## Complexity Tracking

No Constitution violations — no complexity exceptions required.
