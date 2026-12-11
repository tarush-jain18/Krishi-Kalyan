"""Regression tests for KK-1 (path traversal), KK-2 (unauthenticated endpoints)
and KK-3 (unauthenticated Telegram webhook)."""

import io
import os

import pytest

from app.core.exceptions import ValidationException
from app.core.uploads import safe_extension, save_upload


# ---------------------------------------------------------------- uploads (KK-1)


def test_upload_ignores_client_path(tmp_path):
    target_dir = tmp_path / "uploads"
    path = save_upload(io.BytesIO(b"\x89PNG data"), "../../app/main.png", str(target_dir))
    assert os.path.dirname(path) == str(target_dir)
    assert os.path.basename(path) != "main.png"
    assert not (tmp_path / "app").exists()


@pytest.mark.parametrize("name", ["evil.py", "photo", "", None, "x.png.exe", "../../etc/passwd"])
def test_upload_rejects_disallowed_extensions(name):
    with pytest.raises(ValidationException):
        safe_extension(name, {".png", ".jpg"})


def test_upload_accepts_case_insensitive_extension():
    assert safe_extension("Leaf.JPG", {".jpg"}) == ".jpg"


def test_upload_enforces_size_limit(tmp_path):
    with pytest.raises(ValidationException):
        save_upload(io.BytesIO(b"x" * 11), "a.png", str(tmp_path), max_bytes=10)
    assert list(tmp_path.iterdir()) == []


def test_upload_rejects_empty_file(tmp_path):
    with pytest.raises(ValidationException):
        save_upload(io.BytesIO(b""), "a.png", str(tmp_path))
    assert list(tmp_path.iterdir()) == []


def test_chat_image_endpoint_stores_under_random_name(client, keys, monkeypatch, tmp_path):
    import app.main as main

    seen = {}

    def fake_process(user_id, message, image_path=None):
        seen["path"] = image_path
        seen["message"] = message
        assert os.path.exists(image_path)
        return "ok", {}

    monkeypatch.setattr(main, "UPLOAD_FOLDER", str(tmp_path))
    monkeypatch.setattr(main.decision_engine, "process", fake_process)

    r = client.post(
        "/chat/image",
        files={"file": ("../../app/main.jpg", b"\xff\xd8 fake jpeg", "image/jpeg")},
        headers={"X-API-Key": keys.admin},
    )
    assert r.status_code == 200, r.text
    assert os.path.dirname(seen["path"]) == str(tmp_path)
    assert not os.path.exists(seen["path"])  # cleaned up after processing


# ---------------------------------------------------------------- API keys (KK-2)

ADMIN_ROUTES = [
    ("get", "/context/u1", None),
    ("get", "/firebase-test/u1", None),
    ("post", "/chat", {"message": "hello"}),
    ("get", "/weather-test", None),
]


@pytest.mark.parametrize("method,path,body", ADMIN_ROUTES)
def test_admin_routes_require_key(client, keys, method, path, body):
    r = getattr(client, method)(path, json=body) if body else getattr(client, method)(path)
    assert r.status_code == 401
    r = (
        getattr(client, method)(path, json=body, headers={"X-API-Key": "wrong"})
        if body
        else getattr(client, method)(path, headers={"X-API-Key": "wrong"})
    )
    assert r.status_code == 401


@pytest.mark.parametrize("method,path,body", ADMIN_ROUTES)
def test_admin_routes_disabled_without_configured_key(client, method, path, body):
    r = getattr(client, method)(path, json=body) if body else getattr(client, method)(path)
    assert r.status_code == 503


def test_expert_routes_require_expert_key(client, keys):
    assert client.get("/expert/tickets").status_code == 401
    assert client.get("/expert/tickets", headers={"X-API-Key": keys.admin}).status_code == 401
    r = client.post("/expert/reply", json={"ticket_id": "t", "reply": "x"})
    assert r.status_code in (401, 422)


def test_admin_key_lets_request_through(client, keys, monkeypatch):
    import app.main as main

    monkeypatch.setattr(main.decision_engine, "process", lambda user_id, message, image_path=None: ("hi", {}))
    r = client.post("/chat", json={"message": "hello"}, headers={"X-API-Key": keys.admin})
    assert r.status_code == 200
    assert r.json()["data"]["response"] == "hi"


def test_public_routes_stay_public(client):
    assert client.get("/health").status_code == 200
    assert client.get("/").status_code == 200


# ---------------------------------------------------------------- Telegram (KK-3)


def test_telegram_webhook_requires_secret(client, keys):
    assert client.post("/telegram/webhook", json={"update_id": 1}).status_code == 401
    r = client.post(
        "/telegram/webhook",
        json={"update_id": 1},
        headers={"X-Telegram-Bot-Api-Secret-Token": "wrong"},
    )
    assert r.status_code == 401


def test_telegram_webhook_disabled_without_secret(client):
    assert client.post("/telegram/webhook", json={"update_id": 1}).status_code == 503
