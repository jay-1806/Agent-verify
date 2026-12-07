import { useEffect, useState } from 'react'
import { api, type AuditEntry } from '../api'
import { Card, Empty, PageTitle } from '../ui'

export default function AuditPage() {
  const [entries, setEntries] = useState<AuditEntry[]>([])
  const [chain, setChain] = useState<{ ok: boolean; entries: number; broken_at: number | null } | null>(null)

  useEffect(() => {
    api.audit().then((e) => setEntries([...e].reverse()))
    api.auditVerify().then(setChain)
  }, [])

  return (
    <>
      <PageTitle title="Audit log" hint="Every decision is logged. Each entry includes the hash of the one before it, so edits are detectable." />
      {chain && (
        <p className={`mb-4 rounded-lg p-3 text-sm font-medium ${chain.ok ? 'bg-emerald-50 text-emerald-800' : 'bg-red-50 text-red-800'}`}>
          {chain.ok ? `Chain verified: ${chain.entries} entries, none altered.` : `Chain BROKEN at entry #${chain.broken_at}.`}
        </p>
      )}
      {entries.length === 0 && <Empty>No entries yet.</Empty>}
      <Card>
        <ul className="divide-y divide-slate-100">
          {entries.map((e) => (
            <li key={e.id} className="py-2 text-sm">
              <div className="flex flex-wrap items-center gap-2">
                <span className="font-mono text-xs text-slate-400">#{e.id}</span>
                <span className="rounded bg-slate-100 px-2 py-0.5 text-xs font-semibold">{e.event}</span>
                <span className="text-xs text-slate-500">run {e.run_id} · {new Date(e.ts).toLocaleTimeString()}</span>
                <span className="ml-auto font-mono text-xs text-slate-400">{e.hash.slice(0, 10)}</span>
              </div>
              <p className="mt-1 truncate text-xs text-slate-600">{JSON.stringify(e.payload).slice(0, 220)}</p>
            </li>
          ))}
        </ul>
      </Card>
    </>
  )
}
