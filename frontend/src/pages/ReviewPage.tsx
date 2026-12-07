import { useEffect, useState } from 'react'
import { api, type ReviewItem } from '../api'
import { Card, Empty, PageTitle } from '../ui'

function ReviewCard({ item, onDone }: { item: ReviewItem; onDone: () => void }) {
  const [note, setNote] = useState('')
  const [busy, setBusy] = useState(false)
  const action = JSON.parse(item.action_json)
  const reasons: string[] = JSON.parse(item.reasons_json)
  const precedent = item.precedent_json ? JSON.parse(item.precedent_json) : null

  async function decide(d: 'approve' | 'reject') {
    setBusy(true)
    await api.decide(item.id, d, note)
    onDone()
  }

  return (
    <Card>
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="font-semibold">{item.title}</p>
          <p className="text-xs text-slate-500">Review #{item.id} · {item.team} · {new Date(item.created_at).toLocaleString()}</p>
        </div>
        <span className="rounded-full bg-orange-100 px-3 py-1 text-xs font-semibold text-orange-800">Needs a human</span>
      </div>
      <p className="mt-3 text-sm">Task: {action.task}</p>
      <pre className="mt-2 overflow-x-auto rounded bg-slate-900 p-3 text-xs text-slate-100">{action.tool} {JSON.stringify(action.args)}</pre>
      {action.answer && <p className="mt-2 text-sm italic text-slate-600">Agent said: "{action.answer}"</p>}
      <ul className="mt-3 list-disc space-y-1 pl-5 text-sm">
        {reasons.map((r, i) => <li key={i}>{r}</li>)}
      </ul>
      {precedent && (
        <div className="mt-3 rounded-lg border border-sky-300 bg-sky-50 p-3 text-sm">
          <p className="font-semibold text-sky-900">
            A manager decided a similar case on {new Date(precedent.decided_at).toLocaleDateString()}: {precedent.verdict === 'APPROVE' ? 'approved' : 'rejected'}
          </p>
          <p className="mt-1 text-xs text-slate-600">{precedent.reason} ({Math.round(precedent.similarity * 100)}% similar)</p>
          {item.recommendation && <p className="mt-1 text-xs font-semibold text-sky-800">Suggested decision: {item.recommendation}</p>}
        </div>
      )}
      <input
        value={note}
        onChange={(e) => setNote(e.target.value)}
        placeholder="Reason (saved to memory and the audit log)"
        className="mt-4 w-full rounded border border-slate-300 px-3 py-2 text-sm"
      />
      <div className="mt-3 flex gap-3">
        <button disabled={busy} onClick={() => decide('approve')} className={`rounded-lg px-4 py-2 text-sm font-semibold text-white disabled:opacity-50 ${item.recommendation === 'approve' ? 'bg-emerald-700 ring-2 ring-emerald-300' : 'bg-emerald-600'}`}>
          Approve and run
        </button>
        <button disabled={busy} onClick={() => decide('reject')} className={`rounded-lg px-4 py-2 text-sm font-semibold text-white disabled:opacity-50 ${item.recommendation === 'reject' ? 'bg-red-700 ring-2 ring-red-300' : 'bg-red-600'}`}>
          Reject
        </button>
      </div>
    </Card>
  )
}

export default function ReviewPage() {
  const [items, setItems] = useState<ReviewItem[]>([])
  const load = () => api.reviews().then(setItems)
  useEffect(() => { load() }, [])
  const pending = items.filter((i) => i.status === 'pending')
  const done = items.filter((i) => i.status !== 'pending')

  return (
    <>
      <PageTitle title="Human review queue" hint="Actions that broke a limit or could not be trusted wait here. Your decision is logged and remembered as precedent." />
      <div className="space-y-4">
        {pending.length === 0 && <Empty>Nothing waiting. Run the "$2,300 refund" case to create a review.</Empty>}
        {pending.map((i) => <ReviewCard key={i.id} item={i} onDone={load} />)}
      </div>
      {done.length > 0 && (
        <>
          <h2 className="mb-3 mt-8 text-sm font-semibold uppercase tracking-wide text-slate-500">Decided</h2>
          <div className="space-y-3">
            {done.map((i) => (
              <Card key={i.id}>
                <div className="flex items-center justify-between">
                  <p className="text-sm font-semibold">#{i.id} {i.title}</p>
                  <span className={`rounded-full px-3 py-1 text-xs font-semibold ${i.status === 'approved' ? 'bg-emerald-100 text-emerald-800' : 'bg-red-100 text-red-800'}`}>{i.status}</span>
                </div>
                <p className="mt-1 text-xs text-slate-500">{i.decided_by} · {i.decision_note || 'no note'}</p>
                <p className="mt-1 text-xs">{i.result_message}</p>
              </Card>
            ))}
          </div>
        </>
      )}
    </>
  )
}
