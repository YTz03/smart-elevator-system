# Implementation Plan: Shared Contract & Validation

**Branch**: `001-contract` | **Date**: 2026-12-06 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/001-contract/spec.md`

## Summary

Implement `smart_elevator.contract` as the authoritative, zero-HTTP shared contract layer matching `CONTRACT.md`. It combines Draft 2020-12 JSON Schema validation (`jsonschema`) with strict Pydantic v2 models (`extra="forbid"`, boolean-safe scalar typing), enforces all 8 semantic validation rules in Section 13, provides deterministic UTF-8 CSV I/O for `requests.csv` (auto-sorted by `(time_s, request_id)` on read and write) and `output.csv`, and exports a shared `compute_metrics` calculator supporting completed requests and `ASSIGN`-only full-elevator re-requests.

## Technical Context

**Language/Version**: Python 3.12 (inside `smart-elevator-dev` Docker container)  
**Primary Dependencies**: `pydantic>=2.9,<3`, `jsonschema>=4.23,<5`, Python stdlib (`csv`, `json`, `math`, `pathlib`, `dataclasses`)  
**Storage**: Local UTF-8 JSON & CSV files (`data/example.config.json`, `requests.csv`, `output.csv`)  
**Testing**: `pytest>=8.3,<9` + `ruff>=0.7` (executed strictly inside `smart-elevator-dev`)  
**Target Platform**: Linux Docker container (`python:3.12-slim`)  
**Project Type**: Pure Python domain library (`smart_elevator.contract`)  
**Performance Goals**: Instantaneous validation and CSV parsing for typical simulation workloads (hundreds to thousands of requests/events)  
**Constraints**: Zero HTTP/web/GUI dependencies; `additionalProperties: false` everywhere; strict unit consistency; no host `.venv/`  
**Scale/Scope**: 1 core domain package (`src/smart_elevator/contract/`), 1 reference config (`data/example.config.json`), and a comprehensive `tests/contract/` suite

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle / Gate | Pre-Design | Post-Design | Notes |
| :--- | :--- | :--- | :--- |
| **I. Strict Shared Contract Compliance** | PASS | PASS | Draft 2020-12 JSON Schema + all 8 Section 13 semantic rules + exact units & CSV headers. |
| **II. Clean Component Isolation & Open API** | PASS | PASS | Pure domain library; zero HTTP, FastAPI, simulator, allocator, or GUI imports. |
| **III. Docker-Only Execution Environment** | PASS | PASS | All `uv`, `pytest`, and `ruff` commands run inside `smart-elevator-dev`. |
| **IV. Determinism & Exact Kinematics** | PASS | PASS | Deterministic `(time_s, request_id)` CSV sorting and `seed` representation in `SimulationConfig`. |
| **V. Component-by-Component Verification** | PASS | PASS | Dedicated `tests/contract/` suite covering all 8 rules, schema, CSV I/O, and metrics before `002-generator`. |
| **Mandatory 6-Step Spec-Kit Cycle** | PASS | PASS | Executed `/speckit-specify` → `/speckit-clarify` → `/speckit-plan`; next `/speckit-tasks` → `/speckit-analyze` → `/speckit-implement`. |

## Project Structure

### Documentation (this feature)

```text
specs/001-contract/
├── plan.md                      # This file (/speckit-plan output)
├── research.md                  # Phase 0 architectural decisions
├── data-model.md                # Phase 1 entity, field, and rule definitions
├── quickstart.md                # Phase 1 Docker validation & test guide
├── checklists/
│   └── requirements.md          # Spec quality checklist (16/16 passing)
├── contracts/
│   └── public-api.md            # Public Python API contract for smart_elevator.contract
└── tasks.md                     # Phase 2 output (/speckit-tasks - next step)
```

### Source Code (repository root)

```text
data/
└── example.config.json          # Reference Ariel Tower configuration from CONTRACT.md

src/smart_elevator/contract/
├── __init__.py                  # Public re-exports
├── elevator-contract.schema.json# Authoritative Draft 2020-12 JSON Schema from CONTRACT.md
├── exceptions.py                # SmartElevatorError, ContractValidationError, AllocationError
├── models.py                    # Strict Pydantic v2 models + intrinsic Rules 1-7 + helpers
├── validator.py                 # Schema validator + JSON parsers + contextual Rules 6 & 8 + ElevatorState check
├── csv_io.py                    # UTF-8 requests.csv & output.csv readers/writers
└── metrics.py                   # Shared SimulationMetrics calculator over OutputCsvRow sequences

tests/contract/
├── __init__.py
├── test_models_and_rules.py     # Schema, strict types, Rules 1-8, floor expansion, ElevatorState
├── test_csv_io.py               # requests.csv & output.csv round-trip, auto-sort, error cases
└── test_metrics.py              # Completed requests, ASSIGN-only re-requests, malformed sequences
```

**Structure Decision**: Single library package under `src/smart_elevator/contract/` with modular responsibilities (`exceptions`, `models`, `validator`, `csv_io`, `metrics`) and matching unit/integration tests under `tests/contract/`, keeping `data/example.config.json` at the repo root for shared use by `generator`, `simulator`, and `gui`.

## Complexity Tracking

No Constitution violations — no complexity exceptions required.
