# Krishi Kalyan — AI Farming Assistant for Indian Farmers

Krishi Kalyan is a multilingual AI agricultural advisor that farmers reach through **Telegram**. A farmer can type, send a voice note, or send a photo of a diseased leaf in their own language and get advice grounded in their farm's real weather, soil and satellite data. When the AI isn't confident, the case is escalated to a human agronomist through an expert dashboard.

## Features

- **12 languages** — English, Hindi, Hinglish, Telugu, Tamil, Kannada, Marathi, Gujarati, Punjabi, Bengali, Malayalam and Odia, with a guided multilingual onboarding flow
- **Voice in, advice out** — voice notes are transcribed with faster-whisper
- **Pest and disease diagnosis from photos** — Keras image model
- **Crop, fertilizer and irrigation recommendations** — scikit-learn models
- **Grounded in real data** — OpenWeatherMap and NASA POWER weather, Google Earth Engine satellite crop-health (NDVI)
- **Gemini function calling** — a Decision Engine lets Gemini pick the right tool (crop, weather, irrigation, fertilizer, pest) and answers in the farmer's language
- **Expert escalation** — tickets go to a Streamlit dashboard where an agronomist replies; the reply is sent back to the farmer on Telegram
- **Farm memory** — farmer profiles, farm snapshots and conversation context stored in Firestore

## How it works

```
Farmer (Telegram: text / voice / photo)
        │
        ▼
FastAPI  ──►  Onboarding (language, location, crop)
        │
        ▼
Context Builder ── Firestore profile + weather + satellite + farm snapshot
        │
        ▼
Decision Engine ── Prompt Builder ── Gemini (function calling)
        │                                 │
        │                     Tool Registry: crop · weather · irrigation ·
        │                     fertilizer · pest risk · pest diagnosis (ML models)
        ▼
Reply in farmer's language   ──or──►   Expert ticket ──► Streamlit dashboard ──► reply on Telegram
```

## Tech stack

| Area | Tools |
|---|---|
| Backend | Python 3.11, FastAPI, Uvicorn, Pydantic Settings |
| AI | Google Gemini (`google-genai`), faster-whisper, TensorFlow/Keras, scikit-learn |
| Data | Firebase Firestore, Google Earth Engine, NASA POWER, OpenWeatherMap |
| Channels | Telegram Bot API (webhook) |
| Expert dashboard | Streamlit |
| Deployment | Docker, Railway |

## Repository structure

```
Krishi-Kalyan/
├── app/
│   ├── main.py            # FastAPI app: /chat, /chat/image, health, Telegram webhook
│   ├── api/               # telegram, voice, expert routers
│   ├── engine/            # decision engine, context & prompt builders, farm snapshot
│   ├── services/          # gemini, onboarding, speech-to-text, earth engine, weather, telegram
│   ├── tools/             # Gemini tool registry + tool implementations
│   ├── ml/                # predictors (crop, fertilizer, irrigation, pest) + model manager
│   ├── database/          # Firebase / Firestore
│   └── prompts/
├── dashboard/expert_dashboard.py   # Streamlit dashboard for agronomists
├── data/                  # crops, diseases, fertilizer, prompt data
├── scripts/download_models.py      # fetch trained models
├── Dockerfile, start.sh
└── requirements.txt
```

## Getting started

### 1. Install (Python 3.11)

```bash
git clone https://github.com/tarush-jain18/Krishi-Kalyan.git
cd Krishi-Kalyan
python3.11 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
python scripts/download_models.py     # downloads the ML models into app/ml/models/
```

### 2. Configure

```bash
cp .env.example .env      # then fill in the values
```

Required: `GEMINI_API_KEY_1`, `TELEGRAM_BOT_TOKEN`. For Telegram delivery also set `BASE_URL` and `TELEGRAM_WEBHOOK_SECRET`; the webhook is registered with that secret and every incoming update must carry it. For local development, expose the server with a tunnel (e.g. ngrok) and use that URL as `BASE_URL`.

**API keys.** Internal endpoints require an `X-API-Key` header: `ADMIN_API_KEY` for `/chat`, `/chat/image`, `/voice`, `/context/{id}`, `/firebase-test/{id}`, `/weather-test`; `EXPERT_API_KEY` for `/expert/*` (the dashboard reads it from the same variable). An endpoint whose key is not set returns 503 rather than being left open.

### 3. Run

```bash
./start.sh                                   # or: uvicorn app.main:app --reload
streamlit run dashboard/expert_dashboard.py  # expert dashboard (set BACKEND_URL)
```

### Docker

```bash
docker build -t krishi-kalyan .
docker run --env-file .env -e PORT=8000 -p 8000:8000 krishi-kalyan
```

## API

| Method | Path | Auth | Purpose |
|---|---|---|---|
| GET | `/health` | public | Health check |
| POST | `/chat` | admin key | Text query (`message`, `user_id`) |
| POST | `/chat/image` | admin key | Crop photo (`.jpg/.jpeg/.png/.webp`, ≤10 MB) with optional `message` |
| POST | `/voice` | admin key | Voice query |
| POST | `/telegram/webhook` | Telegram secret | Telegram updates |
| GET | `/expert/tickets` | expert key | Open expert tickets |
| POST | `/expert/reply` | expert key | Agronomist reply → farmer |
| GET | `/context/{user_id}` | admin key | Farmer context (debug) |

Interactive docs at `/docs`.

## Running tests

```bash
pip install -r requirements-test.txt     # light: no TensorFlow / Whisper needed
ruff check .
pytest --cov=app
```

The suite (83 tests) runs offline: Gemini, Firestore, Telegram, weather and Earth Engine are faked. It covers the security fixes (upload paths, API keys, webhook secret), tool dispatch, the rule-based advisories, language detection, the decision engine, and predictor input validation. ML tests use tiny models trained on synthetic data with a fixed seed. They check the plumbing, **not** model accuracy. GitHub Actions runs lint and tests on every push. Scripts that hit live services are in `scripts/manual_checks/`.

## Models and evaluation status

The trained models are downloaded by `scripts/download_models.py`; the training code, datasets, splits and evaluation results are **not yet in this repository**, so no accuracy figures are claimed here. See [docs/MODELS.md](docs/MODELS.md) for what each model expects and what is needed to make results reproducible. The pest classifier's "severity" output is derived from model confidence and is not a measure of disease severity.

## Limitations

- Advice is generated by an LLM using model and rule outputs; it is not agronomic certification. Escalation to a human expert exists for that reason.
- Rule thresholds (humidity, NDVI, rain probability) are hand-set and not calibrated against field outcomes.
- Recent rainfall needs farm coordinates; without them it is reported as 0.
- Marathi text is currently detected as Hindi (same script).

## Authors

- [Tarush Jain](https://github.com/tarush-jain18)
- [Tanishka Singh](https://github.com/Tanscode24)

## License

[MIT](LICENSE)
