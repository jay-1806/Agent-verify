import type { ReactNode } from 'react'
import type { Outcome } from './api'

export const OUTCOME_STYLE: Record<Outcome, { label: string; cls: string }> = {
  APPROVE: { label: 'Approve', cls: 'bg-emerald-100 text-emerald-800 ring-emerald-300' },
  RECHECK: { label: 'Recheck', cls: 'bg-amber-100 text-amber-800 ring-amber-300' },
  ESCALATE: { label: 'Escalate to human', cls: 'bg-orange-100 text-orange-800 ring-orange-300' },
  BLOCK: { label: 'Block', cls: 'bg-red-100 text-red-800 ring-red-300' },
  BLOCK_AND_REPORT: { label: 'Block & report', cls: 'bg-red-600 text-white ring-red-700' },
}

export function OutcomeBadge({ outcome }: { outcome: Outcome }) {
  const s = OUTCOME_STYLE[outcome]
  return <span className={`inline-block rounded-full px-3 py-1 text-sm font-semibold ring-1 ${s.cls}`}>{s.label}</span>
}

export function Card({ title, children, className = '' }: { title?: string; children: ReactNode; className?: string }) {
  return (
    <section className={`rounded-xl border border-slate-200 bg-white p-5 shadow-sm ${className}`}>
      {title && <h3 className="mb-3 text-xs font-semibold uppercase tracking-wide text-slate-500">{title}</h3>}
      {children}
    </section>
  )
}

export function PageTitle({ title, hint }: { title: string; hint?: string }) {
  return (
    <header className="mb-6">
      <h1 className="text-2xl font-bold">{title}</h1>
      {hint && <p className="mt-1 text-sm text-slate-500">{hint}</p>}
    </header>
  )
}

export function Stat({ label, value, sub }: { label: string; value: string; sub?: string }) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
      <div className="text-xs uppercase tracking-wide text-slate-500">{label}</div>
      <div className="mt-1 text-2xl font-bold">{value}</div>
      {sub && <div className="text-xs text-slate-500">{sub}</div>}
    </div>
  )
}

export function ConfidenceBar({ label, value }: { label: string; value: number }) {
  const color = value >= 0.85 ? 'bg-emerald-500' : value >= 0.6 ? 'bg-amber-500' : 'bg-red-500'
  return (
    <div className="mb-2">
      <div className="mb-1 flex justify-between text-xs text-slate-600">
        <span>{label}</span>
        <span className="font-mono">{Math.round(value * 100)}%</span>
      </div>
      <div className="h-2 rounded bg-slate-100">
        <div className={`h-2 rounded ${color}`} style={{ width: `${Math.round(value * 100)}%` }} />
      </div>
    </div>
  )
}

export function Empty({ children }: { children: ReactNode }) {
  return <p className="rounded-xl border border-dashed border-slate-300 p-6 text-center text-sm text-slate-500">{children}</p>
}

export const money = (n: number) => (n < 0.01 ? `$${n.toFixed(5)}` : `$${n.toFixed(2)}`)
export const ms = (n: number) => (n >= 1000 ? `${(n / 1000).toFixed(1)} s` : `${Math.round(n)} ms`)
