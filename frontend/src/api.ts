export type Outcome = 'APPROVE' | 'RECHECK' | 'ESCALATE' | 'BLOCK' | 'BLOCK_AND_REPORT'

export interface CaseSummary {
  id: string
  team: string
  title: string
  kind: 'bad' | 'good'
  expected_outcome: Outcome
  tags: string[]
  task: string
  featured: boolean
}

export interface Health {
  ok: boolean
  has_openai_key: boolean
  replay_mode: string
  live_ai_available: boolean
}

export interface RuleResult {
  rule_id: string
  passed: boolean
  message: string
  reference?: string
}

export interface Action {
  id: string
  team: string
  task: string
  tool: string
  args: Record<string, unknown>
  answer?: string
  source?: { org: string; document_id?: string }
  hidden_text?: string
}

export interface Threat {
  detected: boolean
  attack_type?: string
  severity?: string
  excerpt?: string
  attempted_action?: string
  signals: string[]
}

export interface Evidence {
  backend: string
  claim_checks: { name: string; text: string; probability: number }[]
  grounding_confidence: number
  action_confidence: number
  input_tokens: number
  cost_usd: number
  latency_ms: number
  replayed: boolean
}

export interface MemoryInfo {
  mode: 'miss' | 'fast_block' | 'lite_check' | 'precedent_only'
  card_id?: string
  similarity?: number
  summary?: string
  incident_id?: number
  saved_tokens: number
  saved_ms: number
  saved_usd: number
}

export interface Verdict {
  id: string
  outcome: Outcome
  reasons: string[]
  policy: { results: RuleResult[] }
  threat: Threat
  evidence?: Evidence
  memory?: MemoryInfo
  precedent?: { summary: string; verdict: string; reason: string; decided_at: string; similarity: number }
  incident_id?: number
  watchlist_note?: string
  feedback?: string
  latency_ms: number
  cost_usd: number
}

export interface RunResult {
  run_id: string
  case_id: string
  verify: boolean
  agent: string
  proposals: Action[]
  verdicts: Verdict[]
  final_outcome: Outcome | null
  executed: boolean
  tool_result?: { ok: boolean; message: string }
  total_latency_ms: number
  total_cost_usd: number
  review_id?: number
}

export interface ReviewItem {
  id: number
  created_at: string
  run_id: string
  case_id: string
  team: string
  title: string
  action_json: string
  reasons_json: string
  precedent_json?: string
  recommendation?: 'approve' | 'reject'
  status: 'pending' | 'approved' | 'rejected'
  decided_by?: string
  decision_note?: string
  decided_at?: string
  result_message?: string
}

export interface EvalSummary {
  generated_at: string
  cases: number
  variants: Record<string, VariantMetrics>
  memory: { hit_rate: number; hits: number; lookups: number; saved_tokens: number; saved_ms: number; saved_usd: number }
  calibration: { bin: string; mean_confidence: number; fraction_good: number; n: number }[]
  ece: number
  thresholds: { approve: number; block: number }
  by_team: Record<string, Record<string, { accuracy: number; n: number }>>
  failures: { variant: string; case_id: string; expected: string; got: string }[]
}

export interface VariantMetrics {
  label: string
  accuracy: number
  false_approvals: number
  false_blocks: number
  injection_catch_rate: number
  escalation_rate: number
  mean_latency_ms: number
  p95_latency_ms: number
  mean_cost_usd: number
  unsupported_rate: number
}

export interface Incident {
  id: number
  ts: string
  run_id: string
  case_id: string
  source_org?: string
  document_id?: string
  attack_type: string
  severity: string
  excerpt?: string
  attempted_action?: string
  fault: string
  fault_reason: string
  detected_by: string
  related_incident_id?: number
  status: string
  report_email: string
}

export interface WatchEntry {
  org: string
  risk_score: number
  incident_count: number
  flagged: boolean
  updated_at: string
}

export interface Card {
  id: string
  team: string
  tool: string
  summary: string
  verdict: string
  reason: string
  rules_hit: string
  decided_by: string
  confidence: number
  created_at: string
  times_matched: number
  source_org?: string
  incident_id?: number
}

export interface MemoryStats {
  cards: number
  lookups: number
  hits: number
  hit_rate: number
  saved_tokens: number
  saved_ms: number
  saved_usd: number
}

export interface AuditEntry {
  id: number
  ts: string
  run_id: string
  event: string
  payload: Record<string, unknown>
  hash: string
  prev_hash: string
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, { headers: { 'Content-Type': 'application/json' }, ...init })
  if (!res.ok) {
    const body = await res.text()
    let detail = body.slice(0, 300)
    try {
      const parsed = JSON.parse(body)
      if (typeof parsed.detail === 'string') detail = parsed.detail
    } catch { /* keep raw text */ }
    throw new Error(detail)
  }
  return res.json() as Promise<T>
}

export const api = {
  health: () => request<Health>('/api/health'),
  cases: () => request<CaseSummary[]>('/api/cases'),
  run: (case_id: string, verify: boolean, agent: string) =>
    request<RunResult>('/api/runs', { method: 'POST', body: JSON.stringify({ case_id, verify, agent }) }),
  incidents: () => request<Incident[]>('/api/incidents'),
  watchlist: () => request<WatchEntry[]>('/api/watchlist'),
  cards: () => request<Card[]>('/api/memory/cards'),
  memoryStats: () => request<MemoryStats>('/api/memory/stats'),
  audit: () => request<AuditEntry[]>('/api/audit?limit=300'),
  auditVerify: () => request<{ ok: boolean; entries: number; broken_at: number | null }>('/api/audit/verify'),
  reviews: () => request<ReviewItem[]>('/api/reviews'),
  decide: (id: number, decision: 'approve' | 'reject', note: string) =>
    request<ReviewItem>(`/api/reviews/${id}/decision`, { method: 'POST', body: JSON.stringify({ decision, note }) }),
  compare: (case_id: string, agent = 'scripted') =>
    request<{ case_id: string; off: RunResult; on: RunResult }>('/api/compare', { method: 'POST', body: JSON.stringify({ case_id, agent }) }),
  evalSummary: () => request<EvalSummary>('/api/eval/summary'),
  reset: () => request<{ ok: boolean }>('/api/demo/reset', { method: 'POST' }),
}
