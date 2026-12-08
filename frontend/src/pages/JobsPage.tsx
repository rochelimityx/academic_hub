import { useEffect, useState } from 'react'
import { CheckCircle2, CloudDownload, Loader2, Play, StopCircle, XCircle } from 'lucide-react'
import { api } from '../api/client'
import type { DriveStatus, JobMode, SyncJob, VenueInfo } from '../types'

interface Props {
  venues: VenueInfo[]
  driveStatus: DriveStatus | null
  onGoToSettings: () => void
}

export function JobsPage({ venues, driveStatus, onGoToSettings }: Props) {
  const [venue, setVenue] = useState('CVPR')
  const [year, setYear] = useState(2024)
  const [mode, setMode] = useState<JobMode>('metadata_only')
  const [includeAbstracts, setIncludeAbstracts] = useState(false)
  const [limitText, setLimitText] = useState('20')
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState('')
  const [jobs, setJobs] = useState<SyncJob[]>([])

  const loadJobs = async () => {
    try {
      const list = await api.listJobs()
      setJobs(list)
    } catch {
      // ignore transient polling error
    }
  }

  useEffect(() => {
    loadJobs()
    const timer = setInterval(loadJobs, 2500)
    return () => clearInterval(timer)
  }, [])

  const selectedVenue = venues.find((v) => v.key === venue)

  const handleStartJob = async () => {
    setSubmitting(true)
    setError('')
    try {
      const limitCount = limitText.trim() ? Number(limitText.trim()) : null
      await api.createJob({
        venue,
        year,
        mode,
        include_abstracts: includeAbstracts,
        limit_count: limitCount && limitCount > 0 ? limitCount : null,
      })
      await loadJobs()
    } catch (e) {
      setError(e instanceof Error ? e.message : '启动任务失败')
    } finally {
      setSubmitting(false)
    }
  }

  const handleCancel = async (jobId: number) => {
    await api.cancelJob(jobId)
    await loadJobs()
  }

  return (
    <div className="space-y-6">
      {/* Launcher card */}
      <div className="rounded-2xl border border-slate-200/80 bg-white p-6 shadow-2xs">
        <div className="flex items-start justify-between gap-4">
          <div>
            <h2 className="text-lg font-semibold text-slate-900">新建顶会终稿采集任务</h2>
            <p className="mt-1 text-sm text-slate-500">
              从官方开放获取源抓取指定年份的全部 Camera-Ready 终稿，并可选自动归档至 Google Drive。
            </p>
          </div>
          <span className="rounded-full bg-indigo-50 px-3 py-1 text-xs font-semibold text-indigo-700">
            CVF Open Access 引擎就绪
          </span>
        </div>

        <div className="mt-6 grid grid-cols-1 gap-4 md:grid-cols-4">
          <div>
            <label className="mb-1.5 block text-xs font-semibold text-slate-600">目标顶会</label>
            <select
              value={venue}
              onChange={(e) => setVenue(e.target.value)}
              className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-sm font-medium text-slate-800 focus:border-indigo-500 focus:bg-white focus:outline-none"
            >
              {(venues.length ? venues : [{ key: 'CVPR', name: 'CVPR', recommended_years: [2025, 2024, 2023] }]).map(
                (v) => (
                  <option key={v.key} value={v.key}>
                    {v.key}
                  </option>
                ),
              )}
            </select>
          </div>

          <div>
            <label className="mb-1.5 block text-xs font-semibold text-slate-600">会议年份</label>
            <input
              type="number"
              min={2013}
              max={2030}
              value={year}
              onChange={(e) => setYear(Number(e.target.value))}
              className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-sm font-medium text-slate-800 focus:border-indigo-500 focus:bg-white focus:outline-none"
            />
            {selectedVenue && (
              <div className="mt-1.5 flex flex-wrap gap-1">
                {selectedVenue.recommended_years.slice(0, 4).map((y) => (
                  <button
                    key={y}
                    type="button"
                    onClick={() => setYear(y)}
                    className={`rounded-md px-2 py-0.5 text-xs transition ${
                      year === y
                        ? 'bg-indigo-600 text-white'
                        : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
                    }`}
                  >
                    {y}
                  </button>
                ))}
              </div>
            )}
          </div>

          <div>
            <label className="mb-1.5 block text-xs font-semibold text-slate-600">执行模式</label>
            <select
              value={mode}
              onChange={(e) => setMode(e.target.value as JobMode)}
              className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-sm font-medium text-slate-800 focus:border-indigo-500 focus:bg-white focus:outline-none"
            >
              <option value="metadata_only">仅导入元数据（快速建索引）</option>
              <option value="download_and_sync">下载终稿 PDF 并同步 Google Drive</option>
            </select>
          </div>

          <div>
            <label className="mb-1.5 block text-xs font-semibold text-slate-600">
              数量上限（留空 = 全部）
            </label>
            <input
              type="number"
              min={1}
              value={limitText}
              onChange={(e) => setLimitText(e.target.value)}
              placeholder="留空抓取整届全部论文"
              className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-sm text-slate-800 focus:border-indigo-500 focus:bg-white focus:outline-none"
            />
            <div className="mt-1.5 flex gap-1">
              {[
                { label: '试跑 10 篇', val: '10' },
                { label: '50 篇', val: '50' },
                { label: '整届全部', val: '' },
              ].map((preset) => (
                <button
                  key={preset.label}
                  type="button"
                  onClick={() => setLimitText(preset.val)}
                  className="rounded-md bg-slate-100 px-2 py-0.5 text-xs text-slate-600 hover:bg-slate-200"
                >
                  {preset.label}
                </button>
              ))}
            </div>
          </div>
        </div>

        {mode === 'download_and_sync' && !driveStatus?.connected && (
          <div className="mt-4 flex items-center justify-between rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">
            <span>当前尚未连接 Google Drive，执行 PDF 同步前请先完成 OAuth 授权。</span>
            <button
              onClick={onGoToSettings}
              className="shrink-0 rounded-lg bg-amber-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-amber-700"
            >
              前往配置云盘
            </button>
          </div>
        )}

        {error && (
          <div className="mt-4 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
            {error}
          </div>
        )}

        <div className="mt-5 flex flex-wrap items-center justify-between gap-4 border-t border-slate-100 pt-4">
          <label className="inline-flex cursor-pointer items-center gap-2 text-sm text-slate-700">
            <input
              type="checkbox"
              checked={includeAbstracts}
              onChange={(e) => setIncludeAbstracts(e.target.checked)}
              className="h-4 w-4 rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
            />
            采集时同时抓取官方摘要（需逐篇请求详情页，整届 2500+ 篇约需 2–4 分钟）
          </label>

          <button
            onClick={handleStartJob}
            disabled={submitting}
            className="inline-flex items-center gap-2 rounded-xl bg-slate-900 px-5 py-2.5 text-sm font-semibold text-white shadow-xs transition hover:bg-indigo-600 disabled:opacity-50"
          >
            {submitting ? <Loader2 className="h-4 w-4 animate-spin" /> : <Play className="h-4 w-4" />}
            启动采集任务
          </button>
        </div>
      </div>

      {/* Job history */}
      <div className="rounded-2xl border border-slate-200/80 bg-white p-6 shadow-2xs">
        <div className="mb-4 flex items-center justify-between">
          <h3 className="text-base font-semibold text-slate-900">任务执行记录</h3>
          <span className="text-xs text-slate-400">每 2.5 秒自动刷新进度</span>
        </div>

        {jobs.length === 0 ? (
          <div className="flex flex-col items-center py-10 text-center text-slate-500">
            <CloudDownload className="h-8 w-8 text-slate-300" />
            <p className="mt-2 text-sm">暂无任务记录，可在上方发起首次 CVPR 采集。</p>
          </div>
        ) : (
          <div className="space-y-3">
            {jobs.map((job) => {
              const pct =
                job.total_papers > 0
                  ? Math.min(100, Math.round((job.processed_papers / job.total_papers) * 100))
                  : job.status === 'completed'
                    ? 100
                    : 0
              const isRunning = job.status === 'running' || job.status === 'queued'

              return (
                <div
                  key={job.id}
                  className="rounded-xl border border-slate-200/80 bg-slate-50/50 p-4"
                >
                  <div className="flex items-center justify-between gap-4">
                    <div className="flex items-center gap-2.5">
                      {isRunning ? (
                        <Loader2 className="h-4 w-4 animate-spin text-indigo-600" />
                      ) : job.status === 'completed' ? (
                        <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                      ) : (
                        <XCircle className="h-4 w-4 text-rose-500" />
                      )}
                      <span className="font-semibold text-slate-900">
                        #{job.id} · {job.venue} {job.year}
                      </span>
                      <span className="rounded-md bg-white px-2 py-0.5 text-xs font-medium text-slate-600 ring-1 ring-slate-200">
                        {job.mode === 'download_and_sync' ? 'PDF 同步云盘' : '仅元数据'}
                      </span>
                      {job.include_abstracts && (
                        <span className="rounded-md bg-indigo-50 px-2 py-0.5 text-xs font-medium text-indigo-700">
                          含摘要
                        </span>
                      )}
                      {job.limit_count && (
                        <span className="text-xs text-slate-500">上限 {job.limit_count} 篇</span>
                      )}
                    </div>

                    <div className="flex items-center gap-3">
                      <span className="text-xs font-medium text-slate-600 tabular-nums">
                        {job.processed_papers} / {job.total_papers} ({pct}%)
                      </span>
                      {isRunning && (
                        <button
                          onClick={() => handleCancel(job.id)}
                          className="inline-flex items-center gap-1 rounded-lg border border-rose-200 bg-white px-2.5 py-1 text-xs font-medium text-rose-600 hover:bg-rose-50"
                        >
                          <StopCircle className="h-3.5 w-3.5" />
                          取消
                        </button>
                      )}
                    </div>
                  </div>

                  <div className="mt-3 h-2 w-full overflow-hidden rounded-full bg-slate-200">
                    <div
                      className={`h-full rounded-full transition-all duration-300 ${
                        job.status === 'failed'
                          ? 'bg-rose-500'
                          : job.status === 'completed_with_errors'
                            ? 'bg-amber-500'
                            : 'bg-indigo-600'
                      }`}
                      style={{ width: `${pct}%` }}
                    />
                  </div>

                  <p className="mt-2 text-xs text-slate-600">{job.log_message}</p>
                </div>
              )
            })}
          </div>
        )}
      </div>
    </div>
  )
}
