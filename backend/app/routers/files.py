import logging
import uuid
from pathlib import Path

from fastapi import APIRouter, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse

from app import database as db
from app.config import settings
from app.models.schemas import UploadedFileOut
from app.services.document_processor import extract_document
from app.services.image_service import process_uploaded_image
from app.services.ollama_client import OllamaError
from app.services.rag_service import chunk_sections, clean_text, rag_store

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/files", tags=["files"])


def _safe_unlink(path_str: str | None) -> None:
    if not path_str:
        return
    try:
        p = Path(path_str)
        if p.exists() and p.is_file():
            p.unlink()
    except Exception as exc:
        logger.warning("Could not delete local file %s: %s", path_str, exc)


@router.get("", response_model=list[UploadedFileOut])
def get_files(session_id: str | None = Query(default=None)) -> list[dict]:
    return db.list_uploaded_files(session_id=session_id)


@router.post("/upload", response_model=list[UploadedFileOut])
async def upload_files(
    files: list[UploadFile] = File(...),
    session_id: str | None = Form(default=None),
) -> list[dict]:
    if session_id and not db.get_session(session_id):
        raise HTTPException(status_code=404, detail="Target chat session not found")

    app_cfg = db.get_app_settings()
    embed_model = app_cfg["embed_model"]
    single_model_mode = bool(app_cfg["single_model_mode"])

    results: list[dict] = []

    for upload in files:
        orig_name = Path(upload.filename or "untitled").name
        ext = Path(orig_name).suffix.lower()

        is_doc = ext in settings.DOCUMENT_EXTENSIONS
        is_img = ext in settings.IMAGE_EXTENSIONS
        if not (is_doc or is_img):
            raise HTTPException(
                status_code=400,
                detail=(
                    f"Unsupported file type '{ext}' for '{orig_name}'. "
                    f"Supported docs: {', '.join(settings.DOCUMENT_EXTENSIONS)}; "
                    f"images: {', '.join(settings.IMAGE_EXTENSIONS)}"
                ),
            )

        content = await upload.read()
        size_bytes = len(content)
        if size_bytes == 0:
            raise HTTPException(status_code=400, detail=f"File '{orig_name}' is empty.")
        if size_bytes > settings.MAX_FILE_SIZE_BYTES:
            raise HTTPException(
                status_code=413,
                detail=f"File '{orig_name}' exceeds {settings.MAX_FILE_SIZE_BYTES // (1024*1024)} MB limit.",
            )

        file_id = str(uuid.uuid4())
        stored_path = settings.UPLOADS_DIR / f"{file_id}{ext}"
        stored_path.write_bytes(content)

        if is_img:
            try:
                processed = process_uploaded_image(stored_path, file_id=file_id)
            except Exception as exc:
                _safe_unlink(str(stored_path))
                raise HTTPException(status_code=400, detail=f"Invalid image '{orig_name}': {exc}") from exc

            extracted_path = settings.EXTRACTED_DIR / f"{file_id}.txt"
            extracted_path.write_text(processed.ocr_text, encoding="utf-8")

            record = db.insert_uploaded_file(
                {
                    "id": file_id,
                    "session_id": session_id,
                    "filename": orig_name,
                    "stored_path": str(stored_path),
                    "extracted_text_path": str(extracted_path),
                    "preview_path": str(processed.preview_path),
                    "extension": ext,
                    "file_kind": "image",
                    "size_bytes": size_bytes,
                    "page_count": 1,
                    "chunk_count": 0,
                    "ocr_used": processed.ocr_used,
                    "ocr_text_preview": processed.ocr_text[:280],
                    "width": processed.width,
                    "height": processed.height,
                    "status": "ready",
                }
            )
            results.append(record)
        else:
            try:
                extracted = extract_document(stored_path, ext)
            except Exception as exc:
                _safe_unlink(str(stored_path))
                raise HTTPException(
                    status_code=400,
                    detail=f"Failed to extract text from '{orig_name}': {exc}",
                ) from exc

            cleaned_full = clean_text(extracted.full_text)
            if not cleaned_full:
                _safe_unlink(str(stored_path))
                raise HTTPException(
                    status_code=400,
                    detail=f"No readable text could be extracted from '{orig_name}'.",
                )

            extracted_path = settings.EXTRACTED_DIR / f"{file_id}.txt"
            extracted_path.write_text(cleaned_full, encoding="utf-8")

            chunks = chunk_sections(
                extracted.sections,
                chunk_size_tokens=settings.CHUNK_SIZE_TOKENS,
                overlap_tokens=settings.CHUNK_OVERLAP_TOKENS,
            )
            try:
                chunk_count = await rag_store.add_document_chunks(
                    file_id=file_id,
                    filename=orig_name,
                    session_id=session_id,
                    file_kind="document",
                    chunks=chunks,
                    embed_model=embed_model,
                    single_model_mode=single_model_mode,
                )
            except OllamaError as exc:
                _safe_unlink(str(stored_path))
                _safe_unlink(str(extracted_path))
                raise HTTPException(status_code=503, detail=str(exc)) from exc

            record = db.insert_uploaded_file(
                {
                    "id": file_id,
                    "session_id": session_id,
                    "filename": orig_name,
                    "stored_path": str(stored_path),
                    "extracted_text_path": str(extracted_path),
                    "preview_path": None,
                    "extension": ext,
                    "file_kind": "document",
                    "size_bytes": size_bytes,
                    "page_count": extracted.page_count,
                    "chunk_count": chunk_count,
                    "ocr_used": extracted.ocr_used,
                    "ocr_text_preview": cleaned_full[:280],
                    "width": None,
                    "height": None,
                    "status": "ready",
                }
            )
            results.append(record)

    return results


@router.get("/{file_id}/preview")
def get_file_preview(file_id: str) -> FileResponse:
    rec = db.get_uploaded_file(file_id)
    if not rec:
        raise HTTPException(status_code=404, detail="File not found")
    if rec["file_kind"] != "image":
        raise HTTPException(status_code=400, detail="Preview image is only available for image files")

    preview = Path(rec["preview_path"]) if rec.get("preview_path") else None
    target = preview if (preview and preview.exists()) else Path(rec["stored_path"])
    if not target.exists():
        raise HTTPException(status_code=404, detail="Image file missing on disk")
    return FileResponse(path=str(target))


@router.get("/{file_id}/text")
def get_extracted_text(file_id: str) -> dict:
    rec = db.get_uploaded_file(file_id)
    if not rec:
        raise HTTPException(status_code=404, detail="File not found")
    text = ""
    if rec.get("extracted_text_path"):
        p = Path(rec["extracted_text_path"])
        if p.exists():
            text = p.read_text(encoding="utf-8", errors="replace")
    return {"file_id": file_id, "filename": rec["filename"], "text": text}


@router.delete("/{file_id}")
async def delete_file(file_id: str) -> dict:
    rec = db.delete_uploaded_file(file_id)
    if not rec:
        raise HTTPException(status_code=404, detail="File not found")

    if rec["file_kind"] == "document":
        await rag_store.delete_file(file_id)

    _safe_unlink(rec.get("stored_path"))
    _safe_unlink(rec.get("extracted_text_path"))
    _safe_unlink(rec.get("preview_path"))
    if rec["file_kind"] == "image":
        _safe_unlink(str(settings.UPLOADS_DIR / f"{file_id}_resized.jpg"))

    return {"deleted": True, "file_id": file_id}
