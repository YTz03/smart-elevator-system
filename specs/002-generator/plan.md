# Implementation Plan: Deterministic Request Auto-Generator

**Branch**: `002-generator` | **Date**: 2026-12-06 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/002-generator/spec.md`

## Summary

Implement `smart_elevator.generator` to deterministically synthesize `CONTRACT.md`-compliant destination-dispatch `Request` streams and `requests.csv` files from any validated `SimulationConfig`. It uses `random.Random(config.seed)`, guarantees Rule 6 reachability even on zoned/express buildings, supports configurable `num_requests` (falling back to `min(100, occupants)` or `50`), `duration_s` (`[0.5, duration_s]` default), `"uniform"` and `"poisson"` arrival timing, 50% lobby / 50% inter-floor traffic, and provides both a Python library API and `python -m smart_elevator.generator` CLI.

## Technical Context

**Language/Version**: Python 3.12 (inside `smart-elevator-dev` Docker container)  
**Primary Dependencies**: `smart_elevator.contract`, Python stdlib (`random`, `argparse`, `math`, `pathlib`, `dataclasses`, `sys`)  
**Storage**: UTF-8 `requests.csv` via `smart_elevator.contract.write_requests_csv`  
**Testing**: `pytest>=8.3,<9` + `ruff>=0.7` (executed strictly inside `smart-elevator-dev`)  
**Target Platform**: Linux Docker container (`python:3.12-slim`)  
**Project Type**: Pure Python domain library + CLI (`smart_elevator.generator`)  
**Performance Goals**: Instant generation for workloads up to thousands of requests  
**Constraints**: Zero HTTP/web/GUI dependencies; zero simulator/allocator imports; `config.json` remains unmodified  
**Scale/Scope**: `src/smart_elevator/generator/` (`options.py`, `engine.py`, `__main__.py`, `__init__.py`) and `tests/generator/`

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle / Gate | Pre-Design | Post-Design | Notes |
| :--- | :--- | :--- | :--- |
| **I. Strict Shared Contract Compliance** | PASS | PASS | Consumes `SimulationConfig` without extra keys; outputs Rule-6-valid `Request` & `requests.csv`. |
| **II. Clean Component Isolation & Open API** | PASS | PASS | Depends only on `contract/`; zero HTTP, simulator, allocator, or GUI imports. |
| **III. Docker-Only Execution Environment** | PASS | PASS | All `pytest`, `ruff`, and CLI checks run inside `smart-elevator-dev`. |
| **IV. Determinism & Exact Kinematics** | PASS | PASS | Local `random.Random(config.seed)` guarantees 100% deterministic output. |
| **V. Component-by-Component Verification** | PASS | PASS | Dedicated unit + CLI tests in `tests/generator/` pass before `003-simulator`. |
| **Mandatory 6-Step Spec-Kit Cycle** | PASS | PASS | Executed `/speckit-specify` → `/speckit-clarify` → `/speckit-plan`; next `/speckit-tasks` → `/speckit-analyze` → `/speckit-implement`. |

## Project Structure

### Documentation (this feature)

```text
specs/002-generator/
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
src/smart_elevator/generator/
├── __init__.py                  # Public exports
├── options.py                   # ArrivalMode & validated GeneratorOptions
├── engine.py                    # resolve_request_count, generate_requests, generate_requests_to_csv
└── __main__.py                  # CLI entry point (python -m smart_elevator.generator)

tests/generator/
├── __init__.py
├── test_generator.py            # Determinism, Rule 6, fallback counts, uniform/poisson, edge cases
└── test_cli.py                  # CLI end-to-end and error exit code tests
```

**Structure Decision**: Modular separation between validated `GeneratorOptions` (`options.py`), pure generation logic (`engine.py`), and thin CLI wrapper (`__main__.py`).

## Complexity Tracking

No Constitution violations — no complexity exceptions required.
