"""Picks the embedding provider based on config."""
from app.core.config import Settings
from app.providers.embedding.base import EmbeddingProvider
from app.providers.embedding.gemini_provider import GeminiEmbeddingProvider


def get_embedding_provider(settings: Settings) -> EmbeddingProvider:
    if settings.embedding_provider == "gemini":
        if not settings.gemini_api_key:
            raise ValueError("EMBEDDING_PROVIDER=gemini requires GEMINI_API_KEY to be set")
        return GeminiEmbeddingProvider(api_key=settings.gemini_api_key)

    raise ValueError(f"Unknown EMBEDDING_PROVIDER: {settings.embedding_provider}")