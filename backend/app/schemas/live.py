"""Schemas for live (in-meeting) transcription."""
from typing import Optional

from pydantic import BaseModel


class LiveStartRequest(BaseModel):
    title: Optional[str] = None


class LiveSegmentResponse(BaseModel):
    text: str