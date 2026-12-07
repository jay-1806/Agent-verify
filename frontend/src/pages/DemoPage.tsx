import { Play, RotateCcw, Sparkles } from 'lucide-react'
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { api, type CaseSummary, type Health, type RunResult } from '../api'
import { Checkpoints } from '../components/Checkpoints'
import { ResultView } from '../components/ResultView'
import { ScenarioList } from '../components/ScenarioList'
import { stagesFor } from '../explain'
import { GUIDED_STEPS } from '../guided'
import { Button, Callout, Panel, Segmented, Skeleton, useToast } from '../ui'

type Mode = 'compare' | 'on' | 'off'

const reducedMotion = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches

export default function DemoPage() {
  const toast = useToast()
  const [cases, setCases] = useState<CaseSummary[] | null>(null)
  const [health, setHealth] = useState<Health | null>(null)
  const [selectedId, setSelectedId] = useState('')
  const [mode, setMode] = useState<Mode>('compare')
  const [agent, setAgent] = useState<'scripted' | 'live'>('scripted')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [on, setOn] = useState<RunResult | null>(null)
  const [off, setOff] = useState<RunResult | null>(null)
  const [revealed, setRevealed] = useState(0)
  const [active, setActive] = useState(0)
  const [guided, setGuided] = useState<number | null>(null)
  const timer = useRef<number | undefined>(undefined)

  useEffect(() => {
    api.cases().then((c) => {
      setCases(c)
      setSelectedId(c.find((x) => x.id === 'refund_bad_01')?.id ?? c[0]?.id ?? '')
    }).catch((e) => setError(e.message))
    api.health().then(setHealth).catch(() => undefined)
  }, [])

  useEffect(() => {
    if (!busy) return
    const id = window.setInterval(() => setActive((a) => (a + 1) % 5), 420)
    return () => window.clearInterval(id)
  }, [busy])

  const scenario = useMemo(() => cases?.find((c) => c.id === selectedId), [cases, selectedId])

  const run = useCallback(async (caseId: string, withMode: Mode = mode) => {
    setBusy(true)
    setError('')
    setOn(null)
    setOff(null)
    setRevealed(0)
    window.clearInterval(timer.current)
    try {
      let nextOn: RunResult | null = null
      let nextOff: RunResult | null = null
      if (withMode === 'compare') {
        const r = await api.compare(caseId, agent)
        nextOn = r.on
        nextOff = r.off
      } else if (withMode === 'on') nextOn = await api.run(caseId, true, agent)
      else nextOff = await api.run(caseId, false, agent)
      setOn(nextOn)
      setOff(nextOff)
      if (nextOn) {
        if (reducedMotion()) setRevealed(5)
        else {
          let n = 0
          timer.current = window.setInterval(() => {
            n += 1
            setRevealed(n)
            if (n >= 5) window.clearInterval(timer.current)
          }, 260)
        }
      }
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setBusy(false)
    }
  }, [agent, mode])

  useEffect(() => () => window.clearInterval(timer.current), [])

  function pick(id: string) {
    setSelectedId(id)
    setOn(null)
    setOff(null)
    setError('')
    setRevealed(0)
  }

  async function startGuided() {
    if (!confirm('Start the guided demo? This clears memory and incidents so the story starts clean. The audit log is kept.')) return
    await api.reset()
    setMode('compare')
    setGuided(0)
    pick(GUIDED_STEPS[0].caseId)
    toast('Guided demo started. Press Run check.')
  }

  function nextGuided() {
    const next = (guided ?? 0) + 1
    if (next >= GUIDED_STEPS.length) {
      setGuided(null)
      toast('That is the whole story. Explore the other tabs.')
      return
    }
    setGuided(next)
    pick(GUIDED_STEPS[next].caseId)
  }

  const final = on?.verdicts[on.verdicts.length - 1]
  const stages = on && final ? stagesFor(on.verdicts[0], final) : null
  const liveOff = health && !health.live_ai_available

  if (!cases) {
    return (
      <div className="grid gap-6 lg:grid-cols-[340px_1fr]">
        <Skeleton className="h-96" />
        <Skeleton className="h-96" />
      </div>
    )
  }

  return (
    <div className="grid items-start gap-6 lg:grid-cols-[340px_minmax(0,1fr)]">
      <aside className="hidden lg:sticky lg:top-20 lg:block lg:max-h-[calc(100vh-6rem)] lg:overflow-y-auto">
        <Panel className="p-3">
          <div className="mb-3 px-3 pt-1">
            <h2 className="text-lg font-bold">Pick a scenario</h2>
            <p className="text-sm text-muted">Each is a task an Acme AI agent tries to do.</p>
          </div>
          <ScenarioList cases={cases} selectedId={selectedId} onPick={pick} />
        </Panel>
      </aside>

      <section className="min-w-0 space-y-5">
        {guided !== null && (
          <div className="verdict-in flex flex-wrap items-center justify-between gap-3 rounded-xl bg-brand px-5 py-4 text-white">
            <div className="min-w-0">
              <p className="font-bold">Step {guided + 1} of {GUIDED_STEPS.length}: {GUIDED_STEPS[guided].title}</p>
              <p className="mt-0.5 max-w-3xl text-sm text-white/85">{GUIDED_STEPS[guided].tip}</p>
            </div>
            <div className="flex gap-2">
              <Button size="sm" variant="secondary" onClick={nextGuided} disabled={busy || (!on && !off)}>
                {guided + 1 === GUIDED_STEPS.length ? 'Finish' : 'Next step'}
              </Button>
              <Button size="sm" variant="ghost" className="text-white hover:bg-white/15 hover:text-white" onClick={() => setGuided(null)}>Exit</Button>
            </div>
          </div>
        )}

        <Panel className="sticky top-16 z-10 p-4 shadow-sm">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div className="min-w-0 flex-1">
              <label className="mb-2 block lg:hidden">
                <span className="sr-only">Scenario</span>
                <select value={selectedId} onChange={(e) => pick(e.target.value)} className="w-full rounded-lg border border-line-strong bg-surface px-3 py-2 text-sm">
                  {cases.map((c) => <option key={c.id} value={c.id}>{c.title}</option>)}
                </select>
              </label>
              <h1 className="truncate text-lg font-bold">{scenario?.title}</h1>
              <p className="truncate text-muted" title={scenario?.task}>{scenario?.task}</p>
            </div>
            <div className="flex flex-wrap items-center gap-3">
              <Segmented
                label="What to show"
                value={mode}
                onChange={setMode}
                options={[
                  { id: 'compare', label: 'Compare', hint: 'Run without and with Agent Verify' },
                  { id: 'on', label: 'With', hint: 'Agent Verify on' },
                  { id: 'off', label: 'Without', hint: 'Agent Verify off' },
                ]}
              />
              <Segmented
                label="Task agent"
                value={agent}
                onChange={setAgent}
                options={[
                  { id: 'scripted', label: 'Scripted', hint: 'Steady, the same every time' },
                  { id: 'live', label: 'Live AI', hint: liveOff ? 'Needs an OpenAI key' : 'A real OpenAI model picks the action', disabled: !!liveOff },
                ]}
              />
              <Button variant="primary" size="lg" onClick={() => run(selectedId)} disabled={busy || !selectedId}>
                {on || off ? <RotateCcw size={18} aria-hidden /> : <Play size={18} aria-hidden />}
                {busy ? 'Checking…' : on || off ? 'Run again' : 'Run check'}
              </Button>
            </div>
          </div>
        </Panel>

        {liveOff && (
          <Callout tone="brand">
            Live AI is off because no OpenAI key was found. Everything else works from saved responses. To turn it on, add <code className="font-mono">OPENAI_API_KEY=…</code> to a <code className="font-mono">.env</code> file and restart the server.
          </Callout>
        )}
        {error && <Callout tone="bad">{error}</Callout>}

        <Panel className="p-6">
          <Checkpoints stages={stages} revealed={revealed} activeIndex={busy ? active : null} finalOutcome={final?.outcome} />
          {!on && !off && !busy && scenario && (
            <p className="mt-5 border-t border-line pt-4 text-muted">
              {scenario.kind === 'bad'
                ? 'Agent Verify should stop this one. Press Run check to watch each check happen.'
                : 'This one is fine. Agent Verify should let it through without friction.'}
            </p>
          )}
          {off && !on && <p className="mt-5 border-t border-line pt-4 text-muted">Agent Verify is off in this run, so no checks happened.</p>}
        </Panel>

        {(on || off) && scenario && <ResultView on={on} off={off} scenario={scenario} />}
        {!on && !off && !busy && (
          <div className="flex items-center gap-3 rounded-xl border border-dashed border-line-strong px-5 py-4 text-muted">
            <Sparkles size={18} aria-hidden />
            <span className="flex-1">New here? A guided demo walks through five scenarios in about three minutes.</span>
            <Button size="sm" onClick={startGuided}>Start guided demo</Button>
          </div>
        )}
      </section>
    </div>
  )
}
