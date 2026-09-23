from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import Response

from app.api.deps import get_current_user
from app.api.schemas import ManualAlertRequest, SensitivityRequest
from app.services.telegram_service import telegram_status, notify_telegram
from app.core.config import get_settings
from app.db.repositories import DetectionLogRepository
from app.services.alert_service import trigger_alert_if_needed
from app.services.detection_service import DetectionStabilizer
from app.services.ml_client import MLServiceClient
from app.services.sensitivity_service import get_sensitivity_level, set_sensitivity_level
from app.services.socket_service import emit_alert, emit_prediction

router = APIRouter(tags=["detections"])
repo = DetectionLogRepository()
ml_client = MLServiceClient()
stabilizer = DetectionStabilizer()


@router.post("/predict-frame")
async def predict_frame(
    file: UploadFile = File(...),
    camera_name: str = Form(""),
    current_user: dict = Depends(get_current_user),
) -> dict:
    if not (file.content_type or "").startswith("image/"):
        raise HTTPException(status_code=400, detail="Only image uploads are supported")

    camera = camera_name.strip()
    user_cameras = [str(x).strip() for x in current_user.get("cameras", []) if str(x).strip()]
    if not user_cameras:
        fallback = str(current_user.get("camera_type", "Default Camera")).strip()
        user_cameras = [fallback or "Default Camera"]

    if not camera:
        camera = user_cameras[0]
    elif camera not in user_cameras:
        raise HTTPException(status_code=400, detail="Unknown camera name")

    raw_prediction = await ml_client.predict_frame(file, camera)
    prediction = stabilizer.stabilize(camera_name=camera, prediction=raw_prediction)
    payload = {
        "label": prediction["label"],
        "confidence": prediction["confidence"],
        "model_version": prediction["model_version"],
        "source": "live_camera",
        "camera_name": camera,
        "owner_id": current_user["_id"],
        "created_at": prediction["event_at"],
        "predicted_at": prediction["predicted_at"],
        "inference_ms": prediction["inference_ms"],
        "frames_considered": prediction["frames_considered"],
        "streak_count": prediction["streak_count"],
        "people_count": raw_prediction["people_count"],
        "behavior": raw_prediction["behavior"],
        "evidence": raw_prediction["evidence"],
        "suspicious_duration_seconds": prediction["suspicious_duration_seconds"],
    }
    saved = await repo.create(payload)
    await emit_prediction(saved)

    settings = get_settings()
    alert = await trigger_alert_if_needed(
        label=prediction["label"],
        confidence=prediction["confidence"],
        threshold=settings.alert_confidence_threshold,
        camera_name=camera,
        event_at=prediction["event_at"],
        suspicious_duration_seconds=prediction["suspicious_duration_seconds"],
        phone_number=current_user.get("phone_number"),
        telegram_chat_id=current_user.get("telegram_chat_id"),
        owner_id=current_user["_id"],
    )

    return {"prediction": saved, "alert": alert}


@router.get("/logs")
async def get_logs(limit: int = 50, current_user: dict = Depends(get_current_user)) -> dict:
    logs = await repo.list_recent(limit=limit, owner_id=current_user["_id"])
    return {"items": logs}


@router.post("/alert")
async def manual_alert(request: ManualAlertRequest, current_user: dict = Depends(get_current_user)) -> dict:
    payload = {
        "type": "manual",
        "title": request.message,
        "severity": request.severity,
    }
    await emit_alert(payload, current_user["_id"])
    return {"status": "sent", "alert": payload}


@router.get("/notification-status")
async def get_notification_status(current_user: dict = Depends(get_current_user)) -> dict:
    return await telegram_status(current_user.get("telegram_chat_id"))


@router.post("/test-notification")
async def test_notification(current_user: dict = Depends(get_current_user)) -> dict:
    return await notify_telegram(chat_id=current_user.get("telegram_chat_id"), message="✅ Theft Detection: this is a test of your Telegram security alerts.")


@router.api_route("/twilio/voice", methods=["GET", "POST"], include_in_schema=False)
async def twilio_voice_response() -> Response:
    """Public TwiML instruction fetched by Twilio when a critical call is answered."""
    twiml = "<?xml version=\"1.0\" encoding=\"UTF-8\"?><Response><Say voice=\"alice\">Critical security alert. Suspicious activity has persisted at your monitored location. Please check the Sentinel security dashboard immediately.</Say></Response>"
    return Response(content=twiml, media_type="application/xml")


@router.get("/sensitivity")
async def get_sensitivity(_: dict = Depends(get_current_user)) -> dict:
    return {"level": get_sensitivity_level()}


@router.post("/sensitivity")
async def set_sensitivity(request: SensitivityRequest, _: dict = Depends(get_current_user)) -> dict:
    level = set_sensitivity_level(request.level)  # type: ignore[arg-type]
    return {"status": "updated", "level": level}
