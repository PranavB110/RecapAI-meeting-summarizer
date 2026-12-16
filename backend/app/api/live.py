"""Live meeting endpoints: start a session, send audio segments, end it."""
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.deps import get_current_user
from app.db.session import get_db
from app.models.meeting import Meeting, MeetingStatus
from app.models.user import User
from app.providers.asr.factory import get_asr_provider
from app.schemas.live import LiveSegmentResponse, LiveStartRequest
from app.schemas.meeting import MeetingCreatedResponse
from app.services.meeting_service import LIVE_AUDIO_PATH, finalize_live_meeting

router = APIRouter(prefix="/live", tags=["live"])

ALLOWED_SEGMENT_EXTENSIONS = {".webm", ".ogg", ".mp4", ".m4a", ".wav", ".mp3"}
MAX_SEGMENT_BYTES = 10 * 1024 * 1024  # 10 MB per segment
MIN_SEGMENT_BYTES = 2000              # anything smaller is effectively silence


def _get_active_live_meeting(db: Session, meeting_id: str, user: User) -> Meeting:
    """Loads the user's meeting and checks it is a live session still accepting audio."""
    meeting = (
        db.query(Meeting)
        .filter(Meeting.id == meeting_id, Meeting.user_id == user.id)
        .first()
    )
    if meeting is None:
        raise HTTPException(status_code=404, detail="Meeting not found")
    if meeting.audio_path != LIVE_AUDIO_PATH or meeting.status != MeetingStatus.TRANSCRIBING:
        raise HTTPException(status_code=400, detail="This is not an active live session.")
    return meeting


@router.post("", response_model=MeetingCreatedResponse, status_code=201)
def start_live_meeting(
    payload: LiveStartRequest | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Starts a live session. Audio segments are then sent to /live/{id}/segment."""
    title = ((payload.title if payload else None) or "").strip()[:120]
    if not title:
        title = "Live meeting " + datetime.now(timezone.utc).strftime("%d %b %Y, %H:%M UTC")

    meeting = Meeting(
        user_id=current_user.id,
        original_filename=title,
        audio_path=LIVE_AUDIO_PATH,
        status=MeetingStatus.TRANSCRIBING,
        transcript="",
    )
    db.add(meeting)
    db.commit()
    db.refresh(meeting)

    return MeetingCreatedResponse(
        id=meeting.id,
        status=meeting.status.value,
        original_filename=meeting.original_filename,
    )


@router.post("/{meeting_id}/segment", response_model=LiveSegmentResponse)
def add_segment(
    meeting_id: str,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Transcribes one audio segment and appends its text to the meeting transcript."""
    meeting = _get_active_live_meeting(db, meeting_id, current_user)
    settings = get_settings()

    data = file.file.read(MAX_SEGMENT_BYTES + 1)
    if len(data) > MAX_SEGMENT_BYTES:
        raise HTTPException(status_code=413, detail="Audio segment is too large.")
    if len(data) < MIN_SEGMENT_BYTES:
        return LiveSegmentResponse(text="")

    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in ALLOWED_SEGMENT_EXTENSIONS:
        suffix = ".webm"

    fd, tmp_path = tempfile.mkstemp(suffix=suffix, dir=settings.audio_storage_dir)
    try:
        with os.fdopen(fd, "wb") as tmp:
            tmp.write(data)
        result = get_asr_provider(settings).transcribe(tmp_path, language="en")
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Transcription failed: {exc}")
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)

    text = (result.text or "").strip()
    if text:
        meeting.transcript = f"{meeting.transcript} {text}".strip() if meeting.transcript else text
        db.commit()

    return LiveSegmentResponse(text=text)


@router.post("/{meeting_id}/end", response_model=MeetingCreatedResponse)
def end_live_meeting(
    meeting_id: str,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Ends the session and runs summarize, chunk and embed on the captured transcript."""
    meeting = _get_active_live_meeting(db, meeting_id, current_user)
    settings = get_settings()

    if not (meeting.transcript or "").strip():
        meeting.status = MeetingStatus.FAILED
        meeting.error_message = "No speech was captured, so there was nothing to summarize."
        db.commit()
        raise HTTPException(status_code=400, detail=meeting.error_message)

    meeting.asr_engine_used = settings.asr_engine
    meeting.status = MeetingStatus.TRANSCRIBED
    db.commit()

    background_tasks.add_task(finalize_live_meeting, meeting.id, db, settings)

    return MeetingCreatedResponse(
        id=meeting.id,
        status=meeting.status.value,
        original_filename=meeting.original_filename,
    )