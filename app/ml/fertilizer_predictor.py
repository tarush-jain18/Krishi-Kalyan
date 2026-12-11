import os
from typing import Any, Dict

import joblib
import numpy as np
import pandas as pd

from app.ml.base_predictor import BasePredictor
from app.ml.validation import require_fields, require_numeric

MODEL_DIR = os.path.join(os.path.dirname(__file__), "models")

NUMERIC_INPUTS = ["ph", "N", "P", "K", "temperature", "humidity", "rainfall"]
CATEGORICAL_INPUTS = ["soil_type", "crop", "season", "district"]


class FertilizerPredictor(BasePredictor):
    """Fertilizer recommendation (sklearn Pipeline with a ``classifier`` step).

    The model is loaded on first use.
    """

    def __init__(self, model_dir: str = MODEL_DIR) -> None:
        self.model_dir = model_dir
        self.model = None

    def load(self) -> None:
        if self.model is None:
            self.model = joblib.load(os.path.join(self.model_dir, "fertilizer_model.pkl"))

    def predict(self, snapshot: Dict[str, Any]) -> Dict[str, Any]:
        require_numeric(snapshot, NUMERIC_INPUTS, "Fertilizer model")
        require_fields(snapshot, CATEGORICAL_INPUTS, "Fertilizer model")
        self.load()

        features = pd.DataFrame(
            [
                {
                    "Soil_pH": float(snapshot["ph"]),
                    "Nitrogen_Level": float(snapshot["N"]),
                    "Phosphorus_Level": float(snapshot["P"]),
                    "Potassium_Level": float(snapshot["K"]),
                    "Temperature": float(snapshot["temperature"]),
                    "Humidity": float(snapshot["humidity"]),
                    "Rainfall": float(snapshot["rainfall"]),
                    "Soil_Type": snapshot["soil_type"],
                    "Crop_Type": snapshot["crop"],
                    "Season": snapshot["season"],
                    "Region": snapshot["district"],
                }
            ]
        )

        prediction = self.model.predict(features)[0]
        probabilities = self.model.predict_proba(features)[0]
        classes = self.model.named_steps["classifier"].classes_

        top_indices = np.argsort(probabilities)[::-1][:3]
        top_predictions = [
            {"fertilizer": str(classes[idx]), "probability": round(float(probabilities[idx] * 100), 2)}
            for idx in top_indices
        ]

        return {
            "recommended_fertilizer": str(prediction),
            "confidence": round(float(max(probabilities) * 100), 2),
            "top_predictions": top_predictions,
            "input_features": features.iloc[0].to_dict(),
            "model": {
                "name": self.model.named_steps["classifier"].__class__.__name__,
                "version": "1.0",
            },
        }


fertilizer_predictor = FertilizerPredictor()
