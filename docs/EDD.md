# Engineering Design Document (EDD)

## 1. Plain-English Overview

This document explains how the contract validator, JSON API bridge, seeded people generator, kinematics simulator (`BasicSimulator`), algorithm registry, and 3D GUI server are built internally.

---

## 2. How the Simulator (`BasicSimulator`) Is Built

Located in [src/smart_elevator/simulator/engine.py](../src/smart_elevator/simulator/engine.py):

1. **Kinematics (`travel_time_s`):** Computes exact travel time in floors/s using symmetric constant acceleration (`acceleration_floors_per_s2`) up to `max_speed_floors_per_s`, cruise at max speed, and symmetric deceleration.
2. **Seeded Base-Stat Randomness (`random.Random(config.seed)`):**
   - `door_open_s` / `door_close_s`: base duration scaled by seeded Gaussian jitter (`σ = 0.08`, clamped `>= 0.5 × base`).
   - `boarding_time_s`: seeded Normal(`mean`, `std`) clamped at `min` — sampled for **every** entering (`PICKUP`) and exiting (`DROPOFF`) passenger.
   - `travel_time_s`: base kinematics scaled by subtle seeded jitter (`σ = 0.03`, clamped `>= 0.9 × base`).
   - `avg_person_weight_kg`: each passenger's weight is sampled uniformly within **±50%** (`[0.5, 1.5] × avg_person_weight_kg`).
3. **JSON API Allocation Pass:** Sends `SimulationConfig` once via `configure_json`, pushes `ElevatorState` JSON telemetry before each request via `update_state_json`, and dispatches each `Request` via `allocate_json` (re-validating every `Response`).
4. **Stop Execution & Capacity-Limited Group Boarding:**
   - When an elevator opens its doors at `cur_floor`, **all** onboard passengers with `dst == cur_floor` exit first (`alight_total_s = Σ _sample_boarding_s`).
   - Next, **all** waiting passengers assigned to that elevator at `cur_floor` (`req.time_s <= arrival_open_t`) try to board together up to both `max_persons` and `max_weight_kg` (`board_total_s = Σ _sample_boarding_s`). Anyone who doesn't fit remains waiting for the next visit.
   - Departure time is `arrival_open_t + alight_total_s + board_total_s + door_close_s`.

---

## 3. How the 3D Multi-Algorithm GUI Is Built

Located in [src/smart_elevator/gui/server.py](../src/smart_elevator/gui/server.py):

- **HTTP Endpoints:** `GET /` (self-contained HTML5 3D canvas + Building/Elevator stats UI), `GET /api/state`, and `POST /api/simulate?horizon_s=...&avg_weight_kg=...` (validates `SimulationConfig` JSON, runs all algorithms in `algorithms/`, returns 200 or 400).
- **3D Rendering:** Pure HTML5 `<canvas>` perspective projection with drag-to-orbit and scroll-to-zoom, rendering one transparent glass building per discovered algorithm side-by-side.
- **Stop Grouping & Door Sync (`buildElevatorStops` / `elevatorMotionState`):**
  - Groups simultaneous `(floor, time_s)` events into a single stop (per `CONTRACT.md` §12), holding doors open for `paxCount × boarding_mean_s`.
  - Elevators stay stationary while idle (`t <= moveStartT`), stop completely before opening doors, close doors completely before moving, and pause automatically when all algorithms finish (`Replay` button).

---

## 4. Sequence Diagram

```mermaid
sequenceDiagram
    participant UI as Browser (localhost:8001)
    participant Srv as GUI Server
    participant Reg as discover_algorithms()
    participant Sim as BasicSimulator
    participant Bridge as JsonAllocatorBridge
    participant Algo as Algorithm Plugin

    UI->>Srv: POST /api/simulate (SimulationConfig JSON)
    Srv->>Srv: parse_simulation_config() + generate_people_requests()
    Srv->>Reg: discover_algorithms("algorithms/")
    loop For each discovered algorithm
        Srv->>Sim: BasicSimulator(config, bridge, avg_weight_kg).run(requests)
        Sim->>Bridge: configure_json(config)
        Bridge->>Algo: configure(config)
        loop For each Request
            Sim->>Bridge: update_state_json(state) & allocate_json(req)
            Bridge->>Algo: update_state(state) & allocate(req)
            Algo-->>Bridge: Response
            Bridge-->>Sim: Validated Response JSON
        end
        Sim-->>Srv: list[OutputCsvRow]
    end
    Srv-->>UI: 200 OK (all runs for side-by-side 3D rendering)
```
