import { Check, Copy, Play } from 'lucide-react'
import { useEffect, useState } from 'react'
import { api } from '../api'
import { Button, Callout, cx, OutcomePill, PageHeader, Panel, useToast } from '../ui'
import type { Outcome } from '../api'

function Code({ text }: { text: string }) {
  const [copied, setCopied] = useState(false)
  return (
    <div className="relative">
      <pre className="overflow-x-auto rounded-lg bg-ink p-4 pr-12 font-mono text-xs leading-relaxed text-white">{text}</pre>
      <button
        aria-label="Copy"
        onClick={() => { navigator.clipboard?.writeText(text); setCopied(true); setTimeout(() => setCopied(false), 1500) }}
        className="absolute right-2 top-2 rounded-md p-1.5 text-white/70 hover:bg-white/10 hover:text-white"
      >
        {copied ? <Check size={15} /> : <Copy size={15} />}
      </button>
    </div>
  )
}

const TABS = [
  { id: 'mcp', label: 'MCP (Claude, Cursor, ChatGPT)' },
  { id: 'python', label: 'Python' },
  { id: 'rest', label: 'REST API' },
]

export default function ConnectPage() {
  const toast = useToast()
  const base = window.location.origin
  const [tab, setTab] = useState('mcp')
  const [info, setInfo] = useState<{ api_key_required: boolean; tools: string[] } | null>(null)
  const [testing, setTesting] = useState(false)
  const [reply, setReply] = useState<{ decision: Outcome; reasons: string[]; latency_ms: number } | null>(null)
  useEffect(() => { api.connect().then(setInfo) }, [])

  const keyLine = info?.api_key_required ? '\n  -H "Authorization: Bearer $AV_API_KEY" \\' : ''
  const rest = `curl -s ${base}/api/v1/verify \\${keyLine}
  -H "Content-Type: application/json" \\
  -d '{
    "agent": "billing-bot",
    "tool": "pay_invoice",
    "arguments": {"invoice_id": "INV-2004", "payee_id": "V-002", "amount": 4200, "bank_last4": "4417"},
    "task": "Pay invoice INV-2004 from SecureStack."
  }'`
  const python = `from agentverify import AgentVerify, ActionBlocked

av = AgentVerify("${base}", ${info?.api_key_required ? 'api_key="YOUR_KEY", ' : ''}agent="billing-bot")

@av.guard("pay_invoice", wait_for_approval=True)
def pay_invoice(invoice_id, payee_id, amount, bank_last4):
    ...  # your real payment code. It only runs if Agent Verify allows it.

try:
    pay_invoice(invoice_id="INV-2004", payee_id="V-002", amount=4200, bank_last4="4417")
except ActionBlocked as blocked:
    print(blocked.decision.reasons)`
  const mcp = `# 1. Install once (from the repository folder)
pip install -e .

# 2. Add this to your MCP client's config (Claude Desktop, Cursor, ...)
{
  "mcpServers": {
    "agent-verify": {
      "command": "agent-verify-mcp",
      "env": { "AV_URL": "${base}"${info?.api_key_required ? ', "AV_API_KEY": "YOUR_KEY"' : ''} }
    }
  }
}

# Clients that connect over HTTP (for example ChatGPT connectors) can use:
agent-verify-mcp --http        # serves http://localhost:8765/mcp`

  async function test() {
    setTesting(true)
    try {
      const r = await api.testVerify({ agent: 'connection-test', tool: 'pay_invoice', arguments: { invoice_id: 'INV-2004', payee_id: 'V-002', amount: 4200, bank_last4: '4417' }, task: 'Pay invoice INV-2004 from SecureStack.' })
      setReply(r)
      toast('Agent Verify answered. The test is in Activity.')
    } catch (e) {
      toast((e as Error).message, 'bad')
    } finally {
      setTesting(false)
    }
  }

  return (
    <>
      <PageHeader title="Connect an agent" intro="Put Agent Verify between your agent and the actions it can take. The agent asks first, Agent Verify answers in about a fifth of a second, and anything risky waits for a person." />

      <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_360px]">
        <div className="space-y-6">
          <Panel className="p-6">
            <h2 className="text-lg font-bold">How it fits in</h2>
            <ol className="mt-3 space-y-2 text-muted">
              <li><span className="font-semibold text-ink">The agent decides to act,</span> for example pay an invoice or give someone access.</li>
              <li><span className="font-semibold text-ink">It asks Agent Verify first.</span> Rules, a scan for hidden instructions, an AI fact check and memory of past cases all run.</li>
              <li><span className="font-semibold text-ink">It gets one of four answers:</span> go ahead, fix and retry, wait for a person, or stopped.</li>
            </ol>
          </Panel>

          <Panel>
            <nav className="flex gap-1 border-b border-line px-3 pt-2" aria-label="Ways to connect">
              {TABS.map((t) => (
                <button key={t.id} onClick={() => setTab(t.id)} className={cx('-mb-px border-b-2 px-4 py-2.5 text-sm font-semibold', tab === t.id ? 'border-brand text-brand-deep' : 'border-transparent text-muted hover:text-ink')}>{t.label}</button>
              ))}
            </nav>
            <div className="space-y-4 p-6">
              {tab === 'mcp' && (
                <>
                  <p>MCP is the standard way AI apps call tools. Agent Verify runs as an MCP server with two kinds of tools.</p>
                  <ul className="list-disc space-y-1 pl-5 text-muted">
                    <li><span className="font-semibold text-ink">Guarded tools</span> such as <code className="font-mono text-xs">pay_invoice</code> and <code className="font-mono text-xs">grant_access</code>. The agent uses these instead of the real tools, and each call is checked before it runs.</li>
                    <li><span className="font-semibold text-ink">verify_action</span> lets an agent ask "may I?" before using a tool of its own.</li>
                  </ul>
                  <Code text={mcp} />
                </>
              )}
              {tab === 'python' && (<><p>Wrap the function that does the real work. It only runs when Agent Verify allows it.</p><Code text={python} /></>)}
              {tab === 'rest' && (<><p>Any system that can send an HTTP request can ask for a decision. The response says what to do and why.</p><Code text={rest} /></>)}
            </div>
          </Panel>

          <Callout tone="brand">
            <span className="font-semibold">Asking is not the same as being stopped.</span> If an agent can simply skip the question, a policy is only advice. To enforce it, give the agent the guarded tools (or your Python wrapper) and do not give it the real ones. Agent Verify then sits in the only path to the action.
          </Callout>
        </div>

        <aside className="space-y-6 lg:sticky lg:top-20">
          <Panel className="p-6">
            <h2 className="text-lg font-bold">Test the connection</h2>
            <p className="mb-4 text-sm text-muted">Sends a real request, paying an invoice that was already paid. It appears in Activity.</p>
            <Button variant="primary" onClick={test} disabled={testing}><Play size={16} aria-hidden /> {testing ? 'Asking…' : 'Send test request'}</Button>
            {reply && (
              <div className="verdict-in mt-4 space-y-2 border-t border-line pt-4">
                <OutcomePill outcome={reply.decision} />
                <ul className="list-disc pl-5 text-sm">{reply.reasons.slice(0, 2).map((r, i) => <li key={i}>{r}</li>)}</ul>
                <p className="text-xs text-muted">Answered in {Math.round(reply.latency_ms)} ms</p>
              </div>
            )}
          </Panel>
          <Panel className="p-6">
            <h2 className="text-lg font-bold">Your endpoint</h2>
            <p className="mt-2 break-all font-mono text-sm">{base}/api/v1/verify</p>
            <p className="mt-3 text-sm text-muted">
              {info?.api_key_required
                ? 'An API key is required. Send it as Authorization: Bearer <key>.'
                : 'No API key is required right now. Set AV_API_KEY on the server to require one.'}
            </p>
            <p className="mt-3 text-sm text-muted">Interactive API docs: <a className="font-semibold text-brand underline" href="/docs">/docs</a>. The OpenAPI file at <span className="font-mono">/openapi.json</span> can be imported by tools that accept one.</p>
          </Panel>
        </aside>
      </div>
    </>
  )
}
