"""Shared data access for the rule-based advisory tools."""

import logging
from typing import Any, Dict, Optional

from app.ml.validation import require_fields
from app.services.earth_engine import earth_engine_service
from app.services.weather.service import weather_service

logger = logging.getLogger(__name__)

LOCATION_FIELDS = ("district", "latitude", "longitude")


def current_weather(snapshot: Dict[str, Any], tool: str):
    """Current weather for the farm in ``snapshot`` (needs district, latitude, longitude)."""
    require_fields(snapshot, LOCATION_FIELDS, tool)
    return weather_service.get_current_weather(
        snapshot["district"],
        float(snapshot["latitude"]),
        float(snapshot["longitude"]),
    )


def current_ndvi(snapshot: Dict[str, Any]) -> Optional[float]:
    """Latest NDVI for the farm, or None if satellite data is unavailable.

    Uses the NDVI already in the snapshot when present, so the Earth Engine
    call is not repeated for every tool.
    """
    if snapshot.get("ndvi") is not None:
        return float(snapshot["ndvi"])
    try:
        health = earth_engine_service.get_crop_health(
            latitude=float(snapshot["latitude"]),
            longitude=float(snapshot["longitude"]),
        )
    except Exception:
        logger.warning("Earth Engine unavailable; continuing without NDVI", exc_info=True)
        return None
    ndvi = health.get("ndvi")
    return float(ndvi) if ndvi is not None else None
