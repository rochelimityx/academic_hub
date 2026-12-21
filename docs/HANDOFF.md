# AcademicHub — Bidirectional Handoff Log (`Gemini` <-> `agy`)

> **Rule**: Always read `AGENTS.md` and the latest entry below before starting work. Always append a new entry and commit before finishing a session.

---

## Session 2026-12-21 (Linux Environment Setup & GNOME `socks://` Proxy Fix) — Operator: `[agy]`

### 1. Summary of Changes
- Configured Linux dev environment on `/home/yixin/academic_hub`: conda `academic_hub` (Python 3.11.18) -> `backend/.venv`, Node.js v22.24.0 (`nvm`) -> `frontend/node_modules`.
- Fixed `Unknown scheme for proxy URL URL('socks://127.0.0.1:7897/')` triggered by Ubuntu/GNOME setting `ALL_PROXY`/`all_proxy=socks://...`:
  - `backend/app/main.py`: Added `_normalize_proxy_env()` on startup to rewrite `socks://` proxy env vars to `socks5://` for `httpx`.
  - `backend/requirements.txt`: Added `socksio==1.0.0` and installed into `backend/.venv`.
  - `backend/tests/test_cvf_and_api.py`: Added `test_normalize_socks_proxy_env`.
- Prepared repository for GitHub collaboration:
  - Rewrote `README.md` with full Linux/macOS and Windows deployment, startup, Google Drive OAuth, LLM API, and proxy instructions.
  - Added `start-backend.sh` and `start-frontend.sh` for Linux/macOS alongside existing `.ps1` scripts.
  - Added `frontend/*.tsbuildinfo` to `.gitignore` and removed `frontend/tsconfig.tsbuildinfo` from git tracking; redacted personal email in `docs/HANDOFF.md`.
- Fixed ECCV 2026 `Missing PDF URL` failure during sync / PDF preview / abstract enrichment:
  - `backend/app/adapters/ecva.py` & `registry.py`: Added `parse_eccv_virtual_detail_html`, `resolve_paper_detail()`, and routed `eccv.ecva.net/virtual/` inside `fetch_ecva_abstract()`.
  - `backend/app/services/sync_manager.py`, `topic_screener.py`, & `api/routes/papers.py`: Lazily resolve and persist `pdf_url` (and `abstract`) via `resolve_paper_detail()` when syncing, streaming PDFs, or enriching abstracts.
  - `backend/tests/test_multi_adapters.py`: Added `test_parse_eccv_virtual_html_and_detail`.

### 2. Verification Results (Observed)
- `backend/.venv/bin/pytest -v`: **13 passed** in 0.76s.
- `frontend`: `npm run build` -> **0 errors** in 1.94s.

---

## Session 2026-12-08 (LLM 429 Exponential Backoff & Batch Pacing) — Operator: `[gemini]`

### 1. Summary of Changes
- `backend/app/services/llm_service.py`: Added automatic retry with exponential backoff (up to 5 attempts, honoring `Retry-After` header) on HTTP 429 / 5xx responses so free-tier rate limits do not immediately abort screening runs.
- `backend/app/services/topic_screener.py`: Added a 1.0s polite pause between Stage 1 and Stage 2 LLM batches.
- **Verification**: `.\.venv\Scripts\pytest.exe -v` -> **5 passed** in 2.1s.

---

## Session 2026-12-08 (Full Abstract Display in Library & Reader Modal) — Operator: `[gemini]`

### 1. Summary of Changes
- `frontend/src/pages/LibraryPage.tsx`: Added "展开完整摘要 / 收起摘要" toggle on paper cards that exceed 2 lines.
- `frontend/src/components/PdfReaderModal.tsx`: Added an open-by-default scrollable **官方摘要（Abstract）** panel above the reading notes editor.
- **Verification**: `npm run build` -> **0 errors** in 8.62s.

---

## Session 2026-12-16 (Expand to 13 Conferences: ECCV, ICLR, NeurIPS, ICML, COLT, ACL, EMNLP, NAACL, ICRA, IROS) — Operator: `[gemini]`

### 1. Summary of Changes
Added 6 new conference adapter modules and multi-source abstract enrichment routing, expanding `ADAPTER_REGISTRY` from 3 to **13 venues**:
- `backend/app/adapters/ecva.py`: **ECCV** via `ecva.net/papers.php` + detail abstract parser.
- `backend/app/adapters/iclr.py`: **ICLR** via `iclr.cc/static/virtual/data/iclr-{year}-orals-posters.json` (includes full abstracts inline).
- `backend/app/adapters/neurips.py`: **NeurIPS** via `proceedings.neurips.cc/paper_files/paper/{year}` + detail abstract parser.
- `backend/app/adapters/pmlr.py`: **ICML** & **COLT** via `proceedings.mlr.press/` dynamic volume lookup + detail abstract parser.
- `backend/app/adapters/acl.py`: **ACL**, **EMNLP**, **NAACL** via `aclanthology.org/events/{slug}-{year}/` (includes full abstracts inline).
- `backend/app/adapters/openalex.py`: **ICRA** (`S4210217939`) & **IROS** (`S4393918188`) via OpenAlex API (metadata + reconstructed abstracts + open-access PDF links where available).
- `backend/app/adapters/registry.py` & `backend/app/services/topic_screener.py`: Registered all 13 venues and routed `enrich_missing_abstracts()` across CVF, ECVA, NeurIPS, PMLR, and ACL Anthology.
- `backend/tests/test_multi_adapters.py`: Added 6 unit/API tests.

### 2. Verification Results (Observed)
- `.\.venv\Scripts\pytest.exe -v`: **11 passed** in 3.74s.
- Live smoke test (`limit=1`, year `2024`) across all 10 new venues (`ECCV`, `ICLR`, `NeurIPS`, `ICML`, `COLT`, `ACL`, `EMNLP`, `NAACL`, `ICRA`, `IROS`): **10/10 succeeded**.
- Note for `agy`/future sessions: `openreview.net/pdf?id=...` currently returns HTTP 403 bot challenge to raw `httpx`, and IEEE ICRA/IROS official PDFs are paywalled (OpenAlex provides open-access PDFs where available).

---

## Session 2026-12-09 (Diagnose & Fix AI Screening Failures: Timeouts + JSON Quirks + Incremental Persistence) — Operator: `[gemini]`

### 1. Root Cause Found in `data/academic_hub.db`
- **Runs #4–#7 (`AI 筛选失败：`)**: `httpx.ReadTimeout` / network drop had an empty `str(exc)` and `llm_service.py` did not retry on `httpx.HTTPError`.
- **Runs #3 & #8 (`Expecting ',' / ':' delimiter`)**: After running 1.5 hours across 6,932 papers (`stage1_matched: 3938`), a single batch returned slightly malformed JSON from `qiniu/conatus-free`, throwing an uncaught exception that discarded the entire run.

### 2. Fixes Applied
- `backend/app/services/llm_service.py`:
  - Added exponential-backoff retry on `httpx.HTTPError` (timeouts / connection resets) and formatted empty `str(exc)` with `type(exc).__name__`.
  - Hardened `extract_json_payload()` against trailing commas and single-quoted dicts, and added 1 retry in `chat_json()` when JSON decoding fails.
- `backend/app/services/topic_screener.py`:
  - Added per-batch `try/except` in both Stage 1 and Stage 2 so one bad batch is skipped with a counter instead of aborting the whole run.
  - Persisted Stage 2 results **incrementally** after every batch so progress and scores appear live and are never lost.
- `backend/tests/test_ai_and_abstract.py`: Expanded `test_extract_json_payload_variants` to cover trailing commas and single-quoted payloads.

### 3. Verification Results (Observed)
- `.\.venv\Scripts\pytest.exe -v`: **5 passed** in 2.4s.

---

## Session 2026-12-08 (Optional Abstract Fetching During Crawl Jobs) — Operator: `[gemini]`

### 1. Summary of Changes
- Added an optional `include_abstracts` toggle on conference crawl jobs so users can fetch official CVF abstracts directly during initial collection (in addition to AI-screening auto-enrichment or manual enrichment).
- **Backend**:
  - `backend/app/db/models.py` & `database.py`: Added `SyncJob.include_abstracts` column + safe additive SQLite `ALTER TABLE` migration in `init_db()`.
  - `backend/app/schemas/paper.py` & `api/routes/jobs.py`: Added `include_abstracts` to `SyncJobCreate` / `SyncJobOut`.
  - `backend/app/services/sync_manager.py`: When `include_abstracts=True`, runs `enrich_missing_abstracts()` concurrently after indexing papers and reports the enriched count in job logs.
- **Frontend**:
  - `frontend/src/types/index.ts` & `api/client.ts`: Added `include_abstracts`.
  - `frontend/src/pages/JobsPage.tsx`: Added "采集时同时抓取官方摘要" checkbox and `"含摘要"` badge on job history cards.

### 2. Verification Results (Observed)
- `.\.venv\Scripts\pytest.exe -v`: **5 passed** in 2.05s.
- `npm run build`: **0 errors** in 2.04s.

---

## Session 2026-12-08 (Fix Google Drive Proxy Detection on Windows) — Operator: `[gemini]`

### 1. Root Cause & Fix
- `credentials.json` and `token.json` were present, but `google-api-python-client` (`httplib2`) does not automatically read Windows WinINet proxy settings (`127.0.0.1:7897`) and lacked `PySocks`, causing `/api/drive/status` to hang/timeout and the frontend `Promise.all` to leave `driveStatus` as `null` (misleadingly showing "未找到 credentials.json").
- **Fixed**:
  - `backend/app/services/drive_service.py`: Added `_detect_proxy_url()` (env vars + Windows registry `Internet Settings`), `_ensure_proxy_env()`, and `_build_httplib2_http(timeout=...)` using `httplib2.proxy_info_from_url(...)` + `google_auth_httplib2.AuthorizedHttp`.
  - `backend/requirements.txt`: Added `pysocks==1.7.1` and installed into `backend\.venv`.
  - `frontend/src/App.tsx`: Switched `refreshMeta` from `Promise.all` to `Promise.allSettled` so one failing/slow endpoint does not blank out the others.

### 2. Verification Results (Observed)
- Direct Python check (`drive_service.get_status()`): returned `credentials_present: true`, `connected: true`, `account_email: "<redacted>@gmail.com"`.
- `.\.venv\Scripts\pytest.exe -v`: **5 passed** in 2.73s.
- `npm run build`: **0 errors** in 2.91s.

---

## Session 2026-12-08 (Abstract Enrichment + Two-Stage LLM Topic Screening) — Operator: `[gemini]`

### 1. Summary of Changes
Implemented official CVF abstract enrichment, universal OpenAI-compatible LLM integration, two-stage AI topic screening (both "screen-before-download" and "screen-in-library"), and selective batch sync to Google Drive.

### 2. Touched Files
- **Backend**:
  - `backend/app/core/config.py`: Added `llm_config_path` (`secrets/llm_config.json`) and env fallbacks (`llm_base_url`, `llm_api_key`, `llm_model`).
  - `backend/app/db/models.py`: Added `TopicScreeningRun` and `TopicScreeningResult` ORM models.
  - `backend/app/schemas/paper.py`: Added `BatchSyncRequest`, `EnrichAbstractsRequest/Response`, `LLMConfigOut/Update`, `LLMTestResponse`, `TopicScreenCreate`, `TopicScreeningRunOut/Detail`.
  - `backend/app/adapters/cvf.py`: Added `parse_cvf_abstract_html` (`<div id="abstract">`) and `fetch_cvf_abstract`.
  - `backend/app/services/llm_service.py`: New universal OpenAI-compatible async client (supports Gemini OpenAI-compat, DeepSeek, OpenAI, Ollama, etc.) with markdown-fence-tolerant JSON extraction and masked API key handling.
  - `backend/app/services/topic_screener.py`: New two-stage async screening pipeline (Stage 1 batch title triage -> optional concurrent CVF abstract enrichment -> Stage 2 0–10 scoring + Chinese rationale + optional auto-tagging).
  - `backend/app/services/sync_manager.py`: Added `start_selected_sync_job` / `_run_selected_sync` for syncing user-selected papers to Google Drive.
  - `backend/app/api/routes/ai.py`, `papers.py`, `main.py`: Added `/api/ai/*`, `/api/papers/batch-sync`, and `/api/papers/enrich-abstracts`.
  - `backend/tests/test_ai_and_abstract.py`: Added 3 unit/API tests for CVF abstract parsing, JSON extraction, and `/api/ai/*` endpoints.
- **Frontend**:
  - `frontend/src/types/index.ts` & `frontend/src/api/client.ts`: Synced all new DTOs and API methods.
  - `frontend/src/pages/AiScreenPage.tsx`: New **AI 主题筛选** workspace (topic input + presets, scope selector `not_synced`/`all`/`synced`, 2-stage abstract toggle, auto-tag, live polling, score-sorted results with expandable abstracts, score threshold quick-select, and one-click batch sync to Google Drive).
  - `frontend/src/pages/SettingsPage.tsx`: Added **大模型 API 配置** card with DeepSeek / Gemini / OpenAI / Ollama presets and connectivity test.
  - `frontend/src/pages/LibraryPage.tsx`: Added "补全缺失摘要" toolbar button, tag badges, and abstract preview on paper cards.
  - `frontend/src/App.tsx`: Added **AI 主题筛选** nav tab and sidebar LLM readiness indicator.

### 3. Verification Results (Observed)
- **Backend tests**: `.\.venv\Scripts\pytest.exe -v` -> **5 passed** in 3.21s (`exit_code: 0`).
- **Frontend build**: `npm run build` (`tsc -b && vite build`) -> **0 errors**, built `dist/` in 10.11s (`exit_code: 0`).

### 4. Next Steps (Ready for `agy` or `Gemini`)
1. User configures LLM API Key in **云盘与设置** (and Google Drive `credentials.json` when ready for cloud sync).
2. Add `OpenReviewAdapter` (ICLR/NeurIPS/ICML) and `ACLAnthologyAdapter` (ACL/EMNLP).
3. Add `POST /api/jobs/{job_id}/retry-failed` and PDF full-text / vector RAG search for Phase 3.

---

## Session 2026-12-08 (Initial MVP Scaffold) — Operator: `[gemini]`

### 1. Current State
Project initialized in `D:\academic_app` with a complete, runnable **Phase 1 MVP** for crawling **CVPR** (plus ICCV/WACV via CVF Open Access) camera-ready PDFs, syncing to Google Drive, and browsing/reading/annotating papers in a modern web UI.

### 2. What Was Built
- **Collaboration & Docs**:
  - `AGENTS.md`: Engineering rules, Windows commands, API sync rules, Gemini <-> agy handoff protocol.
  - `docs/ARCHITECTURE.md`: Data flow, SQLite/SQLAlchemy schema (`papers`, `sync_jobs`), REST API contract, 3-phase roadmap.
  - `README.md`, `.gitignore`, `start-backend.ps1`, `start-frontend.ps1`.
- **Backend (`D:\academic_app\backend`, Python 3.11.7 + FastAPI + SQLAlchemy 2 + SQLite)**:
  - `app/core/config.py`: Settings & path resolution (`data/academic_hub.db`, `secrets/credentials.json`, `secrets/token.json`).
  - `app/db/database.py`, `app/db/models.py`: `Paper` (includes Phase 2 fields `read_status`, `starred`, `tags_json`, `notes`) and `SyncJob`.
  - `app/adapters/base.py`, `app/adapters/cvf.py`, `app/adapters/registry.py`: Pluggable `ConferenceAdapter` + production `CVFAdapter` (CVPR, ICCV, WACV) parsing `openaccess.thecvf.com/{VENUE}{YEAR}?day=all` with fallback.
  - `app/services/drive_service.py`: Google Drive OAuth 2.0 flow, `/AcademicHub/Papers/{Venue}/{Year}/` folder hierarchy cache, resumable upload with filename deduplication, PDF byte streaming.
  - `app/services/sync_manager.py`: Async semaphore-throttled job runner supporting `metadata_only` & `download_and_sync`, idempotent skip for already-synced papers, temp file cleanup, cancellation, and single-paper sync.
  - `app/api/routes/{papers,jobs,drive,venues}.py` & `app/main.py`: Full REST API including `/api/papers/{id}/pdf` proxy (streams from Drive if synced, falls back to official CVF PDF for instant preview).
  - `tests/test_cvf_and_api.py` & `pytest.ini`.
- **Frontend (`D:\academic_app\frontend`, Vite 6 + React 19 + TypeScript + Tailwind CSS v4 + Lucide)**:
  - `src/types/index.ts` & `src/api/client.ts`: Typed API layer synced with backend schemas.
  - `src/App.tsx`: Responsive sidebar navigation (论文库 / 采集任务 / 云盘与设置) + live Google Drive status pill.
  - `src/pages/LibraryPage.tsx`: KPI cards, search & multi-filter toolbar, paper cards (star, read status, sync status, one-click BibTeX copy, single-paper Drive sync, Drive/CVF external links).
  - `src/components/PdfReaderModal.tsx`: Split-view modal with embedded PDF reader + Markdown notes & reading status editor.
  - `src/pages/JobsPage.tsx`: Venue/Year/Mode launcher with quick test-run presets (10 / 50 / all) + 2.5s auto-polling progress bars & cancel button.
  - `src/pages/SettingsPage.tsx`: Google Drive OAuth status, connect/disconnect buttons, copyable redirect URI, and 4-step Cloud Console guide.

### 3. Verification Results (Observed)
- **Backend venv & dependencies**: Created `backend\.venv` via `conda run -n base python -m venv .venv`; `pip install -r requirements.txt` succeeded (`exit_code: 0`).
- **Backend tests**: `.\.venv\Scripts\pytest.exe -v` -> **2 passed** (`test_parse_cvf_proceedings_html`, `test_api_health_and_venues`) in 3.91s (`exit_code: 0`).
- **Frontend dependencies**: `npm install --registry=https://registry.npmmirror.com --no-audit --no-fund` -> added 84 packages (`exit_code: 0`).
- **Frontend typecheck & build**: `npm run build` (`tsc -b && vite build`) -> **0 errors**, built `dist/` in 2.94s (`exit_code: 0`).

### 4. Known Notes & Next Steps (Ready for `agy` or `Gemini`)
1. **User One-Time Setup for Google Drive**: User needs to place Google Cloud OAuth Web Client JSON at `D:\academic_app\secrets\credentials.json` (redirect URI: `http://127.0.0.1:8000/api/drive/callback`), then click **连接 Google Drive** in Settings. (Metadata-only CVPR crawl + online CVF PDF preview work immediately without credentials.)
2. **Suggested Next Tasks**:
   - Run a live smoke test of `CVPR 2024` (`limit_count=10`, `metadata_only`) against `openaccess.thecvf.com` and verify end-to-end UI rendering.
   - Add `POST /api/jobs/{job_id}/retry-failed` endpoint & UI button for one-click retry of failed downloads.
   - Add `OpenReviewAdapter` (ICLR / NeurIPS / ICML) and `ACLAnthologyAdapter` (ACL / EMNLP) in `backend/app/adapters/`.
   - Add abstract lazy-fetching from CVF paper detail pages and tag editing UI on `LibraryPage` / `PdfReaderModal`.
   - For anytime remote access, add authentication middleware (JWT / Google login) + Cloudflare Tunnel deployment guide.
