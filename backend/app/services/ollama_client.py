import asyncio
import json
import logging
from typing import Any, AsyncGenerator

import httpx

from app.config import settings

logger = logging.getLogger(__name__)


class OllamaError(RuntimeError):
    """Raised when Ollama is unreachable or returns an error."""


class OllamaClient:
    """Async client for local Ollama with single-model RAM optimization."""

    def __init__(self, base_url: str | None = None) -> None:
        self.base_url = (base_url or settings.OLLAMA_BASE_URL).rstrip("/")
        self._active_lock = asyncio.Lock()
        self._last_loaded_model: str | None = None

    async def is_healthy(self) -> bool:
        try:
            async with httpx.AsyncClient(timeout=3.0) as client:
                resp = await client.get(f"{self.base_url}/api/tags")
                return resp.status_code == 200
        except Exception:
            return False

    async def list_running_models(self) -> list[str]:
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                resp = await client.get(f"{self.base_url}/api/ps")
                if resp.status_code != 200:
                    return []
                data = resp.json()
                return [m.get("name", "") for m in data.get("models", []) if m.get("name")]
        except Exception:
            return []

    async def list_models(self) -> list[dict[str, Any]]:
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                resp = await client.get(f"{self.base_url}/api/tags")
                resp.raise_for_status()
                raw_models = resp.json().get("models", [])
        except Exception as exc:
            raise OllamaError(
                f"Cannot connect to Ollama at {self.base_url}. Ensure Ollama is running."
            ) from exc

        running = set(await self.list_running_models())
        models: list[dict[str, Any]] = []
        for item in raw_models:
            name = item.get("name", "")
            details = item.get("details") or {}
            caps = list(item.get("capabilities") or [])

            # Fallback capability probe via /api/show if capabilities omitted
            if not caps and name:
                caps = await self._probe_capabilities(name)

            family = (details.get("family") or "").lower()
            families = [f.lower() for f in (details.get("families") or [])]
            is_embedding = "embedding" in caps or "bert" in family or "embed" in name.lower()
            supports_vision = "vision" in caps or "clip" in families or "vl" in family

            size_bytes = int(item.get("size") or 0)
            models.append(
                {
                    "name": name,
                    "size_bytes": size_bytes,
                    "size_gb": round(size_bytes / (1024**3), 2),
                    "parameter_size": details.get("parameter_size"),
                    "quantization": details.get("quantization_level"),
                    "family": details.get("family"),
                    "capabilities": caps,
                    "supports_vision": supports_vision,
                    "is_embedding": is_embedding,
                    "is_loaded": name in running,
                }
            )
        return models

    async def _probe_capabilities(self, model_name: str) -> list[str]:
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                resp = await client.post(
                    f"{self.base_url}/api/show",
                    json={"model": model_name},
                )
                if resp.status_code == 200:
                    data = resp.json()
                    return list(data.get("capabilities") or [])
        except Exception:
            pass
        return []

    async def verify_vision_support(self, model_name: str) -> bool:
        models = await self.list_models()
        for model in models:
            if model["name"] == model_name:
                return bool(model["supports_vision"])
        caps = await self._probe_capabilities(model_name)
        return "vision" in caps

    async def unload_model(self, model_name: str) -> None:
        """Immediately release a model from RAM using keep_alive=0."""
        if not model_name:
            return
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                # Use embed endpoint for embedding models, generate for completion models
                if "embed" in model_name.lower():
                    await client.post(
                        f"{self.base_url}/api/embed",
                        json={"model": model_name, "input": "", "keep_alive": 0},
                    )
                else:
                    await client.post(
                        f"{self.base_url}/api/generate",
                        json={"model": model_name, "prompt": "", "keep_alive": 0},
                    )
        except Exception as exc:
            logger.debug("Unload model %s skipped: %s", model_name, exc)

    async def ensure_single_model_slot(self, target_model: str, single_model_mode: bool = True) -> None:
        """Unload other models currently in RAM before loading target_model (for 8 GB RAM laptops)."""
        if not single_model_mode:
            self._last_loaded_model = target_model
            return

        async with self._active_lock:
            running = await self.list_running_models()
            for loaded in running:
                if loaded != target_model:
                    logger.info("RAM optimization: unloading '%s' before loading '%s'", loaded, target_model)
                    await self.unload_model(loaded)
            if self._last_loaded_model and self._last_loaded_model != target_model:
                if self._last_loaded_model not in running:
                    await self.unload_model(self._last_loaded_model)
            self._last_loaded_model = target_model

    async def embed_texts(
        self,
        texts: list[str],
        model_name: str | None = None,
        single_model_mode: bool = True,
        unload_after: bool = True,
    ) -> list[list[float]]:
        if not texts:
            return []
        embed_model = model_name or settings.DEFAULT_EMBED_MODEL
        await self.ensure_single_model_slot(embed_model, single_model_mode=single_model_mode)

        vectors: list[list[float]] = []
        batch_size = 16
        try:
            async with httpx.AsyncClient(timeout=120.0) as client:
                for i in range(0, len(texts), batch_size):
                    batch = texts[i : i + batch_size]
                    resp = await client.post(
                        f"{self.base_url}/api/embed",
                        json={
                            "model": embed_model,
                            "input": batch,
                            "keep_alive": 0 if (unload_after and single_model_mode and i + batch_size >= len(texts)) else settings.OLLAMA_KEEP_ALIVE,
                        },
                    )
                    if resp.status_code != 200:
                        raise OllamaError(f"Embedding failed ({resp.status_code}): {resp.text}")
                    data = resp.json()
                    batch_vecs = data.get("embeddings") or []
                    if len(batch_vecs) != len(batch):
                        raise OllamaError("Ollama embedding response count mismatch.")
                    vectors.extend(batch_vecs)
        except httpx.HTTPError as exc:
            raise OllamaError(f"Failed to compute local embeddings via Ollama: {exc}") from exc

        if unload_after and single_model_mode:
            await self.unload_model(embed_model)
            if self._last_loaded_model == embed_model:
                self._last_loaded_model = None

        return vectors

    async def stream_chat(
        self,
        model_name: str,
        messages: list[dict[str, Any]],
        num_ctx: int = 4096,
        temperature: float = 0.4,
        single_model_mode: bool = True,
    ) -> AsyncGenerator[dict[str, Any], None]:
        """Stream chat tokens from local Ollama /api/chat endpoint."""
        await self.ensure_single_model_slot(model_name, single_model_mode=single_model_mode)

        payload = {
            "model": model_name,
            "messages": messages,
            "stream": True,
            "keep_alive": settings.OLLAMA_KEEP_ALIVE,
            "options": {
                "num_ctx": num_ctx,
                "num_thread": settings.OLLAMA_NUM_THREAD,
                "temperature": temperature,
            },
        }

        try:
            timeout = httpx.Timeout(connect=10.0, read=180.0, write=30.0, pool=10.0)
            async with httpx.AsyncClient(timeout=timeout) as client:
                async with client.stream("POST", f"{self.base_url}/api/chat", json=payload) as resp:
                    if resp.status_code != 200:
                        body = await resp.aread()
                        raise OllamaError(
                            f"Ollama chat failed ({resp.status_code}): {body.decode('utf-8', errors='replace')}"
                        )
                    async for line in resp.aiter_lines():
                        if not line.strip():
                            continue
                        try:
                            chunk = json.loads(line)
                        except json.JSONDecodeError:
                            continue
                        if chunk.get("error"):
                            raise OllamaError(chunk["error"])
                        yield chunk
        except httpx.HTTPError as exc:
            raise OllamaError(f"Ollama streaming connection error: {exc}") from exc


ollama_client = OllamaClient()
