"""Test configuration.

The suite runs fully offline: Gemini, Firestore, Telegram, OpenWeatherMap, NASA
POWER and Earth Engine are replaced with fakes. Dummy settings are set before
the app is imported because app.core.config reads them at import time.
"""

import os
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

os.environ.setdefault("GEMINI_API_KEY_1", "test-gemini-key")
os.environ.setdefault("TELEGRAM_BOT_TOKEN", "test-telegram-token")
for var in ("BASE_URL", "ADMIN_API_KEY", "EXPERT_API_KEY", "TELEGRAM_WEBHOOK_SECRET"):
    os.environ.pop(var, None)

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

ADMIN_KEY = "admin-test-key"
EXPERT_KEY = "expert-test-key"
TELEGRAM_SECRET = "telegram-test-secret"


@pytest.fixture
def keys(monkeypatch):
    """Configure all three secrets."""
    monkeypatch.setenv("ADMIN_API_KEY", ADMIN_KEY)
    monkeypatch.setenv("EXPERT_API_KEY", EXPERT_KEY)
    monkeypatch.setenv("TELEGRAM_WEBHOOK_SECRET", TELEGRAM_SECRET)
    return SimpleNamespace(admin=ADMIN_KEY, expert=EXPERT_KEY, telegram=TELEGRAM_SECRET)


@pytest.fixture
def client():
    from fastapi.testclient import TestClient

    from app.main import app

    return TestClient(app)


def make_weather(temperature=28.0, humidity=60, rain_probability=20, rainfall=0.0, wind_speed=8.0):
    return SimpleNamespace(
        temperature=temperature,
        humidity=humidity,
        rain_probability=rain_probability,
        rainfall=rainfall,
        wind_speed=wind_speed,
    )


@pytest.fixture
def full_snapshot():
    """A complete farm snapshot as built by FarmSnapshotBuilder."""
    return {
        "N": 90,
        "P": 42,
        "K": 43,
        "ph": 6.5,
        "temperature": 26.0,
        "humidity": 80,
        "rainfall": 120.0,
        "wind_speed": 10.0,
        "crop": "Cotton",
        "soil_type": "Black",
        "district": "Karimnagar",
        "season": "Kharif",
        "growth_stage": "Vegetative",
        "irrigation_type": "Drip",
        "water_source": "Borewell",
        "land_size": 1.5,
        "mulching_used": False,
        "latitude": 18.43,
        "longitude": 79.13,
        "ndvi": None,
        "crop_health": None,
    }
