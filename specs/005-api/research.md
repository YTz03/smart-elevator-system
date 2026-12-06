# Research & Design Decisions: Open Allocator Service & Simulation Gateway (`005-api`)

**Date**: 2026-12-06  
**Feature**: `005-api`

## 1. Web Framework & HTTP Client Stack

- **Decision**: Add `fastapi>=0.115,<1`, `uvicorn>=0.32,<1`, and `httpx>=0.27,<1` exclusively for `smart_elevator.api` (installed inside `smart-elevator-dev` via `uv sync`).
- **Rationale**: FastAPI provides automatic OpenAPI 3.1 / Swagger UI documentation (`/docs`), clean exception handling, CORS middleware, and native `TestClient` (backed by `httpx`) without requiring extra test-only HTTP packages. Using `httpx` in `RemoteAllocatorClient` also supports `httpx.ASGITransport` injection for fast in-process integration tests alongside real TCP HTTP calls.
- **Alternatives considered**:
  - `http.server` (stdlib): Zero dependencies, but lacks OpenAPI docs, automatic validation error formatting, and clean router/middleware composition.
  - `requests`: Synchronous-only and lacks native ASGI transport support for FastAPI `TestClient`.

## 2. Authoritative Contract Validation at the HTTP Edge

- **Decision**: Accept raw JSON dictionaries (`dict[str, Any]`) on contract endpoints (`SimulationConfig`, `ElevatorState`, `Request`) and validate them directly through `smart_elevator.contract` (`parse_simulation_config`, `parse_elevator_state`, `parse_request`, `validate_elevator_state_for_building`, `validate_response_for_request`).
- **Rationale**: `CONTRACT.md` mandates strict Draft 2020-12 JSON Schema (`additionalProperties: false` everywhere), boolean/non-finite rejection, and all 8 semantic validation rules. Delegating validation directly to `001-contract` ensures HTTP endpoints and Python library calls enforce identical rules and produce structured `4xx` client errors (`CONTRACT_VALIDATION_ERROR`, `ALLOCATION_ERROR`) instead of `500` errors.
- **Alternatives considered**:
  - Defining duplicate API-only Pydantic models for `SimulationConfig`/`Request`/`ElevatorState`: Risk of drift between HTTP validation and `CONTRACT.md` Draft 2020-12 schema.

## 3. Session-Only Allocator Lifecycle & Thread Safety

- **Decision**: Implement an in-memory `SessionManager` protected by `threading.Lock`, issuing UUID4 `session_id` tokens with explicit `CREATED -> INITIALIZED -> CLOSED` lifecycle, configurable `max_sessions` (default `128`), and idle `session_ttl_s` (default `1800.0`) eviction.
- **Rationale**: Clarified in `/speckit-clarify` (Q1): session-based endpoints only (`create` → `init` → `update_state` / `allocate` → `delete`) guarantee concurrent clients and parallel runs never cross-contaminate allocator state. Bounding capacity and idle TTL prevents unbounded memory growth in long-running containers.
- **Alternatives considered**:
  - Global singleton allocator endpoints: Rejected in clarification because concurrent clients would overwrite each other's building state.
  - External database/Redis session store: Over-engineered for an in-memory simulation gateway; allocator instances hold Python objects.

## 4. Sync Route Handlers for Threadpool Safety

- **Decision**: Define FastAPI route handlers as standard synchronous `def` functions (which FastAPI/AnyIO executes on worker threads) rather than `async def`.
- **Rationale**: `BuildingSimulator.run(...)` is CPU-bound discrete-event Python code, and `RemoteAllocatorClient` performs synchronous HTTP calls inside `AllocatorProtocol` (`init`, `update_state`, `allocate`). Running route handlers in worker threads avoids blocking the event loop and prevents deadlocks when `/api/simulate` benchmarks a remote allocator URL pointing back to the same running server instance.
- **Alternatives considered**:
  - `async def` routes with blocking `httpx.Client` or CPU-bound simulator loops: Would stall the event loop and deadlock self-loopback remote allocator calls.

## 5. Stateless Inline Simulation & Replay Payloads

- **Decision**: Return `requests_csv` text plus per-target `output_csv` text, event arrays, and `SimulationMetrics` inline in one JSON response from `/api/simulate`, and accept `requests_csv` / `output_csv` as JSON string fields on `/api/simulate` and `/api/replay`.
- **Rationale**: Clarified in `/speckit-clarify` (Q2): keeps the simulation and replay gateway completely stateless, avoids server-side run storage, requires no `python-multipart` dependency, and integrates cleanly with browser `file.text()` uploads in `006-gui` and scripts.
- **Alternatives considered**:
  - Server-side run ID cache + `multipart/form-data` uploads: Adds stateful cleanup complexity and extra multipart dependencies.

## 6. Optional Telemetry Preservation on the Wire

- **Decision**: `RemoteAllocatorClient` serializes `ElevatorState` using `state.model_dump(mode="json", exclude_none=True)` and wraps HTTP, timeout, status, and contract errors in `RemoteAllocatorError(AllocationError)`.
- **Rationale**: `CONTRACT.md` defines `persons` and `load_kg` as optional properties (`integer` / `number`, not `null`). Using `exclude_none=True` omits missing sensors cleanly so both our server and strict external Draft 2020-12 servers accept the JSON without type errors. Subclassing `AllocationError` ensures `BuildingSimulator` catches remote failures through its existing contract error hierarchy.
- **Alternatives considered**:
  - Default `model_dump(mode="json")`: Would emit `"persons": null, "load_kg": null`, which fails strict `CONTRACT.md` JSON Schema validation.
