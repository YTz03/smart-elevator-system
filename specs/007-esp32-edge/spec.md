# Feature Specification: ESP32-C6 MicroPython Edge Allocator

**Feature Branch**: `007-esp32-edge`  
**Created**: 2026-12-14  
**Status**: Implemented & Hardware-Verified (`ESP32-C6-WROOM-1`)  
**Hardware**: Espressif `ESP32-C6-WROOM-1` (`MCN8`, 160 MHz RISC-V, 512 KB SRAM, 8 MB Flash, Wi-Fi 6)

---

## Clarifications & Architectural Decisions

### Session 2026-12-14

- **Q: MicroPython vs. C++ (Arduino/PlatformIO)?** → **A: MicroPython (`v1.29.0`)**. Avoids 2–4 GB C++ toolchain installs, keeps the algorithm in Python with 100% parity-testability inside `pytest` on PC/Docker before flashing, and deploys in seconds.
- **Q: How to run without Pydantic / FastAPI on the microcontroller?** → **A: Zero-dependency standalone `esp32/` firmware**. `smart_dd_esp.py` uses only built-in `math` + plain `dict`/`list`/`set`, and `http_server.py` implements an HTTP/1.1 Keep-Alive server over built-in `socket` + `json` + `gc`.
- **Q: Wi-Fi Station mode (local router) vs. ESP Access Point (Hotspot)?** → **A: ESP Access Point (Hotspot)** (`SmartElevator-ESP` / `12345678` at `http://192.168.4.1`, channel 6, `txpower=13.0`). Works reliably in university/demo environments without router dependencies or campus Wi-Fi isolation, while the zero-CDN 3D GUI runs locally in Docker.
- **Q: How to keep macOS host clean while flashing over USB?** → **A: Docker-first + isolated `.esp-venv/`**. All development, parity tests, and linting run inside `smart-elevator-dev` Docker; only USB flashing (`esptool`, `mpremote`) runs on the macOS host inside a gitignored `.esp-venv/` (due to Docker Desktop macOS USB passthrough limitations).

---

## User Scenarios & Testing

### User Story 1 - Zero-Dependency Exact-Parity `smart_dd` on ESP32-C6 (Priority: P1)
The `SmartDDEspAllocator` runs on ESP32-C6 MicroPython with zero third-party packages and produces 100% identical elevator assignments (`events` and `metrics`) to `SmartDestinationDispatchAllocator` across Ariel Tower, Up-Peak, Down-Peak, 30-passenger bursts, and omitted-sensor (`persons=None`) telemetry.

### User Story 2 - Remote HTTP Allocator-as-a-Service over Wi-Fi Hotspot (Priority: P1)
Upon power-on, `esp32/main.py` starts the `SmartElevator-ESP` Wi-Fi Hotspot at `192.168.4.1` and serves `/api/health` and `/api/allocator/sessions/{id}/{init,update_state,allocate}` over HTTP/1.1 Keep-Alive (single-socket reuse to avoid ESP32 lwIP socket exhaustion). `RemoteAllocatorClient` and the 3D GUI (`http://localhost:8001`) connect to `http://192.168.4.1` and run live side-by-side comparisons against local `fcfs`, `scan`, and `smart_dd`.

---

## Requirements

- **FR-001**: `esp32/smart_dd_esp.py` MUST import only MicroPython-compatible stdlib (`math`) and operate on plain contract JSON dicts.
- **FR-002**: `esp32/http_server.py` MUST implement HTTP/1.1 Keep-Alive (`Content-Length` loop + `Connection: keep-alive`), CORS headers, bounded single-session state, periodic `gc.collect()`, and all endpoints consumed by `RemoteAllocatorClient`.
- **FR-003**: `esp32/main.py` MUST configure the ESP32-C6 AP reliably (`ap.active(False)` → `ap.active(True)` → `ap.config(ssid=..., key=..., security=..., channel=6)` → `txpower=13.0` → `ap.ifconfig(...)`) before launching the HTTP server on port `80`.
- **FR-004**: Parity and end-to-end HTTP tests MUST pass inside `smart-elevator-dev` Docker before flashing hardware.

## Success Criteria

- **SC-001**: `tests/esp32/test_esp32_allocator.py` passes 3/3 tests (zero third-party imports AST guard, 100% parity with `smart_dd.py`, end-to-end `RemoteAllocatorClient` HTTP simulation).
- **SC-002**: Hardware boot on `/dev/cu.usbmodem5CF71187261` prints `ESP32-C6 Smart DD Hotspot Ready` with zero tracebacks, and macOS `CoreWLAN` detects `SmartElevator-ESP` on channel `6`.
