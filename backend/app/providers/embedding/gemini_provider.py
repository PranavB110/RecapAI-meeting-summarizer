"""Text embeddings via Gemini's gemini-embedding-001 model (free tier)."""
import google.generativeai as genai

from app.providers.embedding.base import EmbeddingProvider

EMBEDDING_MODEL = "models/gemini-embedding-001"


class GeminiEmbeddingProvider(EmbeddingProvider):
    def __init__(self, api_key: str):
        genai.configure(api_key=api_key)

    def embed(self, text: str) -> list[float]:
        result = genai.embed_content(model=EMBEDDING_MODEL, content=text)
        return result["embedding"]

    def embed_batch(self, texts: list[str]) -> list[list[float]]:
        result = genai.embed_content(model=EMBEDDING_MODEL, content=texts)
        return result["embedding"]