"""Cloud LLM summarization via Gemini."""
import json

import google.generativeai as genai

from app.providers.llm.base import LLMProvider, SummaryResult
from app.providers.llm.prompts import SUMMARIZATION_SYSTEM_PROMPT, build_summarization_prompt

GENERATION_MODEL = "models/gemini-flash-latest"


class GeminiLLMProvider(LLMProvider):
    def __init__(self, api_key: str):
        genai.configure(api_key=api_key)
        self.model = genai.GenerativeModel(
            model_name=GENERATION_MODEL,
            system_instruction=SUMMARIZATION_SYSTEM_PROMPT,
        )

    def summarize(self, transcript: str) -> SummaryResult:
        response = self.model.generate_content(
            build_summarization_prompt(transcript),
            generation_config=genai.types.GenerationConfig(
                response_mime_type="application/json",
            ),
        )
        data = json.loads(response.text)

        return SummaryResult(
            summary=data.get("summary", ""),
            key_decisions=data.get("key_decisions", []),
            action_items=data.get("action_items", []),
        )