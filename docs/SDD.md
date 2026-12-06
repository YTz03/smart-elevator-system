# Software Design Document (SDD)

## 1. Big Picture Summary

The system is built around a strict, shared JSON contract (`CONTRACT.md`) so that our building **Simulator** can interoperate with *any* compliant **Allocator** algorithm, and our algorithms can plug into *any* classmate's simulator. Every message (`SimulationConfig`, `ElevatorState`, `Request`, `Response`) passes through `JsonAllocatorBridge`, which validates both JSON Schema (Draft 2020-12) and Section 13 semantic rules. Algorithms placed in the top-level `algorithms/` folder are automatically discovered and executed side-by-side in the 3D visual simulation on the exact same building, `seed`, and generated passenger requests.

### C4 Context Diagram

```mermaid
flowchart LR
    User["User / Browser (localhost:8001)"] <--> GUI["3D Simulation Server (smart_elevator.gui)"]
    GUI --> Gen["People Generator (seeded)"]
    GUI --> Reg["Algorithm Registry (algorithms/*.py)"]
    GUI --> Sim["BasicSimulator (Kinematics + Capacity)"]
    Sim -- "JSON (CONTRACT.md)" --> Bridge["JsonAllocatorBridge"]
    Bridge -- "Validated Models" --> Alloc["Discovered Allocators (FCFS, Batch Pickup, ...)"]
```

---

## 2. Component Breakdown

### 2.1 `src/smart_elevator/contract/`
- **What it does:** Holds the extracted JSON Schema (`elevator-contract.schema.json`), strict Pydantic v2 models (`extra="forbid"`), custom exceptions, and Section 13 semantic validators.
- **Inputs -> Outputs:** Raw JSON strings or dicts -> Validated domain models (`SimulationConfig`, `ElevatorState`, `Request`, `Response`, `OutputCsvRow`) or `ContractValidationError`.
- **Why it's separate:** Single source of truth for the class contract, preventing schema drift.

### 2.2 `src/smart_elevator/api/`
- **What it does:** Defines `AllocatorProtocol` and `JsonAllocatorBridge` to decouple simulators from allocation algorithms over strict JSON payloads.
- **Inputs -> Outputs:** JSON strings (`SimulationConfig`, `ElevatorState`, `Request`) -> Validated JSON `Response` string.
- **Why it's separate:** Enforces dependency inversion for cross-team interoperability.

### 2.3 `src/smart_elevator/allocator/` & `algorithms/`
- **What it does:** `registry.py` (`discover_algorithms`) dynamically scans `algorithms/*.py` for classes implementing `AllocatorProtocol`. Concrete algorithms (`fcfs_shortest_queue.py`, `batch_pickup.py`) live exclusively in `algorithms/`.
- **Inputs -> Outputs:** `SimulationConfig`, `ElevatorState`, `Request` -> `Response`.
- **Why it's separate:** Enables zero-boilerplate drop-in comparison of multiple algorithms.

### 2.4 `src/smart_elevator/generator/`
- **What it does:** Generates deterministic, seed-controlled destination-dispatch `Request`s scaled 1:1 with `People` (`metadata.occupants`) within a configurable `horizon_s` request time frame.
- **Inputs -> Outputs:** `SimulationConfig`, `horizon_s` -> chronologically sorted `list[Request]`.
- **Why it's separate:** Guarantees every compared algorithm receives the exact same passenger workload.

### 2.5 `src/smart_elevator/simulator/`
- **What it does:** `BasicSimulator` simulates elevator kinematics (acceleration, max speed, symmetric deceleration), seeded base-stat randomness (`door_open_s`, `door_close_s`, `boarding_time_s`, travel time, ±50% `avg_person_weight_kg`), and capacity-limited group boarding (`max_persons`, `max_weight_kg`).
- **Inputs -> Outputs:** `SimulationConfig`, `list[Request]`, `JsonAllocatorBridge`, `avg_person_weight_kg` -> `list[OutputCsvRow]`.
- **Why it's separate:** Isolates building physics and capacity constraints from allocation logic.

### 2.6 `src/smart_elevator/gui/`
- **What it does:** Zero-dependency HTTP server (`server.py`, `__main__.py`) serving a 3-column interactive 3D transparent building comparison UI (`GET /`, `GET /api/state`, `POST /api/simulate?horizon_s=...&avg_weight_kg=...`).
- **Inputs -> Outputs:** User edits to Building/Elevator stats -> live validated `CONTRACT.md` JSON simulation across all discovered algorithms.
- **Why it's separate:** Keeps presentation and browser rendering decoupled from core simulation logic.

---

## 3. Architectural Decision Records (ADRs)

### ADR-01: Dual Validation (JSON Schema Draft 2020-12 + Pydantic v2)
- **Why Chosen:** Guarantees 100% fidelity to `CONTRACT.md` JSON Schema while enforcing all 8 Section 13 cross-field rules.

### ADR-02: JSON-Wire Bridge (`JsonAllocatorBridge`)
- **Why Chosen:** Enforces the exact wire format from day one so our simulator works with any classmate's allocator and vice versa.

### ADR-03: Drop-In `algorithms/` Plugin Folder
- **Why Chosen:** Any `.py` file implementing `AllocatorProtocol` is automatically discovered and rendered as an additional 3D building on the same seed for fair side-by-side comparison.

### ADR-04: Zero-Dependency 3D HTML5 Canvas Server inside Docker
- **Why Chosen:** Works out of the box from a Linux Docker container to Windows browser (`http://localhost:8001`) with zero external JS/Python GUI dependencies.
