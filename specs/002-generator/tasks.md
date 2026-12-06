---

description: "Task list for Deterministic Request Auto-Generator (002-generator)"
---

# Tasks: Deterministic Request Auto-Generator

**Input**: Design documents from `/specs/002-generator/`

**Prerequisites**: `plan.md`, `spec.md`, `research.md`, `data-model.md`, `contracts/public-api.md`, `quickstart.md`

**Tests**: Included per Constitution Principle V (Component-by-Component Verification).

## Format: `[ID] [P?] [Story] Description`

---

## Phase 1: Setup

- [X] T001 Create generator test package initializer in `tests/generator/__init__.py`

---

## Phase 2: Foundational (Validated Options)

- [X] T002 Implement `ArrivalMode` and validated `GeneratorOptions` (`GeneratorOptions.num_requests`, `GeneratorOptions.duration_s`, `GeneratorOptions.arrival_mode`, `GeneratorOptions.default_cap`, `GeneratorOptions.default_fallback_count`, `GeneratorOptions.lobby_ratio`, `GeneratorOptions.lobby_depart_ratio`) per `specs/002-generator/data-model.md` in `src/smart_elevator/generator/options.py`

**Checkpoint**: Validated options ready.

---

## Phase 3: User Story 1 & 2 - Deterministic Generation, Workload Sizing & Arrival Timing (Priority: P1) 🎯 MVP

**Goal**: Generate deterministic, Rule-6-compliant `Request` lists with `min(100, occupants)` / `50` fallback, `uniform` (`[0.5, duration_s]`) and `poisson` arrival modes, and 50% lobby / 50% inter-floor traffic.

**Independent Test**: Run `generate_requests` on `Ariel Tower` and zoned/edge buildings; verify determinism, exact counts, timestamp bounds, and Rule 6 compliance.

- [X] T003 [US1] Implement `resolve_request_count` and Rule-6-safe floor pair sampling (50% lobby / 50% inter-floor) in `src/smart_elevator/generator/engine.py` per `specs/002-generator/contracts/public-api.md` (depends on T002)
- [X] T004 [US2] Implement `"uniform"` and conditioned `"poisson"` arrival time generation (`[0.5, duration_s]` / `[0.0, duration_s]`), `R1..RN` IDs, `(time_s, request_id)` sorting, and `generate_requests` in `src/smart_elevator/generator/engine.py` (depends on T003)
- [X] T005 [US1] Add unit tests for determinism, Rule 6, fallback counts, `num_requests` overrides, `uniform` & `poisson` timing, edge cases, and zero HTTP/GUI dependencies in `tests/generator/test_generator.py` (depends on T004)

---

## Phase 4: User Story 3 - CSV Export & Standalone CLI (Priority: P2)

**Goal**: Export `requests.csv` via `contract.csv_io` and expose `python -m smart_elevator.generator` CLI.

**Independent Test**: Run `generate_requests_to_csv` and `python -m smart_elevator.generator` inside Docker and verify `requests.csv` round-trips cleanly via `read_requests_csv`.

- [X] T006 [P] [US3] Implement `generate_requests_to_csv` in `src/smart_elevator/generator/engine.py` per `specs/002-generator/contracts/public-api.md` (depends on T004)
- [X] T007 [P] [US3] Implement `argparse` CLI `main` in `src/smart_elevator/generator/__main__.py` per `specs/002-generator/contracts/public-api.md` (depends on T006)
- [X] T008 [US3] Export public symbols (`ArrivalMode`, `GeneratorOptions`, `generate_requests`, `generate_requests_to_csv`, `resolve_request_count`) and sorted `__all__` in `src/smart_elevator/generator/__init__.py` (depends on T006)
- [X] T009 [US3] Add CLI end-to-end and error exit-code tests in `tests/generator/test_cli.py` (depends on T007, T008)

---

## Phase 5: Polish & Docker Verification

- [X] T010 Run `uv run pytest -v`, `uv run ruff check src/smart_elevator/generator tests/generator`, and CLI smoke command inside `smart-elevator-dev` Docker container per `specs/002-generator/quickstart.md` (depends on T005, T009)
