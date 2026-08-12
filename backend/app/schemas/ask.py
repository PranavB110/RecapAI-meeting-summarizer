"""Pydantic schemas for the meeting Q&A (RAG) endpoint."""
from pydantic import BaseModel


class AskRequest(BaseModel):
    question: str


class AskResponse(BaseModel):
    question: str
    answer: str