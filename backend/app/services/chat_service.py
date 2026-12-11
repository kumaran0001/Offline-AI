import json
import logging
from pathlib import Path
from typing import Any, AsyncGenerator

from app import database as db
from app.models.schemas import ChatStreamRequest
from app.services.image_service import encode_image_base64
from app.services.ollama_client import OllamaError, ollama_client
from app.services.rag_service import rag_store

logger = logging.getLogger(__name__)


def _sse(event: str, data: Any) -> str:
    payload = json.dumps(data, ensure_ascii=False)
    return f"event: {event}\ndata: {payload}\n\n"


def _derive_session_title(prompt: str) -> str:
    cleaned = " ".join(prompt.strip().split())
    if len(cleaned) <= 48:
        return cleaned or "New Chat"
    return cleaned[:45].rstrip() + "..."


async def stream_multimodal_chat(req: ChatStreamRequest) -> AsyncGenerator[str, None]:
    """
    Orchestrates General Chat, Document RAG, Image OCR + Vision, and Combined Multimodal Q&A
    while respecting 8 GB RAM single-model limits and emitting Server-Sent Events (SSE).
    """
    session = db.get_session(req.session_id)
    if not session:
        yield _sse("error", {"message": "Chat session not found."})
        return

    app_cfg = db.get_app_settings()
    chat_model = req.chat_model or app_cfg["chat_model"]
    vision_model = req.vision_model or app_cfg["vision_model"]
    embed_model = app_cfg["embed_model"]
    single_model_mode = bool(app_cfg["single_model_mode"])
    num_ctx = int(app_cfg["num_ctx"])
    top_k = max(1, min(8, req.top_k or app_cfg["top_k"]))

    # Resolve attached files for this turn
    attached_files = db.get_uploaded_files_by_ids(req.file_ids)
    attached_images = [f for f in attached_files if f["file_kind"] == "image"]
    attached_docs = [f for f in attached_files if f["file_kind"] == "document"]

    # Also find any session-scoped files if user didn't pass explicit file_ids
    session_files = db.list_uploaded_files(session_id=req.session_id)
    has_any_docs = bool(attached_docs) or any(f["file_kind"] == "document" for f in session_files)

    # Auto-title new chats on first user turn
    if session["title"] == "New Chat" and session["message_count"] == 0:
        updated = db.update_session_title(req.session_id, _derive_session_title(req.message))
        if updated:
            yield _sse("session_updated", {"session_id": req.session_id, "title": updated["title"]})

    # Persist user message immediately
    user_msg = db.add_message(
        session_id=req.session_id,
        role="user",
        content=req.message,
        attached_file_ids=[f["id"] for f in attached_files],
    )
    yield _sse("user_message", user_msg)

    # 1. Document Retrieval (RAG)
    sources: list[dict[str, Any]] = []
    rag_context_blocks: list[str] = []

    if req.use_rag and has_any_docs:
        yield _sse("status", {"stage": "retrieving", "detail": "Searching local knowledge base..."})
        doc_filter_ids = [f["id"] for f in attached_docs] if attached_docs else None
        try:
            hits = await rag_store.search(
                query=req.message,
                embed_model=embed_model,
                top_k=top_k,
                file_ids=doc_filter_ids,
                session_id=req.session_id if doc_filter_ids is None else None,
                single_model_mode=single_model_mode,
            )
            for idx, hit in enumerate(hits, start=1):
                page_str = f"Page {hit['page']}" if hit.get("page") else "Section 1"
                rag_context_blocks.append(
                    f"[Document Excerpt {idx} | File: {hit['filename']} | {page_str} | Score: {hit['score']}]\n{hit['text']}"
                )
                sources.append(
                    {
                        "file_id": hit["file_id"],
                        "filename": hit["filename"],
                        "page": hit.get("page"),
                        "chunk_index": hit.get("chunk_index"),
                        "score": hit["score"],
                        "excerpt": hit["text"][:280],
                        "file_type": "document",
                    }
                )
        except OllamaError as exc:
            yield _sse("notice", {"level": "warning", "message": f"RAG retrieval skipped: {exc}"})

    # 2. Image OCR + Vision Capability Verification
    image_ocr_blocks: list[str] = []
    encoded_images: list[str] = []
    use_vision_model = False

    if attached_images:
        yield _sse("status", {"stage": "vision", "detail": "Preparing image OCR & visual analysis..."})
        vision_supported = await ollama_client.verify_vision_support(vision_model)

        for img_rec in attached_images:
            img_path = Path(img_rec["stored_path"])
            # Prefer resized JPEG for low RAM vision inference
            resized_candidate = img_path.parent / f"{img_rec['id']}_resized.jpg"
            target_path = resized_candidate if resized_candidate.exists() else img_path

            ocr_text = ""
            if img_rec.get("extracted_text_path"):
                ext_path = Path(img_rec["extracted_text_path"])
                if ext_path.exists():
                    ocr_text = ext_path.read_text(encoding="utf-8", errors="replace").strip()

            if ocr_text:
                image_ocr_blocks.append(f"[OCR Text from Image: {img_rec['filename']}]\n{ocr_text}")

            sources.append(
                {
                    "file_id": img_rec["id"],
                    "filename": img_rec["filename"],
                    "page": None,
                    "chunk_index": None,
                    "score": None,
                    "excerpt": (ocr_text[:280] if ocr_text else "Visual image attachment"),
                    "file_type": "image",
                }
            )

            if vision_supported and target_path.exists():
                encoded_images.append(encode_image_base64(target_path))

        if vision_supported and encoded_images:
            use_vision_model = True
        else:
            yield _sse(
                "notice",
                {
                    "level": "warning",
                    "message": (
                        f"Selected model '{vision_model}' does not support image inputs. "
                        f"Falling back to Tesseract OCR text only with '{chat_model}'."
                    ),
                },
            )

    active_model = vision_model if use_vision_model else chat_model

    if sources:
        yield _sse("sources", {"sources": sources})

    # 3. Build System Prompt & Bounded Conversation History
    system_parts = [
        "You are a helpful, accurate offline multimodal AI assistant running 100% locally via Ollama.",
        "Follow these rules:",
        "- Answer clearly using clean Markdown when helpful.",
        "- If document excerpts are provided, ground your answer in them and cite filenames and page numbers (e.g., [filename, Page X]).",
        "- If image OCR text and/or attached images are provided, combine visual understanding with the OCR text accurately.",
        "- If both documents and images are provided, synthesize information across both sources.",
        "- Never invent facts, filenames, or page numbers not present in the context.",
    ]
    if not use_vision_model and attached_images:
        system_parts.append(
            "- Note: Vision input is unavailable for the active model; rely only on the provided Tesseract OCR text."
        )

    history = db.get_messages(req.session_id, limit=24)
    # Exclude the user message we just inserted at the end; we'll construct it with context + images
    prior_messages = [m for m in history if m["id"] != user_msg["id"]][-10:]

    ollama_messages: list[dict[str, Any]] = [{"role": "system", "content": "\n".join(system_parts)}]
    for msg in prior_messages:
        if msg["role"] in ("user", "assistant"):
            ollama_messages.append({"role": msg["role"], "content": msg["content"]})

    # Construct final user message with RAG + OCR context
    context_sections: list[str] = []
    if rag_context_blocks:
        context_sections.append("=== RETRIEVED DOCUMENT CONTEXT ===\n" + "\n\n".join(rag_context_blocks))
    if image_ocr_blocks:
        context_sections.append("=== IMAGE OCR EXTRACTED TEXT ===\n" + "\n\n".join(image_ocr_blocks))

    if context_sections:
        final_user_text = (
            "\n\n".join(context_sections)
            + f"\n\n=== USER QUESTION ===\n{req.message}"
        )
    else:
        final_user_text = req.message

    user_payload: dict[str, Any] = {"role": "user", "content": final_user_text}
    if use_vision_model and encoded_images:
        user_payload["images"] = encoded_images

    ollama_messages.append(user_payload)

    # 4. Stream tokens from Ollama
    yield _sse("status", {"stage": "generating", "model": active_model, "detail": f"Generating with {active_model}..."})

    full_response_parts: list[str] = []
    try:
        async for chunk in ollama_client.stream_chat(
            model_name=active_model,
            messages=ollama_messages,
            num_ctx=num_ctx,
            temperature=req.temperature,
            single_model_mode=single_model_mode,
        ):
            msg_obj = chunk.get("message") or {}
            token = msg_obj.get("content") or ""
            thinking = msg_obj.get("thinking") or ""
            if thinking:
                yield _sse("thinking", {"token": thinking})
            if token:
                full_response_parts.append(token)
                yield _sse("token", {"token": token})
            if chunk.get("done"):
                break
    except OllamaError as exc:
        logger.error("Streaming error: %s", exc)
        yield _sse("error", {"message": str(exc)})
        return
    except Exception as exc:
        logger.exception("Unexpected chat streaming error")
        yield _sse("error", {"message": f"Unexpected backend error: {exc}"})
        return

    final_content = "".join(full_response_parts).strip()
    if not final_content:
        final_content = "I could not generate a response. Please verify the selected Ollama model and try again."

    saved_assistant = db.add_message(
        session_id=req.session_id,
        role="assistant",
        content=final_content,
        model_used=active_model,
        sources=sources,
    )
    yield _sse("done", {"message": saved_assistant})
