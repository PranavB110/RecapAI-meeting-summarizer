"""API routes for uploading and retrieving meeting summaries."""
import json

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, UploadFile, File
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.deps import get_current_user
from app.db.session import get_db
from app.models.meeting import Meeting
from app.models.user import User
from app.schemas.meeting import MeetingCreatedResponse, MeetingDetailResponse, MeetingListItem
from app.services.meeting_service import (
    create_meeting_record,
    process_meeting,
    save_uploaded_audio,
)

from sqlalchemy import select

from app.models.meeting_chunk import MeetingChunk
from app.providers.embedding.factory import get_embedding_provider
from app.providers.qa.factory import get_qa_provider
from app.schemas.ask import AskRequest, AskResponse

router = APIRouter(prefix="/meetings", tags=["meetings"])

ALLOWED_EXTENSIONS = {".mp3", ".wav", ".m4a", ".mp4", ".webm", ".ogg"}


@router.post("", response_model=MeetingCreatedResponse, status_code=201)
def upload_meeting(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Upload a meeting audio file. Processing (transcription + summarization)
    runs in the background — poll GET /meetings/{id} for status/results.
    """
    settings = get_settings()

    filename = file.filename or ""
    extension = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{extension}'. Allowed: {sorted(ALLOWED_EXTENSIONS)}",
        )

    audio_path, original_filename = save_uploaded_audio(file, settings)
    meeting = create_meeting_record(db, audio_path, original_filename, current_user.id)

    background_tasks.add_task(process_meeting, meeting.id, db, settings)

    return MeetingCreatedResponse(
        id=meeting.id,
        status=meeting.status.value,
        original_filename=meeting.original_filename,
    )


@router.get("/{meeting_id}", response_model=MeetingDetailResponse)
def get_meeting(
    meeting_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Poll this endpoint to check processing status and retrieve results."""
    meeting = (
        db.query(Meeting)
        .filter(Meeting.id == meeting_id, Meeting.user_id == current_user.id)
        .first()
    )
    if meeting is None:
        raise HTTPException(status_code=404, detail="Meeting not found")

    return MeetingDetailResponse(
        id=meeting.id,
        original_filename=meeting.original_filename,
        status=meeting.status.value,
        error_message=meeting.error_message,
        transcript=meeting.transcript,
        summary=meeting.summary,
        action_items=json.loads(meeting.action_items) if meeting.action_items else None,
        key_decisions=json.loads(meeting.key_decisions) if meeting.key_decisions else None,
        asr_engine_used=meeting.asr_engine_used,
        llm_provider_used=meeting.llm_provider_used,
        created_at=meeting.created_at,
        updated_at=meeting.updated_at,
    )

@router.post("/{meeting_id}/ask", response_model=AskResponse)
def ask_meeting(
    meeting_id: str,
    payload: AskRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Ask a question about a specific meeting, answered via RAG over its transcript chunks."""
    settings = get_settings()

    meeting = (
        db.query(Meeting)
        .filter(Meeting.id == meeting_id, Meeting.user_id == current_user.id)
        .first()
    )
    if meeting is None:
        raise HTTPException(status_code=404, detail="Meeting not found")

    if meeting.status.value != "completed":
        raise HTTPException(
            status_code=400,
            detail="This meeting hasn't finished processing yet — no transcript available to search.",
        )

    # Embed the question, then find the most relevant chunks for THIS meeting only.
    embedding_provider = get_embedding_provider(settings)
    question_vector = embedding_provider.embed(payload.question)

    top_chunks = (
        db.query(MeetingChunk)
        .filter(MeetingChunk.meeting_id == meeting_id)
        .order_by(MeetingChunk.embedding.cosine_distance(question_vector))
        .limit(5)
        .all()
    )

    if not top_chunks:
        raise HTTPException(
            status_code=400,
            detail="No searchable content found for this meeting yet.",
        )

    context_texts = [chunk.chunk_text for chunk in top_chunks]

    qa_provider = get_qa_provider(settings)
    answer = qa_provider.answer(payload.question, context_texts)

    return AskResponse(question=payload.question, answer=answer)

@router.get("", response_model=list[MeetingListItem])
def list_meetings(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List the logged-in user's meetings, most recent first."""
    meetings = (
        db.query(Meeting)
        .filter(Meeting.user_id == current_user.id)
        .order_by(Meeting.created_at.desc())
        .all()
    )
    return meetings