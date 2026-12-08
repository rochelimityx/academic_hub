import { useEffect, useState } from 'react'
import {
  Check,
  Cloud,
  Copy,
  ExternalLink,
  KeyRound,
  Link2Off,
  Loader2,
  RefreshCw,
  Save,
  Sparkles,
} from 'lucide-react'
import { api } from '../api/client'
import type { DriveStatus, LLMConfig } from '../types'

interface Props {
  driveStatus: DriveStatus | null
  llmConfig: LLMConfig | null
  onRefresh: () => Promise<void>
}

const LLM_PRESETS = [
  {
    label: 'DeepSeek',
    base_url: 'https://api.deepseek.com/v1',
    model: 'deepseek-chat',
  },
  {
    label: 'Gemini (OpenAI 兼容)',
    base_url: 'https://generativelanguage.googleapis.com/v1beta/openai',
    model: 'gemini-2.5-flash',
  },
  {
    label: 'OpenAI',
    base_url: 'https://api.openai.com/v1',
    model: 'gpt-4o-mini',
  },
  {
    label: '本地 Ollama',
    base_url: 'http://127.0.0.1:11434/v1',
    model: 'qwen2.5:7b',
  },
]

export function SettingsPage({ driveStatus, llmConfig, onRefresh }: Props) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [copiedUri, setCopiedUri] = useState(false)

  // LLM config state
  const [baseUrl, setBaseUrl] = useState(llmConfig?.base_url ?? '')
  const [model, setModel] = useState(llmConfig?.model ?? '')
  const [apiKey, setApiKey] = useState('')
  const [llmSaving, setLlmSaving] = useState(false)
  const [llmTesting, setLlmTesting] = useState(false)
  const [llmMsg, setLlmMsg] = useState<{ ok: boolean; text: string } | null>(null)

  useEffect(() => {
    if (llmConfig) {
      setBaseUrl((prev) => prev || llmConfig.base_url)
      setModel((prev) => prev || llmConfig.model)
    }
  }, [llmConfig])

  const handleConnect = async () => {
    setBusy(true)
    setError('')
    try {
      const { auth_url } = await api.getDriveAuthUrl()
      window.location.href = auth_url
    } catch (e) {
      setError(e instanceof Error ? e.message : '无法生成 Google 授权链接')
      setBusy(false)
    }
  }

  const handleDisconnect = async () => {
    setBusy(true)
    try {
      await api.disconnectDrive()
      await onRefresh()
    } finally {
      setBusy(false)
    }
  }

  const handleCopyRedirect = async () => {
    if (!driveStatus?.redirect_uri) return
    await navigator.clipboard.writeText(driveStatus.redirect_uri)
    setCopiedUri(true)
    setTimeout(() => setCopiedUri(false), 1600)
  }

  const handleSaveLlm = async () => {
    setLlmSaving(true)
    setLlmMsg(null)
    try {
      await api.updateLlmConfig({
        base_url: baseUrl.trim(),
        model: model.trim(),
        api_key: apiKey.trim() || undefined,
      })
      setApiKey('')
      await onRefresh()
      setLlmMsg({ ok: true, text: '大模型配置已安全保存至本地 secrets/llm_config.json。' })
    } catch (e) {
      setLlmMsg({ ok: false, text: e instanceof Error ? e.message : '保存失败' })
    } finally {
      setLlmSaving(false)
    }
  }

  const handleTestLlm = async () => {
    setLlmTesting(true)
    setLlmMsg(null)
    try {
      const res = await api.testLlmConnection()
      if (res.ok) {
        setLlmMsg({ ok: true, text: `连接成功（${res.model}），返回：${res.reply}` })
      } else {
        setLlmMsg({ ok: false, text: res.error || '测试失败' })
      }
    } catch (e) {
      setLlmMsg({ ok: false, text: e instanceof Error ? e.message : '测试失败' })
    } finally {
      setLlmTesting(false)
    }
  }

  return (
    <div className="space-y-6">
      {/* LLM Config Card */}
      <div className="rounded-2xl border border-slate-200/80 bg-white p-6 shadow-2xs">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3.5">
            <div
              className={`flex h-12 w-12 items-center justify-center rounded-2xl ${
                llmConfig?.configured
                  ? 'bg-indigo-50 text-indigo-600'
                  : 'bg-slate-100 text-slate-500'
              }`}
            >
              <Sparkles className="h-6 w-6" />
            </div>
            <div>
              <h2 className="text-lg font-semibold text-slate-900">大模型 API 配置（AI 主题筛选）</h2>
              <p className="text-sm text-slate-500">
                支持任意 OpenAI 兼容接口（Gemini、DeepSeek、OpenAI、本地 Ollama 等），密钥仅保存在本地 gitignore 目录。
              </p>
            </div>
          </div>
          <span
            className={`rounded-full px-3 py-1 text-xs font-semibold ${
              llmConfig?.configured
                ? 'bg-emerald-50 text-emerald-700'
                : 'bg-amber-50 text-amber-700'
            }`}
          >
            {llmConfig?.configured ? `已配置 · ${llmConfig.model}` : '未配置'}
          </span>
        </div>

        <div className="mt-4 flex flex-wrap items-center gap-2">
          <span className="text-xs text-slate-400">快捷填入预设：</span>
          {LLM_PRESETS.map((p) => (
            <button
              key={p.label}
              type="button"
              onClick={() => {
                setBaseUrl(p.base_url)
                setModel(p.model)
              }}
              className="rounded-lg bg-slate-100 px-2.5 py-1 text-xs font-medium text-slate-700 transition hover:bg-indigo-50 hover:text-indigo-700"
            >
              {p.label}
            </button>
          ))}
        </div>

        <div className="mt-4 grid grid-cols-1 gap-4 md:grid-cols-3">
          <div>
            <label className="mb-1.5 block text-xs font-semibold text-slate-600">API Base URL</label>
            <input
              value={baseUrl}
              onChange={(e) => setBaseUrl(e.target.value)}
              placeholder="https://api.deepseek.com/v1"
              className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-sm text-slate-800 focus:border-indigo-500 focus:bg-white focus:outline-none"
            />
          </div>

          <div>
            <label className="mb-1.5 block text-xs font-semibold text-slate-600">模型名称</label>
            <input
              value={model}
              onChange={(e) => setModel(e.target.value)}
              placeholder="deepseek-chat / gemini-2.5-flash"
              className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-sm text-slate-800 focus:border-indigo-500 focus:bg-white focus:outline-none"
            />
          </div>

          <div>
            <label className="mb-1.5 block text-xs font-semibold text-slate-600">
              API Key {llmConfig?.api_key_masked ? `(已存: ${llmConfig.api_key_masked})` : ''}
            </label>
            <input
              type="password"
              value={apiKey}
              onChange={(e) => setApiKey(e.target.value)}
              placeholder={llmConfig?.api_key_masked ? '留空保持当前 Key 不变' : 'sk-...'}
              className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-sm text-slate-800 focus:border-indigo-500 focus:bg-white focus:outline-none"
            />
          </div>
        </div>

        {llmMsg && (
          <div
            className={`mt-4 rounded-xl border px-4 py-3 text-sm ${
              llmMsg.ok
                ? 'border-emerald-200 bg-emerald-50 text-emerald-800'
                : 'border-rose-200 bg-rose-50 text-rose-700'
            }`}
          >
            {llmMsg.text}
          </div>
        )}

        <div className="mt-4 flex justify-end gap-2">
          <button
            onClick={handleTestLlm}
            disabled={llmTesting || !llmConfig?.configured}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 px-4 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-40"
          >
            {llmTesting ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Sparkles className="h-3.5 w-3.5" />}
            测试连通性
          </button>
          <button
            onClick={handleSaveLlm}
            disabled={llmSaving || !baseUrl.trim() || !model.trim()}
            className="inline-flex items-center gap-1.5 rounded-xl bg-slate-900 px-4 py-2 text-xs font-semibold text-white transition hover:bg-indigo-600 disabled:opacity-40"
          >
            <Save className="h-3.5 w-3.5" />
            {llmSaving ? '保存中...' : '保存大模型配置'}
          </button>
        </div>
      </div>

      {/* Google Drive Status Card */}
      <div className="rounded-2xl border border-slate-200/80 bg-white p-6 shadow-2xs">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3.5">
            <div
              className={`flex h-12 w-12 items-center justify-center rounded-2xl ${
                driveStatus?.connected
                  ? 'bg-emerald-50 text-emerald-600'
                  : 'bg-slate-100 text-slate-500'
              }`}
            >
              <Cloud className="h-6 w-6" />
            </div>
            <div>
              <h2 className="text-lg font-semibold text-slate-900">Google Drive 云盘存储</h2>
              <p className="text-sm text-slate-500">
                {driveStatus?.connected
                  ? `已连接账号：${driveStatus.account_email ?? '已授权'}`
                  : '尚未完成 Google Drive OAuth 授权'}
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <button
              onClick={onRefresh}
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
            >
              <RefreshCw className="h-3.5 w-3.5" />
              检测状态
            </button>
            {driveStatus?.connected ? (
              <button
                onClick={handleDisconnect}
                disabled={busy}
                className="inline-flex items-center gap-1.5 rounded-xl border border-rose-200 bg-rose-50 px-4 py-2 text-xs font-semibold text-rose-700 hover:bg-rose-100"
              >
                <Link2Off className="h-3.5 w-3.5" />
                断开连接
              </button>
            ) : (
              <button
                onClick={handleConnect}
                disabled={busy || !driveStatus?.credentials_present}
                className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-white transition hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-40"
              >
                <ExternalLink className="h-3.5 w-3.5" />
                连接 Google Drive
              </button>
            )}
          </div>
        </div>

        <div className="mt-5 grid grid-cols-1 gap-3 rounded-xl bg-slate-50 p-4 text-xs text-slate-600 md:grid-cols-2">
          <div>
            <span className="font-semibold text-slate-800">云盘归档根目录：</span>
            <code className="rounded bg-white px-1.5 py-0.5 text-indigo-700">
              /{driveStatus?.root_folder ?? 'AcademicHub'}/Papers/{'{Venue}'}/{'{Year}'}/
            </code>
          </div>
          <div>
            <span className="font-semibold text-slate-800">凭据文件检测：</span>
            {driveStatus?.credentials_present ? (
              <span className="font-semibold text-emerald-700">已检测到 credentials.json</span>
            ) : (
              <span className="font-semibold text-amber-700">未找到 credentials.json</span>
            )}
          </div>
          <div className="md:col-span-2">
            <span className="font-semibold text-slate-800">本地凭据存放路径：</span>
            <code className="break-all rounded bg-white px-1.5 py-0.5 text-slate-700">
              {driveStatus?.credentials_path ?? 'D:\\academic_app\\secrets\\credentials.json'}
            </code>
          </div>
        </div>

        {(error || driveStatus?.error) && (
          <div className="mt-4 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
            {error || driveStatus?.error}
          </div>
        )}
      </div>

      {/* Setup guide */}
      <div className="rounded-2xl border border-slate-200/80 bg-white p-6 shadow-2xs">
        <div className="flex items-center gap-2 text-base font-semibold text-slate-900">
          <KeyRound className="h-4 w-4 text-indigo-600" />
          Google Drive 一次性配置步骤（个人账号免费可用）
        </div>

        <ol className="mt-4 list-decimal space-y-3 pl-5 text-sm leading-relaxed text-slate-600">
          <li>
            打开{' '}
            <a
              href="https://console.cloud.google.com/apis/library/drive.googleapis.com"
              target="_blank"
              rel="noreferrer"
              className="font-medium text-indigo-600 hover:underline"
            >
              Google Cloud Console
            </a>{' '}
            ，新建项目并启用 <strong>Google Drive API</strong>。
          </li>
          <li>
            在左侧进入 <strong>OAuth 同意屏幕</strong>，选择“外部”，在测试用户中添加你的 Google 邮箱。
          </li>
          <li>
            在 <strong>凭据 → 创建凭据 → OAuth 2.0 客户端 ID</strong> 中选择 <strong>Web 应用</strong>，并添加以下已授权重定向 URI：
            <div className="mt-2 flex items-center gap-2">
              <code className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs text-slate-800">
                {driveStatus?.redirect_uri ?? 'http://127.0.0.1:8000/api/drive/callback'}
              </code>
              <button
                onClick={handleCopyRedirect}
                className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
              >
                {copiedUri ? <Check className="h-3.5 w-3.5 text-emerald-600" /> : <Copy className="h-3.5 w-3.5" />}
                {copiedUri ? '已复制' : '复制'}
              </button>
            </div>
          </li>
          <li>
            下载 JSON 凭据文件，重命名为 <code>credentials.json</code> 并放入{' '}
            <code>D:\academic_app\secrets\credentials.json</code>，随后点击上方“检测状态”并点击“连接 Google Drive”。
          </li>
        </ol>
      </div>
    </div>
  )
}
