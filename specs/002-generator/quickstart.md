# Quickstart Validation Guide: Request Auto-Generator (`002-generator`)

**Date**: 2026-12-06  
**Feature**: `002-generator`  
**References**: [`data-model.md`](data-model.md) · [`contracts/public-api.md`](contracts/public-api.md)

---

## Validation Commands (Inside Docker)

1. **Run the generator test suite:**
   ```bash
   docker compose exec -T dev uv run pytest tests/generator -v
   ```
2. **Run full test suite (contract + generator + smoke):**
   ```bash
   docker compose exec -T dev uv run pytest -v
   ```
3. **Run linter checks:**
   ```bash
   docker compose exec -T dev uv run ruff check src/smart_elevator/generator tests/generator
   ```
4. **CLI end-to-end smoke check:**
   ```bash
   docker compose exec -T dev uv run python -m smart_elevator.generator \
     --config data/example.config.json \
     --out /tmp/test_requests.csv \
     --num-requests 10 \
     --duration-s 30
   ```
