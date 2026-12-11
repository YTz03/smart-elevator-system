# Smart Elevator Allocation System

## Goal

Design an end-to-end **Smart Elevator Allocation System** that simulates a multi-story building with smart elevators, optimizes real-time destination-dispatch allocation, supports side-by-side 3D algorithm comparison, and runs the allocation algorithm directly on an **ESP32 microcontroller over Wi-Fi** using the shared class HTTP/JSON contract.

## Problem Statement

Given a multi-story building with a set of (smart) elevators, we would like to design a system for optimizing the allocation of an elevator upon a “call”. The allocation should be done in real time (online), and the overall objective function should minimize the overall waiting time (the time between calling an elevator and getting to the destination, `DROPOFF - ASSIGN`).

## Core Features

- **Destination Dispatch Systems:** Passengers select their target floor beforehand (via keypad, keycard, or mobile app) instead of pressing "up" or "down", grouping people heading to the same or adjacent floors into the same car to reduce unnecessary stops.
- **Sensors & Real-Time Monitoring:** Cabins track speed, position, weight load, passenger count, and stop queues, feeding live `ElevatorState` telemetry into the central allocator.
- **AI & Traffic Algorithms:** Built-in `fcfs`, `scan`, and optimized `smart_dd` (Smart Destination Dispatch with passenger-level LOOK trajectory simulation, peak-hour sector zoning, and capacity awareness) plus drop-in plugin support.
- **ESP32 Edge Allocator over Wi-Fi:** The exact `smart_dd` algorithm runs standalone on an **ESP32-C6 (MicroPython)** hosting its own private Wi-Fi network (`SmartElevator-ESP32`) and HTTP/JSON API, allowing the PC simulator (or a real elevator) to request live allocations over Wi-Fi.

---

## Quick Start — Docker (Windows PowerShell)

### How to Open & Run the Simulation
1. **Start Docker Desktop** from the Windows Start Menu and wait until it is running.
2. Open **PowerShell** in this project folder and run:
   ```powershell
   docker compose up -d
   docker compose exec dev uv sync
   docker compose exec dev uv run python -m smart_elevator.gui --host 0.0.0.0 --port 8000
   ```
3. Open your browser:
   - **3D Dashboard & Replay Viewer:** http://localhost:8001/
   - **FastAPI Interactive API Docs:** http://localhost:8001/docs

### How to Run the Tests
```powershell
docker compose exec dev uv run pytest -v
```

### How to Shut Off Docker & Free Disk Space
*(Your project files on Windows are safe and will **not** be deleted.)*

1. **Stop the container (quick stop, keeps image for fast restart):**
   ```powershell
   docker compose down
   ```
2. **Stop AND delete the container, image, and unused cache to free disk space:**
   ```powershell
   docker compose down --rmi all --volumes
   docker system prune -a --volumes
   ```
   *(Press `y` when prompted.)*
3. Right-click the **Docker whale icon** in the Windows taskbar (bottom-right) → click **Quit Docker Desktop**.

---

## ESP32-C6 Setup & Wi-Fi Guide (No AI Tools Needed)

The `esp32/` folder contains everything needed to run `smart_dd` directly on an **ESP32-C6** (running MicroPython):
- `esp32/smart_dd.py` — Exact MicroPython port of `SmartDestinationDispatchAllocator`
- `esp32/main.py` — Private Wi-Fi Hotspot (`SmartElevator-ESP32`) + HTTP/JSON server on port `8000`
- `esp32/flash.ps1` — One-command Windows uploader script

### Step 1 — Upload the Two Files to Your ESP32
Plug the ESP32 into your PC with a **data-capable USB-C cable**, then choose either method:

- **Option A — One Command (Windows PowerShell, no extra software):**
  ```powershell
  .\esp32\flash.ps1
  ```
  *(Auto-detects the ESP32 COM port, uploads `smart_dd.py` and `main.py`, and reboots the board. You can also specify a port manually: `.\esp32\flash.ps1 -Port COM3`.)*

- **Option B — Visual GUI (Thonny IDE, beginner-friendly):**
  1. Download and open [Thonny](https://thonny.org/) → bottom-right corner → select **MicroPython (ESP32)**.
  2. Open `esp32/smart_dd.py` → **File → Save As → MicroPython device** → name it `smart_dd.py`.
  3. Open `esp32/main.py` → **File → Save As → MicroPython device** → name it `main.py`.
  4. Press the **RST** button on the ESP32.

### Step 2 — Run Over Wi-Fi Only
1. Unplug the ESP32 from your PC and power it from any **phone USB-C charger** (wait ~3 seconds to boot).
2. Connect your PC's Wi-Fi to **`SmartElevator-ESP32`** (password: **`elevator123`**).
3. Verify it's alive in your browser: **http://192.168.4.1:8000/health**
   *(Should return `{"status": "ok", "algorithm": "smart_dd", "device": "esp32-c6"}`.)*
4. In the 3D GUI (**http://localhost:8001/**) → **Setup** tab → open **Remote Allocators (Classmate / ESP32)** → click **+ Add URL**:
   - **Label:** `ESP32 Smart DD`
   - **Algorithm:** `smart_dd`
   - **Base URL:** `http://192.168.4.1:8000`
   - **Timeout (s):** `10`
5. Click **Apply & Simulate** to watch your ESP32 run live over Wi-Fi (standalone or side-by-side with the PC algorithms)!

---

## Project Structure & Documentation Index

```text
smart-elevator-system/
├── README.md                      # This guide (Problem Statement, Docker & ESP32 setup)
├── Dockerfile & docker-compose.yml
├── pyproject.toml
├── data/example.config.json       # Official Ariel Tower building config
├── esp32/                         # ESP32-C6 MicroPython firmware & 1-command uploader
│   ├── smart_dd.py
│   ├── main.py
│   └── flash.ps1
├── docs/
│   ├── CONTRACT.md                # Shared class JSON/CSV contract & JSON Schema
│   ├── ALGORITHM.md               # Smart DD algorithm design & optimality notes
│   ├── SRS.md                     # Software Requirements Specification
│   ├── SDD.md                     # Software Design Document
│   ├── EDD.md                     # Engineering Design Document
│   ├── STP.md                     # Software Test Plan
│   └── STD.md                     # Software Test Descriptions
├── src/smart_elevator/
│   ├── contract/                  # Schema, models, validators, CSV I/O, metrics
│   ├── generator/                 # Deterministic request generator & CLI
│   ├── simulator/                 # Discrete-event kinematics & LOOK car simulator
│   ├── allocator/                 # fcfs, scan, smart_dd, plugin registry, benchmark
│   ├── api/                       # FastAPI gateway & RemoteAllocatorClient
│   └── gui/                       # Unified 3D dashboard & output.csv replay viewer
└── tests/                         # Full pytest suite (contract, generator, simulator, allocator, api, gui)
```
