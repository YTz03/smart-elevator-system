# Quickstart Validation Guide: Shared Contract & Validation (`001-contract`)

**Date**: 2026-12-06  
**Feature**: `001-contract`  
**References**: [`data-model.md`](data-model.md) · [`contracts/public-api.md`](contracts/public-api.md)

---

## Prerequisites

1. Ensure Docker Desktop is running and the development container is up:
   ```bash
   docker compose up -d
   ```
2. Verify dependencies are synced inside `smart-elevator-dev`:
   ```bash
   docker compose exec -T dev uv sync
   ```

---

## Validation Commands (Inside Docker)

1. **Run the contract test suite:**
   ```bash
   docker compose exec -T dev uv run pytest tests/contract -v
   ```
2. **Run the full test suite (including smoke tests):**
   ```bash
   docker compose exec -T dev uv run pytest -v
   ```
3. **Run linter checks on the contract package & tests:**
   ```bash
   docker compose exec -T dev uv run ruff check src/smart_elevator/contract tests/contract
   ```

---

## End-to-End Verification Scenarios

1. **Reference Config Validation:** Load `data/example.config.json` (`Ariel Tower`) via `parse_simulation_config` and verify `E1` (`-2..20`) and `E2` (`[0, 10..20]`) parse cleanly with exact floor sets.
2. **All 8 Semantic Rules & Schema Strictness:** Verify negative tests reject unknown keys, boolean values in numeric fields, and each of Rules 1–8 with `ContractValidationError`.
3. **CSV Round-Trip & Auto-Sort:** Write unsorted requests via `write_requests_csv`, read back unsorted CSVs via `read_requests_csv`, and verify deterministic `(time_s, request_id)` ordering and exact headers (`requests.csv` & `output.csv`).
4. **Metrics Calculation:** Pass sample completed (`ASSIGN`, `PICKUP`, `DROPOFF`) and unboarded (`ASSIGN`-only) rows to `compute_metrics` and verify exact `wait_time_s`, `ride_time_s`, `total_time_s`, and `unboarded_count`.
