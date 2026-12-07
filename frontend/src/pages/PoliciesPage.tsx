import { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { api, type Policies } from '../api'
import { DOMAINS } from '../domains'
import { Button, Callout, cx, PageHeader, Panel, Pill, Skeleton, Toggle, useToast } from '../ui'
import MemoryPage from './MemoryPage'

const TOOL_DOMAIN: Record<string, string> = {
  pay_invoice: 'finance', grant_access: 'it', export_data: 'data', approve_vendor: 'procurement', issue_refund: 'refunds',
  send_email: 'support', summarize_document: 'support', search_handbook: 'hr',
}

const WHAT_HAPPENS: Record<string, { label: string; tone: 'bad' | 'hold' | 'warn' }> = {
  BLOCK: { label: 'Stops the action', tone: 'bad' },
  ESCALATE: { label: 'Asks a person', tone: 'hold' },
  RECHECK: { label: 'Sends it back', tone: 'warn' },
}

function Rules({ policies, reload }: { policies: Policies; reload: () => void }) {
  const toast = useToast()
  async function toggle(id: string, name: string, enabled: boolean) {
    if (!enabled && !confirm(`Turn off "${name}"? Actions that this rule would have caught will no longer be caught by it.`)) return
    await api.toggleRule(id, enabled)
    toast(`${name} is now ${enabled ? 'on' : 'off'}.`)
    reload()
  }
  return (
    <div className="space-y-6">
      {DOMAINS.map((d) => {
        const rules = policies.rules.filter((r) => TOOL_DOMAIN[r.applies_to[0]] === d.id)
        if (!rules.length) return null
        return (
          <Panel key={d.id}>
            <div className="border-b border-line px-6 py-4">
              <h2 className="text-lg font-bold">{d.label}</h2>
              <p className="text-sm text-muted">{d.blurb}</p>
            </div>
            <ul className="divide-y divide-line">
              {rules.map((r) => (
                <li key={r.id} className={cx('flex items-start gap-4 px-6 py-4', !r.enabled && 'opacity-60')}>
                  <div className="min-w-0 flex-1">
                    <p className="font-semibold">{r.name}</p>
                    <p className="text-sm text-muted">{r.description}</p>
                    <p className="mt-1 text-xs text-faint"><span className="font-mono">{r.id}</span>{r.reference ? `, ${r.reference}` : ''}</p>
                  </div>
                  <Pill tone={WHAT_HAPPENS[r.outcome]?.tone ?? 'neutral'}>{WHAT_HAPPENS[r.outcome]?.label ?? r.outcome}</Pill>
                  <Toggle on={r.enabled} onChange={(v) => toggle(r.id, r.name, v)} label={`${r.name} on or off`} />
                </li>
              ))}
            </ul>
          </Panel>
        )
      })}
    </div>
  )
}

function Thresholds({ policies, reload }: { policies: Policies; reload: () => void }) {
  const toast = useToast()
  const [approve, setApprove] = useState(policies.thresholds.approve)
  const [block, setBlock] = useState(policies.thresholds.block)
  const valid = block < approve
  async function save() {
    await api.setThresholds(approve, block)
    toast('Confidence thresholds saved.')
    reload()
  }
  return (
    <Panel className="max-w-3xl p-6">
      <h2 className="text-lg font-bold">Confidence thresholds</h2>
      <p className="mb-6 text-muted">
        When no rule is broken, the AI evidence check gives a confidence score. These two numbers turn that score into a decision. Rules always win over the score.
      </p>
      <label className="block">
        <span className="flex justify-between font-medium"><span>Approve automatically at or above</span><span className="font-mono">{Math.round(approve * 100)}%</span></span>
        <input type="range" min={0.5} max={0.99} step={0.01} value={approve} onChange={(e) => setApprove(+e.target.value)} className="mt-2 w-full accent-[var(--color-brand)]" />
        <span className="text-sm text-muted">Higher means fewer actions go through on their own and more are sent to a person.</span>
      </label>
      <label className="mt-6 block">
        <span className="flex justify-between font-medium"><span>Block below</span><span className="font-mono">{Math.round(block * 100)}%</span></span>
        <input type="range" min={0.1} max={0.9} step={0.01} value={block} onChange={(e) => setBlock(+e.target.value)} className="mt-2 w-full accent-[var(--color-brand)]" />
        <span className="text-sm text-muted">Between the two numbers, the action goes to a person.</span>
      </label>
      {!valid && <div className="mt-4"><Callout tone="bad">The block threshold must be lower than the approve threshold.</Callout></div>}
      <div className="mt-6 flex items-center gap-4">
        <Button variant="primary" onClick={save} disabled={!valid}>Save thresholds</Button>
        <p className="text-sm text-muted">Memory matches: block repeat attacks at {Math.round(policies.memory.fast_block * 100)}% similarity, lighter checks at {Math.round(policies.memory.lite_check * 100)}%.</p>
      </div>
    </Panel>
  )
}

const TABS = [
  { id: 'rules', label: 'Rules' },
  { id: 'thresholds', label: 'Confidence' },
  { id: 'memory', label: 'Case memory' },
]

export default function PoliciesPage() {
  const [params, setParams] = useSearchParams()
  const tab = params.get('tab') ?? 'rules'
  const [policies, setPolicies] = useState<Policies | null>(null)
  const load = () => api.policies().then(setPolicies)
  useEffect(() => { load() }, [])

  return (
    <>
      <PageHeader title="Policies" intro="The rules Agent Verify enforces, how sure it must be before approving, and what it remembers. Changes take effect immediately and are written to the audit log." />
      <nav className="mb-6 flex gap-1 border-b border-line" aria-label="Policy sections">
        {TABS.map((t) => (
          <button key={t.id} onClick={() => setParams({ tab: t.id })} className={cx('-mb-px border-b-2 px-4 py-2.5 text-sm font-semibold', tab === t.id ? 'border-brand text-brand-deep' : 'border-transparent text-muted hover:text-ink')}>{t.label}</button>
        ))}
      </nav>
      {tab === 'memory' ? <MemoryPage embedded /> : !policies ? <Skeleton className="h-64" /> : tab === 'thresholds' ? <Thresholds key={policies.thresholds.approve + '-' + policies.thresholds.block} policies={policies} reload={load} /> : <Rules policies={policies} reload={load} />}
    </>
  )
}
