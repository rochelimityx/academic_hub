import { useEffect, useState } from 'react'
import { BookMarked, Cloud, CloudDownload, GraduationCap, Settings } from 'lucide-react'
import { api } from './api/client'
import type { DriveStatus, VenueInfo } from './types'
import { LibraryPage } from './pages/LibraryPage'
import { JobsPage } from './pages/JobsPage'
import { SettingsPage } from './pages/SettingsPage'

type TabKey = 'library' | 'jobs' | 'settings'

export default function App() {
  const [tab, setTab] = useState<TabKey>(() => {
    const params = new URLSearchParams(window.location.search)
    const t = params.get('tab')
    if (t === 'jobs' || t === 'settings') return t
    return 'library'
  })

  const [venues, setVenues] = useState<VenueInfo[]>([])
  const [driveStatus, setDriveStatus] = useState<DriveStatus | null>(null)

  const refreshMeta = async () => {
    try {
      const [v, d] = await Promise.all([api.getVenues(), api.getDriveStatus()])
      setVenues(v)
      setDriveStatus(d)
    } catch {
      // backend may still be starting
    }
  }

  useEffect(() => {
    refreshMeta()
  }, [])

  const navItems: { key: TabKey; label: string; icon: typeof BookMarked; desc: string }[] = [
    { key: 'library', label: '论文库', icon: BookMarked, desc: '检索、筛选与在线阅读' },
    { key: 'jobs', label: '采集任务', icon: CloudDownload, desc: '批量抓取顶会终稿' },
    { key: 'settings', label: '云盘与设置', icon: Settings, desc: 'Google Drive 授权配置' },
  ]

  return (
    <div className="flex min-h-screen bg-slate-50 text-slate-900">
      {/* Sidebar */}
      <aside className="hidden w-64 shrink-0 flex-col border-r border-slate-200/80 bg-white lg:flex">
        <div className="flex items-center gap-3 border-b border-slate-100 px-6 py-5">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-slate-900 text-white shadow-xs">
            <GraduationCap className="h-5 w-5" />
          </div>
          <div>
            <div className="text-base font-bold tracking-tight text-slate-900">AcademicHub</div>
            <div className="text-xs text-slate-400">顶会论文归档工作台</div>
          </div>
        </div>

        <nav className="flex-1 space-y-1.5 p-4">
          {navItems.map((item) => {
            const Icon = item.icon
            const active = tab === item.key
            return (
              <button
                key={item.key}
                onClick={() => setTab(item.key)}
                className={`flex w-full items-center gap-3 rounded-xl px-3.5 py-2.5 text-left transition ${
                  active
                    ? 'bg-indigo-50 text-indigo-700'
                    : 'text-slate-600 hover:bg-slate-50 hover:text-slate-900'
                }`}
              >
                <Icon className={`h-4 w-4 ${active ? 'text-indigo-600' : 'text-slate-400'}`} />
                <div>
                  <div className="text-sm font-semibold">{item.label}</div>
                  <div className="text-xs text-slate-400">{item.desc}</div>
                </div>
              </button>
            )
          })}
        </nav>

        <div className="border-t border-slate-100 p-4">
          <button
            onClick={() => setTab('settings')}
            className="flex w-full items-center justify-between rounded-xl border border-slate-200/80 bg-slate-50/70 px-3.5 py-2.5 text-xs transition hover:bg-slate-100"
          >
            <span className="flex items-center gap-2 font-medium text-slate-700">
              <Cloud
                className={`h-4 w-4 ${driveStatus?.connected ? 'text-emerald-600' : 'text-slate-400'}`}
              />
              Google Drive
            </span>
            <span
              className={`rounded-full px-2 py-0.5 text-[11px] font-semibold ${
                driveStatus?.connected
                  ? 'bg-emerald-100 text-emerald-700'
                  : 'bg-amber-100 text-amber-700'
              }`}
            >
              {driveStatus?.connected ? '已连接' : '未连接'}
            </span>
          </button>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex min-w-0 flex-1 flex-col">
        {/* Top bar (mobile nav + page title) */}
        <header className="sticky top-0 z-20 flex items-center justify-between border-b border-slate-200/80 bg-white/90 px-6 py-4 backdrop-blur-md">
          <div>
            <h1 className="text-lg font-bold tracking-tight text-slate-900">
              {tab === 'library' && '学术论文库'}
              {tab === 'jobs' && '顶会终稿采集与同步'}
              {tab === 'settings' && 'Google Drive 存储配置'}
            </h1>
          </div>

          <div className="flex items-center gap-2 lg:hidden">
            {navItems.map((item) => (
              <button
                key={item.key}
                onClick={() => setTab(item.key)}
                className={`rounded-lg px-3 py-1.5 text-xs font-semibold ${
                  tab === item.key
                    ? 'bg-indigo-600 text-white'
                    : 'bg-slate-100 text-slate-600'
                }`}
              >
                {item.label}
              </button>
            ))}
          </div>
        </header>

        <main className="mx-auto w-full max-w-6xl flex-1 p-6">
          {tab === 'library' && (
            <LibraryPage venues={venues} onGoToJobs={() => setTab('jobs')} />
          )}
          {tab === 'jobs' && (
            <JobsPage
              venues={venues}
              driveStatus={driveStatus}
              onGoToSettings={() => setTab('settings')}
            />
          )}
          {tab === 'settings' && (
            <SettingsPage driveStatus={driveStatus} onRefresh={refreshMeta} />
          )}
        </main>
      </div>
    </div>
  )
}
