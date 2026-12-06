---

description: "Task list for Open Allocator Service & Simulation Gateway (005-api)"
---

# Tasks: Open Allocator Service & Simulation Gateway (`005-api`)

**Input**: Design documents from `/specs/005-api/`  
**Prerequisites**: `plan.md`, `spec.md`, `research.md`, `data-model.md`, `contracts/http-api.md`, `quickstart.md`

**Tests**: Included per Constitution Principle V (automated unit, integration, parity, and decoupling tests verified inside `smart-elevator-dev` Docker).

**Organization**: Tasks are grouped by user story to enable independent implementation and testing of each story.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (`US1`, `US2`, `US3`, `US4`)
- Include exact file paths in descriptions

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Add API runtime dependencies inside Docker and prepare `tests/api/` package structure

- [X] T001 Add `fastapi>=0.115,<1`, `uvicorn>=0.32,<1`, and `httpx>=0.27,<1` to `pyproject.toml`, run `uv sync` inside `smart-elevator-dev`, and add `COPY pyproject.toml uv.lock ./` + `RUN UV_PROJECT_ENVIRONMENT=/opt/uv/venv uv sync --frozen --no-install-project` to `Dockerfile`
- [X] T002 [P] Create `tests/api/__init__.py` and verify `src/smart_elevator/api/` module layout per `specs/005-api/plan.md`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Shared DTOs, error envelope, thread-safe session manager, and FastAPI app factory required by all user stories

**⚠️ CRITICAL**: No user story work can begin until this phase is complete

- [X] T003 Define strict Pydantic v2 DTOs and API exception hierarchy (`ApiError`, `UnknownAlgorithmError`, `SessionNotFoundError`, `SessionNotInitializedError`, `SessionLimitError`, `RemoteAllocatorError`) in `src/smart_elevator/api/schemas.py`, enforcing all field constraints from `specs/005-api/data-model.md` (`ServiceError.code`, `ServiceError.message`, `ServiceError.details`, `AlgorithmInfo.key`, `AlgorithmInfo.display_name`, `AlgorithmInfo.is_default`, `PresetInfo.id`, `PresetInfo.name`, `PresetInfo.config`, `GeneratorOptionsPayload.num_requests`, `GeneratorOptionsPayload.duration_s`, `GeneratorOptionsPayload.arrival_mode`, `GeneratorOptionsPayload.default_cap`, `GeneratorOptionsPayload.default_fallback_count`, `GeneratorOptionsPayload.lobby_ratio`, `GeneratorOptionsPayload.lobby_depart_ratio`, `SimulatorOptionsPayload.avg_person_weight_kg`, `SimulatorOptionsPayload.weight_spread_ratio`, `SimulatorOptionsPayload.max_re_requests_per_passenger`, `RemoteAllocatorTarget.name`, `RemoteAllocatorTarget.base_url`, `RemoteAllocatorTarget.algorithm`, `RemoteAllocatorTarget.timeout_s`, `GenerateRequestsPayload.config`, `GenerateRequestsPayload.generator_options`, `SimulatePayload.config`, `SimulatePayload.algorithms`, `SimulatePayload.remote_allocators`, `SimulatePayload.requests`, `SimulatePayload.requests_csv`, `SimulatePayload.generator_options`, `SimulatePayload.simulator_options`, `SimulationTargetResult.key`, `SimulationTargetResult.display_name`, `SimulationTargetResult.source`, `SimulationTargetResult.metrics`, `SimulationTargetResult.re_request_count`, `SimulationTargetResult.events`, `SimulationTargetResult.output_csv`, `ReplayPayload.config`, `ReplayPayload.output_csv`, `ReplayResponse.building_name`, `ReplayResponse.seed`, `ReplayResponse.event_count`, `ReplayResponse.metrics`, `ReplayResponse.events`)
- [X] T004 [P] Implement thread-safe bounded `SessionManager` and `AllocatorSession` lifecycle (`CREATED` -> `INITIALIZED` -> `CLOSED`, default `smart_dd`, `max_sessions=128`, `session_ttl_s=1800.0`) in `src/smart_elevator/api/sessions.py` matching `specs/005-api/data-model.md` (`AllocatorSession.session_id`, `AllocatorSession.algorithm`, `AllocatorSession.display_name`, `AllocatorSession.allocator`, `AllocatorSession.config`, `AllocatorSession.initialized`, `AllocatorSession.created_at`, `AllocatorSession.last_used_at`)
- [X] T005 Implement FastAPI app factory `create_app(...)`, CORS middleware, and unified `ServiceError` exception handlers mapping `ContractValidationError`, `AllocationError`, `ApiError`, and FastAPI request errors to `4xx`/`5xx` JSON in `src/smart_elevator/api/app.py` (depends on T003, T004)

**Checkpoint**: Foundation ready — user story implementation can now begin

---

## Phase 3: User Story 1 - Open Remote Allocator Service (Priority: P1) 🎯 MVP

**Goal**: Expose session-based Allocator-as-a-Service HTTP endpoints (`create` → `init` → `update_state` → `allocate` → `delete`) strictly validated against `CONTRACT.md`

**Independent Test**: Drive a full session lifecycle via `TestClient` (default `smart_dd`, explicit `fcfs`/`scan`, omitted `persons`/`load_kg`, concurrent sessions, and invalid payloads returning structured `4xx` errors)

### Implementation & Tests for User Story 1

- [X] T006 [US1] Implement synchronous FastAPI routes for `POST /api/allocator/sessions`, `GET /api/allocator/sessions/{session_id}`, `POST /api/allocator/sessions/{session_id}/init`, `POST /api/allocator/sessions/{session_id}/update_state`, `POST /api/allocator/sessions/{session_id}/allocate`, and `DELETE /api/allocator/sessions/{session_id}` validating all payloads via `001-contract` in `src/smart_elevator/api/routes_allocator.py` per `specs/005-api/contracts/http-api.md`
- [X] T007 [P] [US1] Add unit and integration tests for session lifecycle, default `smart_dd`, omitted `persons`/`load_kg`, concurrent session isolation, session capacity limits, Rule 8, and `4xx` validation errors in `tests/api/test_allocator_api.py`

**Checkpoint**: User Story 1 is functional and independently testable (MVP ready)

---

## Phase 4: User Story 2 - Pluggable Remote Allocator Client Adapter (Priority: P1)

**Goal**: Provide `RemoteAllocatorClient` implementing `AllocatorProtocol` so `003-simulator` can drive any remote allocator service over HTTP identically to in-process allocators

**Independent Test**: Run `BuildingSimulator` on `Ariel Tower` with `RemoteAllocatorClient` connected to our FastAPI app (via `httpx.ASGITransport`) and verify identical `output.csv` events and `SimulationMetrics` plus clean `RemoteAllocatorError` handling on failures

### Implementation & Tests for User Story 2

- [X] T008 [US2] Implement `RemoteAllocatorClient` conforming to `AllocatorProtocol` (`init`, `update_state`, `allocate`, `close`, context manager) with `exclude_none=True` telemetry serialization and `RemoteAllocatorError` wrapping transport/protocol failures in `src/smart_elevator/api/client.py` matching `specs/005-api/data-model.md` (`RemoteAllocatorClient.base_url`, `RemoteAllocatorClient.algorithm`, `RemoteAllocatorClient.timeout_s`, `RemoteAllocatorClient.session_id`, `RemoteAllocatorClient.http_client`)
- [X] T009 [P] [US2] Add local-vs-remote `BuildingSimulator` parity tests on `Ariel Tower` and network/timeout/non-2xx/malformed-response fault tests in `tests/api/test_remote_client.py`

**Checkpoint**: User Stories 1 and 2 together prove full two-way simulator <-> allocator HTTP interoperability

---

## Phase 5: User Story 3 - Simulation, Workload Generation & Side-by-Side Comparison Gateway (Priority: P2)

**Goal**: Expose catalog discovery (`health`, `algorithms`, `Ariel Tower` preset), config validation, deterministic request generation, and stateless local + remote side-by-side simulation execution

**Independent Test**: Query `/api/health`, `/api/algorithms`, and `/api/presets`, generate requests via `/api/generate-requests`, and run `/api/simulate` comparing local algorithms (`fcfs`, `scan`, `smart_dd`) and a remote allocator URL on identical workloads

### Implementation & Tests for User Story 3

- [X] T010 [P] [US3] Implement `GET /api/health`, `GET /api/algorithms`, and `GET /api/presets` (loading `Ariel Tower` from `data/example.config.json`) in `src/smart_elevator/api/routes_meta.py` per `specs/005-api/contracts/http-api.md`
- [X] T011 [US3] Implement `POST /api/validate-config`, `POST /api/generate-requests`, and `POST /api/simulate` (local algorithms defaulting to `smart_dd` + optional `remote_allocators` via `RemoteAllocatorClient`, returning inline `requests_csv` and per-target `output_csv`, events, `SimulationMetrics`, and `re_request_count`) in `src/smart_elevator/api/routes_simulation.py` per `specs/005-api/contracts/http-api.md`
- [X] T012 [P] [US3] Add tests for health, algorithm catalog, `Ariel Tower` preset, config validation, request generation, and local + remote `/api/simulate` comparisons in `tests/api/test_simulation_and_replay_api.py`

**Checkpoint**: User Story 3 enables end-to-end simulation and algorithm comparison over HTTP

---

## Phase 6: User Story 4 - Contract Log (`output.csv`) Validation & Replay Gateway (Priority: P2)

**Goal**: Expose stateless `output.csv` upload validation and metrics/replay extraction for external and local simulation logs

**Independent Test**: Submit `Ariel Tower` config + valid `output.csv` (including `ASSIGN`-only retry rows) to `/api/replay` and verify exact `SimulationMetrics` and ordered events, plus `422` rejection on bad headers/elevators/floors

### Implementation & Tests for User Story 4

- [X] T013 [US4] Implement `POST /api/replay` validating `output_csv` against `CONTRACT.md` and `config.building` (elevator existence, `src != dst`, served floors, event-floor consistency) and returning `SimulationMetrics` + ordered events in `src/smart_elevator/api/routes_simulation.py` per `specs/005-api/data-model.md` and `specs/005-api/contracts/http-api.md`
- [X] T014 [P] [US4] Add `/api/replay` validation and metrics tests (including `ASSIGN`-only rows and mismatched elevator/floor negative cases) in `tests/api/test_simulation_and_replay_api.py`

**Checkpoint**: All four user stories are implemented and independently testable

---

## Phase 7: Polish, Wiring & Cross-Cutting Verification

**Purpose**: Wire all routers, expose package exports and CLI entry point, and verify decoupling + live server inside Docker

- [X] T015 Wire `routes_meta`, `routes_allocator`, and `routes_simulation` routers into `create_app(...)` in `src/smart_elevator/api/app.py`, expose public symbols (`app`, `create_app`, `RemoteAllocatorClient`, `RemoteAllocatorError`, `SessionManager`) in `src/smart_elevator/api/__init__.py`, and implement CLI server launcher (`python -m smart_elevator.api`) in `src/smart_elevator/api/__main__.py`
- [X] T016 [P] Add static AST zero-web-deps guard across `contract/`, `generator/`, `simulator/`, and `allocator/` plus OpenAPI `/docs` and CORS header verification in `tests/api/test_simulation_and_replay_api.py`
- [X] T017 Run full `pytest -v` test suite inside `smart-elevator-dev` Docker
- [X] T018 Run `ruff check src/smart_elevator/api tests/api` inside `smart-elevator-dev` Docker
- [X] T019 Run live `uvicorn` server smoke validation inside `smart-elevator-dev` Docker per `specs/005-api/quickstart.md`

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: Must complete first (`uv sync` installs `fastapi`, `uvicorn`, `httpx`).
- **Foundational (Phase 2)**: Depends on Phase 1 — blocks all user stories.
- **User Story 1 (Phase 3 — P1)** & **User Story 2 (Phase 4 — P1)**: Depend on Phase 2; US2 tests parity against US1's session endpoints.
- **User Story 3 (Phase 5 — P2)** & **User Story 4 (Phase 6 — P2)**: Depend on Phase 2 (and US3 remote benchmarking reuses `RemoteAllocatorClient` from US2).
- **Polish & Verification (Phase 7)**: Depends on Phases 3–6.

### Parallel Opportunities

- **Phase 1**: `T002` can run in parallel after/alongside `T001`.
- **Phase 2**: `T003` and `T004` (`schemas.py` and `sessions.py`) can be written in parallel before `T005` (`app.py`).
- **Phase 5**: `T010` (`routes_meta.py`) can be written in parallel with `T011` (`routes_simulation.py`).
- **Tests**: `T007`, `T009`, `T012`, `T014`, `T016` target independent test suites/cases and can be authored cleanly alongside or right after their story modules.

### Parallel Example: Foundational Phase

```bash
# Write API DTOs and SessionManager in parallel:
Task: "T003 Define strict Pydantic v2 DTOs and API exception hierarchy in src/smart_elevator/api/schemas.py"
Task: "T004 Implement thread-safe bounded SessionManager and AllocatorSession in src/smart_elevator/api/sessions.py"
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Complete Phase 1 (Setup) + Phase 2 (Foundational).
2. Complete Phase 3 (User Story 1: session-based Allocator-as-a-Service).
3. **STOP and VALIDATE**: Run `tests/api/test_allocator_api.py` inside Docker.

### Incremental Delivery

1. Add User Story 2 (`RemoteAllocatorClient` + simulator parity tests).
2. Add User Story 3 (Meta catalogs, config validation, request generation, local + remote `/api/simulate`).
3. Add User Story 4 (`/api/replay` validation & metrics).
4. Complete Phase 7 wiring (`app.py`, `__init__.py`, `__main__.py`), AST isolation check, full `pytest`, `ruff`, and live `uvicorn` smoke test inside Docker.
