# Software Test Plan (STP)
## Smart Elevator System

**Version:** 3.0  
**Scope:** Automated unit, integration, contract, API, GUI, and ESP32 edge verification (`73` tests across `17` test files)  
**Test Results:** [STD.md](file:///Users/jonathantzfania/Desktop/smart-elevator-system/docs/STD.md)

---

## 1. Verification Strategy

The test suite uses `pytest` inside the project `uv` environment (`docker compose exec -T dev uv run pytest -v`) and is organized to mirror the 7-component architecture with strict boundary isolation checks:

| Layer | Test Directory | Focus |
|---|---|---|
| **Package Smoke** | `tests/test_smoke.py` | Subpackage importability and core runtime dependencies (`2` tests). |
| **Contract** | `tests/contract/` | Schema compliance, Rules 1–8, CSV round-trips, metrics calculation, zero HTTP/GUI coupling (`21` tests across 3 files). |
| **Generator** | `tests/generator/` | Seed determinism, `uniform`/`poisson` arrival modes, lobby weighting, disjoint-zone Rule 6 compliance, CLI behavior (`9` tests across 2 files). |
| **Simulator** | `tests/simulator/` | Triangular/trapezoidal kinematics, LOOK stop insertion, express mid-transit reporting, door timing, capacity retries & empty-car heavy guard (`13` tests across 3 files). |
| **Allocator** | `tests/allocator/` | `smart_dd` / `fcfs` / `scan` parity, omitted (`None`) sensors, trajectory accuracy, 30-passenger burst capacity balancing, multi-regime optimality (`Up-Peak`, `Down-Peak`, `Interfloor`, `Burst`, `Hetero`) on unseen seeds, plugin auto-discovery (`14` tests across 3 files). |
| **API** | `tests/api/` | Session lifecycle (`/api/allocator/sessions/...`), session isolation & limits, `RemoteAllocatorClient` parity with in-process runs, replay & CORS (`8` tests across 3 files). |
| **GUI** | `tests/gui/` | Static asset serving, zero external CDN dependencies, API/docs preservation, zero GUI imports in core/API (`3` tests across 1 file). |
| **ESP32 Edge** | `tests/esp32/` | Zero third-party imports AST guard, 100% exact parity (`events` + `metrics`) between `SmartDDEspAllocator` and `SmartDestinationDispatchAllocator`, end-to-end HTTP Keep-Alive simulation via `RemoteAllocatorClient` (`3` tests across 1 file). |

---

## 2. Execution & Quality Gates

1. **Full Automated Suite:**
   ```bash
   docker compose exec -T dev uv run pytest -v
   ```
   All **73 tests** must pass with zero skips or relaxed assertions.
2. **Linting / Static Checks:**
   ```bash
   docker compose exec -T dev uv run ruff check src/ esp32/ tests/esp32/ tests/allocator/
   ```
3. **CLI & Hardware Verification:**
   - Benchmark CLI (`docker compose exec -T dev uv run python -m smart_elevator.allocator --config data/example.config.json --all --num-requests 50 --duration-s 120`) verifies `smart_dd` vs `fcfs` and `scan`.
   - ESP32-C6 USB serial boot check verifies MicroPython `v1.29.0` starts `SmartElevator-ESP` (ch 6, `192.168.4.1`) and HTTP port `80` with zero tracebacks, and macOS `CoreWLAN` confirms SSID visibility.
   - GUI E2E verification covers building preset editing, friendly validation error display, side-by-side comparison mode (including remote `http://192.168.4.1`), and 3D replay scrubbing.
