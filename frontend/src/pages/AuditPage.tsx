import { CheckCircle2, ShieldAlert } from 'lucide-react'
import { useEffect, useState } from 'react'
import { api, type AuditEntry } from '../api'
import { Callout, cx, Empty, PageHeader, Panel, Skeleton } from '../ui'

const LABEL: Record<string, string> = {
  proposed: 'Agent proposed an action', verdict: 'Agent Verify decided', executed: 'Action ran after approval', executed_unchecked: 'Action ran with no checks',
  withheld: 'Action was held back', rechecked: 'Agent corrected its answer', incident: 'Security incident opened', review_opened: 'Sent to the review queue',
  human_decision: 'A person decided', recheck_failed: 'Agent could not correct its answer', demo_reset: 'Demo was reset',
}

export default function AuditPage() {
  const [entries, setEntries] = useState<AuditEntry[] | null>(null)
  const [chain, setChain] = useState<{ ok: boolean; entries: number; broken_at: number | null } | null>(null)
  useEffect(() => {
    api.audit().then((e) => setEntries([...e].reverse()))
    api.auditVerify().then(setChain)
  }, [])

  if (!entries) return <Skeleton className="h-64" />
  return (
    <>
      <PageHeader title="Audit log" intro="Every proposal, decision and human action is recorded. Each entry includes a fingerprint of the one before it, so any edit or deletion shows up." />
      {chain && (
        <div className="mb-5">
          {chain.ok ? (
            <p className="flex items-center gap-2 rounded-lg bg-ok-soft px-4 py-3 font-medium text-ok"><CheckCircle2 size={18} aria-hidden /> Chain verified: {chain.entries} entries, none altered.</p>
          ) : (
            <Callout tone="bad"><ShieldAlert size={14} className="mr-1 inline" aria-hidden />The chain is broken at entry #{chain.broken_at}. Something was changed.</Callout>
          )}
        </div>
      )}
      {entries.length === 0 ? (
        <Empty title="Nothing logged yet">Run a scenario and every step will show up here.</Empty>
      ) : (
        <Panel className="divide-y divide-line">
          {entries.map((e) => (
            <details key={e.id} className="group px-5 py-3">
              <summary className="flex cursor-pointer list-none flex-wrap items-center gap-x-4 gap-y-1">
                <span className="w-12 font-mono text-xs text-faint">#{e.id}</span>
                <span className={cx('font-medium', e.event === 'incident' && 'text-report')}>{LABEL[e.event] ?? e.event}</span>
                <span className="text-sm text-muted">{new Date(e.ts).toLocaleTimeString()}</span>
                <span className="ml-auto font-mono text-xs text-faint">{e.hash.slice(0, 10)}</span>
              </summary>
              <pre className="mt-3 overflow-x-auto rounded-lg bg-canvas p-3 font-mono text-xs">{JSON.stringify(e.payload, null, 2)}</pre>
            </details>
          ))}
        </Panel>
      )}
    </>
  )
}
