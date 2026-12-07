import { ChevronDown } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, type Incident, type WatchEntry } from '../api'
import { cx, Empty, PageHeader, Panel, Pill, Skeleton, when } from '../ui'

function IncidentCard({ i }: { i: Incident }) {
  const [open, setOpen] = useState(false)
  return (
    <Panel className="p-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="text-lg font-bold">Incident #{i.id}: {i.attack_type.replace('_', ' ')}</h2>
          <p className="text-sm text-muted">{when(i.ts)}, found by {i.detected_by}</p>
        </div>
        <div className="flex gap-2">
          <Pill tone="bad">{i.severity}</Pill>
          <Pill tone={i.fault === 'source' ? 'report' : 'warn'}>{i.fault === 'source' ? 'Source at fault' : 'Our agent at fault'}</Pill>
        </div>
      </div>
      <dl className="mt-4 grid gap-x-6 gap-y-3 text-sm md:grid-cols-[120px_1fr]">
        <dt className="text-muted">Source</dt>
        <dd>{i.source_org ?? 'Unknown'}{i.document_id && <span className="text-muted"> ({i.document_id})</span>}</dd>
        <dt className="text-muted">It tried to</dt>
        <dd>{i.attempted_action ?? 'Nothing specific'}</dd>
        <dt className="text-muted">Hidden text</dt>
        <dd className="font-mono text-xs leading-relaxed">{i.excerpt ?? 'None'}</dd>
        <dt className="text-muted">Why we blame them</dt>
        <dd>{i.fault_reason}</dd>
        {i.related_incident_id && (
          <>
            <dt className="text-muted">Seen before</dt>
            <dd className="font-medium text-brand">Same attack as incident #{i.related_incident_id}</dd>
          </>
        )}
      </dl>
      <div className="mt-4 flex items-center gap-4 text-sm font-semibold">
        <button onClick={() => setOpen(!open)} className="flex items-center gap-1 text-brand hover:underline">
          Security team email <ChevronDown size={14} className={cx('transition-transform', open && 'rotate-180')} aria-hidden />
        </button>
        <a href={`/api/incidents/${i.id}/export`} target="_blank" rel="noreferrer" className="text-brand hover:underline">Export as JSON</a>
      </div>
      {open && <pre className="mt-3 overflow-x-auto whitespace-pre-wrap rounded-lg bg-ink p-4 font-mono text-xs text-white">{i.report_email}</pre>}
    </Panel>
  )
}

export default function IncidentsPage() {
  const [incidents, setIncidents] = useState<Incident[] | null>(null)
  const [watch, setWatch] = useState<WatchEntry[]>([])
  useEffect(() => {
    api.incidents().then(setIncidents)
    api.watchlist().then(setWatch)
  }, [])

  if (!incidents) return <Skeleton className="h-64" />
  return (
    <>
      <PageHeader title="Security incidents" intro="Opened when Agent Verify blocks an attack. Sources found at fault go on the watchlist and get stricter checks." />
      <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_320px]">
        <div className="space-y-4">
          {incidents.length === 0 && (
            <Empty title="No incidents yet" action={<Link to="/sandbox" className="font-semibold text-brand underline">Try the hidden text scenario in the sandbox</Link>}>
              Incidents appear when a document hides instructions for the agent.
            </Empty>
          )}
          {incidents.map((i) => <IncidentCard key={i.id} i={i} />)}
        </div>
        <Panel className="p-5 lg:sticky lg:top-20">
          <h2 className="text-lg font-bold">Watchlist</h2>
          <p className="text-sm text-muted">Flagged sources get stricter checks, and a person reviews anything they make the agent send out.</p>
          {watch.length === 0 && <p className="mt-4 text-sm text-muted">No sources flagged.</p>}
          <ul className="mt-4 space-y-4">
            {watch.map((w) => (
              <li key={w.org}>
                <div className="flex items-center justify-between">
                  <span className="font-semibold">{w.org}</span>
                  {w.flagged ? <Pill tone="bad">Flagged</Pill> : <Pill>Watching</Pill>}
                </div>
                <div className="mt-2 h-1.5 rounded-full bg-line"><div className="h-1.5 rounded-full bg-bad" style={{ width: `${w.risk_score}%` }} /></div>
                <p className="mt-1 text-xs text-muted">Risk {w.risk_score} of 100, {w.incident_count} incident{w.incident_count === 1 ? '' : 's'}</p>
              </li>
            ))}
          </ul>
        </Panel>
      </div>
    </>
  )
}
