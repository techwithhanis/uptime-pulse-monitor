"""Tests for TechWithHanish Uptime Pulse Monitor."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

from main import create_app


def test_monitor_lifecycle_and_incidents(tmp_path: Path) -> None:
    db_file = str(tmp_path / "test_uptime.db")
    app = create_app(db_path=db_file, start_scheduler=False)
    client = app.test_client()

    assert client.get("/").status_code == 200
    assert client.get("/status").status_code == 200

    health = client.get("/api/health").get_json()
    assert health["author"] == "techwithhanish"
    assert health["status"] == "ok"

    bad = client.post("/api/monitors", json={"name": "Bad", "url": "ftp://invalid"})
    assert bad.status_code == 400

    created = client.post(
        "/api/monitors",
        json={"name": "Example Site", "url": "https://example.com", "interval_sec": 30},
    )
    assert created.status_code == 201
    monitor_id = created.get_json()["id"]

    mock_ok = MagicMock(status_code=200)
    mock_fail = MagicMock(status_code=503)

    with patch("services.checker.requests.request", return_value=mock_ok):
        chk = client.post(f"/api/monitors/{monitor_id}/check").get_json()
        assert chk["check"]["is_up"] is True
        assert chk["monitor"]["status"] == "UP"

    with patch("services.checker.requests.request", return_value=mock_fail):
        chk2 = client.post(f"/api/monitors/{monitor_id}/check").get_json()
        assert chk2["check"]["is_up"] is False
        assert chk2["monitor"]["status"] == "DOWN"

    incidents = client.get("/api/incidents").get_json()["incidents"]
    assert len(incidents) == 1
    assert incidents[0]["event_type"] == "DOWN"

    toggled = client.patch(f"/api/monitors/{monitor_id}/toggle").get_json()
    assert toggled["active"] == 0

    deleted = client.delete(f"/api/monitors/{monitor_id}")
    assert deleted.status_code == 200
