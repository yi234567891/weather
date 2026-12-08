from __future__ import annotations

import json
import threading
import time
from typing import Any

try:
    import serial  # type: ignore
except ImportError:
    serial = None

from weather_ai.analysis import analyze_weather, normalize_payload
from weather_ai.utils import now_string


class SerialWeatherReceiver:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._serial: Any = None
        self._thread: threading.Thread | None = None
        self._stop_event = threading.Event()
        self.connected = False
        self.available = serial is not None
        self.port = ""
        self.baudrate = 9600
        self.last_error = ""
        self.last_raw_line = ""
        self.last_received_at = ""
        self.latest_payload: dict[str, Any] | None = None

    def connect(self, port: str, baudrate: int) -> dict[str, Any]:
        if serial is None:
            self.last_error = "未安装 pyserial，请先执行 pip install pyserial。"
            return self.status()

        port = port.strip()
        if not port:
            self.last_error = "串口号不能为空。"
            return self.status()

        if self.connected:
            self.disconnect()

        try:
            self._serial = serial.Serial(port=port, baudrate=baudrate, timeout=1)
        except Exception as exc:
            self.last_error = f"串口连接失败：{exc}"
            self.connected = False
            return self.status()

        self.port = port
        self.baudrate = baudrate
        self.connected = True
        self.last_error = ""
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._read_loop, daemon=True)
        self._thread.start()
        return self.status()

    def disconnect(self) -> dict[str, Any]:
        self._stop_event.set()
        self.connected = False
        if self._serial is not None:
            try:
                self._serial.close()
            except Exception:
                pass
        self._serial = None
        self.port = ""
        return self.status()

    def ingest_payload(self, payload: dict[str, Any]) -> None:
        normalized = normalize_payload(payload)
        with self._lock:
            self.latest_payload = normalized
            self.last_received_at = now_string()

    def latest_analysis(self) -> dict[str, Any] | None:
        with self._lock:
            payload = dict(self.latest_payload) if self.latest_payload else None
        if payload is None:
            return None
        return analyze_weather(payload, source="serial")

    def status(self) -> dict[str, Any]:
        with self._lock:
            latest_payload = dict(self.latest_payload) if self.latest_payload else None
        return {
            "available": self.available,
            "connected": self.connected,
            "port": self.port,
            "baudrate": self.baudrate,
            "last_error": self.last_error,
            "last_raw_line": self.last_raw_line,
            "last_received_at": self.last_received_at,
            "has_data": latest_payload is not None,
            "latest_payload": latest_payload,
            "format_hint": {
                "json": {
                    "device_id": "station-001",
                    "city": "校园站点",
                    "temperature": 29.6,
                    "humidity": 83,
                    "wind_speed": 7.2,
                    "rainfall": 12,
                    "pressure": 1006,
                    "visibility": 4800,
                    "aqi": 58,
                    "lightning_risk": 45,
                    "cloud_cover": 76,
                    "timestamp": "2026-05-25 20:30:00",
                },
                "kv": "device_id=station-001,city=校园站点,temperature=29.6,humidity=83,wind_speed=7.2,rainfall=12,pressure=1006,visibility=4800,aqi=58,lightning_risk=45,cloud_cover=76",
            },
        }

    def _read_loop(self) -> None:
        while not self._stop_event.is_set():
            try:
                if self._serial is None:
                    break
                raw_line = self._serial.readline()
                if not raw_line:
                    continue
                line = raw_line.decode("utf-8", errors="ignore").strip()
                if not line:
                    continue
                self.last_raw_line = line
                payload = self._parse_line(line)
                if payload:
                    self.ingest_payload(payload)
                    self.last_error = ""
            except Exception as exc:
                self.last_error = f"串口读取异常：{exc}"
                time.sleep(1)

    def _parse_line(self, line: str) -> dict[str, Any] | None:
        try:
            payload = json.loads(line)
            if isinstance(payload, dict):
                return payload
        except json.JSONDecodeError:
            pass

        if "=" not in line:
            return None

        payload: dict[str, Any] = {}
        for chunk in line.replace(";", ",").split(","):
            part = chunk.strip()
            if not part or "=" not in part:
                continue
            key, value = part.split("=", 1)
            payload[key.strip()] = value.strip()
        return payload or None

