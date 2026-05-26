"""Background tasks for the LLM monitoring API."""

import asyncio
from datetime import datetime

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from llm_monitor import Storage

# Scheduler instance
scheduler = AsyncIOScheduler()


async def generate_daily_reports():
    """Background task to generate daily reports at midnight."""
    storage = Storage()
    today = datetime.utcnow().strftime("%Y-%m-%d")

    from api.routers.reports import generate_daily_report

    report = generate_daily_report(storage, today)
    storage.save_daily_report(today, report)

    print(f"[{datetime.utcnow()}] Daily report generated for {today}")


async def update_cost_metrics():
    """Background task to update daily cost metrics."""
    storage = Storage()

    today = datetime.utcnow().strftime("%Y-%m-%d")

    stats = storage.get_stats()
    daily_cost = next(
        (d["daily_cost"] for d in stats.get("daily_cost", []) if d["date"] == today),
        0.0,
    )

    from llm_monitor.metrics import metrics_collector
    metrics_collector.update_daily_cost(today, daily_cost)


def start_scheduler():
    """Start the background scheduler."""
    # Run daily report at midnight
    scheduler.add_job(
        generate_daily_reports,
        CronTrigger(hour=0, minute=1),
        id="daily_report",
        name="Generate daily report",
        replace_existing=True,
    )

    # Update cost metrics every hour
    scheduler.add_job(
        update_cost_metrics,
        CronTrigger(minute=0),
        id="cost_metrics",
        name="Update cost metrics",
        replace_existing=True,
    )

    scheduler.start()
    print("Background scheduler started")


def stop_scheduler():
    """Stop the background scheduler."""
    scheduler.shutdown()
    print("Background scheduler stopped")