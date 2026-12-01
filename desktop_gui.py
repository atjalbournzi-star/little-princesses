# desktop_gui.py
# Little Princesses ERP - Native Desktop GUI & Window Launcher

import os
import time
import threading
import webbrowser
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.request import urlopen

PORT = int(os.environ.get('PORT', 5000))
API_URL = f"http://127.0.0.1:{PORT}"
FRONTEND_PORT = int(os.environ.get('FRONTEND_PORT', 4173))
DIST_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'apps', 'web-erp', 'dist')
FRONTEND_URL = os.environ.get('FRONTEND_URL', f"http://127.0.0.1:{FRONTEND_PORT}")


class SpaStaticHandler(SimpleHTTPRequestHandler):
    def do_GET(self):
        clean_path = self.path.split('?', 1)[0].lstrip('/')
        target = os.path.join(self.directory, clean_path)
        if clean_path and not os.path.isfile(target) and not os.path.splitext(clean_path)[1]:
            self.path = '/index.html'
        return super().do_GET()

    def log_message(self, format, *args):
        pass


def start_flask_server():
    from app import app, init_database_schemas
    init_database_schemas()
    app.run(host='127.0.0.1', port=PORT, debug=False, use_reloader=False)


def start_spa_server():
    if not os.path.isfile(os.path.join(DIST_DIR, 'index.html')):
        return False
    handler = partial(SpaStaticHandler, directory=DIST_DIR)
    httpd = ThreadingHTTPServer(('127.0.0.1', FRONTEND_PORT), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return True


def wait_for_url(url, timeout=10):
    start = time.time()
    while time.time() - start < timeout:
        try:
            with urlopen(url, timeout=1) as res:
                if res.status == 200:
                    return True
        except Exception:
            time.sleep(0.3)
    return False


def launch_desktop():
    if not wait_for_url(f"{API_URL}/api/health", timeout=1):
        threading.Thread(target=start_flask_server, daemon=True).start()
        if not wait_for_url(f"{API_URL}/api/health", timeout=10):
            print("⚠️ Pure API server initialization timed out.")

    target_url = FRONTEND_URL
    if not os.environ.get('FRONTEND_URL') and not wait_for_url(FRONTEND_URL, timeout=0.5):
        if start_spa_server():
            wait_for_url(FRONTEND_URL, timeout=5)
        elif wait_for_url("http://127.0.0.1:5173", timeout=0.5):
            target_url = "http://127.0.0.1:5173"
        else:
            print("⚠️ apps/web-erp/dist not found. Run `npm --prefix apps/web-erp run build` first.")

    try:
        import webview
        print(f"✨ Launching Native Desktop Window via PyWebView: {target_url}")
        webview.create_window(
            title="Little Princesses ERP 👑",
            url=target_url,
            width=1280,
            height=850,
            min_size=(900, 600),
            confirm_close=True
        )
        webview.start()
    except ImportError:
        print(f"🌐 PyWebView not installed. Opening in default browser: {target_url}")
        webbrowser.open(target_url)


if __name__ == '__main__':
    launch_desktop()
