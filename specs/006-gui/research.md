# Research & Design Decisions: Interactive 3D Elevator Visualization & Comparison Dashboard (`006-gui`)

**Date**: 2026-12-06  
**Feature**: `006-gui`

## 1. Zero-Build Vanilla HTML5 / CSS3 / Modular ES JavaScript + 3D Canvas Projection

- **Decision**: Build the frontend using pure HTML5, CSS3, and modular ES JavaScript (`index.html`, `styles.css`, `renderer3d.js`, `app.js`) with custom 3D perspective projection on HTML5 `<canvas>`, matching Omer's `origin/dev` 3D visual style.
- **Rationale**: Requires zero Node/npm build pipelines, zero external CDN dependencies (100% offline inside Docker), and directly preserves the transparent glass 3D building, orbit/zoom camera, sliding doors, and animated stick-figure passengers with thought bubbles.
- **Alternatives considered**:
  - React + Vite + Three.js: Adds heavy Node toolchain and bundle complexity to a pure Python Docker container.
  - Inline Python f-string HTML (Omer's `server.py`): Hard to maintain and mixes presentation markup with HTTP server code.

## 2. Clean Separation of Static Assets (`src/smart_elevator/gui/static/`)

- **Decision**: Place `index.html`, `styles.css`, `renderer3d.js`, and `app.js` in `src/smart_elevator/gui/static/` and mount them cleanly via FastAPI `StaticFiles` (`/static`) and `FileResponse` (`/`).
- **Rationale**: Separates visual layout, 3D rendering math, and `005-api` orchestration into clean single-responsibility files while keeping zero server/simulation logic duplicated inside the GUI package.
- **Alternatives considered**:
  - Keeping a standalone `ThreadingHTTPServer` in `gui/server.py`: Would duplicate `005-api` HTTP routing, CORS, and contract validation.

## 3. Unidirectional Dependency (`gui -> api -> domain`)

- **Decision**: `smart_elevator.gui.app` provides `mount_gui(api_app)` and `create_gui_app(...)` wrapping `smart_elevator.api.create_app(...)`, plus `python -m smart_elevator.gui` launching Uvicorn on `0.0.0.0:8000` (host `http://localhost:8001/`).
- **Rationale**: Preserves strict Constitution isolation: `005-api` and all four core domain packages (`contract/`, `generator/`, `simulator/`, `allocator/`) have zero imports from `smart_elevator.gui`, while giving users one command to launch both the 3D UI and `/api/*` + `/docs`.
- **Alternatives considered**:
  - Importing `gui` inside `api`: Would create a reverse dependency from API to GUI.

## 4. Full `CONTRACT.md` Express-Floor Form & 3D Shaft Support

- **Decision**: Support both `Range (min..max)` and `Express List (comma-separated)` floor specifications in each elevator card of the right-hand Building & Elevator Specification form, and render unserved express shaft segments distinctly in 3D.
- **Rationale**: `Ariel Tower` (`data/example.config.json`) has local `E1` (`-2..20`) and express `E2` (`[0, 10..20]`). Supporting both `Floors` forms prevents flattening `E2` into a range and makes express zoning visually obvious in the 3D building.
- **Alternatives considered**:
  - Range-only inputs (`min`/`max`): Cannot represent or edit express arrays like `[0, 10, 11, ..., 20]`.

## 5. Event-Driven 3D Interpolation with Speed & Scrubber

- **Decision**: Drive 3D car positions, sliding door ratios, passenger states (`ASSIGN` waiting with thought bubble, `PICKUP` entering, onboard riding, `DROPOFF` exiting, and `RETRY` for `ASSIGN`-only rows), Planned Courses, and People Request Log purely from `(elevators, events)` timelines at playback cursor `simTime`.
- **Rationale**: The exact same 3D renderer and log inspector work seamlessly for single `smart_dd` runs, multi-target side-by-side 3D comparisons (local + remote URLs), and uploaded external `output.csv` files in Replay mode.
- **Alternatives considered**:
  - Custom simulator-only telemetry hooks: Would break `output.csv` Replay mode for classmates' simulators.
