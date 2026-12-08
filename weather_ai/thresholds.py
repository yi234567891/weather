"""预警阈值配置加载：JSON 覆盖层 + 内置默认兜底 + 文件变更热生效。

thresholds.json 是用户可编辑的配置文件；文件缺失或格式非法时回退到
内置默认值，保证服务始终可用。按文件 mtime 缓存，改配置无需重启。
"""

from __future__ import annotations

import copy
import json
import sys
import threading
from typing import Any

from weather_ai.config import THRESHOLDS_PATH

# 内置默认值，与 thresholds.json 保持一致；仅作为文件不可用时的兜底。
DEFAULT_THRESHOLDS: dict[str, Any] = {
    "heatwave": {
        "type": "threshold", "field": "temperature", "direction": "gte",
        "levels": [
            {"threshold": 38, "title": "高温红色预警", "level": "红色", "score": 96, "detail": "体感温度极高，建议减少外出并启动防暑应急。"},
            {"threshold": 35, "title": "高温橙色预警", "level": "橙色", "score": 84, "detail": "中午到傍晚热风险较高，建议避开长时间户外作业。"},
            {"threshold": 32, "title": "高温黄色提示", "level": "黄色", "score": 68, "detail": "午后热负荷明显上升，建议补水与错峰出行。"},
        ],
    },
    "coldwave": {
        "type": "threshold", "field": "temperature", "direction": "lte",
        "levels": [
            {"threshold": -12, "title": "寒潮红色预警", "level": "红色", "score": 94, "detail": "低温持续并可能伴随结冰，需加强供暖与交通防滑。"},
            {"threshold": -4, "title": "寒潮蓝色预警", "level": "蓝色", "score": 62, "detail": "显著降温，请关注老人儿童与设施保温。"},
        ],
    },
    "rainstorm": {
        "type": "threshold", "field": "rainfall", "direction": "gte",
        "levels": [
            {"threshold": 80, "title": "暴雨红色预警", "level": "红色", "score": 98, "detail": "短时强降水突出，需重点防范积涝和次生灾害。"},
            {"threshold": 50, "title": "暴雨橙色预警", "level": "橙色", "score": 88, "detail": "降雨强度较大，低洼区域与通勤时段风险升高。"},
            {"threshold": 20, "title": "强降雨黄色预警", "level": "黄色", "score": 72, "detail": "局部道路湿滑，建议携带雨具并关注排水点位。"},
        ],
    },
    "gale": {
        "type": "threshold", "field": "wind_speed", "direction": "gte",
        "levels": [
            {"threshold": 20, "title": "大风红色预警", "level": "红色", "score": 92, "detail": "阵风极强，请固定高空悬挂物并减少高处作业。"},
            {"threshold": 13, "title": "大风橙色预警", "level": "橙色", "score": 80, "detail": "户外设施和临建需加固，出行注意横风影响。"},
            {"threshold": 9, "title": "大风蓝色提示", "level": "蓝色", "score": 56, "detail": "体感偏冷，骑行和桥面通行需注意风力变化。"},
        ],
    },
    "air": {
        "type": "threshold", "field": "aqi", "direction": "gte",
        "levels": [
            {"threshold": 200, "title": "空气污染橙色预警", "level": "橙色", "score": 82, "detail": "空气质量较差，敏感人群应减少室外活动。"},
            {"threshold": 150, "title": "空气污染黄色提示", "level": "黄色", "score": 66, "detail": "扩散条件一般，建议佩戴口罩并关闭部分外循环。"},
        ],
    },
    "thunderstorm": {
        "type": "compound",
        "any": [
            {"all": [{"field": "lightning_risk", "op": ">=", "value": 70}]},
            {"all": [
                {"field": "rainfall", "op": ">=", "value": 30},
                {"field": "humidity", "op": ">=", "value": 80},
                {"field": "wind_speed", "op": ">=", "value": 10},
            ]},
        ],
        "result": {"title": "雷暴大风预警", "level": "橙色", "score": 90, "detail": "强对流触发概率高，建议暂停户外集会和涉水活动。"},
    },
    "fog": {
        "type": "compound",
        "any": [{"all": [
            {"field": "visibility", "op": "<=", "value": 1000},
            {"field": "humidity", "op": ">=", "value": 90},
        ]}],
        "result": {"title": "大雾黄色预警", "level": "黄色", "score": 74, "detail": "能见度偏低，交通运输和机场运行需关注。"},
    },
}

_cache_lock = threading.Lock()
_cache: dict[str, Any] | None = None
_cache_key: tuple[int, int] | None = None
_warned_key: tuple[int, int] | None = None


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    """覆盖式深合并。

    字典递归合并；数组按索引合并——这样用户只想改某个级别的
    ``threshold`` 时，只写 ``{"levels": [{"threshold": 30}]}`` 即可，
    同级的 title/level/score/detail 以及未提及的级别都会保留。
    """
    for key, value in override.items():
        current = base.get(key)
        if isinstance(value, dict) and isinstance(current, dict):
            _deep_merge(current, value)
        elif isinstance(value, list) and isinstance(current, list):
            for index, item in enumerate(value):
                if index < len(current):
                    if isinstance(item, dict) and isinstance(current[index], dict):
                        _deep_merge(current[index], item)
                    else:
                        current[index] = item
                else:
                    current.append(item)
        else:
            base[key] = value
    return base


_VALID_OPS = {">=", "<=", ">", "<", "==", "!="}
_RESULT_KEYS = ("title", "level", "score", "detail")


def _validate(config: dict[str, Any]) -> None:
    """结构校验，任何非法项都触发回退到内置默认。"""
    required = _RESULT_KEYS
    for rule in config.values():
        if not isinstance(rule, dict):
            raise ValueError("rule must be an object")
        kind = rule.get("type")
        if kind == "threshold":
            if not isinstance(rule.get("field"), str):
                raise ValueError("threshold rule needs a field")
            if rule.get("direction") not in {"gte", "lte"}:
                raise ValueError("direction must be gte or lte")
            levels = rule.get("levels")
            if not isinstance(levels, list) or not levels:
                raise ValueError("levels must be a non-empty list")
            for level in levels:
                if not isinstance(level, dict):
                    raise ValueError("level must be an object")
                float(level["threshold"])
                if any(key not in level for key in required):
                    raise ValueError("level misses required keys")
        elif kind == "compound":
            groups = rule.get("any")
            if not isinstance(groups, list) or not groups:
                raise ValueError("compound rule needs any groups")
            for group in groups:
                if not isinstance(group, dict) or not isinstance(group.get("all"), list):
                    raise ValueError("each group needs an all list")
                for cond in group["all"]:
                    if not isinstance(cond, dict) or not isinstance(cond.get("field"), str):
                        raise ValueError("invalid condition")
                    if cond.get("op", ">=") not in _VALID_OPS:
                        raise ValueError(f"unsupported op: {cond.get('op')}")
                    float(cond["value"])
            result = rule.get("result")
            if not isinstance(result, dict) or any(key not in result for key in required):
                raise ValueError("compound rule needs a complete result")
        else:
            raise ValueError(f"unknown rule type: {kind}")


def load_thresholds() -> dict[str, Any]:
    """返回当前生效的阈值配置；文件变更时自动重载，异常时回退内置默认。"""
    global _cache, _cache_key, _warned_key
    with _cache_lock:
        try:
            stat = THRESHOLDS_PATH.stat()
            # mtime_ns + 文件大小共同作为缓存键，规避同秒连续修改的精度问题
            key = (stat.st_mtime_ns, stat.st_size)
        except OSError:
            return copy.deepcopy(DEFAULT_THRESHOLDS)
        if _cache is not None and _cache_key == key:
            return copy.deepcopy(_cache)
        try:
            override = json.loads(THRESHOLDS_PATH.read_text(encoding="utf-8"))
            if not isinstance(override, dict):
                raise ValueError("root must be an object")
            merged = _deep_merge(copy.deepcopy(DEFAULT_THRESHOLDS), override)
            _validate(merged)
        except (OSError, ValueError, TypeError, KeyError) as exc:
            # 只吞"配置文件本身有问题"的异常；NameError 等代码缺陷必须暴露出来。
            if _warned_key != key:
                print(f"[thresholds] 配置无效，已回退内置默认值：{exc}", file=sys.stderr)
                _warned_key = key
            return copy.deepcopy(DEFAULT_THRESHOLDS)
        _cache, _cache_key = merged, key
        _warned_key = None
        return copy.deepcopy(merged)
