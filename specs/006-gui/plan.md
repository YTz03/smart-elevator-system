# Implementation Plan: Interactive 3D Elevator Visualization & Comparison Dashboard

**Branch**: `006-gui` | **Date**: 2026-12-06 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/006-gui/spec.md`

## Summary

Implement `smart_elevator.gui`, preserving Omer's exact 3D transparent glass building visual identity and 3-column dark-slate layout (`origin/dev:src/smart_elevator/gui/server.py`) while cleanly separating static assets (`index.html`, `styles.css`, `renderer3d.js`, `app.js`) and delegating all simulation, validation, generation, comparison, and `output.csv` replay to `005-api`. Pre-loads the exact `Ariel Tower` preset (`-2..20`, `E1` + express `E2`) and runs a single `smart_dd` 3D building by default, with checkboxes for side-by-side 3D comparison (`fcfs`, `scan`, `smart_dd`, drop-ins, and optional remote/ESP32 URLs), a top `Simulate` / `Replay output.csv` switcher, playback speed/scrubber controls, and a compact metrics comparison & CSV export bar.

## Technical Context

**Language/Version**: Python 3.12 (FastAPI mount + launcher) + Vanilla HTML5 / CSS3 / ES2020 JavaScript (HTML5 Canvas 3D)  
**Primary Dependencies**: `smart_elevator.api` (`FastAPI`, `uvicorn` already installed in `pyproject.toml`); zero external JS/CSS CDNs or Node build tools  
**Storage**: Client-side browser state only (`DashboardState`); stateless server  
**Testing**: `pytest>=8.3,<9` (`fastapi.testclient.TestClient` serving `/`, `/static/*`, `/api/*`, plus AST isolation checks) and `ruff>=0.7` inside `smart-elevator-dev`  
**Target Platform**: Unified Docker container (`0.0.0.0:8000` → host `http://localhost:8001/`) + modern desktop browsers  
**Project Type**: Static browser frontend + thin FastAPI static mount & CLI launcher  
**Performance Goals**: 60 FPS HTML5 Canvas 3D rendering; < 2s initial load & simulation render on 50–100 requests  
**Constraints**: Zero CDN dependencies; zero GUI imports in `contract/`, `generator/`, `simulator/`, `allocator/`, or `api/`; 100% `CONTRACT.md` express-floor fidelity  
**Scale/Scope**: `src/smart_elevator/gui/` (3 Python modules + 4 static frontend files) and `tests/gui/` (`test_gui.py`)

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle / Gate | Pre-Design | Post-Design | Notes |
| :--- | :--- | :--- | :--- |
| **I. Strict Shared Contract Compliance** | PASS | PASS | All configs, requests, and `output.csv` replays validated via `005-api` (`001-contract`). Supports both `Range` and `Express List` floors. |
| **II. Clean Component Isolation & Open API** | PASS | PASS | `gui` wraps/consumes `api`; `api` and all 4 domain packages import zero `gui` modules. |
| **III. Docker-Only Execution Environment** | PASS | PASS | `pytest`, `ruff`, and `python -m smart_elevator.gui` run inside `smart-elevator-dev` (`8001:8000`). |
| **IV. Determinism & Exact Kinematics** | PASS | PASS | 3D timeline & metrics reflect deterministic `003-simulator` / `005-api` outputs identically. |
| **V. Component-by-Component Verification** | PASS | PASS | Automated `tests/gui/` suite + AST isolation + live browser/server smoke check inside Docker. |
| **Mandatory 6-Step Spec-Kit Cycle** | PASS | PASS | Executed `/speckit-specify` → `/speckit-clarify` → `/speckit-plan`; next `/speckit-tasks` → `/speckit-analyze` → `/speckit-implement`. |

## Project Structure

### Documentation (this feature)

```text
specs/006-gui/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── checklists/
│   └── requirements.md
├── contracts/
│   └── gui-contract.md
└── tasks.md
```

### Source Code (repository root)

```text
src/smart_elevator/gui/
├── __init__.py                  # Public exports (STATIC_DIR, app, create_gui_app, mount_gui)
├── __main__.py                  # Unified server launcher (python -m smart_elevator.gui)
├── app.py                       # Mounts static/ assets and GET / onto smart_elevator.api.create_app()
└── static/
    ├── index.html               # 3-column dark-slate UI shell (top mode switcher, 3D canvas, metrics bar, forms)
    ├── styles.css               # Dark-slate styling preserving Omer's layout + compact metrics & drawer styles
    ├── renderer3d.js            # 3D transparent glass building, orbit/zoom, sliding doors, stick figures & bubbles
    └── app.js                   # 005-api integration, form sync, playback/scrubber/speed, metrics & replay mode

tests/gui/
├── __init__.py
└── test_gui.py                  # Static asset serving, offline/no-CDN check, end-to-end API+GUI & AST isolation tests
```

**Structure Decision**: Keep `smart_elevator/gui/` purely focused on presentation (`static/*`) and thin FastAPI mounting (`app.py`, `__main__.py`) over `005-api` so zero simulation or validation logic is duplicated.

## Complexity Tracking

No Constitution violations — no complexity exceptions required.
