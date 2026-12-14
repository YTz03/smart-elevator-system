"""Zero-dependency HTTP/1.1 Keep-Alive server for ESP32 MicroPython & CPython tests."""

import gc
import json
import socket

from smart_dd_esp import SmartDDEspAllocator

_STATUS_TEXT = {
    200: "OK",
    201: "Created",
    204: "No Content",
    400: "Bad Request",
    404: "Not Found",
    405: "Method Not Allowed",
    422: "Unprocessable Entity",
    500: "Internal Server Error",
}


class AllocatorServiceState:
    """Holds the single active ESP32 allocator session (bounded RAM)."""

    def __init__(self):
        self.counter = 0
        self.session_id = None
        self.allocator = None
        self.initialized = False

    def create_session(self):
        self.counter += 1
        self.session_id = f"esp{self.counter}"
        self.allocator = SmartDDEspAllocator()
        self.initialized = False
        gc.collect()
        return {
            "session_id": self.session_id,
            "algorithm": SmartDDEspAllocator.ALGORITHM_KEY,
            "display_name": SmartDDEspAllocator.ALGORITHM_NAME,
            "initialized": False,
        }

    def get_session(self, sid):
        if self.session_id is None or sid != self.session_id:
            return None
        return {
            "session_id": self.session_id,
            "algorithm": SmartDDEspAllocator.ALGORITHM_KEY,
            "display_name": SmartDDEspAllocator.ALGORITHM_NAME,
            "initialized": self.initialized,
        }

    def delete_session(self, sid):
        if self.session_id is None or sid != self.session_id:
            return False
        self.session_id = None
        self.allocator = None
        self.initialized = False
        gc.collect()
        return True


def _json_response(status_code, payload=None, keep_alive=True):
    reason = _STATUS_TEXT.get(status_code, "OK")
    conn_hdr = "keep-alive" if keep_alive else "close"
    if payload is None:
        body_bytes = b""
    else:
        body_bytes = json.dumps(payload).encode("utf-8")

    headers = (
        f"HTTP/1.1 {status_code} {reason}\r\n"
        "Content-Type: application/json\r\n"
        f"Content-Length: {len(body_bytes)}\r\n"
        "Access-Control-Allow-Origin: *\r\n"
        "Access-Control-Allow-Methods: GET, POST, DELETE, OPTIONS\r\n"
        "Access-Control-Allow-Headers: Content-Type\r\n"
        f"Connection: {conn_hdr}\r\n"
        "\r\n"
    )
    return headers.encode("utf-8") + body_bytes


def _error_response(status_code, code, message, keep_alive=True):
    return _json_response(
        status_code,
        {"error": {"code": code, "message": str(message)}},
        keep_alive=keep_alive,
    )


def _recv_http_request(conn):
    """Read one full HTTP/1.1 request from `conn`. Returns None on clean EOF."""
    buf = b""
    while b"\r\n\r\n" not in buf:
        chunk = conn.recv(1024)
        if not chunk:
            return None
        buf += chunk
        if len(buf) > 65536:
            raise ValueError("HTTP header too large")

    sep = buf.find(b"\r\n\r\n")
    header_bytes = buf[:sep]
    body_buf = buf[sep + 4 :]

    header_lines = header_bytes.decode("utf-8").split("\r\n")
    request_line = header_lines[0].strip()
    parts = request_line.split(" ")
    if len(parts) < 2:
        raise ValueError("Malformed HTTP request line")
    method = parts[0].upper()
    path = parts[1].split("?", 1)[0]

    headers = {}
    for line in header_lines[1:]:
        if ":" in line:
            k, v = line.split(":", 1)
            headers[k.strip().lower()] = v.strip()

    content_length = int(headers.get("content-length", "0") or "0")
    while len(body_buf) < content_length:
        chunk = conn.recv(min(4096, content_length - len(body_buf)))
        if not chunk:
            break
        body_buf += chunk

    body_bytes = body_buf[:content_length]
    conn_hdr = headers.get("connection", "").lower()
    keep_alive = conn_hdr != "close"
    return method, path, body_bytes, keep_alive


def _handle_request(service, method, path, body_bytes):
    if method == "OPTIONS":
        return 204, None

    if method == "GET" and path in ("/", "/api/health"):
        return 200, {
            "status": "ok",
            "device": "esp32-c6",
            "algorithm": SmartDDEspAllocator.ALGORITHM_KEY,
        }

    if path == "/api/allocator/sessions" and method == "POST":
        return 201, service.create_session()

    prefix = "/api/allocator/sessions/"
    if path.startswith(prefix):
        rest = path[len(prefix) :]
        parts = [p for p in rest.split("/") if p]
        if len(parts) == 1:
            sid = parts[0]
            if method == "GET":
                info = service.get_session(sid)
                if info is None:
                    return 404, {"error": {"code": "SESSION_NOT_FOUND", "message": "Unknown session"}}
                return 200, info
            if method == "DELETE":
                if not service.delete_session(sid):
                    return 404, {"error": {"code": "SESSION_NOT_FOUND", "message": "Unknown session"}}
                return 200, {"status": "closed", "session_id": sid}
            return 405, {"error": {"code": "METHOD_NOT_ALLOWED", "message": "Method not allowed"}}

        if len(parts) == 2 and method == "POST":
            sid, action = parts[0], parts[1]
            if service.session_id is None or sid != service.session_id:
                return 404, {"error": {"code": "SESSION_NOT_FOUND", "message": "Unknown session"}}

            try:
                payload = json.loads(body_bytes.decode("utf-8")) if body_bytes else {}
            except (ValueError, UnicodeDecodeError) as exc:
                return 400, {"error": {"code": "INVALID_JSON", "message": str(exc)}}

            if action == "init":
                try:
                    service.allocator.init(payload)
                    service.initialized = True
                    gc.collect()
                    building = payload["building"]
                    return 200, {
                        "session_id": sid,
                        "algorithm": SmartDDEspAllocator.ALGORITHM_KEY,
                        "initialized": True,
                        "building_name": building["name"],
                        "elevator_count": len(building["elevators"]),
                    }
                except (ValueError, KeyError, TypeError) as exc:
                    return 422, {"error": {"code": "VALIDATION_ERROR", "message": str(exc)}}

            if action == "update_state":
                try:
                    service.allocator.update_state(payload)
                    return 200, {
                        "status": "ok",
                        "session_id": sid,
                        "elevator_id": payload["elevator_id"],
                        "time_s": payload["time_s"],
                    }
                except (ValueError, KeyError, TypeError) as exc:
                    return 422, {"error": {"code": "ALLOCATION_ERROR", "message": str(exc)}}

            if action == "allocate":
                try:
                    resp = service.allocator.allocate(payload)
                    return 200, resp
                except (ValueError, KeyError, TypeError) as exc:
                    return 422, {"error": {"code": "ALLOCATION_ERROR", "message": str(exc)}}

    return 404, {"error": {"code": "NOT_FOUND", "message": "Endpoint not found"}}


def create_server_socket(host="0.0.0.0", port=80):
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind((host, port))
    sock.listen(4)
    return sock


def serve_forever(sock, stop_flag=None):
    service = AllocatorServiceState()
    if stop_flag is not None:
        sock.settimeout(0.2)

    req_counter = 0
    while stop_flag is None or not stop_flag():
        try:
            conn, _addr = sock.accept()
        except OSError:
            continue

        try:
            conn.settimeout(10.0)
            while True:
                parsed = _recv_http_request(conn)
                if parsed is None:
                    break
                method, path, body_bytes, keep_alive = parsed
                status, payload = _handle_request(service, method, path, body_bytes)
                raw_resp = _json_response(status, payload, keep_alive=keep_alive)
                conn.sendall(raw_resp)
                req_counter += 1
                if req_counter % 25 == 0:
                    gc.collect()
                if not keep_alive:
                    break
        except (OSError, ValueError) as exc:
            try:
                conn.sendall(_error_response(500, "INTERNAL_ERROR", exc, keep_alive=False))
            except OSError:
                return
        finally:
            try:
                conn.close()
            except OSError:
                pass


def run_server(host="0.0.0.0", port=80):
    sock = create_server_socket(host=host, port=port)
    print(f"HTTP allocator server listening on http://{host}:{port}")
    try:
        serve_forever(sock)
    finally:
        sock.close()
