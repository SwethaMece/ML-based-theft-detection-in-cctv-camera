from datetime import datetime, timezone

from app.core.config import get_settings
from app.services.sensitivity_service import get_thresholds
from app.services.socket_service import emit_alert
from app.services.notification_service import notify_phone
from app.services.telegram_service import notify_telegram

_alert_last_sent: dict[tuple[str, str], datetime] = {}


async def trigger_alert_if_needed(
    *,
    label: str,
    confidence: float,
    threshold: float,
    camera_name: str,
    event_at: str | None = None,
    suspicious_duration_seconds: int = 0,
    phone_number: str | None = None,
    telegram_chat_id: str | None = None,
    owner_id: str = "",
) -> dict | None:
    normalized_label = label.lower().strip()
    high_risk_labels = {"theft", "fight"}
    medium_risk_labels = {"suspicious"}

    thresholds = get_thresholds(threshold)

    should_alert = False
    severity = "low"
    prolonged = False
    if confidence >= thresholds.global_threshold:
        should_alert = True
        severity = "high"
    elif normalized_label in high_risk_labels and confidence >= thresholds.high_risk_min:
        should_alert = True
        severity = "high"
    elif normalized_label in medium_risk_labels and confidence >= thresholds.medium_risk_min:
        should_alert = True
        severity = "medium"

    settings = get_settings()
    if normalized_label in (high_risk_labels | medium_risk_labels) and suspicious_duration_seconds >= settings.prolonged_suspicion_minutes * 60:
        should_alert, severity, prolonged = True, "critical", True

    if not should_alert:
        return None

    event_dt = datetime.now(timezone.utc)
    if event_at:
        try:
            event_dt = datetime.fromisoformat(event_at.replace("Z", "+00:00")).astimezone(timezone.utc)
        except ValueError:
            event_dt = datetime.now(timezone.utc)

    # Critical delivery has an independent cooldown from ordinary dashboard alerts.
    alert_key = (camera_name, "critical" if prolonged else normalized_label)
    last_sent = _alert_last_sent.get(alert_key)
    if last_sent is not None and (event_dt - last_sent).total_seconds() < settings.alert_cooldown_seconds:
        return None

    _alert_last_sent[alert_key] = event_dt
    now_local = event_dt.astimezone()
    payload = {
        "type": "auto",
        "title": f"{label} detected",
        "camera_name": camera_name,
        "confidence": confidence,
        "severity": severity,
        "timestamp": now_local.isoformat(),
        "duration_seconds": suspicious_duration_seconds,
        "prolonged": prolonged,
    }
    message = f"🚨 Security alert\n{label.title()} detected at {camera_name}\nConfidence: {round(confidence * 100)}%\nDuration: {max(0, suspicious_duration_seconds // 60)} min\nSeverity: {severity.title()}"
    delivery = await notify_telegram(chat_id=telegram_chat_id, message=message)
    # Phone calls stay available only for critical events when Twilio is configured.
    if severity == "critical":
        delivery.update(await notify_phone(phone_number=phone_number, message=message, place_call=True))
    payload.update(delivery)
    if owner_id:
        await emit_alert(payload, owner_id)
    return payload
