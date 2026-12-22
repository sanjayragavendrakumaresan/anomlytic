"""Command-line interface for local monitoring."""
from __future__ import annotations

import argparse
import logging
from datetime import datetime, timedelta, timezone


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="anomlytic", description="Local time-series anomaly monitor"
    )
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("init", help="initialise the local SQLite database")
    commands.add_parser("sample", help="collect and store one host sample")
    monitor = commands.add_parser("monitor", help="continuously collect and analyse host metrics")
    monitor.add_argument("--interval", type=float, default=None)
    cleanup = commands.add_parser(
        "cleanup", help="remove stored samples and anomalies older than a retention period"
    )
    cleanup.add_argument(
        "--days", type=int, default=30,
        help="retain this many days of history (default: 30)",
    )
    cleanup.add_argument(
        "--dry-run", action="store_true",
        help="show how many records would be deleted without deleting them",
    )
    api = commands.add_parser("api", help="start the optional local HTTP API")
    api.add_argument("--host", default=None)
    api.add_argument("--port", type=int, default=None)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    from anomlytic.config import settings
    from anomlytic.engine import MonitoringEngine

    if args.command == "init":
        MonitoringEngine(config=settings)
        print(f"Initialised database at {settings.db_path.resolve()}")
    elif args.command == "sample":
        engine = MonitoringEngine()
        print({"anomalies": engine.collect_once(), "latest": engine.store.recent_samples(1)})
    elif args.command == "monitor":
        engine = MonitoringEngine()
        try:
            engine.run_forever(interval=args.interval)
        except KeyboardInterrupt:
            print("\nMonitoring stopped.")
    elif args.command == "cleanup":
        if args.days < 1:
            parser.error("--days must be at least 1")
        engine = MonitoringEngine()
        cutoff = datetime.now(timezone.utc) - timedelta(days=args.days)
        counts = engine.store.prune_before(cutoff, dry_run=args.dry_run)
        action = "Would delete" if args.dry_run else "Deleted"
        print(
            f"{action} {counts['samples']} samples and "
            f"{counts['anomalies']} anomalies older than {args.days} days."
        )
    elif args.command == "api":
        try:
            import uvicorn
        except ImportError as exc:
            raise SystemExit('Install API extras with: pip install -e ".[api]"') from exc
        uvicorn.run(
            "anomlytic.api.app:app",
            host=args.host or settings.api_host,
            port=args.port or settings.api_port,
            reload=False,
        )
