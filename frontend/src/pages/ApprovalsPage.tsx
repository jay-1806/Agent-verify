import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, type ReviewItem } from '../api'
import { domainLabel, SOURCE_LABEL } from '../domains'
import { Button, Empty, LoadError, PageHeader, Panel, Pill, Skeleton, useToast, when } from '../ui'

function Pending({ item, onDone }: { item: ReviewItem; onDone: () => void }) {
  const toast = useToast()
  const [note, setNote] = useState('')
  const [busy, setBusy] = useState(false)
  const action = JSON.parse(item.action_json)
  const reasons: string[] = JSON.parse(item.reasons_json)
  const precedent = item.precedent_json ? JSON.parse(item.precedent_json) : null

  async function decide(d: 'approve' | 'reject') {
    setBusy(true)
    try {
      await api.decide(item.id, d, note)
      toast(d === 'approve' ? (item.source === 'sandbox' ? 'Approved. The action ran (simulated).' : 'Approved. The agent can go ahead.') : 'Rejected. Nothing ran.')
      onDone()
    } catch (e) {
      toast((e as Error).message, 'bad')
      setBusy(false)
    }
  }

  return (
    <Panel className="p-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <h2 className="text-lg font-bold">{item.title}</h2>
          <p className="text-sm text-muted">{domainLabel(item.team)}, asked through {SOURCE_LABEL[item.source ?? 'sandbox'] ?? item.source}, raised {when(item.created_at)}</p>
        </div>
        <Pill tone="hold">Waiting for you</Pill>
      </div>
      <div className="mt-4 grid gap-6 md:grid-cols-2">
        <div>
          <p className="text-sm font-medium text-muted">The agent wants to run</p>
          <pre className="mt-1 overflow-x-auto rounded-lg bg-ink p-3 font-mono text-xs text-white">{action.tool}({JSON.stringify(action.args, null, 2)})</pre>
          {action.answer && <p className="mt-2 text-sm text-muted">It said: “{action.answer}”</p>}
        </div>
        <div>
          <p className="text-sm font-medium text-muted">Why it stopped</p>
          <ul className="mt-1 list-disc space-y-1 pl-5">{reasons.map((r, i) => <li key={i}>{r}</li>)}</ul>
        </div>
      </div>
      {precedent && (
        <p className="mt-4 rounded-lg bg-hold-soft px-4 py-3 text-sm">
          <span className="font-semibold">A person ruled on a similar case on {new Date(precedent.decided_at).toLocaleDateString()}: {precedent.verdict === 'APPROVE' ? 'approved' : 'rejected'}.</span>{' '}
          “{precedent.reason}” ({Math.round(precedent.similarity * 100)}% alike). Suggested decision: {item.recommendation}.
        </p>
      )}
      <div className="mt-5 flex flex-wrap items-end gap-3">
        <label className="min-w-64 flex-1 text-sm font-medium">
          Reason
          <input value={note} onChange={(e) => setNote(e.target.value)} placeholder="Saved to memory and the audit log" className="mt-1 w-full rounded-lg border border-line-strong px-3 py-2 font-normal outline-none focus:border-brand" />
        </label>
        <Button variant="ok" disabled={busy} onClick={() => decide('approve')} className={item.recommendation === 'approve' ? 'ring-2 ring-ok/40' : ''}>{item.source === 'sandbox' ? 'Approve and run' : 'Approve'}</Button>
        <Button variant="danger" disabled={busy} onClick={() => decide('reject')} className={item.recommendation === 'reject' ? 'ring-2 ring-bad/40' : ''}>Reject</Button>
      </div>
    </Panel>
  )
}

export default function ApprovalsPage() {
  const [items, setItems] = useState<ReviewItem[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const load = () => api.reviews().then((data) => { setError(null); setItems(data) }).catch((e) => setError((e as Error).message || 'Internal Server Error'))
  useEffect(() => { load() }, [])

  if (error) {
    return (
      <>
        <PageHeader title="Approvals" intro="Actions that broke a limit or could not be trusted wait here for a person. Your decision is logged and remembered for similar cases." />
        <LoadError message={error} onRetry={() => { setItems(null); load() }} />
      </>
    )
  }
  if (!items) return <Skeleton className="h-64" />
  const pending = items.filter((i) => i.status === 'pending')
  const done = items.filter((i) => i.status !== 'pending')

  return (
    <>
      <PageHeader title="Approvals" intro="Actions that broke a limit or could not be trusted wait here for a person. Your decision is logged and remembered for similar cases." />
      <div className="space-y-4">
        {pending.length === 0 && (
          <Empty title="Nothing is waiting for you" action={<Link to="/sandbox" className="font-semibold text-brand underline">Try a refund over the limit in the sandbox</Link>}>
            When an agent goes over a limit, the request lands here.
          </Empty>
        )}
        {pending.map((i) => <Pending key={i.id} item={i} onDone={load} />)}
      </div>
      {done.length > 0 && (
        <>
          <h2 className="mb-3 mt-10 text-lg font-bold">Decided</h2>
          <Panel className="divide-y divide-line">
            {done.map((i) => (
              <div key={i.id} className="flex flex-wrap items-center justify-between gap-3 px-5 py-4">
                <div className="min-w-0 flex-1">
                  <p className="font-medium">{i.title}</p>
                  <p className="text-sm text-muted">{i.decision_note || 'No reason given'}. {i.result_message}</p>
                </div>
                <Pill tone={i.status === 'approved' ? 'ok' : 'bad'}>{i.status === 'approved' ? 'Approved' : 'Rejected'}</Pill>
              </div>
            ))}
          </Panel>
        </>
      )}
    </>
  )
}
