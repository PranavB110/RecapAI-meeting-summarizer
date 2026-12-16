"""
Orchestrates the full meeting-processing pipeline:
audio file -> transcription -> summarization -> persisted result.

Kept separate from the API layer so the pipeline logic is testable and
reusable independent of HTTP/FastAPI concerns.
"""
import os
import json
import shutil
import uuid
from pathlib import Path

from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models.meeting import Meeting, MeetingStatus
from app.providers.asr.factory import get_asr_provider
from app.providers.llm.factory import get_llm_provider

# Marker stored in Meeting.audio_path for live sessions, which have no audio file.
LIVE_AUDIO_PATH = "live://session"


def save_uploaded_audio(upload_file, settings: Settings) -> tuple[str, str]:
    """Saves an uploaded file to disk with a unique name. Returns (path, original_filename)."""
    original_filename = upload_file.filename or "unknown_audio"
    extension = Path(original_filename).suffix or ".audio"
    unique_name = f"{uuid.uuid4()}{extension}"
    destination = Path(settings.audio_storage_dir) / unique_name

    with open(destination, "wb") as buffer:
        shutil.copyfileobj(upload_file.file, buffer)

    return str(destination), original_filename


def create_meeting_record(db: Session, audio_path: str, original_filename: str, user_id: str) -> Meeting:
    meeting = Meeting(
        user_id=user_id,
        original_filename=original_filename,
        audio_path=audio_path,
        status=MeetingStatus.UPLOADED,
    )
    db.add(meeting)
    db.commit()
    db.refresh(meeting)
    return meeting


def process_meeting(meeting_id: str, db: Session, settings: Settings) -> None:
    """
    Runs the full pipeline for an uploaded recording: transcribe, then summarize.
    Designed to run as a background task after the upload response is sent,
    so the client doesn't have to wait for processing to finish.
    """
    meeting = db.query(Meeting).filter(Meeting.id == meeting_id).first()
    if meeting is None:
        return

    try:
        # --- Transcription ---
        meeting.status = MeetingStatus.TRANSCRIBING
        db.commit()

        asr_provider = get_asr_provider(settings)
        transcription = asr_provider.transcribe(meeting.audio_path, language="en")

        meeting.transcript = transcription.text
        meeting.asr_engine_used = settings.asr_engine
        meeting.status = MeetingStatus.TRANSCRIBED
        db.commit()

        _summarize_and_finish(meeting, db, settings)

    except Exception as exc:
        meeting.status = MeetingStatus.FAILED
        meeting.error_message = str(exc)
        db.commit()


def finalize_live_meeting(meeting_id: str, db: Session, settings: Settings) -> None:
    """
    Runs after a live session ends: the transcript already exists, so this
    only summarizes it and builds the searchable chunks.
    """
    meeting = db.query(Meeting).filter(Meeting.id == meeting_id).first()
    if meeting is None:
        return

    try:
        _summarize_and_finish(meeting, db, settings)
    except Exception as exc:
        meeting.status = MeetingStatus.FAILED
        meeting.error_message = str(exc)
        db.commit()


def _summarize_and_finish(meeting: Meeting, db: Session, settings: Settings) -> None:
    """Shared tail of both flows: summarize, mark completed, clean up audio, index for RAG."""
    # --- Summarization ---
    meeting.status = MeetingStatus.SUMMARIZING
    db.commit()

    llm_provider = get_llm_provider(settings)
    summary_result = llm_provider.summarize(meeting.transcript)

    meeting.summary = summary_result.summary
    meeting.key_decisions = json.dumps(summary_result.key_decisions)
    meeting.action_items = json.dumps(summary_result.action_items)
    meeting.llm_provider_used = settings.llm_provider
    meeting.status = MeetingStatus.COMPLETED
    db.commit()

    # Everything is now saved in the database, so the uploaded audio file
    # (if there is one; live sessions have none) has served its purpose.
    if meeting.audio_path and meeting.audio_path != LIVE_AUDIO_PATH:
        try:
            if os.path.exists(meeting.audio_path):
                os.remove(meeting.audio_path)
        except OSError as cleanup_err:
            print(f"Warning: could not delete audio file {meeting.audio_path}: {cleanup_err}")

    # --- Chunk + embed transcript for RAG Q&A ---
    generate_and_store_chunks(meeting, db, settings)


def generate_and_store_chunks(meeting: Meeting, db: Session, settings: Settings) -> None:
    """
    Splits the meeting's transcript into chunks, embeds each one via Gemini,
    and stores them for later retrieval (RAG Q&A). Runs once, after a
    meeting reaches COMPLETED.
    """
    from app.models.meeting_chunk import MeetingChunk
    from app.providers.embedding.factory import get_embedding_provider
    from app.services.chunking import chunk_text

    if not meeting.transcript:
        return

    chunks = chunk_text(meeting.transcript)
    if not chunks:
        return

    embedding_provider = get_embedding_provider(settings)
    vectors = embedding_provider.embed_batch(chunks)

    for index, (chunk, vector) in enumerate(zip(chunks, vectors)):
        db.add(MeetingChunk(
            meeting_id=meeting.id,
            chunk_index=index,
            chunk_text=chunk,
            embedding=vector,
        ))
    db.commit()