# Smart Elevator Allocation System

## Goal

Design an end-to-end **Smart Elevator Allocation System** that simulates a multi-story building with smart elevators, optimizes real-time destination-dispatch allocation, supports side-by-side 3D algorithm comparison, and runs the allocation algorithm directly on an **ESP32-C6 microcontroller over Wi-Fi** using the shared class HTTP/JSON contract.

## Problem Statement

Given a multi-story building with a set of (smart) elevators, we want to optimize real-time (online) elevator allocation upon each call. The primary objective is to minimize the overall passenger journey time (`DROPOFF - ASSIGN`) while reporting wait time (`PICKUP - ASSIGN`), ride time (`DROPOFF - PICKUP`), and capacity retry counts.

## Core Features

- **Destination Dispatch System:** Passengers select their destination floor upfront (`src -> dst`) instead of pressing "up" or "down", enabling smarter grouping, express-car utilization, and reduced intermediate stops.
- **Exact Physics & Live Telemetry:** Discrete-event simulator with analytical triangular/trapezoidal kinematics (`CONTRACT.md` Section 7), door open/close timing, clamped-normal boarding durations, `max_persons`/`max_weight_kg` enforcement with retry lineage (`<base_id>_retry<k>`), and online `ElevatorState` updates (including omitted `persons`/`load_kg` sensors).
- **Smart Allocation (`smart_dd` v3) & Baselines:** Built-in `fcfs`, `scan`, and optimized `smart_dd` (passenger-level `_waiting`/`_onboard_dsts` reconciliation, multi-wave LOOK trajectory simulation, makespan + marginal delay weighting, adaptive up/down-peak sectoring, and exclusive-floor scarcity) plus drop-in `*.py` plugin discovery.
- **FastAPI Gateway & HiDPI 3D Canvas GUI:** Zero-CDN browser dashboard mounted onto FastAPI supporting building preset/JSON editing, side-by-side comparison (local algorithms and remote HTTP/ESP32 allocators), and `output.csv` replay scrubbing.
- **ESP32-C6 Edge Allocator over Wi-Fi:** Zero-dependency MicroPython `v1.29.0` port of `smart_dd` (`esp32/smart_dd_esp.py`) with a pure-socket HTTP/1.1 Keep-Alive server (`esp32/http_server.py`) hosting a private Wi-Fi Hotspot (`SmartElevator-ESP` at `http://192.168.4.1`, channel `6`, `13 dBm`).

---

## Verified Benchmark Results

### Built-in Seed-42 Benchmarks (`avg_total_time_s`, lower is better)

| Scenario | Traffic | **`smart_dd` v3** | `fcfs` | `scan` |
|---|---|---:|---:|---:|
| **Ariel Tower** | 50 req / 120 s (uniform) | **117.86 s** (`0` retries) | 133.85 s (`0` retries) | 174.14 s (`2` retries) |
| **Ariel Tower** | 20 req / 30 s (uniform) | **95.47 s** (`0` retries) | 98.90 s (`0` retries) | 101.36 s (`0` retries) |
| **3-Car Office** | 60 req / 60 s (uniform) | **127.79 s** (`0` retries) | 149.81 s (`1` retry) | 140.61 s (`1` retry) |

### 14-Scenario Held-Out Multi-Seed Evaluation (`seeds 11..20`, True End-to-End `final DROPOFF - initial ASSIGN`)

- **`smart_dd` v3:** **`157.77 s`** (`15.8` avg retries) — **wins 14/14 scenarios**
- **`fcfs`:** `180.36 s` (`smart_dd` is **12.5% faster**)
- **`scan`:** `206.87 s` (`smart_dd` is **23.7% faster**)
- **30-Passenger Lobby Burst** (`0 -> 10` in `1.5 s`, two 13-person cars at floor `0`): **`15 / 15` split**, **`4` retries** (theoretical minimum for 30 riders on 26 seats).

---

## Conclusion & Results

Across all 14 held-out multi-seed scenarios, `smart_dd` v3 wins **14/14**, cutting average end-to-end journey time by **12.5%** vs `fcfs` and **23.7%** vs `scan`, while the zero-dependency MicroPython port on **ESP32-C6-WROOM-1** achieves **100% allocation parity** over its built-in Wi-Fi Hotspot (`http://192.168.4.1`). For the full Ex3 ToDo #1–#12 checklist, results summary, takeaways, and future work, see [docs/CONCLUSION.md](file:///Users/jonathantzfania/Desktop/smart-elevator-system/docs/CONCLUSION.md).

---

## Quick Start — Docker (macOS / Linux / Windows)

1. Start **Docker Desktop** and wait until it is running.
2. Open a terminal in this project folder and run:
   ```bash
   docker compose up -d
   docker compose exec -d dev uv run python -m smart_elevator.gui --host 0.0.0.0 --port 8000
   ```
3. Open your browser:
   - **3D Dashboard & Replay Viewer:** http://localhost:8001/
   - **FastAPI Interactive API Docs:** http://localhost:8001/docs

### Useful Commands

```bash
# Run full automated test suite (73 tests across 17 test files)
docker compose exec -T dev uv run pytest -v

# Run linter
docker compose exec -T dev uv run ruff check src/ esp32/ tests/esp32/ tests/allocator/

# Run side-by-side allocator benchmark CLI
docker compose exec -T dev uv run python -m smart_elevator.allocator --config data/example.config.json --all --num-requests 50 --duration-s 120

# Generate deterministic requests.csv from config
docker compose exec -T dev uv run python -m smart_elevator.generator --config data/example.config.json --output requests.csv
```

### Shut Off Docker & Free Disk Space

*(Your project files are safe and will **not** be deleted.)*

```bash
# Quick stop (keeps image for fast restart)
docker compose down

# Full cleanup (removes container, image, and unused cache)
docker compose down --rmi all --volumes
docker system prune -a --volumes
```

---

## ESP32-C6 Setup & Wi-Fi Guide

The `esp32/` folder runs `smart_dd` v3 directly on an **ESP32-C6-WROOM-1** (official MicroPython `v1.29.0`):

- `esp32/smart_dd_esp.py` — Zero-dependency MicroPython port of `SmartDestinationDispatchAllocator` (100% parity with `smart_dd.py`)
- `esp32/http_server.py` — Pure-socket HTTP/1.1 Keep-Alive server on port `80` (`/api/health`, `/api/allocator/sessions/*`)
- `esp32/main.py` — Boot script starting Wi-Fi AP Hotspot **`SmartElevator-ESP`** (`192.168.4.1`, channel `6`, `13 dBm`)
- `esp32/README.md` — Detailed hardware & flashing notes

### Option A — Flash & Upload via Isolated `.esp-venv/` (macOS / Linux)

Docker Desktop on macOS cannot pass USB serial ports into containers, so only the USB flash/upload step runs on the host inside a gitignored `.esp-venv/` (zero global installs):

```bash
# 1. Find your ESP32-C6 serial port
ls /dev/cu.usbmodem*

# 2. Flash official MicroPython ESP32_GENERIC_C6 firmware at 0x0 (first time only)
.esp-venv/bin/esptool --chip esp32c6 --port /dev/cu.usbmodem5CF71187261 erase-flash
.esp-venv/bin/esptool --chip esp32c6 --port /dev/cu.usbmodem5CF71187261 --baud 460800 write-flash 0x0 .esp-venv/ESP32_GENERIC_C6.bin

# 3. Upload all 3 firmware files and reset
.esp-venv/bin/mpremote connect /dev/cu.usbmodem5CF71187261 fs cp esp32/smart_dd_esp.py :smart_dd_esp.py
.esp-venv/bin/mpremote connect /dev/cu.usbmodem5CF71187261 fs cp esp32/http_server.py :http_server.py
.esp-venv/bin/mpremote connect /dev/cu.usbmodem5CF71187261 fs cp esp32/main.py :main.py
.esp-venv/bin/mpremote connect /dev/cu.usbmodem5CF71187261 reset
```

### Option B — Visual GUI Upload (Thonny IDE — Windows / macOS)

1. Open [Thonny](https://thonny.org/) → bottom-right corner → select **MicroPython (ESP32)**.
2. Copy all three files to the device: `esp32/smart_dd_esp.py`, `esp32/http_server.py`, and `esp32/main.py`.
3. Press the **RST** button on the ESP32-C6.

### Connect & Run Over Wi-Fi

1. Connect your computer's Wi-Fi to **`SmartElevator-ESP`** (password: **`12345678`**).
2. Verify in your browser: **http://192.168.4.1/api/health**
   *(Returns `{"status": "ok", "device": "esp32-c6", "algorithm": "smart_dd"}`.)*
3. In the 3D GUI (**http://localhost:8001/**) → **Setup** tab → **Remote / ESP32** → add URL **`http://192.168.4.1`** and run a simulation side-by-side with local `fcfs`, `scan`, and `smart_dd`!

---

## Project Structure & Documentation Index

```text
smart-elevator-system/
├── README.md                      # This guide (Problem Statement, Benchmarks, Docker & ESP32 setup)
├── Dockerfile & docker-compose.yml
├── pyproject.toml & uv.lock
├── data/example.config.json       # Reference Ariel Tower building config
├── esp32/                         # Zero-dependency ESP32-C6 MicroPython firmware
│   ├── smart_dd_esp.py
│   ├── http_server.py
│   ├── main.py
│   └── README.md
├── docs/
│   ├── CONTRACT.md                # Shared class JSON/CSV contract & Draft 2020-12 Schema
│   ├── ALGORITHM.md               # smart_dd v3 design, parameters, benchmarks & ESP32 parity
│   ├── SRS.md                     # Software Requirements Specification
│   ├── SDD.md                     # Software Design Description & ADRs (ADR-01..ADR-07)
│   ├── EDD.md                     # Engineering Design Document (Kinematics, API, ESP32)
│   ├── STP.md                     # Software Test Plan
│   ├── STD.md                     # Software Test Description (17 files, 73 tests)
│   └── CONCLUSION.md              # Assignment conclusion, Ex3 checklist & final results
├── specs/                         # Spec-Kit artifacts (001-contract .. 007-esp32-edge)
├── src/smart_elevator/
│   ├── contract/                  # Schema, Pydantic models, 8 rules, CSV I/O, metrics
│   ├── generator/                 # Deterministic request generator & CLI
│   ├── simulator/                 # Discrete-event kinematics & LOOK car simulator
│   ├── allocator/                 # fcfs, scan, smart_dd v3, plugin registry, benchmark & CLI
│   ├── api/                       # FastAPI gateway, SessionManager & RemoteAllocatorClient
│   └── gui/                       # Unified HiDPI 3D Canvas dashboard & output.csv replay viewer
└── tests/                         # Full pytest suite (73 tests across 17 files)
```
