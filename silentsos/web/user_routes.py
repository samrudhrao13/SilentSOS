"""The user screen. It only ever learns: idle / checking / granted / not_recognised."""
import asyncio

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, StreamingResponse
from starlette.concurrency import run_in_threadpool

router = APIRouter()
NO_STORE = {"Cache-Control": "no-store"}


@router.get("/")
async def user_page(request: Request):
    return request.app.state.templates.TemplateResponse(request, "user.html", {})


@router.post("/api/verify/start")
async def verify_start(request: Request):
    started = request.app.state.engine.start_verify()
    return JSONResponse({"ok": started}, headers=NO_STORE)


@router.get("/api/verify/status")
async def verify_status(request: Request):
    return JSONResponse({"state": request.app.state.engine.verify_state}, headers=NO_STORE)


async def mjpeg(request: Request):
    engine = request.app.state.engine
    while not await request.is_disconnected():
        jpg = await run_in_threadpool(engine.preview_jpeg)
        if jpg:
            yield b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + jpg + b"\r\n"
        await asyncio.sleep(0.05)


def video_response(request: Request):
    return StreamingResponse(
        mjpeg(request), media_type="multipart/x-mixed-replace; boundary=frame", headers=NO_STORE
    )


@router.get("/video")
async def video(request: Request):
    return video_response(request)
