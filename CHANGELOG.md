# Changelog

## Unreleased

### Security
- `/chat/image` no longer uses the client filename as a path (path traversal). Uploads get a random name, an allow-listed extension, a 10 MB limit, and are deleted after processing.
- `/chat`, `/chat/image`, `/voice`, `/context/{id}`, `/firebase-test/{id}`, `/weather-test` require `X-API-Key: $ADMIN_API_KEY`; `/expert/*` require `$EXPERT_API_KEY`. Unconfigured keys disable the endpoint (503). **Breaking for clients of these endpoints.** The expert dashboard sends the key automatically.
- The Telegram webhook is registered with `secret_token` and rejects requests without it.
- Earth Engine credentials are no longer written to a temp file or echoed to stdout.

### Fixed
- Four of the eight Gemini tools always failed: `get_pest_risk`, `get_fertilizer_advice` and `get_irrigation_advice` were called with the wrong arguments, and `get_weather_advisory` called the weather service without required coordinates. All tools now read the farm snapshot; their declarations no longer ask Gemini to invent coordinates.
- Photo-only requests (no caption) are accepted.
- Predictors validate inputs and report missing farm data instead of crashing in `scaler.transform`.
- `TelegramMediaException` / `TelegramServiceException` crashed with `TypeError` when raised.
- Earth Engine "no data" responses no longer cause `KeyError: 'ndvi'` in the tools.
- "spray" removed from the Hinglish keyword list (it is English and caused false positives).

### Changed
- ML models, Whisper, TensorFlow, Earth Engine and Firestore are initialised lazily, so the app can be imported and tested without credentials or model files.
- Startup no longer fails when `BASE_URL` is unset; the webhook is simply not registered.
- Irrigation `top_predictions` use the farmer-facing labels (No/Moderate/Heavy Irrigation).
- Pest "severity" now includes `basis: "model confidence ..."` to make clear it is not a measured severity.
- Debug `print()` calls replaced with logging. Manual live-service scripts moved to `scripts/manual_checks/`.

### Added
- Offline pytest suite (83 tests), ruff config, GitHub Actions, `.env.example`, `requirements-test.txt`, `docs/MODELS.md`, `AUDIT_REPORT.md`.
