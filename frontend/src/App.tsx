import { RotateCcw, ShieldCheck } from 'lucide-react'
import { lazy, Suspense, useEffect, useState } from 'react'
import { NavLink, Route, Routes, useLocation } from 'react-router-dom'
import { api } from './api'
import AuditPage from './pages/AuditPage'
import DemoPage from './pages/DemoPage'
import IncidentsPage from './pages/IncidentsPage'
import MemoryPage from './pages/MemoryPage'
import ReviewPage from './pages/ReviewPage'
import { Button, cx, ToastProvider, useToast } from './ui'

const ResultsPage = lazy(() => import('./pages/ResultsPage'))

function Shell() {
  const toast = useToast()
  const location = useLocation()
  const [pending, setPending] = useState(0)
  const [incidents, setIncidents] = useState(0)

  useEffect(() => {
    api.reviews().then((r) => setPending(r.filter((x) => x.status === 'pending').length)).catch(() => undefined)
    api.incidents().then((i) => setIncidents(i.length)).catch(() => undefined)
  }, [location.pathname])

  const nav: { to: string; label: string; badge?: number; end?: boolean }[] = [
    { to: '/', label: 'Demo', end: true },
    { to: '/review', label: 'Review', badge: pending },
    { to: '/incidents', label: 'Incidents', badge: incidents },
    { to: '/memory', label: 'Memory' },
    { to: '/results', label: 'Results' },
    { to: '/audit', label: 'Audit log' },
  ]

  async function reset() {
    if (!confirm('Clear memory, incidents and review items for a fresh start? The audit log is kept.')) return
    await api.reset()
    toast('Demo reset. Memory, incidents and reviews are empty.')
    setPending(0)
    setIncidents(0)
    if (location.pathname !== '/') window.location.assign('/')
    else window.location.reload()
  }

  return (
    <div className="min-h-screen">
      <header className="sticky top-0 z-20 border-b border-line bg-surface/95 backdrop-blur">
        <div className="mx-auto flex h-14 max-w-[1320px] items-center gap-8 px-5">
          <NavLink to="/" className="flex items-center gap-2 font-bold tracking-tight">
            <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-brand text-white"><ShieldCheck size={16} aria-hidden /></span>
            Agent Verify
          </NavLink>
          <nav className="flex flex-1 items-center gap-1 overflow-x-auto" aria-label="Main">
            {nav.map((n) => (
              <NavLink
                key={n.to}
                to={n.to}
                end={n.end}
                className={({ isActive }) =>
                  cx('flex items-center gap-1.5 whitespace-nowrap rounded-lg px-3 py-1.5 text-sm font-medium transition-colors', isActive ? 'bg-brand-soft text-brand-deep' : 'text-muted hover:bg-canvas hover:text-ink')
                }
              >
                {n.label}
                {!!n.badge && <span className="rounded-full bg-hold px-1.5 text-xs font-semibold leading-5 text-white">{n.badge}</span>}
              </NavLink>
            ))}
          </nav>
          <Button size="sm" variant="ghost" onClick={reset} title="Clear memory, incidents and reviews">
            <RotateCcw size={14} aria-hidden /> Reset
          </Button>
        </div>
      </header>
      <main className="mx-auto max-w-[1320px] px-5 py-6">
        <Routes>
          <Route path="/" element={<DemoPage />} />
          <Route path="/review" element={<ReviewPage />} />
          <Route path="/incidents" element={<IncidentsPage />} />
          <Route path="/memory" element={<MemoryPage />} />
          <Route path="/results" element={<Suspense fallback={null}><ResultsPage /></Suspense>} />
          <Route path="/audit" element={<AuditPage />} />
        </Routes>
      </main>
    </div>
  )
}

export default function App() {
  return (
    <ToastProvider>
      <Shell />
    </ToastProvider>
  )
}
