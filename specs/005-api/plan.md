# Implementation Plan: Open Allocator Service & Simulation Gateway

**Branch**: `005-api` | **Date**: 2026-12-06 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/005-api/spec.md`

## Summary

Implement `smart_elevator.api`, a thin decoupled FastAPI gateway exposing (1) session-based **Allocator-as-a-Service** endpoints (`create` → `init` → `update_state` → `allocate` → `delete`) defaulting to `smart_dd`, (2) a pluggable **`RemoteAllocatorClient`** conforming to `AllocatorProtocol` so `003-simulator` can evaluate any remote allocator service identically to in-process allocators, and (3) stateless **config validation, request generation, local + remote side-by-side simulation, and `output.csv` replay** endpoints returning inline CSVs and `SimulationMetrics`. Core packages (`contract/`, `generator/`, `simulator/`, `allocator/`) retain zero HTTP/web dependencies.

## Technical Context

**Language/Version**: Python 3.12 (inside `smart-elevator-dev` Docker container)  
**Primary Dependencies**: `fastapi>=0.115,<1`, `uvicorn>=0.32,<1`, `httpx>=0.27,<1`, plus internal packages `smart_elevator.contract`, `smart_elevator.generator`, `smart_elevator.simulator`, `smart_elevator.allocator`  
**Storage**: Thread-safe in-memory `SessionManager` (bounded `max_sessions=128`, idle TTL `1800s`); stateless simulation & replay endpoints; `data/example.config.json` preset  
**Testing**: `pytest>=8.3,<9`, `fastapi.testclient.TestClient` / `httpx`, `ruff>=0.7` (executed strictly inside `smart-elevator-dev`)  
**Target Platform**: Linux Docker container (`python:3.12-slim`, listening on `0.0.0.0:8000`, mapped to host `localhost:8001`)  
**Project Type**: HTTP API gateway (`FastAPI`) + Python `AllocatorProtocol` client adapter (`RemoteAllocatorClient`)  
**Performance Goals**: Sub-10ms session `allocate` overhead in-process; deterministic local vs. remote `BuildingSimulator` parity  
**Constraints**: Zero HTTP/web deps in `contract/`, `generator/`, `simulator/`, `allocator/`; strict `CONTRACT.md` validation (`4xx` on invalid input); session-only Allocator API; inline CSV responses  
**Scale/Scope**: `pyproject.toml` + `Dockerfile` (`uv sync` build layer) + `src/smart_elevator/api/` (9 modules) and `tests/api/` (3 test suites)

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle / Gate | Pre-Design | Post-Design | Notes |
| :--- | :--- | :--- | :--- |
| **I. Strict Shared Contract Compliance** | PASS | PASS | Raw `SimulationConfig`, `ElevatorState`, `Request`, `Response`, and CSVs validated via `001-contract` (`additionalProperties: false` + Rules 1–8). |
| **II. Clean Component Isolation & Open API** | PASS | PASS | FastAPI/httpx live strictly in `005-api`; `RemoteAllocatorClient` implements `AllocatorProtocol` (`init`, `update_state`, `allocate`). |
| **III. Docker-Only Execution Environment** | PASS | PASS | `uv sync`, `pytest`, `ruff`, and `uvicorn` run strictly inside `smart-elevator-dev` (`8001:8000`). |
| **IV. Determinism & Exact Kinematics** | PASS | PASS | Remote simulation produces bit-for-bit identical `output.csv` & `SimulationMetrics` to local execution. |
| **V. Component-by-Component Verification** | PASS | PASS | Full `tests/api/` unit + integration + ASGI loopback + decoupling tests before `006-gui`. |
| **Mandatory 6-Step Spec-Kit Cycle** | PASS | PASS | Executed `/speckit-specify` → `/speckit-clarify` → `/speckit-plan`; next `/speckit-tasks` → `/speckit-analyze` → `/speckit-implement`. |

## Project Structure

### Documentation (this feature)

```text
specs/005-api/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── checklists/
│   └── requirements.md
├── contracts/
│   └── http-api.md
└── tasks.md
```

### Source Code (repository root)

```text
Dockerfile                                   # Pre-install pyproject.toml + uv.lock dependencies into /opt/uv/venv
pyproject.toml                               # Add fastapi, uvicorn, httpx runtime dependencies
src/smart_elevator/api/
├── __init__.py                              # Public exports (app, create_app, RemoteAllocatorClient, RemoteAllocatorError, SessionManager)
├── __main__.py                              # CLI server launcher (python -m smart_elevator.api)
├── app.py                                   # FastAPI factory, CORS middleware, structured ServiceError exception handlers
├── schemas.py                               # API-level envelope/request/response models (ServiceError, SimulatePayload, ReplayPayload, etc.)
├── sessions.py                              # Thread-safe bounded SessionManager & AllocatorSession lifecycle
├── client.py                                # RemoteAllocatorClient (AllocatorProtocol over httpx) + RemoteAllocatorError
├── routes_meta.py                           # GET /api/health, /api/algorithms, /api/presets
├── routes_allocator.py                      # Session-based /api/allocator/sessions/* endpoints
└── routes_simulation.py                     # POST /api/validate-config, /api/generate-requests, /api/simulate, /api/replay

tests/api/
├── __init__.py
├── test_allocator_api.py                    # Session lifecycle, Rule 8, None telemetry, isolation, 4xx validation errors
├── test_remote_client.py                    # RemoteAllocatorClient parity with in-process simulator + error handling
└── test_simulation_and_replay_api.py        # Catalogs, generate, local+remote /api/simulate, /api/replay, zero core web deps guard
```

**Structure Decision**: Keep `005-api` modular across meta/discovery routes, session-based allocator routes, simulation/replay routes, and the standalone `RemoteAllocatorClient`, while reusing `001-contract` directly for all `CONTRACT.md` payload validation.

## Complexity Tracking

No Constitution violations — no complexity exceptions required.
