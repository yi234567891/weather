from weather_ai.serial_service import SerialWeatherReceiver
from weather_ai.server import run_server


def run() -> None:
    run_server(SerialWeatherReceiver())


if __name__ == "__main__":
    run()
