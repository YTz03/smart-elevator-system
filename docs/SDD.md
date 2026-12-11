# Software Design Description (SDD)
## Smart Elevator System

**Version:** 2.0  
**Status:** Implemented Architecture  
**Related Docs:** [SRS.md](file:///Users/jonathantzfania/Desktop/smart-elevator-system/docs/SRS.md) | [EDD.md](file:///Users/jonathantzfania/Desktop/smart-elevator-system/docs/EDD.md) | [ALGORITHM.md](file:///Users/jonathantzfania/Desktop/smart-elevator-system/docs/ALGORITHM.md)

---

## 1. Architectural Overview

The system is structured as a layered Python package (`src/smart_elevator/`) with strict dependency direction—inner domain packages have zero dependencies on HTTP or UI frameworks:

```
gui (FastAPI static mount + 3D WebGL/Canvas client)
 └── api (FastAPI app, session manager, RemoteAllocatorClient)
      ├── simulator (kinematics, LOOK car model, discrete-event engine)
      ├── allocator (BaseAllocator, Registry, smart_dd, fcfs, scan, benchmark)
      └── generator (seeded uniform/poisson traffic generator)
           └── contract (Pydantic models, JSON Schema, 8 rules, CSV I/O, metrics)
```

---

## 2. Module Responsibilities

### 2.1 `contract` (`src/smart_elevator/contract/`)
- [models.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/src/smart_elevator/contract/models.py) — Strict Pydantic v2 models (`BuildingConfig`, `ElevatorSpec`, `RequestsPayload`, `PassengerRequest`, `ElevatorState`, `AllocateResponse`, `OutputEventRow`, `SimulationMetrics`) with `extra="forbid"`, boolean-as-number rejection, and finite float checks.
- [validator.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/src/smart_elevator/contract/validator.py) — JSON Schema validator ([elevator-contract.schema.json](file:///Users/jonathantzfania/Desktop/smart-elevator-system/src/smart_elevator/contract/elevator-contract.schema.json)) plus semantic validation for Rules 1–8.
- [csv_io.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/src/smart_elevator/contract/csv_io.py) — Deterministic CSV parsers/writers for `requests.csv` (auto-sorted by `request_time`) and `output.csv`.
- [metrics.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/src/smart_elevator/contract/metrics.py) — Computes wait, transit, total time averages/maxima, throughput (`req/min`), and completion/unboarded counts.
- [exceptions.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/src/smart_elevator/contract/exceptions.py) — Typed validation and allocation exceptions.

### 2.2 `generator` (`src/smart_elevator/generator/`)
- [options.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/src/smart_elevator/generator/options.py) — `GeneratorOptions` (`seed`, `duration_s`, `arrival_mode`, `request_count`, `lobby_ratio`).
- [engine.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/src/smart_elevator/generator/engine.py) — Generates Rule-6-compliant `RequestsPayload` instances using `random.Random(seed)` with `uniform` or `poisson` inter-arrival sampling and lobby traffic weighting.
- [__main__.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/src/smart_elevator/generator/__main__.py) — CLI entrypoint for generating `requests.csv` from a building JSON.

### 2.3 `simulator` (`src/smart_elevator/simulator/`)
- [kinematics.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/src/smart_elevator/simulator/kinematics.py) — Exact analytical travel-time and position-at-time solver supporting both `triangular` (short hops never reaching `max_speed`) and `trapezoidal` (cruise phase) motion profiles.
- [car.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/src/smart_elevator/simulator/car.py) — Per-elevator state machine managing door lifecycle (`closed`, `opening`, `open`, `closing`), boarding delays, passenger capacity (`max_persons`, `max_weight_kg` with empty-car heavy guard), and LOOK stop insertion.
- [engine.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/src/smart_elevator/simulator/engine.py) — Priority-queue discrete-event simulation loop communicating with any `AllocatorProtocol` (`init` -> online `update_state` -> `allocate`) and handling capacity retries up to a safety cap.
- [protocol.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/src/smart_elevator/simulator/protocol.py) & [stub.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/src/smart_elevator/simulator/stub.py) — Structural `AllocatorProtocol` and minimal deterministic stub for isolated simulator tests.

### 2.4 `allocator` (`src/smart_elevator/allocator/`)
- [base.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/src/smart_elevator/allocator/base.py) — `BaseAllocator` with shared `init`, `update_state`, `allocate`, `_safe_persons`, `_safe_load_kg`, `_record_assignment`, and shared `insert_look_stops` trajectory helper. Defines `DEFAULT_ALGORITHM = "smart_dd"`.
- `algorithms/` — Built-in algorithms:
  - [smart_dd.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/src/smart_elevator/allocator/algorithms/smart_dd.py) — `SmartDestinationDispatchAllocator` (Trajectory Insertion Cost).
  - [fcfs.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/src/smart_elevator/allocator/algorithms/fcfs.py) — `FCFSAllocator` (lowest estimated pickup queue).
  - [scan.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/src/smart_elevator/allocator/algorithms/scan.py) — `SCANAllocator` (directional elevator sweep heuristic).
- [registry.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/src/smart_elevator/allocator/registry.py) — `AlgorithmRegistry` with built-in registration, automatic file discovery in `algorithms/`, and Python entry-point plugin loading.
- [benchmark.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/src/smart_elevator/allocator/benchmark.py) & [__main__.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/src/smart_elevator/allocator/__main__.py) — Multi-algorithm benchmark runner and formatted comparison table CLI.

### 2.5 `api` (`src/smart_elevator/api/`)
- [app.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/src/smart_elevator/api/app.py) — FastAPI application factory (`create_app`) with CORS middleware and modular routers.
- [sessions.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/src/smart_elevator/api/sessions.py) — Thread-safe `SessionManager` isolating concurrent allocator instances by `session_id` with configurable session capacity limits.
- [routes_allocator.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/src/smart_elevator/api/routes_allocator.py) — Contract HTTP endpoints: `/api/v1/init`, `/api/v1/update_state`, `/api/v1/allocate`.
- [routes_simulation.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/src/smart_elevator/api/routes_simulation.py) — Simulation & comparison endpoints: `/api/v1/validate`, `/api/v1/generate`, `/api/v1/simulate` (local or remote URL), `/api/v1/replay`.
- [routes_meta.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/src/smart_elevator/api/routes_meta.py) — Catalog & health endpoints: `/api/v1/health`, `/api/v1/meta/buildings`, `/api/v1/meta/algorithms`.
- [client.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/src/smart_elevator/api/client.py) — `RemoteAllocatorClient` implementing `AllocatorProtocol` over HTTP (`httpx`) for drop-in remote allocator evaluation inside the simulator.

### 2.6 `gui` (`src/smart_elevator/gui/`)
- [app.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/src/smart_elevator/gui/app.py) — Composes the `api` FastAPI app and mounts [static/](file:///Users/jonathantzfania/Desktop/smart-elevator-system/src/smart_elevator/gui/static/) at `/` without modifying core API routes.
- [static/renderer3d.js](file:///Users/jonathantzfania/Desktop/smart-elevator-system/src/smart_elevator/gui/static/renderer3d.js) — Interactive isometric/3D building shaft, car, door, passenger, and floor-indicator renderer.
- [static/app.js](file:///Users/jonathantzfania/Desktop/smart-elevator-system/src/smart_elevator/gui/static/app.js) — State controller for building presets & custom JSON loading, inline building/elevator editor with friendly error reporting, side-by-side comparison mode, and timeline replay scrubber.

---

## 3. Architecture Decision Records (ADRs)

| ID | Decision | Rationale |
|---|---|---|
| **ADR-01** | **Pure Python Core with Pydantic v2 & Structural Protocols** | Keeps `contract`, `generator`, `simulator`, and `allocator` fast, testable, and decoupled from FastAPI/HTTP (`0` web imports in core). |
| **ADR-02** | **Kinematic Physics Solver (`kinematics.py`)** | Replaces discrete step approximations with exact analytical triangular/trapezoidal travel time and continuous position interpolation. |
| **ADR-03** | **Drop-in Algorithm Registry (`registry.py`)** | Automatically discovers any `BaseAllocator` subclass added to `allocator/algorithms/` or registered via entry points without modifying core router/UI code. |
| **ADR-04** | **Session-Isolated HTTP Allocator + `RemoteAllocatorClient`** | Allows external teams or remote microservices to compete against built-in allocators inside the exact same simulator loop and metrics pipeline. |
| **ADR-05** | **Zero-CDN Self-Contained Web GUI** | Ensures the visualization dashboard loads reliably offline and inside air-gapped Docker containers with no external JS/CSS dependencies. |


---

## ESP32 Edge Deployment Architecture (`esp32/`)

The `esp32/` package provides a zero-dependency MicroPython deployment node for the ESP32-C6:
- **`esp32/smart_dd.py`:** Pure-MicroPython port of `SmartDestinationDispatchAllocator` operating on raw `CONTRACT.md` JSON `dict`s (`math` stdlib only).
- **`esp32/main.py`:** Starts a private SoftAP Wi-Fi network (`SmartElevator-ESP32`, IP `192.168.4.1`) and runs a lightweight `socket` HTTP/1.1 JSON server on port `8000` compatible with `smart_elevator.api.RemoteAllocatorClient`.
- **`esp32/flash.ps1`:** One-command Windows PowerShell uploader auto-detecting `VID_303A` ESP32 devices.

```mermaid
flowchart LR
    PC["PC Simulator / 3D GUI (localhost:8001)"] -- "Wi-Fi SoftAP (192.168.4.1:8000) HTTP/JSON" --> ESP["ESP32-C6 (esp32/main.py + esp32/smart_dd.py)"]
    ESP -- "Response JSON (elevator_id)" --> PC
```
