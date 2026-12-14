# Engineering Design Document (EDD)
## Smart Elevator System

**Version:** 3.0  
**Status:** Verified Implementation & Hardware-Deployed  
**Related Docs:** [SDD.md](file:///Users/jonathantzfania/Desktop/smart-elevator-system/docs/SDD.md) | [CONTRACT.md](file:///Users/jonathantzfania/Desktop/smart-elevator-system/docs/CONTRACT.md) | [ALGORITHM.md](file:///Users/jonathantzfania/Desktop/smart-elevator-system/docs/ALGORITHM.md)

---

## 1. End-to-End Execution Pipeline

```
SimulationConfig + GeneratorOptions
        │
        ▼
[1] Generator (seed, uniform/poisson, lobby_ratio) ──► Request[] (Rule 6 guaranteed)
        │
        ▼
[2] Simulator Engine (Event Priority Queue + Kinematics + LOOK Car State Machine)
        │    ▲
        │    ├── init(SimulationConfig)
        │    ├── update_state(ElevatorState)   [online state push]
        │    └── allocate(Request) ──► elevator_id [Rule 8 validated]
        ▼
    AllocatorProtocol
     ├── In-Process: SmartDestinationDispatchAllocator ("smart_dd") / FCFS / SCAN
     └── Remote HTTP: RemoteAllocatorClient ──► POST /api/allocator/sessions/{id}/{init,update_state,allocate}
                                                   └── Local FastAPI OR ESP32-C6 Hotspot (http://192.168.4.1)
        │
        ▼
[3] OutputCsvRow[] + SimulationMetrics + CSV Export / 3D Replay
```

---

## 2. Kinematic & Car State Machine Details

### 2.1 Continuous Travel Profile (`simulator/kinematics.py`)
Given travel distance $d = |\text{target} - \text{start}|$, `max_speed_floors_per_s` ($v_{\max}$), and symmetric `acceleration_floors_per_s2` ($a$):
- **Critical distance:** $d_{\text{crit}} = \frac{v_{\max}^2}{a}$.
- **Trapezoidal profile** ($d > d_{\text{crit}}$): accelerates to $v_{\max}$, cruises at $v_{\max}$, and decelerates to rest in $\frac{d}{v_{\max}} + \frac{v_{\max}}{a}$.
- **Triangular profile** ($d \le d_{\text{crit}}$): reaches peak speed $< v_{\max}$ and immediately decelerates in $2\sqrt{\frac{d}{a}}$.
- `position_at_time(t)` analytically computes continuous position at any timestamp $t$, allowing mid-transit `update_state` snapshots to report the last passed building floor even for express cars skipping intermediate floors.

### 2.2 Door & Boarding Lifecycle (`simulator/car.py`)
1. Car arrives at target floor $\rightarrow$ transitions `MOVING` $\rightarrow$ `DOORS_OPENING` (`door_open_s`).
2. Doors open (`DOORS_OPENED`):
   - Alighting passengers exit (`DROPOFF` event logged).
   - Waiting passengers at `current_floor` attempt to board in arrival order up to `max_persons` and `max_weight_kg` (with an empty-car heavy guard so a single passenger heavier than `max_weight_kg` can still ride alone rather than deadlocking).
   - Boarding/alighting duration per action is sampled via clamped normal distribution (`boarding_time_s.{mean, std, min}`).
   - Passengers left behind due to full capacity are re-queued as `<base_id>_retry<k>` requests (guarded by `max_re_requests_per_passenger`).
3. Doors transition `DOORS_CLOSING` (`door_close_s`) $\rightarrow$ `IDLE` or next LOOK leg.

---

## 3. Sequence Diagram: Online Simulation Step

```
BuildingSimulator        ElevatorCar              AllocatorProtocol / API / ESP32
      │                         │                            │
      ├── init(config) ─────────┼───────────────────────────►│
      ├── update_state(t=0) ────┼───────────────────────────►│
      │                         │                            │
      │  [Request Arrival @ t]  │                            │
      ├── update_state(car) ────┼───────────────────────────►│
      ├── allocate(request) ────┼───────────────────────────►│
      │◄─ Response(elevator_id) ┼────────────────────────────┤
      │                         │                            │
      ├── car.waiting.append() ►│ (LOOK insert src & dst)    │
      │                         ├── move (triangular/trap.)  │
      │                         ├── DOORS_OPENING -> OPENED  │
      │                         ├── PICKUP / capacity check  │
      │                         ├── DOORS_CLOSING -> next    │
      │                         ├── move to dst -> DROPOFF   │
      ▼                         ▼                            ▼
```

---

## 4. API & Session Architecture (`src/smart_elevator/api/`)

### 4.1 Endpoints Summary

| Method & Path | Purpose |
|---|---|
| `GET /api/health` | Liveness check, default algorithm, and active session count |
| `GET /api/presets` | Built-in reference building preset (`Ariel Tower` from `data/example.config.json`) |
| `GET /api/algorithms` | Discovered allocators from `AlgorithmRegistry` (`smart_dd`, `fcfs`, `scan`, plugins) |
| `POST /api/allocator/sessions` | Create an isolated allocator session (`algorithm`, defaults to `smart_dd`) |
| `GET /api/allocator/sessions/{id}` | Inspect session metadata and initialization status |
| `POST /api/allocator/sessions/{id}/init` | Initialize a session with `SimulationConfig` |
| `POST /api/allocator/sessions/{id}/update_state` | Push live `ElevatorState` snapshot to an existing session |
| `POST /api/allocator/sessions/{id}/allocate` | Request a `Response(request_id, elevator_id)` for one `Request` |
| `DELETE /api/allocator/sessions/{id}` | Close and clean up a session |
| `POST /api/validate-config` | Validate a `SimulationConfig` (Rules 1–5, 7) |
| `POST /api/generate-requests` | Generate deterministic `Request[]` + `requests.csv` from `SimulationConfig` + `GeneratorOptions` |
| `POST /api/simulate` | Run local (`algorithms`) and/or remote (`remote_allocators`) simulations and return events + metrics |
| `POST /api/replay` | Validate uploaded `output.csv` / events and compute canonical `SimulationMetrics` |

### 4.2 Error Handling & GUI Resilience
- Contract validation errors return structured HTTP `422` / `400` responses; missing sessions return `404`; uninitialized sessions return `409`; session limit reached returns `429`; remote allocator errors/timeouts return `502`/`504`.
- The GUI translates Pydantic/Rule validation details into concise, human-readable inline messages so operators can fix edits without reading raw stack traces.

---

## 5. ESP32-C6 Hardware & Edge Deployment Architecture (`esp32/`)

- **Target Hardware:** `ESP32-C6-WROOM-1` (`MCN8`, QFN40 rev v0.2, 160 MHz RISC-V, 512 KB SRAM, 8 MB Flash, 2.4 GHz Wi-Fi 6).
- **Firmware Runtime:** Official MicroPython `v1.29.0` (`ESP32_GENERIC_C6-20260824-v1.29.0.bin`) flashed at address `0x0` over USB UART (`/dev/cu.usbmodem5CF71187261`).
- **AP Hotspot Startup (`esp32/main.py`):**
  - MicroPython `v1.29.0` on ESP32-C6 requires `ap.active(False)` → `ap.active(True)` → `ap.config(ssid="SmartElevator-ESP", key="12345678", security=AUTH_WPA2_PSK, channel=6)` → `ap.config(txpower=13.0)` (avoids USB brownout at 20 dBm) → `ap.ifconfig(("192.168.4.1", "255.255.255.0", "192.168.4.1", "192.168.4.1"))`.
- **HTTP/1.1 Keep-Alive Socket Server (`esp32/http_server.py`):**
  - Reuses a single persistent TCP socket per `RemoteAllocatorClient` run (matching `Content-Length` reads + `Connection: keep-alive`), preventing lwIP `TIME_WAIT` socket exhaustion during 50–100+ request simulations.
  - Maintains a single active `AllocatorServiceState` session and runs `gc.collect()` on session reset/init and every 25 HTTP requests to bound heap usage.
- **macOS Container & USB Split:**
  - All development, `pytest` parity tests, `ruff`, and the 3D GUI run inside `smart-elevator-dev` Docker.
  - Because Docker Desktop on macOS cannot pass USB serial devices into Linux containers, only the USB flash/upload step runs on the macOS host inside a gitignored `.esp-venv/` (`esptool` + `mpremote`).
