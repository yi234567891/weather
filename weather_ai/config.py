"""项目配置。

所有路径默认相对本仓库根目录解析，均可通过环境变量覆盖，
因此把仓库 clone 到任意目录后都能直接运行。
"""

import os
from pathlib import Path


# 服务监听地址（便于容器或局域网部署时覆盖）
HOST = os.environ.get("WEATHER_HOST") or "127.0.0.1"
PORT = int(os.environ.get("WEATHER_PORT") or "8000")

# API 鉴权令牌：设置后所有 /api/* 请求需带 Authorization: Bearer <token>。
# 留空则保持本地原型的开放访问（启动时会打印安全警告）。
AUTH_TOKEN = (os.environ.get("WEATHER_API_TOKEN") or "").strip()

# 仓库根目录：weather_ai/config.py 的上两级
BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "static"


def _resolve_path(env_name: str, default: Path) -> Path:
    """读取环境变量中的路径，未设置时回退到仓库内的默认位置。"""
    return Path(os.environ.get(env_name) or default).expanduser().resolve()


# 分类权重随仓库提供，clone 后即可使用
MODEL_PATH = _resolve_path("WEATHER_MODEL_PATH", BASE_DIR / "weather_ai" / "best.pt")

# YOLOv5 源码目录（提供 models.experimental.attempt_load）。
# 该第三方源码不包含在本仓库内，默认约定放在 <仓库根目录>/yolov5/；
# 也可用 WEATHER_YOLOV5_DIR 指向机器上任意位置。
YOLOV5_DIR = _resolve_path("WEATHER_YOLOV5_DIR", BASE_DIR / "yolov5")

# 历史数据存储位置（SQLite，标准库实现，无需额外依赖）
DB_PATH = _resolve_path("WEATHER_DB_PATH", BASE_DIR / "data" / "weather.db")

# 预警阈值配置（JSON，修改后无需重启即可生效）
THRESHOLDS_PATH = _resolve_path(
    "WEATHER_THRESHOLDS_FILE", BASE_DIR / "weather_ai" / "thresholds.json"
)
