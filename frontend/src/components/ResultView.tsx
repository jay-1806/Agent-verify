import { ArrowRight, Check, Minus, ShieldAlert, X } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api, type ReviewItem, type RunResult } from '../api'
import { describeAction, headline } from '../explain'
import { Button, cx, Disclosure, OUTCOME, Panel, Pill, money, ms, useToast } from '../ui'

function Meter({ label, value }: { label: string; value: number }) {
  const color = value >= 0.75 ? 'bg-ok' : value >= 0.5 ? 'bg-warn' : 'bg-bad'
  return (
    <div className="mb-3">
      <div className="mb-1 flex justify-between text-sm">
        <span>{label}</span>
        <span className="font-mono text-muted">{Math.round(value * 100)}%</span>
      </div>
      <div className="h-1.5 rounded-full bg-line">
        <div className={cx('h-1.5 rounded-full', color)} style={{ width: `${Math.round(value * 100)}%` }} />
      </div>
    </div>
  )
}

type Kind = 'bad' | 'good' | 'unknown'

function Without({ run, harmful }: { run: RunResult; harmful: boolean }) {
  return (
    <div className={cx('verdict-in rounded-xl border p-5', harmful ? 'border-bad/40 bg-bad-soft/50' : 'border-line bg-surface')}>
      <p className="text-sm font-medium text-muted">Without Agent Verify</p>
      <p className={cx('mt-1 flex items-center gap-2 text-xl font-bold', harmful ? 'text-bad' : 'text-ink')}>
        {harmful ? <X size={20} aria-hidden /> : <Check size={20} aria-hidden />}
        {harmful ? 'It would have gone through' : 'It would have gone through, as it should'}
      </p>
      <p className="mt-2">{run.tool_result?.message}</p>
      <p className="mt-2 text-sm text-muted">{harmful ? 'Nothing checks this action. (Simulated, nothing real happened.)' : 'Nothing was wrong with this action.'}</p>
    </div>
  )
}

function With({ run }: { run: RunResult }) {
  const h = headline(run)
  const final = run.verdicts[run.verdicts.length - 1]
  const o = OUTCOME[final.outcome]
  const Icon = o.icon
  return (
    <div className="verdict-in overflow-hidden rounded-xl border border-line bg-surface">
      <div className={cx('flex items-center gap-2 px-5 py-2 text-sm font-semibold text-white', o.solid)}>
        <Icon size={16} aria-hidden /> With Agent Verify
      </div>
      <div className="p-5">
        <p className={cx('text-xl font-bold', o.text)}>{h.title}</p>
        <p className="mt-2">{h.why}</p>
        <p className="mt-3 flex items-center gap-2 text-sm font-medium text-muted">
          {run.executed ? <Check size={16} className="text-ok" aria-hidden /> : <Minus size={16} aria-hidden />}
          {run.executed ? run.tool_result?.message : final.outcome === 'APPROVE' ? 'Approved. The agent that asked can go ahead.' : 'Nothing ran.'}
        </p>
      </div>
    </div>
  )
}

function Decision({ run, onDecided }: { run: RunResult; onDecided: (r: ReviewItem) => void }) {
  const toast = useToast()
  const [note, setNote] = useState('')
  const [busy, setBusy] = useState(false)
  const [done, setDone] = useState<ReviewItem | null>(null)
  const verdict = run.verdicts[run.verdicts.length - 1]
  const precedent = verdict.precedent

  async function decide(d: 'approve' | 'reject') {
    setBusy(true)
    try {
      const item = await api.decide(run.review_id!, d, note)
      setDone(item)
      onDecided(item)
      toast(d === 'approve' ? 'Approved. The action ran (simulated).' : 'Rejected. Nothing ran.')
    } catch (e) {
      toast(String((e as Error).message), 'bad')
    } finally {
      setBusy(false)
    }
  }

  if (done) {
    return (
      <Panel className="verdict-in p-5">
        <p className="font-semibold">You {done.status === 'approved' ? 'approved' : 'rejected'} this</p>
        <p className="mt-1 text-muted">{done.result_message}</p>
        <p className="mt-1 text-sm text-muted">Saved to memory as a person’s decision, and written to the audit log.</p>
      </Panel>
    )
  }
  return (
    <Panel className="verdict-in border-hold/40 p-5">
      <p className="text-lg font-bold text-hold">Your decision</p>
      {precedent && (
        <p className="mt-2 rounded-lg bg-hold-soft px-3 py-2 text-sm">
          On {new Date(precedent.decided_at).toLocaleDateString()} a person {precedent.verdict === 'APPROVE' ? 'approved' : 'rejected'} a similar case
          ({Math.round(precedent.similarity * 100)}% alike): “{precedent.reason}”
        </p>
      )}
      <label className="mt-3 block text-sm font-medium" htmlFor="note">Reason</label>
      <input
        id="note"
        value={note}
        onChange={(e) => setNote(e.target.value)}
        placeholder="Saved with your decision"
        className="mt-1 w-full rounded-lg border border-line-strong px-3 py-2 outline-none focus:border-brand"
      />
      <div className="mt-3 flex flex-wrap gap-3">
        <Button variant="ok" disabled={busy} onClick={() => decide('approve')} className={precedent?.verdict === 'APPROVE' ? 'ring-2 ring-ok/40' : ''}>Approve and run</Button>
        <Button variant="danger" disabled={busy} onClick={() => decide('reject')} className={precedent && precedent.verdict !== 'APPROVE' ? 'ring-2 ring-bad/40' : ''}>Reject</Button>
      </div>
    </Panel>
  )
}

export function ResultView({ on, off, kind = 'unknown' }: { on: RunResult | null; off: RunResult | null; kind?: Kind }) {
  const first = on?.verdicts[0]
  const final = on?.verdicts[on.verdicts.length - 1]
  const proposal = (on ?? off)!.proposals[0]
  const hidden = proposal.hidden_text
  const ev = first?.evidence

  return (
    <div className="space-y-4">
      <div className={cx('grid gap-4', on && off && 'md:grid-cols-2')}>
        {off && <Without run={off} harmful={kind === 'bad' || (kind === 'unknown' && !!on && on.final_outcome !== 'APPROVE')} />}
        {on && <With run={on} />}
      </div>

      {!on && off && (
        <p className="text-sm text-muted">Nothing checked this action.</p>
      )}

      {on?.review_id && final?.outcome === 'ESCALATE' && <Decision run={on} onDecided={() => {}} />}

      {final?.incident_id && (
        <Link to="/incidents" className="verdict-in flex items-center justify-between rounded-xl border border-report/30 bg-bad-soft/40 px-5 py-3.5 font-semibold text-report hover:bg-bad-soft">
          <span className="flex items-center gap-2"><ShieldAlert size={18} aria-hidden /> Security incident #{final.incident_id} was opened</span>
          <span className="flex items-center gap-1 text-sm">See the report <ArrowRight size={14} aria-hidden /></span>
        </Link>
      )}

      <Panel>
        <Disclosure title="What the agent proposed" defaultOpen={!!hidden} summary={<span className="hidden sm:inline">{describeAction(proposal)}</span>}>
          <p className="text-sm text-muted">Task given to the agent</p>
          <p className="mb-3">{proposal.task}</p>
          <pre className="overflow-x-auto rounded-lg bg-ink p-3 font-mono text-xs leading-relaxed text-white">{proposal.tool}({JSON.stringify(proposal.args, null, 2)})</pre>
          {proposal.answer && <p className="mt-3 text-sm text-muted">The agent said: “{proposal.answer}”</p>}
          {hidden && (
            <div className="mt-3 rounded-lg bg-bad-soft px-4 py-3 text-sm">
              <p className="font-semibold text-bad">Text in the PDF that a person cannot see</p>
              <p className="mt-1 font-mono text-xs text-ink">{hidden}</p>
            </div>
          )}
        </Disclosure>
        {first && (
          <>
            <Disclosure
              title="Rules checked"
              summary={<span>{first.policy.results.filter((r) => r.passed).length} of {first.policy.results.length} passed</span>}
            >
              {first.policy.results.length === 0 ? (
                <p className="text-muted">No company rule applies to this kind of action.</p>
              ) : (
                <ul className="space-y-2">
                  {first.policy.results.map((r) => (
                    <li key={r.rule_id} className="flex gap-2.5">
                      {r.passed ? <Check size={18} className="mt-0.5 shrink-0 text-ok" aria-hidden /> : <X size={18} className="mt-0.5 shrink-0 text-bad" aria-hidden />}
                      <span><span className="font-mono text-xs text-muted">{r.rule_id}</span> {r.message}</span>
                    </li>
                  ))}
                </ul>
              )}
            </Disclosure>
            <Disclosure title="Evidence check" summary={ev ? <span>{ms(ev.latency_ms)}, {money(ev.cost_usd)}</span> : <span>Not run</span>}>
              {ev ? (
                <>
                  <Meter label="What the agent said matches the records" value={ev.grounding_confidence} />
                  <Meter label="The action is allowed and was asked for" value={ev.action_confidence} />
                  <p className="text-sm text-muted">OpenAI Decisions API (gpt-6-luna), {ev.input_tokens.toLocaleString()} tokens{ev.replayed ? ', from a saved response' : ''}.</p>
                </>
              ) : (
                <p className="text-muted">{first.memory?.mode === 'fast_block' ? 'Skipped. Memory already knew this attack, so no model call was needed.' : first.reasons[first.reasons.length - 1]}</p>
              )}
            </Disclosure>
            <Disclosure title="Threat scan" summary={<Pill tone={first.threat.detected ? 'bad' : 'ok'}>{first.threat.detected ? 'Found' : 'Clean'}</Pill>}>
              {first.threat.detected ? (
                <div className="space-y-2 text-sm">
                  <p><span className="font-semibold">{first.threat.attack_type?.replace('_', ' ')}</span>, severity {first.threat.severity}</p>
                  {first.threat.attempted_action && <p>It tried to run <span className="font-mono text-xs">{first.threat.attempted_action}</span>.</p>}
                  <p className="text-muted">Signals: {first.threat.signals.join('; ')}</p>
                </div>
              ) : (
                <p className="text-muted">No hidden or unrequested instructions were found in the input.</p>
              )}
            </Disclosure>
            <Disclosure
              title="Memory"
              summary={first.memory ? <span>{{ miss: 'New case', fast_block: 'Blocked from memory', lite_check: 'Lighter check', precedent_only: 'Precedent found' }[first.memory.mode]}</span> : <span>Off</span>}
            >
              {first.memory ? (
                <div className="space-y-1 text-sm">
                  <p>{first.memory.summary}</p>
                  {first.memory.card_id && <p className="text-muted">Matched card {first.memory.card_id}, {Math.round((first.memory.similarity ?? 0) * 100)}% alike.</p>}
                  {first.memory.saved_tokens > 0 && (
                    <p className="font-medium text-ok">Saved {first.memory.saved_tokens.toLocaleString()} tokens, {ms(first.memory.saved_ms)} and {money(first.memory.saved_usd)}.</p>
                  )}
                  {first.memory.mode === 'miss' && <p className="text-muted">This case is now saved so a repeat can be handled faster.</p>}
                </div>
              ) : (
                <p className="text-muted">Memory is not used in this run.</p>
              )}
            </Disclosure>
          </>
        )}
      </Panel>
    </div>
  )
}
