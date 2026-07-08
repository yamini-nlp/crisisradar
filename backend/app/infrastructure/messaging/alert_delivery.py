import asyncio
import json

import httpx

from app.core.config import settings
from app.core.logging import get_logger
from app.domain.entities.crisis_event import Alert, SeverityLevel

logger = get_logger(__name__)

SEVERITY_EMOJI = {
    SeverityLevel.CRITICAL: "🔴",
    SeverityLevel.HIGH: "🟠",
    SeverityLevel.MEDIUM: "🟡",
    SeverityLevel.LOW: "🟢",
    SeverityLevel.MINIMAL: "⚪",
}

SEVERITY_COLOR = {
    SeverityLevel.CRITICAL: "#ef4444",
    SeverityLevel.HIGH: "#f97316",
    SeverityLevel.MEDIUM: "#eab308",
    SeverityLevel.LOW: "#22c55e",
    SeverityLevel.MINIMAL: "#6b7280",
}


class AlertDeliveryService:
    def __init__(self):
        self._http_client: httpx.AsyncClient | None = None

    async def __aenter__(self):
        self._http_client = httpx.AsyncClient(timeout=15.0)
        return self

    async def __aexit__(self, *args):
        if self._http_client:
            await self._http_client.aclose()

    async def deliver(self, alert: Alert, channels: list[str]) -> dict[str, bool]:
        results: dict[str, bool] = {}
        tasks = []

        severity = (
            SeverityLevel(alert.severity) if isinstance(alert.severity, str) else alert.severity
        )

        for channel in channels:
            if channel == "email":
                tasks.append(("email", self._send_email(alert, severity)))
            elif channel == "webhook":
                tasks.append(("webhook", self._send_webhook(alert, severity)))
            elif channel == "slack":
                tasks.append(("slack", self._send_slack(alert, severity)))

        for channel_name, coro in tasks:
            try:
                success = await coro
                results[channel_name] = success
            except Exception as exc:
                logger.error(
                    "alert_delivery_failed",
                    channel=channel_name,
                    alert_id=str(alert.id),
                    error=str(exc),
                )
                results[channel_name] = False

        return results

    async def _send_email(self, alert: Alert, severity: SeverityLevel) -> bool:
        if not settings.SMTP_HOST or not settings.SMTP_USER:
            logger.debug("email_skipped_no_smtp_config")
            return False

        try:
            from email.mime.multipart import MIMEMultipart
            from email.mime.text import MIMEText

            msg = MIMEMultipart("alternative")
            msg["Subject"] = f"[CrisisRadar {severity.value.upper()}] {alert.title}"
            msg["From"] = settings.ALERT_FROM_EMAIL
            msg["To"] = ", ".join(["alerts@example.com"])

            text_body = f"""
CrisisRadar Alert
=================
Severity: {severity.value.upper()}
Title: {alert.title}
Message: {alert.message}
Triggered: {alert.triggered_at}

Reasoning: {json.dumps(alert.reasoning, indent=2)}

View dashboard: http://localhost:3000
            """.strip()

            html_body = f"""
<html><body style="font-family: Arial, sans-serif; background: #0d1525; color: #e2eaff; padding: 20px;">
<div style="max-width: 600px; margin: 0 auto; background: #111d30; border: 1px solid rgba(56,100,180,0.3); border-radius: 8px; padding: 24px;">
  <div style="display: flex; align-items: center; margin-bottom: 16px;">
    <span style="font-size: 24px; margin-right: 12px;">{SEVERITY_EMOJI.get(severity, "⚠️")}</span>
    <h1 style="margin: 0; font-size: 18px; color: {SEVERITY_COLOR.get(severity, "#ffffff")};">
      {alert.title}
    </h1>
  </div>
  <p style="color: #7a8db5; margin-bottom: 16px;">{alert.message}</p>
  <div style="background: #0d1525; border-radius: 4px; padding: 12px; font-family: monospace; font-size: 12px; color: #7a8db5;">
    <strong>Severity:</strong> {severity.value.upper()}<br/>
    <strong>Triggered:</strong> {alert.triggered_at}<br/>
    <strong>Alert ID:</strong> {alert.id}
  </div>
  <div style="margin-top: 20px;">
    <a href="http://localhost:3000" style="background: #2563ff; color: white; padding: 10px 20px; border-radius: 4px; text-decoration: none; font-weight: bold;">
      View Dashboard
    </a>
  </div>
</div>
</body></html>
            """.strip()

            msg.attach(MIMEText(text_body, "plain"))
            msg.attach(MIMEText(html_body, "html"))

            loop = asyncio.get_event_loop()
            await loop.run_in_executor(None, self._send_smtp, msg)
            logger.info("email_alert_sent", alert_id=str(alert.id))
            return True

        except Exception as exc:
            logger.error("email_send_failed", error=str(exc))
            return False

    def _send_smtp(self, msg) -> None:
        import smtplib

        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT) as server:
            server.ehlo()
            server.starttls()
            server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            server.send_message(msg)

    async def _send_webhook(self, alert: Alert, severity: SeverityLevel) -> bool:
        if not self._http_client:
            return False

        payload = {
            "alert_id": str(alert.id),
            "title": alert.title,
            "message": alert.message,
            "severity": severity.value,
            "triggered_at": alert.triggered_at.isoformat()
            if hasattr(alert.triggered_at, "isoformat")
            else str(alert.triggered_at),
            "event_id": str(alert.event_id) if alert.event_id else None,
            "reasoning": alert.reasoning,
            "source": "crisisradar",
        }

        webhook_url = getattr(alert, "webhook_url", None)
        if not webhook_url:
            logger.debug("webhook_skipped_no_url")
            return False

        try:
            response = await self._http_client.post(
                webhook_url,
                json=payload,
                headers={"Content-Type": "application/json", "X-CrisisRadar-Alert": "true"},
            )
            response.raise_for_status()
            logger.info("webhook_alert_sent", alert_id=str(alert.id), status=response.status_code)
            return True
        except Exception as exc:
            logger.error("webhook_send_failed", error=str(exc))
            return False

    async def _send_slack(self, alert: Alert, severity: SeverityLevel) -> bool:
        if not settings.SLACK_WEBHOOK_URL or not self._http_client:
            logger.debug("slack_skipped_no_webhook_url")
            return False

        color = SEVERITY_COLOR.get(severity, "#6b7280")
        emoji = SEVERITY_EMOJI.get(severity, "⚠️")

        payload = {
            "attachments": [
                {
                    "color": color,
                    "blocks": [
                        {
                            "type": "header",
                            "text": {
                                "type": "plain_text",
                                "text": f"{emoji} {alert.title}",
                                "emoji": True,
                            },
                        },
                        {
                            "type": "section",
                            "text": {"type": "mrkdwn", "text": alert.message},
                        },
                        {
                            "type": "context",
                            "elements": [
                                {"type": "mrkdwn", "text": f"*Severity:* {severity.value.upper()}"},
                                {"type": "mrkdwn", "text": f"*Alert ID:* `{alert.id}`"},
                                {"type": "mrkdwn", "text": f"*Time:* {alert.triggered_at}"},
                            ],
                        },
                        {
                            "type": "actions",
                            "elements": [
                                {
                                    "type": "button",
                                    "text": {"type": "plain_text", "text": "View Dashboard"},
                                    "url": "http://localhost:3000",
                                    "style": "primary",
                                }
                            ],
                        },
                    ],
                }
            ]
        }

        try:
            response = await self._http_client.post(settings.SLACK_WEBHOOK_URL, json=payload)
            response.raise_for_status()
            logger.info("slack_alert_sent", alert_id=str(alert.id))
            return True
        except Exception as exc:
            logger.error("slack_send_failed", error=str(exc))
            return False
