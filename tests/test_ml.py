"""Predictor input validation and output handling.

The real model artifacts are not in the repository, so these tests use small
models trained on synthetic data with a fixed seed. They check the plumbing
(validation, loading, output format), not model accuracy.
"""

import joblib
import numpy as np
import pandas as pd
import pytest
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import LabelEncoder, OneHotEncoder, StandardScaler

from app.ml.crop_predictor import FEATURES, CropPredictor
from app.ml.irrigation_predictor import IrrigationPredictor, to_recommendation
from app.ml.pest_predictor import DEFAULT_CLASS_NAMES, confidence_band, interpret
from app.ml.validation import MissingModelInputError, require_fields, require_numeric

SEED = 42


@pytest.fixture
def crop_model_dir(tmp_path):
    rng = np.random.default_rng(SEED)
    X = pd.DataFrame(rng.uniform(0, 100, size=(60, len(FEATURES))), columns=FEATURES)
    labels = np.array(["rice", "maize", "cotton"])[rng.integers(0, 3, 60)]
    encoder = LabelEncoder().fit(labels)
    scaler = StandardScaler().fit(X)
    model = RandomForestClassifier(n_estimators=5, random_state=SEED).fit(
        scaler.transform(X), encoder.transform(labels)
    )
    joblib.dump(model, tmp_path / "crop_model.pkl")
    joblib.dump(scaler, tmp_path / "scaler.pkl")
    joblib.dump(encoder, tmp_path / "label_encoder.pkl")
    return tmp_path


def test_crop_predictor_output_shape(crop_model_dir, full_snapshot):
    result = CropPredictor(model_dir=str(crop_model_dir)).predict(full_snapshot)
    assert result["recommended_crop"] in {"rice", "maize", "cotton"}
    assert len(result["top_predictions"]) == 3
    probs = [p["probability"] for p in result["top_predictions"]]
    assert probs == sorted(probs, reverse=True)
    assert result["confidence"] == probs[0]
    assert result["recommended_crop"] == result["top_predictions"][0]["crop"]


def test_crop_predictor_is_deterministic(crop_model_dir, full_snapshot):
    predictor = CropPredictor(model_dir=str(crop_model_dir))
    assert predictor.predict(full_snapshot) == predictor.predict(full_snapshot)


def test_crop_predictor_validates_before_loading(tmp_path, full_snapshot):
    """Regression (KK-6): missing soil data used to crash inside scaler.transform."""
    full_snapshot["N"] = None
    predictor = CropPredictor(model_dir=str(tmp_path))  # no model files here
    with pytest.raises(MissingModelInputError) as info:
        predictor.predict(full_snapshot)
    assert info.value.missing == ["N"]
    assert predictor.model is None


def test_crop_predictor_rejects_non_numeric(tmp_path, full_snapshot):
    full_snapshot["ph"] = "acidic"
    with pytest.raises(MissingModelInputError):
        CropPredictor(model_dir=str(tmp_path)).predict(full_snapshot)


def test_models_load_lazily(tmp_path):
    # Constructing a predictor must not touch the filesystem.
    CropPredictor(model_dir=str(tmp_path / "does-not-exist"))
    IrrigationPredictor(model_dir=str(tmp_path / "does-not-exist"))


@pytest.fixture
def irrigation_model_dir(tmp_path, full_snapshot):
    rng = np.random.default_rng(SEED)
    categorical = [
        "Soil_Type",
        "Crop_Type",
        "Crop_Growth_Stage",
        "Season",
        "Irrigation_Type",
        "Water_Source",
        "Mulching_Used",
        "Region",
    ]
    numeric = ["Soil_pH", "Temperature_C", "Humidity", "Rainfall_mm", "Wind_Speed_kmh", "Field_Area_hectare"]
    rows = []
    for _ in range(40):
        rows.append(
            {
                "Soil_Type": rng.choice(["Black", "Red"]),
                "Crop_Type": rng.choice(["Cotton", "Rice"]),
                "Crop_Growth_Stage": "Vegetative",
                "Season": "Kharif",
                "Irrigation_Type": "Drip",
                "Water_Source": "Borewell",
                "Mulching_Used": "No",
                "Region": "Karimnagar",
                "Soil_pH": rng.uniform(5, 8),
                "Temperature_C": rng.uniform(20, 40),
                "Humidity": rng.uniform(30, 90),
                "Rainfall_mm": rng.uniform(0, 200),
                "Wind_Speed_kmh": rng.uniform(0, 20),
                "Field_Area_hectare": rng.uniform(0.5, 5),
            }
        )
    X = pd.DataFrame(rows)
    y = rng.choice(["Low", "Medium", "High"], size=40)
    pipeline = Pipeline(
        [
            (
                "prep",
                ColumnTransformer(
                    [("cat", OneHotEncoder(handle_unknown="ignore"), categorical)], remainder="passthrough"
                ),
            ),
            ("classifier", RandomForestClassifier(n_estimators=5, random_state=SEED)),
        ]
    ).fit(X[categorical + numeric], y)
    joblib.dump(pipeline, tmp_path / "irrigation_model.pkl")
    return tmp_path


def test_irrigation_predictor_maps_labels(irrigation_model_dir, full_snapshot):
    result = IrrigationPredictor(model_dir=str(irrigation_model_dir)).predict(full_snapshot)
    assert result["irrigation_recommendation"] in {"No Irrigation", "Moderate Irrigation", "Heavy Irrigation"}
    assert result["recommended_water_mm"] in {0, 12, 25}
    assert all(p["recommendation"].endswith("Irrigation") for p in result["top_predictions"])


@pytest.mark.parametrize(
    "label,expected",
    [("Low", "No Irrigation"), ("Medium", "Moderate Irrigation"), ("High", "Heavy Irrigation"), ("X", "X")],
)
def test_irrigation_label_mapping(label, expected):
    assert to_recommendation(label) == expected


def test_irrigation_validates_categoricals(tmp_path, full_snapshot):
    full_snapshot["water_source"] = ""
    with pytest.raises(MissingModelInputError) as info:
        IrrigationPredictor(model_dir=str(tmp_path)).predict(full_snapshot)
    assert info.value.missing == ["water_source"]


def test_validation_helpers():
    require_fields({"a": 0, "b": "x"}, ["a", "b"], "m")  # 0 is a valid value
    with pytest.raises(MissingModelInputError):
        require_fields({"a": float("nan")}, ["a"], "m")
    with pytest.raises(MissingModelInputError):
        require_numeric({"a": float("inf")}, ["a"], "m")


# ---------------------------------------------------------------- pest classifier output


def _one_hot(index, value=0.99):
    probs = np.full(len(DEFAULT_CLASS_NAMES), (1 - value) / (len(DEFAULT_CLASS_NAMES) - 1))
    probs[index] = value
    return probs


def test_interpret_diseased():
    idx = DEFAULT_CLASS_NAMES.index("Tomato leaf curl")
    result = interpret(DEFAULT_CLASS_NAMES, _one_hot(idx))
    assert result["plant"]["name"] == "Tomato"
    assert result["diagnosis"]["name"] == "Leaf Curl"
    assert result["health_status"] == "Diseased"
    assert result["severity"]["level"] == "High"
    assert "not a measured disease severity" in result["severity"]["basis"]


def test_interpret_healthy():
    idx = DEFAULT_CLASS_NAMES.index("Maize healthy")
    result = interpret(DEFAULT_CLASS_NAMES, _one_hot(idx, 0.6))
    assert result["health_status"] == "Healthy"
    assert result["severity"]["level"] == "None"


def test_interpret_rejects_class_count_mismatch():
    with pytest.raises(ValueError):
        interpret(DEFAULT_CLASS_NAMES, np.array([0.5, 0.5]))


@pytest.mark.parametrize(
    "confidence,band", [(99, "High"), (98, "High"), (95, "Moderate"), (90, "Moderate"), (50, "Low")]
)
def test_confidence_band(confidence, band):
    assert confidence_band(confidence) == band
