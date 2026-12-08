export type SyncStatus =
  | 'metadata_only'
  | 'pending'
  | 'downloading'
  | 'uploading'
  | 'synced'
  | 'failed'

export type ReadStatus = 'unread' | 'reading' | 'done'
export type JobMode = 'metadata_only' | 'download_and_sync'

export interface Paper {
  id: number
  venue: string
  year: number
  external_id: string
  title: string
  authors: string[]
  abstract: string
  detail_url: string
  pdf_url: string
  supp_url: string
  bibtex: string
  version_type: string
  sync_status: SyncStatus
  drive_file_id: string
  drive_web_view_link: string
  file_size_bytes: number | null
  sha256: string
  error_message: string
  read_status: ReadStatus
  starred: boolean
  tags: string[]
  notes: string
  created_at: string
  updated_at: string
}

export interface PaperListResponse {
  items: Paper[]
  total: number
  page: number
  page_size: number
}

export interface VenueYearCount {
  venue: string
  year: number
  total: number
  synced: number
  failed: number
}

export interface LibraryStats {
  total_papers: number
  synced_papers: number
  failed_papers: number
  starred_papers: number
  by_venue_year: VenueYearCount[]
}

export interface SyncJob {
  id: number
  venue: string
  year: number
  mode: JobMode
  include_abstracts: boolean
  limit_count: number | null
  status: 'queued' | 'running' | 'completed' | 'completed_with_errors' | 'failed' | 'cancelled'
  total_papers: number
  processed_papers: number
  synced_papers: number
  failed_papers: number
  log_message: string
  created_at: string
  updated_at: string
  finished_at: string | null
}

export interface VenueInfo {
  key: string
  name: string
  adapter: string
  description: string
  recommended_years: number[]
  supports_camera_ready: boolean
}

export interface DriveStatus {
  credentials_present: boolean
  connected: boolean
  account_email: string | null
  root_folder: string
  credentials_path: string
  redirect_uri: string
  error: string | null
}

export interface LLMConfig {
  configured: boolean
  base_url: string
  model: string
  api_key_masked: string
}

export interface LLMTestResponse {
  ok: boolean
  model: string
  reply: string
  error: string
}

export interface EnrichAbstractsResponse {
  requested: number
  enriched: number
  failed: number
}

export type ScreeningScope = 'all' | 'not_synced' | 'synced'

export interface TopicScreeningResultItem {
  paper_id: number
  score: number
  reason: string
  paper: Paper
}

export interface TopicScreeningRun {
  id: number
  topic: string
  venue: string
  year: number | null
  scope: ScreeningScope
  use_abstract_rerank: boolean
  min_score: number
  auto_tag: string
  model_used: string
  status: 'queued' | 'running' | 'completed' | 'failed'
  stage: string
  total_candidates: number
  stage1_matched: number
  final_matched: number
  log_message: string
  created_at: string
  updated_at: string
  finished_at: string | null
}

export interface TopicScreeningRunDetail extends TopicScreeningRun {
  results: TopicScreeningResultItem[]
}
