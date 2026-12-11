"""Tool dispatch (regression for KK-4: three tools were called with the wrong
signature and always failed) and the rule-based advisories."""

import pytest

from app.core.exceptions import ToolExecutionException
from app.tools import farm_data
from app.tools.get_fertilizer_advice import fertilizer_rules
from app.tools.get_irrigation_advice import irrigation_rules
from app.tools.get_pest_risk import assess_pest_risk
from app.tools.tool_registry import ToolRegistry
from conftest import make_weather


@pytest.fixture
def fake_services(monkeypatch):
    calls = {"weather": [], "ndvi": []}

    def weather(district, latitude=None, longitude=None):
        calls["weather"].append((district, latitude, longitude))
        return make_weather(temperature=34.0, humidity=85, rain_probability=10)

    def crop_health(latitude, longitude):
        calls["ndvi"].append((latitude, longitude))
        return {"ndvi": 0.25, "crop_health": "Poor", "status": "ok"}

    monkeypatch.setattr(farm_data.weather_service, "get_current_weather", weather)
    monkeypatch.setattr(farm_data.earth_engine_service, "get_crop_health", crop_health)
    return calls


@pytest.mark.parametrize("tool", ["get_pest_risk", "get_fertilizer_advice", "get_irrigation_advice"])
def test_snapshot_tools_run(tool, fake_services, full_snapshot):
    result = ToolRegistry().execute(tool, {}, {"snapshot": full_snapshot})
    assert result["ndvi"] == 0.25
    # weather is requested with the farm's district AND coordinates
    assert fake_services["weather"] == [("Karimnagar", 18.43, 79.13)]


def test_snapshot_ndvi_is_reused(fake_services, full_snapshot):
    full_snapshot["ndvi"] = 0.6
    result = ToolRegistry().execute("get_pest_risk", {}, {"snapshot": full_snapshot})
    assert result["ndvi"] == 0.6
    assert fake_services["ndvi"] == []


def test_tools_ignore_model_invented_arguments(fake_services, full_snapshot):
    args = {"district": "Nowhere", "latitude": 0, "longitude": 0, "crop": "Rice"}
    ToolRegistry().execute("get_irrigation_advice", args, {"snapshot": full_snapshot})
    assert fake_services["weather"] == [("Karimnagar", 18.43, 79.13)]


def test_missing_location_reported_not_crashed(fake_services):
    result = ToolRegistry().execute("get_pest_risk", {}, {"snapshot": {"crop": "Maize"}})
    assert result["status"] == "missing_inputs"
    assert set(result["missing"]) == {"district", "latitude", "longitude"}


def test_earth_engine_failure_degrades_gracefully(monkeypatch, full_snapshot):
    monkeypatch.setattr(
        farm_data.weather_service, "get_current_weather", lambda d, la=None, lo=None: make_weather()
    )

    def boom(latitude, longitude):
        raise RuntimeError("EE down")

    monkeypatch.setattr(farm_data.earth_engine_service, "get_crop_health", boom)
    result = ToolRegistry().execute("get_irrigation_advice", {}, {"snapshot": full_snapshot})
    assert result["ndvi"] is None


def test_unknown_tool_raises():
    with pytest.raises(ToolExecutionException):
        ToolRegistry().execute("delete_everything", {}, {"snapshot": {}})


def test_tool_crash_is_wrapped(monkeypatch):
    def broken(arguments, context):
        raise KeyError("x")

    registry = ToolRegistry({"t": ("d", {"type": "OBJECT", "properties": {}}, broken)})
    with pytest.raises(ToolExecutionException) as info:
        registry.execute("t", {}, {})
    assert info.value.details["type"] == "KeyError"


def test_pest_diagnosis_without_image_asks_for_photo():
    result = ToolRegistry().execute("get_pest_diagnosis", {}, {"snapshot": {}, "image_path": None})
    assert result["status"] == "no_image"


def test_crop_tool_reports_missing_soil_data():
    snapshot = {"N": None, "P": None, "K": None, "ph": None, "temperature": 25, "humidity": 70, "rainfall": 0}
    result = ToolRegistry().execute("get_crop_recommendation", {}, {"snapshot": snapshot})
    assert result["status"] == "missing_inputs"
    assert set(result["missing"]) == {"N", "P", "K", "ph"}


def test_declarations_cover_every_tool():
    registry = ToolRegistry()
    declared = {d.name for d in registry.function_declarations}
    assert declared == set(registry.names)
    assert len(declared) == 8


# ---------------------------------------------------------------- rules


def test_pest_rules():
    assert assess_pest_risk(60, 30, 0.6)["risk"] == "Low"
    assert assess_pest_risk(78, 22, 0.6)["risk"] == "Medium"
    assert assess_pest_risk(85, 28, 0.6)["likely_pest"] == "Aphids / Whiteflies"
    assert assess_pest_risk(50, 20, 0.2)["risk"] == "High"


def test_pest_rules_without_ndvi_mentions_it():
    result = assess_pest_risk(50, 20, None)
    assert result["risk"] == "Low"
    assert any("Satellite data unavailable" in r for r in result["reasons"])


def test_irrigation_rules():
    assert irrigation_rules(80, 25, 0.6)["irrigate"] is False
    assert irrigation_rules(10, 25, 0.6)["irrigate"] is True
    assert irrigation_rules(80, 35, 0.6)["irrigate"] is True
    assert irrigation_rules(80, 25, 0.2)["irrigate"] is True
    assert irrigation_rules(80, 25, None)["irrigate"] is False


def test_irrigation_thresholds_are_strict():
    # exactly at the threshold does not trigger
    assert irrigation_rules(30, 32, 0.35)["irrigate"] is False


def test_fertilizer_rules():
    base = fertilizer_rules("Rice", "Loamy", 0.6, 10)
    assert base["fertilizer"] == "Balanced NPK (19:19:19)"
    cotton = fertilizer_rules("cotton", "Red", 0.6, 10)
    assert cotton["fertilizer"] == "NPK 20:20:0"
    rainy = fertilizer_rules("Rice", "Loamy", 0.6, 75)
    assert rainy["application_time"] == "Wait until rainfall decreases."
    assert fertilizer_rules("", "", None, 0)["fertilizer"] == "Balanced NPK (19:19:19)"
