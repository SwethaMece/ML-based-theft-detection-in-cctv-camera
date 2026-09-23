from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import socketio

from app.api.auth_routes import router as auth_router
from app.api.routes import ml_client, router as detection_router
from app.core.config import get_settings
from app.db.mongo import close_mongo_connection, connect_to_mongo
from app.services.socket_service import sio


@asynccontextmanager
async def lifespan(_: FastAPI):
    await connect_to_mongo()
    await ml_client.startup()
    yield
    await ml_client.shutdown()
    await close_mongo_connection()


settings = get_settings()
api = FastAPI(title=settings.app_name, lifespan=lifespan)
allow_origin_regex = r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$" if settings.app_env != "production" else None
api.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in settings.cors_origins.split(",")],
    allow_origin_regex=allow_origin_regex,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@api.get("/health")
async def health() -> dict:
    return {"status": "ok"}


api.include_router(detection_router, prefix=settings.api_prefix)
api.include_router(auth_router, prefix=settings.api_prefix)
app = socketio.ASGIApp(sio, other_asgi_app=api)
