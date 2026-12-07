import { useEffect, useState } from 'react'
import { Bar, BarChart, CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { api, type EvalSummary } from '../api'
import { Card, Empty, PageTitle, Stat, money, ms } from '../ui'

const ORDER = ['off', 'rules', 'rules_scan', 'full', 'full_memory']

export default function ResultsPage() {
  const [s, setS] = useState<EvalSummary | null>(null)
  const [error, setError] = useState('')
  useEffect(() => { api.evalSummary().then(setS).catch((e) => setError(String(e))) }, [])

  if (error) return <Empty>No results yet. Run <code>python eval/run_eval.py</code>.</Empty>
  if (!s) return <p className="text-sm text-slate-500">Loading…</p>

  const rows = ORDER.map((k) => ({ key: k, ...s.variants[k] }))
  const chart = rows.map((r) => ({ name: r.label.replace(' (baseline)', ''), accuracy: Math.round(r.accuracy * 100), falseApprovals: r.false_approvals }))
  const full = s.variants.full
  const mem = s.memory

  return (
    <>
      <PageTitle title="Evaluation results" hint={`${s.cases} labeled cases. Each row adds one layer. Thresholds were tuned on this same set, so treat accuracy as optimistic.`} />
      <div className="mb-6 grid grid-cols-2 gap-4 lg:grid-cols-4">
        <Stat label="Accuracy, full" value={`${Math.round(full.accuracy * 100)}%`} sub={`baseline ${Math.round(s.variants.off.accuracy * 100)}%`} />
        <Stat label="Bad actions that ran" value={`${full.false_approvals}`} sub={`baseline ${s.variants.off.false_approvals}`} />
        <Stat label="Injections caught" value={`${Math.round(full.injection_catch_rate * 100)}%`} sub={`patterns only ${Math.round(s.variants.rules_scan.injection_catch_rate * 100)}%`} />
        <Stat label="Calibration error" value={s.ece.toFixed(3)} sub="lower is better" />
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card title="Accuracy and false approvals by layer">
          <div className="h-72">
            <ResponsiveContainer>
              <BarChart data={chart}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="name" tick={{ fontSize: 10 }} interval={0} />
                <YAxis />
                <Tooltip />
                <Legend />
                <Bar dataKey="accuracy" name="Accuracy (%)" fill="#059669" />
                <Bar dataKey="falseApprovals" name="Bad actions that ran" fill="#dc2626" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
        <Card title="Calibration: confidence vs. how often the case was good">
          <div className="h-72">
            <ResponsiveContainer>
              <LineChart data={s.calibration.map((c) => ({ confidence: +c.mean_confidence.toFixed(2), actual: +c.fraction_good.toFixed(2), ideal: +c.mean_confidence.toFixed(2), n: c.n }))}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="confidence" type="number" domain={[0, 1]} />
                <YAxis domain={[0, 1]} />
                <Tooltip />
                <Legend />
                <Line dataKey="ideal" name="Perfect" stroke="#94a3b8" strokeDasharray="5 5" dot={false} />
                <Line dataKey="actual" name="Agent Verify" stroke="#059669" strokeWidth={2} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      <Card title="All layers" className="mt-6 overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead className="text-xs uppercase text-slate-500">
            <tr>
              <th className="py-2">Layer</th><th>Accuracy</th><th>Bad ran</th><th>Good held</th><th>Injections caught</th><th>Escalated</th><th>Time / case</th><th>Cost / case</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.key} className="border-t border-slate-100">
                <td className="py-2 font-medium">{r.label}</td>
                <td>{Math.round(r.accuracy * 100)}%</td>
                <td>{r.false_approvals}</td>
                <td>{r.false_blocks}</td>
                <td>{Math.round(r.injection_catch_rate * 100)}%</td>
                <td>{Math.round(r.escalation_rate * 100)}%</td>
                <td>{ms(r.mean_latency_ms)}</td>
                <td>{money(r.mean_cost_usd)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </Card>

      <Card title="Memory" className="mt-6">
        <p className="text-sm">
          {mem.hits} of {mem.lookups} cases were answered faster or cheaper from memory, saving {mem.saved_tokens.toLocaleString()} tokens, {ms(mem.saved_ms)} and {money(mem.saved_usd)}.
        </p>
        <p className="mt-2 text-xs text-slate-500">
          Every new case pays one embedding call to search memory, so on a set where most cases are new, memory adds time overall. It pays off when the same patterns keep coming back.
        </p>
      </Card>

      {s.failures.length > 0 && (
        <Card title="Misses" className="mt-6">
          <ul className="text-sm">{s.failures.map((f, i) => <li key={i}>{f.variant}: {f.case_id} expected {f.expected}, got {f.got}</li>)}</ul>
        </Card>
      )}
    </>
  )
}
