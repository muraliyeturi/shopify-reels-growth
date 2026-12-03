"""SQLite ledger of every post: angle, platform IDs, metrics and attributed revenue."""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone

from ..config import settings

SCHEMA = """
CREATE TABLE IF NOT EXISTS posts (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  run_id TEXT, created_at TEXT, platform TEXT,
  product_id TEXT, handle TEXT, angle TEXT, hook TEXT,
  remote_id TEXT, url TEXT, utm_campaign TEXT,
  metrics TEXT DEFAULT '{}',
  attributed_orders INTEGER DEFAULT 0, attributed_revenue REAL DEFAULT 0
);"""


def _conn() -> sqlite3.Connection:
    c = sqlite3.connect(settings.ledger_db)
    c.row_factory = sqlite3.Row
    c.execute(SCHEMA)
    return c


def record_post(run_id: str, platform: str, plan: dict, handle: str, remote_id: str, url: str) -> None:
    with _conn() as c:
        c.execute(
            "INSERT INTO posts (run_id, created_at, platform, product_id, handle, angle, hook, remote_id, url, utm_campaign)"
            " VALUES (?,?,?,?,?,?,?,?,?,?)",
            (run_id, datetime.now(timezone.utc).isoformat(), platform, plan["product_id"], handle,
             plan["angle"], plan["hook"], remote_id, url, run_id),
        )


def recent_posts(days: int = 60) -> list[dict]:
    with _conn() as c:
        rows = c.execute(
            "SELECT * FROM posts WHERE created_at >= datetime('now', ?) ORDER BY created_at DESC",
            (f"-{days} days",),
        ).fetchall()
    return [{**dict(r), "metrics": json.loads(r["metrics"] or "{}")} for r in rows]


def update_post(post_id: int, metrics: dict | None = None, orders: int | None = None, revenue: float | None = None):
    with _conn() as c:
        if metrics is not None:
            c.execute("UPDATE posts SET metrics=? WHERE id=?", (json.dumps(metrics), post_id))
        if orders is not None:
            c.execute("UPDATE posts SET attributed_orders=?, attributed_revenue=? WHERE id=?",
                      (orders, revenue or 0.0, post_id))
