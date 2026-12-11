# NovaLocal AI — Offline Multimodal AI Chatbot

A 100% local, privacy-first **Offline Multimodal AI Chatbot** built for **Windows 10/11** using **React + Vite + Tailwind CSS**, **Python + FastAPI**, **Ollama**, **FAISS CPU**, **SQLite**, **PyMuPDF**, and **Tesseract OCR**.

No cloud APIs, no API keys, and no external internet calls are required after initial setup and local model pulls.

---

## 1. Key Features

- **General Chat:** Multi-turn conversations stored locally in SQLite with real-time **Server-Sent Events (SSE)** token streaming, Markdown rendering, GFM tables, and copyable code blocks.
- **Document Q&A (RAG):** Upload and index **PDF, DOCX, TXT, MD, PPTX, XLSX, CSV, JSON, and RTF** files. Scanned PDFs automatically fall back to **Tesseract OCR**. Documents are chunked (400–600 tokens, 50–100 token overlap), embedded locally, and searched with **FAISS CPU** (`IndexFlatIP`), returning answers with filename and page references.
- **Image Q&A (OCR + Vision):** Upload **JPG, JPEG, PNG, and WEBP** images. Images are validated, EXIF-oriented, resized for low RAM usage, processed with **Tesseract OCR**, and analyzed visually by a verified local vision-language model.
- **Combined Multimodal Q&A:** Attach multiple documents and images together in the same conversation to synthesize answers across both text documents and visual media.
- **8 GB RAM Optimization:**
  - **Single-Model RAM Saver** automatically unloads the previous model (`keep_alive: 0`) before loading embeddings, text chat, or vision models so multiple LLMs never fight for RAM simultaneously.
  - Bounded context window (`num_ctx = 4096` default) keeps KV-cache memory small on CPU-only laptops.
  - One-click **Free RAM** button unloads active Ollama models immediately.

---

## 2. Verified Local Models (8 GB RAM / CPU-Only)

| Role | Model | Size on Disk | Quantization | Capabilities |
|---|---|---|---|---|
| **General & RAG Chat** | `qwen2.5:3b` | 1.9 GB | `Q4_K_M` | `completion`, `tools` |
| **Vision-Language** | `qwen3-vl:2b-instruct` | 1.9 GB | `Q4_K_M` | `completion`, `vision`, `tools` |
| **Embeddings (FAISS)** | `nomic-embed-text:latest` | 274 MB | `F16` | `embedding` |
| **Optional Lightweight** | `deepseek-r1:1.5b` | 1.1 GB | `Q4_K_M` | `completion`, `thinking`, `tools` |

> Vision support is dynamically verified against Ollama's `/api/tags` and `/api/show` capabilities. If a text-only model is chosen for vision, the backend explicitly warns the UI and falls back to Tesseract OCR text only.

---

## 3. Project Structure

```text
offline-AI/
├── backend/
│   ├── app/
│   │   ├── config.py              # Local paths, RAM optimization & Tesseract detection
│   │   ├── database.py            # SQLite WAL schema (sessions, messages, files, settings)
│   │   ├── main.py                # FastAPI entrypoint & CORS
│   │   ├── models/schemas.py      # Pydantic API contracts
│   │   ├── routers/               # /api/chat, /api/sessions, /api/files, /api/health, /api/models, /api/settings
│   │   └── services/
│   │       ├── ollama_client.py   # Single-model RAM manager & SSE streaming client
│   │       ├── document_processor.py # PDF (PyMuPDF + OCR), DOCX, PPTX, XLSX, CSV, JSON, RTF, TXT, MD
│       │       ├── rag_service.py     # Cleaning, 500-token chunking, FAISS persistence & deletion
│       │       ├── image_service.py   # Pillow validation, resizing, thumbnails & Tesseract OCR
│       │       └── chat_service.py    # Unified General, RAG, Vision & Multimodal orchestrator
│   ├── data/                      # Local SQLite DB, uploaded files, extracted text, FAISS index
│   ├── tests/test_app.py          # Automated verification suite
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── api/client.js          # Axios REST + Fetch SSE client
│   │   ├── components/            # Sidebar, ChatArea, MessageBubble, FileManagerPanel, SettingsModal, StatusToast
│   │   ├── App.jsx
│   │   └── index.css              # Light & Dark themes, vibrant gradients, markdown styles
│   └── package.json
├── start-backend.ps1
├── start-frontend.ps1
└── start-app.ps1
```

---

## 4. Prerequisites & Setup (Windows 10/11)

1. **Python 3.12+**
2. **Node.js 20+**
3. **Ollama** installed and running locally (`http://127.0.0.1:11434`)
4. **Tesseract OCR** installed at `C:\Program Files\Tesseract-OCR\tesseract.exe` (or on `PATH`)
5. Pull models once while online:
   ```powershell
   ollama pull qwen2.5:3b
   ollama pull qwen3-vl:2b-instruct
   ollama pull nomic-embed-text:latest
   ```

---

## 5. Running the Application (Windows PowerShell)

### One-Command Launch
```powershell
.\start-app.ps1
```
This checks Ollama, launches the FastAPI backend (`http://127.0.0.1:8000`) and React frontend (`http://127.0.0.1:5173`), and opens the app in your browser.

### Manual Launch (Two Terminals)
Terminal 1 (Backend):
```powershell
.\start-backend.ps1
```
Terminal 2 (Frontend):
```powershell
.\start-frontend.ps1
```

---

## 6. Running Tests

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v tests/test_app.py
```

```powershell
cd frontend
npm run build
```
