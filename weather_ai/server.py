from __future__ import annotations

import json
import mimetypes
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, urlparse

from weather_ai.analysis import analyze_weather
from weather_ai.config import HOST, PORT, STATIC_DIR
from weather_ai.data import CITY_SNAPSHOTS
from weather_ai.serial_service import SerialWeatherReceiver
from weather_ai.vision import analyze_vision_image, decode_image_payload, fuse_vision_metrics, vision_status


class WeatherHandler(BaseHTTPRequestHandler):
    server_version = "WeatherAI/3.0"
    serial_receiver: SerialWeatherReceiver

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/api/cities":
            self.send_json({"cities": list(CITY_SNAPSHOTS.keys())})
            return
        if parsed.path == "/api/weather":
            query = parse_qs(parsed.query)
            city = query.get("city", ["北京"])[0]
            snapshot = CITY_SNAPSHOTS.get(city, CITY_SNAPSHOTS["北京"])
            self.send_json(analyze_weather(snapshot, source="sample"))
            return
        if parsed.path == "/api/latest":
            latest = self.serial_receiver.latest_analysis()
            if latest is None:
                self.send_json({"has_data": False, "analysis": analyze_weather(CITY_SNAPSHOTS["北京"], source="sample")})
            else:
                self.send_json({"has_data": True, "analysis": latest})
            return
        if parsed.path == "/api/serial/status":
            self.send_json(self.serial_receiver.status())
            return
        if parsed.path == "/api/vision/status":
            self.send_json(vision_status())
            return
        self.serve_static(parsed.path)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        payload = self.read_json_body()
        if payload is None and parsed.path != "/api/serial/disconnect":
            self.send_error(HTTPStatus.BAD_REQUEST, "Invalid JSON payload")
            return

        if parsed.path == "/api/analyze":
            self.send_json(analyze_weather(payload or {}, source="manual"))
            return

        if parsed.path == "/api/vision/analyze":
            body = payload or {}
            image_data = str(body.get("image_data", ""))
            metrics = body.get("metrics", {})
            if not isinstance(metrics, dict):
                metrics = {}
            try:
                image_bytes = decode_image_payload(image_data)
                vision_result = analyze_vision_image(image_bytes)
                fused_metrics = fuse_vision_metrics(metrics, vision_result)
                analysis = analyze_weather(fused_metrics, source="vision_fusion")
            except Exception as exc:
                self.send_json({"ok": False, "error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
                return
            self.send_json({"ok": True, "vision": vision_result, "analysis": analysis})
            return

        if parsed.path == "/api/serial/connect":
            body = payload or {}
            port = str(body.get("port", "")).strip()
            baudrate = int(body.get("baudrate", 9600))
            self.send_json(self.serial_receiver.connect(port, baudrate))
            return

        if parsed.path == "/api/serial/disconnect":
            self.send_json(self.serial_receiver.disconnect())
            return

        if parsed.path == "/api/serial/mock":
            body = payload or {}
            self.serial_receiver.ingest_payload(body)
            self.send_json({"ok": True, "message": "已写入一条模拟串口数据。", "analysis": self.serial_receiver.latest_analysis()})
            return

        self.send_error(HTTPStatus.NOT_FOUND, "Unknown API endpoint")

    def read_json_body(self) -> dict[str, Any] | None:
        try:
            length = int(self.headers.get("Content-Length", "0"))
            raw_body = self.rfile.read(length) if length > 0 else b"{}"
            payload = json.loads(raw_body.decode("utf-8"))
            return payload if isinstance(payload, dict) else {}
        except (ValueError, json.JSONDecodeError):
            return None

    def serve_static(self, request_path: str) -> None:
        relative = "index.html" if request_path in {"", "/"} else request_path.lstrip("/")
        file_path = (STATIC_DIR / relative).resolve()
        if not str(file_path).startswith(str(STATIC_DIR.resolve())) or not file_path.exists():
            self.send_error(HTTPStatus.NOT_FOUND, "File not found")
            return

        mime_type = mimetypes.guess_type(str(file_path))[0] or "application/octet-stream"
        try:
            data = file_path.read_bytes()
        except OSError:
            self.send_error(HTTPStatus.INTERNAL_SERVER_ERROR, "Failed to read file")
            return

        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", f"{mime_type}; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def send_json(self, payload: dict[str, Any], status: HTTPStatus = HTTPStatus.OK) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: Any) -> None:
        return


def build_handler(serial_receiver: SerialWeatherReceiver) -> type[WeatherHandler]:
    class BoundWeatherHandler(WeatherHandler):
        pass

    BoundWeatherHandler.serial_receiver = serial_receiver
    return BoundWeatherHandler


def run_server(serial_receiver: SerialWeatherReceiver) -> None:
    server = ThreadingHTTPServer((HOST, PORT), build_handler(serial_receiver))
    print(f"Weather AI server running at http://{HOST}:{PORT}")
    if not serial_receiver.available:
        print("Serial support is disabled. Install pyserial with: pip install pyserial")
    vision = vision_status()
    if vision["available"]:
        print(f"Vision classifier loaded from {vision['model_path']} ({vision['device']})")
    else:
        print(f"Vision classifier unavailable: {vision['error']}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServer stopped.")
    finally:
        serial_receiver.disconnect()
        server.server_close()

