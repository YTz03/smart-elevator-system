# Quickstart Validation Guide: Interactive 3D Elevator Visualization & Comparison Dashboard (`006-gui`)

**Date**: 2026-12-06  
**Feature**: `006-gui`  
**References**: [`data-model.md`](data-model.md) · [`contracts/gui-contract.md`](contracts/gui-contract.md)

---

## Validation Commands (Inside Docker)

1. **Run the GUI test suite:**
   ```bash
   docker compose exec -T dev uv run pytest tests/gui -v
   ```
2. **Run the full test suite (`contract` + `generator` + `simulator` + `allocator` + `api` + `gui` + smoke):**
   ```bash
   docker compose exec -T dev uv run pytest -v
   ```
3. **Run linter checks:**
   ```bash
   docker compose exec -T dev uv run ruff check src/smart_elevator/gui tests/gui
   ```
4. **Launch the unified 3D GUI + API server inside Docker (`0.0.0.0:8000` → host `http://localhost:8001/`):**
   ```bash
   docker compose exec dev uv run python -m smart_elevator.gui --host 0.0.0.0 --port 8000
   ```
5. **Verify in your browser:**
   - Open `http://localhost:8001/` → see the 3D `Ariel Tower` simulation running `smart_dd` by default.
   - Check `fcfs`, `scan`, and `smart_dd` → click **Apply & Simulate** to compare all 3 side-by-side in 3D and inspect the metrics bar + CSV downloads.
   - Switch to **Replay output.csv** → upload any `config.json` + `output.csv` to validate and replay in 3D.
   - Open `http://localhost:8001/docs` → confirm all `005-api` endpoints remain available.
