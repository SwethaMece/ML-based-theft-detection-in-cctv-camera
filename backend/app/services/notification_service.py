"""Optional Twilio delivery for critical, persistent detections.

No notification is attempted unless all Twilio settings and a registered phone
number are configured. This keeps local development and privacy-safe installs
working without a third-party messaging account.
"""
from __future__ import annotations

import httpx

from app.core.config import get_settings


async def notification_status(phone_number: str | None) -> dict[str, object]:
    settings = get_settings()
    sms_missing: list[str] = []
    call_missing: list[str] = []
    if not phone_number:
        sms_missing.append("Registered recipient phone number (E.164, for example +919876543210)")
    if not settings.twilio_account_sid:
        sms_missing.append("TWILIO_ACCOUNT_SID")
    if not settings.twilio_auth_token:
        sms_missing.append("TWILIO_AUTH_TOKEN")
    if not settings.twilio_from_number:
        sms_missing.append("TWILIO_FROM_NUMBER (an SMS/Voice-capable Twilio number)")
    call_url = settings.twilio_call_url or (f"{settings.public_base_url.rstrip('/')}{settings.api_prefix}/twilio/voice" if settings.public_base_url else "")
    if not call_url:
        call_missing.append("TWILIO_CALL_URL or PUBLIC_BASE_URL for critical phone calls")
    if sms_missing:
        return {"ready": False, "call_ready": False, "reason": "SMS setup incomplete", "missing": sms_missing + call_missing, "call_url": call_url}
    if call_missing:
        return {"ready": True, "call_ready": False, "reason": "SMS ready; critical calls need a public voice URL", "missing": call_missing, "call_url": call_url}
    return {"ready": True, "call_ready": True, "reason": "SMS and critical-call delivery are configured", "missing": [], "call_url": call_url}


async def notify_phone(*, phone_number: str | None, message: str, place_call: bool) -> dict[str, str | bool]:
    status = await notification_status(phone_number)
    if not status["ready"]:
        return {"sms_sent": False, "call_placed": False, "delivery_status": "not_configured", "delivery_detail": "; ".join(status.get("missing", [str(status["reason"])]))}
    settings = get_settings()
    endpoint = f"https://api.twilio.com/2010-04-01/Accounts/{settings.twilio_account_sid}"
    call_url = str(status["call_url"])
    result: dict[str, str | bool] = {"sms_sent": False, "call_placed": False, "delivery_status": "failed", "delivery_detail": "Provider request failed"}
    try:
        async with httpx.AsyncClient(timeout=12, auth=(settings.twilio_account_sid, settings.twilio_auth_token)) as client:
            sms = await client.post(f"{endpoint}/Messages.json", data={"To": phone_number, "From": settings.twilio_from_number, "Body": message})
            result["sms_sent"] = sms.is_success
            if not sms.is_success:
                result["delivery_detail"] = f"SMS provider returned HTTP {sms.status_code}"
            if place_call and bool(status.get("call_ready")):
                call = await client.post(f"{endpoint}/Calls.json", data={"To": phone_number, "From": settings.twilio_from_number, "Url": call_url})
                result["call_placed"] = call.is_success
            result["delivery_status"] = "delivered_to_provider" if result["sms_sent"] else "failed"
            if result["sms_sent"]:
                result["delivery_detail"] = "SMS accepted by delivery provider" if not place_call or result["call_placed"] else "SMS accepted; critical call needs TWILIO_CALL_URL or PUBLIC_BASE_URL"
    except httpx.HTTPError:
        result["delivery_detail"] = "Could not reach delivery provider"
    return result
