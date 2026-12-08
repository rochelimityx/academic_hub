# AcademicHub — System Architecture

## 1. High-Level Data Flow
```text
[Web UI (React + Vite + Tailwind)]
        │  REST API (/api/*)
        ▼
[FastAPI Backend]
  ├── Conference Adapter Registry (CVFAdapter -> CVPR/ICCV/WACV, future OpenReview/ACL)
  ├── Async Sync Manager (Semaphore-throttled download -> Drive upload -> temp cleanup)
  ├── SQLite / SQLAlchemy Store (papers, sync_jobs)
  └── Google Drive Service (OAuth 2.0, folder hierarchy, resumable upload, PDF stream proxy)
        │
        ▼
[Google Drive: /AcademicHub/Papers/{Venue}/{Year}/{PaperID}_{SafeTitle}.pdf]
```

## 2. Database Schema (SQLite -> PostgreSQL Ready)

### `papers`
| Column | Type | Description |
| :--- | :--- | :--- |
| `id` | Integer PK | Internal ID |
| `venue` | String(32) | Canonical venue key (e.g. `CVPR`) |
| `year` | Integer | Conference year (e.g. `2024`) |
| `external_id` | String(128) | Unique per-venue paper slug/key (unique with `venue` + `year`) |
| `title` | String(512) | Paper title |
| `authors_json` | Text (JSON) | List of author names |
| `abstract` | Text | Paper abstract (optional on list crawl, lazy-enrichable) |
| `detail_url` | String(512) | Official proceedings detail page URL |
| `pdf_url` | String(512) | Official camera-ready PDF URL |
| `supp_url` | String(512) | Supplementary material URL (optional) |
| `bibtex` | Text | Official BibTeX entry |
| `version_type` | String(32) | `camera_ready` / `preprint` / `unknown` |
| `sync_status` | String(32) | `metadata_only` / `pending` / `downloading` / `uploading` / `synced` / `failed` |
| `drive_file_id` | String(128) | Google Drive file ID |
| `drive_web_view_link` | String(512) | Google Drive webViewLink |
| `file_size_bytes` | Integer | PDF file size in bytes |
| `sha256` | String(64) | SHA-256 digest of uploaded PDF |
| `error_message` | Text | Last sync error (if `failed`) |
| `read_status` | String(32) | `unread` / `reading` / `done` (Phase 2 ready) |
| `starred` | Boolean | Bookmark flag (Phase 2 ready) |
| `tags_json` | Text (JSON) | Custom user tags (Phase 2 ready) |
| `notes` | Text | Markdown reading notes (Phase 2 ready) |
| `created_at` / `updated_at` | DateTime | Timestamps (UTC) |

### `sync_jobs`
| Column | Type | Description |
| :--- | :--- | :--- |
| `id` | Integer PK | Job ID |
| `venue` | String(32) | Venue key |
| `year` | Integer | Conference year |
| `mode` | String(32) | `metadata_only` or `download_and_sync` |
| `limit_count` | Integer (nullable) | Optional cap for test runs (e.g. first 10 papers) |
| `status` | String(32) | `queued` / `running` / `completed` / `completed_with_errors` / `failed` / `cancelled` |
| `total_papers` | Integer | Total papers discovered/queued |
| `processed_papers` | Integer | Papers processed so far |
| `synced_papers` | Integer | Papers successfully synced in this job |
| `failed_papers` | Integer | Papers failed in this job |
| `log_message` | Text | Human-readable status summary |
| `created_at` / `updated_at` / `finished_at` | DateTime | Timestamps (UTC) |

## 3. REST API Contract
- `GET /api/health` — Service health & version.
- `GET /api/venues` — Supported venues, adapters, and recommended years.
- `GET /api/papers` — Paginated paper list with filters (`q`, `venue`, `year`, `sync_status`, `read_status`, `starred`, `page`, `page_size`).
- `GET /api/papers/stats` — Library summary stats (total, synced, failed, by venue/year).
- `PATCH /api/papers/{paper_id}` — Update `read_status`, `starred`, `tags`, `notes`.
- `GET /api/papers/{paper_id}/pdf` — Stream PDF (from Google Drive if synced, otherwise proxy official PDF URL for seamless preview).
- `POST /api/papers/{paper_id}/sync` — Trigger single-paper download & Google Drive sync.
- `POST /api/papers/batch-sync` — Create a tracked Google Drive sync job for selected `paper_ids` (used after AI topic screening).
- `POST /api/papers/enrich-abstracts` — Concurrently fetch missing official abstracts from CVF detail pages (`<div id="abstract">`).
- `GET /api/ai/config` / `PUT /api/ai/config` / `POST /api/ai/test` — Manage OpenAI-compatible LLM settings (stored in gitignored `secrets/llm_config.json`) and test connectivity.
- `POST /api/ai/screen` — Start a two-stage LLM topic screening run (`stage1_title_triage` -> optional CVF abstract enrichment -> `stage2_deep_scoring` + optional `auto_tag`).
- `GET /api/ai/runs` / `GET /api/ai/runs/{run_id}` — List screening runs and fetch score-sorted paper results with Chinese rationales.
- `POST /api/jobs` — Create & start a conference crawl/sync job (`venue`, `year`, `mode`, `limit_count`).
- `GET /api/jobs` — List recent sync jobs.
- `GET /api/jobs/{job_id}` — Get single job status & progress.
- `POST /api/jobs/{job_id}/cancel` — Request cancellation of a running job.
- `POST /api/jobs/{job_id}/retry-failed` — Retry failed papers for that venue/year.
- `GET /api/drive/status` — Check `credentials.json` presence, OAuth connection state, account email, root folder config.
- `GET /api/drive/auth-url` — Generate Google OAuth 2.0 consent URL.
- `GET /api/drive/callback` — OAuth callback storing `secrets/token.json` and redirecting back to frontend Settings page.
- `POST /api/drive/disconnect` — Remove stored OAuth token.

## 4. Roadmap
- **Phase 1 (Implemented Skeleton + CVPR MVP)**: CVF Open Access adapter (CVPR), SQLite persistence, async download/Drive sync pipeline, React+Tailwind web app with Library, Sync Jobs, Settings, and inline PDF viewer.
- **Phase 2**: OpenReview (ICLR/NeurIPS/ICML) & ACL Anthology adapters, Markdown notes editor, PDF annotations, GitHub/Semantic Scholar enrichment, Zotero export.
- **Phase 3**: Full-text extraction + vector semantic search (RAG), AI paper summary & comparison matrix, conference trend analytics, Cloudflare Tunnel / Docker deployment.
