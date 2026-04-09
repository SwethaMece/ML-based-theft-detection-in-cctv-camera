from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile

from app.api.deps import get_current_user
from app.api.schemas import ManualAlertRequest, SensitivityRequest
from app.core.config import get_settings
from app.db.repositories import DetectionLogRepository
from app.services.alert_service import trigger_alert_if_needed
from app.services.ml_client import MLServiceClient
from app.services.sensitivity_service import get_sensitivity_level, set_sensitivity_level
from app.services.socket_service import emit_alert, emit_prediction

router = APIRouter(tags=["detections"])
repo = DetectionLogRepository()
ml_client = MLServiceClient()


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

    prediction = await ml_client.predict_frame(file)
    payload = {
        "label": prediction["label"],
        "confidence": prediction["confidence"],
        "model_version": prediction["model_version"],
        "source": "live_camera",
        "camera_name": camera,
        "owner_id": current_user["_id"],
    }
    saved = await repo.create(payload)
    await emit_prediction(saved)

    settings = get_settings()
    alert = await trigger_alert_if_needed(
        label=prediction["label"],
        confidence=prediction["confidence"],
        threshold=settings.alert_confidence_threshold,
        camera_name=camera,
    )

    return {"prediction": saved, "alert": alert}


@router.get("/logs")
async def get_logs(limit: int = 50, current_user: dict = Depends(get_current_user)) -> dict:
    logs = await repo.list_recent(limit=limit, owner_id=current_user["_id"])
    return {"items": logs}


@router.post("/alert")
async def manual_alert(request: ManualAlertRequest, _: dict = Depends(get_current_user)) -> dict:
    payload = {
        "type": "manual",
        "title": request.message,
        "severity": request.severity,
    }
    await emit_alert(payload)
    return {"status": "sent", "alert": payload}


@router.get("/sensitivity")
async def get_sensitivity(_: dict = Depends(get_current_user)) -> dict:
    return {"level": get_sensitivity_level()}


@router.post("/sensitivity")
async def set_sensitivity(request: SensitivityRequest, _: dict = Depends(get_current_user)) -> dict:
    level = set_sensitivity_level(request.level)  # type: ignore[arg-type]
    return {"status": "updated", "level": level}
