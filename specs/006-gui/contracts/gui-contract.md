# GUI Serving & Frontend Integration Contract (`006-gui`)

**Date**: 2026-12-06  
**Feature**: `006-gui`  
**References**: [`data-model.md`](../data-model.md) · [`http-api.md`](../../005-api/contracts/http-api.md)

---

## 1. HTTP Routes Exposed by `smart_elevator.gui`

Mounted alongside all existing `005-api` routes (`/api/*`, `/docs`, `/openapi.json`):

| Method | Path | Response |
| :--- | :--- | :--- |
| `GET` | `/` | `200 text/html`: Self-contained `index.html` 3D dashboard shell |
| `GET` | `/static/styles.css` | `200 text/css`: Dark-slate 3-column dashboard styles |
| `GET` | `/static/renderer3d.js` | `200 application/javascript`: 3D transparent building & passenger Canvas renderer |
| `GET` | `/static/app.js` | `200 application/javascript`: `005-api` client, form sync, playback, metrics & replay controller |

---

## 2. `005-api` Endpoints Consumed by `app.js`

- `GET /api/presets` — loads `Ariel Tower` (`data/example.config.json`) on startup.
- `GET /api/algorithms` — loads all registered/discovered algorithms and identifies `smart_dd` as default.
- `POST /api/validate-config` — validates raw JSON edits before applying to the form.
- `POST /api/simulate` — executes single (`smart_dd`) or side-by-side local + remote runs, returning `requests_csv`, per-target `output_csv`, `events`, `metrics`, and `re_request_count`.
- `POST /api/replay` — validates uploaded `config.json` + `output.csv`, returning `SimulationMetrics` and ordered `events` for 3D playback.

---

## 3. Public Python Package API (`smart_elevator.gui`)

```python
from smart_elevator.gui import STATIC_DIR, app, create_gui_app, mount_gui
```

- `STATIC_DIR: Path` — directory containing `index.html`, `styles.css`, `renderer3d.js`, `app.js`.
- `mount_gui(application: FastAPI) -> FastAPI` — mounts `/static` and registers `GET /` on an existing `005-api` FastAPI instance.
- `create_gui_app(*, plugins_dir: Path | None = None, preset_path: Path | None = None, max_sessions: int = 128, session_ttl_s: float = 1800.0, remote_client_factory: Callable[..., Any] | None = None) -> FastAPI` — creates a combined API + GUI FastAPI instance forwarding all options to `smart_elevator.api.create_app`.
- `app: FastAPI` — default ASGI application instance for `uvicorn smart_elevator.gui:app`.

## 4. Server CLI Entry Point

```bash
python -m smart_elevator.gui [--host 0.0.0.0] [--port 8000] [--plugins-dir PATH]
```
*(Accessible from the host machine at `http://localhost:8001/` and `http://localhost:8001/docs` via Docker port mapping `8001:8000`.)*
