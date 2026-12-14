"""Webhook notifications for Discord and Telegram."""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass
from typing import Optional

import requests

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class NotificationConfig:
    """Webhook settings read from environment."""

    discord_webhook_url: str = ""
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""

    @classmethod
    def from_env(cls) -> "NotificationConfig":
        return cls(
            discord_webhook_url=os.getenv("DISCORD_WEBHOOK_URL", "").strip(),
            telegram_bot_token=os.getenv("TELEGRAM_BOT_TOKEN", "").strip(),
            telegram_chat_id=os.getenv("TELEGRAM_CHAT_ID", "").strip(),
        )


class WebhookNotifier:
    """Dispatches DOWN and RECOVERED alerts to configured channels."""

    def __init__(self, config: Optional[NotificationConfig] = None) -> None:
        self.config = config or NotificationConfig.from_env()

    def notify(self, monitor_name: str, url: str, event_type: str, details: str) -> None:
        """Send alert to Discord and/or Telegram when a monitor changes state."""
        icon = "🔴" if event_type == "DOWN" else "🟢"
        text = f"{icon} **[{event_type}] {monitor_name}**\nURL: {url}\nDetails: {details}"

        if self.config.discord_webhook_url:
            try:
                requests.post(
                    self.config.discord_webhook_url,
                    json={"content": text},
                    timeout=6,
                )
            except Exception as exc:
                logger.warning("Discord webhook failed: %s", exc)

        if self.config.telegram_bot_token and self.config.telegram_chat_id:
            try:
                tg_url = f"https://api.telegram.org/bot{self.config.telegram_bot_token}/sendMessage"
                requests.post(
                    tg_url,
                    json={
                        "chat_id": self.config.telegram_chat_id,
                        "text": f"{icon} [{event_type}] {monitor_name}\nURL: {url}\nDetails: {details}",
                    },
                    timeout=6,
                )
            except Exception as exc:
                logger.warning("Telegram webhook failed: %s", exc)
