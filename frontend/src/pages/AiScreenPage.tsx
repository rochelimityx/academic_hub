import { useEffect, useState } from 'react'
import {
  BookOpen,
  CheckCircle2,
  CloudUpload,
  Loader2,
  Sparkles,
  Tag,
  XCircle,
} from 'lucide-react'
import { api } from '../api/client'
import type {
  LLMConfig,
  Paper,
  ScreeningScope,
  TopicScreeningRun,
  TopicScreeningRunDetail,
  VenueInfo,
} from '../types'
import { PdfReaderModal } from '../components/PdfReaderModal'

interface Props {
  venues: VenueInfo[]
  llmConfig: LLMConfig | null
  onGoToSettings: () => void
  onGoToJobs: () => void
}

const EXAMPLE_TOPICS = [
  '3D Gaussian Splatting 与动态场景重建 / 实时渲染',
  '多模态大模型（MLLM）视觉推理与幻觉缓解',
  '视频生成与 Diffusion Transformer 加速方法',
]

export function AiScreenPage({ venues, llmConfig, onGoToSettings, onGoToJobs }: Props) {
  const [topic, setTopic] = useState('')
  const [venue, setVenue] = useState('CVPR')
  const [year, setYear] = useState('')
  const [scope, setScope] = useState<ScreeningScope>('not_synced')
  const [useAbstractRerank, setUseAbstractRerank] = useState(true)
  const [minScore, setMinScore] = useState(7)
  const [autoTag, setAutoTag] = useState('')

  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState('')
  const [syncNotice, setSyncNotice] = useState('')

  const [runs, setRuns] = useState<TopicScreeningRun[]>([])
  const [activeRunId, setActiveRunId] = useState<number | null>(null)
  const [activeDetail, setActiveDetail] = useState<TopicScreeningRunDetail | null>(null)
  const [selectedIds, setSelectedIds] = useState<Set<number>>(new Set())
  const [batchSyncing, setBatchSyncing] = useState(false)
  const [readerPaper, setReaderPaper] = useState<Paper | null>(null)

  const loadRuns = async () => {
    try {
      const list = await api.listScreeningRuns()
      setRuns(list)
      if (activeRunId === null && list.length > 0) {
        setActiveRunId(list[0].id)
      }
    } catch {
      // ignore transient error
    }
  }

  const loadRunDetail = async (id: number) => {
    try {
      const detail = await api.getScreeningRun(id)
      setActiveDetail(detail)
    } catch {
      // ignore
    }
  }

  useEffect(() => {
    loadRuns()
    const t = setInterval(loadRuns, 2500)
    return () => clearInterval(t)
  }, [])

  useEffect(() => {
    if (activeRunId === null) return
    loadRunDetail(activeRunId)
    const t = setInterval(() => loadRunDetail(activeRunId), 2500)
    return () => clearInterval(t)
  }, [activeRunId])

  const handleStartScreening = async () => {
    if (!topic.trim()) {
      setError('请先输入你想筛选的研究主题或关键词描述。')
      return
    }
    setSubmitting(true)
    setError('')
    setSyncNotice('')
    try {
      const run = await api.createTopicScreening({
        topic: topic.trim(),
        venue: venue || undefined,
        year: year ? Number(year) : undefined,
        scope,
        use_abstract_rerank: useAbstractRerank,
        min_score: minScore,
        auto_tag: autoTag.trim() || undefined,
      })
      setActiveRunId(run.id)
      setSelectedIds(new Set())
      await loadRuns()
      await loadRunDetail(run.id)
    } catch (e) {
      setError(e instanceof Error ? e.message : '启动 AI 筛选失败')
    } finally {
      setSubmitting(false)
    }
  }

  const toggleSelect = (pid: number) => {
    setSelectedIds((prev) => {
      const next = new Set(prev)
      if (next.has(pid)) next.delete(pid)
      else next.add(pid)
      return next
    })
  }

  const selectByScore = (threshold: number) => {
    if (!activeDetail) return
    const next = new Set(
      activeDetail.results
        .filter((r) => r.score >= threshold)
        .map((r) => r.paper_id),
    )
    setSelectedIds(next)
  }

  const handleBatchSync = async () => {
    if (selectedIds.size === 0) return
    setBatchSyncing(true)
    setError('')
    setSyncNotice('')
    try {
      const job = await api.batchSyncPapers(Array.from(selectedIds))
      setSyncNotice(`已创建同步任务 #${job.id}，共 ${selectedIds.size} 篇论文正在归档至 Google Drive。`)
    } catch (e) {
      setError(e instanceof Error ? e.message : '创建批量同步任务失败')
    } finally {
      setBatchSyncing(false)
    }
  }

  const scoreBadgeClass = (score: number) => {
    if (score >= 8) return 'bg-emerald-50 text-emerald-700 border-emerald-200'
    if (score >= 6) return 'bg-indigo-50 text-indigo-700 border-indigo-200'
    return 'bg-slate-100 text-slate-600 border-slate-200'
  }

  return (
    <div className="space-y-6">
      {/* Config Card */}
      <div className="rounded-2xl border border-slate-200/80 bg-white p-6 shadow-2xs">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <div className="flex items-center gap-2">
              <Sparkles className="h-5 w-5 text-indigo-600" />
              <h2 className="text-lg font-semibold text-slate-900">大模型按 Topic 智能筛选论文</h2>
            </div>
            <p className="mt-1 text-sm text-slate-500">
              两阶段管线：先对整届标题快速初筛，再自动补全候选论文官方摘要并由大模型打分（0–10）与给出中文理由，最后勾选一键同步至 Google Drive。
            </p>
          </div>

          {llmConfig?.configured ? (
            <span className="rounded-full bg-emerald-50 px-3 py-1 text-xs font-semibold text-emerald-700">
              当前模型：{llmConfig.model}
            </span>
          ) : (
            <button
              onClick={onGoToSettings}
              className="rounded-xl bg-amber-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-amber-700"
            >
              先配置大模型 API Key
            </button>
          )}
        </div>

        <div className="mt-5">
          <label className="mb-1.5 block text-xs font-semibold text-slate-600">
            研究主题 / 筛选要求（支持中英文自然语言）
          </label>
          <textarea
            rows={2}
            value={topic}
            onChange={(e) => setTopic(e.target.value)}
            placeholder="例如：只筛选与 3D Gaussian Splatting 动态场景重建或实时压缩相关的论文，排除纯 2D 图像编辑..."
            className="w-full rounded-xl border border-slate-200 bg-slate-50/70 p-3 text-sm text-slate-800 placeholder:text-slate-400 focus:border-indigo-500 focus:bg-white focus:outline-none"
          />
          <div className="mt-2 flex flex-wrap items-center gap-1.5">
            <span className="text-xs text-slate-400">示例主题：</span>
            {EXAMPLE_TOPICS.map((ex) => (
              <button
                key={ex}
                type="button"
                onClick={() => setTopic(ex)}
                className="rounded-lg bg-slate-100 px-2.5 py-1 text-xs text-slate-600 transition hover:bg-indigo-50 hover:text-indigo-700"
              >
                {ex}
              </button>
            ))}
          </div>
        </div>

        <div className="mt-4 grid grid-cols-1 gap-4 md:grid-cols-5">
          <div>
            <label className="mb-1.5 block text-xs font-semibold text-slate-600">会议范围</label>
            <select
              value={venue}
              onChange={(e) => setVenue(e.target.value)}
              className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-sm text-slate-800 focus:border-indigo-500 focus:bg-white focus:outline-none"
            >
              <option value="">全部会议</option>
              {venues.map((v) => (
                <option key={v.key} value={v.key}>
                  {v.key}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="mb-1.5 block text-xs font-semibold text-slate-600">年份（可选）</label>
            <input
              type="number"
              value={year}
              onChange={(e) => setYear(e.target.value)}
              placeholder="如 2024"
              className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-sm text-slate-800 focus:border-indigo-500 focus:bg-white focus:outline-none"
            />
          </div>

          <div>
            <label className="mb-1.5 block text-xs font-semibold text-slate-600">筛选对象</label>
            <select
              value={scope}
              onChange={(e) => setScope(e.target.value as ScreeningScope)}
              className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-sm text-slate-800 focus:border-indigo-500 focus:bg-white focus:outline-none"
            >
              <option value="not_synced">未同步论文（先筛后下）</option>
              <option value="all">库内全部论文</option>
              <option value="synced">已归档云盘论文（库内筛选）</option>
            </select>
          </div>

          <div>
            <label className="mb-1.5 block text-xs font-semibold text-slate-600">推荐分阈值</label>
            <select
              value={minScore}
              onChange={(e) => setMinScore(Number(e.target.value))}
              className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-sm text-slate-800 focus:border-indigo-500 focus:bg-white focus:outline-none"
            >
              {[5, 6, 7, 8, 9].map((s) => (
                <option key={s} value={s}>
                  ≥ {s} 分
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="mb-1.5 block text-xs font-semibold text-slate-600">自动打标签（可选）</label>
            <input
              value={autoTag}
              onChange={(e) => setAutoTag(e.target.value)}
              placeholder="如 3DGS"
              className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-sm text-slate-800 focus:border-indigo-500 focus:bg-white focus:outline-none"
            />
          </div>
        </div>

        <div className="mt-4 flex flex-wrap items-center justify-between gap-4 border-t border-slate-100 pt-4">
          <label className="inline-flex cursor-pointer items-center gap-2 text-sm text-slate-700">
            <input
              type="checkbox"
              checked={useAbstractRerank}
              onChange={(e) => setUseAbstractRerank(e.target.checked)}
              className="h-4 w-4 rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
            />
            初筛命中后自动抓取官方摘要，再由大模型二阶段精排打分（推荐）
          </label>

          <button
            onClick={handleStartScreening}
            disabled={submitting || !llmConfig?.configured}
            className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-5 py-2.5 text-sm font-semibold text-white shadow-xs transition hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-45"
          >
            {submitting ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
            开始 AI 筛选
          </button>
        </div>

        {error && (
          <div className="mt-4 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
            {error}
          </div>
        )}
        {syncNotice && (
          <div className="mt-4 flex items-center justify-between rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
            <span>{syncNotice}</span>
            <button
              onClick={onGoToJobs}
              className="rounded-lg bg-emerald-600 px-3 py-1 text-xs font-semibold text-white hover:bg-emerald-700"
            >
              查看同步进度
            </button>
          </div>
        )}
      </div>

      {/* History + Results Split */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Run history list */}
        <div className="rounded-2xl border border-slate-200/80 bg-white p-4 shadow-2xs lg:col-span-4">
          <h3 className="mb-3 text-sm font-semibold text-slate-900">历史筛选批次</h3>
          {runs.length === 0 ? (
            <p className="py-8 text-center text-xs text-slate-400">暂无筛选记录</p>
          ) : (
            <div className="space-y-2">
              {runs.map((r) => {
                const active = r.id === activeRunId
                const running = r.status === 'running' || r.status === 'queued'
                return (
                  <button
                    key={r.id}
                    onClick={() => {
                      setActiveRunId(r.id)
                      setSelectedIds(new Set())
                    }}
                    className={`w-full rounded-xl border p-3 text-left transition ${
                      active
                        ? 'border-indigo-300 bg-indigo-50/70'
                        : 'border-slate-200/70 bg-slate-50/40 hover:bg-slate-50'
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-800">
                        {running ? (
                          <Loader2 className="h-3.5 w-3.5 animate-spin text-indigo-600" />
                        ) : r.status === 'completed' ? (
                          <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" />
                        ) : (
                          <XCircle className="h-3.5 w-3.5 text-rose-500" />
                        )}
                        #{r.id} {r.venue || '全部'} {r.year || ''}
                      </span>
                      <span className="text-[11px] text-slate-500 tabular-nums">
                        命中 {r.final_matched} 篇
                      </span>
                    </div>
                    <p className="mt-1 line-clamp-2 text-xs text-slate-600">{r.topic}</p>
                    <p className="mt-1 text-[11px] text-slate-400">{r.log_message}</p>
                  </button>
                )
              })}
            </div>
          )}
        </div>

        {/* Active run results */}
        <div className="rounded-2xl border border-slate-200/80 bg-white p-5 shadow-2xs lg:col-span-8">
          {!activeDetail ? (
            <div className="py-16 text-center text-sm text-slate-400">
              在上方输入 Topic 启动 AI 筛选，或从左侧选择一条历史筛选批次。
            </div>
          ) : (
            <div className="space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-4">
                <div>
                  <h3 className="text-base font-semibold text-slate-900">
                    批次 #{activeDetail.id} 筛选结果
                  </h3>
                  <p className="mt-0.5 text-xs text-slate-500">{activeDetail.log_message}</p>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  <button
                    onClick={() => selectByScore(8)}
                    className="rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                  >
                    全选 ≥8 分
                  </button>
                  <button
                    onClick={() => selectByScore(7)}
                    className="rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                  >
                    全选 ≥7 分
                  </button>
                  <button
                    onClick={() => setSelectedIds(new Set())}
                    className="rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-medium text-slate-500 hover:bg-slate-50"
                  >
                    清空
                  </button>
                  <button
                    onClick={handleBatchSync}
                    disabled={selectedIds.size === 0 || batchSyncing}
                    className="inline-flex items-center gap-1.5 rounded-xl bg-slate-900 px-3.5 py-1.5 text-xs font-semibold text-white transition hover:bg-indigo-600 disabled:opacity-40"
                  >
                    <CloudUpload className="h-3.5 w-3.5" />
                    {batchSyncing
                      ? '创建任务中...'
                      : `同步选中 (${selectedIds.size}) 到 Google Drive`}
                  </button>
                </div>
              </div>

              {activeDetail.results.length === 0 ? (
                <div className="py-10 text-center text-sm text-slate-400">
                  {activeDetail.status === 'running' || activeDetail.status === 'queued'
                    ? '大模型正在分析中，结果将自动刷新显示...'
                    : '本批次暂无命中结果。'}
                </div>
              ) : (
                <div className="space-y-3">
                  {activeDetail.results.map((item) => {
                    const checked = selectedIds.has(item.paper_id)
                    return (
                      <div
                        key={item.paper_id}
                        className={`rounded-xl border p-4 transition ${
                          checked
                            ? 'border-indigo-300 bg-indigo-50/30'
                            : 'border-slate-200/80 bg-white hover:border-slate-300'
                        }`}
                      >
                        <div className="flex items-start gap-3">
                          <input
                            type="checkbox"
                            checked={checked}
                            onChange={() => toggleSelect(item.paper_id)}
                            className="mt-1 h-4 w-4 rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
                          />
                          <div className="min-w-0 flex-1">
                            <div className="flex flex-wrap items-center gap-2">
                              <span
                                className={`inline-flex items-center rounded-md border px-2 py-0.5 text-xs font-bold tabular-nums ${scoreBadgeClass(
                                  item.score,
                                )}`}
                              >
                                {item.score} / 10
                              </span>
                              <span className="rounded-md bg-slate-900 px-2 py-0.5 text-xs font-semibold text-white">
                                {item.paper.venue} {item.paper.year}
                              </span>
                              {item.paper.sync_status === 'synced' && (
                                <span className="rounded-md bg-emerald-50 px-2 py-0.5 text-xs font-medium text-emerald-700">
                                  已在云盘
                                </span>
                              )}
                              {item.paper.tags.map((t) => (
                                <span
                                  key={t}
                                  className="inline-flex items-center gap-1 rounded-md bg-indigo-50 px-2 py-0.5 text-[11px] font-medium text-indigo-700"
                                >
                                  <Tag className="h-2.5 w-2.5" />
                                  {t}
                                </span>
                              ))}
                            </div>

                            <h4
                              onClick={() => setReaderPaper(item.paper)}
                              className="mt-1.5 cursor-pointer text-sm font-semibold text-slate-900 hover:text-indigo-600"
                            >
                              {item.paper.title}
                            </h4>

                            {item.reason && (
                              <p className="mt-1.5 rounded-lg bg-slate-50 px-3 py-2 text-xs leading-relaxed text-slate-700">
                                <span className="font-semibold text-indigo-700">AI 匹配理由：</span>
                                {item.reason}
                              </p>
                            )}

                            {item.paper.abstract && (
                              <details className="mt-2 text-xs text-slate-500">
                                <summary className="cursor-pointer font-medium text-slate-600 hover:text-indigo-600">
                                  查看官方摘要
                                </summary>
                                <p className="mt-1.5 leading-relaxed text-slate-600">
                                  {item.paper.abstract}
                                </p>
                              </details>
                            )}

                            <div className="mt-2.5 flex items-center gap-3">
                              <button
                                onClick={() => setReaderPaper(item.paper)}
                                className="inline-flex items-center gap-1 text-xs font-semibold text-indigo-600 hover:underline"
                              >
                                <BookOpen className="h-3.5 w-3.5" />
                                在线阅读
                              </button>
                            </div>
                          </div>
                        </div>
                      </div>
                    )
                  })}
                </div>
              )}
            </div>
          )}
        </div>
      </div>

      {readerPaper && (
        <PdfReaderModal
          paper={readerPaper}
          onClose={() => setReaderPaper(null)}
          onUpdated={(updated) => setReaderPaper(updated)}
        />
      )}
    </div>
  )
}
