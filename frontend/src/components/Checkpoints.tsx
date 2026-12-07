import { AlertTriangle, Check, Minus, X } from 'lucide-react'
import type { Outcome } from '../api'
import type { Stage } from '../explain'
import { cx, OUTCOME } from '../ui'

const IDLE: { name: string; help: string }[] = [
  { name: 'Memory', help: 'Seen this before?' },
  { name: 'Rules', help: 'Company limits' },
  { name: 'Threat scan', help: 'Hidden instructions' },
  { name: 'Evidence', help: 'Do the facts match?' },
  { name: 'Decision', help: 'Approve, hold or block' },
]

interface Props {
  stages: Stage[] | null
  revealed: number
  activeIndex: number | null
  finalOutcome?: Outcome
}

export function Checkpoints({ stages, revealed, activeIndex, finalOutcome }: Props) {
  const items = stages ?? IDLE.map((i) => ({ id: i.name, name: i.name, state: 'idle' as const, caption: i.help }))
  return (
    <ol className="flex items-start" aria-label="Checks Agent Verify runs, in order">
      {items.map((s, i) => {
        const shown = stages ? i < revealed : false
        const state = shown ? s.state : 'idle'
        const isDecision = i === items.length - 1
        const decisionColor = isDecision && shown && finalOutcome ? OUTCOME[finalOutcome].solid : null
        const color =
          decisionColor ??
          (state === 'ok' ? 'bg-ok' : state === 'flag' ? 'bg-warn' : state === 'stop' ? 'bg-bad' : state === 'skip' ? 'bg-faint' : 'bg-line-strong')
        const Icon = state === 'ok' ? Check : state === 'flag' ? AlertTriangle : state === 'stop' ? X : Minus
        const caption = shown || !stages ? s.caption : ' '
        return (
          <li key={s.id} className="relative flex min-w-0 flex-1 flex-col items-center text-center">
            {i > 0 && (
              <span
                aria-hidden
                className={cx('absolute left-0 top-5 h-0.5 w-1/2 -translate-y-1/2 transition-colors duration-300', shown ? 'bg-line-strong' : 'bg-line')}
              />
            )}
            {i < items.length - 1 && (
              <span
                aria-hidden
                className={cx('absolute right-0 top-5 h-0.5 w-1/2 -translate-y-1/2 transition-colors duration-300', shown && i + 1 < revealed ? 'bg-line-strong' : 'bg-line')}
              />
            )}
            <span
              key={`${s.id}-${state}`}
              className={cx(
                'relative z-10 flex h-10 w-10 items-center justify-center rounded-full text-white transition-colors',
                color,
                shown && 'node-settle',
                activeIndex === i && !stages && 'node-active bg-brand',
              )}
            >
              {state !== 'idle' && <Icon size={18} strokeWidth={2.5} aria-hidden />}
              {state === 'idle' && activeIndex === i && <span className="h-2 w-2 rounded-full bg-white" />}
            </span>
            <span className="mt-2 text-sm font-semibold">{s.name}</span>
            <span className="mt-0.5 min-h-10 px-1 text-sm leading-snug text-muted">{caption}</span>
          </li>
        )
      })}
    </ol>
  )
}
