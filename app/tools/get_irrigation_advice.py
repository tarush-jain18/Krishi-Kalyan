from typing import Any, Dict, Optional

from app.tools.farm_data import current_ndvi, current_weather

RAIN_PROBABILITY_LOW = 30
TEMPERATURE_HIGH = 32
NDVI_STRESS = 0.35


def irrigation_rules(rain_probability: float, temperature: float, ndvi: Optional[float]) -> Dict[str, Any]:
    """Rule-based irrigation advice from weather and (optional) NDVI."""
    irrigate = False
    reasons = []

    if rain_probability < RAIN_PROBABILITY_LOW:
        irrigate = True
        reasons.append("Low probability of rainfall.")

    if temperature > TEMPERATURE_HIGH:
        irrigate = True
        reasons.append("High temperature may increase water demand.")

    if ndvi is not None and ndvi < NDVI_STRESS:
        irrigate = True
        reasons.append("Satellite NDVI indicates crop stress.")

    if not reasons:
        reasons.append("Weather and satellite data do not indicate immediate irrigation.")

    return {
        "irrigate": irrigate,
        "recommendation": "Irrigation recommended" if irrigate else "No irrigation needed today",
        "reasons": reasons,
    }


def get_irrigation_advice(snapshot: Dict[str, Any]) -> Dict[str, Any]:
    weather = current_weather(snapshot, "Irrigation advice")
    ndvi = current_ndvi(snapshot)
    result = irrigation_rules(weather.rain_probability, weather.temperature, ndvi)
    return {
        "crop": snapshot.get("crop") or "Unknown",
        "temperature": weather.temperature,
        "humidity": weather.humidity,
        "rain_probability": weather.rain_probability,
        "ndvi": ndvi,
        **result,
    }
