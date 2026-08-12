"""RAG answer generation via Gemini."""
import google.generativeai as genai

from app.providers.qa.base import QAProvider

GENERATION_MODEL = "models/gemini-flash-latest"

SYSTEM_INSTRUCTION = (
    "You answer questions about a meeting using ONLY the transcript excerpts "
    "provided as context. If the answer isn't in the context, say you don't "
    "have enough information from the meeting to answer that — do not guess "
    "or use outside knowledge. Be concise and direct."
)


class GeminiQAProvider(QAProvider):
    def __init__(self, api_key: str):
        genai.configure(api_key=api_key)
        self.model = genai.GenerativeModel(
            model_name=GENERATION_MODEL,
            system_instruction=SYSTEM_INSTRUCTION,
        )

    def answer(self, question: str, context_chunks: list[str]) -> str:
        context = "\n\n---\n\n".join(context_chunks)
        prompt = f"Meeting transcript excerpts:\n\n{context}\n\nQuestion: {question}"
        response = self.model.generate_content(prompt)
        return response.text