---
description: "Task list for ESP32-C6 MicroPython Edge Allocator (007-esp32-edge)"
---

# Tasks: ESP32-C6 MicroPython Edge Allocator

## Phase 1: Zero-Dependency Edge Firmware (`esp32/`)

- [X] T001 Port `SmartDestinationDispatchAllocator` v3 to zero-dependency MicroPython in `esp32/smart_dd_esp.py` (`SmartDDEspAllocator`)
- [X] T002 Implement pure-socket HTTP/1.1 Keep-Alive server with single-session RAM bounds and `gc.collect()` in `esp32/http_server.py`
- [X] T003 Implement ESP32-C6 Wi-Fi AP Hotspot boot script (`SmartElevator-ESP` / `12345678`, `192.168.4.1`, ch 6, `txpower=13.0`) in `esp32/main.py`
- [X] T004 Document flashing, upload, and 3D GUI usage in `esp32/README.md`

## Phase 2: Automated Parity & HTTP Verification (Docker Gate)

- [X] T005 Add AST zero-dependency guard, 100% parity tests vs `smart_dd.py`, and end-to-end `RemoteAllocatorClient` HTTP tests in `tests/esp32/test_esp32_allocator.py`
- [X] T006 Verify all 73/73 pytest tests and `ruff check` pass inside `smart-elevator-dev` Docker container

## Phase 3: Hardware Flashing & Live Verification (Isolated `.esp-venv/`)

- [X] T007 Isolate `esptool`, `mpremote`, and `ESP32_GENERIC_C6-20260824-v1.29.0.bin` in gitignored `.esp-venv/` and flash ESP32-C6 over `/dev/cu.usbmodem5CF71187261` at `0x0`
- [X] T008 Upload `esp32/{smart_dd_esp.py,http_server.py,main.py}`, verify clean serial boot output, and confirm `SmartElevator-ESP` broadcasts on channel `6` via macOS `CoreWLAN`
