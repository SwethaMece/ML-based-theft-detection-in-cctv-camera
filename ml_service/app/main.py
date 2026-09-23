from time import perf_counter

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
import cv2
import numpy as np

from app.core.config import get_settings
from app.models.model import ContextualActivityModel

settings = get_settings()
app = FastAPI(title=settings.app_name)
model = ContextualActivityModel()


@app.get("/health")
async def health() -> dict:
    return {"status": "ok", "model_version": settings.model_version}


@app.post("/infer-frame")
async def infer_frame(file: UploadFile = File(...), camera_name: str = Form("default")) -> dict:
    if not (file.content_type or "").startswith("image/"):
        raise HTTPException(status_code=400, detail="Only image files are supported")

    content = await file.read()
    array = np.frombuffer(content, dtype=np.uint8)
    frame = cv2.imdecode(array, cv2.IMREAD_COLOR)
    if frame is None:
        raise HTTPException(status_code=400, detail="Invalid image payload")

    started = perf_counter()
    prediction = model.predict_from_frame(frame, camera_name)
    inference_ms = (perf_counter() - started) * 1000.0
    return {
        "label": prediction.label,
        "confidence": round(float(prediction.confidence), 4),
        "people_count": prediction.people_count,
        "behavior": prediction.behavior,
        "evidence": prediction.evidence,
        "model_version": settings.model_version,
        "inference_ms": round(inference_ms, 2),
    }
