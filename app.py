"""兼容入口：`python app.py`，等价于 `python -m weather_ai`。"""

from weather_ai.__main__ import main


def run() -> None:
    main()


if __name__ == "__main__":
    run()
