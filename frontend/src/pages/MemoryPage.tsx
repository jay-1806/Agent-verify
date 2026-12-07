import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, type Card as CardT, type MemoryStats } from '../api'
import { Empty, PageHeader, Panel, Pill, Skeleton, Stat, money, ms, when } from '../ui'

export default function MemoryPage({ embedded = false }: { embedded?: boolean }) {
  const [cards, setCards] = useState<CardT[] | null>(null)
  const [stats, setStats] = useState<MemoryStats | null>(null)
  useEffect(() => {
    api.cards().then(setCards)
    api.memoryStats().then(setStats)
  }, [])

  if (!cards || !stats) return <Skeleton className="h-64" />
  return (
    <>
      {embedded ? (
        <p className="mb-5 max-w-3xl text-muted">Agent Verify remembers past cases as short cards. Memory can make blocking faster and checks cheaper, but it never approves anything on its own. Rules always run.</p>
      ) : (
        <PageHeader title="Case memory" intro="Agent Verify remembers past cases as short cards. Memory can make blocking faster and checks cheaper, but it never approves anything on its own. Rules always run." />
      )}
      <Panel className="mb-6 grid grid-cols-2 gap-6 p-6 md:grid-cols-5">
        <Stat value={stats.cards} label="Cards saved" />
        <Stat value={`${Math.round(stats.hit_rate * 100)}%`} label="Reused" note={`${stats.hits} of ${stats.lookups} lookups`} />
        <Stat value={stats.saved_tokens.toLocaleString()} label="Tokens saved" />
        <Stat value={ms(stats.saved_ms)} label="Time saved" />
        <Stat value={money(stats.saved_usd)} label="Money saved" />
      </Panel>
      {cards.length === 0 ? (
        <Empty title="Memory is empty" action={<Link to="/sandbox" className="font-semibold text-brand underline">Try the sandbox</Link>}>
          Every checked case becomes a card, so a repeat can be handled faster.
        </Empty>
      ) : (
        <Panel className="divide-y divide-line">
          {cards.map((c) => (
            <article key={c.id} className="flex flex-wrap items-start justify-between gap-4 px-6 py-4">
              <div className="min-w-0 flex-1">
                <p className="font-medium">{c.summary}</p>
                <p className="mt-1 text-sm text-muted">
                  {c.team} team, saved {when(c.created_at)}, decided by {c.decided_by === 'human' ? 'a person' : 'the system'}
                  {c.times_matched > 0 && `, reused ${c.times_matched} time${c.times_matched === 1 ? '' : 's'}`}
                </p>
                {c.reason && <p className="mt-1 text-sm text-muted">{c.reason}</p>}
              </div>
              <Pill tone={c.verdict === 'APPROVE' ? 'ok' : 'bad'}>{c.verdict === 'APPROVE' ? 'Approved' : c.verdict === 'BLOCK_AND_REPORT' ? 'Blocked and reported' : 'Blocked'}</Pill>
            </article>
          ))}
        </Panel>
      )}
    </>
  )
}
