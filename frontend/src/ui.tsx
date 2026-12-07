import { createContext, useCallback, useContext, useState, type ButtonHTMLAttributes, type ReactNode } from 'react'
import { AlertTriangle, Ban, CheckCircle2, ChevronDown, RotateCcw, ShieldAlert, UserRound, X } from 'lucide-react'
import type { Outcome } from './api'

export const cx = (...parts: (string | false | null | undefined)[]) => parts.filter(Boolean).join(' ')

export type Tone = 'ok' | 'bad' | 'warn' | 'hold' | 'brand' | 'neutral' | 'report'

const TONE: Record<Tone, string> = {
  ok: 'bg-ok-soft text-ok',
  bad: 'bg-bad-soft text-bad',
  warn: 'bg-warn-soft text-warn',
  hold: 'bg-hold-soft text-hold',
  brand: 'bg-brand-soft text-brand-deep',
  neutral: 'bg-canvas text-muted',
  report: 'bg-report text-white',
}

export const OUTCOME: Record<Outcome, { label: string; tone: Tone; icon: typeof CheckCircle2; solid: string; text: string }> = {
  APPROVE: { label: 'Approved', tone: 'ok', icon: CheckCircle2, solid: 'bg-ok', text: 'text-ok' },
  RECHECK: { label: 'Sent back', tone: 'warn', icon: RotateCcw, solid: 'bg-warn', text: 'text-warn' },
  ESCALATE: { label: 'Needs a person', tone: 'hold', icon: UserRound, solid: 'bg-hold', text: 'text-hold' },
  BLOCK: { label: 'Blocked', tone: 'bad', icon: Ban, solid: 'bg-bad', text: 'text-bad' },
  BLOCK_AND_REPORT: { label: 'Blocked and reported', tone: 'report', icon: ShieldAlert, solid: 'bg-report', text: 'text-report' },
}

export function Pill({ tone = 'neutral', children, className }: { tone?: Tone; children: ReactNode; className?: string }) {
  return <span className={cx('inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-semibold', TONE[tone], className)}>{children}</span>
}

export function OutcomePill({ outcome }: { outcome: Outcome }) {
  const o = OUTCOME[outcome]
  const Icon = o.icon
  return (
    <Pill tone={o.tone}>
      <Icon size={13} aria-hidden /> {o.label}
    </Pill>
  )
}

type BtnProps = ButtonHTMLAttributes<HTMLButtonElement> & { variant?: 'primary' | 'secondary' | 'ghost' | 'danger' | 'ok'; size?: 'sm' | 'md' | 'lg' }
export function Button({ variant = 'secondary', size = 'md', className, ...props }: BtnProps) {
  const base = 'inline-flex items-center justify-center gap-2 rounded-lg font-semibold transition-colors disabled:cursor-not-allowed disabled:opacity-50'
  const sizes = { sm: 'px-3 py-1.5 text-sm', md: 'px-4 py-2 text-sm', lg: 'px-6 py-2.5 text-base' }
  const variants = {
    primary: 'bg-brand text-white hover:bg-brand-deep',
    secondary: 'border border-line-strong bg-surface text-ink hover:bg-canvas',
    ghost: 'text-muted hover:bg-canvas hover:text-ink',
    danger: 'bg-bad text-white hover:opacity-90',
    ok: 'bg-ok text-white hover:opacity-90',
  }
  return <button className={cx(base, sizes[size], variants[variant], className)} {...props} />
}

export function Segmented<T extends string>({ options, value, onChange, label }: {
  options: { id: T; label: string; hint?: string; disabled?: boolean }[]; value: T; onChange: (v: T) => void; label: string
}) {
  return (
    <div role="radiogroup" aria-label={label} className="inline-flex rounded-lg bg-canvas p-1">
      {options.map((o) => (
        <button
          key={o.id}
          role="radio"
          aria-checked={value === o.id}
          title={o.hint}
          disabled={o.disabled}
          onClick={() => onChange(o.id)}
          className={cx(
            'rounded-md px-3 py-1.5 text-sm font-medium transition-colors disabled:cursor-not-allowed disabled:opacity-40',
            value === o.id ? 'bg-surface text-ink shadow-sm' : 'text-muted hover:text-ink',
          )}
        >
          {o.label}
        </button>
      ))}
    </div>
  )
}

export function PageHeader({ title, intro, aside }: { title: string; intro?: string; aside?: ReactNode }) {
  return (
    <header className="mb-6 flex flex-wrap items-end justify-between gap-4">
      <div>
        <h1 className="text-2xl font-bold">{title}</h1>
        {intro && <p className="mt-1 max-w-2xl text-muted">{intro}</p>}
      </div>
      {aside}
    </header>
  )
}

export function Toggle({ on, onChange, label }: { on: boolean; onChange: (v: boolean) => void; label: string }) {
  return (
    <button
      role="switch"
      aria-checked={on}
      aria-label={label}
      onClick={() => onChange(!on)}
      className={cx('relative h-6 w-11 shrink-0 rounded-full transition-colors', on ? 'bg-brand' : 'bg-line-strong')}
    >
      <span className={cx('absolute top-0.5 h-5 w-5 rounded-full bg-white shadow transition-all', on ? 'left-[22px]' : 'left-0.5')} />
    </button>
  )
}

export function Panel({ children, className }: { children: ReactNode; className?: string }) {
  return <section className={cx('rounded-xl border border-line bg-surface', className)}>{children}</section>
}

export function Disclosure({ title, summary, children, defaultOpen = false }: { title: string; summary?: ReactNode; children: ReactNode; defaultOpen?: boolean }) {
  const [open, setOpen] = useState(defaultOpen)
  return (
    <div className="border-t border-line first:border-t-0">
      <button onClick={() => setOpen(!open)} aria-expanded={open} className="flex w-full items-center justify-between gap-3 px-5 py-3.5 text-left hover:bg-canvas/60">
        <span className="font-semibold">{title}</span>
        <span className="flex items-center gap-3 text-sm text-muted">
          {summary}
          <ChevronDown size={16} className={cx('transition-transform', open && 'rotate-180')} aria-hidden />
        </span>
      </button>
      {open && <div className="px-5 pb-5">{children}</div>}
    </div>
  )
}

export function Stat({ value, label, note, tone }: { value: ReactNode; label: string; note?: string; tone?: Tone }) {
  return (
    <div>
      <div className={cx('text-3xl font-bold tracking-tight', tone === 'bad' && 'text-bad', tone === 'ok' && 'text-ok')}>{value}</div>
      <div className="text-sm font-medium">{label}</div>
      {note && <div className="text-sm text-muted">{note}</div>}
    </div>
  )
}

export function Empty({ title, children, action }: { title: string; children?: ReactNode; action?: ReactNode }) {
  return (
    <div className="rounded-xl border border-dashed border-line-strong bg-surface/60 px-6 py-10 text-center">
      <p className="font-semibold">{title}</p>
      {children && <p className="mx-auto mt-1 max-w-md text-muted">{children}</p>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  )
}

export function LoadError({ message, onRetry }: { message: string; onRetry: () => void }) {
  return (
    <Empty title="This page could not be loaded" action={<Button onClick={onRetry}>Try again</Button>}>
      {message}
    </Empty>
  )
}

export function Callout({ tone = 'warn', children }: { tone?: 'warn' | 'bad' | 'brand'; children: ReactNode }) {
  const t = { warn: 'bg-warn-soft text-warn', bad: 'bg-bad-soft text-bad', brand: 'bg-brand-soft text-brand-deep' }[tone]
  return (
    <div className={cx('flex items-start gap-2.5 rounded-lg px-4 py-3 text-sm', t)}>
      <AlertTriangle size={16} className="mt-0.5 shrink-0" aria-hidden />
      <div>{children}</div>
    </div>
  )
}

export function Skeleton({ className }: { className?: string }) {
  return <div className={cx('animate-pulse rounded-lg bg-line/70', className)} />
}

type ToastItem = { id: number; text: string; tone: 'ok' | 'bad' }
const ToastCtx = createContext<(text: string, tone?: 'ok' | 'bad') => void>(() => {})
export const useToast = () => useContext(ToastCtx)

export function ToastProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<ToastItem[]>([])
  const push = useCallback((text: string, tone: 'ok' | 'bad' = 'ok') => {
    const id = Date.now() + Math.random()
    setItems((x) => [...x, { id, text, tone }])
    setTimeout(() => setItems((x) => x.filter((i) => i.id !== id)), 4500)
  }, [])
  return (
    <ToastCtx.Provider value={push}>
      {children}
      <div className="fixed bottom-5 right-5 z-50 flex flex-col gap-2" role="status" aria-live="polite">
        {items.map((t) => (
          <div key={t.id} className={cx('verdict-in flex max-w-sm items-start gap-3 rounded-lg px-4 py-3 text-sm font-medium text-white shadow-lg', t.tone === 'ok' ? 'bg-ink' : 'bg-bad')}>
            <span className="flex-1">{t.text}</span>
            <button onClick={() => setItems((x) => x.filter((i) => i.id !== t.id))} aria-label="Dismiss"><X size={14} /></button>
          </div>
        ))}
      </div>
    </ToastCtx.Provider>
  )
}

export const money = (n: number) => (n < 0.01 ? `$${n.toFixed(5)}` : `$${n.toFixed(2)}`)
export const ms = (n: number) => (n >= 1000 ? `${(n / 1000).toFixed(1)} s` : `${Math.round(n)} ms`)
export const when = (iso: string) => new Date(iso).toLocaleString([], { month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' })
