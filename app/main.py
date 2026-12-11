"""
app/main.py

FastAPI entry point.

Security model
--------------
* ``/telegram/webhook``   — must carry Telegram's secret token header
                            (TELEGRAM_WEBHOOK_SECRET), see app/core/security.py.
* ``/expert/*``           — X-API-Key == EXPERT_API_KEY (Streamlit dashboard).
* ``/chat``, ``/chat/image``, ``/voice``, ``/context``, ``/firebase-test``,
  ``/weather-test``       — X-API-Key == ADMIN_API_KEY (testing / internal use).
* ``/``, ``/health``      — public.

Endpoints whose key is not configured return 503 instead of being left open.
"""

import logging
import os
from contextlib import asynccontextmanager
from typing import Any, Dict, Optional

import httpx
from fastapi import Depends, FastAPI, File, Form, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from app.api.expert import router as expert_router
from app.api.telegram import router as telegram_router
from app.api.voice import router as voice_router
from app.core.exceptions import KrishiKalyanException, ValidationException
from app.core.security import require_admin_key, require_expert_key
from app.core.uploads import save_upload
from app.database.firestore import firestore_service
from app.engine.context_builder import context_builder
from app.engine.decision_engine import decision_engine

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    await register_telegram_webhook()
    yield


app = FastAPI(
    lifespan=lifespan,
    title="Krishi Kalyan Backend",
    version="1.1.0",
    description="Farmer advisory backend using FastAPI, Firestore, Gemini, and tool execution.",
)

UPLOAD_FOLDER = os.getenv("UPLOAD_FOLDER", "uploads")


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=4000)
    user_id: Optional[str] = Field(default="demo_user", min_length=1, max_length=128)


# ---------------------------------------------------------------------------
# Startup — register the Telegram webhook
# ---------------------------------------------------------------------------


async def register_telegram_webhook() -> None:
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    base_url = os.getenv("BASE_URL")
    secret = os.getenv("TELEGRAM_WEBHOOK_SECRET")

    if not (token and base_url and secret):
        # Local development and tests run without Telegram; the webhook endpoint
        # stays disabled (503) until TELEGRAM_WEBHOOK_SECRET is set.
        logger.warning(
            "Telegram webhook not registered: set TELEGRAM_BOT_TOKEN, BASE_URL and TELEGRAM_WEBHOOK_SECRET"
        )
        return

    webhook_url = f"{base_url.rstrip('/')}/telegram/webhook"
    async with httpx.AsyncClient(timeout=15) as client:
        await client.get(
            f"https://api.telegram.org/bot{token}/deleteWebhook",
            params={"drop_pending_updates": True},
        )
        response = await client.get(
            f"https://api.telegram.org/bot{token}/setWebhook",
            params={"url": webhook_url, "secret_token": secret},
        )
    logger.info("Telegram setWebhook status=%s ok=%s", response.status_code, response.json().get("ok"))


# ---------------------------------------------------------------------------
# Response helpers
# ---------------------------------------------------------------------------


def success_response(data: Any) -> Dict[str, Any]:
    return {"success": True, "data": data}


def failure_response(exception: KrishiKalyanException) -> Dict[str, Any]:
    return {"success": False, "error": exception.to_error_response()}


# ---------------------------------------------------------------------------
# Exception handlers
# ---------------------------------------------------------------------------


@app.exception_handler(KrishiKalyanException)
async def krishi_exception_handler(request: Request, exc: KrishiKalyanException) -> JSONResponse:
    logger.error(
        "Handled application exception path=%s code=%s message=%s",
        request.url.path,
        exc.error_code,
        exc.message,
    )
    return JSONResponse(status_code=exc.status_code, content=failure_response(exc))


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    errors = [{"loc": list(e.get("loc", [])), "msg": e.get("msg", "")} for e in exc.errors()]
    validation_error = ValidationException(message="Request validation failed", details={"errors": errors})
    logger.warning("Request validation failed path=%s errors=%s", request.url.path, errors)
    return JSONResponse(status_code=validation_error.status_code, content=failure_response(validation_error))


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unhandled exception path=%s", request.url.path)
    internal_error = KrishiKalyanException(
        message="Internal server error",
        details={"type": exc.__class__.__name__},
    )
    return JSONResponse(status_code=internal_error.status_code, content=failure_response(internal_error))


# ---------------------------------------------------------------------------
# Public routes
# ---------------------------------------------------------------------------


@app.get("/")
async def root() -> Dict[str, Any]:
    return success_response({"project": "Krishi Kalyan", "status": "Running"})


@app.get("/health")
async def health() -> Dict[str, Any]:
    return success_response({"status": "ok", "service": "krishi-kalyan-backend"})


# ---------------------------------------------------------------------------
# Admin-key routes (testing / internal)
# ---------------------------------------------------------------------------


@app.get("/context/{user_id}", dependencies=[Depends(require_admin_key)])
def get_context(user_id: str) -> Dict[str, Any]:
    return success_response(context_builder.build(user_id=user_id))


@app.get("/firebase-test/{user_id}", dependencies=[Depends(require_admin_key)])
def firebase_test(user_id: str) -> Dict[str, Any]:
    return success_response(firestore_service.get_user(user_id=user_id))


@app.post("/chat", dependencies=[Depends(require_admin_key)])
def chat(request: ChatRequest) -> Dict[str, Any]:
    user_id = request.user_id or "demo_user"
    response, _context = decision_engine.process(user_id=user_id, message=request.message.strip())
    return success_response({"user_id": user_id, "response": response})


@app.post("/chat/image", dependencies=[Depends(require_admin_key)])
def chat_with_image(
    file: UploadFile = File(...),
    message: str = Form(""),
    user_id: str = Form("demo_user"),
) -> Dict[str, Any]:
    # The client filename is never used as a path (prevents path traversal).
    image_path = save_upload(file.file, file.filename, UPLOAD_FOLDER)
    try:
        response, _context = decision_engine.process(
            user_id=user_id,
            message=message,
            image_path=image_path,
        )
    finally:
        os.remove(image_path)
    return success_response({"user_id": user_id, "response": response})


@app.get("/weather-test", dependencies=[Depends(require_admin_key)])
def weather_test(district: str = "Karimnagar") -> Dict[str, Any]:
    from app.services.weather.service import weather_service

    return success_response(weather_service.get_current_weather(district).model_dump(mode="json"))


# ---------------------------------------------------------------------------
# Routers
# ---------------------------------------------------------------------------

app.include_router(voice_router, tags=["Voice"], dependencies=[Depends(require_admin_key)])
app.include_router(telegram_router)  # verifies the Telegram secret token itself
app.include_router(expert_router, dependencies=[Depends(require_expert_key)])
