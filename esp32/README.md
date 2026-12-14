# ESP32-C6 MicroPython Smart DD Allocator

Standalone, zero-dependency MicroPython firmware that runs `SmartDDEspAllocator` (`smart_dd`) directly on an **ESP32-C6-WROOM-1** and exposes the HTTP Allocator-as-a-Service endpoints expected by `RemoteAllocatorClient` and the 3D GUI.

## Files

- `smart_dd_esp.py` — Zero-dependency port of `SmartDestinationDispatchAllocator` (plain `dict`/`list`/`set`/`math`, 100% parity with `smart_dd.py`).
- `http_server.py` — Pure `socket` HTTP/1.1 Keep-Alive server implementing `/api/health`, `/api/allocator/sessions`, `/init`, `/update_state`, `/allocate`, and `DELETE`.
- `main.py` — Boot script starting Wi-Fi Access Point (Hotspot) mode and listening on port `80`.

## Hotspot Connection Details

- **Wi-Fi SSID:** `SmartElevator-ESP`
- **Password:** `12345678`
- **Remote URL (for 3D GUI / `RemoteAllocatorClient`):** `http://192.168.4.1`

## Flashing & Uploading over USB (macOS Host)

Docker Desktop on macOS cannot pass USB serial ports into containers, so only the USB flash/upload step runs on your Mac host (using an isolated, gitignored `.esp-venv/` or `uvx`, with zero global installs):

```bash
# 1. Find your ESP32-C6 serial port
ls /dev/cu.usbmodem*

# 2. Flash official MicroPython ESP32_GENERIC_C6 firmware at 0x0 (first time only)
.esp-venv/bin/esptool --chip esp32c6 --port /dev/cu.usbmodem5CF71187261 erase-flash
.esp-venv/bin/esptool --chip esp32c6 --port /dev/cu.usbmodem5CF71187261 --baud 460800 write-flash 0x0 .esp-venv/ESP32_GENERIC_C6.bin

# 3. Upload the allocator files
.esp-venv/bin/mpremote connect /dev/cu.usbmodem5CF71187261 fs cp esp32/smart_dd_esp.py :smart_dd_esp.py
.esp-venv/bin/mpremote connect /dev/cu.usbmodem5CF71187261 fs cp esp32/http_server.py :http_server.py
.esp-venv/bin/mpremote connect /dev/cu.usbmodem5CF71187261 fs cp esp32/main.py :main.py
.esp-venv/bin/mpremote connect /dev/cu.usbmodem5CF71187261 reset
```

*(Hotspot runs on channel `6` at `13 dBm` to ensure reliable USB-powered broadcasting.)*

## Using with the 3D GUI

1. Connect your Mac to Wi-Fi **`SmartElevator-ESP`** (password `12345678`).
2. Open the 3D GUI (`http://localhost:8001` from Docker) and add a **Remote / ESP32** target with URL `http://192.168.4.1`.
3. Click **Run Simulation** to compare your ESP32-C6 live against local `fcfs`, `scan`, and `smart_dd`.
