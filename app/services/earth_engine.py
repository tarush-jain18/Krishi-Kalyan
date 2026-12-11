import json
import logging
import os
from typing import Any, Dict, Optional

from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

DEFAULT_CREDENTIALS_PATH = "app/credentials/earth_engine.json"


def classify_ndvi(ndvi: float) -> str:
    """Coarse vegetation-health label for a mean NDVI value."""
    if ndvi > 0.7:
        return "Excellent"
    if ndvi > 0.5:
        return "Healthy"
    if ndvi > 0.3:
        return "Moderate"
    return "Poor"


class EarthEngineService:
    """Sentinel-2 NDVI lookup via Google Earth Engine.

    Earth Engine is initialised lazily on the first request, so importing the app
    does not require credentials. Credentials come from EARTH_ENGINE_CREDENTIALS
    (service-account JSON string) or app/credentials/earth_engine.json.
    """

    def __init__(self) -> None:
        self._initialized = False

    def _initialize(self) -> None:
        if self._initialized:
            return

        import ee

        key_data: Optional[str] = os.getenv("EARTH_ENGINE_CREDENTIALS") or None
        if key_data is None:
            if not os.path.exists(DEFAULT_CREDENTIALS_PATH):
                raise RuntimeError(
                    "Earth Engine credentials not configured "
                    "(set EARTH_ENGINE_CREDENTIALS or add app/credentials/earth_engine.json)"
                )
            with open(DEFAULT_CREDENTIALS_PATH, encoding="utf-8") as f:
                key_data = f.read()

        service_account = os.getenv("EARTH_ENGINE_SERVICE_ACCOUNT") or json.loads(key_data)["client_email"]
        credentials = ee.ServiceAccountCredentials(service_account, key_data=key_data)
        ee.Initialize(credentials)
        self._initialized = True
        logger.info("Earth Engine initialized for %s", service_account)

    def get_crop_health(self, latitude: float, longitude: float) -> Dict[str, Any]:
        """Return {"ndvi": float|None, "crop_health": str|None, "status": str}."""
        self._initialize()
        import ee

        point = ee.Geometry.Point([longitude, latitude])
        area = point.buffer(100).bounds()

        image = (
            ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED")
            .filterBounds(area)
            .filterDate("2025-01-01", "2026-12-31")
            .filter(ee.Filter.lt("CLOUDY_PIXEL_PERCENTAGE", 20))
            .sort("system:time_start", False)
            .first()
        )

        ndvi_value = (
            image.normalizedDifference(["B8", "B4"])
            .rename("NDVI")
            .reduceRegion(reducer=ee.Reducer.mean(), geometry=area, scale=10)
            .get("NDVI")
            .getInfo()
        )

        if ndvi_value is None:
            # Always return the same keys so callers can rely on them.
            return {"ndvi": None, "crop_health": None, "status": "No satellite data available"}

        return {
            "ndvi": round(ndvi_value, 3),
            "crop_health": classify_ndvi(ndvi_value),
            "status": "ok",
        }


earth_engine_service = EarthEngineService()
