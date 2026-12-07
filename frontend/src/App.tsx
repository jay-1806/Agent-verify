import { NavLink, Route, Routes } from 'react-router-dom'
import { api } from './api'
import AuditPage from './pages/AuditPage'
import IncidentsPage from './pages/IncidentsPage'
import ComparePage from './pages/ComparePage'
import MemoryPage from './pages/MemoryPage'
import ResultsPage from './pages/ResultsPage'
import ReviewPage from './pages/ReviewPage'
import RunnerPage from './pages/RunnerPage'

const NAV = [
  { to: '/', label: 'Run a case' },
  { to: '/compare', label: 'OFF vs ON' },
  { to: '/review', label: 'Review queue' },
  { to: '/incidents', label: 'Security incidents' },
  { to: '/memory', label: 'Memory' },
  { to: '/results', label: 'Eval results' },
  { to: '/audit', label: 'Audit log' },
]

export default function App() {
  return (
    <div className="flex min-h-screen">
      <aside className="w-56 shrink-0 bg-slate-900 p-5 text-slate-200">
        <div className="mb-8">
          <p className="text-lg font-bold text-white">Agent Verify</p>
          <p className="text-xs text-slate-400">Acme Corp</p>
        </div>
        <nav className="space-y-1">
          {NAV.map((n) => (
            <NavLink
              key={n.to}
              to={n.to}
              end={n.to === '/'}
              className={({ isActive }) => `block rounded-lg px-3 py-2 text-sm ${isActive ? 'bg-indigo-600 text-white' : 'hover:bg-slate-800'}`}
            >
              {n.label}
            </NavLink>
          ))}
        </nav>
        <button
          onClick={() => confirm('Clear memory and incidents for a fresh demo? The audit log is kept.') && api.reset().then(() => location.reload())}
          className="mt-10 w-full rounded-lg border border-slate-600 px-3 py-2 text-xs text-slate-300 hover:bg-slate-800"
        >
          Reset demo
        </button>
      </aside>
      <main className="min-w-0 flex-1 p-8">
        <Routes>
          <Route path="/" element={<RunnerPage />} />
          <Route path="/compare" element={<ComparePage />} />
          <Route path="/review" element={<ReviewPage />} />
          <Route path="/results" element={<ResultsPage />} />
          <Route path="/incidents" element={<IncidentsPage />} />
          <Route path="/memory" element={<MemoryPage />} />
          <Route path="/audit" element={<AuditPage />} />
        </Routes>
      </main>
    </div>
  )
}
