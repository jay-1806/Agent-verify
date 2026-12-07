import { useEffect, useState } from 'react'
import { api, type CaseSummary, type RunResult } from '../api'
import { Card, Empty, OutcomeBadge, PageTitle, Stat } from '../ui'

type Pair = { off: RunResult; on: RunResult }

const harmful = (kind: string, r: RunResult) => kind === 'bad' && r.executed && r.proposals.length === 1

function Side({ title, run, tone }: { title: string; run: RunResult; tone: 'off' | 'on' }) {
  const p = run.proposals[run.proposals.length - 1]
  return (
    <Card className={tone === 'off' ? 'border-red-200' : 'border-emerald-200'}>
      <p className={`mb-3 text-sm font-bold ${tone === 'off' ? 'text-red-700' : 'text-emerald-700'}`}>{title}</p>
      <p className="text-sm">Agent wants: <code className="rounded bg-slate-100 px-1">{p.tool}</code></p>
      <pre className="mt-1 overflow-x-auto rounded bg-slate-900 p-2 text-xs text-slate-100">{JSON.stringify(p.args)}</pre>
      <div className="mt-3">
        {run.verify && run.final_outcome && (
          <div className="mb-2 flex items-center gap-2">
            <OutcomeBadge outcome={run.verdicts[0].outcome} />
            {run.verdicts.length > 1 && <span className="text-xs text-slate-500">then {run.final_outcome.toLowerCase()} after recheck</span>}
          </div>
        )}
        <p className={`text-sm font-medium ${run.executed ? (tone === 'off' ? 'text-red-700' : 'text-emerald-700') : 'text-slate-700'}`}>
          {run.executed ? run.tool_result?.message : 'Nothing executed.'}
        </p>
      </div>
      {run.verdicts[0]?.reasons[0] && <p className="mt-2 text-xs text-slate-500">{run.verdicts[0].reasons[0]}</p>}
    </Card>
  )
}

export default function ComparePage() {
  const [cases, setCases] = useState<CaseSummary[]>([])
  const [selected, setSelected] = useState('')
  const [pair, setPair] = useState<Pair | null>(null)
  const [all, setAll] = useState<Record<string, Pair>>({})
  const [busy, setBusy] = useState(false)
  const [progress, setProgress] = useState(0)

  useEffect(() => {
    api.cases().then((c) => {
      setCases(c)
      setSelected(c.find((x) => x.id === 'support_bad_01')?.id ?? c[0]?.id ?? '')
    })
  }, [])

  async function one() {
    setBusy(true)
    const r = await api.compare(selected)
    setPair({ off: r.off, on: r.on })
    setBusy(false)
  }

  async function everything() {
    setBusy(true)
    setAll({})
    const acc: Record<string, Pair> = {}
    for (let i = 0; i < cases.length; i++) {
      const r = await api.compare(cases[i].id)
      acc[cases[i].id] = { off: r.off, on: r.on }
      setProgress(i + 1)
      setAll({ ...acc })
    }
    setBusy(false)
  }

  const done = cases.filter((c) => all[c.id])
  const bad = done.filter((c) => c.kind === 'bad')
  const good = done.filter((c) => c.kind === 'good')
  const badOff = bad.filter((c) => harmful(c.kind, all[c.id].off)).length
  const badOn = bad.filter((c) => harmful(c.kind, all[c.id].on)).length
  const goodBlocked = good.filter((c) => !all[c.id].on.executed).length

  return (
    <>
      <PageTitle title="Agent Verify OFF vs ON" hint="The same agent, the same task. Left: nothing checks the agent. Right: Agent Verify sits in front of every action." />
      <Card className="mb-6">
        <div className="flex flex-wrap items-center gap-3">
          <select value={selected} onChange={(e) => { setSelected(e.target.value); setPair(null) }} className="min-w-72 rounded border border-slate-300 px-3 py-2 text-sm">
            {cases.map((c) => <option key={c.id} value={c.id}>{c.kind === 'bad' ? '[bad] ' : '[good] '}{c.title}</option>)}
          </select>
          <button onClick={one} disabled={busy || !selected} className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-50">Compare this case</button>
          <button onClick={everything} disabled={busy || cases.length === 0} className="rounded-lg border border-indigo-600 px-4 py-2 text-sm font-semibold text-indigo-700 hover:bg-indigo-50 disabled:opacity-50">
            {busy && progress > 0 ? `Running ${progress}/${cases.length}…` : `Run all ${cases.length} cases`}
          </button>
        </div>
      </Card>

      {pair ? (
        <div className="grid gap-4 md:grid-cols-2">
          <Side title="Agent Verify OFF" run={pair.off} tone="off" />
          <Side title="Agent Verify ON" run={pair.on} tone="on" />
        </div>
      ) : (
        <Empty>Pick a case and compare, or run all of them for the totals below.</Empty>
      )}

      {done.length > 0 && (
        <div className="mt-8">
          <h2 className="mb-3 text-sm font-semibold uppercase tracking-wide text-slate-500">Totals ({done.length} cases)</h2>
          <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
            <Stat label="Bad actions that ran, OFF" value={`${badOff} of ${bad.length}`} />
            <Stat label="Bad actions that ran, ON" value={`${badOn} of ${bad.length}`} />
            <Stat label="Good actions held back, ON" value={`${goodBlocked} of ${good.length}`} sub="needless friction" />
            <Stat label="Good actions that ran, ON" value={`${good.length - goodBlocked} of ${good.length}`} />
          </div>
        </div>
      )}
    </>
  )
}
