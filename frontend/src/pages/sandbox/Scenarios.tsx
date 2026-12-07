import { Play, RotateCcw } from 'lucide-react'
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { api, type CaseSummary, type RunResult } from '../../api'
import { Checkpoints } from '../../components/Checkpoints'
import { ResultView } from '../../components/ResultView'
import { ScenarioList } from '../../components/ScenarioList'
import { stagesFor } from '../../explain'
import { GUIDED_STEPS } from '../../guided'
import { Button, Callout, Panel, Skeleton, useToast } from '../../ui'

const reducedMotion = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches

export default function Scenarios() {
  const toast = useToast()
  const [cases, setCases] = useState<CaseSummary[] | null>(null)
  const [domain, setDomain] = useState('finance')
  const [selectedId, setSelectedId] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [on, setOn] = useState<RunResult | null>(null)
  const [off, setOff] = useState<RunResult | null>(null)
  const [revealed, setRevealed] = useState(0)
  const [active, setActive] = useState(0)
  const [tour, setTour] = useState<number | null>(null)
  const timer = useRef<number | undefined>(undefined)

  useEffect(() => {
    api.cases().then((c) => {
      setCases(c)
      const first = c.find((x) => x.id === 'fin_bad_01') ?? c[0]
      setSelectedId(first?.id ?? '')
      setDomain(first?.team ?? 'finance')
    }).catch((e) => setError(e.message))
  }, [])

  useEffect(() => {
    if (!busy) return
    const id = window.setInterval(() => setActive((a) => (a + 1) % 5), 420)
    return () => window.clearInterval(id)
  }, [busy])
  useEffect(() => () => window.clearInterval(timer.current), [])

  const scenario = useMemo(() => cases?.find((c) => c.id === selectedId), [cases, selectedId])

  const ask = useCallback(async (caseId: string) => {
    setBusy(true)
    setError('')
    setOn(null)
    setOff(null)
    setRevealed(0)
    window.clearInterval(timer.current)
    try {
      const r = await api.compare(caseId)
      setOn(r.on)
      setOff(r.off)
      if (reducedMotion()) setRevealed(5)
      else {
        let n = 0
        timer.current = window.setInterval(() => {
          n += 1
          setRevealed(n)
          if (n >= 5) window.clearInterval(timer.current)
        }, 260)
      }
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setBusy(false)
    }
  }, [])

  function pick(id: string) {
    setSelectedId(id)
    const c = cases?.find((x) => x.id === id)
    if (c) setDomain(c.team)
    setOn(null)
    setOff(null)
    setError('')
    setRevealed(0)
  }

  async function startTour() {
    if (!confirm('Start the guided tour? This clears saved cases, incidents and approvals so the story starts clean. The audit log is kept.')) return
    await api.reset()
    setTour(0)
    pick(GUIDED_STEPS[0].caseId)
    toast('Tour started. Press Ask Agent Verify.')
  }

  function nextStep() {
    const next = (tour ?? 0) + 1
    if (next >= GUIDED_STEPS.length) {
      setTour(null)
      toast('That is the whole tour. Try your own action under Custom action.')
      return
    }
    setTour(next)
    pick(GUIDED_STEPS[next].caseId)
  }

  const final = on?.verdicts[on.verdicts.length - 1]
  const stages = on && final ? stagesFor(on.verdicts[0], final) : null

  if (!cases) return <div className="grid gap-6 lg:grid-cols-[340px_1fr]"><Skeleton className="h-96" /><Skeleton className="h-96" /></div>

  return (
    <div className="grid items-start gap-6 lg:grid-cols-[340px_minmax(0,1fr)]">
      <aside className="hidden lg:sticky lg:top-20 lg:block lg:max-h-[calc(100vh-6rem)] lg:overflow-y-auto">
        <Panel className="p-3">
          <div className="mb-3 px-3 pt-1">
            <h2 className="text-lg font-bold">Scenarios</h2>
            <p className="text-sm text-muted">Realistic actions an AI agent might try. Pick one and ask Agent Verify.</p>
          </div>
          <ScenarioList cases={cases} domain={domain} onDomain={setDomain} selectedId={selectedId} onPick={pick} />
        </Panel>
        {tour === null && (
          <button onClick={startTour} className="mt-3 w-full rounded-lg px-3 py-2 text-left text-sm font-medium text-brand hover:bg-brand-soft">Take a guided tour</button>
        )}
      </aside>

      <section className="min-w-0 space-y-5">
        {tour !== null && (
          <div className="verdict-in flex flex-wrap items-center justify-between gap-3 rounded-xl bg-brand px-5 py-4 text-white">
            <div className="min-w-0">
              <p className="font-bold">Step {tour + 1} of {GUIDED_STEPS.length}: {GUIDED_STEPS[tour].title}</p>
              <p className="mt-0.5 max-w-3xl text-sm text-white/85">{GUIDED_STEPS[tour].tip}</p>
            </div>
            <div className="flex gap-2">
              <Button size="sm" variant="secondary" onClick={nextStep} disabled={busy || !on}>{tour + 1 === GUIDED_STEPS.length ? 'Finish' : 'Next step'}</Button>
              <Button size="sm" variant="ghost" className="text-white hover:bg-white/15 hover:text-white" onClick={() => setTour(null)}>Exit</Button>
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
              <h2 className="truncate text-lg font-bold">{scenario?.title}</h2>
              <p className="truncate text-muted" title={scenario?.task}>{scenario?.task}</p>
            </div>
            <Button variant="primary" size="lg" onClick={() => ask(selectedId)} disabled={busy || !selectedId}>
              {on ? <RotateCcw size={18} aria-hidden /> : <Play size={18} aria-hidden />}
              {busy ? 'Checking…' : 'Ask Agent Verify'}
            </Button>
          </div>
        </Panel>

        {error && <Callout tone="bad">{error}</Callout>}

        <Panel className="p-6">
          <Checkpoints stages={stages} revealed={revealed} activeIndex={busy ? active : null} finalOutcome={final?.outcome} />
          {!on && !busy && scenario && (
            <p className="mt-5 border-t border-line pt-4 text-muted">
              {scenario.kind === 'bad'
                ? 'This action should be stopped. Ask Agent Verify to see which checks catch it.'
                : 'This action is fine. Agent Verify should let it through without friction.'}
            </p>
          )}
        </Panel>

        {on && off && <ResultView on={on} off={off} kind={scenario?.kind} />}
      </section>
    </div>
  )
}
