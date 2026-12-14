"""HTTP uptime probe and background scheduler."""

from __future__ import annotations

import threading
import time
from datetime import datetime, timezone
from typing import Any, Dict, Optional

import requests

from services.notifier import WebhookNotifier
from services.storage import MonitorStorage


def probe_url(
    url: str,
    method: str = "GET",
    expected_status: int = 200,
    timeout_sec: int = 10,
) -> Dict[str, Any]:
    """Execute a single HTTP probe and measure latency in milliseconds."""
    start = time.perf_counter()
    try:
        resp = requests.request(
            method=method.upper(),
            url=url,
            timeout=timeout_sec,
            allow_redirects=True,
            headers={"User-Agent": "TechWithHanish-UptimePulse/1.0"},
        )
        latency_ms = round((time.perf_counter() - start) * 1000, 1)
        is_up = resp.status_code == expected_status
        error = None if is_up else f"Expected HTTP {expected_status}, got {resp.status_code}"
        return {
            "is_up": is_up,
            "status_code": resp.status_code,
            "latency_ms": latency_ms,
            "error": error,
        }
    except requests.RequestException as exc:
        latency_ms = round((time.perf_counter() - start) * 1000, 1)
        return {
            "is_up": False,
            "status_code": None,
            "latency_ms": latency_ms,
            "error": str(exc),
        }


class UptimeScheduler:
    """Runs periodic checks for active monitors in a daemon thread."""

    def __init__(
        self,
        storage: MonitorStorage,
        notifier: WebhookNotifier,
        poll_interval: int = 5,
    ) -> None:
        self.storage = storage
        self.notifier = notifier
        self.poll_interval = poll_interval
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None

    def check_monitor_now(self, monitor: Dict[str, Any]) -> Dict[str, Any]:
        """Run an immediate probe for a monitor dict, store it, and alert on transition."""
        result = probe_url(
            url=monitor["url"],
            method=monitor.get("method", "GET"),
            expected_status=int(monitor.get("expected_status", 200)),
            timeout_sec=int(monitor.get("timeout_sec", 10)),
        )
        transition = self.storage.record_check(
            monitor_id=int(monitor["id"]),
            is_up=bool(result["is_up"]),
            status_code=result["status_code"],
            latency_ms=result["latency_ms"],
            error=result["error"],
        )
        if transition:
            details = result["error"] or f"HTTP {result['status_code']} ({result['latency_ms']} ms)"
            self.notifier.notify(monitor["name"], monitor["url"], transition, details)
        return result

    def _is_due(self, monitor: Dict[str, Any]) -> bool:
        if not monitor.get("active"):
            return False
        last = monitor.get("last_checked_at")
        if not last:
            return True
        try:
            last_dt = datetime.fromisoformat(last)
            elapsed = (datetime.now(timezone.utc) - last_dt).total_seconds()
            return elapsed >= int(monitor.get("interval_sec", 60))
        except ValueError:
            return True

    def _run_loop(self) -> None:
        while not self._stop_event.is_set():
            for monitor in self.storage.list_monitors():
                if self._stop_event.is_set():
                    break
                if self._is_due(monitor):
                    self.check_monitor_now(monitor)
            self._stop_event.wait(self.poll_interval)

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread:
            self._thread.join(timeout=2)
