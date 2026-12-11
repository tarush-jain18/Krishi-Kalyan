import pytest

from app.core.exceptions import ValidationException
from app.engine.decision_engine import DEFAULT_IMAGE_MESSAGE, DecisionEngine
from app.engine.farm_snapshot_builder import FarmSnapshotBuilder
from datetime import datetime

from app.services.weather.models import WeatherSnapshot


class FakeContextBuilder:
    def build(self, user_id):
        return {
            "farm": {"current_crop": "Cotton", "district": "Karimnagar", "latitude": 18.4, "longitude": 79.1},
            "soil": {"N": 90, "P": 40, "K": 40, "ph": 6.8},
            "weather": WeatherSnapshot(
                district="Karimnagar",
                temperature=28.0,
                humidity=60,
                rainfall=0.0,
                wind_speed=8.0,
                rain_probability=20,
                condition="Clear",
                observed_at=datetime(2026, 12, 1, 9, 0),
            ),
            "crop_health": {"ndvi": 0.5},
        }


class FakeLLM:
    def __init__(self):
        self.calls = []

    def chat(self, prompt, context):
        self.calls.append((prompt, context))
        return "advice", None


@pytest.fixture
def engine():
    return DecisionEngine(context_builder_service=FakeContextBuilder(), llm_service=FakeLLM())


def test_process_builds_snapshot_and_calls_llm(engine):
    response, context = engine.process("u1", "Should I irrigate today?")
    assert response == "advice"
    assert context["snapshot"]["N"] == 90
    assert context["snapshot"]["temperature"] == 28.0
    assert context["detected_language"] == "en"


def test_image_only_request_is_accepted(engine):
    """Regression (KK-5): a photo without a caption used to be rejected."""
    _, context = engine.process("u1", "", image_path="/tmp/leaf.jpg")
    prompt, _ = engine.llm_service.calls[0]
    assert DEFAULT_IMAGE_MESSAGE in prompt
    assert context["image_path"] == "/tmp/leaf.jpg"


def test_empty_message_without_image_rejected(engine):
    with pytest.raises(ValidationException):
        engine.process("u1", "   ")


def test_missing_user_rejected(engine):
    with pytest.raises(ValidationException):
        engine.process("", "hello")


@pytest.mark.parametrize(
    "text,expected",
    [
        ("मेरी फसल में कीड़े लगे हैं", "hi"),
        ("నా పంటకు నీరు కావాలా", "te"),
        ("ನನ್ನ ಬೆಳೆಗೆ ರೋಗ ಬಂದಿದೆ", "kn"),
        ("என் பயிருக்கு தண்ணீர் வேண்டுமா", "ta"),
        ("મારા પાકમાં રોગ છે", "gu"),
        ("ਮੇਰੀ ਫਸਲ ਵਿੱਚ ਕੀੜੇ ਹਨ", "pa"),
        ("আমার ফসলে পোকা লেগেছে", "bn"),
        ("എന്റെ വിളയിൽ രോഗം", "ml"),
        ("ମୋ ଫସଲରେ ପୋକ", "or"),
        ("mera khet mein pani kitna dena hai", "hinglish"),
        ("Should I irrigate my cotton today?", "en"),
        ("spray the field tomorrow", "en"),
        ("", "en"),
    ],
)
def test_detect_language(text, expected):
    assert DecisionEngine.detect_language(text) == expected


def test_single_hinglish_word_is_not_enough():
    assert DecisionEngine.detect_language("Is the pani level fine?") == "en"


def test_snapshot_builder_handles_missing_sections():
    snapshot = FarmSnapshotBuilder().build({})
    assert snapshot["N"] is None
    assert snapshot["temperature"] is None
    assert snapshot["rainfall"] == 0.0
