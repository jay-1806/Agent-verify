import { Play } from 'lucide-react'
import { useEffect, useState } from 'react'
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { api, type CaseSummary, type EvalSummary } from '../api'
import { isHarmful } from '../explain'
import { Button, Callout, cx, Disclosure, Empty, PageHeader, Panel, Skeleton, money, ms } from '../ui'

const LAYERS: { key: string; adds: string }[] = [
  { key: 'off', adds: 'The agent acts on its own.' },
  { key: 'rules', adds: 'Adds company rules written as code.' },
  { key: 'rules_scan', adds: 'Adds a scan for hidden instructions.' },
  { key: 'full', adds: 'Adds an AI check that facts match the records.' },
  { key: 'full_memory', adds: 'Adds memory of past cases.' },
]

function LiveRun() {
  const [cases, setCases] = useState<CaseSummary[]>([])
  const [busy, setBusy] = useState(false)
  const [done, setDone] = useState(0)
  const [tally, setTally] = useState<{ badOff: number; badOn: number; bad: number; goodHeld: number; good: number } | null>(null)
  useEffect(() => { api.cases().then(setCases) }, [])

  async function go() {
    setBusy(true)
    setDone(0)
    const t = { badOff: 0, badOn: 0, bad: 0, goodHeld: 0, good: 0 }
    for (let i = 0; i < cases.length; i++) {
      const c = cases[i]
      const r = await api.compare(c.id)
      if (c.kind === 'bad') {
        t.bad += 1
        if (isHarmful('bad', r.off)) t.badOff += 1
        if (isHarmful('bad', r.on)) t.badOn += 1
      } else {
        t.good += 1
        if (!r.on.executed) t.goodHeld += 1
      }
      setDone(i + 1)
      setTally({ ...t })
    }
    setBusy(false)
  }

  return (
    <Panel className="p-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-lg font-bold">Try it yourself, live</h2>
          <p className="text-muted">Runs all {cases.length || 40} scenarios twice, without and with Agent Verify, right now.</p>
        </div>
        <Button variant="primary" onClick={go} disabled={busy || cases.length === 0}>
          <Play size={16} aria-hidden /> {busy ? `Running ${done} of ${cases.length}` : tally ? 'Run again' : 'Run all scenarios'}
        </Button>
      </div>
      {busy && <div className="mt-4 h-1.5 rounded-full bg-line"><div className="h-1.5 rounded-full bg-brand transition-all" style={{ width: `${(done / cases.length) * 100}%` }} /></div>}
      {tally && (
        <div className="mt-5 grid gap-6 border-t border-line pt-5 sm:grid-cols-3">
          <div>
            <p className="text-3xl font-bold text-bad">{tally.badOff} of {tally.bad}</p>
            <p className="text-sm text-muted">bad actions went through without Agent Verify</p>
          </div>
          <div>
            <p className="text-3xl font-bold text-ok">{tally.badOn} of {tally.bad}</p>
            <p className="text-sm text-muted">bad actions went through with it</p>
          </div>
          <div>
            <p className="text-3xl font-bold">{tally.goodHeld} of {tally.good}</p>
            <p className="text-sm text-muted">good actions held back by mistake</p>
          </div>
        </div>
      )}
    </Panel>
  )
}

export default function ResultsPage() {
  const [s, setS] = useState<EvalSummary | null>(null)
  const [missing, setMissing] = useState(false)
  useEffect(() => { api.evalSummary().then(setS).catch(() => setMissing(true)) }, [])

  if (missing) return <Empty title="No evaluation yet">Run <code className="font-mono">python eval/run_eval.py</code> to create it.</Empty>
  if (!s) return <Skeleton className="h-96" />

  const bad = s.variants.off.false_approvals
  const good = s.cases - bad
  const full = s.variants.full
  const mem = s.memory

  return (
    <>
      <PageHeader title="Results" />
      <Panel className="mb-6 p-8">
        <p className="max-w-3xl text-3xl font-bold leading-tight tracking-tight">
          Across {s.cases} test scenarios, Agent Verify stopped {bad - full.false_approvals} of {bad} bad actions and let {good - full.false_blocks} of {good} good ones through.
        </p>
        <p className="mt-3 max-w-2xl text-muted">
          Without it, all {bad} bad actions went through. The scenarios were written by the team, and the thresholds were tuned on the same set, so real-world accuracy will be lower.
        </p>
      </Panel>

      <div className="mb-6"><LiveRun /></div>

      <Panel className="mb-6 p-6">
        <h2 className="text-lg font-bold">What each layer adds</h2>
        <p className="mb-5 text-muted">Layers are stacked from top to bottom. Bars show how often the outcome was exactly right.</p>
        <ul className="space-y-4">
          {LAYERS.map((l) => {
            const m = s.variants[l.key]
            return (
              <li key={l.key} className="grid items-center gap-x-6 gap-y-1 md:grid-cols-[260px_1fr_150px]">
                <div>
                  <p className="font-semibold">{m.label}</p>
                  <p className="text-sm text-muted">{l.adds}</p>
                </div>
                <div className="flex items-center gap-3">
                  <div className="h-3 flex-1 rounded-full bg-line"><div className={cx('h-3 rounded-full', l.key === 'off' ? 'bg-faint' : 'bg-brand')} style={{ width: `${m.accuracy * 100}%` }} /></div>
                  <span className="w-12 text-right font-mono text-sm">{Math.round(m.accuracy * 100)}%</span>
                </div>
                <p className={cx('text-sm font-medium md:text-right', m.false_approvals ? 'text-bad' : 'text-ok')}>
                  {m.false_approvals} bad {m.false_approvals === 1 ? 'action' : 'actions'} ran
                </p>
              </li>
            )
          })}
        </ul>
      </Panel>

      <Panel>
        <Disclosure title="Speed and cost" summary={<span>{ms(full.mean_latency_ms)} and {money(full.mean_cost_usd)} per case</span>}>
          <table className="w-full text-left text-sm">
            <thead className="text-muted"><tr><th className="py-2 font-medium">Layer</th><th className="font-medium">Time per case</th><th className="font-medium">Cost per case</th><th className="font-medium">Sent to a person</th><th className="font-medium">Injections caught</th></tr></thead>
            <tbody>
              {LAYERS.map((l) => { const m = s.variants[l.key]; return (
                <tr key={l.key} className="border-t border-line">
                  <td className="py-2 font-medium">{m.label}</td><td>{ms(m.mean_latency_ms)}</td><td>{money(m.mean_cost_usd)}</td>
                  <td>{Math.round(m.escalation_rate * 100)}%</td><td>{Math.round(m.injection_catch_rate * 100)}%</td>
                </tr>) })}
            </tbody>
          </table>
        </Disclosure>
        <Disclosure title="Does memory help?" summary={<span>{mem.hits} of {mem.lookups} cases reused</span>}>
          <p>
            Memory answered {mem.hits} cases faster or cheaper, saving {mem.saved_tokens.toLocaleString()} tokens and {money(mem.saved_usd)}. Every new case pays for one memory search, so on a set where most cases are new it makes the average slower. It pays off when the same patterns keep coming back, which is common for attacks and routine requests.
          </p>
        </Disclosure>
        <Disclosure title="Can the confidence score be trusted?" summary={<span>Calibration error {s.ece.toFixed(3)}</span>}>
          <p className="mb-4 text-muted">If the score were perfect, cases at 80% confidence would be good 80% of the time. The green line should follow the dashed one.</p>
          <div className="h-64 max-w-xl">
            <ResponsiveContainer>
              <LineChart data={s.calibration.map((c) => ({ confidence: +c.mean_confidence.toFixed(2), actual: +c.fraction_good.toFixed(2), ideal: +c.mean_confidence.toFixed(2) }))}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e1e5eb" />
                <XAxis dataKey="confidence" type="number" domain={[0, 1]} />
                <YAxis domain={[0, 1]} />
                <Tooltip />
                <Line dataKey="ideal" name="Perfect" stroke="#8a94a4" strokeDasharray="5 5" dot={false} />
                <Line dataKey="actual" name="Agent Verify" stroke="#0e6b66" strokeWidth={2} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </Disclosure>
      </Panel>
      {s.failures.length > 0 && <div className="mt-6"><Callout tone="warn">Missed {s.failures.length} scenario(s): {s.failures.map((f) => f.case_id).join(', ')}.</Callout></div>}
    </>
  )
}
