"""ORM model representing a single embedded chunk of a meeting's transcript."""
import uuid
from datetime import datetime, timezone

from sqlalchemy import Column, String, Text, DateTime, ForeignKey, Integer
from pgvector.sqlalchemy import Vector

from app.db.session import Base

# Gemini's gemini-embedding-001 model outputs 3072-dimensional vectors.
EMBEDDING_DIM = 3072


def _uuid() -> str:
    return str(uuid.uuid4())


def _now() -> datetime:
    return datetime.now(timezone.utc)


class MeetingChunk(Base):
    __tablename__ = "meeting_chunks"

    id = Column(String, primary_key=True, default=_uuid)
    meeting_id = Column(String, ForeignKey("meetings.id"), nullable=False, index=True)

    chunk_index = Column(Integer, nullable=False)  # order within the transcript
    chunk_text = Column(Text, nullable=False)
    embedding = Column(Vector(EMBEDDING_DIM), nullable=False)

    created_at = Column(DateTime, default=_now, nullable=False)