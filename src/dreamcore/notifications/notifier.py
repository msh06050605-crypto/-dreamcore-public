"""Notification system for pipeline events."""

import logging
from dataclasses import dataclass

import httpx

logger = logging.getLogger("dreamcore")


@dataclass
class NotifierConfig:
    enabled: bool = True
    provider: str = "console"
    webhook_url: str | None = None


class Notifier:
    def __init__(self, config: NotifierConfig):
        self._config = config

    def alert_auth_expired(self, service_name: str) -> None:
        self._send(
            level="ERROR",
            message=f"[{service_name}] Authentication expired. Please refresh credentials in .env.",
        )

    def alert_pipeline_error(self, stage: str, error: Exception) -> None:
        self._send(
            level="ERROR",
            message=f"Pipeline failed at stage [{stage}]: {error}",
        )

    def notify_upload_complete(self, video_id: str, title: str) -> None:
        self._send(
            level="INFO",
            message=f"Upload complete: '{title}' → https://youtu.be/{video_id}",
        )

    def notify_health_check_failed(self, service_name: str, reason: str) -> None:
        self._send(
            level="WARNING",
            message=f"[{service_name}] Health check failed: {reason}",
        )

    def _send(self, level: str, message: str) -> None:
        if not self._config.enabled:
            return

        # Always log to console
        log_fn = getattr(logger, level.lower(), logger.info)
        log_fn("NOTIFICATION: %s", message)

        # Send to webhook if configured
        if self._config.provider == "discord_webhook" and self._config.webhook_url:
            self._send_discord(message)

    def _send_discord(self, message: str) -> None:
        try:
            httpx.post(
                self._config.webhook_url,  # type: ignore[arg-type]
                json={"content": f"🔔 DREAMCORE: {message}"},
                timeout=10.0,
            )
        except Exception as e:
            logger.warning("Failed to send Discord notification: %s", e)
