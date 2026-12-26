from collections import defaultdict, deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import socket
import threading
import time

from database import DB_PATH, init_db
from services import (
    activate_kiosk,
    authenticate_kiosk,
    cast_ballot,
    close_kiosk_clean,
    get_ballot_structure,
    get_election_status,
    unlock_kiosk,
    verify_kiosk_token,
    verify_otvc,
)

RATE_LIMIT_WINDOW = 60.0
RATE_LIMIT_MAX_FAILS = 15


class _RateLimiter:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def is_limited(self, key: str) -> bool:
        now = time.monotonic()
        with self._lock:
            q = self._hits[key]
            while q and now - q[0] > RATE_LIMIT_WINDOW:
                q.popleft()
            return len(q) >= RATE_LIMIT_MAX_FAILS

    def record_failure(self, key: str) -> None:
        now = time.monotonic()
        with self._lock:
            q = self._hits[key]
            while q and now - q[0] > RATE_LIMIT_WINDOW:
                q.popleft()
            q.append(now)


def _make_handler(db_path: Path | str):
    limiter = _RateLimiter()

    class KioskAPIHandler(BaseHTTPRequestHandler):
        def log_message(self, _format: str, *_args: object) -> None:
            return

        def _send_json(self, status: int, payload: dict) -> None:
            body = json.dumps(payload).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _read_json(self) -> dict | None:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > 65536:
                return {}
            try:
                data = json.loads(self.rfile.read(length).decode("utf-8"))
                return data if isinstance(data, dict) else None
            except (ValueError, UnicodeDecodeError):
                return None

        def _require_kiosk(self) -> str | None:
            auth_header = self.headers.get("Authorization", "")
            if not auth_header.startswith("Bearer "):
                self._send_json(401, {"error": "Missing booth token."})
                return None
            token = auth_header[7:].strip()
            kiosk_id = verify_kiosk_token(token, db_path)
            if kiosk_id is None:
                self._send_json(401, {"error": "Invalid or revoked booth token."})
                return None
            return kiosk_id

        def do_GET(self) -> None:
            if self.path == "/api/ping":
                self._send_json(200, {"ok": True})
                return
            if self.path == "/api/election/status":
                kiosk_id = self._require_kiosk()
                if kiosk_id is None:
                    return
                self._send_json(200, {"status": get_election_status(db_path)})
                return
            self._send_json(404, {"error": "Not found."})

        def do_POST(self) -> None:
            payload = self._read_json()
            if payload is None:
                self._send_json(400, {"error": "Invalid JSON payload."})
                return
            client_ip = self.client_address[0]

            if self.path == "/api/kiosk/login":
                key = f"login:{client_ip}"
                if limiter.is_limited(key):
                    self._send_json(429, {"error": "Too many attempts. Wait a minute."})
                    return
                result = authenticate_kiosk(
                    str(payload.get("kiosk_id", "")),
                    str(payload.get("password", "")),
                    db_path,
                )
                if result is None:
                    limiter.record_failure(key)
                    self._send_json(401, {"error": "Invalid kiosk credentials or disabled booth."})
                    return
                token, state = result
                self._send_json(200, {"token": token, "state": state})
                return

            kiosk_id = self._require_kiosk()
            if kiosk_id is None:
                return

            if self.path == "/api/kiosk/activate":
                try:
                    activate_kiosk(kiosk_id, str(payload.get("exit_password", "")), db_path)
                except ValueError as exc:
                    self._send_json(400, {"error": str(exc)})
                    return
                self._send_json(200, {"ok": True, "state": "active"})
                return

            if self.path == "/api/kiosk/unlock":
                key = f"unlock:{kiosk_id}"
                if limiter.is_limited(key):
                    self._send_json(429, {"error": "Too many unlock attempts."})
                    return
                ok = unlock_kiosk(kiosk_id, str(payload.get("password", "")), db_path)
                if not ok:
                    limiter.record_failure(key)
                    self._send_json(403, {"error": "Invalid exit or admin password."})
                    return
                self._send_json(200, {"ok": True, "state": "idle"})
                return

            if self.path == "/api/kiosk/close":
                key = f"close:{kiosk_id}"
                if limiter.is_limited(key):
                    self._send_json(429, {"error": "Too many exit attempts."})
                    return
                ok = close_kiosk_clean(kiosk_id, str(payload.get("password", "")), db_path)
                if not ok:
                    limiter.record_failure(key)
                    self._send_json(403, {"error": "Invalid exit or admin password."})
                    return
                self._send_json(200, {"ok": True, "state": "idle"})
                return

            if self.path == "/api/ballot/structure":
                try:
                    posts = get_ballot_structure(str(payload.get("house", "")), db_path)
                except ValueError as exc:
                    self._send_json(400, {"error": str(exc)})
                    return
                self._send_json(200, {"posts": posts})
                return

            if self.path == "/api/otvc/verify":
                key = f"otvc:{kiosk_id}"
                if limiter.is_limited(key):
                    self._send_json(429, {"error": "Too many failed code attempts. Please wait."})
                    return
                try:
                    ok, message = verify_otvc(
                        str(payload.get("house", "")),
                        str(payload.get("code", "")),
                        db_path,
                    )
                except ValueError as exc:
                    self._send_json(400, {"error": str(exc)})
                    return
                if not ok:
                    limiter.record_failure(key)
                self._send_json(200, {"ok": ok, "message": message})
                return

            if self.path == "/api/ballot/cast":
                raw_selections = payload.get("selections")
                if not isinstance(raw_selections, dict):
                    self._send_json(400, {"error": "Selections must be an object."})
                    return
                try:
                    selections = {int(k): int(v) for k, v in raw_selections.items()}
                    cast_ballot(
                        str(payload.get("house", "")),
                        str(payload.get("code", "")),
                        selections,
                        db_path,
                    )
                except ValueError as exc:
                    self._send_json(400, {"error": str(exc)})
                    return
                self._send_json(200, {"ok": True})
                return

            self._send_json(404, {"error": "Not found."})

    return KioskAPIHandler


def get_local_lan_ip() -> str:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(("8.8.8.8", 80))
            return sock.getsockname()[0]
    except OSError:
        return "127.0.0.1"


def start_server(
    host: str = "0.0.0.0",
    port: int = 8080,
    db_path: Path | str = DB_PATH,
) -> tuple[ThreadingHTTPServer, threading.Thread]:
    init_db(db_path)
    server = ThreadingHTTPServer((host, port), _make_handler(db_path))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, thread


def main() -> None:
    server, _thread = start_server()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.shutdown()


if __name__ == "__main__":
    main()
