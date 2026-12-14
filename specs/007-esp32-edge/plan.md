# Implementation Plan: ESP32-C6 MicroPython Edge Allocator (`007-esp32-edge`)

**Date**: 2026-12-14  
**Spec**: [`spec.md`](spec.md)

## Architecture & File Layout

```text
esp32/
├── smart_dd_esp.py   # Zero-dependency port of smart_dd v3 (plain dict/list/set/math)
├── http_server.py    # Pure-socket HTTP/1.1 Keep-Alive server (/api/health, /api/allocator/sessions/*)
├── main.py           # ESP32-C6 boot script: AP Hotspot (SmartElevator-ESP @ 192.168.4.1, ch 6, 13 dBm)
└── README.md         # Flashing, upload, and 3D GUI connection guide

tests/esp32/
├── __init__.py
└── test_esp32_allocator.py  # AST import guard, 100% parity tests, end-to-end HTTP simulation tests
```

## Key Technical Decisions

1. **MicroPython `v1.29.0` Compatibility**:
   - Avoid `from __future__ import annotations`, union `|` type syntax, and `collections.deque` (use plain `list` for sliding request window).
   - Flash `ESP32_GENERIC_C6-*.bin` at address `0x0` on `/dev/cu.usbmodem5CF71187261`.
2. **ESP32-C6 AP Hotspot Quirks**:
   - MicroPython `v1.29.0` on ESP32-C6 requires `key=` (with `password=`/`essid=` fallbacks), explicit `channel=6`, `txpower=13.0` (prevents USB brownout at 20 dBm), and `ap.active(False)` → `ap.active(True)` → `ap.config(...)` → `ap.ifconfig(...)`.
3. **HTTP/1.1 Keep-Alive**:
   - `httpx.Client` inside `RemoteAllocatorClient` reuses one persistent TCP connection across an entire simulation when the server reads exact `Content-Length` and returns `Connection: keep-alive`, preventing ESP32 lwIP `TIME_WAIT` socket exhaustion.
