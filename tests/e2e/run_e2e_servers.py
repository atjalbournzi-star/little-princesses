# tests/e2e/run_e2e_servers.py
# Unified CI Backend Launcher for Wave 15 Playwright E2E (ERP:5000, Studio:5001, Marketing:5002)
# Architectural Standards: Strictly <= 220 lines per file

import os
import signal
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path
from werkzeug.serving import make_server

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

os.environ.setdefault("APP_TIMEZONE", "Asia/Aden")

_SATELLITE_BOOT = (
    "import os, sys; "
    "sdir, port = sys.argv[1], int(sys.argv[2]); "
    "sys.path.insert(0, sdir); "
    "import app as mod; "
    "flask_app = mod.create_app() if hasattr(mod, 'create_app') and callable(mod.create_app) else mod.app; "
    "from werkzeug.serving import make_server; "
    "make_server('127.0.0.1', port, flask_app, threaded=True).serve_forever()"
)


def _find_service_entry(service_dir: Path):
    for candidate in ("app.py", "main.py", "server.py"):
        p = service_dir / candidate
        if p.exists():
            return p
    return None


def _wait_tcp(port: int, timeout: float = 12.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.5):
                return True
        except OSError:
            time.sleep(0.25)
    return False


def _spawn_satellite(name: str, sdir: Path, port: int):
    entry = _find_service_entry(sdir)
    if not entry:
        print(f"[INFO] Satellite {name} entry not found under {sdir}; skipping.", flush=True)
        return None
    env = os.environ.copy()
    env["PORT"] = str(port)
    env["DB_POOL_MIN"] = "1"
    env["DB_POOL_MAX"] = "4"
    env.setdefault("ERP_BASE_URL", "http://127.0.0.1:5000")
    env.setdefault("ERP_API_URL", "http://127.0.0.1:5000")
    proc = subprocess.Popen(
        [sys.executable, "-u", "-c", _SATELLITE_BOOT, str(sdir), str(port)],
        cwd=str(sdir),
        env=env,
    )
    if _wait_tcp(port, timeout=15.0):
        print(f"[READY] {name} isolated subprocess listening on http://127.0.0.1:{port}", flush=True)
    else:
        print(f"[WARN] {name} did not open port {port} within timeout (rc={proc.poll()})", flush=True)
    return proc


def main():
    os.environ["PORT"] = "5000"
    from app import create_app as create_erp_app

    erp_srv = make_server("127.0.0.1", 5000, create_erp_app(), threaded=True)
    erp_thread = threading.Thread(target=erp_srv.serve_forever, name="erp-core", daemon=True)
    erp_thread.start()
    print("[READY] erp-core listening on http://127.0.0.1:5000", flush=True)

    satellites = [
        ("measurement-studio", ROOT_DIR / "services" / "measurement-studio", 5001),
        ("marketing-growth", ROOT_DIR / "services" / "marketing-growth", 5002),
    ]
    procs = []
    for name, sdir, port in satellites:
        p = _spawn_satellite(name, sdir, port)
        if p is not None:
            procs.append((name, p))

    stop_event = threading.Event()

    def _handle_stop(_sig, _frame):
        stop_event.set()

    signal.signal(signal.SIGTERM, _handle_stop)
    signal.signal(signal.SIGINT, _handle_stop)

    try:
        while not stop_event.is_set():
            time.sleep(0.5)
    finally:
        for name, proc in procs:
            try:
                proc.terminate()
                proc.wait(timeout=5)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass
            print(f"[STOPPED] {name}", flush=True)
        try:
            erp_srv.shutdown()
        except Exception:
            pass
        print("[STOPPED] erp-core", flush=True)


if __name__ == "__main__":
    main()