# Software Test Plan (STP)
## Smart Elevator System

**Version:** 2.0  
**Scope:** Automated unit, integration, contract, API, and GUI verification (`67` tests across `14` test files)  
**Test Results:** [STD.md](file:///Users/jonathantzfania/Desktop/smart-elevator-system/docs/STD.md)

---

## 1. Verification Strategy

The test suite uses `pytest` inside the project `uv` environment (`docker compose exec -T dev uv run pytest -v`) and is organized to mirror the 6-component architecture with strict boundary isolation checks:

| Layer | Test Directory | Focus |
|---|---|---|
| **Package Smoke** | `tests/test_smoke.py` | Subpackage importability and core runtime dependencies (`2` tests). |
| **Contract** | `tests/contract/` | Schema compliance, Rules 1–8, CSV round-trips, metrics calculation, zero HTTP/GUI coupling (`21` tests across 3 files). |
| **Generator** | `tests/generator/` | Seed determinism, `uniform`/`poisson` arrival modes, lobby weighting, disjoint-zone Rule 6 compliance, CLI behavior (`9` tests across 2 files). |
| **Simulator** | `tests/simulator/` | Triangular/trapezoidal kinematics, LOOK stop insertion, express mid-transit reporting, door timing, capacity retries & empty-car heavy guard (`13` tests across 3 files). |
| **Allocator** | `tests/allocator/` | `smart_dd` / `fcfs` / `scan` parity, omitted (`None`) sensors, capacity fallbacks, benchmark superiority on `Ariel Tower`, plugin auto-discovery (`11` tests across 3 files). |
| **API** | `tests/api/` | Session lifecycle (`/init`, `/update_state`, `/allocate`), session isolation & limits, `RemoteAllocatorClient` parity with in-process runs, replay & CORS (`8` tests across 3 files). |
| **GUI** | `tests/gui/` | Static asset serving, zero external CDN dependencies, API/docs preservation, zero GUI imports in core/API (`3` tests across 1 file). |

---

## 2. Execution & Quality Gates

1. **Full Automated Suite:**
   ```bash
   docker compose exec -T dev uv run pytest -v
   ```
   All **67 tests** must pass with zero skips or relaxed assertions.
2. **Linting / Static Checks:**
   ```bash
   docker compose exec -T dev uv run ruff check src/smart_elevator tests
   ```
3. **Interactive & Remote Verification:**
   - Benchmark CLI (`uv run python -m smart_elevator.allocator`) verifies `smart_dd` vs `fcfs` and `scan`.
   - GUI manual/E2E verification covers building preset editing, friendly validation error display, side-by-side comparison mode, and 3D replay scrubbing.


---

## ESP32 Parity & Hardware Verification

- **Automated Parity Test (`tests/allocator/test_esp32_parity.py`):** Runs `esp32/smart_dd.py` and `src/smart_elevator/allocator/algorithms/smart_dd.py` side-by-side inside `BuildingSimulator` on `data/example.config.json` and asserts 100% identical `OutputCsvRow` outputs.
- **Manual Wi-Fi Hardware Checklist:** Flash via `.\esp32\flash.ps1` → power from USB-C charger → connect PC Wi-Fi to `SmartElevator-ESP32` (`elevator123`) → verify `GET http://192.168.4.1:8000/health` → run via **Remote Allocators (Classmate / ESP32)** at `http://localhost:8001/`.
