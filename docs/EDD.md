# Engineering Design Document (EDD)
## Smart Elevator System

**Version:** 2.0  
**Status:** Verified Implementation  
**Related Docs:** [SDD.md](file:///Users/jonathantzfania/Desktop/smart-elevator-system/docs/SDD.md) | [CONTRACT.md](file:///Users/jonathantzfania/Desktop/smart-elevator-system/docs/CONTRACT.md) | [ALGORITHM.md](file:///Users/jonathantzfania/Desktop/smart-elevator-system/docs/ALGORITHM.md)

---

## 1. End-to-End Execution Pipeline

```
BuildingConfig + GeneratorOptions
        │
        ▼
[1] Generator (seed, uniform/poisson, lobby_ratio) ──► RequestsPayload (Rule 6 guaranteed)
        │
        ▼
[2] Simulator Engine (Event Priority Queue + Kinematics + LOOK Car State Machine)
        │    ▲
        │    ├── init(BuildingConfig, initial_states)
        │    ├── update_state(timestamp_s, list[ElevatorState])   [online state push]
        │    └── allocate(PassengerRequest) ──► elevator_id     [Rule 8 validated]
        ▼
    AllocatorProtocol
     ├── In-Process: SmartDestinationDispatchAllocator ("smart_dd") / FCFS / SCAN
     └── Remote HTTP: RemoteAllocatorClient ──► POST /api/v1/{init,update_state,allocate}
        │
        ▼
[3] OutputEventRow[] + SimulationMetrics + CSV Export / 3D Replay
```

---

## 2. Kinematic & Car State Machine Details

### 2.1 Continuous Travel Profile (`simulator/kinematics.py`)
Given travel distance $d = |z_{\text{target}} - z_{\text{start}}|$, `max_speed` ($v_{\max}$), `acceleration` ($a$), and `deceleration` ($b$):
- **Threshold distance:** $d_{\text{full}} = \frac{v_{\max}^2}{2a} + \frac{v_{\max}^2}{2b}$.
- **Trapezoidal profile** ($d \ge d_{\text{full}}$): accelerates to $v_{\max}$, cruises at $v_{\max}$, and decelerates to rest.
- **Triangular profile** ($d < d_{\text{full}}$): reaches peak speed $v_{\text{peak}} = \sqrt{\frac{2 d a b}{a + b}} < v_{\max}$ before immediately decelerating.
- `position_at_time(t)` analytically computes vertical position $z(t)$ at any timestamp $t$, allowing mid-transit `update_state` snapshots to report the exact nearest building floor even for express cars skipping intermediate floors.

### 2.2 Door & Boarding Lifecycle (`simulator/car.py`)
1. Car arrives at target floor $\rightarrow$ transitions `closed` $\rightarrow$ `opening` (`door_open_time_s`).
2. Doors reach `open`:
   - Alighting passengers exit (`dropoff` event logged).
   - Waiting passengers for this floor/direction attempt to board up to `max_persons` and `max_weight_kg` (with an empty-car heavy guard so a single passenger heavier than `max_weight_kg` can still ride alone rather than deadlocking).
   - Boarding duration per stop uses `boarding_time.min_s` / `mean_s`.
   - Passengers left behind due to full capacity are re-queued for reallocation (`retry_count` guarded by a safety cap).
3. Doors transition `open` $\rightarrow$ `closing` (`door_close_time_s`). Late-arriving passengers at the source floor while doors are `opening` or `closing` are handled deterministically without violating door/capacity invariants.

---

## 3. Sequence Diagram: Online Simulation Step

```
SimulatorEngine          CarStateMachine          AllocatorProtocol / API
      │                         │                            │
      ├── init(building, cars) ─┼───────────────────────────►│
      │                         │                            │
      │  [Request Arrival @ t]  │                            │
      ├── update_state(t, cars) ┼───────────────────────────►│
      ├── allocate(request) ────┼───────────────────────────►│
      │◄─ elevator_id ──────────┼────────────────────────────┤
      │                         │                            │
      ├── assign_request() ────►│ (LOOK insert src & dst)    │
      │                         ├── move (triangular/trap.)  │
      │                         ├── doors opening -> open    │
      │                         ├── pickup / capacity check  │
      │                         ├── doors closing -> closed  │
      │                         ├── move to dst -> dropoff   │
      ▼                         ▼                            ▼
```

---

## 4. API & Session Architecture (`src/smart_elevator/api/`)

### 4.1 Endpoints Summary

| Method & Path | Purpose |
|---|---|
| `GET /api/v1/health` | Liveness check and active session count |
| `GET /api/v1/meta/buildings` | Built-in building presets (`Ariel Tower`, `2-Car Shuttle`, etc.) |
| `GET /api/v1/meta/algorithms` | Discovered allocators from `AlgorithmRegistry` (`smart_dd`, `fcfs`, `scan`, plugins) |
| `POST /api/v1/init` | Initialize a stateful allocator session (`session_id`, `algorithm`, `building`, `initial_states`) |
| `POST /api/v1/update_state` | Push live `ElevatorState[]` snapshot to an existing session |
| `POST /api/v1/allocate` | Request an `elevator_id` decision for one `PassengerRequest` |
| `POST /api/v1/validate` | Validate a `BuildingConfig` (Rules 1–5, 7) and optional `RequestsPayload` (Rule 6) |
| `POST /api/v1/generate` | Generate deterministic `RequestsPayload` from `BuildingConfig` + `GeneratorOptions` |
| `POST /api/v1/simulate` | Run local (`algorithm`) and/or remote (`remote_url`) simulation and return events + metrics |
| `POST /api/v1/replay` | Validate uploaded `OutputEventRow[]` / `output.csv` and compute canonical `SimulationMetrics` |

### 4.2 Error Handling & GUI Resilience
- Contract validation errors return structured HTTP `422` / `400` responses; missing sessions return `404`.
- The GUI translates Pydantic/Rule validation details into concise, human-readable inline messages (e.g., mismatched `initial_floor` vs floor range) so operators can fix edits without reading raw stack traces.


---

## ESP32 MicroPython Firmware (`esp32/`)

- **`esp32/smart_dd.py` (`SmartDDAllocator`):** Mirrors every constant, kinematics formula (`_estimate_travel_s`), LOOK trajectory simulation (`_simulate_trajectory`), peak-regime detector (`_detect_peak_regime`), and sector ranker (`_sector_target_rank`) of `src/smart_elevator/allocator/algorithms/smart_dd.py` using plain dicts and lists for MicroPython RAM compatibility.
- **`esp32/main.py` (`start_softap`, `handle_request`, `serve`):** Reads HTTP/1.1 requests over raw TCP sockets, routes `/health` and `/api/allocator/sessions/*` to `SmartDDAllocator`, returns JSON responses, and calls `gc.collect()` after every request.
- **`esp32/flash.ps1`:** Enters MicroPython Raw REPL (`Ctrl-A`), clears stale files (preserving `boot.py`), writes `smart_dd.py` and `main.py` in base64 chunks, and triggers a soft reboot (`Ctrl-D`).
