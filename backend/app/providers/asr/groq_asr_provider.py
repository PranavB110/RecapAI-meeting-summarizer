"""Cloud ASR via Groq's hosted Whisper API (same Whisper model, no local compute)."""
from groq import Groq

from app.providers.asr.base import ASRProvider, TranscriptionResult


class GroqASRProvider(ASRProvider):
    def __init__(self, api_key: str, model: str = "whisper-large-v3-turbo"):
        self.client = Groq(api_key=api_key)
        self.model = model

    def transcribe(self, audio_path: str, language: str | None = None) -> TranscriptionResult:
        with open(audio_path, "rb") as audio_file:
            response = self.client.audio.transcriptions.create(
                file=(audio_path, audio_file.read()),
                model=self.model,
                language=language,
                response_format="verbose_json",
            )

        return TranscriptionResult(
            text=response.text.strip(),
            language=getattr(response, "language", language),
            duration_seconds=getattr(response, "duration", None),
        )