# Software Requirements Specification (SRS)
## Smart Elevator System

**Version:** 3.0  
**Status:** Implemented & Hardware-Verified (7 Components, 73/73 Tests Passing)  
**Contract Reference:** [CONTRACT.md](file:///Users/jonathantzfania/Desktop/smart-elevator-system/docs/CONTRACT.md) | [elevator-contract.schema.json](file:///Users/jonathantzfania/Desktop/smart-elevator-system/src/smart_elevator/contract/elevator-contract.schema.json)

---

## 1. Purpose & Scope

The **Smart Elevator System** is an extensible, deterministic discrete-event elevator simulation, traffic generation, smart allocation, REST API, 3D visualization, and ESP32-C6 edge-deployment platform. It implements and extends the JSON/HTTP & CSV interface defined in [CONTRACT.md](file:///Users/jonathantzfania/Desktop/smart-elevator-system/docs/CONTRACT.md) across seven decoupled components:

1. **`contract`** (`src/smart_elevator/contract/`) — Canonical Pydantic v2 data models, JSON Schema validation, 8 semantic invariant rules, deterministic CSV I/O, and aggregate performance metrics.
2. **`generator`** (`src/smart_elevator/generator/`) — Seeded synthetic passenger traffic generator supporting `uniform` and `poisson` arrival modes with lobby weighting and Rule 6 guarantees.
3. **`simulator`** (`src/smart_elevator/simulator/`) — Continuous kinematics engine (`trapezoidal` and `triangular` velocity profiles), LOOK car routing, door state machine, capacity enforcement, and retry handling.
4. **`allocator`** (`src/smart_elevator/allocator/`) — Pluggable allocator interface (`BaseAllocator`), built-in `smart_dd` (Smart Destination Dispatch v3), `fcfs`, and `scan` algorithms, drop-in algorithm auto-discovery, and benchmarking CLI.
5. **`api`** (`src/smart_elevator/api/`) — FastAPI REST server providing session-isolated allocator endpoints (`/api/allocator/sessions/...`), simulation/comparison endpoints, replay validation, and `RemoteAllocatorClient`.
6. **`gui`** (`src/smart_elevator/gui/`) — Zero-CDN FastAPI-served HiDPI 3D Canvas dashboard for configuring buildings, running/comparing allocators side-by-side (including remote ESP32 URLs), and replaying output CSVs.
7. **`esp32`** (`esp32/`) — Zero-dependency MicroPython (`v1.29.0`) edge port of `smart_dd` (`SmartDDEspAllocator`) + HTTP/1.1 Keep-Alive socket server and Wi-Fi AP Hotspot (`SmartElevator-ESP` at `http://192.168.4.1`) running on **ESP32-C6-WROOM-1**.

---

## 2. System Stakeholders & Operating Environment

- **Host / Container Runtime:** Python 3.12 (`uv`), FastAPI / Uvicorn, Pydantic v2, Docker Compose (`dev` container `smart-elevator-dev`, port `8001 -> 8000`).
- **Edge Hardware Runtime:** `ESP32-C6-WROOM-1` (`MCN8`, 160 MHz RISC-V, 512 KB SRAM, 8 MB Flash, Wi-Fi 6) flashed with official MicroPython `v1.29.0` via an isolated `.esp-venv/` (`esptool` + `mpremote`) with zero global macOS installs.
- **Zero-Coupling Boundaries:**
  - `contract` and `allocator` core have zero HTTP, FastAPI, or GUI imports.
  - `api` has zero GUI imports.
  - `gui/static` has zero external CDN dependencies (offline-ready self-contained HTML/CSS/JS).
  - `esp32/` has zero third-party Python dependencies (only MicroPython-compatible `math`, `json`, `socket`, `gc`, `time`, `network`).

---

## 3. Functional Requirements

| ID | Requirement | Implementing Module(s) | Status |
|---|---|---|---|
| **FR-1: Canonical Schema & Validation** | Parse and strictly validate `SimulationConfig`, `Request`, `ElevatorState`, `Response`, and `OutputCsvRow` against [elevator-contract.schema.json](file:///Users/jonathantzfania/Desktop/smart-elevator-system/src/smart_elevator/contract/elevator-contract.schema.json) and enforce all 8 semantic validation rules (`Rule 1`–`Rule 8`). Reject booleans where numbers are expected, non-finite floats, and unknown properties. | `src/smart_elevator/contract/models.py`, `validator.py` | Implemented |
| **FR-2: Deterministic CSV I/O & Metrics** | Round-trip `requests.csv` (auto-sorted by `time_s`) and `output.csv` (`ASSIGN`, `PICKUP`, `DROPOFF`), and compute aggregate metrics (`wait_time_s`, `ride_time_s`, `total_time_s` averages/maxima, `completed_count`, `unboarded_count`). | `src/smart_elevator/contract/csv_io.py`, `metrics.py` | Implemented |
| **FR-3: Synthetic Traffic Generation** | Generate reproducible passenger `Request` lists and CSV files from a `SimulationConfig` given `seed`, `duration_s`, `arrival_mode` (`uniform` or `poisson`), `num_requests`, and `lobby_ratio`/`lobby_depart_ratio`. Guarantee Rule 6 (`src != dst`, ≥1 elevator serves both floors). Provide CLI (`python -m smart_elevator.generator`). | `src/smart_elevator/generator/engine.py`, `options.py`, `__main__.py` | Implemented |
| **FR-4: Continuous Kinematics & LOOK Simulation** | Simulate elevator motion with exact acceleration/max-speed/deceleration (`triangular` vs `trapezoidal`), door open/close times, boarding times (`min`, `mean`, `std`), and directional LOOK routing (`_pick_look_stop`, `next_target`, `projected_queue`) for standard and express cars. | `src/smart_elevator/simulator/kinematics.py`, `car.py`, `engine.py` | Implemented |
| **FR-5: Capacity Enforcement & Retry Handling** | Enforce `max_persons` and `max_weight_kg` at boarding (`>= 1` heavy passenger allowed into an empty car via empty-car heavy guard), re-queue unboarded passengers with retry caps (`AllocationError` on overflow), and record `ASSIGN`-only retry lineage. | `src/smart_elevator/simulator/car.py`, `engine.py` | Implemented |
| **FR-6: Pluggable Smart Allocation** | Provide `BaseAllocator` (`init`, `update_state`, `allocate`), built-in `smart_dd` v3 (default, with passenger-level multi-wave trajectory simulation and adaptive peak sectoring), `fcfs`, and `scan` algorithms, `AlgorithmRegistry` with programmatic registration & drop-in `*.py` discovery (`algorithms/` and `--plugins-dir`), and a CLI benchmark runner (`python -m smart_elevator.allocator`). | `src/smart_elevator/allocator/base.py`, `registry.py`, `benchmark.py`, `algorithms/` | Implemented |
| **FR-7: HTTP Allocator & Simulation API** | Expose `POST /api/allocator/sessions`, `GET /api/allocator/sessions/{id}`, `POST /api/allocator/sessions/{id}/{init,update_state,allocate}`, `DELETE /api/allocator/sessions/{id}`, `GET /api/health`, `GET /api/algorithms`, `GET /api/presets`, `POST /api/validate-config`, `POST /api/generate-requests`, `POST /api/simulate`, and `POST /api/replay`, plus `RemoteAllocatorClient` with matching `AllocatorProtocol` semantics. | `src/smart_elevator/api/app.py`, `sessions.py`, `client.py`, `routes_*.py` | Implemented |
| **FR-8: Interactive 3D Web Dashboard** | Provide a zero-CDN browser GUI to select or upload building configs, edit elevator/floor parameters with user-friendly error messages, generate/run simulations, compare algorithms side-by-side (`smart_dd` vs `fcfs`/`scan` or remote ESP32 URL), and replay/scrub output logs in 3D. | `src/smart_elevator/gui/app.py`, `static/{index.html, styles.css, renderer3d.js, app.js}` | Implemented |
| **FR-9: ESP32-C6 Edge Allocator Firmware** | Provide a zero-dependency MicroPython port of `smart_dd` (`SmartDDEspAllocator`) + HTTP/1.1 Keep-Alive server (`http_server.py`) and Wi-Fi AP Hotspot (`main.py`, `SmartElevator-ESP` at `http://192.168.4.1`) with 100% parity against local `smart_dd`. | `esp32/smart_dd_esp.py`, `http_server.py`, `main.py`, `README.md` | Implemented & Flashed |

---

## 4. Semantic Validation Rules (`contract/validator.py`)

| Rule | Description |
|---|---|
| **Rule 1** | Elevator IDs within a building must be unique. |
| **Rule 2** | Every floor referenced by an elevator (`range` or `explicit`) must exist in `building.floors`. |
| **Rule 3** | Each elevator's `initial_floor` must belong to its own served floor set. |
| **Rule 4** | Floor `range.max >= range.min` (single-floor ranges allowed when equal). |
| **Rule 5** | `boarding_time_s.min <= boarding_time_s.mean`. |
| **Rule 6** | Every request must have `src != dst` and at least one elevator serving both `src` and `dst`. |
| **Rule 7** | `building.metadata.lobby_floor` must exist in `building.floors`. |
| **Rule 8** | Every `allocate()` response must match the request's `request_id` and select an eligible elevator serving both `src` and `dst`. |

---

## 5. Non-Functional Requirements

| ID | Category | Requirement | Verification |
|---|---|---|---|
| **NFR-1** | **Determinism & Edge Parity** | Identical inputs and seeds produce identical requests, allocations, kinematic timestamps, and metrics across in-process Python, remote HTTP `api`, and ESP32 MicroPython `smart_dd_esp`. | Verified across `test_generator.py`, `test_engine.py`, `test_allocators.py`, `test_remote_client.py`, `test_esp32_allocator.py` |
| **NFR-2** | **Session Isolation & Safety** | API session manager isolates concurrent `session_id` states, enforces capacity limits (`max_sessions`), and rejects malformed payloads with HTTP `400`/`404`/`409`/`422`/`429`. | Verified in `tests/api/test_allocator_api.py` |
| **NFR-3** | **Online Sensor Resilience** | Allocators tolerate omitted optional telemetry (`persons`, `load_kg` set to `None`) while preserving waiting-passenger capacity tracking in `smart_dd`. | Verified in `test_allocators.py`, `test_allocator_api.py`, `test_esp32_allocator.py` |
| **NFR-4** | **Package Decoupling** | Core packages (`contract`, `generator`, `simulator`, `allocator`) carry zero web/GUI imports; `api` carries zero GUI imports; `gui` uses zero external CDNs; `esp32/` uses zero third-party packages. | Verified by AST/import inspection tests in `contract`, `generator`, `simulator`, `allocator`, `api`, `gui`, and `esp32` |
| **NFR-5** | **Performance & Optimality** | `smart_dd` outperforms `fcfs` and `scan` across light, normal, heavy, up-peak, down-peak, interfloor, burst, and heterogeneous express+local regimes (`-12.5%` vs `fcfs`, `-23.7%` vs `scan` across 14 held-out scenarios). | Verified in `test_allocators.py` (`test_smart_dd_beats_baselines_across_traffic_regimes`, `test_smart_dd_burst_capacity_awareness_prevents_herding`, `test_smart_dd_beats_fcfs_and_scan_on_ariel_tower`) |
