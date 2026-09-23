"""Telegram Bot API delivery for verified security alerts."""
from __future__ import annotations

import httpx

from app.core.config import get_settings


async def telegram_status(chat_id: str | None) -> dict[str, object]:
    missing: list[str] = []
    settings = get_settings()
    if not settings.telegram_bot_token:
        missing.append("TELEGRAM_BOT_TOKEN")
    if not chat_id:
        missing.append("Registered Telegram chat ID")
    if missing:
        return {"ready": False, "reason": "Telegram setup incomplete", "missing": missing}
    return {"ready": True, "reason": "Telegram alerts are ready", "missing": []}


async def notify_telegram(*, chat_id: str | None, message: str) -> dict[str, str | bool]:
    status = await telegram_status(chat_id)
    if not status["ready"]:
        return {"telegram_sent": False, "delivery_status": "not_configured", "delivery_detail": "; ".join(status["missing"])}
    settings = get_settings()
    try:
        async with httpx.AsyncClient(timeout=12) as client:
            response = await client.post(
                f"https://api.telegram.org/bot{settings.telegram_bot_token}/sendMessage",
                json={"chat_id": chat_id, "text": message, "disable_web_page_preview": True},
            )
        if response.is_success and response.json().get("ok"):
            return {"telegram_sent": True, "delivery_status": "delivered_to_provider", "delivery_detail": "Telegram accepted the alert"}
        return {"telegram_sent": False, "delivery_status": "failed", "delivery_detail": "Telegram rejected the chat ID or bot token"}
    except httpx.HTTPError:
        return {"telegram_sent": False, "delivery_status": "failed", "delivery_detail": "Could not reach the Telegram Bot API"}
