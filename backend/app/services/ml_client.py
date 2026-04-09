from datetime import datetime, timezone

import httpx
from fastapi import UploadFile

from app.core.config import get_settings


class MLServiceClient:
    async def predict_frame(self, file: UploadFile) -> dict:
        settings = get_settings()
        content = await file.read()
        files = {"file": (file.filename or "frame.jpg", content, file.content_type or "image/jpeg")}
        async with httpx.AsyncClient(timeout=20.0) as client:
            response = await client.post(f"{settings.ml_service_url}/infer-frame", files=files)
            response.raise_for_status()
            data = response.json()

        return {
            "label": data["label"],
            "confidence": float(data["confidence"]),
            "model_version": data.get("model_version", "unknown"),
            "predicted_at": datetime.now(timezone.utc).isoformat(),
        }
