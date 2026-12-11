from types import SimpleNamespace

from app.core.exceptions import TelegramMediaException, TelegramServiceException
from app.services.earth_engine import classify_ndvi
from app.services.weather import service as weather_module


def test_telegram_exceptions_can_be_raised():
    """Regression: these used to raise TypeError from their own __init__."""
    media = TelegramMediaException(details={"file_id": "abc"})
    assert media.error_code == "TELEGRAM_MEDIA_ERROR"
    assert media.message == "Telegram media error"
    service = TelegramServiceException("send failed")
    assert service.to_error_response()["code"] == "TELEGRAM_SERVICE_ERROR"


def test_classify_ndvi():
    assert classify_ndvi(0.8) == "Excellent"
    assert classify_ndvi(0.6) == "Healthy"
    assert classify_ndvi(0.4) == "Moderate"
    assert classify_ndvi(0.1) == "Poor"
    assert classify_ndvi(0.7) == "Healthy"  # boundaries are exclusive


def test_current_weather_without_coordinates_skips_nasa(monkeypatch):
    """Regression: callers passed only a district and got TypeError."""
    payload = {
        "name": "Karimnagar",
        "main": {"temp": 30.0, "humidity": 55},
        "wind": {"speed": 3.0},
        "weather": [{"main": "Clear", "description": "clear sky"}],
        "dt": 1765400000,
    }
    fake_client = SimpleNamespace(get_current_weather=lambda district: payload)
    called = []
    monkeypatch.setattr(
        weather_module.nasa_client, "get_recent_rainfall", lambda **kw: called.append(kw) or 5.0
    )
    service = weather_module.WeatherService(client=fake_client)
    try:
        weather = service.get_current_weather("Karimnagar")
    except Exception as exc:  # schema mismatch would be a test-fixture problem, surface it clearly
        raise AssertionError(f"weather parsing failed: {exc!r}") from exc
    assert weather.rainfall == 0.0
    assert called == []
