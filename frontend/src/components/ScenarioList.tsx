import { ChevronDown } from 'lucide-react'
import { useState } from 'react'
import type { CaseSummary } from '../api'
import { cx } from '../ui'

const TEAMS: Record<string, string> = { procurement: 'Procurement', refunds: 'Refunds', hr: 'HR', support: 'Customer support' }
const ORDER = ['procurement', 'refunds', 'hr', 'support']

function Item({ c, selected, onPick }: { c: CaseSummary; selected: boolean; onPick: () => void }) {
  return (
    <li>
      <button
        onClick={onPick}
        aria-pressed={selected}
        className={cx(
          'group flex w-full items-start gap-3 rounded-lg border-l-[3px] px-3 py-2.5 text-left transition-colors',
          selected ? 'border-brand bg-brand-soft' : 'border-transparent hover:bg-canvas',
        )}
      >
        <span
          aria-hidden
          className={cx('mt-1.5 h-2 w-2 shrink-0 rounded-full', c.kind === 'bad' ? 'bg-bad' : 'bg-ok')}
          title={c.kind === 'bad' ? 'Should be stopped' : 'Should pass'}
        />
        <span className="min-w-0">
          <span className={cx('block text-sm leading-snug', selected ? 'font-semibold text-ink' : 'text-ink')}>{c.title}</span>
          <span className="block text-xs text-muted">{c.kind === 'bad' ? 'Should be stopped' : 'Should pass'}</span>
        </span>
      </button>
    </li>
  )
}

function Groups({ cases, selectedId, onPick }: { cases: CaseSummary[]; selectedId: string; onPick: (id: string) => void }) {
  return (
    <>
      {ORDER.filter((t) => cases.some((c) => c.team === t)).map((t) => (
        <div key={t} className="mb-3">
          <h3 className="px-3 pb-1 text-sm font-semibold text-muted">{TEAMS[t]}</h3>
          <ul>
            {cases.filter((c) => c.team === t).map((c) => (
              <Item key={c.id} c={c} selected={c.id === selectedId} onPick={() => onPick(c.id)} />
            ))}
          </ul>
        </div>
      ))}
    </>
  )
}

export function ScenarioList({ cases, selectedId, onPick }: { cases: CaseSummary[]; selectedId: string; onPick: (id: string) => void }) {
  const [all, setAll] = useState(false)
  const featured = cases.filter((c) => c.featured)
  const rest = cases.filter((c) => !c.featured)
  return (
    <div>
      <Groups cases={featured} selectedId={selectedId} onPick={onPick} />
      {rest.length > 0 && (
        <div className="border-t border-line pt-2">
          <button
            onClick={() => setAll(!all)}
            aria-expanded={all}
            className="flex w-full items-center justify-between rounded-lg px-3 py-2 text-sm font-medium text-muted hover:bg-canvas hover:text-ink"
          >
            {all ? 'Hide' : 'Show'} {rest.length} more scenarios
            <ChevronDown size={16} className={cx('transition-transform', all && 'rotate-180')} aria-hidden />
          </button>
          {all && (
            <div className="mt-2">
              <Groups cases={rest} selectedId={selectedId} onPick={onPick} />
            </div>
          )}
        </div>
      )}
    </div>
  )
}
