"""历史研判记录存储：基于 sqlite3 标准库，无需额外依赖。

每次操作使用独立连接，避免多线程共享连接带来的线程安全问题。
写库失败只记录告警，不影响实时分析主流程。
"""

from __future__ import annotations

import json
import sqlite3
import sys
from datetime import datetime
from typing import Any

from weather_ai.config import DB_PATH

_SCHEMA = """
CREATE TABLE IF NOT EXISTS reports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    source TEXT NOT NULL,
    city TEXT NOT NULL,
    device_id TEXT NOT NULL,
    risk_score INTEGER NOT NULL,
    risk_level TEXT NOT NULL,
    primary_condition TEXT NOT NULL,
    alerts_json TEXT NOT NULL,
    metrics_json TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_reports_created_at ON reports(created_at DESC);
"""


def _connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH), timeout=10)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    """启动时建表，可重复调用。"""
    conn = _connect()
    try:
        conn.executescript(_SCHEMA)
        conn.commit()
    finally:
        conn.close()


def save_report(analysis: dict[str, Any]) -> bool:
    """落库一条研判结果；失败返回 False 而不向上抛异常。"""
    try:
        metrics = analysis.get("metrics", {})
        summary = analysis.get("summary", {})
        conn = _connect()
        try:
            conn.execute(
                "INSERT INTO reports "
                "(created_at, source, city, device_id, risk_score, risk_level, "
                "primary_condition, alerts_json, metrics_json) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    str(analysis.get("source", "unknown")),
                    str(metrics.get("city", "")),
                    str(metrics.get("device_id", "")),
                    int(summary.get("risk_score", 0)),
                    str(summary.get("risk_level", "")),
                    str(summary.get("primary_condition", "")),
                    json.dumps(analysis.get("alerts", []), ensure_ascii=False),
                    json.dumps(metrics, ensure_ascii=False),
                ),
            )
            conn.commit()
        finally:
            conn.close()
        return True
    except Exception as exc:  # noqa: BLE001 - 存储失败不应阻断分析请求
        print(f"[storage] 写库失败：{exc}", file=sys.stderr)
        return False


def list_reports(limit: int = 50) -> list[dict[str, Any]]:
    """按时间倒序返回最近 limit 条记录。"""
    limit = max(1, min(int(limit), 200))
    conn = _connect()
    try:
        rows = conn.execute(
            "SELECT * FROM reports ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
    finally:
        conn.close()

    items: list[dict[str, Any]] = []
    for row in rows:
        try:
            alerts = json.loads(row["alerts_json"])
            metrics = json.loads(row["metrics_json"])
        except (TypeError, json.JSONDecodeError):
            alerts, metrics = [], {}
        items.append(
            {
                "id": row["id"],
                "created_at": row["created_at"],
                "source": row["source"],
                "city": row["city"],
                "device_id": row["device_id"],
                "risk_score": row["risk_score"],
                "risk_level": row["risk_level"],
                "primary_condition": row["primary_condition"],
                "alerts": alerts,
                "metrics": metrics,
            }
        )
    return items
