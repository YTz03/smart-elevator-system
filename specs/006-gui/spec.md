# Feature Specification: Interactive Elevator Visualization & Comparison Dashboard

**Feature Branch**: `006-gui`

**Created**: 2026-12-06

**Status**: Implemented

**Input**: User description: "Interactive browser-based building visualization, live/playback controls, algorithm comparison dashboard, and contract output.csv replay viewer powered by the 005-api gateway"

## Clarifications

### Session 2026-12-06

- Visual Alignment: Preserve the 3D transparent glass building visual identity and 3-column dark-slate layout from `origin/dev` (left: Elevator Planned Courses & People Request Log; center: interactive 3D orbit/zoom building(s) with sliding doors and animated passengers; right: structured Building & Elevator Specification form) while integrating cleanly over `005-api`.
- Q: When you open the 3D dashboard, which algorithm view should run by default? → A: Single 3D building running `smart_dd` by default on startup, with checkboxes to compare `fcfs`, `scan`, drop-ins, or remote URLs side-by-side in 3D.
- Q: Which initial building settings should pre-fill the Building & Elevator form on page load? → A: Exact `Ariel Tower` configuration from `data/example.config.json` (floors `-2..20`, local `E1` + express `E2`), fully editable in the form.
- Q: How should our extra features (Replay output.csv, Remote Allocator/ESP32 URLs, metrics & CSV export) fit into Omer's 3-column layout? → A: Keep the 3-column layout with a clean top mode switcher (`Simulate` / `Replay output.csv`), a compact metrics comparison & CSV export bar, playback speed/scrubber controls, and a collapsible Remote Allocator URL drawer.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Interactive 3D Building & Elevator Shaft Animation (Priority: P1)

A user opens the dashboard in a web browser, sees a 3-column dark-slate workspace with the exact `Ariel Tower` configuration (floors `-2..20`, local `E1` + express `E2`) pre-loaded in the right specification form, and a single 3D transparent glass building running `smart_dd` by default in the center. The user watches elevators smoothly travel between floors (including negative basements, ground lobby, and skipped express zones), open and close sliding doors, pick up waiting passengers, and drop them off—while orbiting/zooming the 3D building and using Play/Pause, Reset, Timeline Scrub, and Speed controls, with live Elevator Planned Courses and People Request Log on the left.

**Why this priority**: Real-time/animated 3D visual feedback of elevators serving passengers is the centerpiece user experience of the dashboard.

**Independent Test**: Can be fully tested by loading the dashboard with `Ariel Tower`, running a simulation with default `smart_dd`, scrubbing and playing the timeline, and verifying every car stops only on its served floors and completes passenger pickups/dropoffs cleanly.

**Acceptance Scenarios**:

1. **Given** the dashboard is opened, **When** the initial view loads, **Then** the exact `Ariel Tower` preset (`-2..20`, `E1` + express `E2`) and a single 3D building running `smart_dd` are pre-loaded and animated automatically.
2. **Given** a completed simulation, **When** the user presses Play, Pause, Reset, adjusts playback speed, drags the timeline scrubber, or orbits/zooms the 3D view, **Then** elevator car positions, sliding door states, waiting/riding passenger figures, planned courses, request log badges, and elapsed simulation clock update smoothly and accurately.
3. **Given** a heterogeneous building with basements and express zones (like `Ariel Tower`), **When** animated, **Then** every floor label (`-2..20`), skipped express shaft zone, and ground lobby is clearly represented.

---

### User Story 2 - Side-by-Side 3D Algorithm Comparison & Metrics Bar (Priority: P1)

A user checks multiple local algorithms (`fcfs`, `scan`, `smart_dd`, or any discovered drop-in algorithm) and/or external remote allocator URLs, runs them on the exact same workload, and sees side-by-side 3D buildings in the center view alongside a compact metrics comparison bar showing average/max wait time (`PICKUP - ASSIGN`), ride time (`DROPOFF - PICKUP`), total journey time (`DROPOFF - ASSIGN`), completed count, retry count, visual comparison bars, and winner highlighting—plus one-click downloads for `requests.csv` and `output.csv`.

**Why this priority**: Demonstrating and explaining why Smart Destination-Dispatch outperforms baselines is a primary requirement of the assignment.

**Independent Test**: Can be fully tested by checking `fcfs`, `scan`, and `smart_dd` on `Ariel Tower`, verifying side-by-side 3D buildings, comparable metrics bar/charts, winner highlighting, and downloading valid `requests.csv` and `output.csv` files.

**Acceptance Scenarios**:

1. **Given** multiple algorithms checked, **When** a side-by-side run finishes, **Then** the dashboard renders one 3D building per selected target and displays average/max wait, ride, and total journey times, completed counts, retry counts, comparison bars, and highlights the best-performing algorithm.
2. **Given** comparison results, **When** the user exports CSVs, **Then** the downloaded `requests.csv` and per-algorithm `output.csv` files match `CONTRACT.md`.

---

### User Story 3 - External `output.csv` Replay & Contract Inspector (Priority: P2)

A user clicks the top **Replay output.csv** mode switcher, provides a `config.json` and any `CONTRACT.md`-compliant `output.csv` (from our simulator or a classmate's simulator), and immediately sees contract validation results, standardized `SimulationMetrics` (including `ASSIGN`-only unboarded/retry counts), and a full 3D animated playback with planned courses and request log without re-running any simulation.

**Why this priority**: Replaying external `output.csv` logs validates contract interoperability and lets users visually inspect runs from any classmate's simulator.

**Independent Test**: Can be fully tested by uploading `Ariel Tower` config and a valid `output.csv` (including `ASSIGN`-only retry rows) and verifying immediate 3D animation playback, accurate metrics, and clear error banners when invalid CSVs are uploaded.

**Acceptance Scenarios**:

1. **Given** a valid `config.json` and `output.csv`, **When** loaded in Replay mode, **Then** the dashboard computes and displays wait, ride, total, completed, and unboarded metrics and plays back the 3D elevator movements and events chronologically.
2. **Given** a malformed or mismatched `output.csv` (bad header, unknown elevator, or unserved floor), **When** submitted, **Then** the dashboard displays the structured validation error cleanly without crashing or blanking the page.

---

### User Story 4 - Structured Building/Elevator Form, Custom JSON & Remote Allocator Drawer (Priority: P2)

A user edits building and elevator parameters directly in the structured right-hand specification form (adding/removing elevators, adjusting floors/speed/acceleration/door/boarding parameters, or toggling raw JSON paste/upload and optional `requests.csv` upload), adjusts generator options (request count, duration, uniform/poisson arrival mode), and optionally opens the collapsible **Remote Allocators (Classmate / ESP32)** drawer to include external HTTP allocator URLs in runs and comparisons.

**Why this priority**: Supporting structured editing, custom JSON/workloads, and remote allocator URLs unlocks live classroom demos and future ESP32 testing directly from the UI.

**Independent Test**: Can be fully tested by pasting invalid vs. valid `config.json`, configuring generator options or uploading `requests.csv`, and adding a remote allocator target URL before triggering a run.

**Acceptance Scenarios**:

1. **Given** custom `config.json` input, **When** validated or submitted, **Then** invalid contract fields/rules display clear inline error messages and valid configs update the building view immediately.
2. **Given** a remote allocator URL target configured in the UI, **When** included in a simulation run, **Then** it runs alongside local algorithms and displays reachable metrics or clear unreachable-target error feedback.

---

### Edge Cases

- **Negative basements & non-contiguous express floors**: Buildings with negative floors (`-5..-1`) and elevators serving array floor lists (`[0, 10, 11, ...]`) must render aligned floor rows and visually distinguish unserved express shaft segments.
- **Many elevators or tall buildings**: Layouts with 1 to 10+ shafts or 40+ floors must remain readable and scrollable without overlapping labels or clipped controls.
- **Zero-request or all-unboarded simulations**: Simulations with 0 requests or `ASSIGN`-only rows must render `0` / empty-state summaries cleanly without divide-by-zero or `NaN` display glitches.
- **Invalid inputs & unreachable remote servers**: Invalid JSON, Rule 1–8 errors, bad CSV uploads, or unreachable remote allocator URLs must surface clear inline error banners while preserving user inputs.
- **Offline / container-only use**: The dashboard must load and function completely from the local container server without requiring external internet CDN access.
- **Core domain isolation**: Adding the dashboard must introduce zero GUI/web imports into `contract/`, `generator/`, `simulator/`, or `allocator/`.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The system MUST provide a browser-accessible dashboard served cleanly from the unified container web server (`http://localhost:8001/`), without replacing or breaking `/api/*` or `/docs`.
- **FR-002**: Upon initial load, the dashboard MUST query available algorithms and the exact `Ariel Tower` preset (`data/example.config.json`, floors `-2..20`, `E1` + express `E2`) from `005-api`, pre-filling the structured Building & Elevator Specification form and running a single 3D building with `smart_dd` by default.
- **FR-003**: Users MUST be able to edit building/elevator parameters in the structured right-hand form (or upload/paste raw JSON), choose request generation options or upload `requests.csv`, check one or more local algorithms (`fcfs`, `scan`, `smart_dd`, drop-ins), and open a collapsible drawer to add optional remote allocator URLs for single or side-by-side 3D simulations.
- **FR-004**: The center workspace MUST render interactive 3D transparent glass building(s) with orbit/zoom controls, sliding elevator doors, floor slabs (negative basements, ground lobby, express zones), and animated waiting/boarding/riding/exiting passenger indicators driven from `output.csv` event timelines, paired with left-hand Elevator Planned Courses and People Request Log panels.
- **FR-005**: Users MUST have full playback controls (Play/Pause/Replay, Reset, Timeline Scrub, and Speed multiplier) synchronized across the 3D view, planned courses, request log, and elapsed clock.
- **FR-006**: A compact metrics comparison bar MUST display wait, ride, and total (`DROPOFF - ASSIGN`) avg/max times, completed count, retry/unboarded count, visual comparison bars, and winner highlighting across all evaluated targets.
- **FR-007**: Users MUST be able to download generated `requests.csv` and per-algorithm `output.csv` files directly from the dashboard.
- **FR-008**: A top mode switcher (`Simulate` / `Replay output.csv`) MUST let users switch cleanly to Replay mode, upload/paste any `CONTRACT.md`-compliant `config.json` + `output.csv`, view contract validation feedback and standardized `SimulationMetrics`, and play back the 3D animation.
- **FR-009**: All invalid inputs, contract rule violations, and remote allocator failures returned by `005-api` MUST be displayed as clear, non-destructive error messages in the UI.
- **FR-010**: The dashboard MUST work completely offline from local static assets (no mandatory external internet CDNs) and MUST keep core packages (`contract/`, `generator/`, `simulator/`, `allocator/`) completely free of GUI dependencies.

### Key Entities

- **DashboardSessionState**: Client-side view state holding active `SimulationConfig`, selected algorithms/remote targets, active simulation/replay results, and playback cursor/speed.
- **TimelineFrame**: Interpolated per-elevator visual snapshot at playback time `t` (floor position, door open/closed state, onboard count, waiting floor queues).
- **ComparisonSummary**: Structured comparison view across evaluated targets showing wait/ride/total metrics, completion/retry counts, and best-performing target.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Opening `http://localhost:8001/` loads the dashboard with `Ariel Tower` and `smart_dd` ready, and clicking Run displays animated elevators and metrics in under 2 seconds for typical workloads (50–100 requests).
- **SC-002**: Side-by-side comparison of `fcfs`, `scan`, and `smart_dd` renders accurate metrics matching `005-api` responses, visual comparison charts, and valid downloadable `requests.csv` and `output.csv` files.
- **SC-003**: Uploading a valid external `output.csv` in Replay mode renders metrics and smooth playback; uploading an invalid CSV displays a clear error banner with zero uncaught page errors.
- **SC-004**: 100% of static assets load from the local server with zero external CDN dependencies and zero GUI imports in `contract/`, `generator/`, `simulator/`, or `allocator/`.
- **SC-005**: All automated backend/GUI serving, static asset, and end-to-end smoke tests pass cleanly inside the `smart-elevator-dev` Docker container.

## Assumptions

- All backend computation, simulation physics, validation, and CSV parsing are delegated to `005-api` (`/api/*` endpoints).
- Modern desktop/laptop browsers (Chrome, Safari, Firefox, Edge) are targeted; no legacy IE11 support is required.
- Physical ESP32 hardware remains out of scope, while the UI's remote allocator target configuration lets users point directly at an ESP32 HTTP endpoint later.
