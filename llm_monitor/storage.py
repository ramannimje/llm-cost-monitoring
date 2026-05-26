"""Database storage for LLM request records."""

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, Generator, List, Optional

from .config import load_config


class Storage:
    """SQLite-based storage for LLM metrics."""

    def __init__(self, db_path: Optional[str] = None):
        config = load_config()
        self.db_path = db_path or config.storage_path

        # Ensure directory exists
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)

        self._init_db()

    def _init_db(self) -> None:
        """Initialize the database schema."""
        with self.get_connection() as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS llm_requests (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    request_id TEXT UNIQUE NOT NULL,
                    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                    provider TEXT NOT NULL,
                    model TEXT NOT NULL,
                    status TEXT NOT NULL,
                    prompt_tokens INTEGER DEFAULT 0,
                    completion_tokens INTEGER DEFAULT 0,
                    total_tokens INTEGER DEFAULT 0,
                    cost_usd REAL DEFAULT 0.0,
                    duration_ms REAL DEFAULT 0.0,
                    error_type TEXT,
                    error_message TEXT,
                    prompt_size_chars INTEGER DEFAULT 0,
                    response_size_chars INTEGER DEFAULT 0,
                    metadata TEXT,
                    trace_id TEXT
                );

                CREATE INDEX IF NOT EXISTS idx_timestamp ON llm_requests(timestamp);
                CREATE INDEX IF NOT EXISTS idx_provider_model ON llm_requests(provider, model);
                CREATE INDEX IF NOT EXISTS idx_status ON llm_requests(status);
                CREATE INDEX IF NOT EXISTS idx_request_id ON llm_requests(request_id);

                CREATE TABLE IF NOT EXISTS daily_reports (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    date DATE UNIQUE NOT NULL,
                    generated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    total_requests INTEGER DEFAULT 0,
                    total_tokens INTEGER DEFAULT 0,
                    total_cost_usd REAL DEFAULT 0.0,
                    error_count INTEGER DEFAULT 0,
                    avg_latency_ms REAL DEFAULT 0.0,
                    p95_latency_ms REAL DEFAULT 0.0,
                    p99_latency_ms REAL DEFAULT 0.0,
                    top_models TEXT,
                    report_json TEXT
                );

                CREATE INDEX IF NOT EXISTS idx_date ON daily_reports(date);

                CREATE TABLE IF NOT EXISTS cache_entries (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    cache_key TEXT UNIQUE NOT NULL,
                    provider TEXT NOT NULL,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    hit_count INTEGER DEFAULT 0,
                    last_hit DATETIME,
                    cost_saved REAL DEFAULT 0.0
                );

                CREATE INDEX IF NOT EXISTS idx_cache_key ON cache_entries(cache_key);
            """)

    @contextmanager
    def get_connection(self) -> Generator[sqlite3.Connection, None, None]:
        """Get a database connection."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
        finally:
            conn.close()

    def insert_request(self, request_data: Dict[str, Any]) -> int:
        """Insert a new LLM request record."""
        with self.get_connection() as conn:
            cursor = conn.execute(
                """
                INSERT INTO llm_requests (
                    request_id, provider, model, status, prompt_tokens,
                    completion_tokens, total_tokens, cost_usd, duration_ms,
                    error_type, error_message, prompt_size_chars, response_size_chars,
                    metadata, trace_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    request_data.get("request_id"),
                    request_data.get("provider"),
                    request_data.get("model"),
                    request_data.get("status", "success"),
                    request_data.get("prompt_tokens", 0),
                    request_data.get("completion_tokens", 0),
                    request_data.get("total_tokens", 0),
                    request_data.get("cost_usd", 0.0),
                    request_data.get("duration_ms", 0.0),
                    request_data.get("error_type"),
                    request_data.get("error_message"),
                    request_data.get("prompt_size_chars", 0),
                    request_data.get("response_size_chars", 0),
                    json.dumps(request_data.get("metadata", {})),
                    request_data.get("trace_id"),
                ),
            )
            return cursor.lastrowid or 0

    def get_requests(
        self,
        provider: Optional[str] = None,
        model: Optional[str] = None,
        status: Optional[str] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[Dict[str, Any]]:
        """Get LLM requests with optional filters."""
        query = "SELECT * FROM llm_requests WHERE 1=1"
        params: List[Any] = []

        if provider:
            query += " AND provider = ?"
            params.append(provider)
        if model:
            query += " AND model = ?"
            params.append(model)
        if status:
            query += " AND status = ?"
            params.append(status)
        if start_date:
            query += " AND timestamp >= ?"
            params.append(start_date.isoformat())
        if end_date:
            query += " AND timestamp <= ?"
            params.append(end_date.isoformat())

        query += " ORDER BY timestamp DESC LIMIT ? OFFSET ?"
        params.extend([limit, offset])

        with self.get_connection() as conn:
            rows = conn.execute(query, params).fetchall()
            return [dict(row) for row in rows]

    def get_stats(
        self,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
    ) -> Dict[str, Any]:
        """Get aggregated statistics."""
        where_clause = ""
        params: List[Any] = []

        if start_date:
            where_clause += " AND timestamp >= ?"
            params.append(start_date.isoformat())
        if end_date:
            where_clause += " AND timestamp <= ?"
            params.append(end_date.isoformat())

        with self.get_connection() as conn:
            # Overall stats
            overall = conn.execute(
                f"""
                SELECT
                    COUNT(*) as total_requests,
                    SUM(prompt_tokens) as total_prompt_tokens,
                    SUM(completion_tokens) as total_completion_tokens,
                    SUM(total_tokens) as total_tokens,
                    SUM(cost_usd) as total_cost,
                    AVG(duration_ms) as avg_duration,
                    COUNT(CASE WHEN status = 'error' THEN 1 END) as error_count
                FROM llm_requests
                WHERE 1=1 {where_clause}
                """,
                params,
            ).fetchone()

            # Per-model stats
            model_stats = conn.execute(
                f"""
                SELECT
                    model, provider,
                    COUNT(*) as request_count,
                    SUM(cost_usd) as total_cost,
                    AVG(duration_ms) as avg_duration
                FROM llm_requests
                WHERE 1=1 {where_clause}
                GROUP BY model, provider
                ORDER BY total_cost DESC
                """,
                params,
            ).fetchall()

            # Cost by day
            daily_cost = conn.execute(
                f"""
                SELECT
                    DATE(timestamp) as date,
                    SUM(cost_usd) as daily_cost,
                    COUNT(*) as request_count
                FROM llm_requests
                WHERE 1=1 {where_clause}
                GROUP BY DATE(timestamp)
                ORDER BY date DESC
                LIMIT 30
                """,
                params,
            ).fetchall()

            return {
                "total_requests": overall["total_requests"] or 0,
                "total_prompt_tokens": overall["total_prompt_tokens"] or 0,
                "total_completion_tokens": overall["total_completion_tokens"] or 0,
                "total_tokens": overall["total_tokens"] or 0,
                "total_cost": overall["total_cost"] or 0.0,
                "avg_duration_ms": overall["avg_duration"] or 0.0,
                "error_count": overall["error_count"] or 0,
                "error_rate": (
                    overall["error_count"] / overall["total_requests"]
                    if overall["total_requests"] > 0
                    else 0.0
                ),
                "by_model": [dict(row) for row in model_stats],
                "daily_cost": [dict(row) for row in daily_cost],
            }

    def get_latency_percentiles(
        self,
        provider: Optional[str] = None,
        model: Optional[str] = None,
        hours: int = 24,
    ) -> Dict[str, float]:
        """Get latency percentiles."""
        where_clause = "timestamp >= datetime('now', ?)"
        params = [f"-{hours} hours"]

        if provider:
            where_clause += " AND provider = ?"
            params.append(provider)
        if model:
            where_clause += " AND model = ?"
            params.append(model)

        with self.get_connection() as conn:
            rows = conn.execute(
                f"""
                SELECT duration_ms FROM llm_requests
                WHERE {where_clause} AND status = 'success'
                ORDER BY duration_ms
                """,
                params,
            ).fetchall()

            if not rows:
                return {"p50": 0.0, "p95": 0.0, "p99": 0.0}

            durations = [row["duration_ms"] for row in rows]
            n = len(durations)

            return {
                "p50": durations[int(n * 0.50)] if n > 0 else 0.0,
                "p95": durations[int(n * 0.95)] if n > 0 else 0.0,
                "p99": durations[int(n * 0.99)] if n > 0 else 0.0,
            }

    def save_daily_report(self, date: str, report_data: Dict[str, Any]) -> int:
        """Save a daily report."""
        with self.get_connection() as conn:
            cursor = conn.execute(
                """
                INSERT OR REPLACE INTO daily_reports (
                    date, total_requests, total_tokens, total_cost_usd,
                    error_count, avg_latency_ms, p95_latency_ms, p99_latency_ms,
                    top_models, report_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    date,
                    report_data.get("total_requests", 0),
                    report_data.get("total_tokens", 0),
                    report_data.get("total_cost_usd", 0.0),
                    report_data.get("error_count", 0),
                    report_data.get("avg_latency_ms", 0.0),
                    report_data.get("p95_latency_ms", 0.0),
                    report_data.get("p99_latency_ms", 0.0),
                    json.dumps(report_data.get("top_models", [])),
                    json.dumps(report_data),
                ),
            )
            return cursor.lastrowid or 0

    def get_daily_report(self, date: str) -> Optional[Dict[str, Any]]:
        """Get a daily report by date."""
        with self.get_connection() as conn:
            row = conn.execute(
                "SELECT * FROM daily_reports WHERE date = ?", (date,)
            ).fetchone()
            return dict(row) if row else None

    def cache_lookup(self, cache_key: str) -> Optional[Dict[str, Any]]:
        """Look up a cache entry."""
        with self.get_connection() as conn:
            row = conn.execute(
                "SELECT * FROM cache_entries WHERE cache_key = ?", (cache_key,)
            ).fetchone()
            if row:
                conn.execute(
                    "UPDATE cache_entries SET hit_count = hit_count + 1, last_hit = CURRENT_TIMESTAMP WHERE cache_key = ?",
                    (cache_key,),
                )
            return dict(row) if row else None

    def cache_insert(self, cache_key: str, provider: str, cost_saved: float = 0.0) -> None:
        """Insert a cache entry."""
        with self.get_connection() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO cache_entries (cache_key, provider, cost_saved)
                VALUES (?, ?, ?)
                """,
                (cache_key, provider, cost_saved),
            )