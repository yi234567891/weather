from __future__ import annotations

import operator
from typing import Any

from weather_ai.models import Alert
from weather_ai.thresholds import load_thresholds
from weather_ai.utils import clamp, now_string

# 自由文本字段长度上限，避免超长输入撑大叙述文案与数据库记录
MAX_TEXT_LENGTH = 40


# 复合规则支持的关系运算符白名单
_COMPARATORS = {
    ">=": operator.ge,
    "<=": operator.le,
    ">": operator.gt,
    "<": operator.lt,
    "==": operator.eq,
    "!=": operator.ne,
}


def _match_compound(metrics: dict[str, Any], rule: dict[str, Any]) -> bool:
    """任一条件组（组内全部满足）即触发该复合规则。"""
    for group in rule.get("any", []):
        matched = True
        for cond in group.get("all", []):
            compare = _COMPARATORS.get(cond.get("op", ">="))
            if compare is None:
                matched = False
                break
            try:
                actual = float(metrics.get(cond["field"], 0))
                expected = float(cond["value"])
            except (TypeError, ValueError, KeyError):
                matched = False
                break
            if not compare(actual, expected):
                matched = False
                break
        if matched:
            return True
    return False


def _match_threshold(metrics: dict[str, Any], rule: dict[str, Any]) -> dict[str, Any] | None:
    """按 levels 顺序（高等级优先）命中第一个满足的级别。"""
    field = rule.get("field")
    try:
        actual = float(metrics.get(field, 0))
    except (TypeError, ValueError):
        return None
    direction = rule.get("direction")
    for level in rule.get("levels", []):
        try:
            boundary = float(level["threshold"])
        except (KeyError, TypeError, ValueError):
            continue
        hit = actual >= boundary if direction == "gte" else actual <= boundary
        if hit:
            return level
    return None


def build_alerts(metrics: dict[str, Any]) -> list[Alert]:
    """按 thresholds.json 配置生成预警；配置损坏时回退内置默认值。"""
    config = load_thresholds()
    alerts: list[Alert] = []
    for code, rule in config.items():
        if not isinstance(rule, dict):
            continue
        kind = rule.get("type")
        matched: dict[str, Any] | None = None
        if kind == "threshold":
            matched = _match_threshold(metrics, rule)
        elif kind == "compound" and _match_compound(metrics, rule):
            matched = rule.get("result")
        if not isinstance(matched, dict):
            continue
        try:
            alerts.append(
                Alert(
                    code,
                    matched["title"],
                    matched["level"],
                    matched["score"],
                    matched["detail"],
                )
            )
        except (KeyError, TypeError):
            continue
    return alerts


def risk_tag(level: str) -> str:
    return {
        "红色": "critical",
        "橙色": "high",
        "黄色": "medium",
        "蓝色": "low",
    }.get(level, "none")


def normalize_payload(payload: dict[str, Any]) -> dict[str, Any]:
    defaults = {
        "city": payload.get("city", "自定义站点"),
        "device_id": payload.get("device_id", "manual-input"),
        "temperature": 26,
        "humidity": 60,
        "wind_speed": 4,
        "rainfall": 0,
        "pressure": 1012,
        "visibility": 10000,
        "aqi": 45,
        "lightning_risk": 10,
        "cloud_cover": 30,
        "timestamp": payload.get("timestamp", now_string()),
    }
    result = defaults.copy()
    result.update(payload)
    numeric_fields = [
        "temperature",
        "humidity",
        "wind_speed",
        "rainfall",
        "pressure",
        "visibility",
        "aqi",
        "lightning_risk",
        "cloud_cover",
    ]
    for field in numeric_fields:
        try:
            result[field] = float(result[field])
        except (TypeError, ValueError):
            result[field] = float(defaults[field])
    result["humidity"] = clamp(result["humidity"], 0, 100)
    result["cloud_cover"] = clamp(result["cloud_cover"], 0, 100)
    result["lightning_risk"] = clamp(result["lightning_risk"], 0, 100)
    result["visibility"] = max(100, result["visibility"])
    result["city"] = (str(result["city"]).strip() or "未命名站点")[:MAX_TEXT_LENGTH]
    result["device_id"] = (str(result["device_id"]).strip() or "unknown-device")[:MAX_TEXT_LENGTH]
    result["timestamp"] = str(result["timestamp"]).strip()[:MAX_TEXT_LENGTH] or now_string()
    return result


def infer_primary_condition(metrics: dict[str, Any], alerts: list[Alert]) -> str:
    if any(alert.code == "thunderstorm" for alert in alerts):
        return "强对流天气"
    if any(alert.code == "rainstorm" for alert in alerts):
        return "暴雨过程"
    if any(alert.code == "heatwave" for alert in alerts):
        return "高温热浪"
    if any(alert.code == "coldwave" for alert in alerts):
        return "寒潮降温"
    if metrics["visibility"] < 1500 and metrics["humidity"] > 90:
        return "低能见度雾天"
    if metrics["aqi"] > 150:
        return "污染扩散不佳"
    if metrics["cloud_cover"] > 70 and metrics["rainfall"] > 0:
        return "阴雨天气"
    if metrics["cloud_cover"] < 35 and metrics["humidity"] < 55:
        return "晴朗干爽"
    return "多云平稳"


def build_timeline(metrics: dict[str, Any], alerts: list[Alert]) -> list[dict[str, Any]]:
    impact = max([alert.score for alert in alerts], default=35)
    base_temp = metrics["temperature"]
    base_rain = metrics["rainfall"]
    return [
        {
            "label": "0-2小时",
            "summary": "风险已进入监测窗口",
            "temperature": round(base_temp, 1),
            "rainfall": round(base_rain, 1),
            "risk": impact,
        },
        {
            "label": "2-6小时",
            "summary": "局地波动增强，建议提高巡检频率",
            "temperature": round(base_temp + (1.5 if base_temp < 30 else -0.5), 1),
            "rainfall": round(base_rain * 1.15, 1),
            "risk": min(100, impact + 6),
        },
        {
            "label": "6-12小时",
            "summary": "预警进入处置期，重点关注高风险场景",
            "temperature": round(base_temp - 1.2, 1),
            "rainfall": round(base_rain * 0.85, 1),
            "risk": max(25, impact - 8),
        },
    ]


def build_recommendations(metrics: dict[str, Any], alerts: list[Alert]) -> list[str]:
    recs = [
        "保持 30 分钟一次的数据刷新节奏，持续观察风险分值变化。",
        "对学校、工地、交通站点等人员密集区域执行分级巡检。",
        "将报警信息同步到值班群，避免现场感知和平台数据脱节。",
    ]
    codes = {alert.code for alert in alerts}
    if "heatwave" in codes:
        recs.append("高温时段建议启用错峰作业，并补充饮水、遮阳和休息点。")
    if "rainstorm" in codes or "thunderstorm" in codes:
        recs.append("提前排查低洼积水点、地下空间和短时强降雨引发的断电风险。")
    if "gale" in codes:
        recs.append("广告牌、脚手架、塔吊和临时棚架需要完成加固复核。")
    if "air" in codes:
        recs.append("空气污染升高时，建议减少户外运动并加强室内空气净化。")
    if "fog" in codes:
        recs.append("低能见度路段建议联动交警和交通广播发布慢行提醒。")
    return recs[:5]


def analyze_weather(payload: dict[str, Any], source: str = "manual") -> dict[str, Any]:
    metrics = normalize_payload(payload)
    alerts = build_alerts(metrics)
    alerts_sorted = sorted(alerts, key=lambda item: item.score, reverse=True)
    primary_condition = infer_primary_condition(metrics, alerts_sorted)
    risk_score = min(100, max([alert.score for alert in alerts_sorted], default=32))
    comfort_index = max(
        10,
        min(
            100,
            round(
                88
                - abs(metrics["temperature"] - 24) * 2
                - max(0, metrics["humidity"] - 70) * 0.4
                - metrics["wind_speed"] * 0.8
                - metrics["rainfall"] * 0.3
                - max(0, metrics["aqi"] - 80) * 0.15
            ),
        ),
    )
    confidence = min(
        99,
        round(
            62
            + len(alerts_sorted) * 7
            + metrics["cloud_cover"] * 0.08
            + metrics["lightning_risk"] * 0.08
        ),
    )
    risk_level = "平稳"
    if risk_score >= 90:
        risk_level = "严重"
    elif risk_score >= 75:
        risk_level = "较高"
    elif risk_score >= 55:
        risk_level = "关注"

    narrative = (
        f"{metrics['city']}当前以“{primary_condition}”为主，系统综合温度、降水、风速、湿度和空气质量后，"
        f"判断整体风险为“{risk_level}”，风险分 {risk_score}，识别置信度 {confidence}%。"
    )
    if alerts_sorted:
        narrative += f" 首要关注项是{alerts_sorted[0].title}。"
    else:
        narrative += " 当前没有触发强预警，可保持常规监测。"

    return {
        "city": metrics["city"],
        "source": source,
        "metrics": metrics,
        "summary": {
            "primary_condition": primary_condition,
            "risk_score": risk_score,
            "risk_level": risk_level,
            "comfort_index": comfort_index,
            "confidence": confidence,
            "narrative": narrative,
        },
        "alerts": [
            {
                "code": alert.code,
                "title": alert.title,
                "level": alert.level,
                "severity": risk_tag(alert.level),
                "score": alert.score,
                "detail": alert.detail,
            }
            for alert in alerts_sorted
        ],
        "timeline": build_timeline(metrics, alerts_sorted),
        "recommendations": build_recommendations(metrics, alerts_sorted),
    }

