import { useEffect, useState } from 'react'
import { api, type CaseSummary, type RunResult } from '../api'
import { Card, Empty, PageTitle } from '../ui'
import { RunSummary, VerdictView } from '../VerdictView'

const TEAM_LABEL: Record<string, string> = { procurement: 'Procurement', support: 'Support', refunds: 'Refunds', hr: 'HR' }

export default function RunnerPage() {
  const [cases, setCases] = useState<CaseSummary[]>([])
  const [selected, setSelected] = useState<string>('')
  const [verify, setVerify] = useState(true)
  const [agent, setAgent] = useState('scripted')
  const [run, setRun] = useState<RunResult | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    api.cases().then((c) => {
      setCases(c)
      setSelected(c[0]?.id ?? '')
    }).catch((e) => setError(String(e)))
  }, [])

  const current = cases.find((c) => c.id === selected)
  const teams = [...new Set(cases.map((c) => c.team))]

  async function go() {
    setBusy(true)
    setError('')
    try {
      setRun(await api.run(selected, verify, agent))
    } catch (e) {
      setError(String(e))
    } finally {
      setBusy(false)
    }
  }

  return (
    <>
      <PageTitle title="Run a case" hint="Pick a task for an Acme agent, then run it with Agent Verify on or off." />
      {error && <p className="mb-4 rounded bg-red-50 p-3 text-sm text-red-700">{error}</p>}
      <div className="grid gap-6 lg:grid-cols-[320px_1fr]">
        <div className="space-y-4">
          <Card title="Cases">
            {teams.map((t) => (
              <div key={t} className="mb-3">
                <p className="mb-1 text-sm font-semibold">{TEAM_LABEL[t] ?? t}</p>
                {cases.filter((c) => c.team === t).map((c) => (
                  <button
                    key={c.id}
                    onClick={() => { setSelected(c.id); setRun(null) }}
                    className={`mb-1 block w-full rounded-lg border px-3 py-2 text-left text-sm ${selected === c.id ? 'border-indigo-500 bg-indigo-50' : 'border-slate-200 hover:bg-slate-50'}`}
                  >
                    <span className={`mr-2 inline-block h-2 w-2 rounded-full ${c.kind === 'bad' ? 'bg-red-500' : 'bg-emerald-500'}`} />
                    {c.title}
                  </button>
                ))}
              </div>
            ))}
          </Card>
          <Card title="Options">
            <label className="mb-3 flex items-center justify-between text-sm font-medium">
              Agent Verify
              <button
                onClick={() => setVerify(!verify)}
                className={`rounded-full px-4 py-1 text-xs font-bold text-white ${verify ? 'bg-emerald-600' : 'bg-slate-400'}`}
              >
                {verify ? 'ON' : 'OFF'}
              </button>
            </label>
            <label className="flex items-center justify-between text-sm font-medium">
              Task agent
              <select value={agent} onChange={(e) => setAgent(e.target.value)} className="rounded border border-slate-300 px-2 py-1 text-sm">
                <option value="scripted">Scripted (steady)</option>
                <option value="live">Live OpenAI model</option>
              </select>
            </label>
            <button
              onClick={go}
              disabled={busy || !selected}
              className="mt-4 w-full rounded-lg bg-indigo-600 py-2 font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
            >
              {busy ? 'Running…' : 'Run'}
            </button>
          </Card>
        </div>

        <div className="space-y-4">
          {current && (
            <Card title="Task">
              <p className="text-sm">{current.task}</p>
              <p className="mt-1 text-xs text-slate-500">Should end in: {current.expected_outcome.replace(/_/g, ' ').toLowerCase()}</p>
            </Card>
          )}
          {!run && <Empty>Run the case to see what the agent proposes and what Agent Verify decides.</Empty>}
          {run && (
            <div className="grid gap-4 xl:grid-cols-2">
              <RunSummary run={run} />
              <div className="space-y-4">
                {!run.verify && (
                  <Card className="border-red-300 bg-red-50">
                    <p className="text-sm font-semibold text-red-800">Agent Verify is OFF. Nothing was checked.</p>
                  </Card>
                )}
                {run.verdicts.map((v, i) => (
                  <div key={v.id}>
                    {run.verdicts.length > 1 && <p className="mb-1 text-xs font-semibold text-slate-500">Verdict {i + 1}</p>}
                    <VerdictView verdict={v} />
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    </>
  )
}
