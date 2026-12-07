import { Trash2 } from 'lucide-react'
import { NavLink, Route, Routes } from 'react-router-dom'
import { api } from '../api'
import { cx, PageHeader, useToast } from '../ui'
import Custom from './sandbox/Custom'
import Scenarios from './sandbox/Scenarios'
import { lazy, Suspense } from 'react'

const Evaluation = lazy(() => import('./sandbox/Evaluation'))

const TABS = [
  { to: '/sandbox', label: 'Scenarios', end: true },
  { to: '/sandbox/custom', label: 'Custom action', end: false },
  { to: '/sandbox/evaluation', label: 'Evaluation', end: false },
]

export default function SandboxPage() {
  const toast = useToast()
  async function reset() {
    if (!confirm('Clear saved cases, incidents, approvals and activity? The audit log is kept.')) return
    await api.reset()
    toast('Workspace data cleared.')
    window.location.assign('/sandbox')
  }
  return (
    <>
      <PageHeader
        title="Sandbox"
        intro="Try actions safely before connecting a real agent. Nothing here touches real systems."
        aside={<button onClick={reset} className="flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-sm font-medium text-muted hover:bg-canvas hover:text-bad"><Trash2 size={14} aria-hidden /> Clear workspace data</button>}
      />
      <nav className="mb-6 flex gap-1 border-b border-line" aria-label="Sandbox sections">
        {TABS.map((t) => (
          <NavLink key={t.to} to={t.to} end={t.end} className={({ isActive }) => cx('-mb-px border-b-2 px-4 py-2.5 text-sm font-semibold', isActive ? 'border-brand text-brand-deep' : 'border-transparent text-muted hover:text-ink')}>
            {t.label}
          </NavLink>
        ))}
      </nav>
      <Routes>
        <Route index element={<Scenarios />} />
        <Route path="custom" element={<Custom />} />
        <Route path="evaluation" element={<Suspense fallback={null}><Evaluation /></Suspense>} />
      </Routes>
    </>
  )
}
