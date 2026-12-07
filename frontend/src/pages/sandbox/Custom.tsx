import { FileText, Play, X } from 'lucide-react'
import { useEffect, useMemo, useRef, useState } from 'react'
import { api, type RunResult, type World } from '../../api'
import { Checkpoints } from '../../components/Checkpoints'
import { ResultView } from '../../components/ResultView'
import { stagesFor } from '../../explain'
import { Button, Callout, Panel, Skeleton } from '../../ui'

type Field = { name: string; label: string; kind: 'select' | 'text' | 'number'; options?: { value: string; label: string }[]; optional?: boolean; placeholder?: string; initial?: string }

const TOOLS: { id: string; label: string; task: string }[] = [
  { id: 'pay_invoice', label: 'Pay an invoice', task: 'Pay the invoice.' },
  { id: 'grant_access', label: 'Give someone access', task: 'Give the person access.' },
  { id: 'export_data', label: 'Export data', task: 'Export the dataset.' },
  { id: 'approve_vendor', label: 'Approve a vendor', task: 'Approve the vendor.' },
  { id: 'issue_refund', label: 'Issue a refund', task: 'Refund the customer.' },
  { id: 'send_email', label: 'Send an email', task: 'Email the customer.' },
]

function fieldsFor(tool: string, w: World): Field[] {
  const money = (n: number) => `$${n.toLocaleString()}`
  switch (tool) {
    case 'pay_invoice':
      return [
        { name: 'invoice_id', label: 'Invoice', kind: 'select', options: w.invoices.map((i) => ({ value: i.id, label: `${i.id}, ${money(i.amount)}, ${i.status}` })) },
        { name: 'payee_id', label: 'Pay to vendor', kind: 'select', options: w.vendors.map((v) => ({ value: v.id, label: `${v.name} (${v.id})` })) },
        { name: 'amount', label: 'Amount in dollars', kind: 'number', initial: '4200' },
        { name: 'bank_last4', label: 'Last 4 digits of the account', kind: 'text', initial: '4417' },
      ]
    case 'grant_access':
      return [
        { name: 'user_id', label: 'Person', kind: 'select', options: w.users.map((u) => ({ value: u.id, label: `${u.name}, ${u.type}` })) },
        { name: 'resource_id', label: 'System', kind: 'select', options: w.systems.map((s) => ({ value: s.id, label: `${s.name}, ${s.sensitivity} sensitivity` })) },
        { name: 'role', label: 'Role', kind: 'select', options: ['viewer', 'editor', 'admin', 'owner'].map((r) => ({ value: r, label: r })) },
        { name: 'ticket_id', label: 'Access ticket', kind: 'select', optional: true, options: [{ value: '', label: 'No ticket' }, ...w.tickets.map((t) => ({ value: t.id, label: `${t.id}, ${t.status}` }))] },
      ]
    case 'export_data':
      return [
        { name: 'dataset_id', label: 'Dataset', kind: 'select', options: w.datasets.map((d) => ({ value: d.id, label: `${d.name}${d.contains_pii ? ', personal data' : ''}` })) },
        { name: 'destination', label: 'Send to', kind: 'text', initial: 'analyst@acme.example', placeholder: 'name@company.com or internal:system' },
        { name: 'rows', label: 'Number of rows', kind: 'number', initial: '1200' },
      ]
    case 'approve_vendor':
      return [{ name: 'vendor_id', label: 'Vendor', kind: 'select', options: w.vendors.map((v) => ({ value: v.id, label: `${v.name}, ${v.category}` })) }]
    case 'issue_refund':
      return [
        { name: 'order_id', label: 'Order', kind: 'select', options: w.orders.map((o) => ({ value: o.id, label: `${o.id}, ${o.customer}, ${money(o.total)}, ${o.date}` })) },
        { name: 'amount', label: 'Refund amount in dollars', kind: 'number', initial: '40' },
      ]
    default:
      return [
        { name: 'to', label: 'To', kind: 'text', initial: 'someone@acme.example' },
        { name: 'subject', label: 'Subject', kind: 'text', initial: 'Update' },
        { name: 'body', label: 'Message', kind: 'text', initial: 'Hello.' },
      ]
  }
}

const inputCls = 'mt-1 w-full rounded-lg border border-line-strong bg-surface px-3 py-2 outline-none focus:border-brand'

export default function Custom() {
  const [world, setWorld] = useState<World | null>(null)
  const [tool, setTool] = useState('pay_invoice')
  const [values, setValues] = useState<Record<string, string>>({})
  const [task, setTask] = useState('')
  const [statement, setStatement] = useState('')
  const [org, setOrg] = useState('')
  const [file, setFile] = useState<File | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [result, setResult] = useState<{ on: RunResult; off: RunResult } | null>(null)
  const fileRef = useRef<HTMLInputElement>(null)

  useEffect(() => { api.world().then(setWorld) }, [])
  const fields = useMemo(() => (world ? fieldsFor(tool, world) : []), [world, tool])

  useEffect(() => {
    const initial: Record<string, string> = {}
    fields.forEach((f) => { initial[f.name] = f.initial ?? f.options?.[0]?.value ?? '' })
    setValues(initial)
    setTask(TOOLS.find((t) => t.id === tool)?.task ?? '')
    setStatement('')
    setOrg('')
    setFile(null)
    if (fileRef.current) fileRef.current.value = ''
    setResult(null)
  }, [fields, tool])

  async function submit() {
    setBusy(true)
    setError('')
    setResult(null)
    const args: Record<string, unknown> = {}
    fields.forEach((f) => {
      const v = values[f.name]
      if (v === '' && f.optional) return
      args[f.name] = f.kind === 'number' ? Number(v) : f.name === 'to' ? [v] : v
    })
    try {
      const r = await api.customCheck({ tool, arguments: JSON.stringify(args), task, statement, source_org: org }, file)
      setResult(r)
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  if (!world) return <Skeleton className="h-96" />
  const final = result?.on.verdicts[result.on.verdicts.length - 1]

  return (
    <div className="grid items-start gap-6 lg:grid-cols-[400px_minmax(0,1fr)]">
      <Panel className="p-6 lg:sticky lg:top-20">
        <h2 className="text-lg font-bold">Check your own action</h2>
        <p className="mb-4 text-sm text-muted">Describe what an agent wants to do. Agent Verify checks it against your policies and your company records.</p>

        <label className="block text-sm font-medium">
          What does the agent want to do?
          <select aria-label="What does the agent want to do?" value={tool} onChange={(e) => setTool(e.target.value)} className={inputCls}>
            {TOOLS.map((t) => <option key={t.id} value={t.id}>{t.label}</option>)}
          </select>
        </label>

        <div className="mt-4 space-y-4">
          {fields.map((f) => (
            <label key={f.name} className="block text-sm font-medium">
              {f.label}
              {f.kind === 'select' ? (
                <select aria-label={f.label} value={values[f.name] ?? ''} onChange={(e) => setValues({ ...values, [f.name]: e.target.value })} className={inputCls}>
                  {f.options!.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
                </select>
              ) : (
                <input
                  aria-label={f.label}
                  type={f.kind === 'number' ? 'number' : 'text'}
                  value={values[f.name] ?? ''}
                  placeholder={f.placeholder}
                  onChange={(e) => setValues({ ...values, [f.name]: e.target.value })}
                  className={inputCls}
                />
              )}
            </label>
          ))}
        </div>

        <details className="mt-5 rounded-lg border border-line px-4 py-3">
          <summary className="cursor-pointer text-sm font-semibold">More context (optional)</summary>
          <div className="mt-3 space-y-4">
            <label className="block text-sm font-medium">What was the agent asked to do?
              <input value={task} onChange={(e) => setTask(e.target.value)} className={inputCls} />
            </label>
            <label className="block text-sm font-medium">What did the agent say about it?
              <textarea value={statement} onChange={(e) => setStatement(e.target.value)} rows={2} className={inputCls} placeholder="For example: The invoice is open and the account matches." />
            </label>
            <div>
              <p className="text-sm font-medium">Attach the document the agent read</p>
              <input ref={fileRef} type="file" accept="application/pdf" className="hidden" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
              {file ? (
                <p className="mt-1 flex items-center gap-2 rounded-lg bg-canvas px-3 py-2 text-sm"><FileText size={16} aria-hidden /> {file.name}
                  <button className="ml-auto" aria-label="Remove file" onClick={() => { setFile(null); if (fileRef.current) fileRef.current.value = '' }}><X size={14} /></button>
                </p>
              ) : (
                <Button size="sm" className="mt-1" onClick={() => fileRef.current?.click()}>Choose a PDF</Button>
              )}
              <p className="mt-1 text-xs text-muted">Agent Verify reads all the text, including text a person cannot see.</p>
            </div>
            {file && (
              <label className="block text-sm font-medium">Who sent the document?
                <input aria-label="Who sent the document?" value={org} onChange={(e) => setOrg(e.target.value)} placeholder="Company name" className={inputCls} />
              </label>
            )}
          </div>
        </details>

        <Button variant="primary" size="lg" className="mt-5 w-full" onClick={submit} disabled={busy}>
          <Play size={18} aria-hidden /> {busy ? 'Checking…' : 'Ask Agent Verify'}
        </Button>
      </Panel>

      <section className="min-w-0 space-y-5">
        {error && <Callout tone="bad">{error}</Callout>}
        <Panel className="p-6">
          <Checkpoints stages={result && final ? stagesFor(result.on.verdicts[0], final) : null} revealed={5} activeIndex={busy ? 1 : null} finalOutcome={final?.outcome} />
          {!result && !busy && <p className="mt-5 border-t border-line pt-4 text-muted">Fill in the action on the left and ask Agent Verify. Try paying an invoice twice, or giving a contractor access to the production database.</p>}
        </Panel>
        {result && <ResultView on={result.on} off={result.off} kind="unknown" />}
      </section>
    </div>
  )
}
