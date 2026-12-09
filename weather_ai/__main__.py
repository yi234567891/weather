"""命令行入口：python -m weather_ai（等价于 python app.py）。"""

from __future__ import annotations

from weather_ai.serial_service import SerialWeatherReceiver
from weather_ai.server import run_server


def main() -> None:
    """启动 HTTP 服务，阻塞直到进程被中断。"""
    run_server(SerialWeatherReceiver())


if __name__ == "__main__":
    main()
