# HTTP & Python Interface Contract (`005-api`)

**Date**: 2026-12-06  
**Feature**: `005-api`  
**References**: [`data-model.md`](../data-model.md) · [`CONTRACT.md`](../../../CONTRACT.md)

---

## 1. HTTP Endpoints

All error responses use the `ServiceError` envelope:
```json
{
  "error": {
    "code": "CONTRACT_VALIDATION_ERROR",
    "message": "Human-readable diagnostic message",
    "details": []
  }
}
```

### Meta & Discovery

| Method | Path | Request Body | Success Response |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/health` | `—` | `200`: `{"status": "ok", "service": "smart-elevator-api", "default_algorithm": "smart_dd", "active_sessions": int}` |
| `GET` | `/api/algorithms` | `—` | `200`: `{"default_algorithm": "smart_dd", "algorithms": [{"key": str, "display_name": str, "is_default": bool}, ...]}` |
| `GET` | `/api/presets` | `—` | `200`: `{"presets": [{"id": "ariel_tower", "name": "Ariel Tower", "config": <SimulationConfig>}]}` |

### Allocator-as-a-Service (Session-Based Only)

| Method | Path | Request Body | Success Response | Error Codes |
| :--- | :--- | :--- | :--- | :--- |
| `POST` | `/api/allocator/sessions` | `{"algorithm": "smart_dd"}` (body optional) | `201`: `{"session_id": str, "algorithm": str, "display_name": str, "initialized": false}` | `404` (`UNKNOWN_ALGORITHM`), `429` (`SESSION_LIMIT_REACHED`) |
| `GET` | `/api/allocator/sessions/{session_id}` | `—` | `200`: `{"session_id": str, "algorithm": str, "display_name": str, "initialized": bool}` | `404` (`SESSION_NOT_FOUND`) |
| `POST` | `/api/allocator/sessions/{session_id}/init` | Raw `SimulationConfig` JSON (`CONTRACT.md` §4) | `200`: `{"session_id": str, "algorithm": str, "initialized": true, "building_name": str, "elevator_count": int}` | `404` (`SESSION_NOT_FOUND`), `422` (`CONTRACT_VALIDATION_ERROR`) |
| `POST` | `/api/allocator/sessions/{session_id}/update_state` | Raw `ElevatorState` JSON (`CONTRACT.md` §8; `persons`/`load_kg` optional) | `200`: `{"status": "ok", "session_id": str, "elevator_id": str, "time_s": float}` | `404` (`SESSION_NOT_FOUND`), `409` (`SESSION_NOT_INITIALIZED`), `422` (`CONTRACT_VALIDATION_ERROR`) |
| `POST` | `/api/allocator/sessions/{session_id}/allocate` | Raw `Request` JSON (`CONTRACT.md` §9) | `200`: Raw `Response` JSON (`{"request_id": str, "elevator_id": str}`) | `404` (`SESSION_NOT_FOUND`), `409` (`SESSION_NOT_INITIALIZED`), `422` (`CONTRACT_VALIDATION_ERROR`, `ALLOCATION_ERROR`) |
| `DELETE` | `/api/allocator/sessions/{session_id}` | `—` | `200`: `{"status": "closed", "session_id": str}` | `404` (`SESSION_NOT_FOUND`) |

### Config Validation, Generation, Simulation & Replay

| Method | Path | Request Body | Success Response | Error Codes |
| :--- | :--- | :--- | :--- | :--- |
| `POST` | `/api/validate-config` | Raw `SimulationConfig` JSON | `200`: `{"valid": true, "building_name": str, "seed": int, "elevator_count": int, "floors": list[int]}` | `422` (`CONTRACT_VALIDATION_ERROR`) |
| `POST` | `/api/generate-requests` | `{"config": <SimulationConfig>, "generator_options": {...}?}` | `200`: `{"count": int, "requests": [Request, ...], "requests_csv": str}` | `422` (`CONTRACT_VALIDATION_ERROR`, `REQUEST_VALIDATION_ERROR`) |
| `POST` | `/api/simulate` | `{"config": <SimulationConfig>, "algorithms": [...]?, "remote_allocators": [...]?, "requests": [...]?, "requests_csv": str?, "generator_options": {...}?, "simulator_options": {...}?}` | `200`: `{"building_name": str, "seed": int, "request_count": int, "requests_csv": str, "results": [SimulationTargetResult, ...]}` | `404` (`UNKNOWN_ALGORITHM`), `422` (`CONTRACT_VALIDATION_ERROR`, `REQUEST_VALIDATION_ERROR`, `ALLOCATION_ERROR`), `502` (`REMOTE_ALLOCATOR_ERROR`) |
| `POST` | `/api/replay` | `{"config": <SimulationConfig>, "output_csv": str}` | `200`: `{"building_name": str, "seed": int, "event_count": int, "metrics": SimulationMetrics, "events": [OutputCsvRow, ...]}` | `422` (`CONTRACT_VALIDATION_ERROR`) |

---

## 2. Public Python Package API (`smart_elevator.api`)

```python
from smart_elevator.api import (
    RemoteAllocatorClient,
    RemoteAllocatorError,
    SessionManager,
    app,
    create_app,
)
```

- `create_app(*, plugins_dir: Path | None = None, preset_path: Path | None = None, max_sessions: int = 128, session_ttl_s: float = 1800.0) -> FastAPI`
- `app: FastAPI` — default ASGI application instance for `uvicorn smart_elevator.api:app`
- `RemoteAllocatorClient(base_url: str, *, algorithm: str = "smart_dd", timeout_s: float = 10.0, http_client: httpx.Client | None = None)` — implements `AllocatorProtocol` (`init`, `update_state`, `allocate`) + `close()` + context manager
- `RemoteAllocatorError(AllocationError)` — raised on remote HTTP/timeout/protocol/contract failures
- `SessionManager` — thread-safe in-memory allocator session store

## 3. Server CLI Entry Point

```bash
python -m smart_elevator.api [--host 0.0.0.0] [--port 8000] [--plugins-dir PATH]
```
