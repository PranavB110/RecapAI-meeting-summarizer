"""Picks the ASR provider based on config — this is the config-switchable part."""
from app.core.config import Settings
from app.providers.asr.base import ASRProvider
from app.providers.asr.groq_asr_provider import GroqASRProvider


def get_asr_provider(settings: Settings) -> ASRProvider:
    if settings.asr_engine == "groq":
        if not settings.groq_api_key:
            raise ValueError("ASR_ENGINE=groq requires GROQ_API_KEY to be set")
        return GroqASRProvider(api_key=settings.groq_api_key)

    raise ValueError(f"Unknown ASR_ENGINE: {settings.asr_engine}")