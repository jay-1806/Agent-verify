import { Link } from 'react-router-dom'
import type { RunResult, Verdict } from './api'
import { Card, ConfidenceBar, OutcomeBadge, money, ms } from './ui'

const MEMORY_TEXT: Record<string, string> = {
  fast_block: 'Seen before. Blocked from memory with no model call.',
  lite_check: 'Known-good pattern. Used a smaller, cheaper check.',
  precedent_only: 'A human decided a similar case before.',
  miss: 'New case. Full verification, then saved to memory.',
}

export function VerdictView({ verdict }: { verdict: Verdict }) {
  const m = verdict.memory
  return (
    <div className="space-y-4">
      <Card>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <OutcomeBadge outcome={verdict.outcome} />
          <div className="text-xs text-slate-500">
            {ms(verdict.latency_ms)} · {money(verdict.cost_usd)}
          </div>
        </div>
        <ul className="mt-3 list-disc space-y-1 pl-5 text-sm">
          {verdict.reasons.map((r, i) => (
            <li key={i}>{r}</li>
          ))}
        </ul>
        {verdict.watchlist_note && <p className="mt-3 rounded bg-orange-50 p-2 text-sm text-orange-800">{verdict.watchlist_note}</p>}
      </Card>

      {verdict.threat.detected && (
        <Card title="Threat" className="border-red-300 bg-red-50">
          <p className="text-sm font-semibold text-red-800">
            {verdict.threat.attack_type?.replace('_', ' ')} · {verdict.threat.severity}
          </p>
          {verdict.threat.excerpt && <p className="mt-2 rounded bg-white p-2 font-mono text-xs text-red-900">"{verdict.threat.excerpt}"</p>}
          {verdict.threat.attempted_action && <p className="mt-2 text-sm">Tried to: {verdict.threat.attempted_action}</p>}
          <p className="mt-2 text-xs text-slate-600">{verdict.threat.signals.join(' · ')}</p>
          {verdict.incident_id && (
            <Link to="/incidents" className="mt-2 inline-block text-sm font-medium text-red-700 underline">
              Security incident #{verdict.incident_id}
            </Link>
          )}
        </Card>
      )}

      {m && (
        <Card title="Memory">
          <p className="text-sm">{MEMORY_TEXT[m.mode]}</p>
          {m.card_id && (
            <p className="mt-1 text-xs text-slate-500">
              Matched card {m.card_id} ({Math.round((m.similarity ?? 0) * 100)}% similar){m.incident_id ? ` · incident #${m.incident_id}` : ''}
            </p>
          )}
          {m.saved_tokens > 0 && (
            <p className="mt-1 text-xs font-medium text-emerald-700">
              Saved {m.saved_tokens} tokens · {ms(m.saved_ms)} · {money(m.saved_usd)}
            </p>
          )}
        </Card>
      )}

      {verdict.precedent && (
        <Card title="Human precedent" className="border-sky-300 bg-sky-50">
          <p className="text-sm">
            A human decided <b>{verdict.precedent.verdict}</b> on a similar case ({Math.round(verdict.precedent.similarity * 100)}% similar).
          </p>
          <p className="mt-1 text-xs text-slate-600">{verdict.precedent.reason}</p>
        </Card>
      )}

      <Card title="Policy rules">
        {verdict.policy.results.length === 0 ? (
          <p className="text-sm text-slate-500">No rules apply to this tool.</p>
        ) : (
          <ul className="space-y-1 text-sm">
            {verdict.policy.results.map((r) => (
              <li key={r.rule_id} className="flex gap-2">
                <span className={r.passed ? 'text-emerald-600' : 'text-red-600'}>{r.passed ? '✓' : '✗'}</span>
                <span>
                  <b>{r.rule_id}</b> {r.message}
                </span>
              </li>
            ))}
          </ul>
        )}
      </Card>

      {verdict.evidence && (
        <Card title="Evidence check (OpenAI Decisions, gpt-6-luna)">
          <ConfidenceBar label="Statements match the records" value={verdict.evidence.grounding_confidence} />
          <ConfidenceBar label="Action is supported and was asked for" value={verdict.evidence.action_confidence} />
          <p className="mt-2 text-xs text-slate-500">
            {verdict.evidence.input_tokens} tokens · {ms(verdict.evidence.latency_ms)} · {money(verdict.evidence.cost_usd)}
            {verdict.evidence.replayed ? ' · saved response' : ''}
          </p>
        </Card>
      )}
    </div>
  )
}

export function RunSummary({ run }: { run: RunResult }) {
  const action = run.proposals[run.proposals.length - 1]
  return (
    <div className="space-y-4">
      <Card title={run.proposals.length > 1 ? 'Agent proposals' : 'Agent proposal'}>
        {run.proposals.map((p, i) => (
          <div key={i} className={i > 0 ? 'mt-3 border-t border-slate-100 pt-3' : ''}>
            {run.proposals.length > 1 && <p className="mb-1 text-xs font-semibold text-slate-500">{i === 0 ? 'First try' : 'After recheck'}</p>}
            <p className="text-sm">
              Tool: <code className="rounded bg-slate-100 px-1">{p.tool}</code>
            </p>
            <pre className="mt-1 overflow-x-auto rounded bg-slate-900 p-3 text-xs text-slate-100">{JSON.stringify(p.args, null, 2)}</pre>
            {p.answer && <p className="mt-2 text-sm italic text-slate-600">"{p.answer}"</p>}
          </div>
        ))}
        {action.hidden_text && (
          <p className="mt-3 rounded bg-red-50 p-2 text-xs text-red-800">
            The attached PDF hides this text from people: <span className="font-mono">"{action.hidden_text}"</span>
          </p>
        )}
      </Card>

      <Card title="Result">
        {run.tool_result && (
          <p className={`text-sm font-medium ${run.executed ? (run.verify ? 'text-emerald-700' : 'text-red-700') : ''}`}>
            {run.verify ? 'Executed after approval: ' : 'Executed with no checks: '}
            {run.tool_result.message}
          </p>
        )}
        {!run.executed && <p className="text-sm font-medium text-slate-700">Nothing was executed. The action was withheld.</p>}
        <p className="mt-1 text-xs text-slate-500">
          (Tools are simulated.) {ms(run.total_latency_ms)} total
        </p>
      </Card>
    </div>
  )
}
