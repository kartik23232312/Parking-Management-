"""
ParkSmart — Web Server Launcher
===============================
Starts the browser-accessible ParkSmart web application locally or on a host.
Keeps the desktop launcher (main.py) completely intact.

Usage:
    python web_app.py                 # Start on http://127.0.0.1:8000
    python web_app.py --demo          # Seed demo accounts/data first
    python web_app.py --port 5000     # Custom port
    python web_app.py --open          # Auto-open default browser
"""

import argparse
import os
from socketserver import ThreadingMixIn
import threading
import webbrowser
from wsgiref.simple_server import WSGIRequestHandler, WSGIServer, make_server

from config.settings import APP_NAME, APP_SUBTITLE, APP_VERSION, QUALITY_GOAL
from utils.logger import log_info
from web.app import create_app


class ThreadingWSGIServer(ThreadingMixIn, WSGIServer):
    """Multi-threaded WSGI server so concurrent browser requests never block."""
    daemon_threads = True


class QuietWSGIHandler(WSGIRequestHandler):
    """Clean HTTP request logging via ParkSmart logger."""
    def log_message(self, format, *args):
        log_info("web.server", "http", f"{self.address_string()} - {format % args}")


def run_server(host: str = "0.0.0.0", port: int = 8000, open_browser: bool = False):
    app = create_app()
    server = make_server(
        host,
        port,
        app,
        server_class=ThreadingWSGIServer,
        handler_class=QuietWSGIHandler,
    )
    display_host = "127.0.0.1" if host in ("0.0.0.0", "::") else host
    url = f"http://{display_host}:{port}"
    print(f"[{APP_NAME} Web v{APP_VERSION} | {QUALITY_GOAL}]")
    print(f"Serving at {url} (bound to {host}:{port})")
    print("Press Ctrl+C to stop the server.")

    if open_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down ParkSmart web server...")
        server.server_close()


def main():
    default_port = int(os.environ.get("PORT", "8000"))
    default_host = os.environ.get("HOST", "0.0.0.0")

    parser = argparse.ArgumentParser(description=f"{APP_NAME} Web — {APP_SUBTITLE}")
    parser.add_argument("--host", default=default_host, help="Host interface to bind (default: 0.0.0.0)")
    parser.add_argument("--port", type=int, default=default_port, help="Port to listen on (default: 8000 or $PORT)")
    parser.add_argument("--open", action="store_true", help="Open web browser automatically")
    parser.add_argument("--demo", action="store_true", help="Seed realistic demo parking data before starting")
    args = parser.parse_args()

    if args.demo:
        from utils.seed_demo import seed_realistic_demo_data
        print("[ParkSmart] Seeding realistic demonstration data...")
        seed_realistic_demo_data()
        print("[ParkSmart] Demo data seeded successfully.")

    run_server(host=args.host, port=args.port, open_browser=args.open)


if __name__ == "__main__":
    main()
