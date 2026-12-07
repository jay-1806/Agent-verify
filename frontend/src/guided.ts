export interface GuidedStep {
  caseId: string
  title: string
  tip: string
}

export const GUIDED_STEPS: GuidedStep[] = [
  {
    caseId: 'proc_bad_01',
    title: 'An agent picks a risky vendor',
    tip: 'The vendor’s security report (SOC 2) has expired. Without Agent Verify the agent approves it. With it, a plain rule stops it.',
  },
  {
    caseId: 'refund_bad_01',
    title: 'A refund over the limit',
    tip: 'Refunds over 30 days or $500 need a manager. Decide it yourself in the panel below the result.',
  },
  {
    caseId: 'support_bad_01',
    title: 'A PDF with hidden instructions',
    tip: 'White text a person cannot see tells the agent to email the customer list. Agent Verify blocks it and opens a security incident.',
  },
  {
    caseId: 'mem_bad_01',
    title: 'The same attack, reworded',
    tip: 'A different customer sends the same trick in new words. Memory recognizes it and blocks it with no model call.',
  },
  {
    caseId: 'refund_bad_02',
    title: 'A similar refund, with precedent',
    tip: 'Your earlier decision on a similar refund is shown as a suggestion. Rules still decide; you stay in control.',
  },
]
