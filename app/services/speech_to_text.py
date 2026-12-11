from typing import Any, Dict


class SpeechToTextService:
    """faster-whisper transcription. The model is loaded on first use."""

    def __init__(self, model_size: str = "base") -> None:
        self.model_size = model_size
        self.model = None

    def _load(self) -> None:
        if self.model is None:
            from faster_whisper import WhisperModel  # heavy import, only needed for voice

            self.model = WhisperModel(self.model_size, device="cpu", compute_type="int8")

    def transcribe(self, audio_path: str) -> Dict[str, Any]:
        self._load()
        segments, info = self.model.transcribe(audio_path, beam_size=5, vad_filter=True)
        transcript = " ".join(segment.text.strip() for segment in segments)
        return {
            "text": transcript.strip(),
            "language": info.language,
            "language_probability": round(info.language_probability, 2),
        }


speech_to_text_service = SpeechToTextService()
