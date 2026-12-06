# Quickstart Validation Guide: Open Allocator Service & Simulation Gateway (`005-api`)

**Date**: 2026-12-06  
**Feature**: `005-api`  
**References**: [`data-model.md`](data-model.md) · [`contracts/http-api.md`](contracts/http-api.md)

---

## Validation Commands (Inside Docker)

1. **Sync new `005-api` dependencies (`fastapi`, `uvicorn`, `httpx`) inside `smart-elevator-dev`:**
   ```bash
   docker compose exec -T dev uv sync
   ```
2. **Run the API test suite:**
   ```bash
   docker compose exec -T dev uv run pytest tests/api -v
   ```
3. **Run the full test suite (`contract` + `generator` + `simulator` + `allocator` + `api` + smoke):**
   ```bash
   docker compose exec -T dev uv run pytest -v
   ```
4. **Run linter checks:**
   ```bash
   docker compose exec -T dev uv run ruff check src/smart_elevator/api tests/api
   ```
5. **Launch the HTTP server inside Docker (`0.0.0.0:8000`, mapped to host `http://localhost:8001`):**
   ```bash
   docker compose exec -T dev uv run python -m smart_elevator.api --host 0.0.0.0 --port 8000
   ```
6. **Verify OpenAPI / Swagger UI & live endpoints from the host:**
   - Open `http://localhost:8001/docs`
   - `curl http://localhost:8001/api/health`
   - `curl http://localhost:8001/api/algorithms`
   - `curl http://localhost:8001/api/presets`
