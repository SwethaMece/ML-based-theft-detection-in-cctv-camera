from fastapi import FastAPI, File, HTTPException, UploadFile
import cv2
import numpy as np

from app.core.config import get_settings
from app.models.model import DummyCnnLstmModel

settings = get_settings()
app = FastAPI(title=settings.app_name)
model = DummyCnnLstmModel()


@app.get("/health")
async def health() -> dict:
    return {"status": "ok", "model_version": settings.model_version}


@app.post("/infer-frame")
async def infer_frame(file: UploadFile = File(...)) -> dict:
    if not (file.content_type or "").startswith("image/"):
        raise HTTPException(status_code=400, detail="Only image files are supported")

    content = await file.read()
    array = np.frombuffer(content, dtype=np.uint8)
    frame = cv2.imdecode(array, cv2.IMREAD_COLOR)
    if frame is None:
        raise HTTPException(status_code=400, detail="Invalid image payload")

    prediction = model.predict_from_frame(frame)
    return {
        "label": prediction.label,
        "confidence": round(float(prediction.confidence), 4),
        "model_version": settings.model_version,
    }
