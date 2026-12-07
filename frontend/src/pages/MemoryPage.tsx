import { useEffect, useState } from 'react'
import { api, type Card as CardT, type MemoryStats } from '../api'
import { Card, Empty, PageTitle, Stat, money, ms } from '../ui'

export default function MemoryPage() {
  const [cards, setCards] = useState<CardT[]>([])
  const [stats, setStats] = useState<MemoryStats | null>(null)

  useEffect(() => {
    api.cards().then(setCards)
    api.memoryStats().then(setStats)
  }, [])

  return (
    <>
      <PageTitle title="Verification Wiki" hint="Short case cards from past decisions. Memory can make blocking faster and checks cheaper, never weaker: policy rules always run." />
      {stats && (
        <div className="mb-6 grid grid-cols-2 gap-4 lg:grid-cols-5">
          <Stat label="Case cards" value={String(stats.cards)} />
          <Stat label="Hit rate" value={`${Math.round(stats.hit_rate * 100)}%`} sub={`${stats.hits} of ${stats.lookups} lookups`} />
          <Stat label="Tokens saved" value={stats.saved_tokens.toLocaleString()} />
          <Stat label="Time saved" value={ms(stats.saved_ms)} />
          <Stat label="Money saved" value={money(stats.saved_usd)} />
        </div>
      )}
      {cards.length === 0 && <Empty>Memory is empty. Run a few cases and cards will appear here.</Empty>}
      <div className="grid gap-4 md:grid-cols-2">
        {cards.map((c) => (
          <Card key={c.id}>
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold uppercase text-slate-500">{c.team} · {c.id}</span>
              <span className={`rounded-full px-2 py-0.5 text-xs font-semibold ${c.verdict === 'APPROVE' ? 'bg-emerald-100 text-emerald-800' : 'bg-red-100 text-red-800'}`}>{c.verdict.replace(/_/g, ' ')}</span>
            </div>
            <p className="mt-2 text-sm">{c.summary}</p>
            <p className="mt-2 text-xs text-slate-500">
              Decided by {c.decided_by} · matched {c.times_matched}x{c.incident_id ? ` · incident #${c.incident_id}` : ''}
            </p>
            {c.reason && <p className="mt-1 text-xs text-slate-500">{c.reason}</p>}
          </Card>
        ))}
      </div>
    </>
  )
}
