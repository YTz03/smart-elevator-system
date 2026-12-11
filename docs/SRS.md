# Software Requirements Specification (SRS)
## Smart Elevator System

**Version:** 2.0  
**Status:** Implemented & Verified (6 Components, 67/67 Tests Passing)  
**Contract Reference:** [CONTRACT.md](file:///Users/jonathantzfania/Desktop/smart-elevator-system/docs/CONTRACT.md) | [elevator-contract.schema.json](file:///Users/jonathantzfania/Desktop/smart-elevator-system/src/smart_elevator/contract/elevator-contract.schema.json)

---

## 1. Purpose & Scope

The **Smart Elevator System** is an extensible, deterministic discrete-event elevator simulation, traffic generation, smart allocation, REST API, and 3D visualization platform. It implements and extends the JSON/HTTP & CSV interface defined in [CONTRACT.md](file:///Users/jonathantzfania/Desktop/smart-elevator-system/docs/CONTRACT.md) across six decoupled components:

1. **`contract`** (`src/smart_elevator/contract/`) — Canonical Pydantic v2 data models, JSON Schema validation, 8 semantic invariant rules, deterministic CSV I/O, and aggregate performance metrics.
2. **`generator`** (`src/smart_elevator/generator/`) — Seeded synthetic passenger traffic generator supporting `uniform` and `poisson` arrival modes with lobby weighting and Rule 6 guarantees.
3. **`simulator`** (`src/smart_elevator/simulator/`) — Continuous kinematics engine (`trapezoidal` and `triangular` velocity profiles), LOOK car routing, door state machine, capacity enforcement, and retry handling.
4. **`allocator`** (`src/smart_elevator/allocator/`) — Pluggable allocator interface (`BaseAllocator`), built-in `smart_dd` (Smart Destination Dispatch), `fcfs`, and `scan` algorithms, drop-in algorithm auto-discovery, and benchmarking CLI.
5. **`api`** (`src/smart_elevator/api/`) — FastAPI REST server providing session-isolated allocator endpoints (`/api/v1/init`, `/update_state`, `/allocate`), simulation/comparison endpoints, replay validation, and `RemoteAllocatorClient`.
6. **`gui`** (`src/smart_elevator/gui/`) — Zero-CDN FastAPI-served 3D WebGL/Canvas dashboard for configuring buildings, running/comparing allocators side-by-side, replaying output CSVs, and inspecting telemetry.

---

## 2. System Stakeholders & Operating Environment

- **Runtime:** Python 3.12 (`uv`), FastAPI / Uvicorn, Pydantic v2, Docker Compose (`dev` & `prod` profiles).
- **Zero-Coupling Boundaries:**
  - `contract` and `allocator` core have zero HTTP, FastAPI, or GUI imports.
  - `api` has zero GUI imports.
  - `gui/static` has zero external CDN dependencies (offline-ready self-contained HTML/CSS/JS).

---

## 3. Functional Requirements

| ID | Requirement | Implementing Module(s) | Status |
|---|---|---|---|
| **FR-1: Canonical Schema & Validation** | Parse and strictly validate `BuildingConfig`, `RequestsPayload`, `ElevatorState`, `SimulationOutput`, and `OutputEventRow` against [elevator-contract.schema.json](file:///Users/jonathantzfania/Desktop/smart-elevator-system/src/smart_elevator/contract/elevator-contract.schema.json) and enforce all 8 semantic validation rules (`Rule 1`–`Rule 8`). Reject booleans where numbers are expected, non-finite floats, and unknown properties. | `src/smart_elevator/contract/models.py`, `validator.py` | Implemented |
| **FR-2: Deterministic CSV I/O & Metrics** | Round-trip `requests.csv` (auto-sorted by `request_time`) and `output.csv` (`assign`, `pickup`, `dropoff`, optional `unboarded`), and compute aggregate metrics (`avg_wait_time_s`, `avg_transit_time_s`, `avg_total_time_s`, `max_wait_time_s`, `max_total_time_s`, `throughput_req_per_min`, `total_requests`, `completed_requests`, `unboarded_requests`). | `src/smart_elevator/contract/csv_io.py`, `metrics.py` | Implemented |
| **FR-3: Synthetic Traffic Generation** | Generate reproducible passenger `RequestsPayload` and CSV files from a `BuildingConfig` given `seed`, `duration_s`, `arrival_mode` (`uniform` or `poisson`), `request_count`, and `lobby_ratio`. Guarantee Rule 6 (`src != dst`, ≥1 elevator serves both floors). Provide CLI (`python -m smart_elevator.generator`). | `src/smart_elevator/generator/engine.py`, `options.py`, `__main__.py` | Implemented |
| **FR-4: Continuous Kinematics & LOOK Simulation** | Simulate elevator motion with exact acceleration/max-speed/deceleration (`triangular` vs `trapezoidal`), door open/close times, boarding times (`min_s`, `mean_s`), and LOOK stop-insertion (`insert_look_stops`) for standard and express cars. | `src/smart_elevator/simulator/kinematics.py`, `car.py`, `engine.py` | Implemented |
| **FR-5: Capacity Enforcement & Retry Handling** | Enforce `max_persons` and `max_weight_kg` at boarding (`>= 1` heavy passenger allowed into an empty car via empty-car heavy guard), re-queue unboarded passengers with retry caps (`AllocationError` on overflow), and record `unboarded` events. | `src/smart_elevator/simulator/car.py`, `engine.py` | Implemented |
| **FR-6: Pluggable Smart Allocation** | Provide `BaseAllocator` (`init`, `update_state`, `allocate`), built-in `smart_dd` (default), `fcfs`, and `scan` algorithms, `AlgorithmRegistry` with entry-point & drop-in `algorithms/` discovery, and a CLI benchmark runner (`python -m smart_elevator.allocator`). | `src/smart_elevator/allocator/base.py`, `registry.py`, `benchmark.py`, `algorithms/` | Implemented |
| **FR-7: HTTP Allocator & Simulation API** | Expose `POST /api/v1/init`, `POST /api/v1/update_state`, `POST /api/v1/allocate`, `GET /api/v1/health`, `GET /api/v1/meta/buildings`, `GET /api/v1/meta/algorithms`, `POST /api/v1/validate`, `POST /api/v1/generate`, `POST /api/v1/simulate`, and `POST /api/v1/replay`, plus `RemoteAllocatorClient` with matching `AllocatorProtocol` semantics. | `src/smart_elevator/api/app.py`, `sessions.py`, `client.py`, `routes_*.py` | Implemented |
| **FR-8: Interactive 3D Web Dashboard** | Provide a zero-CDN browser GUI to select or upload building configs, edit elevator/floor parameters with user-friendly error messages, generate/run simulations, compare algorithms side-by-side (`smart_dd` vs `fcfs`/`scan` or remote URL), and replay/scrub output logs in 3D. | `src/smart_elevator/gui/app.py`, `static/{index.html, styles.css, renderer3d.js, app.js}` | Implemented |

---

## 4. Semantic Validation Rules (`contract/validator.py`)

| Rule | Description |
|---|---|
| **Rule 1** | Elevator IDs within a building must be unique. |
| **Rule 2** | Every floor referenced by an elevator (`range` or `explicit`) must exist in `building.floors`. |
| **Rule 3** | Each elevator's `initial_floor` must belong to its own served floor set. |
| **Rule 4** | Floor `range.max >= range.min` (single-floor ranges allowed when equal). |
| **Rule 5** | `boarding_time.min_s <= boarding_time.mean_s`. |
| **Rule 6** | Every request must have `src_floor != dst_floor` and at least one elevator serving both `src_floor` and `dst_floor`. |
| **Rule 7** | `building.lobby_floor` must exist in `building.floors`. |
| **Rule 8** | Every `allocate()` response must match the request's `request_id` and select an eligible elevator serving both `src_floor` and `dst_floor`. |

---

## 5. Non-Functional Requirements

| ID | Category | Requirement | Verification |
|---|---|---|---|
| **NFR-1** | **Determinism** | Identical inputs and seeds produce identical requests, allocations, kinematic timestamps, and metrics across in-process and remote HTTP execution. | Verified across `test_generator.py`, `test_engine.py`, `test_allocators.py`, `test_remote_client.py` |
| **NFR-2** | **Session Isolation & Safety** | API session manager isolates concurrent `session_id` states, enforces capacity limits (`max_sessions`), and rejects malformed payloads with HTTP 400/404/422. | Verified in `tests/api/test_allocator_api.py` |
| **NFR-3** | **Online Sensor Resilience** | Allocators tolerate omitted optional telemetry (`current_floor`, `direction`, `door_state`, `passengers_count`, `load_kg` set to `None`). | Verified in `test_allocators.py` & `test_allocator_api.py` |
| **NFR-4** | **Package Decoupling** | Core packages (`contract`, `generator`, `simulator`, `allocator`) carry zero web/GUI dependencies; `api` carries zero GUI imports; `gui` uses zero external CDNs. | Verified by AST/import inspection tests in `contract`, `generator`, `simulator`, `allocator`, `api`, and `gui` |
| **NFR-5** | **Performance & Efficiency** | `smart_dd` outperforms `fcfs` and `scan` on multi-car traffic benchmarks (e.g., `Ariel Tower`). | Verified in `test_smart_dd_beats_fcfs_and_scan_on_ariel_tower` |


---

## ESP32 Hardware Edge Allocator Scope

- **FR-ESP-1 (Must):** The `smart_dd` allocation algorithm shall run standalone on an **ESP32-C6 (MicroPython)** device (`esp32/smart_dd.py` + `esp32/main.py`) hosting a private Wi-Fi Access Point (`SmartElevator-ESP32`, `192.168.4.1:8000`) and exposing the `RemoteAllocatorClient` HTTP/JSON endpoints (`/health`, `/api/allocator/sessions`, `/init`, `/update_state`, `/allocate`, `DELETE`).
- **NFR-ESP-1 (Must):** Decisions produced by `esp32/smart_dd.py` shall be **100% identical** to `src/smart_elevator/allocator/algorithms/smart_dd.py` on identical seeded workloads (verified by `tests/allocator/test_esp32_parity.py`).
