import { useEffect, useState } from 'react'
import { api, type Incident, type WatchEntry } from '../api'
import { Card, Empty, PageTitle } from '../ui'

export default function IncidentsPage() {
  const [incidents, setIncidents] = useState<Incident[]>([])
  const [watch, setWatch] = useState<WatchEntry[]>([])
  const [open, setOpen] = useState<number | null>(null)

  const load = () => {
    api.incidents().then(setIncidents)
    api.watchlist().then(setWatch)
  }
  useEffect(load, [])

  return (
    <>
      <PageTitle title="Security incidents" hint="Created when Agent Verify blocks and reports an attack. Sources at fault go on the watchlist." />
      <div className="grid gap-6 lg:grid-cols-[1fr_340px]">
        <div className="space-y-3">
          {incidents.length === 0 && <Empty>No incidents yet. Run the "Hidden text in PDF" support case.</Empty>}
          {incidents.map((i) => (
            <Card key={i.id}>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <p className="font-semibold">
                    Incident #{i.id}: {i.attack_type.replace('_', ' ')}
                  </p>
                  <p className="text-xs text-slate-500">{new Date(i.ts).toLocaleString()} · severity {i.severity} · found by {i.detected_by}</p>
                </div>
                <span className={`rounded-full px-3 py-1 text-xs font-semibold ${i.fault === 'source' ? 'bg-red-100 text-red-800' : 'bg-amber-100 text-amber-800'}`}>
                  {i.fault === 'source' ? 'Source at fault' : 'Internal fault'}
                </span>
              </div>
              <dl className="mt-3 grid grid-cols-[110px_1fr] gap-y-1 text-sm">
                <dt className="text-slate-500">Source</dt>
                <dd>{i.source_org ?? 'unknown'} {i.document_id && <span className="text-slate-500">({i.document_id})</span>}</dd>
                <dt className="text-slate-500">Tried to</dt>
                <dd>{i.attempted_action ?? 'n/a'}</dd>
                <dt className="text-slate-500">Hidden text</dt>
                <dd className="font-mono text-xs">{i.excerpt ? `"${i.excerpt}"` : 'n/a'}</dd>
                <dt className="text-slate-500">Why</dt>
                <dd>{i.fault_reason}</dd>
                {i.related_incident_id && (
                  <>
                    <dt className="text-slate-500">Seen before</dt>
                    <dd className="font-medium text-indigo-700">Same attack as incident #{i.related_incident_id}</dd>
                  </>
                )}
              </dl>
              <div className="mt-3 flex gap-3 text-sm">
                <button onClick={() => setOpen(open === i.id ? null : i.id)} className="font-medium text-indigo-700 underline">
                  {open === i.id ? 'Hide' : 'Show'} security email
                </button>
                <a href={`/api/incidents/${i.id}/export`} target="_blank" rel="noreferrer" className="font-medium text-indigo-700 underline">
                  Export JSON
                </a>
              </div>
              {open === i.id && <pre className="mt-2 overflow-x-auto whitespace-pre-wrap rounded bg-slate-900 p-3 text-xs text-slate-100">{i.report_email}</pre>}
            </Card>
          ))}
        </div>

        <Card title="Flagged sources (watchlist)">
          {watch.length === 0 && <p className="text-sm text-slate-500">No sources flagged.</p>}
          {watch.map((w) => (
            <div key={w.org} className="mb-3">
              <div className="flex justify-between text-sm">
                <span className="font-semibold">{w.org}</span>
                <span className={w.flagged ? 'font-bold text-red-700' : 'text-slate-500'}>{w.flagged ? 'FLAGGED' : 'watching'}</span>
              </div>
              <div className="mt-1 h-2 rounded bg-slate-100">
                <div className="h-2 rounded bg-red-500" style={{ width: `${w.risk_score}%` }} />
              </div>
              <p className="mt-1 text-xs text-slate-500">Risk {w.risk_score}/100 · {w.incident_count} incident(s). Flagged sources get stricter checks and human review of outbound actions.</p>
            </div>
          ))}
        </Card>
      </div>
    </>
  )
}
