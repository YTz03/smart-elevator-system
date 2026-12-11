# ESP32-C6 Private Wi-Fi (SoftAP) + CONTRACT.md HTTP Allocator Server
# Compatible with smart_elevator.api.RemoteAllocatorClient

import gc
import json
import socket
import time
import network

from smart_dd import SmartDDAllocator

AP_SSID = "SmartElevator-ESP32"
AP_PASS = "elevator123"
HTTP_PORT = 8000

sessions = {}
session_counter = 0


def start_softap():
    ap = network.WLAN(network.AP_IF)
    ap.active(True)
    ap.config(essid=AP_SSID, password=AP_PASS, authmode=network.AUTH_WPA_WPA2_PSK)
    while not ap.active():
        time.sleep_ms(100)
    ip = ap.ifconfig()[0]
    print("SoftAP READY | SSID:", AP_SSID, "| PASS:", AP_PASS, "| IP:", ip)
    return ip


def _read_http_request(conn):
    conn.settimeout(5.0)
    data = b""
    while b"\r\n\r\n" not in data:
        chunk = conn.recv(1024)
        if not chunk:
            break
        data += chunk
        if len(data) > 65536:
            break
    if not data:
        return None, None, b""
    header_bytes, _, body = data.partition(b"\r\n\r\n")
    header_lines = header_bytes.decode("utf-8", "ignore").split("\r\n")
    parts = header_lines[0].split(" ")
    if len(parts) < 2:
        return None, None, b""
    method, path = parts[0], parts[1].split("?")[0]

    content_len = 0
    for line in header_lines[1:]:
        if line.lower().startswith("content-length:"):
            try:
                content_len = int(line.split(":", 1)[1].strip())
            except ValueError:
                content_len = 0
    while len(body) < content_len:
        chunk = conn.recv(min(2048, content_len - len(body)))
        if not chunk:
            break
        body += chunk
    return method, path, body


def _send_json(conn, status_code, status_text, obj):
    payload = json.dumps(obj).encode("utf-8")
    resp = (
        "HTTP/1.1 %d %s\r\n"
        "Content-Type: application/json\r\n"
        "Content-Length: %d\r\n"
        "Connection: close\r\n\r\n" % (status_code, status_text, len(payload))
    ).encode("utf-8") + payload
    conn.sendall(resp)


def handle_request(method, path, body):
    global session_counter

    if method == "GET" and path in ("/", "/health"):
        return 200, "OK", {"status": "ok", "algorithm": "smart_dd", "device": "esp32-c6"}

    if method == "POST" and path == "/api/allocator/sessions":
        session_counter += 1
        sid = "esp-" + str(session_counter)
        sessions[sid] = SmartDDAllocator()
        return 200, "OK", {"session_id": sid, "algorithm": "smart_dd"}

    prefix = "/api/allocator/sessions/"
    if path.startswith(prefix):
        rest = path[len(prefix):]
        parts = rest.split("/")
        sid = parts[0]
        if sid not in sessions:
            return 404, "Not Found", {"error": {"message": "Unknown session_id: " + sid}}

        if method == "DELETE" and len(parts) == 1:
            del sessions[sid]
            gc.collect()
            return 200, "OK", {"status": "closed", "session_id": sid}

        if method == "POST" and len(parts) == 2:
            action = parts[1]
            data = json.loads(body.decode("utf-8")) if body else {}
            alloc = sessions[sid]
            if action == "init":
                alloc.init(data)
                return 200, "OK", {"status": "initialized"}
            if action == "update_state":
                alloc.update_state(data)
                return 200, "OK", {"status": "updated"}
            if action == "allocate":
                result = alloc.allocate(data)
                return 200, "OK", result

    return 404, "Not Found", {"error": {"message": "Not found: " + str(path)}}


def serve():
    ip = start_softap()
    addr = socket.getaddrinfo("0.0.0.0", HTTP_PORT)[0][-1]
    srv = socket.socket()
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(addr)
    srv.listen(4)
    print("HTTP Allocator Server listening on http://%s:%d" % (ip, HTTP_PORT))

    while True:
        conn, _client = srv.accept()
        try:
            method, path, body = _read_http_request(conn)
            if method is not None:
                code, text, obj = handle_request(method, path, body)
                _send_json(conn, code, text, obj)
        except Exception as exc:
            try:
                _send_json(conn, 400, "Bad Request", {"error": {"message": str(exc)}})
            except Exception:
                pass
        finally:
            conn.close()
            gc.collect()


if __name__ == "__main__":
    serve()
