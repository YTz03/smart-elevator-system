# Implementation Plan: Building Physics & Discrete-Event Simulator

**Branch**: `003-simulator` | **Date**: 2026-12-06 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/003-simulator/spec.md`

## Summary

Implement `smart_elevator.simulator` as a pure, deterministic, discrete-event (`heapq`) building physics engine strictly conforming to `CONTRACT.md`. It runs a chronological simulation clock from `t = 0.0`, tracks exact symmetric acceleration/deceleration kinematics (`travel_time_s`, `position_at_time`), schedules stops per elevator with directional **LOOK** (locking committed legs during motion), samples passenger weights and clamped-normal boarding/alighting durations from `SimulationConfig.seed`, enforces `max_persons` and `max_weight_kg` with `<base_id>_retry<k>` full-elevator re-requests, communicates strictly through `AllocatorProtocol` (`init`, `update_state`, `allocate`) with `ValidatingAllocatorAdapter`, and outputs `OutputCsvRow` events, `output.csv`, and `SimulationMetrics`.

## Technical Context

**Language/Version**: Python 3.12 (inside `smart-elevator-dev` Docker container)  
**Primary Dependencies**: `smart_elevator.contract`, Python stdlib (`heapq`, `math`, `random`, `dataclasses`, `pathlib`, `typing`)  
**Storage**: UTF-8 `output.csv` via `smart_elevator.contract.write_output_csv`  
**Testing**: `pytest>=8.3,<9` + `ruff>=0.7` (executed strictly inside `smart-elevator-dev`)  
**Target Platform**: Linux Docker container (`python:3.12-slim`)  
**Project Type**: Pure Python domain library (`smart_elevator.simulator`)  
**Performance Goals**: Sub-second execution for multi-hundred-request simulations  
**Constraints**: Zero HTTP/web/GUI dependencies; zero concrete allocator imports; exact `CONTRACT.md` kinematics with zero uncontracted noise  
**Scale/Scope**: `src/smart_elevator/simulator/` (`protocol.py`, `options.py`, `kinematics.py`, `car.py`, `engine.py`, `stub.py`, `__init__.py`) and `tests/simulator/`

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle / Gate | Pre-Design | Post-Design | Notes |
| :--- | :--- | :--- | :--- |
| **I. Strict Shared Contract Compliance** | PASS | PASS | Validates `Request` (Rule 6), `ElevatorState`, `Response` (Rule 8), and writes `output.csv`. |
| **II. Clean Component Isolation & Open API** | PASS | PASS | Communicates strictly via `AllocatorProtocol` (`init`, `update_state`, `allocate`); zero HTTP/GUI/concrete-allocator deps. |
| **III. Docker-Only Execution Environment** | PASS | PASS | All `pytest` and `ruff` checks execute inside `smart-elevator-dev`. |
| **IV. Determinism & Exact Kinematics** | PASS | PASS | Exact trapezoidal/triangular kinematics, seeded RNG weights/boarding, and full-car re-requests. |
| **V. Component-by-Component Verification** | PASS | PASS | Dedicated tests for kinematics, LOOK scheduling, capacity/re-requests, and determinism before `004-allocator`. |
| **Mandatory 6-Step Spec-Kit Cycle** | PASS | PASS | Executed `/speckit-specify` → `/speckit-clarify` → `/speckit-plan`; next `/speckit-tasks` → `/speckit-analyze` → `/speckit-implement`. |

## Project Structure

### Documentation (this feature)

```text
specs/003-simulator/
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
src/smart_elevator/simulator/
├── __init__.py                  # Public exports
├── protocol.py                  # AllocatorProtocol & ValidatingAllocatorAdapter
├── options.py                   # Validated SimulatorOptions
├── kinematics.py                # Exact CONTRACT.md Section 7 travel_time_s & position_at_time
├── car.py                       # ElevatorCar state machine, LOOK scheduler, live ElevatorState projection
├── engine.py                    # BuildingSimulator discrete-event loop & SimulationResult
└── stub.py                      # FirstEligibleStubAllocator for standalone testing

tests/simulator/
├── __init__.py
├── test_kinematics.py           # Triangular/trapezoidal travel time & mid-leg position tests
├── test_look_car.py             # LOOK stop ordering, committed leg, express transit floor tests
└── test_engine.py               # Online discrete-event loop, capacity re-requests, output.csv, determinism
```

**Structure Decision**: Clean separation of concerns across kinematics (`kinematics.py`), per-car state & LOOK scheduling (`car.py`), discrete-event orchestration (`engine.py`), and contract-enforcing allocator boundary (`protocol.py`).

## Complexity Tracking

No Constitution violations — no complexity exceptions required.
