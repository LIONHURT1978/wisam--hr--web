"""Launch WISAM HR in a native Windows desktop window."""
import threading
import time
import urllib.request

import webview
from waitress import serve

import run  # noqa: F401 - register the extra HR routes
from app import app

HOST = "127.0.0.1"
PORT = 5000
URL = f"http://{HOST}:{PORT}/"

def run_server():
    serve(app, host=HOST, port=PORT, threads=8)

def wait_for_server(timeout=20):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(URL + "login", timeout=1):
                return True
        except Exception:
            time.sleep(0.25)
    return False

if __name__ == "__main__":
    threading.Thread(target=run_server, daemon=True).start()
    if not wait_for_server():
        raise SystemExit("تعذر تشغيل خادم WISAM HR المحلي.")
    webview.create_window(
        "WISAM HR MANAGEMENT",
        URL,
        width=1280,
        height=820,
        min_size=(900, 620),
        text_select=True,
    )
    webview.start(gui="edgechromium", debug=False)
