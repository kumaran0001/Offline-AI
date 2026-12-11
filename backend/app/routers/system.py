from fastapi import APIRouter, HTTPException

from app import database as db
from app.config import settings
from app.models.schemas import AppSettingsOut, AppSettingsUpdate, ModelInfoOut
from app.services.ollama_client import OllamaError, ollama_client
from app.services.rag_service import rag_store

router = APIRouter(prefix="/api", tags=["system"])


@router.get("/health")
async def health_check() -> dict:
    ollama_ok = await ollama_client.is_healthy()
    running = await ollama_client.list_running_models() if ollama_ok else []
    return {
        "status": "ok",
        "offline_mode": True,
        "ollama_connected": ollama_ok,
        "ollama_url": settings.OLLAMA_BASE_URL,
        "running_models": running,
        "tesseract_available": bool(settings.TESSERACT_CMD),
        "tesseract_path": settings.TESSERACT_CMD,
        "faiss_vectors": rag_store.index.ntotal if rag_store.index else 0,
    }


@router.get("/models", response_model=list[ModelInfoOut])
async def get_models() -> list[dict]:
    try:
        return await ollama_client.list_models()
    except OllamaError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.post("/models/unload")
async def unload_active_models() -> dict:
    running = await ollama_client.list_running_models()
    for model_name in running:
        await ollama_client.unload_model(model_name)
    return {"unloaded": running}


@router.get("/settings", response_model=AppSettingsOut)
def get_settings() -> dict:
    cfg = db.get_app_settings()
    return {
        **cfg,
        "chunk_size_tokens": settings.CHUNK_SIZE_TOKENS,
        "chunk_overlap_tokens": settings.CHUNK_OVERLAP_TOKENS,
        "tesseract_available": bool(settings.TESSERACT_CMD),
        "tesseract_path": settings.TESSERACT_CMD,
    }


@router.put("/settings", response_model=AppSettingsOut)
def save_settings(payload: AppSettingsUpdate) -> dict:
    updates = {
        "chat_model": payload.chat_model,
        "vision_model": payload.vision_model,
        "embed_model": payload.embed_model,
        "single_model_mode": payload.single_model_mode,
        "num_ctx": payload.num_ctx,
        "top_k": payload.top_k,
        "temperature": payload.temperature,
    }
    cfg = db.update_app_settings(updates)
    return {
        **cfg,
        "chunk_size_tokens": settings.CHUNK_SIZE_TOKENS,
        "chunk_overlap_tokens": settings.CHUNK_OVERLAP_TOKENS,
        "tesseract_available": bool(settings.TESSERACT_CMD),
        "tesseract_path": settings.TESSERACT_CMD,
    }
