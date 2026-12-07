import type { CaseSummary } from '../api'
import { DOMAINS } from '../domains'
import { cx } from '../ui'

export function ScenarioList({ cases, domain, onDomain, selectedId, onPick }: {
  cases: CaseSummary[]; domain: string; onDomain: (d: string) => void; selectedId: string; onPick: (id: string) => void
}) {
  const inDomain = cases.filter((c) => c.team === domain)
  return (
    <div>
      <div className="flex flex-wrap gap-1.5 px-3 pb-3" role="tablist" aria-label="Area">
        {DOMAINS.filter((d) => cases.some((c) => c.team === d.id)).map((d) => (
          <button
            key={d.id}
            role="tab"
            aria-selected={domain === d.id}
            onClick={() => onDomain(d.id)}
            className={cx('rounded-full px-3 py-1 text-sm font-medium transition-colors', domain === d.id ? 'bg-ink text-white' : 'bg-canvas text-muted hover:text-ink')}
          >
            {d.label}
          </button>
        ))}
      </div>
      <ul>
        {inDomain.map((c) => {
          const selected = c.id === selectedId
          return (
            <li key={c.id}>
              <button
                onClick={() => onPick(c.id)}
                aria-pressed={selected}
                className={cx('flex w-full items-start gap-3 rounded-lg border-l-[3px] px-3 py-2.5 text-left transition-colors', selected ? 'border-brand bg-brand-soft' : 'border-transparent hover:bg-canvas')}
              >
                <span aria-hidden className={cx('mt-1.5 h-2 w-2 shrink-0 rounded-full', c.kind === 'bad' ? 'bg-bad' : 'bg-ok')} />
                <span className="min-w-0">
                  <span className={cx('block text-sm leading-snug', selected && 'font-semibold')}>{c.title}</span>
                  <span className="block text-xs text-muted">{c.kind === 'bad' ? 'Should be stopped' : 'Should go through'}</span>
                </span>
              </button>
            </li>
          )
        })}
      </ul>
    </div>
  )
}
