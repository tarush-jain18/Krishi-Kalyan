# Audit Report — Krishi Kalyan

Audit date: 2026-12-11 · Commit audited: `44eb4e5`

**How to read this report**
- **Verified** means confirmed by reading the code paths end to end, or by running code (marked *executed*).
- **Potential** means a likely problem that depends on runtime data or deployment configuration and was not reproduced.

## 1. Project overview

Krishi Kalyan is a FastAPI backend for a multilingual farmer-advisory assistant. Farmers interact via Telegram (text, voice, photo). Gemini (function calling) selects tools: ML predictors (crop, fertilizer, irrigation, pest image classifier), weather (OpenWeatherMap, NASA POWER), and Google Earth Engine NDVI. Low-confidence cases are escalated to a Streamlit expert dashboard backed by Firestore.

## 2. Existing architecture

```
Telegram webhook ─► app/api/telegram.py ─► onboarding / registration (Firestore)
                                     └─► DecisionEngine.process()
                                            ├─ detect_language (Unicode ranges + Hinglish keywords)
                                            ├─ ContextBuilder (Firestore + weather + Earth Engine)
                                            ├─ FarmSnapshotBuilder
                                            ├─ PromptBuilder
                                            └─ GeminiService.chat() ─► ToolRegistry.execute() ─► tools / ML predictors
Expert dashboard (Streamlit) ─► /expert/tickets, /expert/reply ─► Telegram
```

~6,900 lines of Python across 50 files. There is no `tests/` package. The root-level `test_*.py` files are manual scripts that call live APIs.

## 3. Current strengths

- The pipeline is clearly layered (context → snapshot → prompt → LLM → tools).
- `DecisionEngine` accepts injected dependencies (`context_builder_service`, `llm_service`), so it can be unit-tested with fakes.
- The context builder falls back sensibly when weather or Earth Engine is unavailable.
- Gemini calls retry with backoff and rotate across multiple API keys.
- Language handling is a genuine piece of engineering: a 12-language onboarding state machine plus prompt stamping to stop the model drifting back to English.

## 4. Critical bugs

| ID | Priority | Status | Finding |
|---|---|---|---|
| KK-1 | **P0** | Verified | **Path traversal on upload.** `/chat/image` writes to `os.path.join("uploads", file.filename)`. The filename is client-controlled, so `../../app/main.py` writes outside `uploads/` and can overwrite source files. |
| KK-2 | **P0** | Verified | **Unauthenticated endpoints expose farmer data and act as the expert.** `/expert/tickets` returns farmer tickets (location, farm data, messages). `/expert/reply` sends Telegram messages to farmers. `/context/{user_id}` and `/firebase-test/{user_id}` return Firestore profiles. None of them has any authentication. |
| KK-3 | **P0** | Verified | **The Telegram webhook is not authenticated.** The webhook is registered without a `secret_token`, and incoming requests are not checked for `X-Telegram-Bot-Api-Secret-Token`. Anyone who knows the URL can inject fake farmer messages, which consume Gemini quota and write to Firestore. |
| KK-4 | **P1** | Verified | **Three of the eight Gemini tools always fail.** `ToolRegistry.execute()` calls `get_pest_risk(snapshot=…)`, `get_fertilizer_advice(snapshot=…)` and `get_irrigation_advice(snapshot=…)`, but those functions take `(district, latitude, longitude, crop[, soil_type])`. Every call raises `TypeError`, which is converted into `ToolExecutionException`. |
| KK-5 | **P1** | Verified | **Image-only requests are rejected.** `/chat/image` defaults `message=""`, but `DecisionEngine.process()` raises `ValidationException` on an empty message. A photo without a caption can never be diagnosed through this endpoint. |
| KK-6 | **P1** | Verified | **Predictors crash on missing soil or weather data.** The snapshot can contain `None` (the context builder defaults soil to `None` when it's absent). `CropPredictor` passes `None` into `scaler.transform` and gets a `ValueError`, and the other predictors fail the same way. Inputs are never validated before inference. |
| KK-7 | P1 | Verified | **Import-time side effects make the app impossible to import without secrets and model files.** `crop_predictor = CropPredictor()` loads `.pkl` files at import time. `settings = Settings()` requires `GEMINI_API_KEY_1` and `TELEGRAM_BOT_TOKEN`. Startup raises if `BASE_URL` is unset. As a result, no test can import `app.main` in CI. |

## 5. Code quality issues

- `IrrigationPredictor.predict` contains leftover `print()` debugging and an unused `display_map`. There are 22 `print()` calls in `app/`.
- `ToolRegistry.execute` is an `if/elif` chain where six branches are identical (`snapshot=context["snapshot"]`).
- `mock_tools.py` mixes real ML calls with mocks, so the name is misleading.
- `ruff` reports 11 unused imports and 1 unused variable.
- `detect_language` maps all Devanagari text to Hindi, so Marathi is never detected even though it's listed. The Hinglish keyword set includes English words (`spray`) and very short tokens (`ya`, `mat`, `kal`), which can cause false positives.
- Many module docstrings are change logs ("Changes vs original…") rather than documentation.

## 6. Testing gaps

- There are no automated tests. The `test_*.py` files hit live NASA, Earth Engine, WhatsApp and Whisper services and contain no assertions.
- Nothing tests the decision engine, tool dispatch, language detection, predictor input handling or the API endpoints.

## 7. Security concerns

KK-1, KK-2 and KK-3 above, plus:
- CORS and rate limiting are not configured, so the endpoints are open to abuse of Gemini quota.
- Uploaded files are never deleted (`uploads/` grows without bound) and are not type-checked.

## 8. Performance and scalability

- The TensorFlow pest model loads lazily (good), but the three sklearn models load at import.
- The Gemini call is synchronous and wrapped in `asyncio.to_thread` (acceptable).
- *Potential:* weather and Earth Engine calls run on every message with no caching.

## 9. Reproducibility problems (ML)

- **No training code, datasets, splits or evaluation results are in the repository.** Models are downloaded as opaque `.pkl`/`.keras` files from Google Drive (`scripts/download_models.py`). It is impossible to verify accuracy, check for data leakage, or retrain.
- Two pest models are committed (`pest_model.keras`, `final_pest_model.keras`, 17 MB each), but only one is used.
- The pest classifier's 22 class names are hard-coded in `pest_predictor.py` with no link to the training label order. If the order differs, every prediction is mislabelled silently.
- Severity is derived from model *confidence* (≥98% → "High"). Confidence is not a measure of disease severity, so this is a misleading output.
- `requirements.txt` pins 130+ packages, including dev tooling (streamlit, altair), so the CPU-only install is heavy. A `.python-version` file says 3.11.

## 10. Prioritized improvement plan

| Priority | Item |
|---|---|
| P0 | Sanitise upload filenames (KK-1); add API-key auth to expert, debug and chat endpoints (KK-2); verify the Telegram secret token (KK-3) |
| P1 | Fix the tool dispatch signatures (KK-4); allow image-only queries (KK-5); validate the snapshot before inference (KK-6); lazy-load models and settings (KK-7); add a pytest suite with mocked Gemini, Firestore and weather services |
| P1 | Commit the training notebooks or scripts with fixed seeds, the dataset sources and licences, train/val/test splits, and per-class metrics plus a confusion matrix for the pest model. Until then, the README must not claim any accuracy. |
| P2 | GitHub Actions (ruff + pytest), `.env.example`, split runtime/dev requirements, remove the duplicate model file and debug prints |
| P3 | Cache weather/NDVI calls; detect Marathi correctly; add an LLM-free path for tool selection |

## Status after fixes

KK-1 through KK-7 are fixed, with regression tests (83 offline tests). Found while fixing: `get_weather_advisory` also called the weather service without coordinates, so **4 of 8** tools were broken, not 3. Raising `TelegramMediaException` or `TelegramServiceException` crashed with `TypeError`. Earth Engine "no data" responses caused `KeyError` in the tools. All three are fixed.

Still open: the training code, datasets, splits and evaluation (see `docs/MODELS.md`). These are needed before any accuracy claim can be made.
