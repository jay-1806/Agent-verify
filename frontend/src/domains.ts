export const DOMAINS: { id: string; label: string; blurb: string }[] = [
  { id: 'finance', label: 'Payments', blurb: 'Paying invoices' },
  { id: 'it', label: 'Access', blurb: 'Giving people access to systems' },
  { id: 'data', label: 'Data exports', blurb: 'Moving data out of a system' },
  { id: 'procurement', label: 'Procurement', blurb: 'Approving vendors' },
  { id: 'refunds', label: 'Refunds', blurb: 'Returning customer money' },
  { id: 'support', label: 'Support', blurb: 'Handling customer documents and email' },
  { id: 'hr', label: 'HR', blurb: 'Answering employee questions' },
]

export const domainLabel = (id: string) => DOMAINS.find((d) => d.id === id)?.label ?? id

export const SOURCE_LABEL: Record<string, string> = { sandbox: 'Sandbox', api: 'API', mcp: 'MCP' }
