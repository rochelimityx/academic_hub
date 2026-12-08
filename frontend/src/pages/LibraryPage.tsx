import { useEffect, useState } from 'react'
import {
  BookOpen,
  Check,
  Cloud,
  CloudOff,
  Copy,
  ExternalLink,
  RefreshCw,
  Search,
  Star,
  UploadCloud,
} from 'lucide-react'
import { api } from '../api/client'
import type { LibraryStats, Paper, VenueInfo } from '../types'
import { PdfReaderModal } from '../components/PdfReaderModal'

interface Props {
  venues: VenueInfo[]
  onGoToJobs: () => void
}

const SYNC_BADGE: Record<string, { label: string; cls: string }> = {
  synced: { label: '已归档云盘', cls: 'bg-emerald-50 text-emerald-700 border-emerald-200' },
  metadata_only: { label: '仅元数据', cls: 'bg-slate-100 text-slate-600 border-slate-200' },
  pending: { label: '待同步', cls: 'bg-amber-50 text-amber-700 border-amber-200' },
  downloading: { label: '下载中', cls: 'bg-sky-50 text-sky-700 border-sky-200' },
  uploading: { label: '上传中', cls: 'bg-indigo-50 text-indigo-700 border-indigo-200' },
  failed: { label: '同步失败', cls: 'bg-rose-50 text-rose-700 border-rose-200' },
}

export function LibraryPage({ venues, onGoToJobs }: Props) {
  const [papers, setPapers] = useState<Paper[]>([])
  const [total, setTotal] = useState(0)
  const [stats, setStats] = useState<LibraryStats | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const [query, setQuery] = useState('')
  const [venue, setVenue] = useState('')
  const [year, setYear] = useState('')
  const [syncStatus, setSyncStatus] = useState('')
  const [starredOnly, setStarredOnly] = useState(false)
  const [page, setPage] = useState(1)

  const [activePaper, setActivePaper] = useState<Paper | null>(null)
  const [copiedId, setCopiedId] = useState<number | null>(null)
  const [syncingId, setSyncingId] = useState<number | null>(null)
  const [expandedAbsIds, setExpandedAbsIds] = useState<Set<number>>(new Set())
  const [enriching, setEnriching] = useState(false)
  const [enrichTip, setEnrichTip] = useState('')

  const toggleAbstractExpand = (paperId: number) => {
    setExpandedAbsIds((prev) => {
      const next = new Set(prev)
      if (next.has(paperId)) next.delete(paperId)
      else next.add(paperId)
      return next
    })
  }

  const handleEnrichAbstracts = async () => {
    setEnriching(true)
    setEnrichTip('')
    setError('')
    try {
      const res = await api.enrichAbstracts({
        venue: venue || undefined,
        year: year ? Number(year) : undefined,
        limit: 50,
      })
      setEnrichTip(`摘要补全完成：本次处理 ${res.requested} 篇，成功补全 ${res.enriched} 篇。`)
      await fetchAll()
    } catch (e) {
      setError(e instanceof Error ? e.message : '补全摘要失败')
    } finally {
      setEnriching(false)
    }
  }

  const fetchAll = async () => {
    setLoading(true)
    setError('')
    try {
      const [res, st] = await Promise.all([
        api.listPapers({
          q: query || undefined,
          venue: venue || undefined,
          year: year ? Number(year) : undefined,
          sync_status: syncStatus || undefined,
          starred: starredOnly ? true : undefined,
          page,
          page_size: 20,
        }),
        api.getStats(),
      ])
      setPapers(res.items)
      setTotal(res.total)
      setStats(st)
    } catch (e) {
      setError(e instanceof Error ? e.message : '加载论文库失败')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    const t = setTimeout(fetchAll, 150)
    return () => clearTimeout(t)
  }, [query, venue, year, syncStatus, starredOnly, page])

  const handleToggleStar = async (paper: Paper) => {
    const updated = await api.updatePaper(paper.id, { starred: !paper.starred })
    setPapers((prev) => prev.map((p) => (p.id === updated.id ? updated : p)))
  }

  const handleCopyBib = async (paper: Paper) => {
    if (!paper.bibtex) return
    await navigator.clipboard.writeText(paper.bibtex)
    setCopiedId(paper.id)
    setTimeout(() => setCopiedId(null), 1600)
  }

  const handleSyncSingle = async (paper: Paper) => {
    setSyncingId(paper.id)
    setError('')
    try {
      const updated = await api.syncSinglePaper(paper.id)
      setPapers((prev) => prev.map((p) => (p.id === updated.id ? updated : p)))
    } catch (e) {
      setError(e instanceof Error ? e.message : '单篇同步失败')
    } finally {
      setSyncingId(null)
    }
  }

  const totalPages = Math.max(1, Math.ceil(total / 20))

  return (
    <div className="space-y-6">
      {/* KPI strip */}
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        {[
          { label: '已收录终稿', value: stats?.total_papers ?? 0, accent: 'text-slate-900' },
          { label: '已归档 Google Drive', value: stats?.synced_papers ?? 0, accent: 'text-emerald-600' },
          { label: '星标精读', value: stats?.starred_papers ?? 0, accent: 'text-amber-600' },
          { label: '待重试失败项', value: stats?.failed_papers ?? 0, accent: 'text-rose-600' },
        ].map((kpi) => (
          <div
            key={kpi.label}
            className="rounded-2xl border border-slate-200/80 bg-white px-5 py-4 shadow-2xs"
          >
            <div className="text-xs font-medium text-slate-500">{kpi.label}</div>
            <div className={`mt-1.5 text-2xl font-bold tracking-tight tabular-nums ${kpi.accent}`}>
              {kpi.value.toLocaleString()}
            </div>
          </div>
        ))}
      </div>

      {/* Filter toolbar */}
      <div className="flex flex-wrap items-center gap-3 rounded-2xl border border-slate-200/80 bg-white p-4 shadow-2xs">
        <div className="relative min-w-[240px] flex-1">
          <Search className="pointer-events-none absolute top-1/2 left-3.5 h-4 w-4 -translate-y-1/2 text-slate-400" />
          <input
            value={query}
            onChange={(e) => {
              setPage(1)
              setQuery(e.target.value)
            }}
            placeholder="搜索论文标题、作者、笔记..."
            className="w-full rounded-xl border border-slate-200 bg-slate-50/70 py-2 pr-3 pl-10 text-sm text-slate-800 placeholder:text-slate-400 focus:border-indigo-500 focus:bg-white focus:outline-none"
          />
        </div>

        <select
          value={venue}
          onChange={(e) => {
            setPage(1)
            setVenue(e.target.value)
          }}
          className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm text-slate-700 focus:border-indigo-500 focus:outline-none"
        >
          <option value="">全部会议</option>
          {venues.map((v) => (
            <option key={v.key} value={v.key}>
              {v.key}
            </option>
          ))}
        </select>

        <input
          type="number"
          value={year}
          onChange={(e) => {
            setPage(1)
            setYear(e.target.value)
          }}
          placeholder="年份 (如 2024)"
          className="w-32 rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm text-slate-700 placeholder:text-slate-400 focus:border-indigo-500 focus:outline-none"
        />

        <select
          value={syncStatus}
          onChange={(e) => {
            setPage(1)
            setSyncStatus(e.target.value)
          }}
          className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm text-slate-700 focus:border-indigo-500 focus:outline-none"
        >
          <option value="">全部状态</option>
          <option value="synced">已归档云盘</option>
          <option value="metadata_only">仅元数据</option>
          <option value="failed">同步失败</option>
        </select>

        <button
          onClick={() => {
            setPage(1)
            setStarredOnly((v) => !v)
          }}
          className={`inline-flex items-center gap-1.5 rounded-xl border px-3 py-2 text-sm font-medium transition ${
            starredOnly
              ? 'border-amber-300 bg-amber-50 text-amber-700'
              : 'border-slate-200 bg-white text-slate-700 hover:bg-slate-50'
          }`}
        >
          <Star className={`h-4 w-4 ${starredOnly ? 'fill-amber-400 text-amber-500' : ''}`} />
          星标
        </button>

        <button
          onClick={handleEnrichAbstracts}
          disabled={enriching}
          className="inline-flex items-center gap-1.5 rounded-xl border border-indigo-200 bg-indigo-50 px-3 py-2 text-xs font-semibold text-indigo-700 transition hover:bg-indigo-100 disabled:opacity-50"
          title="批量从 CVF 官方详情页补全最多 50 篇缺失的摘要"
        >
          {enriching ? '补全摘要中...' : '补全缺失摘要'}
        </button>

        <button
          onClick={fetchAll}
          className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm text-slate-600 transition hover:bg-slate-50"
          title="刷新"
        >
          <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
        </button>
      </div>

      {enrichTip && (
        <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
          {enrichTip}
        </div>
      )}

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          {error}
        </div>
      )}

      {/* Paper list */}
      {!loading && papers.length === 0 ? (
        <div className="flex flex-col items-center justify-center rounded-2xl border border-dashed border-slate-300 bg-white px-6 py-16 text-center">
          <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-indigo-50 text-indigo-600">
            <BookOpen className="h-6 w-6" />
          </div>
          <h3 className="mt-4 text-base font-semibold text-slate-900">论文库暂为空</h3>
          <p className="mt-1 max-w-md text-sm text-slate-500">
            前往“采集任务”选择 CVPR 与目标年份，即可一键导入全部终稿索引并自动归档 PDF 至 Google Drive。
          </p>
          <button
            onClick={onGoToJobs}
            className="mt-5 inline-flex items-center gap-2 rounded-xl bg-slate-900 px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-indigo-600"
          >
            <UploadCloud className="h-4 w-4" />
            立即创建 CVPR 采集任务
          </button>
        </div>
      ) : (
        <div className="space-y-3">
          {papers.map((paper) => {
            const badge = SYNC_BADGE[paper.sync_status] ?? SYNC_BADGE.metadata_only
            return (
              <article
                key={paper.id}
                className="group rounded-2xl border border-slate-200/80 bg-white p-5 shadow-2xs transition hover:border-indigo-200 hover:shadow-md"
              >
                <div className="flex items-start justify-between gap-4">
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="inline-flex items-center rounded-md bg-slate-900 px-2 py-0.5 text-xs font-semibold text-white">
                        {paper.venue} {paper.year}
                      </span>
                      <span
                        className={`inline-flex items-center gap-1 rounded-md border px-2 py-0.5 text-xs font-medium ${badge.cls}`}
                      >
                        {paper.sync_status === 'synced' ? (
                          <Cloud className="h-3 w-3" />
                        ) : (
                          <CloudOff className="h-3 w-3" />
                        )}
                        {badge.label}
                      </span>
                      {paper.read_status !== 'unread' && (
                        <span className="inline-flex items-center rounded-md bg-indigo-50 px-2 py-0.5 text-xs font-medium text-indigo-700">
                          {paper.read_status === 'reading' ? '在读' : '已精读'}
                        </span>
                      )}
                    </div>

                    <h3
                      onClick={() => setActivePaper(paper)}
                      className="mt-2 cursor-pointer text-base font-semibold leading-snug text-slate-900 transition group-hover:text-indigo-600"
                    >
                      {paper.title}
                    </h3>

                    <p className="mt-1.5 line-clamp-1 text-sm text-slate-500">
                      {paper.authors.length ? paper.authors.join(', ') : '作者信息未收录'}
                    </p>

                    {paper.tags.length > 0 && (
                      <div className="mt-2 flex flex-wrap gap-1.5">
                        {paper.tags.map((t) => (
                          <span
                            key={t}
                            className="rounded-md bg-indigo-50 px-2 py-0.5 text-[11px] font-medium text-indigo-700"
                          >
                            #{t}
                          </span>
                        ))}
                      </div>
                    )}

                    {paper.abstract && (
                      <div className="mt-2">
                        <p
                          className={`text-xs leading-relaxed text-slate-600 ${
                            expandedAbsIds.has(paper.id) ? '' : 'line-clamp-2'
                          }`}
                        >
                          {paper.abstract}
                        </p>
                        {paper.abstract.length > 140 && (
                          <button
                            type="button"
                            onClick={() => toggleAbstractExpand(paper.id)}
                            className="mt-1 text-xs font-medium text-indigo-600 hover:underline"
                          >
                            {expandedAbsIds.has(paper.id) ? '收起摘要' : '展开完整摘要'}
                          </button>
                        )}
                      </div>
                    )}

                    {paper.error_message && (
                      <p className="mt-2 text-xs text-rose-600">错误：{paper.error_message}</p>
                    )}
                  </div>

                  <button
                    onClick={() => handleToggleStar(paper)}
                    className="rounded-lg p-2 text-slate-400 transition hover:bg-amber-50 hover:text-amber-500"
                    title="星标收藏"
                  >
                    <Star
                      className={`h-4 w-4 ${paper.starred ? 'fill-amber-400 text-amber-500' : ''}`}
                    />
                  </button>
                </div>

                <div className="mt-4 flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 pt-3">
                  <div className="flex flex-wrap items-center gap-2">
                    <button
                      onClick={() => setActivePaper(paper)}
                      className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white transition hover:bg-indigo-700"
                    >
                      <BookOpen className="h-3.5 w-3.5" />
                      在线阅读 & 笔记
                    </button>

                    {paper.sync_status !== 'synced' && (
                      <button
                        onClick={() => handleSyncSingle(paper)}
                        disabled={syncingId === paper.id}
                        className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 transition hover:bg-slate-50 disabled:opacity-50"
                      >
                        <UploadCloud className="h-3.5 w-3.5" />
                        {syncingId === paper.id ? '同步中...' : '同步到 Drive'}
                      </button>
                    )}

                    {paper.bibtex && (
                      <button
                        onClick={() => handleCopyBib(paper)}
                        className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 transition hover:bg-slate-50"
                      >
                        {copiedId === paper.id ? (
                          <Check className="h-3.5 w-3.5 text-emerald-600" />
                        ) : (
                          <Copy className="h-3.5 w-3.5" />
                        )}
                        {copiedId === paper.id ? '已复制' : 'BibTeX'}
                      </button>
                    )}
                  </div>

                  <div className="flex items-center gap-3 text-xs text-slate-500">
                    {paper.drive_web_view_link && (
                      <a
                        href={paper.drive_web_view_link}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-1 font-medium text-emerald-700 hover:underline"
                      >
                        <ExternalLink className="h-3.5 w-3.5" />
                        云盘文件
                      </a>
                    )}
                    {paper.detail_url && (
                      <a
                        href={paper.detail_url}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-1 hover:text-indigo-600 hover:underline"
                      >
                        <ExternalLink className="h-3.5 w-3.5" />
                        CVF 官方页
                      </a>
                    )}
                  </div>
                </div>
              </article>
            )
          })}
        </div>
      )}

      {/* Pagination */}
      {total > 20 && (
        <div className="flex items-center justify-between rounded-xl border border-slate-200 bg-white px-4 py-3 text-sm">
          <span className="text-slate-500 tabular-nums">
            共 {total.toLocaleString()} 篇 · 第 {page} / {totalPages} 页
          </span>
          <div className="flex gap-2">
            <button
              disabled={page <= 1}
              onClick={() => setPage((p) => Math.max(1, p - 1))}
              className="rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-40"
            >
              上一页
            </button>
            <button
              disabled={page >= totalPages}
              onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
              className="rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-40"
            >
              下一页
            </button>
          </div>
        </div>
      )}

      {activePaper && (
        <PdfReaderModal
          paper={activePaper}
          onClose={() => setActivePaper(null)}
          onUpdated={(updated) => {
            setActivePaper(updated)
            setPapers((prev) => prev.map((p) => (p.id === updated.id ? updated : p)))
          }}
        />
      )}
    </div>
  )
}
