"""
Request authentication helpers.

Two shared secrets, both read from the environment:

* ``ADMIN_API_KEY``  — protects internal/debug endpoints and the direct chat API
                       (``/chat``, ``/chat/image``, ``/voice``, ``/context``, ...).
* ``EXPERT_API_KEY`` — protects the expert escalation API used by the Streamlit
                       dashboard (``/expert/tickets``, ``/expert/reply``).

Clients send the key in the ``X-API-Key`` header. If a key is not configured the
endpoints it protects are disabled (HTTP 503) instead of being left open.

``TELEGRAM_WEBHOOK_SECRET`` is passed to Telegram's ``setWebhook`` and every
webhook request must echo it in ``X-Telegram-Bot-Api-Secret-Token``.
"""

import hmac
import os
from typing import Optional

from fastapi import Header, Request

from app.core.exceptions import AuthenticationException, ServiceNotConfiguredException


def _check(expected: Optional[str], provided: Optional[str], name: str) -> None:
    if not expected:
        raise ServiceNotConfiguredException(
            message=f"{name} is not set; this endpoint is disabled",
            details={"setting": name},
        )
    if not provided or not hmac.compare_digest(provided.encode(), expected.encode()):
        raise AuthenticationException()


def require_admin_key(x_api_key: Optional[str] = Header(default=None)) -> None:
    _check(os.getenv("ADMIN_API_KEY"), x_api_key, "ADMIN_API_KEY")


def require_expert_key(x_api_key: Optional[str] = Header(default=None)) -> None:
    _check(os.getenv("EXPERT_API_KEY"), x_api_key, "EXPERT_API_KEY")


def verify_telegram_secret(request: Request) -> None:
    provided = request.headers.get("X-Telegram-Bot-Api-Secret-Token")
    _check(os.getenv("TELEGRAM_WEBHOOK_SECRET"), provided, "TELEGRAM_WEBHOOK_SECRET")
