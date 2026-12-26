"""Production WSGI entry point powered by Waitress.

Usage (PowerShell):
    cd backend
    python wsgi.py
"""

import os

from waitress import serve

from app import create_app

app = create_app()

if __name__ == "__main__":
    host = os.environ.get("FLASK_RUN_HOST", "127.0.0.1")
    port = int(os.environ.get("FLASK_RUN_PORT", "5000"))
    threads = int(os.environ.get("WAITRESS_THREADS", "8"))
    print(f"Serving ArogyaX on http://{host}:{port} (Waitress, threads={threads})")
    serve(app, host=host, port=port, threads=threads)
