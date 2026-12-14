"""ESP32-C6 MicroPython entry point: starts Wi-Fi Hotspot and Smart DD HTTP server."""

import time

import network
from http_server import run_server

AP_SSID = "SmartElevator-ESP"
AP_PASSWORD = "12345678"
AP_IP = "192.168.4.1"
AP_CHANNEL = 6


def start_hotspot():
    ap = network.WLAN(network.AP_IF)
    ap.active(False)
    time.sleep(0.3)
    ap.active(True)
    for _ in range(20):
        if ap.active():
            break
        time.sleep(0.1)

    auth_wpa2 = getattr(network, "AUTH_WPA2_PSK", 3)
    try:
        ap.config(ssid=AP_SSID, key=AP_PASSWORD, security=auth_wpa2, channel=AP_CHANNEL)
    except TypeError:
        try:
            ap.config(ssid=AP_SSID, password=AP_PASSWORD, security=auth_wpa2)
        except TypeError:
            ap.config(essid=AP_SSID, password=AP_PASSWORD)

    try:
        ap.config(txpower=13.0)
    except (ValueError, OSError, TypeError):
        pass

    ap.ifconfig((AP_IP, "255.255.255.0", AP_IP, AP_IP))
    time.sleep(0.5)

    print("========================================")
    print("ESP32-C6 Smart DD Hotspot Ready")
    print(f"Wi-Fi SSID : {AP_SSID} (ch {ap.config('channel')})")
    print(f"Password   : {AP_PASSWORD}")
    print(f"Remote URL : http://{ap.ifconfig()[0]}")
    print("========================================")


def main():
    start_hotspot()
    run_server(host="0.0.0.0", port=80)


if __name__ == "__main__":
    main()
