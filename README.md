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

### 1. Install

```bash
git clone https://github.com/tarush-jain18/Krishi-Kalyan.git
cd Krishi-Kalyan
python3.11 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
python scripts/download_models.py     # downloads the ML models into app/ml/models/
```

### 2. Configure

Create a `.env` file in the project root:

```env
GEMINI_API_KEY_1=your_gemini_key        # GEMINI_API_KEY_2..8 optional, used for rotation
TELEGRAM_BOT_TOKEN=your_bot_token
BASE_URL=https://your-public-url        # Telegram webhook is registered at BASE_URL/telegram/webhook
WEATHER_API_KEY=your_openweathermap_key

# Firebase: either a JSON string here, or a firebase_key.json file in the project root
FIREBASE_CREDENTIALS={"type":"service_account",...}

# Google Earth Engine service account
EARTH_ENGINE_SERVICE_ACCOUNT=...
EARTH_ENGINE_CREDENTIALS={...}
```

For local development, expose the server with a tunnel (e.g. ngrok) and use that URL as `BASE_URL`.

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

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | Health check |
| POST | `/chat` | Text query (`message`, `user_id`) |
| POST | `/chat/image` | Query with a crop photo |
| POST | `/voice` | Voice query |
| POST | `/telegram/webhook` | Telegram updates |
| GET | `/expert/tickets` | Open expert tickets |
| POST | `/expert/reply` | Agronomist reply → farmer |
| GET | `/context/{user_id}` | Farmer context (debug) |

Interactive docs at `/docs`.

## Authors

- [Tarush Jain](https://github.com/tarush-jain18)
- [Tanishka Singh](https://github.com/Tanscode24)

## License

[MIT](LICENSE)
