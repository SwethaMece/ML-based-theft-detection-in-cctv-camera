from datetime import datetime

from app.services.sensitivity_service import get_thresholds
from app.services.socket_service import emit_alert


async def trigger_alert_if_needed(*, label: str, confidence: float, threshold: float, camera_name: str) -> dict | None:
    normalized_label = label.lower().strip()
    high_risk_labels = {"theft", "fight"}
    medium_risk_labels = {"suspicious"}

    thresholds = get_thresholds(threshold)

    should_alert = False
    severity = "low"
    if confidence >= thresholds.global_threshold:
        should_alert = True
        severity = "high"
    elif normalized_label in high_risk_labels and confidence >= thresholds.high_risk_min:
        should_alert = True
        severity = "high"
    elif normalized_label in medium_risk_labels and confidence >= thresholds.medium_risk_min:
        should_alert = True
        severity = "medium"

    if not should_alert:
        return None

    now_local = datetime.now().astimezone()
    payload = {
        "type": "auto",
        "title": f"{label} detected",
        "camera_name": camera_name,
        "confidence": confidence,
        "severity": severity,
        "timestamp": now_local.isoformat(),
    }
    await emit_alert(payload)
    return payload
