<div align="center">

# 🎙️ RecapAI

**Turn meeting recordings into transcripts, summaries, and answers — automatically.**

[![CI](https://github.com/PranavB110/meeting-summarizer/actions/workflows/ci.yml/badge.svg)](https://github.com/PranavB110/meeting-summarizer/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.11+-blue?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-005571?logo=fastapi)
![Postgres](https://img.shields.io/badge/Postgres-pgvector-4169E1?logo=postgresql&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-ready-2496ED?logo=docker&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-green)

[Live Demo](https://recapai-m127.onrender.com) • [Quick Start](#-getting-started) • [Architecture](#-architecture) • [API Docs](#-api-reference)

</div>

---

## 📌 Overview

Upload a meeting recording → get back a full **transcript**, an **AI-generated summary**, **key decisions**, and **action items** — then **ask questions about that specific meeting** and get answers pulled from the actual transcript, not a guess.

No manual note-taking. No re-listening to recordings to find who agreed to do what. No forgetting what was said three meetings ago — just ask.

**🔗 Live app: [https://recapai-m127.onrender.com](https://recapai-m127.onrender.com)**
*(Free-tier hosting — the first request after a period of inactivity may take 30–60s to wake up.)*

| Input | Output |
|---|---|
| 🎧 Meeting audio (MP3, WAV, M4A, MP4, WEBM, OGG) | 📝 Transcript · 📋 Summary · ✅ Action items · 🎯 Key decisions · 💬 Answers to follow-up questions |

## ✨ Features

- **Speech-to-text transcription** — powered by OpenAI's Whisper model, hosted via Groq for fast, free inference
- **AI-generated summaries** — concise summary, key decisions, and action items, via Gemini
- **🧠 RAG-based meeting Q&A** — ask natural-language questions about any completed meeting ("What did we decide about the launch date?") and get an answer grounded in that meeting's real transcript. Under the hood: the transcript is chunked, each chunk embedded, and stored as vectors in Postgres (`pgvector`); a question is embedded the same way, the most relevant chunks are retrieved by cosine similarity, and only those are sent to the LLM as context — so answers are text-generation *grounded in retrieval*, not hallucinated from the model's general knowledge
- **Full authentication** — email/password signup & login, JWT sessions, bcrypt password hashing, and strict per-user data isolation enforced at the query level on every endpoint
- **Meeting history** — every past meeting is saved and instantly viewable; opening one never re-triggers transcription or summarization, it just reads what's already stored
- **No storage bloat** — uploaded audio is deleted automatically once processing completes; only the extracted text/embeddings are kept
- **Config-switchable AI providers** — ASR, summarization, embeddings, and Q&A generation each sit behind an abstract interface with a config-driven factory; swapping models is a `.env` change, not a code change
- **Full REST API** — usable independently of the UI, documented at `/docs`
- **Automated tests + CI** — every push tested via GitHub Actions
- **One-container Docker deploy** — a single FastAPI process serves both the API and the frontend; no separate frontend build or hosting step

## 🎥 Demo

📹 *Demo video: [add link here]*

## 🏗️ Architecture

```
                    ┌─────────────┐
                    │   Browser    │
                    │ (HTML/CSS/JS)│
                    └──────┬───────┘
                           │  HTTP + JWT
                           ▼
                 ┌───────────────────┐
                 │   FastAPI Backend   │
                 │  (single container) │
                 └─────────┬───────────┘
                           │
       ┌───────────────────┼───────────────────┐
       ▼                   ▼                   ▼
┌─────────────┐   ┌─────────────────┐   ┌──────────────────┐
│ Groq Whisper │   │  Gemini          │   │  Neon Postgres    │
│ (ASR /       │   │  (summarize /    │   │  + pgvector        │
│ transcribe)  │   │   embed / answer)│   │  (data + vectors)  │
└─────────────┘   └─────────────────┘   └──────────────────┘
```

**Pipeline** (runs as a background task — uploads return instantly with a meeting ID, the client polls for status):

```
upload → transcribe (Groq Whisper) → summarize (Gemini)
       → delete local audio file
       → chunk transcript → embed each chunk (Gemini) → store vectors (pgvector)
```

Once a meeting is `completed`, its chunks are searchable. Asking a question embeds the question, retrieves the top-matching chunks for *that specific meeting only* via cosine similarity, and passes them to Gemini as grounding context for the answer.

### 🔀 Provider architecture

Every AI capability sits behind an abstract interface + config-driven factory — swap models without touching pipeline logic:

| Capability | Interface | Current provider |
|---|---|---|
| ASR (transcription) | `ASRProvider` | Groq — hosted Whisper (`whisper-large-v3-turbo`) |
| Summarization | `LLMProvider` | Gemini (`gemini-flash-latest`) |
| Embeddings | `EmbeddingProvider` | Gemini (`gemini-embedding-001`, 3072-dim) |
| RAG answer generation | `QAProvider` | Gemini (`gemini-flash-latest`) |

Adding a new backend (e.g. OpenAI, Claude, a different Whisper host) means implementing one interface and adding one factory branch — zero changes to `services/`, `api/`, or the frontend.

## 🛠️ Tech Stack

| Layer | Technology |
|---|---|
| Backend | FastAPI, SQLAlchemy |
| Database | PostgreSQL ([Neon](https://neon.tech), serverless) + `pgvector` |
| Auth | JWT (`python-jose`), `passlib`/`bcrypt` |
| ASR (transcription) | Groq — hosted Whisper API |
| LLM / Embeddings / RAG | Google Gemini |
| Frontend | Vanilla HTML/CSS/JS — zero build step |
| Testing | pytest |
| CI/CD | GitHub Actions |
| Containerization | Docker → Render |

## 📂 Project Structure
```
meeting-summarizer/
|-- backend/
|   |-- app/
|   |   |-- api/          FastAPI route handlers (auth, meetings, health)
|   |   |-- core/         Config, JWT/password security, shared deps
|   |   |-- db/           SQLAlchemy session/engine
|   |   |-- models/       ORM models (User, Meeting, MeetingChunk)
|   |   |-- schemas/      Pydantic request/response schemas
|   |   |-- providers/
|   |   |   |-- asr/        ASR provider interface + Groq implementation
|   |   |   |-- llm/        Summarization provider interface + Gemini implementation
|   |   |   |-- embedding/  Embedding provider interface + Gemini implementation
|   |   |   `-- qa/         RAG answer-generation provider interface + Gemini implementation
|   |   |-- services/     Pipeline orchestration, transcript chunking
|   |   `-- main.py       App entrypoint
|   |-- tests/            pytest suite
|   |-- requirements.txt
|   `-- Dockerfile
|-- frontend/
|   `-- templates/
|       |-- landing.html    Public landing page
|       |-- signup.html     Signup
|       |-- login.html      Login
|       |-- dashboard.html  Upload + live processing status
|       `-- history.html    Past meetings + RAG "ask about this meeting" UI
|-- .github/
|   `-- workflows/
|       `-- ci.yml        GitHub Actions CI
`-- .env.example
```

## 🚀 Getting Started

### Prerequisites
- Python 3.11+
- A free [Neon](https://neon.tech) Postgres database
- A free [Groq API key](https://console.groq.com/keys) — no credit card required
- A free [Gemini API key](https://aistudio.google.com/apikey) — no credit card required

### 1️⃣ Clone the repo

```bash
git clone https://github.com/PranavB110/meeting-summarizer.git
cd meeting-summarizer
```

### 2️⃣ Set up a virtual environment

```bash
python -m venv venv
source venv/Scripts/activate   # Windows (Git Bash)
# source venv/bin/activate     # macOS/Linux
```

### 3️⃣ Install dependencies

```bash
cd backend
pip install -r requirements.txt
```

### 4️⃣ Configure environment variables

Create a `.env` file in the **project root**:

```env
# --- App ---
APP_ENV=development
APP_HOST=0.0.0.0
APP_PORT=8000

# --- Database ---
DATABASE_URL=postgresql://user:password@your-neon-host/dbname?sslmode=require

# --- Auth ---
SECRET_KEY=generate_with_secrets_token_hex
ACCESS_TOKEN_EXPIRE_MINUTES=10080

# --- ASR (transcription) ---
ASR_ENGINE=groq
GROQ_API_KEY=your_groq_key

# --- LLM (summarization) + Embeddings + RAG Q&A ---
LLM_PROVIDER=gemini
EMBEDDING_PROVIDER=gemini
QA_PROVIDER=gemini
GEMINI_API_KEY=your_gemini_key
```

Generate a secret key:
```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

Enable `pgvector` on your Neon database (one-time):
```bash
python -c "from app.core.config import get_settings; from sqlalchemy import create_engine, text; s = get_settings(); e = create_engine(s.database_url); c = e.connect(); c.execute(text('CREATE EXTENSION IF NOT EXISTS vector')); c.commit()"
```

### 5️⃣ Run it

```bash
cd backend
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Open **http://127.0.0.1:8000** for the web app, or **http://127.0.0.1:8000/docs** for interactive API docs. Tables are created automatically on first startup.

## 🐳 Running with Docker

```bash
docker build -t recapai -f backend/Dockerfile .
docker run -d -p 8000:8000 --env-file .env recapai
```

Visit **http://127.0.0.1:8000**.

## 📡 API Reference

All `/api/meetings/*` routes require `Authorization: Bearer <token>`, obtained from signup/login.

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/api/auth/signup` | Create an account, returns a JWT |
| `POST` | `/api/auth/login` | Log in, returns a JWT |
| `POST` | `/api/meetings` | Upload audio, kicks off background processing |
| `GET` | `/api/meetings/{id}` | Poll for status and results |
| `GET` | `/api/meetings` | List the logged-in user's meetings |
| `POST` | `/api/meetings/{id}/ask` | Ask a question about a completed meeting (RAG) |
| `GET` | `/api/health` | Liveness check |

```bash
curl -X POST http://127.0.0.1:8000/api/meetings \
  -H "Authorization: Bearer <token>" \
  -F "file=@meeting.wav"
# => {"id": "...", "status": "uploaded", "original_filename": "meeting.wav"}

curl -X POST http://127.0.0.1:8000/api/meetings/<id>/ask \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{"question": "What was decided about the launch date?"}'
# => {"question": "...", "answer": "The team decided to launch on September 3rd..."}
```

## 🧪 Running Tests

```bash
cd backend
pytest -v
```

Covers pipeline orchestration (status transitions, ASR/LLM failure handling) with mocked providers, auth enforcement on every protected route, and API contract tests. Real ASR/LLM/embedding integrations are verified manually against live audio and the live Groq/Gemini APIs.

## 💡 Design Decisions

- **RAG over "stuff the whole transcript in the prompt"** — retrieving only the relevant chunks keeps answers accurate and scales to long transcripts, instead of re-sending (and re-paying for) the entire transcript on every question.
- **`pgvector` over a separate vector database** — reuses the same Postgres instance already storing meeting data, avoiding an extra service, extra credentials, and extra infrastructure for a low-traffic project.
- **Provider pattern for every AI capability** — ASR, LLM, embeddings, and QA are each swappable independently via config, which is what made moving from local Whisper → Groq, and Groq → Gemini for summarization, a same-day, low-risk change rather than a rewrite.
- **Cloud-hosted Whisper (Groq) over local `faster-whisper`** — the model is identical; running it on Groq's infrastructure instead of the app server keeps the backend lightweight enough to run on free-tier hosting, with no local model download or RAM requirement.
- **Delete audio after processing, not after some retention window** — everything useful (transcript, summary, embeddings) is already durably stored by the time processing completes, so keeping the raw audio afterward serves no current feature and would otherwise require paid object storage.
- **Background task processing** — uploads return instantly; the client polls, keeping the API responsive regardless of processing time.
- **JWT with per-request user-scoping** — every meetings query filters by `user_id` at the database level (not just at the route/permission layer), so there's no code path where one user's data can leak into another's response.

## 📄 License

MIT
