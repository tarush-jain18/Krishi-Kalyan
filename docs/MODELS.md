# Models

All artifacts are downloaded into `app/ml/models/` by `python scripts/download_models.py` and loaded lazily on first use.

| Model | File(s) | Inputs (from the farm snapshot) | Output |
|---|---|---|---|
| Crop recommendation | `crop_model.pkl`, `scaler.pkl`, `label_encoder.pkl` | `N, P, K, temperature, humidity, ph, rainfall` (numeric) | crop + top-3 probabilities |
| Fertilizer | `fertilizer_model.pkl` (sklearn Pipeline, step `classifier`) | `ph, N, P, K, temperature, humidity, rainfall` + `soil_type, crop, season, district` | fertilizer + top-3 |
| Irrigation | `irrigation_model.pkl` (Pipeline, step `classifier`) | `ph, temperature, humidity, rainfall, wind_speed, land_size` + `soil_type, crop, growth_stage, season, irrigation_type, water_source, district` (+ optional `mulching_used`) | Low/Medium/High → No / Moderate / Heavy irrigation |
| Pest & disease (KrishiVision) | `final_pest_model.keras` (+ optional `class_names.json`) | 224×224 RGB image | plant, disease, model confidence (22 classes: cashew, cassava, maize, tomato) |

If a required input is missing, the predictor raises `MissingModelInputError`; the tool registry returns `{"status": "missing_inputs", "missing": [...]}` so the assistant can ask the farmer instead of crashing.

## What is missing for reproducibility

The repository does not yet contain the training side, so the following cannot be verified from the code here:

1. **Training scripts/notebooks** for each model, with fixed random seeds.
2. **Dataset sources and licences** (the 22 pest classes match the public CCMT crop-pest dataset layout, but this should be confirmed and cited).
3. **Train / validation / test splits**, created before any tuning, and a check that the same image or near-duplicate does not appear in more than one split.
4. **Evaluation reports**: accuracy, macro precision/recall/F1 and per-class metrics plus a confusion matrix for the pest classifier; the same for the tabular models, compared with a simple baseline (majority class, or a single decision tree).
5. **Label order** for the pest model shipped as `class_names.json` next to the model, so predictions cannot be silently mislabelled.

Until these exist, treat the models as prototypes. High training or validation accuracy alone does not show the models generalise to farmers' photos taken in the field.

`pest_model.keras` is an older copy of the pest model and is not loaded by the application.
