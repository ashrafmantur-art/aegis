"""
app/services/email_service.py
==============================
Minimal email-sending abstraction. Two backends, chosen automatically:

  * SMTP  -- used when SMTP_HOST is set in the environment. Real delivery
             via smtplib + a TLS connection, no third-party email API
             dependency.
  * console -- used otherwise (the out-of-the-box dev experience). Logs
             the email instead of sending it, so nothing silently
             disappears and the rest of the app doesn't need to know or
             care which backend is active.

This mirrors the same "degrade gracefully, tell the truth about which
mode you're in" pattern used throughout the app (pefile/lief/magic/yara
optional imports, the ML heuristic fallback, etc.) rather than pretending
email delivery works when nothing is configured.
"""

from __future__ import annotations

import logging
import smtplib
from email.message import EmailMessage
from typing import TYPE_CHECKING

from app.core.config import settings

if TYPE_CHECKING:
    from app.models.scan import ScanResult

logger = logging.getLogger("aegis.email")


def _send_via_smtp(to: str, subject: str, body: str) -> None:
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = settings.SMTP_FROM_ADDRESS
    msg["To"] = to
    msg.set_content(body)

    with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10) as server:
        if settings.SMTP_USE_TLS:
            server.starttls()
        if settings.SMTP_USERNAME:
            server.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
        server.send_message(msg)


def _send_via_console(to: str, subject: str, body: str) -> None:
    logger.info(
        "\n--- EMAIL (console backend -- set SMTP_HOST to send for real) ---\n"
        "To:      %s\n"
        "Subject: %s\n\n%s\n"
        "-------------------------------------------------------------------",
        to,
        subject,
        body,
    )


def send_email(to: str, subject: str, body: str) -> None:
    if settings.SMTP_HOST:
        _send_via_smtp(to, subject, body)
    else:
        _send_via_console(to, subject, body)


def send_password_reset_email(to: str, reset_url: str) -> None:
    send_email(
        to=to,
        subject="Reset your AI Based Malware Detection password",
        body=(
            "We received a request to reset your AI Based Malware Detection password.\n\n"
            f"Reset it here (valid for 30 minutes): {reset_url}\n\n"
            "If you didn't request this, you can safely ignore this email."
        ),
    )


def send_scan_complete_notification(scan: "ScanResult") -> None:
    """Fires for high/critical-risk completed scans (see scan_pipeline.run_analysis).
    Best-effort -- notification delivery never affects the scan result."""
    owner = scan.owner  # SQLAlchemy relationship; lazy-loads within the same session
    if owner is None or not owner.email:
        return
    send_email(
        to=owner.email,
        subject=f"AI Based Malware Detection: {scan.risk_level.upper()} risk detected in {scan.file_name}",
        body=(
            f"File: {scan.file_name}\n"
            f"Risk level: {scan.risk_level}\n"
            f"Predicted family: {scan.predicted_family}\n"
            f"Confidence: {scan.confidence_score}\n\n"
            f"View the full report at {settings.FRONTEND_URL}/dashboard/results/{scan.id}"
        ),
    )
