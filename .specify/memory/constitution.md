<!--
Sync Impact Report
- Version change: 1.1.0 -> 1.2.0
- Modified sections: Principle III (added isolated .esp-venv/ host exception for macOS USB flashing), Scope & Build Order (promoted ESP32-C6 edge integration from Deferred Scope to completed Component #7: 007-esp32-edge)
- Follow-up TODOs: None (all 7 components implemented and hardware-verified)
-->

# Smart Elevator Allocation System Constitution

## Core Principles

### I. Strict Shared Contract Compliance (NON-NEGOTIABLE)
All configuration files (`config.json`), request streams (`requests.csv`), simulation logs (`output.csv`), and runtime messages (`SimulationConfig`, `Request`, `Response`, `ElevatorState`) MUST strictly conform to the class-agreed JSON Schema (Draft 2020-12, `additionalProperties: false` everywhere) and all 8 semantic validation rules in `CONTRACT.md`. Units MUST remain consistent across every component: `time_s` as float seconds `>= 0` from `t = 0`, integer floors (negative = basement, `0` = ground), speed in `floors/s`, acceleration in `floors/s²`, and weight in `kg`.
*Rationale*: Guarantees full interoperability so our Request Generator, Simulator, and Allocation Algorithm can plug into any classmate's components without modification.

### II. Clean Component Isolation & Open API Boundary
The system MUST be structured into six decoupled components built sequentially: `contract/`, `generator/`, `simulator/`, `allocator/`, `api/`, and `gui/`. Core domain packages (`contract/`, `generator/`, `simulator/`, `allocator/`) MUST contain zero HTTP, web framework, or GUI dependencies. The Simulator and Allocator MUST communicate strictly through the contract interface (`init(SimulationConfig)`, `update_state(ElevatorState)`, `allocate(Request) -> Response`) via a pluggable client supporting both in-process execution and remote HTTP calls through `api/`—ensuring the allocator is never locked to our simulator and remains open to external simulators, classmates' tools, and future ESP32 hardware.
*Rationale*: Enforces clean OOP/OOD architecture, enables fast headless benchmarking, and preserves a hardware-agnostic boundary.

### III. Docker-Only Execution Environment (NON-NEGOTIABLE)
All Python execution, `uv` dependency management, `pytest` runs, `ruff` checks, and `specify` CLI commands MUST execute strictly inside the `smart-elevator-dev` Docker container (`docker compose exec -T dev ...`). No `.venv/` directory may be created on the host or inside `/workspace` (`UV_PROJECT_ENVIRONMENT=/opt/uv/venv`). *Exception (macOS USB flashing only):* Because Docker Desktop for macOS cannot pass `/dev/cu.usbmodem*` serial devices into Linux containers, an isolated, gitignored `.esp-venv/` containing only `esptool`, `mpremote`, and `ESP32_GENERIC_C6.bin` is permitted strictly for flashing the ESP32-C6 hardware over USB.
*Rationale*: Ensures a reproducible Linux/Python 3.12 environment and keeps the host system Python clean.

### IV. Determinism & Exact Kinematics
All stochastic operations (traffic generation, per-passenger normal `boarding_time_s` clamped at `min`, and passenger weights) MUST use deterministic RNGs seeded from `SimulationConfig.seed` so identical inputs produce identical `requests.csv` and `output.csv` outputs. Elevator motion MUST implement symmetric constant acceleration/deceleration (trapezoidal and triangular velocity profiles), door open/close timings, zoned/express floor sets, and full-cabin re-requests (an unboarded passenger issues a new `Request` with a new `request_id`).
*Rationale*: Enables fair, repeatable algorithm comparisons and matches the shared physical model.

### V. Component-by-Component Verification & Measurable Optimization
Every component MUST ship with automated `pytest` unit and integration tests verifying happy paths, all 8 semantic validation rules, negative schema/input cases, determinism, and edge cases, passing inside Docker before starting the next component. Allocation algorithms MUST be benchmarked against simple baselines (e.g., FCFS / Nearest-Car / SCAN) on the primary objective—minimizing total journey time (`DROPOFF - ASSIGN`)—while also reporting wait time (`PICKUP - ASSIGN`) and ride time (`DROPOFF - PICKUP`).
*Rationale*: Prevents regressions across incremental builds and provides verifiable metrics for the final report.

## Scope & Build Order

- **Language & Runtime**: Python 3.12 inside `smart-elevator-dev` (`pydantic` v2 + `jsonschema` for contract models/validation; FastAPI added in Component #5 `api/`).
- **Sequential Spec Kit Build Order**:
  1. `001-contract` (`contract/`) — JSON Schema, Pydantic models, CSV I/O, and 8-rule semantic validator.
  2. `002-generator` (`generator/`) — Deterministic time-based request auto-generator (`requests.csv`).
  3. `003-simulator` (`simulator/`) — Building physics & discrete-event simulator (`output.csv` + metrics).
  4. `004-allocator` (`allocator/`) — Baselines + Smart Destination-Dispatch (`smart_dd` v3) + benchmarks.
  5. `005-api` (`api/`) — Thin FastAPI gateway (Allocator API + Simulation/Replay API).
  6. `006-gui` (`gui/`) — Interactive zero-CDN HiDPI 3D Canvas visualization & comparison dashboard.
  7. `007-esp32-edge` (`esp32/`) — Zero-dependency MicroPython `v1.29.0` ESP32-C6 edge port of `smart_dd` + HTTP/1.1 Keep-Alive server + Wi-Fi AP Hotspot (Assignment ToDo #11, implemented & hardware-verified).

## Component-by-Component Spec Kit Workflow

- **One Shared Constitution**: This single constitution governs the entire repository.
- **Per-Component Cycle (ALL STEPS MANDATORY)**: Each component MUST execute all six phases in order: `/speckit-specify` → `/speckit-clarify` → `/speckit-plan` → `/speckit-tasks` → `/speckit-analyze` → `/speckit-implement`. Neither `/speckit-clarify` nor `/speckit-analyze` may be skipped.
- **Component Gate**: All `pytest` tests for the active component MUST pass inside `smart-elevator-dev` before starting `/speckit-specify` for the next component.

## Governance

- This constitution supersedes ad-hoc practices across all specifications, plans, tasks, and code reviews.
- Amendments require updating `.specify/memory/constitution.md` with a Sync Impact Report comment and incrementing the semantic version (MAJOR for incompatible principle changes, MINOR for new principles or scope changes, PATCH for clarifications).

**Version**: 1.2.0 | **Ratified**: 2026-12-01 | **Last Amended**: 2026-12-14
