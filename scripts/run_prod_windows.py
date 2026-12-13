# scripts/run_prod_windows.py
# Production Waitress WSGI Launcher for Local-First Windows Deployment (No Docker Required)
# Architectural Standards: Strictly <= 220 lines per file

import argparse
import os
import signal
import subprocess
import sys
import time
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

load_dotenv(ROOT / "erp_core" / ".env")
load_dotenv(ROOT / ".env")


def _serve_wsgi(app_obj, host: str, port: int, threads: int, label: str):
    from waitress import serve
    print(f"[PROD-WSGI] Starting {label} via Waitress at http://{host}:{port} (threads={threads})", flush=True)
    serve(app_obj, host=host, port=port, threads=threads, channel_timeout=90, ident="LittlePrincessesERP")


def _run_core(threads: int):
    from app import app as core_app
    host = os.environ.get("FLASK_HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "5000"))
    _serve_wsgi(core_app, host, port, threads, "erp-core")


def _run_satellite(rel_dir: str, host_env: str, port_env: str, default_port: int, threads: int, label: str):
    svc_dir = ROOT / rel_dir
    sys.path.insert(0, str(svc_dir))
    os.chdir(svc_dir)
    import importlib
    mod = importlib.import_module("app")
    host = os.environ.get(host_env, "127.0.0.1")
    port = int(os.environ.get(port_env, str(default_port)))
    _serve_wsgi(mod.app, host, port, threads, label)


def _run_all(threads: int, include_sync: bool):
    services = ["core", "studio", "marketing"]
    if include_sync:
        services.append("sync")
    procs = []
    script = str(Path(__file__).resolve())
    for svc in services:
        if svc == "sync":
            cmd = [sys.executable, "-u", str(ROOT / "scripts" / "run_sync_worker.py")]
        else:
            cmd = [sys.executable, "-u", script, "--service", svc, "--threads", str(threads)]
        print(f"[ORCHESTRATOR] Launching {svc}...", flush=True)
        procs.append((svc, subprocess.Popen(cmd, cwd=str(ROOT))))  # nosec B603

    stopping = False

    def _stop(_sig, _frame):
        nonlocal stopping
        stopping = True

    signal.signal(signal.SIGINT, _stop)
    signal.signal(signal.SIGTERM, _stop)

    try:
        while not stopping:
            for svc, proc in procs:
                rc = proc.poll()
                if rc is not None:
                    print(f"[ORCHESTRATOR] Service '{svc}' exited with rc={rc}; stopping stack.", flush=True)
                    stopping = True
                    break
            time.sleep(1.0)
    finally:
        for svc, proc in procs:
            if proc.poll() is None:
                print(f"[ORCHESTRATOR] Stopping {svc}...", flush=True)
                proc.terminate()
        for _svc, proc in procs:
            try:
                proc.wait(timeout=8)
            except Exception:
                proc.kill()
        print("[ORCHESTRATOR] All services stopped cleanly.", flush=True)


def main():
    parser = argparse.ArgumentParser(description="Little Princesses ERP Windows Production Launcher (Waitress)")
    parser.add_argument("--service", choices=["core", "studio", "marketing", "all"], default="core")
    parser.add_argument("--threads", type=int, default=int(os.environ.get("WAITRESS_THREADS", "8")))
    parser.add_argument("--with-sync", action="store_true", help="Also launch background sync worker with --service all")
    args = parser.parse_args()

    threads = max(2, min(int(args.threads), 32))
    if args.service == "core":
        _run_core(threads)
    elif args.service == "studio":
        _run_satellite("services/measurement-studio", "STUDIO_HOST", "STUDIO_PORT", 5001, threads, "measurement-studio")
    elif args.service == "marketing":
        _run_satellite("services/marketing-growth", "MARKETING_HOST", "MARKETING_PORT", 5002, threads, "marketing-growth")
    else:
        _run_all(threads, include_sync=args.with_sync)


if __name__ == "__main__":
    main()
