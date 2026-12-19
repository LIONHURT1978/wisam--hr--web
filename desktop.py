"""Windows desktop launcher for the local WISAM HR web application."""
import threading
import webbrowser

from waitress import serve
import run  # noqa: F401 - imports app and registers extras routes
from app import app

URL = "http://127.0.0.1:5000/"

def open_browser():
    webbrowser.open(URL)

if __name__ == "__main__":
    threading.Timer(1.5, open_browser).start()
    serve(app, host="127.0.0.1", port=5000, threads=8)
