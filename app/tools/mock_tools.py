"""Thin wrappers that expose the ML predictors and weather advisory as tools.

(The file name is historical: these call the real models and services.)
"""

from typing import Any, Dict, Optional

from app.ml.model_manager import model_manager
from app.services.weather.service import weather_service


def get_crop_recommendation(snapshot: Dict[str, Any]) -> Dict[str, Any]:
    return model_manager.crop.predict(snapshot)


def get_pest_diagnosis(image_path: str) -> Dict[str, Any]:
    return model_manager.pest.predict(image_path)


def get_weather_advisory(
    district: str,
    crop: str = "",
    activity: str = "",
    latitude: Optional[float] = None,
    longitude: Optional[float] = None,
) -> Dict[str, Any]:
    district_value = (district or "").strip()
    if not district_value:
        raise ValueError("district is required")

    advisory = weather_service.get_weather_advisory(district_value, latitude, longitude).model_dump(
        mode="json"
    )
    advisory["crop"] = crop or "not provided"
    advisory["activity"] = activity or "general farm planning"
    return advisory
