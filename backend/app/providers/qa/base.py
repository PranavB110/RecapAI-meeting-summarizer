"""Abstract interface for RAG answer-generation providers."""
from abc import ABC, abstractmethod


class QAProvider(ABC):
    @abstractmethod
    def answer(self, question: str, context_chunks: list[str]) -> str:
        """Answers a question using only the given context chunks."""
        raise NotImplementedError