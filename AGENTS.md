# AGENTS.md — AcademicHub Collaboration & Engineering Rules

> **Purpose**: Single source of truth for **Gemini (WindowsPCAgent)** and **agy** (and any future AI coding agent) working on `D:\academic_app`. Read this file and `docs/HANDOFF.md` before making changes.

## 1. Project Overview
**AcademicHub** is a web-based academic paper acquisition and management platform:
- **Phase 1 (Current MVP)**: Crawl camera-ready PDFs and metadata for specified top conferences & years (starting with **CVPR** via CVF Open Access), archive PDFs into **Google Drive** (`/AcademicHub/Papers/{Venue}/{Year}/`), and browse/search/read them via a modern web UI.
- **Phase 2–3 (Planned)**: Reading status & notes, Obsidian/Zotero integration, GitHub/OpenReview/Semantic Scholar enrichment, semantic RAG search, AI paper summarization & comparison matrices, trend dashboards.

## 2. Tech Stack & Directory Layout
```text
D:\academic_app\
├── AGENTS.md                 # Repo rules & AI collaboration protocol (this file)
├── README.md                 # Human quick-start guide
├── docs/
│   ├── ARCHITECTURE.md       # System design, DB schema, API contract, roadmap
│   └── HANDOFF.md            # Live session handoff log (MUST update before ending a session)
├── backend/                  # Python 3.11 + FastAPI + SQLAlchemy 2 + SQLite
│   ├── .venv/                # Local Python venv (created via `conda run -n base python -m venv .venv`)
│   ├── requirements.txt
│   ├── .env.example
│   ├── app/
│   │   ├── main.py           # FastAPI entry point & CORS / router registration
│   │   ├── core/config.py    # Pydantic Settings
│   │   ├── db/               # SQLAlchemy engine, session, ORM models
│   │   ├── schemas/          # Pydantic request/response DTOs
│   │   ├── adapters/         # Pluggable conference crawlers (base.py, cvf.py, ...)
│   │   ├── services/         # drive_service.py, sync_manager.py
│   │   └── api/routes/       # papers.py, jobs.py, drive.py, venues.py
│   └── tests/                # pytest unit & API tests
└── frontend/                 # Vite + React 19 + TypeScript + Tailwind CSS v4 + Lucide
    ├── package.json
    ├── vite.config.ts        # Proxies `/api` -> `http://127.0.0.1:8000`
    └── src/
        ├── api/client.ts     # Typed API client
        ├── types/index.ts    # Shared TypeScript interfaces matching backend schemas
        ├── components/       # UI components (Sidebar, PaperCard, PdfModal, etc.)
        └── pages/            # LibraryPage, JobsPage, SettingsPage
```

## 3. Environment & Verification Commands (Windows)
- **Python**: `conda run -n base python` is Python 3.11.7; always use `backend\.venv\Scripts\python.exe` once created.
- **Backend Dev Server**:
  ```powershell
  cd D:\academic_app\backend
  .\.venv\Scripts\uvicorn.exe app.main:app --reload --host 127.0.0.1 --port 8000
  ```
- **Backend Tests**:
  ```powershell
  cd D:\academic_app\backend
  .\.venv\Scripts\pytest.exe -v
  ```
- **Frontend Dev Server**:
  ```powershell
  cd D:\academic_app\frontend
  npm run dev
  ```
- **Frontend Typecheck & Build**:
  ```powershell
  cd D:\academic_app\frontend
  npm run build
  ```

## 4. Engineering Conventions
1. **Conference Adapters**: Never hardcode conference-specific scraping logic in routes or `sync_manager.py`. Add a subclass of `ConferenceAdapter` in `backend/app/adapters/` and register it in `ADAPTER_REGISTRY`.
2. **Idempotency & Safety**: Sync tasks must skip papers already marked `synced` with a valid `drive_file_id` unless explicitly forced. Always clean up temporary downloaded PDF files after uploading to Google Drive.
3. **Secrets Hygiene**: NEVER commit `credentials.json`, `token.json`, `.env`, or `data/*.db`. Store Google OAuth secrets under `secrets/` (gitignored).
4. **API Contract Sync**: Whenever a backend Pydantic schema in `backend/app/schemas/` changes, update `frontend/src/types/index.ts` in the same commit.
5. **UI Quality Bar**: Keep the UI clean, editorial-academic, responsive, and free of placeholder lorem ipsum. Use Tailwind utility classes and Lucide icons consistently.

## 5. Bidirectional Handoff Protocol (Gemini <-> agy)
Before starting work:
1. Run `git status` and `git log -n 5 --oneline`.
2. Read `docs/HANDOFF.md` to understand current state, open issues, and next priorities.

Before ending a session:
1. Run verification (`pytest` for backend, `npm run build` for frontend) and record exact results.
2. Update `docs/HANDOFF.md` with:
   - Session date & operator (`[gemini]` or `[agy]`)
   - Summary of changes & touched files
   - Exact verification results
   - Known issues & clear next steps
3. Commit logically with operator tag in the commit message, e.g.:
   - `feat(crawler): add CVPR CVF Open Access adapter [gemini]`
   - `feat(ui): add PDF reader annotations panel [agy]`
