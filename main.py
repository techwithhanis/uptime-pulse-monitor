"""TechWithHanish — Self-Hosted Uptime & Webhook Monitor."""

from __future__ import annotations

import os
from typing import Any
from urllib.parse import urlparse

from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request

from services.checker import UptimeScheduler
from services.notifier import WebhookNotifier
from services.storage import MonitorStorage


def _valid_http_url(url: str) -> bool:
    parsed = urlparse((url or "").strip())
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def create_app(
    db_path: str | None = None,
    start_scheduler: bool = True,
) -> Flask:
    """Create and configure the Uptime Pulse Monitor Flask application."""
    load_dotenv()

    app = Flask(__name__)
    resolved_db = db_path or os.getenv("UPTIME_DB_PATH", "uptime.db")
    storage = MonitorStorage(db_path=resolved_db)
    notifier = WebhookNotifier()
    scheduler = UptimeScheduler(storage=storage, notifier=notifier)

    app.config["STORAGE"] = storage
    app.config["SCHEDULER"] = scheduler

    if start_scheduler:
        scheduler.start()

    @app.get("/")
    def dashboard() -> str:
        return render_template("dashboard.html", brand="TechWithHanish")

    @app.get("/status")
    def public_status() -> str:
        monitors = storage.list_monitors()
        incidents = storage.list_incidents(limit=15)
        all_up = bool(monitors) and all(m["status"] == "UP" for m in monitors if m["active"])
        return render_template(
            "status.html",
            brand="TechWithHanish",
            monitors=monitors,
            incidents=incidents,
            all_up=all_up,
        )

    @app.get("/api/health")
    def health() -> Any:
        return jsonify(
            {
                "service": "TechWithHanish Uptime Pulse Monitor",
                "author": "techwithhanish",
                "status": "ok",
                "monitors_count": len(storage.list_monitors()),
            }
        )

    @app.get("/api/monitors")
    def get_monitors() -> Any:
        return jsonify({"monitors": storage.list_monitors()})

    @app.post("/api/monitors")
    def add_monitor() -> Any:
        data = request.get_json(silent=True) or {}
        name = str(data.get("name", "")).strip()
        url = str(data.get("url", "")).strip()
        method = str(data.get("method", "GET")).strip().upper()

        if not name:
            return jsonify({"error": "Monitor name is required"}), 400
        if not _valid_http_url(url):
            return jsonify({"error": "A valid http:// or https:// URL is required"}), 400
        if method not in {"GET", "HEAD", "POST"}:
            return jsonify({"error": "method must be GET, HEAD, or POST"}), 400

        try:
            expected_status = int(data.get("expected_status", 200))
            interval_sec = max(15, min(int(data.get("interval_sec", 60)), 86400))
            timeout_sec = max(2, min(int(data.get("timeout_sec", 10)), 60))
        except (TypeError, ValueError):
            return jsonify({"error": "expected_status, interval_sec, and timeout_sec must be integers"}), 400

        monitor = storage.create_monitor(
            name=name,
            url=url,
            method=method,
            expected_status=expected_status,
            interval_sec=interval_sec,
            timeout_sec=timeout_sec,
        )
        return jsonify(monitor), 201

    @app.post("/api/monitors/<int:monitor_id>/check")
    def check_now(monitor_id: int) -> Any:
        monitor = storage.get_monitor(monitor_id)
        if not monitor:
            return jsonify({"error": "Monitor not found"}), 404
        result = scheduler.check_monitor_now(monitor)
        updated = storage.get_monitor(monitor_id)
        return jsonify({"check": result, "monitor": updated})

    @app.patch("/api/monitors/<int:monitor_id>/toggle")
    def toggle(monitor_id: int) -> Any:
        updated = storage.toggle_monitor(monitor_id)
        if not updated:
            return jsonify({"error": "Monitor not found"}), 404
        return jsonify(updated)

    @app.delete("/api/monitors/<int:monitor_id>")
    def remove_monitor(monitor_id: int) -> Any:
        if not storage.delete_monitor(monitor_id):
            return jsonify({"error": "Monitor not found"}), 404
        return jsonify({"status": "deleted", "id": monitor_id})

    @app.get("/api/monitors/<int:monitor_id>/logs")
    def get_logs(monitor_id: int) -> Any:
        if not storage.get_monitor(monitor_id):
            return jsonify({"error": "Monitor not found"}), 404
        return jsonify({"logs": storage.list_checks(monitor_id)})

    @app.get("/api/incidents")
    def get_incidents() -> Any:
        return jsonify({"incidents": storage.list_incidents()})

    return app


if __name__ == "__main__":
    application = create_app(start_scheduler=True)
    host = os.getenv("APP_HOST", "127.0.0.1")
    port = int(os.getenv("APP_PORT", "5050"))
    application.run(host=host, port=port, debug=False)
