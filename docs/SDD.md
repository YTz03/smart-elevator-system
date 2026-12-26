# Software Design Description (SDD)
## Smart Elevator System

**Version:** 3.0  
**Status:** Implemented & Hardware-Verified Architecture  
**Related Docs:** [SRS.md](file:///Users/jonathantzfania/Desktop/smart-elevator-system/docs/SRS.md) | [EDD.md](file:///Users/jonathantzfania/Desktop/smart-elevator-system/docs/EDD.md) | [ALGORITHM.md](file:///Users/jonathantzfania/Desktop/smart-elevator-system/docs/ALGORITHM.md) | [CONCLUSION.md](file:///Users/jonathantzfania/Desktop/smart-elevator-system/docs/CONCLUSION.md)

---

## 1. Architectural Overview

The system is structured as a layered Python package (`src/smart_elevator/`) plus a standalone zero-dependency MicroPython edge firmware (`esp32/`) with strict dependency direction—inner domain packages have zero dependencies on HTTP or UI frameworks:

```
gui (FastAPI static mount + HiDPI 3D Canvas client)
 └── api (FastAPI app, session manager, RemoteAllocatorClient)
      ├── simulator (kinematics, LOOK car model, discrete-event engine)
      │    └── [Remote HTTP] ──► esp32 (ESP32-C6 MicroPython AP @ 192.168.4.1)
      ├── allocator (BaseAllocator, Registry, smart_dd v3, fcfs, scan, benchmark)
      └── generator (seeded uniform/poisson traffic generator)
           └── contract (Pydantic models, JSON Schema, 8 rules, CSV I/O, metrics)
```

---

## 2. Module Responsibilities

### 2.1 `contract` (`src/smart_elevator/contract/`)
- [models.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/src/smart_elevator/contract/models.py) — Strict Pydantic v2 models (`SimulationConfig`, `Building`, `Elevator`, `Request`, `ElevatorState`, `Response`, `OutputCsvRow`, `SimulationMetrics`) with `extra="forbid"`, boolean-as-number rejection, and finite float checks.
- [validator.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/src/smart_elevator/contract/validator.py) — JSON Schema validator ([elevator-contract.schema.json](file:///Users/jonathantzfania/Desktop/smart-elevator-system/src/smart_elevator/contract/elevator-contract.schema.json)) plus semantic validation for Rules 1–8.
- [csv_io.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/src/smart_elevator/contract/csv_io.py) — Deterministic CSV parsers/writers for `requests.csv` (auto-sorted by `time_s`) and `output.csv`.
- [metrics.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/src/smart_elevator/contract/metrics.py) — Computes wait, ride, and total time averages/maxima and completed/unboarded counts.
- [exceptions.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/src/smart_elevator/contract/exceptions.py) — Typed validation and allocation exceptions.

### 2.2 `generator` (`src/smart_elevator/generator/`)
- [options.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/src/smart_elevator/generator/options.py) — `GeneratorOptions` (`num_requests`, `duration_s`, `arrival_mode`, `lobby_ratio`, `lobby_depart_ratio`).
- [engine.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/src/smart_elevator/generator/engine.py) — Generates Rule-6-compliant `Request` lists using `random.Random(seed)` with `uniform` or `poisson` inter-arrival sampling and lobby traffic weighting.
- [__main__.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/src/smart_elevator/generator/__main__.py) — CLI entrypoint for generating `requests.csv` from a building JSON.

### 2.3 `simulator` (`src/smart_elevator/simulator/`)
- [kinematics.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/src/smart_elevator/simulator/kinematics.py) — Exact analytical travel-time and position-at-time solver supporting both `triangular` (short hops never reaching `max_speed`) and `trapezoidal` (cruise phase) motion profiles.
- [car.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/src/smart_elevator/simulator/car.py) — Per-elevator state machine managing door lifecycle (`IDLE`, `MOVING`, `DOORS_OPENING`, `DOORS_CLOSING`), boarding delays, passenger capacity (`max_persons`, `max_weight_kg` with empty-car heavy guard), and LOOK stop insertion.
- [engine.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/src/smart_elevator/simulator/engine.py) — Priority-queue discrete-event simulation loop communicating with any `AllocatorProtocol` (`init` -> online `update_state` -> `allocate`) and handling capacity retries up to a safety cap.
- [protocol.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/src/smart_elevator/simulator/protocol.py) & [stub.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/src/smart_elevator/simulator/stub.py) — Structural `AllocatorProtocol`, `ValidatingAllocatorAdapter`, and minimal deterministic stub for isolated simulator tests.

### 2.4 `allocator` (`src/smart_elevator/allocator/`)
- [base.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/src/smart_elevator/allocator/base.py) — `BaseAllocator` with shared `init`, `update_state`, `allocate`, `_safe_persons`, `_safe_load_kg`, `_record_assignment`, and shared `insert_look_stops` trajectory helper. Defines `DEFAULT_ALGORITHM = "smart_dd"`.
- `algorithms/` — Built-in algorithms:
  - [smart_dd.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/src/smart_elevator/allocator/algorithms/smart_dd.py) — `SmartDestinationDispatchAllocator` (passenger-level multi-wave LOOK trajectory simulation, waiting/onboard reconciliation across `update_state()`, makespan & marginal delay weighting, adaptive up/down-peak sectoring, and exclusive-floor scarcity).
  - [fcfs.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/src/smart_elevator/allocator/algorithms/fcfs.py) — `FCFSAllocator` (shortest active queue + distance tie-break).
  - [scan.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/src/smart_elevator/allocator/algorithms/scan.py) — `SCANAllocator` (directional elevator sweep heuristic).
- [registry.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/src/smart_elevator/allocator/registry.py) — `AlgorithmRegistry` with built-in registration, automatic file discovery in `algorithms/`, programmatic registration, and optional `--plugins-dir` `*.py` plugin discovery (`init` or `configure`).
- [benchmark.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/src/smart_elevator/allocator/benchmark.py) & [__main__.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/src/smart_elevator/allocator/__main__.py) — Multi-algorithm benchmark runner and formatted comparison table CLI.

### 2.5 `api` (`src/smart_elevator/api/`)
- [app.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/src/smart_elevator/api/app.py) — FastAPI application factory (`create_app`) with CORS middleware and modular routers.
- [sessions.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/src/smart_elevator/api/sessions.py) — Thread-safe `SessionManager` isolating concurrent allocator instances by `session_id` with configurable session capacity limits.
- [routes_allocator.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/src/smart_elevator/api/routes_allocator.py) — Contract HTTP endpoints: `/api/allocator/sessions`, `/api/allocator/sessions/{id}/{init,update_state,allocate}`, `DELETE /api/allocator/sessions/{id}`.
- [routes_simulation.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/src/smart_elevator/api/routes_simulation.py) — Simulation & comparison endpoints: `/api/validate-config`, `/api/generate-requests`, `/api/simulate` (local or remote URL), `/api/replay`.
- [routes_meta.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/src/smart_elevator/api/routes_meta.py) — Catalog & health endpoints: `/api/health`, `/api/presets`, `/api/algorithms`.
- [client.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/src/smart_elevator/api/client.py) — `RemoteAllocatorClient` implementing `AllocatorProtocol` over HTTP (`httpx`) for drop-in remote/ESP32 allocator evaluation inside the simulator.

### 2.6 `gui` (`src/smart_elevator/gui/`)
- [app.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/src/smart_elevator/gui/app.py) — `create_gui_app` and `mount_gui` compose the `api` FastAPI app and mount [static/](file:///Users/jonathantzfania/Desktop/smart-elevator-system/src/smart_elevator/gui/static/) at `/` without modifying core API routes.
- [static/renderer3d.js](file:///Users/jonathantzfania/Desktop/smart-elevator-system/src/smart_elevator/gui/static/renderer3d.js) — Interactive isometric/3D building shaft, car, door, passenger, and floor-indicator renderer.
- [static/app.js](file:///Users/jonathantzfania/Desktop/smart-elevator-system/src/smart_elevator/gui/static/app.js) — State controller for building presets & custom JSON loading, inline building/elevator editor with friendly error reporting, side-by-side comparison mode (including Remote / ESP32 URLs), and timeline replay scrubber.

### 2.7 `esp32` (`esp32/`)
- [smart_dd_esp.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/esp32/smart_dd_esp.py) — Zero-dependency `SmartDDEspAllocator` operating on raw contract JSON dicts (`math` + built-ins only), with 100% parity to `smart_dd.py`.
- [http_server.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/esp32/http_server.py) — Pure `socket` HTTP/1.1 Keep-Alive server implementing `/api/health` and the `/api/allocator/sessions` endpoints with single-session bounded RAM and periodic `gc.collect()`.
- [main.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/esp32/main.py) — ESP32-C6 boot script configuring Wi-Fi AP Hotspot (`SmartElevator-ESP` / `12345678`, `192.168.4.1`, channel 6, `txpower=13.0`) and starting the HTTP server on port `80`.
- [README.md](file:///Users/jonathantzfania/Desktop/smart-elevator-system/esp32/README.md) — Flashing, upload, and 3D GUI connection instructions.

---

## 3. Low-Level Design: Main Classes, Public Methods & Parameters

### 3.1 `contract` (`models.py`, `validator.py`, `csv_io.py`, `metrics.py`)

| Class / Function | Public Methods & Parameters |
|---|---|
| `SimulationConfig(seed, building)` | Root validated simulation configuration dataclass/Pydantic model. |
| `Building(name, floors, elevators, address=None, metadata=None)` | `all_floors() -> set[int]`, `get_elevator(elevator_id: int) -> Elevator`, `eligible_elevators(src: int, dst: int) -> list[Elevator]` |
| `Elevator(id, floors, initial_floor, max_weight_kg, max_persons, door_open_s, door_close_s, max_speed_floors_per_s, acceleration_floors_per_s2, boarding_time_s)` | `served_floors() -> set[int]`, `serves(src: int, dst: int) -> bool` |
| `Request(request_id, time_s, src, dst)` | Immutable destination-dispatch passenger request. |
| `Response(request_id, elevator_id)` | Immutable allocator assignment response. |
| `ElevatorState(elevator_id, time_s, floor, queue, persons=None, load_kg=None)` | Online telemetry snapshot sent before allocation. |
| `OutputCsvRow(request_id, time_s, src, dst, elevator_id, event, floor)` | Canonical `output.csv` event row (`ASSIGN`, `PICKUP`, `DROPOFF`). |
| Validators | `parse_simulation_config(raw)`, `parse_request(raw, building=None)`, `parse_response(raw, request=None, building=None)`, `parse_elevator_state(raw, building=None)`, `parse_output_csv_row(raw)`, `validate_request_for_building(request, building)`, `validate_response_for_request(response, request, building)`, `validate_elevator_state_for_building(state, building)` |
| CSV I/O & Metrics | `read_requests_csv(path_or_stream, building=None)`, `write_requests_csv(requests, path_or_stream, building=None)`, `read_output_csv(path_or_stream)`, `write_output_csv(rows, path_or_stream)`, `compute_metrics(rows) -> SimulationMetrics` |

### 3.2 `generator` (`options.py`, `engine.py`)

| Class / Function | Public Methods & Parameters |
|---|---|
| `GeneratorOptions(num_requests=None, duration_s=20.0, arrival_mode="uniform", default_cap=100, default_fallback_count=50, lobby_ratio=0.5, lobby_depart_ratio=0.6)` | Configuration container for deterministic traffic generation. |
| `generate_requests(config: SimulationConfig, options: GeneratorOptions \| None = None) -> list[Request]` | Generates Rule-6-compliant `Request` list from `config.seed`. |
| `generate_requests_to_csv(config: SimulationConfig, destination, options: GeneratorOptions \| None = None) -> list[Request]` | Generates requests and writes sorted `requests.csv` to `destination`. |

### 3.3 `simulator` (`kinematics.py`, `car.py`, `options.py`, `engine.py`, `protocol.py`)

| Class / Function | Public Methods & Parameters |
|---|---|
| Kinematics helpers | `travel_time_s(distance_floors: int \| float, elevator: Elevator) -> float`, `position_at_time(start_floor: int \| float, target_floor: int \| float, elapsed_s: float, elevator: Elevator) -> float` |
| `ElevatorCar(spec: Elevator)` | `next_target() -> int \| None`, `floor_at(time_s: float, building_floors: set[int]) -> int`, `projected_queue() -> list[int]`, `to_elevator_state(time_s: float, building_floors: set[int]) -> ElevatorState` |
| Capacity helper | `can_board(onboard, passenger, spec) -> bool` |
| `SimulatorOptions(avg_person_weight_kg=75.0, weight_spread_ratio=0.5, max_re_requests_per_passenger=20)` | Controls passenger weight sampling and retry safety cap. |
| `BuildingSimulator(config: SimulationConfig, allocator: AllocatorProtocol, options: SimulatorOptions \| None = None)` | `run(requests: Iterable[Request]) -> SimulationResult`, `run_to_csv(requests: Iterable[Request], destination) -> SimulationResult` |
| `AllocatorProtocol` & `ValidatingAllocatorAdapter(allocator)` | `init(config: SimulationConfig) -> None`, `update_state(state: ElevatorState) -> None`, `allocate(request: Request) -> Response` |

### 3.4 `allocator` (`base.py`, `algorithms/*.py`, `registry.py`, `benchmark.py`)

| Class / Function | Public Methods & Parameters |
|---|---|
| `BaseAllocator` | `init(config: SimulationConfig) -> None`, `update_state(state: ElevatorState) -> None`, `allocate(request: Request) -> Response` |
| `FCFSAllocator()` | Baseline shortest-queue + distance tie-break allocator. |
| `SCANAllocator()` | Baseline directional sweep heuristic allocator. |
| `SmartDestinationDispatchAllocator(full_capacity_penalty_s=500.0, load_pressure_threshold=0.7, load_pressure_weight_s=15.0, assumed_person_weight_kg=75.0, marginal_delay_weight=0.40, makespan_weight=0.35, up_peak_sector_penalty_s=300.0, down_peak_sector_penalty_s=300.0, zone_scarcity_weight_s=12.0, weight_safety_factor=1.05)` | Optimized multi-wave LOOK trajectory destination-dispatch allocator (`smart_dd` v3). |
| `AlgorithmRegistry(include_builtins=True, auto_discover=True, algorithms_dir=None)` | `register(key, factory, display_name=None)`, `get(key="smart_dd")`, `create(key="smart_dd")`, `list_entries()` |
| Benchmark helpers | `run_benchmark(config, requests, *, algorithms=None, plugins_dir=None, simulator_options=None) -> list[BenchmarkEntry]`, `format_benchmark_table(entries) -> str` |

### 3.5 `api` (`app.py`, `sessions.py`, `client.py`)

| Class / Function | Public Methods & Parameters |
|---|---|
| `create_app(*, plugins_dir=None, preset_path=None, max_sessions=128, session_ttl_s=1800.0, remote_client_factory=None) -> FastAPI` | Constructs FastAPI gateway app with CORS and modular routers. |
| `SessionManager(plugins_dir=None, max_sessions=128, session_ttl_s=1800.0, clock=time.monotonic)` | `active_count() -> int`, `create_session(algorithm="smart_dd")`, `get_session(session_id)`, `init_session(session_id, config)`, `update_state(session_id, state)`, `allocate(session_id, request) -> Response`, `delete_session(session_id)` |
| `RemoteAllocatorClient(base_url, *, algorithm="smart_dd", timeout_s=10.0, http_client=None)` | `init(config)`, `update_state(state)`, `allocate(request) -> Response`, `close()` |

### 3.6 `gui` (`app.py`)

| Function | Signature & Responsibility |
|---|---|
| `mount_gui(application: FastAPI) -> FastAPI` | Mounts zero-CDN HiDPI 3D Canvas dashboard static assets at `/`. |
| `create_gui_app(*, plugins_dir=None, preset_path=None, max_sessions=128, session_ttl_s=1800.0, remote_client_factory=None) -> FastAPI` | Creates the combined API + 3D GUI FastAPI application. |

### 3.7 `esp32` (`smart_dd_esp.py`, `http_server.py`, `main.py`)

| Class / Function | Public Methods & Parameters |
|---|---|
| `SmartDDEspAllocator(...)` | `init(config_dict: dict) -> None`, `update_state(state_dict: dict) -> None`, `allocate(req_dict: dict) -> dict` |
| `AllocatorServiceState` | `create_session() -> str`, `get_session(sid: str)`, `delete_session(sid: str)` |
| HTTP server helpers | `create_server_socket(host="0.0.0.0", port=80)`, `serve_forever(sock, stop_flag=None)`, `run_server(host="0.0.0.0", port=80)` |
| Boot entrypoint | `start_hotspot()`, `main()` |

---

## 4. Architecture Decision Records (ADRs)

| ID | Decision | Rationale |
|---|---|---|
| **ADR-01** | **Pure Python Core with Pydantic v2 & Structural Protocols** | Keeps `contract`, `generator`, `simulator`, and `allocator` fast, testable, and decoupled from FastAPI/HTTP (`0` web imports in core). |
| **ADR-02** | **Kinematic Physics Solver (`kinematics.py`)** | Replaces discrete step approximations with exact analytical triangular/trapezoidal travel time and continuous position interpolation. |
| **ADR-03** | **Drop-in Algorithm Registry (`registry.py`)** | Automatically discovers any `BaseAllocator` subclass added to `allocator/algorithms/` or loaded from an optional `--plugins-dir` / registered programmatically without modifying core router/UI code. |
| **ADR-04** | **Session-Isolated HTTP Allocator + `RemoteAllocatorClient`** | Allows external teams, remote microservices, or edge hardware (ESP32) to compete against built-in allocators inside the exact same simulator loop and metrics pipeline. |
| **ADR-05** | **Zero-CDN Self-Contained Web GUI** | Ensures the visualization dashboard loads reliably offline (including when the host Mac is connected to the ESP32 Hotspot) and inside Docker containers with no external JS/CSS dependencies. |
| **ADR-06** | **Zero-Dependency MicroPython (`v1.29.0`) on ESP32-C6 + HTTP/1.1 Keep-Alive & AP Hotspot** | Keeps edge firmware in Python (100% parity-testable in `pytest` on PC/Docker without C++ toolchain overhead), avoids lwIP `TIME_WAIT` socket exhaustion via Keep-Alive, and uses AP Hotspot mode (`192.168.4.1`) for reliable routerless demos. |
| **ADR-07** | **Docker-First Development + Isolated `.esp-venv/` for macOS USB Flashing** | Docker Desktop for macOS cannot pass `/dev/cu.usbmodem*` into containers; isolating `esptool`, `mpremote`, and `ESP32_GENERIC_C6.bin` inside a gitignored `.esp-venv/` keeps macOS system Python completely clean. |
