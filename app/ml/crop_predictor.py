import os
from typing import Any, Dict

import joblib
import numpy as np
import pandas as pd

from app.ml.base_predictor import BasePredictor
from app.ml.validation import require_numeric

MODEL_DIR = os.path.join(os.path.dirname(__file__), "models")

FEATURES = ["N", "P", "K", "temperature", "humidity", "ph", "rainfall"]


class CropPredictor(BasePredictor):
    """Crop recommendation from soil nutrients and weather.

    Model artifacts are loaded on first use, so importing this module does not
    require the .pkl files (download them with scripts/download_models.py).
    """

    def __init__(self, model_dir: str = MODEL_DIR) -> None:
        self.model_dir = model_dir
        self.model = None
        self.scaler = None
        self.label_encoder = None

    def load(self) -> None:
        if self.model is None:
            self.model = joblib.load(os.path.join(self.model_dir, "crop_model.pkl"))
            self.scaler = joblib.load(os.path.join(self.model_dir, "scaler.pkl"))
            self.label_encoder = joblib.load(os.path.join(self.model_dir, "label_encoder.pkl"))

    def predict(self, snapshot: Dict[str, Any]) -> Dict[str, Any]:
        require_numeric(snapshot, FEATURES, "Crop recommendation model")
        self.load()

        input_features = {name: float(snapshot[name]) for name in FEATURES}
        features = pd.DataFrame([input_features], columns=FEATURES)

        scaled_features = self.scaler.transform(features)
        prediction = self.model.predict(scaled_features)[0]
        probabilities = self.model.predict_proba(scaled_features)[0]

        crop_name = self.label_encoder.inverse_transform([prediction])[0]
        classes = self.label_encoder.inverse_transform(np.arange(len(probabilities)))

        top_indices = np.argsort(probabilities)[::-1][:3]
        top_predictions = [
            {"crop": str(classes[idx]), "probability": round(float(probabilities[idx] * 100), 2)}
            for idx in top_indices
        ]

        return {
            "recommended_crop": str(crop_name),
            "confidence": round(float(max(probabilities) * 100), 2),
            "top_predictions": top_predictions,
            "input_features": input_features,
            "model": {"name": self.model.__class__.__name__, "version": "1.0"},
        }


crop_predictor = CropPredictor()
