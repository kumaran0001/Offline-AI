from typing import Any, Literal
from pydantic import BaseModel, Field


class SessionCreate(BaseModel):
    title: str | None = Field(default="New Chat", max_length=120)


class SessionUpdate(BaseModel):
    title: str = Field(..., min_length=1, max_length=120)


class SessionOut(BaseModel):
    id: str
    title: str
    created_at: str
    updated_at: str
    message_count: int = 0
    file_count: int = 0


class SourceCitation(BaseModel):
    file_id: str
    filename: str
    page: int | None = None
    chunk_index: int | None = None
    score: float | None = None
    excerpt: str = ""
    file_type: Literal["document", "image"] = "document"


class MessageOut(BaseModel):
    id: str
    session_id: str
    role: Literal["user", "assistant", "system"]
    content: str
    model_used: str | None = None
    attached_file_ids: list[str] = Field(default_factory=list)
    sources: list[SourceCitation] = Field(default_factory=list)
    created_at: str


class ChatStreamRequest(BaseModel):
    session_id: str
    message: str = Field(..., min_length=1, max_length=20000)
    chat_model: str | None = None
    vision_model: str | None = None
    file_ids: list[str] = Field(default_factory=list)
    use_rag: bool = True
    top_k: int = Field(default=4, ge=1, le=8)
    temperature: float = Field(default=0.4, ge=0.0, le=1.5)


class UploadedFileOut(BaseModel):
    id: str
    session_id: str | None = None
    filename: str
    extension: str
    file_kind: Literal["document", "image"]
    size_bytes: int
    page_count: int | None = None
    chunk_count: int = 0
    ocr_used: bool = False
    ocr_text_preview: str = ""
    width: int | None = None
    height: int | None = None
    status: str = "ready"
    created_at: str


class ModelInfoOut(BaseModel):
    name: str
    size_bytes: int
    size_gb: float
    parameter_size: str | None = None
    quantization: str | None = None
    family: str | None = None
    capabilities: list[str] = Field(default_factory=list)
    supports_vision: bool = False
    is_embedding: bool = False
    is_loaded: bool = False


class AppSettingsOut(BaseModel):
    chat_model: str
    vision_model: str
    embed_model: str
    single_model_mode: bool
    num_ctx: int
    top_k: int
    chunk_size_tokens: int
    chunk_overlap_tokens: int
    temperature: float
    tesseract_available: bool
    tesseract_path: str | None = None


class AppSettingsUpdate(BaseModel):
    chat_model: str | None = None
    vision_model: str | None = None
    embed_model: str | None = None
    single_model_mode: bool | None = None
    num_ctx: int | None = Field(default=None, ge=1024, le=16384)
    top_k: int | None = Field(default=None, ge=1, le=8)
    temperature: float | None = Field(default=None, ge=0.0, le=1.5)
    extra: dict[str, Any] = Field(default_factory=dict)
