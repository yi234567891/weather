"""weather_ai 核心逻辑单元测试（仅依赖标准库 + unittest）。

运行：在项目根目录执行  python -m unittest discover -s tests -v
"""
from __future__ import annotations

import copy
import json
import os
import random
import tempfile
import unittest
from pathlib import Path

import weather_ai.storage as storage
import weather_ai.thresholds as thresholds
from weather_ai.analysis import (
    MAX_TEXT_LENGTH,
    analyze_weather,
    build_alerts,
    normalize_payload,
)
from weather_ai.models import Alert


def _alert_sig(alerts: list[Alert]) -> list[tuple[str, str, str, int]]:
    return sorted((a.code, a.title, a.level, a.score) for a in alerts)


def _reference_alerts(m: dict) -> list[Alert]:
    """改造前的硬编码规则，用于差分回归（逐行复刻原 build_alerts）。"""
    a: list[Alert] = []
    t, h, w, r, v, q, l = (
        m[k]
        for k in (
            "temperature",
            "humidity",
            "wind_speed",
            "rainfall",
            "visibility",
            "aqi",
            "lightning_risk",
        )
    )
    if t >= 38:
        a.append(Alert("heatwave", "高温红色预警", "红色", 96, "x"))
    elif t >= 35:
        a.append(Alert("heatwave", "高温橙色预警", "橙色", 84, "x"))
    elif t >= 32:
        a.append(Alert("heatwave", "高温黄色提示", "黄色", 68, "x"))
    if t <= -12:
        a.append(Alert("coldwave", "寒潮红色预警", "红色", 94, "x"))
    elif t <= -4:
        a.append(Alert("coldwave", "寒潮蓝色预警", "蓝色", 62, "x"))
    if r >= 80:
        a.append(Alert("rainstorm", "暴雨红色预警", "红色", 98, "x"))
    elif r >= 50:
        a.append(Alert("rainstorm", "暴雨橙色预警", "橙色", 88, "x"))
    elif r >= 20:
        a.append(Alert("rainstorm", "强降雨黄色预警", "黄色", 72, "x"))
    if w >= 20:
        a.append(Alert("gale", "大风红色预警", "红色", 92, "x"))
    elif w >= 13:
        a.append(Alert("gale", "大风橙色预警", "橙色", 80, "x"))
    elif w >= 9:
        a.append(Alert("gale", "大风蓝色提示", "蓝色", 56, "x"))
    if l >= 70 or (r >= 30 and h >= 80 and w >= 10):
        a.append(Alert("thunderstorm", "雷暴大风预警", "橙色", 90, "x"))
    if v <= 1000 and h >= 90:
        a.append(Alert("fog", "大雾黄色预警", "黄色", 74, "x"))
    if q >= 200:
        a.append(Alert("air", "空气污染橙色预警", "橙色", 82, "x"))
    elif q >= 150:
        a.append(Alert("air", "空气污染黄色提示", "黄色", 66, "x"))
    return a


class NormalizePayloadTests(unittest.TestCase):
    def test_defaults_are_complete(self):
        m = normalize_payload({})
        for key in (
            "city",
            "device_id",
            "temperature",
            "humidity",
            "wind_speed",
            "rainfall",
            "pressure",
            "visibility",
            "aqi",
            "lightning_risk",
            "cloud_cover",
            "timestamp",
        ):
            self.assertIn(key, m)
        self.assertEqual(m["temperature"], 26)

    def test_invalid_numeric_falls_back_to_default(self):
        m = normalize_payload({"temperature": "abc", "rainfall": None, "aqi": []})
        self.assertEqual(m["temperature"], 26)
        self.assertEqual(m["rainfall"], 0)
        self.assertEqual(m["aqi"], 45)

    def test_clamps(self):
        m = normalize_payload(
            {"humidity": 180, "cloud_cover": -20, "lightning_risk": 999, "visibility": 1}
        )
        self.assertEqual(m["humidity"], 100)
        self.assertEqual(m["cloud_cover"], 0)
        self.assertEqual(m["lightning_risk"], 100)
        self.assertEqual(m["visibility"], 100)

    def test_text_fields_are_truncated(self):
        m = normalize_payload(
            {"city": "甲" * 100, "device_id": "D" * 100, "timestamp": "T" * 100}
        )
        self.assertEqual(len(m["city"]), MAX_TEXT_LENGTH)
        self.assertEqual(len(m["device_id"]), MAX_TEXT_LENGTH)
        self.assertEqual(len(m["timestamp"]), MAX_TEXT_LENGTH)

    def test_blank_city_uses_placeholder(self):
        self.assertEqual(normalize_payload({"city": "   "})["city"], "未命名站点")


class BuildAlertsTests(unittest.TestCase):
    def test_no_alert_on_mild_weather(self):
        self.assertEqual(build_alerts(normalize_payload({})), [])

    def test_each_threshold_level_and_boundary(self):
        cases = [
            ({"temperature": 39}, "heatwave", "红色", 96),
            ({"temperature": 38}, "heatwave", "红色", 96),
            ({"temperature": 37.9}, "heatwave", "橙色", 84),
            ({"temperature": 35}, "heatwave", "橙色", 84),
            ({"temperature": 32}, "heatwave", "黄色", 68),
            ({"temperature": -12}, "coldwave", "红色", 94),
            ({"temperature": -4}, "coldwave", "蓝色", 62),
            ({"rainfall": 80}, "rainstorm", "红色", 98),
            ({"rainfall": 50}, "rainstorm", "橙色", 88),
            ({"rainfall": 20}, "rainstorm", "黄色", 72),
            ({"wind_speed": 20}, "gale", "红色", 92),
            ({"wind_speed": 13}, "gale", "橙色", 80),
            ({"wind_speed": 9}, "gale", "蓝色", 56),
            ({"aqi": 200}, "air", "橙色", 82),
            ({"aqi": 150}, "air", "黄色", 66),
        ]
        for payload, code, level, score in cases:
            with self.subTest(payload=payload):
                alerts = build_alerts(normalize_payload(payload))
                self.assertTrue(
                    any(a.code == code and a.level == level and a.score == score for a in alerts),
                    f"{payload} -> {alerts}",
                )

    def test_compound_rules_both_branches(self):
        direct = build_alerts(normalize_payload({"lightning_risk": 70}))
        self.assertTrue(any(a.code == "thunderstorm" for a in direct))
        combo = build_alerts(
            normalize_payload({"rainfall": 30, "humidity": 80, "wind_speed": 10, "lightning_risk": 0})
        )
        self.assertTrue(any(a.code == "thunderstorm" for a in combo))
        fog = build_alerts(normalize_payload({"visibility": 1000, "humidity": 90}))
        self.assertTrue(any(a.code == "fog" for a in fog))

    def test_multiple_alerts(self):
        alerts = build_alerts(
            normalize_payload({"temperature": 39, "rainfall": 85, "wind_speed": 25})
        )
        self.assertEqual({a.code for a in alerts}, {"heatwave", "rainstorm", "gale"})

    def test_config_driven_rules_match_legacy(self):
        """300 组随机样本：配置驱动结果必须与改造前完全一致。"""
        rng = random.Random(20261208)
        for _ in range(300):
            payload = {
                "temperature": rng.uniform(-25, 45),
                "humidity": rng.uniform(0, 100),
                "wind_speed": rng.uniform(0, 30),
                "rainfall": rng.uniform(0, 120),
                "visibility": rng.uniform(100, 12000),
                "aqi": rng.uniform(0, 300),
                "lightning_risk": rng.uniform(0, 100),
            }
            m = normalize_payload(payload)
            self.assertEqual(_alert_sig(build_alerts(m)), _alert_sig(_reference_alerts(m)))


class AnalyzeWeatherTests(unittest.TestCase):
    def test_output_structure(self):
        result = analyze_weather({"city": "上海"}, source="manual")
        self.assertEqual(
            set(result),
            {"city", "source", "metrics", "summary", "alerts", "timeline", "recommendations"},
        )
        self.assertEqual(
            set(result["summary"]),
            {
                "primary_condition",
                "risk_score",
                "risk_level",
                "comfort_index",
                "confidence",
                "narrative",
            },
        )
        self.assertEqual(result["source"], "manual")
        self.assertEqual(len(result["timeline"]), 3)
        self.assertLessEqual(len(result["recommendations"]), 5)

    def test_alerts_sorted_and_risk_score_matches_max(self):
        result = analyze_weather({"temperature": 39, "rainfall": 55, "wind_speed": 10})
        scores = [a["score"] for a in result["alerts"]]
        self.assertEqual(scores, sorted(scores, reverse=True))
        self.assertEqual(result["summary"]["risk_score"], max(scores))

    def test_risk_level_bands(self):
        cases = [({}, "平稳"), ({"temperature": 33}, "关注"),
                 ({"temperature": 36}, "较高"), ({"rainfall": 85}, "严重")]
        for payload, expected in cases:
            with self.subTest(payload=payload):
                self.assertEqual(
                    analyze_weather(payload)["summary"]["risk_level"], expected
                )

    def test_narrative_contains_city_and_condition(self):
        result = analyze_weather({"city": "测试站", "temperature": 39})
        narrative = result["summary"]["narrative"]
        self.assertIn("测试站", narrative)
        self.assertIn(result["summary"]["primary_condition"], narrative)
        self.assertIn("高温红色预警", narrative)

    def test_city_truncation_prevents_oversized_narrative(self):
        result = analyze_weather({"city": "X" * 500})
        self.assertEqual(len(result["city"]), MAX_TEXT_LENGTH)
        self.assertLess(len(result["summary"]["narrative"]), 400)


class ThresholdsTests(unittest.TestCase):
    def setUp(self):
        self.tmpdir = Path(tempfile.mkdtemp())
        self._orig = (
            thresholds.THRESHOLDS_PATH,
            thresholds._cache,
            thresholds._cache_key,
            thresholds._warned_key,
        )
        thresholds.THRESHOLDS_PATH = self.tmpdir / "thresholds.json"
        self._clock = 1_000_000_000

    def tearDown(self):
        (thresholds.THRESHOLDS_PATH, thresholds._cache,
         thresholds._cache_key, thresholds._warned_key) = self._orig

    def _write(self, obj=None, raw=None):
        self._clock += 1_000_000_000
        path = thresholds.THRESHOLDS_PATH
        path.write_text(raw if raw is not None else json.dumps(obj), encoding="utf-8")
        os.utime(path, ns=(self._clock, self._clock))
        thresholds._cache, thresholds._cache_key = None, None

    def test_missing_file_falls_back_to_defaults(self):
        config = thresholds.load_thresholds()
        self.assertEqual(len(config), 7)
        self.assertEqual(config["heatwave"]["levels"][0]["threshold"], 38)

    def test_partial_override_preserves_sibling_fields(self):
        self._write({"heatwave": {"levels": [{"threshold": 30}]}})
        config = thresholds.load_thresholds()
        level = config["heatwave"]["levels"][0]
        self.assertEqual(level["threshold"], 30)
        self.assertEqual(level["title"], "高温红色预警")
        self.assertEqual(level["score"], 96)
        self.assertEqual(len(config["heatwave"]["levels"]), 3)

    def test_hot_reload_and_build_alerts_follows_config(self):
        self._write({"heatwave": {"levels": [{"threshold": 20}]}})
        self.assertEqual(thresholds.load_thresholds()["heatwave"]["levels"][0]["threshold"], 20)
        # 25 度在默认配置下无高温预警，改阈值后应触发
        self.assertTrue(any(a.code == "heatwave" for a in build_alerts(normalize_payload({"temperature": 25}))))
        self._write({"heatwave": {"levels": [{"threshold": 38}]}})
        self.assertFalse(any(a.code == "heatwave" for a in build_alerts(normalize_payload({"temperature": 25}))))

    def test_broken_json_falls_back(self):
        self._write(raw="{broken")
        self.assertEqual(thresholds.load_thresholds()["heatwave"]["levels"][0]["threshold"], 38)

    def test_invalid_structure_falls_back(self):
        self._write({"heatwave": {"type": "unknown_kind"}})
        self.assertEqual(thresholds.load_thresholds()["heatwave"]["levels"][0]["threshold"], 38)

    def test_recovers_after_config_fixed(self):
        self._write(raw="{broken")
        thresholds.load_thresholds()
        self._write({"heatwave": {"levels": [{"threshold": 22}]}})
        self.assertEqual(thresholds.load_thresholds()["heatwave"]["levels"][0]["threshold"], 22)

    def test_cache_is_isolated_from_caller_mutation(self):
        self._write({"heatwave": {"levels": [{"threshold": 20}]}})
        first = thresholds.load_thresholds()
        first["heatwave"]["levels"][0]["threshold"] = 999
        self.assertEqual(thresholds.load_thresholds()["heatwave"]["levels"][0]["threshold"], 20)

    def test_validate_rejects_bad_rules(self):
        base = copy.deepcopy(thresholds.DEFAULT_THRESHOLDS)
        bad_configs = [
            {"x": {"type": "mystery"}},
            {"x": {"type": "threshold", "field": "t", "direction": "gte", "levels": []}},
            {"x": {"type": "threshold", "field": "t", "direction": "sideways",
                   "levels": [{"threshold": 1, "title": "a", "level": "红", "score": 1, "detail": "d"}]}},
            {"x": {"type": "compound", "any": [{"all": [{"field": "a", "op": "~=", "value": 1}]}],
                   "result": {"title": "a", "level": "红", "score": 1, "detail": "d"}}},
            {"x": {"type": "compound", "any": [{"all": [{"field": "a", "op": ">=", "value": 1}]}]}},
        ]
        for bad in bad_configs:
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    thresholds._validate(bad)
        thresholds._validate(base)  # 合法配置不抛异常


class StorageTests(unittest.TestCase):
    def setUp(self):
        self.tmpdir = Path(tempfile.mkdtemp())
        self._orig_db = storage.DB_PATH
        storage.DB_PATH = self.tmpdir / "test.db"
        storage.init_db()

    def tearDown(self):
        storage.DB_PATH = self._orig_db

    def test_init_db_is_idempotent(self):
        storage.init_db()
        storage.init_db()
        self.assertTrue(storage.DB_PATH.exists())

    def test_save_and_list(self):
        analysis = analyze_weather({"city": "落库测试", "temperature": 39}, source="manual")
        self.assertTrue(storage.save_report(analysis))
        items = storage.list_reports(10)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["city"], "落库测试")
        self.assertEqual(items[0]["source"], "manual")
        self.assertEqual(items[0]["risk_score"], analysis["summary"]["risk_score"])
        self.assertEqual(len(items[0]["alerts"]), len(analysis["alerts"]))

    def test_list_is_descending_and_limit_clamped(self):
        for i in range(3):
            storage.save_report(analyze_weather({"city": f"站{i}"}, source="manual"))
        items = storage.list_reports(2)
        self.assertEqual(len(items), 2)
        self.assertGreater(items[0]["id"], items[1]["id"])
        self.assertEqual(len(storage.list_reports(0)), 1)
        self.assertLessEqual(len(storage.list_reports(9999)), 200)

    def test_save_failure_does_not_raise(self):
        self.assertFalse(storage.save_report({"summary": {"risk_score": "not-an-int"}}))


if __name__ == "__main__":
    unittest.main(verbosity=2)
