from __future__ import annotations

import hmac
import json
import mimetypes
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, urlparse

from weather_ai.analysis import analyze_weather
from weather_ai.config import AUTH_TOKEN, DB_PATH, HOST, PORT, STATIC_DIR
from weather_ai.data import CITY_SNAPSHOTS
from weather_ai.serial_service import SerialWeatherReceiver
from weather_ai.storage import init_db, list_reports, save_report
from weather_ai.vision import analyze_vision_image, decode_image_payload, fuse_vision_metrics, vision_status

# 普通请求体上限；视觉接口需容纳 8MB 图片的 base64（约 10.7MB）
MAX_BODY_BYTES = 64 * 1024
MAX_VISION_BODY_BYTES = 12 * 1024 * 1024


class WeatherHandler(BaseHTTPRequestHandler):
    server_version = "WeatherAI/3.0"
    serial_receiver: SerialWeatherReceiver

    def _is_authorized(self) -> bool:
        """未配置令牌时保持开放（本地原型）；配置后校验 Bearer Token。"""
        if not AUTH_TOKEN:
            return True
        provided = self.headers.get("Authorization", "")
        return hmac.compare_digest(provided, f"Bearer {AUTH_TOKEN}")

    def _reject_unauthorized(self) -> None:
        self.send_json(
            {"error": "未授权：请在请求头提供 Authorization: Bearer <WEATHER_API_TOKEN>"},
            status=HTTPStatus.UNAUTHORIZED,
        )

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path.startswith("/api/") and not self._is_authorized():
            self._reject_unauthorized()
            return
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
        if parsed.path == "/api/history":
            query = parse_qs(parsed.query)
            try:
                limit = int(query.get("limit", ["50"])[0])
            except (TypeError, ValueError):
                limit = 50
            self.send_json({"items": list_reports(limit)})
            return
        self.serve_static(parsed.path)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path.startswith("/api/") and not self._is_authorized():
            self._reject_unauthorized()
            return
        payload = self.read_json_body()
        if payload is None and parsed.path != "/api/serial/disconnect":
            self.send_error(HTTPStatus.BAD_REQUEST, "Invalid JSON payload or body too large")
            return

        if parsed.path == "/api/analyze":
            analysis = analyze_weather(payload or {}, source="manual")
            save_report(analysis)
            self.send_json(analysis)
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
            save_report(analysis)
            self.send_json({"ok": True, "vision": vision_result, "analysis": analysis})
            return

        if parsed.path == "/api/serial/connect":
            body = payload or {}
            port = str(body.get("port", "")).strip()
            try:
                baudrate = int(body.get("baudrate", 9600))
            except (TypeError, ValueError):
                self.send_json({"error": "baudrate 必须是整数"}, status=HTTPStatus.BAD_REQUEST)
                return
            if not 300 <= baudrate <= 4_000_000:
                self.send_json({"error": "baudrate 超出合理范围（300-4000000）"}, status=HTTPStatus.BAD_REQUEST)
                return
            self.send_json(self.serial_receiver.connect(port, baudrate))
            return

        if parsed.path == "/api/serial/disconnect":
            self.send_json(self.serial_receiver.disconnect())
            return

        if parsed.path == "/api/serial/mock":
            body = payload or {}
            self.serial_receiver.ingest_payload(body)
            analysis = self.serial_receiver.latest_analysis()
            if analysis:
                save_report(analysis)
            self.send_json({"ok": True, "message": "已写入一条模拟串口数据。", "analysis": analysis})
            return

        self.send_error(HTTPStatus.NOT_FOUND, "Unknown API endpoint")

    def read_json_body(self) -> dict[str, Any] | None:
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except (TypeError, ValueError):
            return None
        limit = (
            MAX_VISION_BODY_BYTES
            if self.path.startswith("/api/vision/analyze")
            else MAX_BODY_BYTES
        )
        if length < 0 or length > limit:
            return None
        try:
            raw_body = self.rfile.read(length) if length > 0 else b"{}"
            payload = json.loads(raw_body.decode("utf-8"))
            return payload if isinstance(payload, dict) else {}
        except (ValueError, json.JSONDecodeError, UnicodeDecodeError):
            return None

    def serve_static(self, request_path: str) -> None:
        relative = "index.html" if request_path in {"", "/"} else request_path.lstrip("/")
        file_path = (STATIC_DIR / relative).resolve()
        if not file_path.is_relative_to(STATIC_DIR.resolve()) or not file_path.exists():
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
    init_db()
    server = ThreadingHTTPServer((HOST, PORT), build_handler(serial_receiver))
    print(f"Weather AI server running at http://{HOST}:{PORT}")
    if AUTH_TOKEN:
        print("[security] API 鉴权已启用（WEATHER_API_TOKEN）。")
    else:
        print("[security] 警告：未设置 WEATHER_API_TOKEN，所有 API 处于开放访问状态，仅限本机调试。")
    print(f"[storage] 历史记录数据库：{DB_PATH}")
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

