"""Picks the QA provider based on config."""
from app.core.config import Settings
from app.providers.qa.base import QAProvider
from app.providers.qa.gemini_qa_provider import GeminiQAProvider


def get_qa_provider(settings: Settings) -> QAProvider:
    if settings.qa_provider == "gemini":
        if not settings.gemini_api_key:
            raise ValueError("QA_PROVIDER=gemini requires GEMINI_API_KEY to be set")
        return GeminiQAProvider(api_key=settings.gemini_api_key)

    raise ValueError(f"Unknown QA_PROVIDER: {settings.qa_provider}")