import { ArrowRight } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, type Outcome, type Overview } from '../api'
import { DOMAINS, domainLabel } from '../domains'
import { cx, Empty, LoadError, OUTCOME, OutcomePill, PageHeader, Panel, Skeleton, Stat, ms, when } from '../ui'

const ORDER: Outcome[] = ['APPROVE', 'RECHECK', 'ESCALATE', 'BLOCK', 'BLOCK_AND_REPORT']

function MixBar({ counts }: { counts: Record<string, number> }) {
  const total = Object.values(counts).reduce((a, b) => a + b, 0) || 1
  return (
    <div className="flex h-3 overflow-hidden rounded-full bg-line" role="img" aria-label="Outcome mix">
      {ORDER.map((o) => counts[o] ? <div key={o} className={OUTCOME[o].solid} style={{ width: `${(counts[o] / total) * 100}%` }} title={`${OUTCOME[o].label}: ${counts[o]}`} /> : null)}
    </div>
  )
}

export default function OverviewPage() {
  const [o, setO] = useState<Overview | null>(null)
  const [error, setError] = useState<string | null>(null)
  const load = () => api.overview().then((data) => { setError(null); setO(data) }).catch((e) => setError((e as Error).message || 'Internal Server Error'))
  useEffect(() => { load() }, [])
  if (error) {
    return (
      <>
        <PageHeader title="Overview" intro="Every action your agents asked to take, and what Agent Verify decided." />
        <LoadError message={error} onRetry={() => { setO(null); load() }} />
      </>
    )
  }
  if (!o) return <Skeleton className="h-96" />

  const a = o.activity
  const approved = a.by_outcome.APPROVE ?? 0
  const stopped = (a.by_outcome.BLOCK ?? 0) + (a.by_outcome.BLOCK_AND_REPORT ?? 0)
  const held = a.by_outcome.ESCALATE ?? 0
  const pct = (n: number) => (a.total ? `${Math.round((n / a.total) * 100)}%` : '0%')

  return (
    <>
      <PageHeader title="Overview" intro="Every action your agents asked to take, and what Agent Verify decided." />
      {a.total === 0 ? (
        <Empty title="No actions checked yet" action={
          <div className="flex justify-center gap-3">
            <Link to="/connect" className="rounded-lg bg-brand px-4 py-2 text-sm font-semibold text-white hover:bg-brand-deep">Connect an agent</Link>
            <Link to="/sandbox" className="rounded-lg border border-line-strong px-4 py-2 text-sm font-semibold hover:bg-canvas">Try the sandbox</Link>
          </div>
        }>
          Once an agent asks Agent Verify for a decision, it shows up here.
        </Empty>
      ) : (
        <>
          <Panel className="mb-6 grid grid-cols-2 gap-6 p-6 md:grid-cols-5">
            <Stat value={a.total.toLocaleString()} label="Actions checked" />
            <Stat value={pct(approved)} label="Approved" note={`${approved} went through`} tone="ok" />
            <Stat value={stopped} label="Stopped" note={pct(stopped) + ' of all'} tone="bad" />
            <Stat value={o.pending_approvals} label="Waiting for a person" note={o.pending_approvals ? 'See Approvals' : 'Nothing pending'} />
            <Stat value={o.open_incidents} label="Security incidents" note={`${o.flagged_sources} flagged source${o.flagged_sources === 1 ? '' : 's'}`} />
          </Panel>

          <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_380px]">
            <Panel className="p-6">
              <h2 className="text-lg font-bold">What happens to each kind of action</h2>
              <div className="mt-1 flex flex-wrap gap-x-5 gap-y-1 text-sm text-muted">
                {ORDER.map((k) => <span key={k} className="flex items-center gap-1.5"><span className={cx('h-2.5 w-2.5 rounded-full', OUTCOME[k].solid)} />{OUTCOME[k].label}</span>)}
              </div>
              <ul className="mt-5 space-y-4">
                {DOMAINS.filter((d) => a.by_team[d.id]).map((d) => {
                  const counts = a.by_team[d.id]
                  const n = Object.values(counts).reduce((x, y) => x + y, 0)
                  return (
                    <li key={d.id}>
                      <div className="mb-1 flex justify-between text-sm"><span className="font-medium">{d.label}</span><span className="text-muted">{n} checked</span></div>
                      <MixBar counts={counts} />
                    </li>
                  )
                })}
              </ul>
              <p className="mt-6 border-t border-line pt-4 text-sm text-muted">
                Average decision time {ms(a.avg_latency_ms)}, total model cost ${a.cost_usd.toFixed(4)}.
                {o.memory.saved_tokens ? ` Memory saved ${o.memory.saved_tokens.toLocaleString()} tokens by recognizing repeats.` : ''}
                {held ? ` ${held} action${held === 1 ? ' was' : 's were'} sent to a person.` : ''}
              </p>
            </Panel>

            <Panel>
              <div className="flex items-center justify-between px-5 pt-5">
                <h2 className="text-lg font-bold">Latest activity</h2>
                <Link to="/activity" className="flex items-center gap-1 text-sm font-semibold text-brand hover:underline">All activity <ArrowRight size={14} aria-hidden /></Link>
              </div>
              <ul className="mt-2 divide-y divide-line">
                {o.recent.map((r) => (
                  <li key={r.id} className="px-5 py-3">
                    <div className="flex items-start justify-between gap-3">
                      <p className="min-w-0 text-sm font-medium">{r.title}</p>
                      <OutcomePill outcome={r.outcome} />
                    </div>
                    <p className="mt-0.5 text-xs text-muted">{domainLabel(r.team)}, {when(r.ts)}</p>
                  </li>
                ))}
              </ul>
            </Panel>
          </div>
        </>
      )}
    </>
  )
}
