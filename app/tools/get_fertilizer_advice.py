from typing import Any, Dict, Optional

from app.tools.farm_data import current_ndvi, current_weather

NDVI_STRESS = 0.30
RAIN_PROBABILITY_DELAY = 60


def fertilizer_rules(
    crop: str, soil_type: str, ndvi: Optional[float], rain_probability: float
) -> Dict[str, Any]:
    """Rule-based fertilizer advice."""
    fertilizer = "Balanced NPK (19:19:19)"
    dose = "25 kg/acre"
    timing = "Within the next 2 days"
    reasons = []

    if "black" in (soil_type or "").lower():
        fertilizer = "NPK 20:20:0"
        dose = "50 kg/acre"
        reasons.append("Suitable for black cotton soil.")

    if (crop or "").lower() == "cotton":
        fertilizer = "NPK 20:20:0"
        dose = "50 kg/acre"
        reasons.append("Recommended for cotton during vegetative growth.")

    if ndvi is not None and ndvi < NDVI_STRESS:
        reasons.append("Satellite data indicates crop stress. Nutrient supplementation may help.")

    if rain_probability > RAIN_PROBABILITY_DELAY:
        timing = "Wait until rainfall decreases."
        reasons.append("Heavy rainfall can reduce fertilizer effectiveness.")

    return {"fertilizer": fertilizer, "dose": dose, "application_time": timing, "reasons": reasons}


def get_fertilizer_advice(snapshot: Dict[str, Any]) -> Dict[str, Any]:
    weather = current_weather(snapshot, "Fertilizer advice")
    ndvi = current_ndvi(snapshot)
    crop = snapshot.get("crop") or ""
    soil_type = snapshot.get("soil_type") or ""
    result = fertilizer_rules(crop, soil_type, ndvi, weather.rain_probability)
    return {
        "crop": crop,
        "soil_type": soil_type,
        "temperature": weather.temperature,
        "rain_probability": weather.rain_probability,
        "ndvi": ndvi,
        **result,
    }
