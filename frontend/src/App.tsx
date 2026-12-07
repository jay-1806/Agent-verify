import { ShieldCheck } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Navigate, NavLink, Route, Routes, useLocation } from 'react-router-dom'
import { api } from './api'
import ActivityPage from './pages/ActivityPage'
import ApprovalsPage from './pages/ApprovalsPage'
import AuditPage from './pages/AuditPage'
import ConnectPage from './pages/ConnectPage'
import IncidentsPage from './pages/IncidentsPage'
import OverviewPage from './pages/OverviewPage'
import PoliciesPage from './pages/PoliciesPage'
import SandboxPage from './pages/SandboxPage'
import { cx, ToastProvider } from './ui'

function Shell() {
  const location = useLocation()
  const [pending, setPending] = useState(0)
  const [incidents, setIncidents] = useState(0)

  useEffect(() => {
    api.reviews().then((r) => setPending(r.filter((x) => x.status === 'pending').length)).catch(() => undefined)
    api.incidents().then((i) => setIncidents(i.length)).catch(() => undefined)
  }, [location.pathname])

  const nav: { to: string; label: string; badge?: number; end?: boolean }[] = [
    { to: '/', label: 'Overview', end: true },
    { to: '/activity', label: 'Activity' },
    { to: '/approvals', label: 'Approvals', badge: pending },
    { to: '/incidents', label: 'Incidents', badge: incidents },
    { to: '/policies', label: 'Policies' },
    { to: '/sandbox', label: 'Sandbox' },
    { to: '/connect', label: 'Connect' },
    { to: '/audit', label: 'Audit log' },
  ]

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
        </div>
      </header>
      <main className="mx-auto max-w-[1320px] px-5 py-6">
        <Routes>
          <Route path="/" element={<OverviewPage />} />
          <Route path="/activity" element={<ActivityPage />} />
          <Route path="/approvals" element={<ApprovalsPage />} />
          <Route path="/incidents" element={<IncidentsPage />} />
          <Route path="/policies" element={<PoliciesPage />} />
          <Route path="/sandbox/*" element={<SandboxPage />} />
          <Route path="/connect" element={<ConnectPage />} />
          <Route path="/audit" element={<AuditPage />} />
          <Route path="/review" element={<Navigate to="/approvals" replace />} />
          <Route path="/memory" element={<Navigate to="/policies?tab=memory" replace />} />
          <Route path="/results" element={<Navigate to="/sandbox/evaluation" replace />} />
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
