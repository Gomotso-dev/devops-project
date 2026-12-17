import os
import socket
from datetime import datetime, timezone

from flask import Flask, jsonify

app = Flask(__name__)
VERSION = os.getenv("APP_VERSION", "1.0.0")


@app.route("/")
def home():
    return (
        "<html><body style='font-family:sans-serif;text-align:center;margin-top:15%'>"
        "<h1>My DevOps Project is LIVE 🚀</h1>"
        f"<p>Version: {VERSION}</p>"
        f"<p>Served by container: {socket.gethostname()}</p>"
        "</body></html>"
    )


@app.route("/health")
def health():
    return jsonify(status="ok", time=datetime.now(timezone.utc).isoformat())


@app.route("/info")
def info():
    return jsonify(version=VERSION, hostname=socket.gethostname())


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000)
