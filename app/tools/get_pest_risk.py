from typing import Any, Dict, Optional

from app.tools.farm_data import current_ndvi, current_weather

HUMIDITY_FUNGAL = 75
HUMIDITY_INSECT = 80
TEMPERATURE_INSECT = 25
NDVI_STRESS = 0.30


def assess_pest_risk(humidity: float, temperature: float, ndvi: Optional[float]) -> Dict[str, Any]:
    """Rule-based pest/disease risk from weather and (optional) NDVI."""
    risk = "Low"
    pest = "None"
    reasons = []

    if humidity > HUMIDITY_FUNGAL:
        risk = "Medium"
        pest = "Fungal Diseases"
        reasons.append("High humidity favors fungal growth.")

    if humidity > HUMIDITY_INSECT and temperature > TEMPERATURE_INSECT:
        risk = "High"
        pest = "Aphids / Whiteflies"
        reasons.append("Warm and humid weather increases pest activity.")

    if ndvi is not None and ndvi < NDVI_STRESS:
        risk = "High"
        reasons.append("Satellite data indicates stressed vegetation.")

    if ndvi is None:
        reasons.append("Satellite data unavailable; assessment uses weather only.")

    return {"risk": risk, "likely_pest": pest, "reasons": reasons}


def get_pest_risk(snapshot: Dict[str, Any]) -> Dict[str, Any]:
    weather = current_weather(snapshot, "Pest risk")
    ndvi = current_ndvi(snapshot)
    result = assess_pest_risk(weather.humidity, weather.temperature, ndvi)
    return {
        "crop": snapshot.get("crop"),
        "temperature": weather.temperature,
        "humidity": weather.humidity,
        "ndvi": ndvi,
        **result,
    }
