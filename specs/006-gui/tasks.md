---

description: "Task list for Interactive 3D Elevator Visualization & Comparison Dashboard (006-gui)"
---

# Tasks: Interactive 3D Elevator Visualization & Comparison Dashboard (`006-gui`)

**Input**: Design documents from `/specs/006-gui/`  
**Prerequisites**: `plan.md`, `spec.md`, `research.md`, `data-model.md`, `contracts/gui-contract.md`, `quickstart.md`

**Tests**: Included per Constitution Principle V (automated serving, offline/no-CDN, API+GUI integration, and AST isolation tests verified inside `smart-elevator-dev` Docker).

**Organization**: Tasks are grouped by user story to enable independent implementation and testing of each story.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (`US1`, `US2`, `US3`, `US4`)
- Include exact file paths in descriptions

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Prepare static asset folder and GUI test package structure

- [X] T001 Create `src/smart_elevator/gui/static/` directory and `tests/gui/__init__.py` matching `specs/006-gui/plan.md`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: FastAPI static asset mount + core dark-slate 3-column CSS layout required by all UI user stories

**⚠️ CRITICAL**: No user story work can begin until this phase is complete

- [X] T002 Implement `STATIC_DIR`, `mount_gui(application)`, `create_gui_app(...)`, and default `app` mounting `GET /` and `/static` onto `smart_elevator.api.create_app()` in `src/smart_elevator/gui/app.py` per `specs/006-gui/contracts/gui-contract.md`
- [X] T003 [P] Create the 3-column dark-slate layout styles preserving Omer's radial-gradient theme (`#1e293b` -> `#090d16`), top mode switcher (`Simulate` / `Replay output.csv`), compact metrics comparison bar, playback scrubber/speed bar, and collapsible Remote Allocator drawer in `src/smart_elevator/gui/static/styles.css`

**Checkpoint**: Foundation ready — user story implementation can now begin

---

## Phase 3: User Story 1 - Interactive 3D Building & Elevator Shaft Animation (Priority: P1) 🎯 MVP

**Goal**: Render Omer's 3-column dashboard pre-loaded with exact `Ariel Tower` (`-2..20`, `E1` + express `E2`) running `smart_dd` by default in a 3D transparent glass building with orbit/zoom, sliding doors, stick-figure passengers, playback controls, and left-hand Planned Courses + Request Log

**Independent Test**: Load `/` in a browser (or `TestClient`), confirm `Ariel Tower` + `smart_dd` startup run completes, verify 3D canvas animation + scrubber/speed controls + left-panel logs update cleanly

### Implementation for User Story 1

- [X] T004 [US1] Create the semantic 3-column HTML shell (header with mode switcher and `/docs` link, left Planned Courses & People Request Log panel, center playback/scrubber/speed bar + 3D Canvas + compact metrics bar, right Building & Elevator Specification form + Replay panel) in `src/smart_elevator/gui/static/index.html` with zero external CDN links
- [X] T005 [P] [US1] Implement the 3D transparent glass building renderer (orbit/zoom camera, floor slabs highlighting `lobby_floor`, express vs. served shaft indicators, smooth stop interpolation, sliding elevator doors, onboard counts, stick-figure passengers walking in/out with thought bubbles, and multi-building side-by-side layout) in `src/smart_elevator/gui/static/renderer3d.js`, matching `specs/006-gui/data-model.md` (`ElevatorStopSegment.floor`, `ElevatorStopSegment.moveStartT`, `ElevatorStopSegment.arriveT`, `ElevatorStopSegment.openEndT`, `ElevatorStopSegment.closeStartT`, `ElevatorStopSegment.departT`, `ElevatorMotionState.floor`, `ElevatorMotionState.doorOpen`, `CameraState.yaw`, `CameraState.pitch`, `CameraState.zoom`, `CameraState.dragging`)
- [X] T006 [US1] Implement initial startup bootstrap (`GET /api/presets` for exact `Ariel Tower` `-2..20` + `GET /api/algorithms` pre-checking `smart_dd` only), auto-run default simulation, playback loop (Play/Pause/Replay, Reset, timeline scrubber, speed selector), and live left-panel Planned Courses & People Request Log (`WAIT`, `RIDE`, `DONE`, `RETRY` badges) in `src/smart_elevator/gui/static/app.js`, matching `specs/006-gui/data-model.md` (`DashboardState.mode`, `DashboardState.draftConfig`, `DashboardState.availableAlgorithms`, `DashboardState.selectedAlgorithms`, `DashboardState.activeRuns`, `DashboardState.simTime`, `DashboardState.maxTime`, `DashboardState.running`, `DashboardState.speed`)

**Checkpoint**: User Story 1 is functional and independently testable (MVP ready)

---

## Phase 4: User Story 2 - Side-by-Side 3D Algorithm Comparison & Metrics Bar (Priority: P1)

**Goal**: Enable checking multiple algorithms (`fcfs`, `scan`, `smart_dd`, drop-ins, remote URLs) to render side-by-side 3D buildings with a compact metrics comparison bar and CSV downloads

**Independent Test**: Check `fcfs`, `scan`, and `smart_dd`, click **Apply & Simulate**, verify 3 side-by-side 3D buildings, winner highlighting on `avg_total_s`, visual comparison bars, and valid `requests.csv` / `output.csv` downloads

### Implementation for User Story 2

- [X] T007 [US2] Implement multi-algorithm checkbox selection (`fcfs`, `scan`, `smart_dd`, drop-ins), compact metrics comparison bar (avg/max wait, ride, total `DROPOFF - ASSIGN`, completed count, retries/unboarded, visual bars, winner badge + `% faster` delta), and one-click `requests.csv` / per-target `output.csv` downloads in `src/smart_elevator/gui/static/app.js`, matching `specs/006-gui/data-model.md` (`DashboardState.activeRequestsCsv`, `ComparisonMetricRow.key`, `ComparisonMetricRow.display_name`, `ComparisonMetricRow.source`, `ComparisonMetricRow.avg_wait_s`, `ComparisonMetricRow.avg_ride_s`, `ComparisonMetricRow.avg_total_s`, `ComparisonMetricRow.max_total_s`, `ComparisonMetricRow.completed_count`, `ComparisonMetricRow.retries_or_unboarded`, `ComparisonMetricRow.is_winner`, `ComparisonMetricRow.improvement_pct`)

**Checkpoint**: User Stories 1 and 2 deliver the complete 3D simulation & comparison dashboard

---

## Phase 5: User Story 3 - External `output.csv` Replay & Contract Inspector (Priority: P2)

**Goal**: Support switching to **Replay output.csv** mode, uploading/pasting any `config.json` + `output.csv`, inspecting standardized metrics, and playing back the 3D animation

**Independent Test**: Switch to **Replay output.csv**, load `Ariel Tower` config + valid `output.csv` (including `ASSIGN`-only rows), verify metrics + 3D playback, and verify invalid CSV shows an inline error banner

### Implementation for User Story 3

- [X] T008 [US3] Implement the top `Replay output.csv` mode switcher workflow (`config.json` paste/upload or "Use Current Building Config", `output.csv` file upload/paste, `POST /api/replay` validation, standardized metrics display including `unboarded_count`, and 3D playback + error banner handling) in `src/smart_elevator/gui/static/app.js`

**Checkpoint**: User Story 3 enables visual contract log inspection for external simulators

---

## Phase 6: User Story 4 - Structured Building/Elevator Form, Custom JSON & Remote Allocator Drawer (Priority: P2)

**Goal**: Provide structured building/elevator editing (including express floor lists), generator options, `requests.csv` upload, raw JSON inspection/validation, and a collapsible Remote Allocator / ESP32 URL drawer

**Independent Test**: Edit building/elevator fields (both Range and Express List), adjust generator options or upload `requests.csv`, add a remote allocator URL target in the drawer, and verify valid/invalid `CONTRACT.md` feedback

### Implementation for User Story 4

- [X] T009 [US4] Implement the structured right-hand Building & Elevator Specification form (supporting both `Range` and `Express List` floor specifications, `+ Add Elevator` / remove, generator options `num_requests`/`duration_s`/`arrival_mode`, `avg_person_weight_kg`, optional `requests.csv` upload, raw JSON editor with `POST /api/validate-config` check, and collapsible Remote Allocator / ESP32 URL drawer) in `src/smart_elevator/gui/static/app.js`, matching `specs/006-gui/data-model.md` (`DashboardState.remoteTargets`, `DashboardState.generatorOptions`, `DashboardState.simulatorOptions`, `DashboardState.uploadedRequestsCsv`)

**Checkpoint**: All four user stories are implemented and independently testable

---

## Phase 7: Polish, CLI Wiring & Docker Verification

**Purpose**: Finalize package exports, unified CLI server launcher, and automated Docker verification

- [X] T010 Finalize public exports (`STATIC_DIR`, `app`, `create_gui_app`, `mount_gui`) in `src/smart_elevator/gui/__init__.py` and implement unified server launcher (`python -m smart_elevator.gui`) in `src/smart_elevator/gui/__main__.py` per `specs/006-gui/contracts/gui-contract.md`
- [X] T011 [P] Write automated tests verifying `GET /`, `/static/{styles.css, renderer3d.js, app.js}` `200 OK`, zero external CDN URLs in static assets, preserved `/api/*` + `/docs` routes on `create_gui_app()`, and AST zero-GUI-import guard across `contract/`, `generator/`, `simulator/`, `allocator/`, and `api/` in `tests/gui/test_gui.py`
- [X] T012 Run full `pytest -v` test suite inside `smart-elevator-dev` Docker
- [X] T013 Run `ruff check src/smart_elevator/gui tests/gui` inside `smart-elevator-dev` Docker
- [X] T014 Run live `python -m smart_elevator.gui` smoke check inside `smart-elevator-dev` Docker verifying `/`, `/static/*`, `/api/health`, `/api/presets`, and `/docs` return `200 OK` per `specs/006-gui/quickstart.md`

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: Must complete first.
- **Foundational (Phase 2)**: Depends on Phase 1 — blocks all frontend stories.
- **User Story 1 (Phase 3 — P1)**: Depends on Phase 2 (`T004`, `T005` parallelizable before/alongside `T006`).
- **User Stories 2–4 (Phases 4–6)**: Build cleanly onto `src/smart_elevator/gui/static/app.js` in priority order (`T007` → `T008` → `T009`).
- **Polish & Verification (Phase 7)**: Depends on Phases 3–6.

### Parallel Opportunities

- `T003` (`styles.css`) can be authored in parallel with `T002` (`gui/app.py`).
- `T005` (`renderer3d.js`) can be authored in parallel with `T004` (`index.html`).
- `T011` (`tests/gui/test_gui.py`) can be written alongside `T010` (`__init__.py`, `__main__.py`).

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Complete Setup + Foundational (`T001`–`T003`).
2. Complete `index.html`, `renderer3d.js`, and core `app.js` bootstrap (`T004`–`T006`).
3. **STOP and VALIDATE**: Open `http://localhost:8001/` and see `Ariel Tower` running `smart_dd` in 3D.

### Incremental Delivery

1. Add User Story 2 (`T007`: side-by-side 3D comparison + metrics bar + CSV downloads).
2. Add User Story 3 (`T008`: `Replay output.csv` mode).
3. Add User Story 4 (`T009`: full express-aware form, raw JSON check, `requests.csv`, Remote/ESP32 drawer).
4. Complete Phase 7 (`T010`–`T014`): exports, CLI launcher, `pytest`, `ruff`, and live server smoke test inside Docker.
