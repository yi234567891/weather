from __future__ import annotations

import base64
import importlib.util
import io
import os
import sys
import tempfile
import threading
from pathlib import Path
from typing import Any

try:
    import numpy as np
    from PIL import Image
except ImportError:
    np = None
    Image = None

from weather_ai.analysis import normalize_payload
from weather_ai.config import MODEL_PATH, YOLOV5_DIR
from weather_ai.utils import clamp, now_string


VISION_AVAILABLE = Image is not None and np is not None
MODEL_CONFIDENCE_THRESHOLD = 0.5
WEATHER_LABELS = {
    "cloudy": "多云",
    "foggy": "雾天",
    "rainy": "雨天",
    "sunrise": "日出/霞光",
    "tornado": "龙卷风",
}
_model_lock = threading.Lock()
_model: Any = None
_model_device: Any = None
_model_names: dict[int, str] = {}
_model_error = ""


def decode_image_payload(image_data: str) -> bytes:
    if not image_data:
        raise ValueError("未提供图像数据。")

    payload = image_data
    if image_data.startswith("data:"):
        _, _, payload = image_data.partition(",")
    try:
        decoded = base64.b64decode(payload, validate=True)
    except Exception as exc:
        raise ValueError(f"图像解码失败：{exc}") from exc

    if len(decoded) > 8 * 1024 * 1024:
        raise ValueError("图像过大，请控制在 8MB 以内。")
    return decoded


def _load_classifier() -> Any:
    global _model, _model_device, _model_names, _model_error
    if _model is not None:
        return _model

    with _model_lock:
        if _model is not None:
            return _model
        if not MODEL_PATH.is_file():
            _model_error = f"找不到分类模型权重：{MODEL_PATH}"
            raise RuntimeError(_model_error)
        if not YOLOV5_DIR.is_dir() or not (YOLOV5_DIR / "models" / "experimental.py").is_file():
            _model_error = f"找不到 YOLOv5 源码目录：{YOLOV5_DIR}"
            raise RuntimeError(_model_error)
        if any(importlib.util.find_spec(package) is None for package in ("torch", "torchvision")):
            _model_error = "未安装 PyTorch 或 torchvision，请先安装 torch 和 torchvision。"
            raise RuntimeError(_model_error)
        if importlib.util.find_spec("cv2") is None or importlib.util.find_spec("ultralytics") is None:
            _model_error = "YOLOv5 推理依赖缺失，请安装 opencv-python 和 ultralytics。"
            raise RuntimeError(_model_error)

        try:
            yolo_root = str(YOLOV5_DIR.resolve())
            if yolo_root not in sys.path:
                sys.path.insert(0, yolo_root)
            os.environ.setdefault(
                "YOLO_CONFIG_DIR", str(Path(tempfile.gettempdir()) / "weather-ultralytics")
            )
            import torch
            from models.experimental import attempt_load

            _model_device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
            _model = attempt_load(str(MODEL_PATH), device=_model_device, fuse=False).eval()
            names = _model.names
            _model_names = (
                {int(index): str(name) for index, name in names.items()}
                if isinstance(names, dict)
                else {index: str(name) for index, name in enumerate(names)}
            )
            if not _model_names:
                raise RuntimeError("模型中没有类别名称。")
            _model_error = ""
            return _model
        except Exception as exc:
            _model = None
            _model_error = f"模型加载失败：{exc}"
            raise RuntimeError(_model_error) from exc


def vision_status() -> dict[str, Any]:
    if not VISION_AVAILABLE:
        return {"available": False, "model_available": False, "error": "缺少 Pillow 或 numpy。"}
    try:
        _load_classifier()
    except Exception as exc:
        return {
            "available": False,
            "model_available": False,
            "model_path": str(MODEL_PATH),
            "error": str(exc),
        }
    return {
        "available": True,
        "model_available": True,
        "model_path": str(MODEL_PATH),
        "device": str(_model_device),
        "classes": list(_model_names.values()),
        "error": "",
    }


def _classify_image(image: Any) -> dict[str, Any]:
    import torch

    model = _load_classifier()
    image_size = 224
    width, height = image.size
    side = min(width, height)
    left = (width - side) // 2
    top = (height - side) // 2
    image = image.crop((left, top, left + side, top + side)).resize(
        (image_size, image_size), Image.Resampling.BILINEAR
    )
    pixels = np.asarray(image, dtype=np.float32) / 255.0
    tensor = torch.from_numpy(pixels.transpose(2, 0, 1).copy())
    mean = torch.tensor((0.485, 0.456, 0.406), dtype=tensor.dtype).view(3, 1, 1)
    std = torch.tensor((0.229, 0.224, 0.225), dtype=tensor.dtype).view(3, 1, 1)
    tensor = ((tensor - mean) / std).unsqueeze(0).to(_model_device)

    with torch.inference_mode():
        logits = model(tensor)
        probabilities = torch.softmax(logits, dim=1)[0].detach().cpu().tolist()

    scores = {
        _model_names.get(index, f"class_{index}"): round(float(score), 6)
        for index, score in enumerate(probabilities)
    }
    class_index = max(range(len(probabilities)), key=probabilities.__getitem__)
    raw_condition = _model_names.get(class_index, f"class_{class_index}")
    confidence = float(probabilities[class_index])
    resolved = confidence >= MODEL_CONFIDENCE_THRESHOLD
    condition = WEATHER_LABELS.get(raw_condition, raw_condition) if resolved else "无法确定"
    summary = (
        f"分类模型识别为{condition}，最高类别概率为 {confidence:.1%}。"
        if resolved
        else f"模型最高类别为{WEATHER_LABELS.get(raw_condition, raw_condition)}，但概率仅为 {confidence:.1%}，低于判定阈值。"
    )
    return {
        "condition": condition,
        "raw_condition": raw_condition,
        "confidence": round(confidence * 100, 1),
        "summary": summary,
        "classifier": "YOLOv5s-cls",
        "probabilities": scores,
        "resolved": resolved,
    }


def analyze_vision_image(image_bytes: bytes) -> dict[str, Any]:
    if not VISION_AVAILABLE:
        raise RuntimeError("当前环境缺少图像识别依赖。")

    image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    classification = _classify_image(image)
    image.thumbnail((320, 320))
    array = np.asarray(image).astype(np.float32)
    red = array[..., 0]
    green = array[..., 1]
    blue = array[..., 2]
    brightness = 0.299 * red + 0.587 * green + 0.114 * blue
    channel_max = array.max(axis=2)
    channel_min = array.min(axis=2)
    spread = channel_max - channel_min
    saturation = np.zeros_like(channel_max)
    np.divide(spread, channel_max, out=saturation, where=channel_max > 0)
    saturation *= 100

    blue_ratio = float(np.mean((blue > green + 8) & (blue > red + 12) & (brightness > 90)))
    gray_ratio = float(np.mean(spread < 22))
    bright_cloud_ratio = float(np.mean((spread < 18) & (brightness > 150)))
    dark_ratio = float(np.mean(brightness < 85))
    haze_ratio = float(np.mean((spread < 20) & (brightness > 115) & (brightness < 190) & (saturation < 18)))
    warm_ratio = float(np.mean((red > blue + 16) & (red > green + 8) & (brightness > 110)))
    contrast = float(np.std(brightness))

    cloud_cover = round(
        clamp((bright_cloud_ratio * 0.72 + gray_ratio * 0.48 + dark_ratio * 0.55 - blue_ratio * 0.35 + 0.18) * 100, 5, 100)
    )
    visibility = round(clamp(12000 - haze_ratio * 7000 - gray_ratio * 1800 - dark_ratio * 2200, 600, 12000))
    aqi_estimate = round(clamp(35 + haze_ratio * 145 + gray_ratio * 20, 20, 230))
    rainfall_estimate = round(clamp(dark_ratio * 70 + gray_ratio * 18 + max(0, 32 - contrast) * 0.4 - blue_ratio * 8, 0, 95), 1)
    lightning_risk = round(clamp(dark_ratio * 90 + gray_ratio * 30 + max(contrast - 28, 0) * 1.6, 0, 100))

    return {
        **classification,
        "indicators": {
            "blue_sky_ratio": round(blue_ratio * 100, 1),
            "gray_cloud_ratio": round(gray_ratio * 100, 1),
            "bright_cloud_ratio": round(bright_cloud_ratio * 100, 1),
            "dark_region_ratio": round(dark_ratio * 100, 1),
            "haze_ratio": round(haze_ratio * 100, 1),
            "contrast": round(contrast, 1),
        },
        "suggested_metrics": {
            "cloud_cover": cloud_cover,
            "visibility": visibility,
            "aqi": aqi_estimate,
            "rainfall": rainfall_estimate,
            "lightning_risk": lightning_risk,
        },
    }


def fuse_vision_metrics(base_payload: dict[str, Any], vision_result: dict[str, Any]) -> dict[str, Any]:
    metrics = normalize_payload(base_payload)
    suggested = vision_result["suggested_metrics"]
    metrics["cloud_cover"] = round((metrics["cloud_cover"] * 0.45 + suggested["cloud_cover"] * 0.55), 1)
    metrics["visibility"] = round(min(metrics["visibility"], suggested["visibility"]))
    metrics["aqi"] = round(max(metrics["aqi"], suggested["aqi"]))
    metrics["rainfall"] = round(max(metrics["rainfall"], suggested["rainfall"]), 1)
    metrics["lightning_risk"] = round(max(metrics["lightning_risk"], suggested["lightning_risk"]))
    metrics["timestamp"] = now_string()
    return metrics

