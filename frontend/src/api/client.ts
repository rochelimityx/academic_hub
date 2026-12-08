import type {
  DriveStatus,
  EnrichAbstractsResponse,
  JobMode,
  LibraryStats,
  LLMConfig,
  LLMTestResponse,
  Paper,
  PaperListResponse,
  ReadStatus,
  ScreeningScope,
  SyncJob,
  TopicScreeningRun,
  TopicScreeningRunDetail,
  VenueInfo,
} from '../types'

const API_BASE = '/api'

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: {
      'Content-Type': 'application/json',
      ...(init?.headers ?? {}),
    },
    ...init,
  })
  if (!res.ok) {
    let detail = `HTTP ${res.status}`
    try {
      const data = await res.json()
      if (data?.detail) detail = String(data.detail)
    } catch {
      // ignore non-json error body
    }
    throw new Error(detail)
  }
  return res.json() as Promise<T>
}

export const api = {
  getVenues: () => request<VenueInfo[]>('/venues'),

  getStats: () => request<LibraryStats>('/papers/stats'),

  listPapers: (params: {
    q?: string
    venue?: string
    year?: number
    sync_status?: string
    starred?: boolean
    page?: number
    page_size?: number
  }) => {
    const sp = new URLSearchParams()
    if (params.q) sp.set('q', params.q)
    if (params.venue) sp.set('venue', params.venue)
    if (params.year) sp.set('year', String(params.year))
    if (params.sync_status) sp.set('sync_status', params.sync_status)
    if (params.starred !== undefined) sp.set('starred', String(params.starred))
    sp.set('page', String(params.page ?? 1))
    sp.set('page_size', String(params.page_size ?? 24))
    return request<PaperListResponse>(`/papers?${sp.toString()}`)
  },

  updatePaper: (
    paperId: number,
    patch: { read_status?: ReadStatus; starred?: boolean; tags?: string[]; notes?: string },
  ) =>
    request<Paper>(`/papers/${paperId}`, {
      method: 'PATCH',
      body: JSON.stringify(patch),
    }),

  syncSinglePaper: (paperId: number) =>
    request<Paper>(`/papers/${paperId}/sync`, { method: 'POST' }),

  batchSyncPapers: (paperIds: number[]) =>
    request<SyncJob>('/papers/batch-sync', {
      method: 'POST',
      body: JSON.stringify({ paper_ids: paperIds }),
    }),

  enrichAbstracts: (payload: {
    paper_ids?: number[]
    venue?: string
    year?: number
    limit?: number
  }) =>
    request<EnrichAbstractsResponse>('/papers/enrich-abstracts', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  getPaperPdfUrl: (paperId: number) => `${API_BASE}/papers/${paperId}/pdf`,

  listJobs: () => request<SyncJob[]>('/jobs'),

  createJob: (payload: {
    venue: string
    year: number
    mode: JobMode
    include_abstracts?: boolean
    limit_count?: number | null
  }) =>
    request<SyncJob>('/jobs', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  cancelJob: (jobId: number) =>
    request<SyncJob>(`/jobs/${jobId}/cancel`, { method: 'POST' }),

  getDriveStatus: () => request<DriveStatus>('/drive/status'),

  getDriveAuthUrl: () => request<{ auth_url: string }>('/drive/auth-url'),

  disconnectDrive: () => request<{ disconnected: boolean }>('/drive/disconnect', { method: 'POST' }),

  getLlmConfig: () => request<LLMConfig>('/ai/config'),

  updateLlmConfig: (payload: { base_url: string; model: string; api_key?: string }) =>
    request<LLMConfig>('/ai/config', {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),

  testLlmConnection: () => request<LLMTestResponse>('/ai/test', { method: 'POST' }),

  createTopicScreening: (payload: {
    topic: string
    venue?: string
    year?: number
    scope: ScreeningScope
    use_abstract_rerank: boolean
    min_score: number
    auto_tag?: string
  }) =>
    request<TopicScreeningRun>('/ai/screen', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  listScreeningRuns: () => request<TopicScreeningRun[]>('/ai/runs'),

  getScreeningRun: (runId: number) => request<TopicScreeningRunDetail>(`/ai/runs/${runId}`),
}
