import json
import os
from typing import Any, Dict, List

import numpy as np

from app.ml.base_predictor import BasePredictor

MODEL_DIR = os.path.join(os.path.dirname(__file__), "models")

# Class order must match the order used when the model was trained
# (alphabetical folder order from Keras' image_dataset_from_directory).
# If a models/class_names.json file is present it takes precedence, so the
# label order can ship together with the model artifact.
DEFAULT_CLASS_NAMES: List[str] = [
    "Cashew anthracnose",
    "Cashew gumosis",
    "Cashew healthy",
    "Cashew leaf miner",
    "Cashew red rust",
    "Cassava bacterial blight",
    "Cassava brown spot",
    "Cassava green mite",
    "Cassava healthy",
    "Cassava mosaic",
    "Maize fall armyworm",
    "Maize grasshoper",
    "Maize healthy",
    "Maize leaf beetle",
    "Maize leaf blight",
    "Maize leaf spot",
    "Maize streak virus",
    "Tomato healthy",
    "Tomato leaf blight",
    "Tomato leaf curl",
    "Tomato septoria leaf spot",
    "Tomato verticulium wilt",
]


def confidence_band(confidence: float) -> str:
    """Bucket model confidence (0-100). This is NOT a measure of disease severity."""
    if confidence >= 98:
        return "High"
    if confidence >= 90:
        return "Moderate"
    return "Low"


def interpret(class_names: List[str], probabilities: np.ndarray) -> Dict[str, Any]:
    """Turn a probability vector into the response returned to the decision engine."""
    if len(probabilities) != len(class_names):
        raise ValueError(
            f"Model returned {len(probabilities)} classes but {len(class_names)} class names are configured"
        )

    best_index = int(np.argmax(probabilities))
    predicted_class = class_names[best_index]
    confidence = round(float(probabilities[best_index]) * 100, 2)

    plant, _, disease = predicted_class.partition(" ")
    disease = disease.title()
    healthy = disease.lower() == "healthy"

    return {
        "plant": {"name": plant, "confidence": confidence},
        "health_status": "Healthy" if healthy else "Diseased",
        "diagnosis": {"name": disease, "confidence": confidence},
        # Kept under the historical "severity" key for prompt compatibility, but it
        # describes how confident the classifier is, not how severe the disease is.
        "severity": {
            "level": "None" if healthy else confidence_band(confidence),
            "confidence": confidence,
            "basis": "model confidence (not a measured disease severity)",
        },
        "model": {"name": PestPredictor.MODEL_NAME, "version": PestPredictor.MODEL_VERSION},
    }


class PestPredictor(BasePredictor):
    IMG_SIZE = (224, 224)
    MODEL_NAME = "KrishiVision"
    MODEL_VERSION = "v1.0"

    def __init__(self, model_dir: str = MODEL_DIR) -> None:
        self.model_dir = model_dir
        self.model = None
        self.class_names = self._load_class_names()

    def _load_class_names(self) -> List[str]:
        path = os.path.join(self.model_dir, "class_names.json")
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                return list(json.load(f))
        return list(DEFAULT_CLASS_NAMES)

    def load_model(self) -> None:
        if self.model is None:
            import tensorflow as tf  # heavy import, only needed for image diagnosis

            self.model = tf.keras.models.load_model(os.path.join(self.model_dir, "final_pest_model.keras"))

    def predict(self, image_path: str) -> Dict[str, Any]:
        if not image_path or not os.path.exists(image_path):
            raise FileNotFoundError(f"Image not found: {image_path!r}")

        self.load_model()
        import tensorflow as tf

        image = tf.keras.utils.load_img(image_path, target_size=self.IMG_SIZE)
        batch = np.expand_dims(tf.keras.utils.img_to_array(image), axis=0)
        probabilities = self.model.predict(batch, verbose=0)[0]
        return interpret(self.class_names, probabilities)


pest_predictor = PestPredictor()
