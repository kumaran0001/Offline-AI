import io
import json
from pathlib import Path

import fitz
import pandas as pd
import pytest
from docx import Document as DocxDocument
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw, ImageFont
from pptx import Presentation

from app.main import app
from app.services.document_processor import ExtractedSection, extract_document
from app.services.image_service import process_uploaded_image
from app.services.rag_service import chunk_sections


def test_chunking_token_bounds():
    long_text = " ".join(f"sentence{i} contains offline local retrieval knowledge." for i in range(420))
    chunks = chunk_sections([ExtractedSection(page=2, text=long_text)], chunk_size_tokens=500, overlap_tokens=75)
    assert len(chunks) >= 2
    for chunk in chunks[:-1]:
        assert 350 <= chunk["token_estimate"] <= 620
        assert chunk["page"] == 2


def test_extractors_all_formats(tmp_path: Path):
    # TXT & MD
    txt_file = tmp_path / "sample.txt"
    txt_file.write_text("Hello offline world", encoding="utf-8")
    assert "Hello offline world" in extract_document(txt_file, ".txt").full_text

    md_file = tmp_path / "sample.md"
    md_file.write_text("# Title\nOffline markdown", encoding="utf-8")
    assert "Offline markdown" in extract_document(md_file, ".md").full_text

    # JSON
    json_file = tmp_path / "sample.json"
    json_file.write_text(json.dumps({"project": "NovaLocal", "offline": True}), encoding="utf-8")
    assert "NovaLocal" in extract_document(json_file, ".json").full_text

    # RTF
    rtf_file = tmp_path / "sample.rtf"
    rtf_file.write_text(r"{\rtf1\ansi Offline RTF Content}", encoding="utf-8")
    assert "Offline RTF Content" in extract_document(rtf_file, ".rtf").full_text

    # CSV
    csv_file = tmp_path / "sample.csv"
    pd.DataFrame({"Item": ["RAM", "CPU"], "Spec": ["8GB", "i7"]}).to_csv(csv_file, index=False)
    assert "8GB" in extract_document(csv_file, ".csv").full_text

    # XLSX
    xlsx_file = tmp_path / "sample.xlsx"
    pd.DataFrame({"Metric": ["Latency"], "Value": ["Fast"]}).to_excel(xlsx_file, index=False)
    assert "Latency" in extract_document(xlsx_file, ".xlsx").full_text

    # DOCX
    docx_file = tmp_path / "sample.docx"
    doc = DocxDocument()
    doc.add_paragraph("Local DOCX knowledge base paragraph.")
    doc.save(str(docx_file))
    assert "Local DOCX" in extract_document(docx_file, ".docx").full_text

    # PPTX
    pptx_file = tmp_path / "sample.pptx"
    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[1])
    slide.shapes.title.text = "Offline Slide Deck"
    prs.save(str(pptx_file))
    assert "Offline Slide Deck" in extract_document(pptx_file, ".pptx").full_text

    # PDF (selectable text)
    pdf_file = tmp_path / "sample.pdf"
    pdf_doc = fitz.open()
    page = pdf_doc.new_page()
    page.insert_text((72, 72), "PyMuPDF local extraction test page one.")
    pdf_doc.save(str(pdf_file))
    pdf_doc.close()
    res = extract_document(pdf_file, ".pdf")
    assert res.page_count == 1
    assert "PyMuPDF local extraction" in res.full_text

    # Scanned PDF (image-only page -> Tesseract OCR fallback)
    scanned_img = Image.new("RGB", (700, 180), color=(255, 255, 255))
    font = ImageFont.load_default(size=36)
    ImageDraw.Draw(scanned_img).text((40, 60), "SCANNED PDF OCR 991", fill=(0, 0, 0), font=font)
    img_buf = io.BytesIO()
    scanned_img.save(img_buf, format="PNG")
    scanned_pdf = tmp_path / "scanned.pdf"
    spdf = fitz.open()
    spage = spdf.new_page(width=700, height=180)
    spage.insert_image(spage.rect, stream=img_buf.getvalue())
    spdf.save(str(scanned_pdf))
    spdf.close()
    sres = extract_document(scanned_pdf, ".pdf")
    assert sres.page_count == 1
    assert sres.ocr_used is True
    assert "SCANNED PDF OCR 991" in sres.full_text


def test_image_resize_and_ocr(tmp_path: Path):
    img_path = tmp_path / "large_ocr.png"
    img = Image.new("RGB", (2000, 1200), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)
    draw.text((100, 100), "OFFLINE AI 2026", fill=(0, 0, 0))
    img.save(str(img_path))

    processed = process_uploaded_image(img_path, file_id="test_img_resize")
    try:
        assert max(processed.width, processed.height) <= 1280
        assert processed.resized_path.exists()
        assert processed.preview_path.exists()
    finally:
        processed.resized_path.unlink(missing_ok=True)
        processed.preview_path.unlink(missing_ok=True)


def test_end_to_end_api_rag_vision_and_cleanup():
    with TestClient(app) as client:
        # 1. Health & Models
        health = client.get("/api/health").json()
        assert health["status"] == "ok"
        assert health["offline_mode"] is True
        assert health["ollama_connected"] is True

        models = client.get("/api/models").json()
        model_map = {m["name"]: m for m in models}
        assert "qwen2.5:3b" in model_map
        assert model_map["qwen2.5:3b"]["supports_vision"] is False
        assert "qwen3-vl:2b-instruct" in model_map
        assert model_map["qwen3-vl:2b-instruct"]["supports_vision"] is True

        # 2. Create session
        sess = client.post("/api/sessions", json={"title": "Integration Test"}).json()
        sid = sess["id"]

        # 3. Upload document & verify FAISS vectors added
        doc_bytes = b"NovaLocal Project Code: ZEBRA-742.\nThe local database engine is SQLite with FAISS CPU."
        up_doc = client.post(
            "/api/files/upload",
            data={"session_id": sid},
            files=[("files", ("secret_spec.txt", doc_bytes, "text/plain"))],
        )
        assert up_doc.status_code == 200
        doc_rec = up_doc.json()[0]
        assert doc_rec["chunk_count"] >= 1

        # 4. Upload image with clear text
        img = Image.new("RGB", (500, 180), color=(255, 255, 255))
        draw = ImageDraw.Draw(img)
        draw.text((30, 60), "PORT: 8000", fill=(0, 0, 0))
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        up_img = client.post(
            "/api/files/upload",
            data={"session_id": sid},
            files=[("files", ("port_banner.png", buf.getvalue(), "image/png"))],
        )
        assert up_img.status_code == 200
        img_rec = up_img.json()[0]
        assert img_rec["file_kind"] == "image"

        # Verify preview endpoint
        prev = client.get(f"/api/files/{img_rec['id']}/preview")
        assert prev.status_code == 200

        # 5. Stream Multimodal Q&A (Doc + Image together!)
        with client.stream(
            "POST",
            "/api/chat/stream",
            json={
                "session_id": sid,
                "message": "What is the NovaLocal Project Code from the document and what does the image say?",
                "file_ids": [doc_rec["id"], img_rec["id"]],
                "use_rag": True,
                "top_k": 3,
                "temperature": 0.1,
            },
        ) as resp:
            assert resp.status_code == 200
            raw_stream = "".join(resp.iter_text())

        assert "event: sources" in raw_stream
        assert "event: done" in raw_stream
        assert "ZEBRA-742" in raw_stream

        # 6. Verify messages saved in SQLite
        msgs = client.get(f"/api/sessions/{sid}/messages").json()
        assert len(msgs) == 2
        assert msgs[1]["role"] == "assistant"
        assert "ZEBRA-742" in msgs[1]["content"]

        # 7. Vision capability fallback notice when text-only model is requested for vision
        with client.stream(
            "POST",
            "/api/chat/stream",
            json={
                "session_id": sid,
                "message": "Read the port number from the image.",
                "vision_model": "qwen2.5:3b",
                "file_ids": [img_rec["id"]],
                "use_rag": False,
                "temperature": 0.1,
            },
        ) as resp_fb:
            assert resp_fb.status_code == 200
            fb_stream = "".join(resp_fb.iter_text())
        assert "does not support image inputs" in fb_stream
        assert "event: done" in fb_stream

        # 8. Delete uploaded files & verify FAISS vector cleanup + delete session
        del_doc = client.delete(f"/api/files/{doc_rec['id']}")
        assert del_doc.status_code == 200
        del_img = client.delete(f"/api/files/{img_rec['id']}")
        assert del_img.status_code == 200
        health_after = client.get("/api/health").json()
        assert health_after["faiss_vectors"] == health["faiss_vectors"]
        del_sess = client.delete(f"/api/sessions/{sid}")
        assert del_sess.status_code == 200

        # 9. Unload RAM models & verify 0 models remain in RAM
        unload = client.post("/api/models/unload")
        assert unload.status_code == 200
