# scripts/run_sync_worker.py
# Standalone Resilient Local->Cloud Sync Worker Daemon (Windows & Docker)
# Architectural Standards: Strictly <= 220 lines per file

import argparse
import logging
import os
import signal
import sys
import threading
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

load_dotenv(ROOT / "erp_core" / ".env")
load_dotenv(ROOT / ".env")

logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s] [%(levelname)s] [SYNC_DAEMON]: %(message)s",
)
logger = logging.getLogger("sync_daemon")
_STOP = threading.Event()


def _handle_signal(_signum, _frame):
    logger.info("Shutdown signal received; finishing current sync cycle...")
    _STOP.set()


def main():
    parser = argparse.ArgumentParser(description="Little Princesses ERP Local->Cloud Sync Worker")
    parser.add_argument("--once", action="store_true", help="Run a single sync cycle and exit")
    parser.add_argument("--interval", type=int, default=int(os.environ.get("SYNC_INTERVAL_SECONDS", "30")))
    parser.add_argument("--batch-size", type=int, default=int(os.environ.get("SYNC_BATCH_SIZE", "25")))
    parser.add_argument("--tenant-id", default=os.environ.get("DEFAULT_TENANT_ID", "TENANT-01"))
    args = parser.parse_args()
    from services.sync import get_node_id, get_node_role, run_full_sync_cycle

    signal.signal(signal.SIGINT, _handle_signal)
    signal.signal(signal.SIGTERM, _handle_signal)

    logger.info("Starting sync worker | node=%s role=%s tenant=%s", get_node_id(), get_node_role(), args.tenant_id)
    if args.once:
        res = run_full_sync_cycle(tenant_id=args.tenant_id, batch_size=args.batch_size)
        logger.info("Single sync cycle result: %s", res)
        return

    interval = max(5, int(args.interval))
    while not _STOP.is_set():
        try:
            res = run_full_sync_cycle(tenant_id=args.tenant_id, batch_size=args.batch_size)
            if not res.get("skipped_idle"):
                logger.info("Sync cycle completed: %s", res)
        except Exception as exc:
            logger.warning("Sync cycle deferred (will retry): %s", exc)
        _STOP.wait(interval)
    logger.info("Sync worker stopped cleanly.")


if __name__ == "__main__":
    main()
