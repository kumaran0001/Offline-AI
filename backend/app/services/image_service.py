import base64
import io
import logging
from dataclasses import dataclass
from pathlib import Path

import pytesseract
from PIL import Image, ImageOps

from app.config import settings

logger = logging.getLogger(__name__)

if settings.TESSERACT_CMD:
    pytesseract.pytesseract.tesseract_cmd = settings.TESSERACT_CMD


@dataclass
class ProcessedImage:
    width: int
    height: int
    resized_path: Path
    preview_path: Path
    ocr_text: str
    ocr_used: bool


def process_uploaded_image(raw_path: Path, file_id: str) -> ProcessedImage:
    """Validate, auto-orient, resize for vision RAM efficiency, create thumbnail, and extract OCR text."""
    # Step 1: Validate image integrity
    with Image.open(str(raw_path)) as probe:
        probe.verify()

    # Step 2: Re-open, apply EXIF orientation, and convert to clean RGB
    with Image.open(str(raw_path)) as img:
        img = ImageOps.exif_transpose(img)
        if img.mode in ("RGBA", "LA", "P"):
            background = Image.new("RGB", img.size, (255, 255, 255))
            if img.mode == "P":
                img = img.convert("RGBA")
            if "A" in img.getbands():
                background.paste(img, mask=img.split()[-1])
                img = background
            else:
                img = img.convert("RGB")
        elif img.mode != "RGB":
            img = img.convert("RGB")

        orig_w, orig_h = img.size

        # Resize large images to fit within MAX_IMAGE_DIMENSION to reduce vision memory/latency
        analysis_img = img.copy()
        max_dim = settings.MAX_IMAGE_DIMENSION
        if max(orig_w, orig_h) > max_dim:
            analysis_img.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)

        resized_path = settings.UPLOADS_DIR / f"{file_id}_resized.jpg"
        analysis_img.save(str(resized_path), format="JPEG", quality=88, optimize=True)

        # Generate fast UI preview thumbnail
        thumb_img = analysis_img.copy()
        thumb_dim = settings.THUMBNAIL_MAX_DIM
        thumb_img.thumbnail((thumb_dim, thumb_dim), Image.Resampling.LANCZOS)
        preview_path = settings.UPLOADS_DIR / f"{file_id}_thumb.jpg"
        thumb_img.save(str(preview_path), format="JPEG", quality=82, optimize=True)

        # Extract OCR text via local Tesseract
        ocr_text = ""
        ocr_used = False
        if settings.TESSERACT_CMD:
            try:
                ocr_text = pytesseract.image_to_string(
                    analysis_img, config="--oem 3 --psm 3"
                ).strip()
                ocr_used = bool(ocr_text)
            except Exception as exc:
                logger.warning("Tesseract OCR error on %s: %s", raw_path.name, exc)

        final_w, final_h = analysis_img.size

    return ProcessedImage(
        width=final_w,
        height=final_h,
        resized_path=resized_path,
        preview_path=preview_path,
        ocr_text=ocr_text,
        ocr_used=ocr_used,
    )


def encode_image_base64(image_path: Path) -> str:
    """Read an image file and return its base64 string for Ollama multimodal messages."""
    with Image.open(str(image_path)) as img:
        img = img.convert("RGB")
        max_dim = settings.MAX_IMAGE_DIMENSION
        if max(img.size) > max_dim:
            img.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=85)
        return base64.b64encode(buf.getvalue()).decode("ascii")
