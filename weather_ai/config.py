import os
from pathlib import Path


HOST = "127.0.0.1"
PORT = 8000
BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "static"
MODEL_PATH = Path(os.environ.get("WEATHER_MODEL_PATH", r"C:\Users\chen\Desktop\weather\weather_ai\best.pt"))
YOLOV5_DIR = Path(
    os.environ.get("WEATHER_YOLOV5_DIR", r"C:\Users\chen\Desktop\yolov5\yolov5-master")
)

