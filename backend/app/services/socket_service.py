from collections.abc import AsyncIterator

import socketio

from app.core.security import decode_access_token


sio = socketio.AsyncServer(async_mode="asgi", cors_allowed_origins="*")


@sio.event
async def connect(sid: str, _: dict, auth: dict | None) -> bool:
    """Keep realtime alerts private to the authenticated account."""
    try:
        token = str((auth or {}).get("token", ""))
        user_id = str(decode_access_token(token).get("sub", ""))
        if not user_id:
            return False
        await sio.enter_room(sid, f"user:{user_id}")
        return True
    except Exception:
        return False


async def emit_alert(payload: dict, owner_id: str) -> None:
    await sio.emit("alert", payload, room=f"user:{owner_id}")


async def emit_prediction(payload: dict) -> None:
    await sio.emit("prediction", payload, room=f"user:{payload['owner_id']}")


async def startup_socketio() -> AsyncIterator[None]:
    yield
