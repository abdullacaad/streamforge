"""Deterministic simulated data for the StreamForge dashboard.

All values returned by this module are illustrative and are NOT collected from
Redpanda, the API, the worker, Prometheus, or SQLite.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

ENVIRONMENTS = ("dev", "staging", "prod")
STATUSES = ("healthy", "degraded", "down")


def get_topics(environment: str = "all") -> list[dict[str, Any]]:
    """Return simulated topic throughput and consumer lag."""
    topics = [
        {
            "topic": "orders",
            "environment": "dev",
            "throughput_per_min": 124,
            "lag": 3,
            "status": "healthy",
        },
        {
            "topic": "payment.authorized",
            "environment": "dev",
            "throughput_per_min": 119,
            "lag": 5,
            "status": "healthy",
        },
        {
            "topic": "inventory.reserved",
            "environment": "dev",
            "throughput_per_min": 116,
            "lag": 8,
            "status": "healthy",
        },
        {
            "topic": "order.completed",
            "environment": "dev",
            "throughput_per_min": 111,
            "lag": 12,
            "status": "healthy",
        },
        {
            "topic": "orders.dlq",
            "environment": "dev",
            "throughput_per_min": 2,
            "lag": 0,
            "status": "degraded",
        },
        {
            "topic": "orders",
            "environment": "staging",
            "throughput_per_min": 310,
            "lag": 18,
            "status": "healthy",
        },
        {
            "topic": "payment.authorized",
            "environment": "staging",
            "throughput_per_min": 303,
            "lag": 24,
            "status": "healthy",
        },
        {
            "topic": "inventory.reserved",
            "environment": "staging",
            "throughput_per_min": 298,
            "lag": 29,
            "status": "healthy",
        },
        {
            "topic": "order.completed",
            "environment": "staging",
            "throughput_per_min": 287,
            "lag": 41,
            "status": "degraded",
        },
        {
            "topic": "orders.dlq",
            "environment": "staging",
            "throughput_per_min": 7,
            "lag": 1,
            "status": "degraded",
        },
        {
            "topic": "orders",
            "environment": "prod",
            "throughput_per_min": 860,
            "lag": 42,
            "status": "healthy",
        },
        {
            "topic": "payment.authorized",
            "environment": "prod",
            "throughput_per_min": 848,
            "lag": 55,
            "status": "healthy",
        },
        {
            "topic": "inventory.reserved",
            "environment": "prod",
            "throughput_per_min": 832,
            "lag": 74,
            "status": "degraded",
        },
        {
            "topic": "order.completed",
            "environment": "prod",
            "throughput_per_min": 810,
            "lag": 96,
            "status": "degraded",
        },
        {
            "topic": "orders.dlq",
            "environment": "prod",
            "throughput_per_min": 12,
            "lag": 4,
            "status": "degraded",
        },
    ]
    if environment == "all":
        return [dict(item) for item in topics]
    return [dict(item) for item in topics if item["environment"] == environment]


def get_order_funnel(environment: str = "all") -> list[dict[str, Any]]:
    """Return simulated counts through the order lifecycle."""
    base = {
        "dev": [1200, 1170, 1142, 1118],
        "staging": [3200, 3140, 3088, 3012],
        "prod": [8600, 8480, 8320, 8100],
    }
    stages = ("created", "payment", "inventory", "completed")
    selected = base if environment == "all" else {environment: base[environment]}
    totals = [sum(values[i] for values in selected.values()) for i in range(4)]
    return [{"stage": stage, "orders": count} for stage, count in zip(stages, totals, strict=False)]


def get_dlq_entries(environment: str = "all", status: str = "all") -> list[dict[str, Any]]:
    """Return illustrative dead-letter entries; no real order payloads are exposed."""
    now = datetime.now(UTC)
    entries = [
        {
            "event_id": "sim-dlq-001",
            "environment": "dev",
            "reason": "payment authorization timeout",
            "status": "open",
            "age_minutes": 8,
        },
        {
            "event_id": "sim-dlq-002",
            "environment": "staging",
            "reason": "inventory reservation retry exhausted",
            "status": "open",
            "age_minutes": 24,
        },
        {
            "event_id": "sim-dlq-003",
            "environment": "prod",
            "reason": "schema validation rejected event",
            "status": "investigating",
            "age_minutes": 51,
        },
        {
            "event_id": "sim-dlq-004",
            "environment": "prod",
            "reason": "downstream dependency unavailable",
            "status": "resolved",
            "age_minutes": 103,
        },
    ]
    result = []
    for item in entries:
        if environment != "all" and item["environment"] != environment:
            continue
        if status != "all" and item["status"] != status:
            continue
        row = dict(item)
        row["first_seen"] = (now - timedelta(minutes=item["age_minutes"])).isoformat(
            timespec="seconds"
        )
        result.append(row)
    return result


def get_worker_health(environment: str = "all") -> list[dict[str, Any]]:
    """Return simulated worker health indicators."""
    workers = [
        {
            "worker": "worker-dev-1",
            "environment": "dev",
            "status": "healthy",
            "last_event_seconds": 2,
            "restarts_24h": 0,
        },
        {
            "worker": "worker-staging-1",
            "environment": "staging",
            "status": "healthy",
            "last_event_seconds": 4,
            "restarts_24h": 0,
        },
        {
            "worker": "worker-prod-1",
            "environment": "prod",
            "status": "healthy",
            "last_event_seconds": 1,
            "restarts_24h": 0,
        },
        {
            "worker": "worker-prod-2",
            "environment": "prod",
            "status": "degraded",
            "last_event_seconds": 37,
            "restarts_24h": 2,
        },
    ]
    return [dict(w) for w in workers if environment == "all" or w["environment"] == environment]


def filter_rows(
    rows: list[dict[str, Any]], *, environment: str = "all", status: str = "all"
) -> list[dict[str, Any]]:
    """Generic, non-mutating environment/status filter for dashboard datasets."""
    return [
        dict(row)
        for row in rows
        if (environment == "all" or row.get("environment") == environment)
        and (status == "all" or row.get("status") == status)
    ]
