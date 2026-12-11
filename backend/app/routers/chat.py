from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

from app import database as db
from app.models.schemas import (
    ChatStreamRequest,
    MessageOut,
    SessionCreate,
    SessionOut,
    SessionUpdate,
)
from app.services.chat_service import stream_multimodal_chat

router = APIRouter(prefix="/api", tags=["chat"])


@router.get("/sessions", response_model=list[SessionOut])
def list_sessions() -> list[dict]:
    return db.list_sessions()


@router.post("/sessions", response_model=SessionOut)
def create_session(payload: SessionCreate | None = None) -> dict:
    title = payload.title if payload else "New Chat"
    return db.create_session(title=title)


@router.patch("/sessions/{session_id}", response_model=SessionOut)
def rename_session(session_id: str, payload: SessionUpdate) -> dict:
    updated = db.update_session_title(session_id, payload.title)
    if not updated:
        raise HTTPException(status_code=404, detail="Session not found")
    return updated


@router.delete("/sessions/{session_id}")
def delete_session(session_id: str) -> dict:
    ok = db.delete_session(session_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Session not found")
    return {"deleted": True, "session_id": session_id}


@router.get("/sessions/{session_id}/messages", response_model=list[MessageOut])
def get_session_messages(session_id: str) -> list[dict]:
    if not db.get_session(session_id):
        raise HTTPException(status_code=404, detail="Session not found")
    return db.get_messages(session_id)


@router.post("/chat/stream")
async def chat_stream(payload: ChatStreamRequest) -> StreamingResponse:
    if not db.get_session(payload.session_id):
        raise HTTPException(status_code=404, detail="Session not found")
    return StreamingResponse(
        stream_multimodal_chat(payload),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
