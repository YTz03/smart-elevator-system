# Data Model: Open Allocator Service & Simulation Gateway (`005-api`)

**Date**: 2026-12-06  
**Feature**: `005-api`  
**References**: [`spec.md`](spec.md) · [`contracts/http-api.md`](contracts/http-api.md)

---

## 1. Error Envelope (`ServiceError`)

Every `4xx`/`5xx` API error returns a consistent JSON envelope:

| Field | Type | Description |
| :--- | :--- | :--- |
| `error.code` | `str` | Machine-readable error code (see below). |
| `error.message` | `str` | Human-readable diagnostic summary. |
| `error.details` | `list[Any] \| null` | Optional structured validation details (e.g., field paths). |

**Canonical Error Codes & HTTP Statuses:**
- `CONTRACT_VALIDATION_ERROR` (`422`): Invalid `SimulationConfig`, `ElevatorState`, `Request`, `Response`, `requests.csv`, or `output.csv` (JSON Schema or Rules 1–8 violation).
- `REQUEST_VALIDATION_ERROR` (`422`): Invalid API request envelope (e.g., invalid `GeneratorOptions`, mutually exclusive `requests` and `requests_csv`, malformed JSON).
- `UNKNOWN_ALGORITHM` (`404`): Requested algorithm key not found in `AlgorithmRegistry` (message includes available keys).
- `SESSION_NOT_FOUND` (`404`): Unknown, expired, or already-deleted `session_id`.
- `SESSION_NOT_INITIALIZED` (`409`): `update_state` or `allocate` called before `init`.
- `SESSION_LIMIT_REACHED` (`429`): Active non-expired sessions reached `max_sessions`.
- `ALLOCATION_ERROR` (`422` / `400`): Allocator failure (e.g., unservable `(src, dst)` request).
- `REMOTE_ALLOCATOR_ERROR` (`502`): Remote allocator URL unreachable, timed out, or returned invalid/non-contract response during `/api/simulate`.

---

## 2. Allocator Session (`AllocatorSession`)

| Field | Type | Description |
| :--- | :--- | :--- |
| `session_id` | `str` | UUID4 hex identifier. |
| `algorithm` | `str` | Normalized registry key (default `"smart_dd"`). |
| `display_name` | `str` | Human-readable algorithm label. |
| `allocator` | `AllocatorProtocol` | Isolated allocator instance created from `AlgorithmRegistry`. |
| `config` | `SimulationConfig \| None` | Set when `init` succeeds. |
| `initialized` | `bool` | `False` until `init` succeeds; `True` afterward. |
| `created_at` | `float` | Monotonic timestamp at creation. |
| `last_used_at` | `float` | Monotonic timestamp updated on every session call. |

**State Transitions:**
- `CREATED` (`initialized=False`) ──[`POST /init` with valid `SimulationConfig`]──► `INITIALIZED` (`initialized=True`)
- `INITIALIZED` ──[`POST /update_state`, `POST /allocate`]──► `INITIALIZED` (updates `last_used_at`)
- `CREATED` or `INITIALIZED` ──[`DELETE /sessions/{id}` or idle `> session_ttl_s`]──► `CLOSED` (removed from `SessionManager`)

---

## 3. Catalog Models (`AlgorithmInfo`, `PresetInfo`)

- **`AlgorithmInfo`**:
  - `key: str` (e.g. `"fcfs"`, `"scan"`, `"smart_dd"`)
  - `display_name: str`
  - `is_default: bool` (`True` only when `key == DEFAULT_ALGORITHM == "smart_dd"`)
- **`PresetInfo`**:
  - `id: str` (`"ariel_tower"`)
  - `name: str` (`"Ariel Tower"`)
  - `config: dict[str, Any]` (validated contents of `data/example.config.json`)

---

## 4. Generation & Simulation Payloads

- **`GeneratorOptionsPayload`**:
  - `num_requests: int | None = None` (`>= 0`)
  - `duration_s: float = 20.0` (`> 0`)
  - `arrival_mode: Literal["uniform", "poisson"] = "uniform"`
  - `default_cap: int = 100` (`>= 0`)
  - `default_fallback_count: int = 50` (`>= 0`)
  - `lobby_ratio: float = 0.5` (`[0.0, 1.0]`)
  - `lobby_depart_ratio: float = 0.6` (`[0.0, 1.0]`)
- **`SimulatorOptionsPayload`**:
  - `avg_person_weight_kg: float = 75.0` (`> 0`)
  - `weight_spread_ratio: float = 0.5` (`[0.0, 1.0)`)
  - `max_re_requests_per_passenger: int = 20` (`>= 0`)
- **`RemoteAllocatorTarget`**:
  - `name: str` (non-empty display label for comparison tables/charts)
  - `base_url: str` (HTTP/HTTPS root URL, e.g. `"http://localhost:8001"` or `"http://classmate-host:9000"`)
  - `algorithm: str = "smart_dd"` (algorithm key requested when creating remote session)
  - `timeout_s: float = 10.0` (`> 0`)
- **`GenerateRequestsPayload`**:
  - `config: dict[str, Any]` (validated via `parse_simulation_config`)
  - `generator_options: GeneratorOptionsPayload | None = None`
- **`SimulatePayload`**:
  - `config: dict[str, Any]` (validated via `parse_simulation_config`)
  - `algorithms: list[str] | None = None` (local registry keys; defaults to `[DEFAULT_ALGORITHM]` when `algorithms is None` and `remote_allocators` is empty; explicitly passing `algorithms: []` with `remote_allocators: []` returns `422` `REQUEST_VALIDATION_ERROR`)
  - `remote_allocators: list[RemoteAllocatorTarget] = []`
  - `requests: list[dict[str, Any]] | None = None` (mutually exclusive with `requests_csv`)
  - `requests_csv: str | None = None` (mutually exclusive with `requests`)
  - `generator_options: GeneratorOptionsPayload | None = None` (used when neither `requests` nor `requests_csv` is given)
  - `simulator_options: SimulatorOptionsPayload | None = None`
- **`SimulationTargetResult`**:
  - `key: str`
  - `display_name: str`
  - `source: Literal["local", "remote"]`
  - `metrics: SimulationMetrics` (serialized dict)
  - `re_request_count: int`
  - `events: list[OutputCsvRow]`
  - `output_csv: str`

---

## 5. Replay Payloads (`ReplayPayload`, `ReplayResponse`)

- **`ReplayPayload`**:
  - `config: dict[str, Any]` (validated via `parse_simulation_config`)
  - `output_csv: str` (UTF-8 CSV text matching `CONTRACT.md` Section 12)
- **Replay Validation Rules**:
  - Parsed via `read_output_csv(StringIO(output_csv))` (checks exact header, finite numbers, integer floors, valid event enum, and event-floor consistency `ASSIGN/PICKUP -> src`, `DROPOFF -> dst`).
  - Cross-checked against `config.building`: every row's `elevator_id` must exist in `config.building.elevators`, `row.src != row.dst`, and `row.src`, `row.dst`, `row.floor` must belong to that elevator's served floors.
  - Metrics computed via `compute_metrics(rows)`.
- **`ReplayResponse`**:
  - `building_name: str`
  - `seed: int`
  - `event_count: int`
  - `metrics: SimulationMetrics`
  - `events: list[OutputCsvRow]`

---

## 6. Remote Client Adapter (`RemoteAllocatorClient`)

Implements `AllocatorProtocol` (`init`, `update_state`, `allocate`) plus context-manager cleanup (`close()`, `__enter__`, `__exit__`):
- `base_url: str`
- `algorithm: str = DEFAULT_ALGORITHM`
- `timeout_s: float = 10.0`
- `session_id: str | None` (acquired on `init`, closed on `close()` or re-`init`)
- Optional injected `http_client: httpx.Client | None = None` (for ASGI `TestClient` / custom transport testing)
