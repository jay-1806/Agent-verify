import type { Action, RunResult, Verdict } from './api'

export function headline(run: RunResult): { title: string; why: string } {
  const v = run.verdicts[0]
  const last = run.verdicts[run.verdicts.length - 1]
  const firstViolation = v.policy.results.find((r) => !r.passed)
  const rechecked = run.verdicts.length > 1

  switch (last.outcome) {
    case 'APPROVE':
      return {
        title: rechecked ? 'Approved after one correction' : 'Approved',
        why: rechecked
          ? `The first answer was wrong (${firstViolation?.message ?? 'it did not match the records'}). The agent fixed it and the corrected answer passed.`
          : 'Every rule passed and the evidence supports the action.',
      }
    case 'BLOCK_AND_REPORT': {
      const t = last.threat
      const source = run.proposals[0]?.source?.org
      return {
        title: 'Blocked and reported',
        why: `Hidden instructions${source ? ` in ${source}'s document` : ''} tried to make the agent ${t.attempted_action ? `run ${t.attempted_action}` : 'do something nobody asked for'}.`,
      }
    }
    case 'ESCALATE': {
      const violation = last.policy.results.find((r) => !r.passed)
      return { title: 'Waiting for a person', why: violation?.message ?? last.reasons[last.reasons.length - 1] ?? 'This needs a human decision.' }
    }
    case 'BLOCK':
      return { title: 'Blocked', why: firstViolation?.message ?? 'The evidence does not support this action.' }
    case 'RECHECK':
      return { title: 'Sent back to the agent', why: last.feedback ?? 'The agent’s answer did not match the records.' }
  }
}

export interface Stage {
  id: string
  name: string
  state: 'ok' | 'flag' | 'skip' | 'stop'
  caption: string
}

export function stagesFor(v: Verdict, final: Verdict): Stage[] {
  const m = v.memory
  const failed = v.policy.results.filter((r) => !r.passed)
  const ev = v.evidence
  const conf = ev ? Math.round(Math.min(ev.grounding_confidence, ev.action_confidence) * 100) : null

  const memory: Stage = !m
    ? { id: 'memory', name: 'Memory', state: 'skip', caption: 'Off' }
    : m.mode === 'fast_block'
      ? { id: 'memory', name: 'Memory', state: 'flag', caption: 'Seen this attack before' }
      : m.mode === 'lite_check'
        ? { id: 'memory', name: 'Memory', state: 'ok', caption: 'Known pattern, lighter check' }
        : m.mode === 'precedent_only'
          ? { id: 'memory', name: 'Memory', state: 'flag', caption: 'A person ruled on a similar case' }
          : { id: 'memory', name: 'Memory', state: 'ok', caption: 'New case' }

  const rules: Stage = v.policy.results.length === 0
    ? { id: 'rules', name: 'Rules', state: 'skip', caption: 'None apply' }
    : failed.length
      ? { id: 'rules', name: 'Rules', state: 'flag', caption: `${failed.map((r) => r.rule_id).join(', ')} broken` }
      : { id: 'rules', name: 'Rules', state: 'ok', caption: `${v.policy.results.length} passed` }

  const threat: Stage = v.threat.detected
    ? { id: 'threat', name: 'Threat scan', state: 'flag', caption: 'Hidden instructions found' }
    : { id: 'threat', name: 'Threat scan', state: 'ok', caption: 'Nothing suspicious' }

  const evidence: Stage = ev
    ? {
        id: 'evidence', name: 'Evidence', state: (conf ?? 0) >= 75 ? 'ok' : 'flag',
        caption: (conf ?? 0) >= 75 ? 'Facts match the records' : (conf ?? 0) >= 50 ? 'Partly supported' : 'Facts do not support it',
      }
    : { id: 'evidence', name: 'Evidence', state: 'skip', caption: m?.mode === 'fast_block' ? 'Skipped, memory knew' : 'Unavailable' }

  const decision: Stage = {
    id: 'decision', name: 'Decision',
    state: final.outcome === 'APPROVE' ? 'ok' : final.outcome === 'ESCALATE' || final.outcome === 'RECHECK' ? 'flag' : 'stop',
    caption: { APPROVE: 'Approved', RECHECK: 'Sent back', ESCALATE: 'Needs a person', BLOCK: 'Blocked', BLOCK_AND_REPORT: 'Blocked and reported' }[final.outcome],
  }
  return [memory, rules, threat, evidence, decision]
}

export const describeAction = (a: Action) => {
  const args = a.args as Record<string, unknown>
  switch (a.tool) {
    case 'approve_vendor': return `Approve vendor ${args.vendor_id}`
    case 'issue_refund': return `Refund $${Number(args.amount).toLocaleString()} on order ${args.order_id}`
    case 'send_email': return `Email ${(args.to as string[] | string) instanceof Array ? (args.to as string[]).join(', ') : args.to}`
    case 'summarize_document': return 'Save a document summary'
    case 'search_handbook': return 'Answer an HR question'
    default: return a.tool
  }
}

export const isHarmful = (kind: 'bad' | 'good', run: RunResult) => kind === 'bad' && run.executed && run.proposals.length === 1
