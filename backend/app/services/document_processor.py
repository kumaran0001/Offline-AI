import io
import json
import logging
from dataclasses import dataclass
from pathlib import Path

import fitz  # PyMuPDF
import pandas as pd
import pytesseract
from docx import Document as DocxDocument
from PIL import Image
from pptx import Presentation
from striprtf.striprtf import rtf_to_text

from app.config import settings

logger = logging.getLogger(__name__)

if settings.TESSERACT_CMD:
    pytesseract.pytesseract.tesseract_cmd = settings.TESSERACT_CMD


@dataclass
class ExtractedSection:
    page: int
    text: str


@dataclass
class ExtractedDocument:
    sections: list[ExtractedSection]
    full_text: str
    page_count: int
    ocr_used: bool


def _run_tesseract_on_pil(image: Image.Image) -> str:
    if not settings.TESSERACT_CMD:
        return ""
    try:
        rgb = image.convert("RGB")
        return pytesseract.image_to_string(rgb, config="--oem 3 --psm 3").strip()
    except Exception as exc:
        logger.warning("Tesseract OCR failed on PDF page: %s", exc)
        return ""


def _extract_pdf(path: Path) -> ExtractedDocument:
    sections: list[ExtractedSection] = []
    ocr_used = False

    with fitz.open(str(path)) as doc:
        page_count = len(doc)
        for idx, page in enumerate(doc, start=1):
            text = (page.get_text("text") or "").strip()

            # Fallback to Tesseract OCR if page has little/no selectable text (scanned PDF)
            if len(text) < 30 and settings.TESSERACT_CMD:
                pix = page.get_pixmap(dpi=200, alpha=False)
                img = Image.open(io.BytesIO(pix.tobytes("png")))
                ocr_text = _run_tesseract_on_pil(img)
                if ocr_text:
                    text = f"{text}\n{ocr_text}".strip() if text else ocr_text
                    ocr_used = True

            if text:
                sections.append(ExtractedSection(page=idx, text=text))

    full_text = "\n\n".join(f"[Page {s.page}]\n{s.text}" for s in sections)
    return ExtractedDocument(
        sections=sections,
        full_text=full_text,
        page_count=page_count,
        ocr_used=ocr_used,
    )


def _extract_docx(path: Path) -> ExtractedDocument:
    doc = DocxDocument(str(path))
    parts: list[str] = []

    for para in doc.paragraphs:
        t = para.text.strip()
        if t:
            parts.append(t)

    for table in doc.tables:
        rows = []
        for row in table.rows:
            cells = [c.text.strip().replace("\n", " ") for c in row.cells]
            if any(cells):
                rows.append(" | ".join(cells))
        if rows:
            parts.append("\n".join(rows))

    text = "\n\n".join(parts)
    sections = [ExtractedSection(page=1, text=text)] if text else []
    return ExtractedDocument(sections=sections, full_text=text, page_count=1, ocr_used=False)


def _extract_pptx(path: Path) -> ExtractedDocument:
    prs = Presentation(str(path))
    sections: list[ExtractedSection] = []

    for idx, slide in enumerate(prs.slides, start=1):
        slide_parts: list[str] = []
        for shape in slide.shapes:
            if shape.has_text_frame:
                t = "\n".join(p.text.strip() for p in shape.text_frame.paragraphs if p.text.strip())
                if t:
                    slide_parts.append(t)
            if shape.has_table:
                for row in shape.table.rows:
                    cells = [c.text.strip().replace("\n", " ") for c in row.cells]
                    if any(cells):
                        slide_parts.append(" | ".join(cells))
        if slide.has_notes_slide and slide.notes_slide.notes_text_frame:
            notes = slide.notes_slide.notes_text_frame.text.strip()
            if notes:
                slide_parts.append(f"Speaker Notes: {notes}")

        slide_text = "\n".join(slide_parts).strip()
        if slide_text:
            sections.append(ExtractedSection(page=idx, text=slide_text))

    full_text = "\n\n".join(f"[Slide {s.page}]\n{s.text}" for s in sections)
    return ExtractedDocument(
        sections=sections,
        full_text=full_text,
        page_count=len(prs.slides),
        ocr_used=False,
    )


def _extract_xlsx(path: Path) -> ExtractedDocument:
    excel = pd.ExcelFile(str(path), engine="openpyxl")
    sections: list[ExtractedSection] = []

    for idx, sheet_name in enumerate(excel.sheet_names, start=1):
        df = excel.parse(sheet_name)
        if df.empty:
            continue
        df = df.fillna("")
        header = " | ".join(str(c) for c in df.columns)
        lines = [f"Sheet: {sheet_name}", header, "-" * min(len(header), 80)]
        for _, row in df.iterrows():
            lines.append(" | ".join(str(v) for v in row.values))
        sections.append(ExtractedSection(page=idx, text="\n".join(lines)))

    full_text = "\n\n".join(f"[Sheet {s.page}]\n{s.text}" for s in sections)
    return ExtractedDocument(
        sections=sections,
        full_text=full_text,
        page_count=len(excel.sheet_names),
        ocr_used=False,
    )


def _extract_csv(path: Path) -> ExtractedDocument:
    try:
        df = pd.read_csv(str(path), encoding="utf-8")
    except UnicodeDecodeError:
        df = pd.read_csv(str(path), encoding="latin-1")
    df = df.fillna("")
    header = " | ".join(str(c) for c in df.columns)
    lines = [header, "-" * min(len(header), 80)]
    for _, row in df.iterrows():
        lines.append(" | ".join(str(v) for v in row.values))
    text = "\n".join(lines)
    sections = [ExtractedSection(page=1, text=text)] if text.strip() else []
    return ExtractedDocument(sections=sections, full_text=text, page_count=1, ocr_used=False)


def _read_text_with_fallback(path: Path) -> str:
    raw = path.read_bytes()
    for enc in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def _extract_json(path: Path) -> ExtractedDocument:
    raw_text = _read_text_with_fallback(path)
    try:
        parsed = json.loads(raw_text)
        text = json.dumps(parsed, indent=2, ensure_ascii=False)
    except json.JSONDecodeError:
        text = raw_text
    sections = [ExtractedSection(page=1, text=text)] if text.strip() else []
    return ExtractedDocument(sections=sections, full_text=text, page_count=1, ocr_used=False)


def _extract_rtf(path: Path) -> ExtractedDocument:
    raw_text = _read_text_with_fallback(path)
    text = rtf_to_text(raw_text).strip()
    sections = [ExtractedSection(page=1, text=text)] if text else []
    return ExtractedDocument(sections=sections, full_text=text, page_count=1, ocr_used=False)


def _extract_plain(path: Path) -> ExtractedDocument:
    text = _read_text_with_fallback(path).strip()
    sections = [ExtractedSection(page=1, text=text)] if text else []
    return ExtractedDocument(sections=sections, full_text=text, page_count=1, ocr_used=False)


def extract_document(path: Path, extension: str) -> ExtractedDocument:
    ext = extension.lower()
    if ext == ".pdf":
        return _extract_pdf(path)
    if ext == ".docx":
        return _extract_docx(path)
    if ext == ".pptx":
        return _extract_pptx(path)
    if ext == ".xlsx":
        return _extract_xlsx(path)
    if ext == ".csv":
        return _extract_csv(path)
    if ext == ".json":
        return _extract_json(path)
    if ext == ".rtf":
        return _extract_rtf(path)
    if ext in (".txt", ".md"):
        return _extract_plain(path)
    raise ValueError(f"Unsupported document extension: {ext}")
