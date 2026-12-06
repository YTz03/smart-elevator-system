# Software Requirements Specification (SRS)

## 1. Purpose, Goal & Problem Statement

### Goal
Design an end-to-end system for a smart elevator allocation system.

### Problem Statement
Given a multi-story building with a set of (smart) elevators, we would like to design a system for optimizing the allocation of an elevator upon a “call”. The allocation should be done in real time (online), and the overall objective function should minimize the overall waiting time (the time between calling an elevator and getting to the destination).

### Core Features
1. **Destination Dispatch Systems:** Instead of pressing an "up" or "down" button in the lobby (or any other floor), passengers select their target floor beforehand using a keypad, keycard, or mobile app. The system groups people going to the same or adjacent floors into the same elevator car, cutting down on unnecessary stops.
2. **Sensors and Real-Time Monitoring:** Cabins are packed with sensors that track speed, position, weight load, vibrations, and door obstructions. This data ensures safe operation and feeds directly into the building's central control network.
3. **AI and Traffic Algorithms:** Advanced software analyzes passenger patterns, rush-hour crowds, and peak traffic times to dynamically assign the best elevator car for every request.

---

## 2. Functional Requirements

| ID | Priority | Description |
|---|---|---|
| **FR-1** | Must | Parse and validate `SimulationConfig` JSON payloads against the Draft 2020-12 JSON Schema (`CONTRACT.md`), rejecting unknown keys (`additionalProperties: false`). |
| **FR-2** | Must | Enforce all `CONTRACT.md` Section 13 semantic rules: unique elevator IDs, elevator floors subset of building floors, valid `initial_floor`, `max >= min`, `min <= mean`, `src != dst`, valid `lobby_floor`, and eligible elevator assignment. |
| **FR-3** | Must | Provide a language/transport-agnostic JSON API bridge (`JsonAllocatorBridge`) enabling any compliant simulator to configure, send `ElevatorState` telemetry, and dispatch `Request` calls to any compliant allocator. |
| **FR-4** | Must | Support destination-dispatch `Request` → `Response` allocation in real time, validating that the assigned elevator serves both `src` and `dst`. |
| **FR-5** | Must | Emit contract-compliant `OutputCsvRow` events (`ASSIGN`, `PICKUP`, `DROPOFF`) for every served request so total time (`DROPOFF - ASSIGN`) can be computed. |
| **FR-6** | Should | Simulate full elevator kinematics (acceleration, max speed, doors, stochastic boarding time) using the configured `seed`. *(Planned)* |
| **FR-7** | Should | Implement an intelligent online allocation algorithm minimizing total waiting + travel time using live `ElevatorState` telemetry. *(Planned)* |

---

## 3. Non-Functional Requirements

| ID | Priority | Description |
|---|---|---|
| **NFR-1** | Must | **Interoperability:** Any allocator or simulator adhering to `CONTRACT.md` must plug into the system without code changes. |
| **NFR-2** | Must | **Determinism:** Given the same `SimulationConfig` (including `seed`) and `requests.csv`, simulation runs must be reproducible. |
| **NFR-3** | Must | **Environment Portability:** All code and tests must run cleanly in Python 3.12 inside the Docker dev container (`smart-elevator-dev`). |
| **NFR-4** | Must | **Fail-Fast Validation:** Invalid JSON payloads or protocol misuse (e.g., allocating before configuring) must raise explicit domain exceptions (`ContractValidationError`, `AllocationError`). |

---

## 4. External Interface Requirements

| ID | Interface | Format |
|---|---|---|
| **EIR-1** | Configuration Input | `SimulationConfig` JSON conforming to `elevator-contract.schema.json` |
| **EIR-2** | Live Telemetry | `ElevatorState` JSON (`elevator_id`, `time_s`, `floor`, `queue`, optional `persons`, `load_kg`) |
| **EIR-3** | Call & Assignment | `Request` JSON (`request_id`, `time_s`, `src`, `dst`) ↔ `Response` JSON (`request_id`, `elevator_id`) |
| **EIR-4** | Batch I/O | `requests.csv` (`request_id,time_s,src,dst`) and `output.csv` (`request_id,time_s,src,dst,elevator_id,event,floor`) |

---

## 5. Use Cases

### UC-01: Configure Simulation & Allocator
- **Preconditions:** A valid `SimulationConfig` JSON file exists.
- **Main Flow:** Simulator sends `SimulationConfig` JSON to `JsonAllocatorBridge.configure_json()` → bridge validates schema & Section 13 rules → allocator initializes internal building/elevator state.
- **Alternative / Error Flow:** Invalid JSON or rule violation → raises `ContractValidationError`; allocator remains unconfigured.

### UC-02: Report Live Elevator Telemetry
- **Preconditions:** `UC-01` completed.
- **Main Flow:** Simulator sends `ElevatorState` JSON to `update_state_json()` → bridge validates elevator ID and fields → allocator updates its internal model.
- **Alternative / Error Flow:** Unconfigured bridge → raises `AllocationError`; unknown `elevator_id` → raises `ContractValidationError`.

### UC-03: Dispatch Destination Call & Receive Assignment
- **Preconditions:** `UC-01` completed.
- **Main Flow:** Simulator sends `Request` JSON to `allocate_json()` → bridge validates request → allocator returns `Response` → bridge re-validates response eligibility → simulator records `ASSIGN`, `PICKUP`, `DROPOFF` events.
- **Alternative / Error Flow:** Allocator returns an elevator that does not serve `src` or `dst` → bridge raises `ContractValidationError`.

```mermaid
flowchart TD
    Sim([Simulator]) --> UC1["UC-01: Configure Building"]
    Sim --> UC2["UC-02: Send ElevatorState"]
    Sim --> UC3["UC-03: Dispatch Request"]
    UC1 --> Alloc([Allocator])
    UC2 --> Alloc
    UC3 --> Alloc
```

---

## 6. Requirements Traceability Matrix

| Req ID | Use Case | Design Ref (SDD) | Test Case (STD) |
|---|---|---|---|
| FR-1 | UC-01 | SDD §2.1 (`contract`) | TC-03, TC-04, TC-13 |
| FR-2 | UC-01, UC-03 | SDD §2.1 (`contract`) | TC-05..TC-12 |
| FR-3 | UC-01, UC-02, UC-03 | SDD §2.2 (`api`) | TC-14, TC-15 |
| FR-4 | UC-03 | SDD §2.2, §2.3 | TC-12, TC-15, TC-17 |
| FR-5 | UC-03 | SDD §2.4 (`simulator`) | TC-13, TC-15 |
| NFR-1 | UC-01..03 | SDD §2.2, ADR-02 | TC-14, TC-15 |
| NFR-3 | All | SDD §5 (Deployment) | TC-01, TC-02 |
| NFR-4 | UC-01..03 | SDD §2.1, §2.2 | TC-04..TC-12, TC-16, TC-17 |
