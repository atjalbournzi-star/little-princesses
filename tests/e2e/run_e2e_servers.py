# tests/e2e/run_e2e_servers.py
# Unified CI Backend Launcher for Wave 15 Playwright E2E (ERP:5000, Studio:5001, Marketing:5002)
# Architectural Standards: Strictly <= 220 lines per file

import importlib.util
import os
import signal
import sys
import threading
import time
from pathlib import Path
from werkzeug.serving import make_server

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

os.environ.setdefault("APP_TIMEZONE", "Asia/Aden")


def _load_flask_app(script_path: Path, module_name: str):
    parent = str(script_path.parent)
    if parent not in sys.path:
        sys.path.insert(0, parent)
    spec = importlib.util.spec_from_file_location(module_name, str(script_path))
    if not spec or not spec.loader:
        return None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    if hasattr(mod, "create_app") and callable(mod.create_app):
        return mod.create_app()
    return getattr(mod, "app", None)


def _find_service_entry(service_dir: Path):
    for candidate in ("app.py", "main.py", "server.py"):
        p = service_dir / candidate
        if p.exists():
            return p
    return None


def main():
    os.environ["PORT"] = "5000"
    from app import create_app as create_erp_app

    targets = [("erp-core", create_erp_app(), 5000)]
    satellites = [
        ("measurement-studio", ROOT_DIR / "services" / "measurement-studio", 5001),
        ("marketing-growth", ROOT_DIR / "services" / "marketing-growth", 5002),
    ]
    for name, sdir, port in satellites:
        entry = _find_service_entry(sdir)
        if not entry:
            print(f"[INFO] Satellite {name} entry not found under {sdir}; skipping.", flush=True)
            continue
        try:
            app_obj = _load_flask_app(entry, f"e2e_{name.replace('-', '_')}")
            if app_obj is not None:
                targets.append((name, app_obj, port))
        except Exception as exc:
            print(f"[WARN] Could not load satellite {name}: {exc}", flush=True)

    servers = []
    for name, app_obj, port in targets:
        srv = make_server("127.0.0.1", port, app_obj, threaded=True)
        t = threading.Thread(target=srv.serve_forever, name=name, daemon=True)
        t.start()
        servers.append((name, srv))
        print(f"[READY] {name} listening on http://127.0.0.1:{port}", flush=True)

    stop_event = threading.Event()

    def _handle_stop(_sig, _frame):
        stop_event.set()

    signal.signal(signal.SIGTERM, _handle_stop)
    signal.signal(signal.SIGINT, _handle_stop)

    try:
        while not stop_event.is_set():
            time.sleep(0.5)
    finally:
        for name, srv in servers:
            try:
                srv.shutdown()
            except Exception:
                pass
            print(f"[STOPPED] {name}", flush=True)


if __name__ == "__main__":
    main()
