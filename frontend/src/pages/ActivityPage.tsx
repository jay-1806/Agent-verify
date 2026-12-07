import { X } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, type ActivityRow, type RunResult } from '../api'
import { ResultView } from '../components/ResultView'
import { DOMAINS, domainLabel, SOURCE_LABEL } from '../domains'
import { Empty, LoadError, OutcomePill, PageHeader, Panel, Skeleton, ms, when } from '../ui'

const select = 'rounded-lg border border-line-strong bg-surface px-3 py-2 text-sm'

export default function ActivityPage() {
  const [rows, setRows] = useState<ActivityRow[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [outcome, setOutcome] = useState('')
  const [team, setTeam] = useState('')
  const [source, setSource] = useState('')
  const [open, setOpen] = useState<RunResult | null>(null)
  const [reload, setReload] = useState(0)

  useEffect(() => {
    const p: Record<string, string> = {}
    if (outcome) p.outcome = outcome
    if (team) p.team = team
    if (source) p.source = source
    api.activity(p).then((data) => { setError(null); setRows(data) }).catch((e) => setError((e as Error).message || 'Internal Server Error'))
  }, [outcome, team, source, reload])

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && setOpen(null)
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [])

  return (
    <>
      <PageHeader title="Activity" intro="Every action an agent asked to take, newest first. Select one to see exactly why Agent Verify decided what it did." />
      <div className="mb-4 flex flex-wrap gap-3">
        <select aria-label="Decision" className={select} value={outcome} onChange={(e) => setOutcome(e.target.value)}>
          <option value="">All decisions</option>
          <option value="APPROVE">Approved</option><option value="ESCALATE">Needs a person</option>
          <option value="BLOCK">Blocked</option><option value="BLOCK_AND_REPORT">Blocked and reported</option>
        </select>
        <select aria-label="Area" className={select} value={team} onChange={(e) => setTeam(e.target.value)}>
          <option value="">All areas</option>
          {DOMAINS.map((d) => <option key={d.id} value={d.id}>{d.label}</option>)}
        </select>
        <select aria-label="Source" className={select} value={source} onChange={(e) => setSource(e.target.value)}>
          <option value="">All sources</option>
          {Object.entries(SOURCE_LABEL).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
        </select>
      </div>

      {error ? <LoadError message={error} onRetry={() => setReload((n) => n + 1)} /> : !rows ? <Skeleton className="h-64" /> : rows.length === 0 ? (
        <Empty title="No activity matches" action={<Link to="/sandbox" className="font-semibold text-brand underline">Try the sandbox</Link>}>
          Checked actions appear here as soon as an agent or the sandbox asks Agent Verify.
        </Empty>
      ) : (
        <Panel className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-line text-muted">
              <tr><th className="px-5 py-3 font-medium">When</th><th className="font-medium">Action</th><th className="font-medium">Area</th><th className="font-medium">Source</th><th className="font-medium">Decision</th><th className="px-5 text-right font-medium">Time</th></tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.id} className="cursor-pointer border-b border-line last:border-0 hover:bg-canvas/70" onClick={() => api.activityDetail(r.id).then(setOpen)} tabIndex={0}
                    onKeyDown={(e) => e.key === 'Enter' && api.activityDetail(r.id).then(setOpen)}>
                  <td className="whitespace-nowrap px-5 py-3 text-muted">{when(r.ts)}</td>
                  <td className="max-w-md py-3 font-medium">{r.title}</td>
                  <td>{domainLabel(r.team)}</td>
                  <td>{SOURCE_LABEL[r.source] ?? r.source}</td>
                  <td><OutcomePill outcome={r.outcome} /></td>
                  <td className="px-5 text-right text-muted">{ms(r.latency_ms)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Panel>
      )}

      {open && (
        <div className="fixed inset-0 z-30 flex justify-end bg-ink/30" onClick={() => setOpen(null)}>
          <aside className="h-full w-full max-w-2xl overflow-y-auto bg-canvas p-6 shadow-2xl" onClick={(e) => e.stopPropagation()} role="dialog" aria-label="Decision details">
            <div className="mb-4 flex items-start justify-between gap-4">
              <div>
                <h2 className="text-xl font-bold">{open.proposals[open.proposals.length - 1].task}</h2>
                <p className="text-sm text-muted">Run {open.run_id}</p>
              </div>
              <button onClick={() => setOpen(null)} aria-label="Close" className="rounded-lg p-2 hover:bg-line/60"><X size={18} /></button>
            </div>
            <ResultView on={open} off={null} kind="unknown" />
          </aside>
        </div>
      )}
    </>
  )
}
