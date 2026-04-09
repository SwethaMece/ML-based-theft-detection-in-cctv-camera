from collections.abc import AsyncIterator

import socketio


sio = socketio.AsyncServer(async_mode="asgi", cors_allowed_origins="*")


async def emit_alert(payload: dict) -> None:
    await sio.emit("alert", payload)


async def emit_prediction(payload: dict) -> None:
    await sio.emit("prediction", payload)


async def startup_socketio() -> AsyncIterator[None]:
    yield
