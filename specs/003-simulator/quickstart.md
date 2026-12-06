# Quickstart Validation Guide: Building Physics & Discrete-Event Simulator (`003-simulator`)

**Date**: 2026-12-06  
**Feature**: `003-simulator`  
**References**: [`data-model.md`](data-model.md) · [`contracts/public-api.md`](contracts/public-api.md)

---

## Validation Commands (Inside Docker)

1. **Run the simulator test suite:**
   ```bash
   docker compose exec -T dev uv run pytest tests/simulator -v
   ```
2. **Run the full test suite (contract + generator + simulator + smoke):**
   ```bash
   docker compose exec -T dev uv run pytest -v
   ```
3. **Run linter checks:**
   ```bash
   docker compose exec -T dev uv run ruff check src/smart_elevator/simulator tests/simulator
   ```

---

## End-to-End Verification Scenarios

1. **Kinematics Parity:** Verify `travel_time_s` and `position_at_time` match `CONTRACT.md` Section 7 analytical values on both triangular (`d < v_max^2 / a`) and trapezoidal (`d >= v_max^2 / a`) legs.
2. **LOOK Scheduling & Live Telemetry:** Verify mid-trip request `4 -> 5` while moving `2 -> 3` with `[3, 5, 7]` updates `ElevatorState.queue` to `[3, 4, 5, 7]` and stops at `4` before `5`.
3. **Capacity & Full-Elevator Re-Requests:** Verify `max_persons` and `max_weight_kg` enforcement triggers `<base_id>_retry<k>` requests at door-open time and reports `unboarded_count > 0` in `SimulationMetrics`.
4. **Determinism & `output.csv`:** Verify repeated runs produce identical `events`, `output.csv`, and `metrics`.
