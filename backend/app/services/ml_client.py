from datetime import datetime, timezone
from time import perf_counter

import httpx
from fastapi import UploadFile

from app.core.config import get_settings


class MLServiceClient:
    def __init__(self) -> None:
        self._client: httpx.AsyncClient | None = None

    async def startup(self) -> None:
        if self._client is None:
            self._client = httpx.AsyncClient(timeout=20.0)

    async def shutdown(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None

    async def predict_frame(self, file: UploadFile, camera_name: str) -> dict:
        settings = get_settings()
        content = await file.read()
        files = {"file": (file.filename or "frame.jpg", content, file.content_type or "image/jpeg")}
        if self._client is None:
            await self.startup()

        started = perf_counter()
        response = await self._client.post(
            f"{settings.ml_service_url}/infer-frame", files=files, data={"camera_name": camera_name}
        )
        elapsed_ms = (perf_counter() - started) * 1000.0
        response.raise_for_status()
        data = response.json()
        received_at = datetime.now(timezone.utc).isoformat()

        return {
            "label": data["label"],
            "confidence": float(data["confidence"]),
            "model_version": data.get("model_version", "unknown"),
            "predicted_at": data.get("predicted_at", received_at),
            "received_at": received_at,
            "inference_ms": round(float(data.get("inference_ms", elapsed_ms)), 2),
            "people_count": int(data.get("people_count", 0)),
            "behavior": str(data.get("behavior", "activity assessment unavailable")),
            "evidence": list(data.get("evidence", [])),
        }
