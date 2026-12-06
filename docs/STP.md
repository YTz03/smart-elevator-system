# Software Test Plan (STP)

## 1. Test Strategy & Objectives

Ensure that:
1. All JSON messages strictly conform to `CONTRACT.md` (JSON Schema Draft 2020-12 + all 8 Section 13 semantic rules).
2. `JsonAllocatorBridge` enables fail-fast interoperability between any compliant simulator and any compliant allocator.
3. The seeded people generator, `BasicSimulator` kinematics/randomness, `algorithms/` plugin discovery, and the 3D HTTP simulation server (`GET /`, `GET /api/state`, `POST /api/simulate`) work reliably end-to-end.

---

## 2. Test Levels (25 Automated Tests)

1. **Smoke Tests (`tests/test_smoke.py` — 2 tests):** Subpackage imports and core dependencies (`pydantic` v2, `jsonschema` Draft202012Validator).
2. **Contract Unit Tests (`tests/test_contract.py` — 11 tests):** Positive parsing of `example.config.json`, `ElevatorState`, and `OutputCsvRow`; negative tests for unknown keys and all 8 Section 13 rules.
3. **API Bridge Integration Tests (`tests/test_api_bridge.py` — 4 tests):** `AllocatorProtocol` conformance, `StubSimulator` ↔ `StubAllocator` over `JsonAllocatorBridge`, unconfigured guard, and buggy allocator rejection.
4. **Simulator, People Generator & Plugin Registry Tests (`tests/test_fcfs_and_people.py` — 5 tests):** Auto-discovery of `algorithms/fcfs_shortest_queue.py`, 1:1 people scaling & determinism within `horizon_s`, `BasicSimulator` kinematics & chronology (`ASSIGN < PICKUP < DROPOFF`), seeded door/travel timing determinism, and multi-algorithm side-by-side comparison.
5. **3D GUI & HTTP API Tests (`tests/test_gui_smoke.py` — 3 tests):** Server boot (`GET /`, `GET /api/state`), `POST /api/simulate` valid update & HTTP 400 invalid contract rejection, and multi-scenario `CONTRACT.md` parameter adaptation.

---

## 3. Execution & Criteria

- **Command:** `docker exec smart-elevator-dev uv run pytest -v`
- **Exit Criteria:** 25 / 25 tests passing with 0 errors and 0 skipped tests.

---

## 4. Risk Register & Mitigation Matrix

| ID | Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|---|
| **R-01** | Schema drift with classmates' simulators/allocators | Medium | High | Validate every message against verbatim `elevator-contract.schema.json` (ADR-01). |
| **R-02** | Buggy external allocator assigns an ineligible elevator | Medium | High | `JsonAllocatorBridge.allocate_json` re-validates every outgoing `Response` against Rule 8. |
| **R-03** | Host Python version mismatch | High | Medium | Run all dev and tests in `smart-elevator-dev` Docker container (Python 3.12 + `uv`). |
| **R-04** | Unfair algorithm comparison due to different random workloads | Low | High | Generate `requests` once from `config.seed` and feed the identical list to every algorithm in `algorithms/`. |
