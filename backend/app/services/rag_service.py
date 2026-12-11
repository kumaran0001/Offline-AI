import asyncio
import json
import logging
import re
from pathlib import Path
from typing import Any

import faiss
import numpy as np

from app.config import settings
from app.services.document_processor import ExtractedSection
from app.services.ollama_client import ollama_client

logger = logging.getLogger(__name__)


def clean_text(text: str) -> str:
    """Normalize whitespace and strip non-printable control chars while keeping paragraphs."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _estimate_tokens(text: str) -> int:
    # Practical token estimate for English/code (~1.3 tokens per whitespace word, or chars/4)
    words = len(text.split())
    chars_est = len(text) / 4.0
    return max(1, int(max(words * 1.3, chars_est)))


def chunk_sections(
    sections: list[ExtractedSection],
    chunk_size_tokens: int = settings.CHUNK_SIZE_TOKENS,
    overlap_tokens: int = settings.CHUNK_OVERLAP_TOKENS,
) -> list[dict[str, Any]]:
    """
    Split extracted document sections into 400-600 token chunks with 50-100 token overlap,
    preserving page references.
    """
    chunk_size_tokens = max(400, min(600, chunk_size_tokens))
    overlap_tokens = max(50, min(100, overlap_tokens))

    # Approximate word budgets corresponding to token budgets (~1.3 tokens/word)
    max_words = max(280, int(chunk_size_tokens / 1.3))
    overlap_words = max(35, int(overlap_tokens / 1.3))

    chunks: list[dict[str, Any]] = []
    chunk_counter = 0

    for section in sections:
        cleaned = clean_text(section.text)
        if not cleaned:
            continue

        # Split by paragraphs/sentences while preserving readable boundaries
        words = cleaned.split()
        if len(words) <= max_words:
            chunks.append(
                {
                    "page": section.page,
                    "chunk_index": chunk_counter,
                    "text": cleaned,
                    "token_estimate": _estimate_tokens(cleaned),
                }
            )
            chunk_counter += 1
            continue

        start = 0
        while start < len(words):
            end = min(len(words), start + max_words)
            slice_words = words[start:end]

            # Enforce strict token ceiling (accounting for long technical words / chars/4)
            while len(slice_words) > 40 and _estimate_tokens(" ".join(slice_words)) > chunk_size_tokens:
                end -= max(1, (len(slice_words) // 10))
                slice_words = words[start:end]

            # Try to snap end to a sentence/newline boundary near the tail of the slice
            if end < len(words):
                tail_words = slice_words[-35:]
                tail_text = " ".join(tail_words)
                last_period = max(tail_text.rfind(". "), tail_text.rfind("! "), tail_text.rfind("? "))
                if last_period > 15:
                    cut_words = len(tail_text[: last_period + 1].split())
                    adjusted_end = end - len(tail_words) + cut_words
                    if adjusted_end > start + int(len(slice_words) * 0.65):
                        end = adjusted_end
                        slice_words = words[start:end]

            chunk_text = " ".join(slice_words).strip()
            if chunk_text:
                chunks.append(
                    {
                        "page": section.page,
                        "chunk_index": chunk_counter,
                        "text": chunk_text,
                        "token_estimate": _estimate_tokens(chunk_text),
                    }
                )
                chunk_counter += 1

            if end >= len(words):
                break
            # Compute overlap in words proportional to overlap_tokens
            avg_tokens_per_word = max(1.0, _estimate_tokens(chunk_text) / max(1, len(slice_words)))
            actual_overlap_words = min(len(slice_words) // 2, max(20, int(overlap_tokens / avg_tokens_per_word)))
            start = max(start + 1, end - actual_overlap_words)

    return chunks


class FaissRagStore:
    """Persistent FAISS CPU vector store with cosine similarity (normalized Inner Product)."""

    def __init__(self) -> None:
        self.index_path: Path = settings.FAISS_DIR / "index.faiss"
        self.meta_path: Path = settings.FAISS_DIR / "metadata.json"
        self._lock = asyncio.Lock()
        self.index: faiss.IndexFlatIP | None = None
        self.metadata: list[dict[str, Any]] = []
        self._load()

    def _load(self) -> None:
        if self.index_path.exists() and self.meta_path.exists():
            try:
                self.index = faiss.read_index(str(self.index_path))
                self.metadata = json.loads(self.meta_path.read_text(encoding="utf-8"))
                if self.index.ntotal != len(self.metadata):
                    logger.warning(
                        "FAISS index count (%s) != metadata (%s); resetting store.",
                        self.index.ntotal,
                        len(self.metadata),
                    )
                    self.index = None
                    self.metadata = []
            except Exception as exc:
                logger.warning("Failed to load FAISS index: %s", exc)
                self.index = None
                self.metadata = []

    def _save(self) -> None:
        settings.FAISS_DIR.mkdir(parents=True, exist_ok=True)
        if self.index is not None:
            faiss.write_index(self.index, str(self.index_path))
        elif self.index_path.exists():
            self.index_path.unlink()
        self.meta_path.write_text(
            json.dumps(self.metadata, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    @staticmethod
    def _normalize(vectors: list[list[float]]) -> np.ndarray:
        arr = np.asarray(vectors, dtype=np.float32)
        if arr.ndim == 1:
            arr = arr.reshape(1, -1)
        faiss.normalize_L2(arr)
        return arr

    async def add_document_chunks(
        self,
        file_id: str,
        filename: str,
        session_id: str | None,
        file_kind: str,
        chunks: list[dict[str, Any]],
        embed_model: str,
        single_model_mode: bool = True,
    ) -> int:
        if not chunks:
            return 0

        texts = [c["text"] for c in chunks]
        vectors = await ollama_client.embed_texts(
            texts,
            model_name=embed_model,
            single_model_mode=single_model_mode,
            unload_after=True,
        )
        arr = self._normalize(vectors)
        dim = arr.shape[1]

        async with self._lock:
            if self.index is None:
                self.index = faiss.IndexFlatIP(dim)
            elif self.index.d != dim:
                # Embedding model dimension changed; reset cleanly
                logger.warning("Embedding dim changed %s -> %s; creating new FAISS index", self.index.d, dim)
                self.index = faiss.IndexFlatIP(dim)
                self.metadata = []

            self.index.add(arr)
            for chunk in chunks:
                self.metadata.append(
                    {
                        "file_id": file_id,
                        "filename": filename,
                        "session_id": session_id,
                        "file_kind": file_kind,
                        "page": chunk.get("page"),
                        "chunk_index": chunk.get("chunk_index"),
                        "text": chunk["text"],
                    }
                )
            self._save()
        return len(chunks)

    async def delete_file(self, file_id: str) -> int:
        """Remove all vectors associated with file_id without re-embedding remaining docs."""
        async with self._lock:
            if self.index is None or not self.metadata:
                return 0

            keep_indices = [i for i, m in enumerate(self.metadata) if m.get("file_id") != file_id]
            removed = len(self.metadata) - len(keep_indices)
            if removed == 0:
                return 0

            if not keep_indices:
                self.index = None
                self.metadata = []
                self._save()
                return removed

            dim = self.index.d
            all_vecs = self.index.reconstruct_n(0, self.index.ntotal)
            kept_vecs = np.ascontiguousarray(all_vecs[keep_indices], dtype=np.float32)

            new_index = faiss.IndexFlatIP(dim)
            new_index.add(kept_vecs)
            self.index = new_index
            self.metadata = [self.metadata[i] for i in keep_indices]
            self._save()
            return removed

    async def search(
        self,
        query: str,
        embed_model: str,
        top_k: int = 4,
        file_ids: list[str] | None = None,
        session_id: str | None = None,
        single_model_mode: bool = True,
    ) -> list[dict[str, Any]]:
        if self.index is None or self.index.ntotal == 0 or not self.metadata:
            return []

        top_k = max(1, min(8, top_k))
        vecs = await ollama_client.embed_texts(
            [query],
            model_name=embed_model,
            single_model_mode=single_model_mode,
            unload_after=True,
        )
        q_arr = self._normalize(vecs)

        async with self._lock:
            if self.index is None or self.index.ntotal == 0:
                return []
            if q_arr.shape[1] != self.index.d:
                logger.warning("Query embed dim %s != index dim %s", q_arr.shape[1], self.index.d)
                return []

            search_k = min(self.index.ntotal, max(top_k * 6, 24))
            scores, indices = self.index.search(q_arr, search_k)

            allowed_ids = set(file_ids) if file_ids else None
            results: list[dict[str, Any]] = []
            for score, idx in zip(scores[0], indices[0]):
                if idx < 0 or idx >= len(self.metadata):
                    continue
                meta = self.metadata[idx]
                if allowed_ids is not None and meta.get("file_id") not in allowed_ids:
                    continue
                if allowed_ids is None and session_id is not None:
                    # Prefer current session or global library files (session_id is None)
                    meta_sid = meta.get("session_id")
                    if meta_sid is not None and meta_sid != session_id:
                        continue
                results.append(
                    {
                        "file_id": meta["file_id"],
                        "filename": meta["filename"],
                        "page": meta.get("page"),
                        "chunk_index": meta.get("chunk_index"),
                        "score": round(float(score), 4),
                        "text": meta["text"],
                        "file_type": meta.get("file_kind", "document"),
                    }
                )
                if len(results) >= top_k:
                    break
            return results


rag_store = FaissRagStore()
