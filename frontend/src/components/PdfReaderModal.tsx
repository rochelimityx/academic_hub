import { useState } from 'react'
import { Check, Copy, ExternalLink, FileText, Save, X } from 'lucide-react'
import { api } from '../api/client'
import type { Paper, ReadStatus } from '../types'

interface Props {
  paper: Paper
  onClose: () => void
  onUpdated: (paper: Paper) => void
}

export function PdfReaderModal({ paper, onClose, onUpdated }: Props) {
  const [notes, setNotes] = useState(paper.notes || '')
  const [readStatus, setReadStatus] = useState<ReadStatus>(paper.read_status)
  const [saving, setSaving] = useState(false)
  const [savedTip, setSavedTip] = useState(false)
  const [copiedBib, setCopiedBib] = useState(false)

  const pdfSrc = api.getPaperPdfUrl(paper.id)

  const handleSaveNotes = async () => {
    setSaving(true)
    try {
      const updated = await api.updatePaper(paper.id, { notes, read_status: readStatus })
      onUpdated(updated)
      setSavedTip(true)
      setTimeout(() => setSavedTip(false), 1800)
    } finally {
      setSaving(false)
    }
  }

  const handleCopyBib = async () => {
    if (!paper.bibtex) return
    await navigator.clipboard.writeText(paper.bibtex)
    setCopiedBib(true)
    setTimeout(() => setCopiedBib(false), 1800)
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/60 p-4 backdrop-blur-xs">
      <div className="flex h-[92vh] w-full max-w-7xl flex-col overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-2xl">
        {/* Top bar */}
        <div className="flex items-center justify-between gap-4 border-b border-slate-200 px-5 py-3.5">
          <div className="min-w-0">
            <div className="flex items-center gap-2">
              <span className="inline-flex items-center rounded-md bg-indigo-50 px-2 py-0.5 text-xs font-semibold text-indigo-700">
                {paper.venue} {paper.year}
              </span>
              <span className="text-xs text-slate-500">
                {paper.sync_status === 'synced' ? '来源：Google Drive 归档' : '来源：CVF 官方终稿代理'}
              </span>
            </div>
            <h2 className="mt-1 truncate text-base font-semibold text-slate-900">{paper.title}</h2>
          </div>

          <div className="flex shrink-0 items-center gap-2">
            {paper.bibtex && (
              <button
                onClick={handleCopyBib}
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700 transition hover:bg-slate-50"
              >
                {copiedBib ? <Check className="h-3.5 w-3.5 text-emerald-600" /> : <Copy className="h-3.5 w-3.5" />}
                {copiedBib ? '已复制 BibTeX' : '复制 BibTeX'}
              </button>
            )}
            {paper.drive_web_view_link && (
              <a
                href={paper.drive_web_view_link}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700 transition hover:bg-slate-50"
              >
                <ExternalLink className="h-3.5 w-3.5" />
                Google Drive
              </a>
            )}
            <button
              onClick={onClose}
              className="rounded-lg p-1.5 text-slate-500 transition hover:bg-slate-100 hover:text-slate-900"
              aria-label="Close"
            >
              <X className="h-5 w-5" />
            </button>
          </div>
        </div>

        {/* Body: PDF viewer + Side Notes */}
        <div className="grid min-h-0 flex-1 grid-cols-1 lg:grid-cols-12">
          <div className="min-h-0 bg-slate-100 lg:col-span-8">
            <iframe
              src={pdfSrc}
              title={paper.title}
              className="h-full w-full border-0"
            />
          </div>

          <div className="flex min-h-0 flex-col border-t border-slate-200 bg-slate-50/60 p-4 lg:col-span-4 lg:border-t-0 lg:border-l">
            <div className="mb-3 flex items-center justify-between">
              <div className="flex items-center gap-1.5 text-sm font-semibold text-slate-800">
                <FileText className="h-4 w-4 text-indigo-600" />
                阅读状态与笔记
              </div>
              <select
                value={readStatus}
                onChange={(e) => setReadStatus(e.target.value as ReadStatus)}
                className="rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 focus:border-indigo-500 focus:outline-none"
              >
                <option value="unread">未读</option>
                <option value="reading">在读</option>
                <option value="done">已精读</option>
              </select>
            </div>

            <p className="mb-2 text-xs text-slate-500">
              作者：{paper.authors.length ? paper.authors.join(', ') : '未知'}
            </p>

            {paper.abstract && (
              <details open className="mb-3 rounded-xl border border-slate-200 bg-white p-3">
                <summary className="cursor-pointer text-xs font-semibold text-slate-700 hover:text-indigo-600">
                  官方摘要（Abstract）
                </summary>
                <p className="mt-2 max-h-40 overflow-y-auto text-xs leading-relaxed text-slate-600">
                  {paper.abstract}
                </p>
              </details>
            )}

            <textarea
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="在这里记录核心方法、实验结论、复现要点（支持 Markdown，后续可一键同步至 Obsidian）..."
              className="min-h-[200px] flex-1 resize-none rounded-xl border border-slate-200 bg-white p-3 text-sm leading-relaxed text-slate-800 placeholder:text-slate-400 focus:border-indigo-500 focus:outline-none"
            />

            <div className="mt-3 flex items-center justify-between">
              <span className="text-xs text-emerald-600">
                {savedTip ? '已保存到本地数据库' : ''}
              </span>
              <button
                onClick={handleSaveNotes}
                disabled={saving}
                className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3.5 py-2 text-xs font-semibold text-white transition hover:bg-indigo-600 disabled:opacity-50"
              >
                <Save className="h-3.5 w-3.5" />
                {saving ? '保存中...' : '保存笔记'}
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
