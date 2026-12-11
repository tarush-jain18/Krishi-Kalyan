import os
from typing import Any, Dict

import joblib
import numpy as np
import pandas as pd

from app.ml.base_predictor import BasePredictor
from app.ml.validation import require_fields, require_numeric

MODEL_DIR = os.path.join(os.path.dirname(__file__), "models")

NUMERIC_INPUTS = ["ph", "temperature", "humidity", "rainfall", "wind_speed", "land_size"]
CATEGORICAL_INPUTS = [
    "soil_type",
    "crop",
    "growth_stage",
    "season",
    "irrigation_type",
    "water_source",
    "district",
]

# The model predicts the irrigation need as Low / Medium / High.
LABEL_TO_RECOMMENDATION = {
    "Low": "No Irrigation",
    "Medium": "Moderate Irrigation",
    "High": "Heavy Irrigation",
}
RECOMMENDED_WATER_MM = {
    "No Irrigation": 0,
    "Moderate Irrigation": 12,
    "Heavy Irrigation": 25,
}
URGENCY = {
    "No Irrigation": "Low",
    "Moderate Irrigation": "Medium",
    "Heavy Irrigation": "High",
}


def to_recommendation(label: Any) -> str:
    """Map a raw model label (Low/Medium/High) to a farmer-facing recommendation."""
    return LABEL_TO_RECOMMENDATION.get(str(label), str(label))


class IrrigationPredictor(BasePredictor):
    """Irrigation-need classifier (sklearn Pipeline with a ``classifier`` step)."""

    def __init__(self, model_dir: str = MODEL_DIR) -> None:
        self.model_dir = model_dir
        self.model = None

    def load(self) -> None:
        if self.model is None:
            self.model = joblib.load(os.path.join(self.model_dir, "irrigation_model.pkl"))

    def predict(self, snapshot: Dict[str, Any]) -> Dict[str, Any]:
        require_numeric(snapshot, NUMERIC_INPUTS, "Irrigation model")
        require_fields(snapshot, CATEGORICAL_INPUTS, "Irrigation model")
        self.load()

        features = pd.DataFrame(
            [
                {
                    "Soil_Type": snapshot["soil_type"],
                    "Soil_pH": float(snapshot["ph"]),
                    "Temperature_C": float(snapshot["temperature"]),
                    "Humidity": float(snapshot["humidity"]),
                    "Rainfall_mm": float(snapshot["rainfall"]),
                    "Wind_Speed_kmh": float(snapshot["wind_speed"]),
                    "Crop_Type": snapshot["crop"],
                    "Crop_Growth_Stage": snapshot["growth_stage"],
                    "Season": snapshot["season"],
                    "Irrigation_Type": snapshot["irrigation_type"],
                    "Water_Source": snapshot["water_source"],
                    "Field_Area_hectare": float(snapshot["land_size"]),
                    "Mulching_Used": "Yes" if snapshot.get("mulching_used", False) else "No",
                    "Region": snapshot["district"],
                }
            ]
        )

        raw_prediction = self.model.predict(features)[0]
        probabilities = self.model.predict_proba(features)[0]
        classes = self.model.named_steps["classifier"].classes_

        top_indices = np.argsort(probabilities)[::-1][:3]
        top_predictions = [
            {
                "recommendation": to_recommendation(classes[idx]),
                "probability": round(float(probabilities[idx] * 100), 2),
            }
            for idx in top_indices
        ]

        recommendation = to_recommendation(raw_prediction)

        return {
            "irrigation_recommendation": recommendation,
            "confidence": round(float(max(probabilities) * 100), 2),
            "recommended_water_mm": RECOMMENDED_WATER_MM.get(recommendation, 0),
            "urgency": URGENCY.get(recommendation, "Low"),
            "top_predictions": top_predictions,
            "model": {
                "name": self.model.named_steps["classifier"].__class__.__name__,
                "version": "1.0",
            },
        }


irrigation_predictor = IrrigationPredictor()
