# Quickstart Validation Guide: Allocation Algorithms & Benchmark Suite (`004-allocator`)

**Date**: 2026-12-06  
**Feature**: `004-allocator`  
**References**: [`data-model.md`](data-model.md) · [`contracts/public-api.md`](contracts/public-api.md)

---

## Validation Commands (Inside Docker)

1. **Run the allocator test suite:**
   ```bash
   docker compose exec -T dev uv run pytest tests/allocator -v
   ```
2. **Run the full test suite (contract + generator + simulator + allocator + smoke):**
   ```bash
   docker compose exec -T dev uv run pytest -v
   ```
3. **Run linter checks:**
   ```bash
   docker compose exec -T dev uv run ruff check src/smart_elevator/allocator tests/allocator
   ```
4. **CLI smoke tests inside Docker:**
   - Default (`smart_dd`):
     ```bash
     docker compose exec -T dev uv run python -m smart_elevator.allocator --config data/example.config.json
     ```
   - Side-by-side comparison (`--all`):
     ```bash
     docker compose exec -T dev uv run python -m smart_elevator.allocator --config data/example.config.json --all --num-requests 60 --duration-s 60
     ```
