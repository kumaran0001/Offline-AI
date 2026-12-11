import os
import shutil
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


def _detect_tesseract() -> str | None:
    """Locate the Tesseract executable on Windows or PATH."""
    found = shutil.which("tesseract")
    if found:
        return found
    candidates = [
        r"C:\Program Files\Tesseract-OCR\tesseract.exe",
        r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Programs\Tesseract-OCR\tesseract.exe"),
    ]
    for path in candidates:
        if path and os.path.isfile(path):
            return path
    return None


BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    APP_NAME: str = "Offline Multimodal AI Chatbot"
    API_HOST: str = "127.0.0.1"
    API_PORT: int = 8000

    # Local storage directories (all data stays on user's machine)
    DATA_DIR: Path = DATA_DIR
    UPLOADS_DIR: Path = DATA_DIR / "uploads"
    EXTRACTED_DIR: Path = DATA_DIR / "extracted_text"
    FAISS_DIR: Path = DATA_DIR / "faiss_index"
    DB_PATH: Path = DATA_DIR / "chatbot.db"

    # Ollama local endpoint & default lightweight models
    OLLAMA_BASE_URL: str = "http://127.0.0.1:11434"
    DEFAULT_CHAT_MODEL: str = "qwen2.5:3b"
    DEFAULT_VISION_MODEL: str = "qwen3-vl:2b-instruct"
    DEFAULT_EMBED_MODEL: str = "nomic-embed-text:latest"

    # RAM optimization settings for 8 GB RAM / CPU-only laptops
    SINGLE_MODEL_MODE: bool = True
    OLLAMA_NUM_CTX: int = 4096
    OLLAMA_NUM_THREAD: int = max(2, (os.cpu_count() or 4) - 1)
    OLLAMA_KEEP_ALIVE: str = "5m"

    # RAG pipeline settings (400-600 tokens, 50-100 overlap, 3-5 chunks)
    CHUNK_SIZE_TOKENS: int = 500
    CHUNK_OVERLAP_TOKENS: int = 75
    TOP_K_CHUNKS: int = 4

    # Image processing settings
    MAX_IMAGE_DIMENSION: int = 1280
    THUMBNAIL_MAX_DIM: int = 360
    TESSERACT_CMD: str | None = _detect_tesseract()

    # File validation
    MAX_FILE_SIZE_BYTES: int = 50 * 1024 * 1024  # 50 MB
    DOCUMENT_EXTENSIONS: tuple[str, ...] = (
        ".pdf", ".docx", ".txt", ".md", ".pptx", ".xlsx", ".csv", ".json", ".rtf"
    )
    IMAGE_EXTENSIONS: tuple[str, ...] = (".jpg", ".jpeg", ".png", ".webp")

    def ensure_directories(self) -> None:
        for directory in (
            self.DATA_DIR,
            self.UPLOADS_DIR,
            self.EXTRACTED_DIR,
            self.FAISS_DIR,
        ):
            directory.mkdir(parents=True, exist_ok=True)


settings = Settings()
settings.ensure_directories()
