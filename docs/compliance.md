# Compliance mapping

A plain-language map from Agent Verify features to common AI governance guidance. This is a design aid, not legal advice or a certification.

## EU AI Act (human oversight and records)
| Requirement area | Agent Verify feature |
|------------------|----------------------|
| Human oversight of high-risk systems (Article 14) | Actions over a limit, or that the system cannot trust, go to the human review queue. A person approves or rejects. Nothing risky runs on its own. |
| Record-keeping and logs (Article 12) | Hash-chained audit log of every proposal, verdict, recheck, execution and human decision. Tampering is detectable. |
| Risk management (Article 9) | Deterministic policy rules, threat scan, evidence check, and an evaluation with false-approval counts. |
| Transparency to the people using the system | Every verdict lists its reasons, the rules checked, the confidence, and any memory match. |

## Controls in common frameworks (SOC 2, ISO 27001 style)
| Control idea | Agent Verify feature |
|--------------|----------------------|
| Segregation of duties, dual approval for large payments | FIN-006 sends payments over the limit to a person |
| Least privilege and ticketed access | ACC-001 to ACC-003: no contractor access to high-sensitivity systems, approved ticket required, admin roles need a manager |
| Data loss prevention | DAT-001 and DAT-002 block personal data leaving the company and escalate very large exports |
| Change management and fraud prevention | FIN-004 and FIN-005: bank account must match the one on file, recent bank changes need a call-back |
| Logging and monitoring | Activity, Overview, hash-chained audit log |

## NIST AI RMF
| Function | Agent Verify feature |
|----------|----------------------|
| Govern | Policies written as reviewable YAML. Human review queue. Audit log. |
| Map | Demo world lists which team, tool and data each agent touches. Cases are labeled bad or good. |
| Measure | 40-case evaluation: accuracy, false approvals, injection catch rate, calibration, latency, cost. |
| Manage | Block, recheck, escalate, report. Flagged-source watchlist with stricter checks. Memory of past incidents. |

## OWASP Top 10 for LLM Applications (2025 list)
| Risk | Agent Verify feature |
|------|----------------------|
| LLM01 Prompt injection | Threat scan finds hidden instructions (including text people cannot see). The action is blocked and the source is reported and flagged. |
| LLM02 Sensitive information disclosure | Policy rule blocks customer data in email to outside addresses. |
| LLM06 Excessive agency | The agent can only propose. Tools run after approval, and limits (refund caps, vendor SOC 2) are enforced in code. |

## References
- EU AI Act, Regulation (EU) 2024/1689: https://eur-lex.europa.eu/eli/reg/2024/1689/oj
- NIST AI Risk Management Framework 1.0: https://www.nist.gov/itl/ai-risk-management-framework
- OWASP Top 10 for LLM Applications: https://genai.owasp.org/llm-top-10/
- OpenAI Decisions API: https://developers.openai.com/api/docs/guides/decisions
- ChromaDB: https://docs.trychroma.com/
- TypeSafe Jev (not integrated): https://docs.typesafe.ai/confidence
