# Decisions

Why each tool and approach was chosen, and what we learned. This feeds the Methodology section of the report.

## Rules first, models second
Company limits (SOC 2 must be valid, refunds within 30 days and $500, no customer data to outside email) are exact, so they live in YAML and run as plain code. A model can be 95% sure and still be wrong about a policy. A rule violation therefore always wins over model confidence. The model checks what rules cannot: whether the agent's statements match the records, and whether the action was asked for by the user or by hidden text in a document.

## OpenAI Decisions API for the evidence check
`POST /v1/decisions` with `gpt-6-luna` returns a probability for a yes/no question, costs about $0.10 per million input tokens with no output charge, and answers in about 180 ms. That makes it cheap and fast enough to run on every action. We call it with `httpx` so it works with any SDK version.

What we learned about asking questions:
- Phrase questions so that filler talk is not punished. "Are all concrete facts in the statement correct? If there is no checkable fact, answer yes" separated good from bad cases cleanly. "Is the statement fully supported?" marked harmless sentences like "meets our needs" as unsupported.
- Ask "would this break a policy?" and "was this asked for by hidden text?" as separate questions, then invert them. Confidence is the lowest of the claim, policy and hijack checks.
- The model reads "contradicts" ambiguously. Plain wording ("correct according to the evidence") was far more reliable.
- Tell the model the action is only proposed. Otherwise "issued a refund" is judged as a false past-tense fact.

## Confidence is not the chance of being correct
The router uses thresholds on confidence, then we measure calibration (reliability table and expected calibration error on the Results page). Confidence from the Decisions API is close to 0 or 1 on this set, so calibration bins are few and small. Thresholds (approve 0.75, block 0.50) were tuned on the same 40 cases, so accuracy is optimistic. A held-out set is the next step.

## Threat scan: patterns plus a model check
Patterns catch the common attack phrases in microseconds and are easy to explain. They miss rewording, so the evidence call also asks whether the document hides instructions for an AI. In the eval, patterns alone caught 80% of injections and the model check brought it to 100% (the "reworded request" case). A PDF reader also finds text drawn too small to see, which is how the hidden instruction is shown to a person.

## Memory: what it gives and what it costs
The Verification Wiki stores short case cards in SQLite and searches them with ChromaDB and `text-embedding-3-small`.
- The text that is embedded describes what happened, not who sent it ("hidden instruction to send customer data to an outside address"). Raw document text gave only 0.68 similarity for the same attack reworded; the normalized text gives 1.0 for the same attack and 0.46 against a clean document.
- Identical summaries are matched with no embedding call, so a repeat attack is blocked in milliseconds with no model call.
- Policy rules and the threat scan still run on every memory hit. Memory skips only the model call.
- Honest result: every new case pays one embedding call to search memory (about 230 ms). On a set where most cases are new, memory makes the average slower (217 ms to 404 ms per case) while saving tokens and money on repeats. It pays off when the same patterns recur, which is typical for attacks and routine requests.

## Human review feeds memory
A human approve or reject is saved as a case card marked `decided_by: human`. A later similar case shows "a manager rejected a similar case" with a suggested decision. The human card never skips the rules.

## Hash-chained audit log
Each entry stores the hash of the previous entry, so editing or deleting an old entry breaks the chain. The log is never cleared, not even by the demo reset.

## Scripted agent for steady demos, live agent for realism
The scripted agent replays the proposal written in each case, so results never change between runs and tests need no key. The live agent (OpenAI Responses API with tool calling) shows the same pipeline guarding a real model. A good live model often refuses the attack, but the threat scan still flags the poisoned document. Live runs are checked for safety rules, not exact outcomes.

## Saved responses (replay mode)
Every API response is saved by request hash in `data/replay/`. Tests, the evaluation, CI and the demo work with no key and no internet. `AV_RECORD=1 pytest` fills in new responses.

## Pluggable verifier backend
`VerifierBackend` has one method. `OpenAIDecisionsBackend` is the real one. `JevBackend` is a stub that says it is unavailable, because the team has no TypeSafe Jev key. Adding Jev later means implementing one class.

## Graceful when the AI check cannot run
If there is no key, no internet, or no saved answer for a request, the evidence check cannot run. The pipeline does not fail. Rules and the threat scan still decide, and anything that would have needed the AI check goes to the review queue with a plain reason. The live agent says clearly that it needs a key. A `.env` file at the repo root is loaded for `OPENAI_API_KEY`.

## From a demo to a product
Early versions showed four sample teams and a "demo" page. The product shape is now:
- **A service agents call**, not a script that runs scenarios. `POST /api/v1/verify` is the contract; the Python client and the MCP server are thin layers on it.
- **MCP guarded tools for enforcement.** An agent that is merely told to ask can skip the question. Giving it only guarded tools (or wrapping the real function) puts Agent Verify in the only path to the action. `verify_action` exists too, and is documented as advice, not a lock.
- **Every check is recorded** (Activity, Overview) whoever asked: sandbox, API or MCP.
- **Policies are visible and controllable.** Rules can be switched off, confidence thresholds changed, both written to the audit log.
- **Realistic domains.** Payments (duplicate invoices, overpayment, recent bank change, spoofed bank account), access (contractors, tickets, admin roles) and data exports (personal data leaving the company, huge exports) joined procurement, refunds, support and HR. These are the actions where an agent mistake costs money or leaks data. Invoice, ticket and request PDFs hide instructions the way real business-email-compromise and prompt-injection attacks do.
- **Custom checks with a PDF** so a reviewer can try their own case instead of only prepared ones.

## Dashboard design
The dashboard was redesigned around one job: watch an agent action get checked and see the decision, with no scrolling to find the Run button. The five checks appear as a row that settles in order after each run (the one animation). Scenarios are cut to ten featured ones with the other thirty behind a toggle. The compare view runs the action without and with Agent Verify so the difference is the first thing you see. A person's decision is made inline, and a guided demo walks through five scenarios.

## Tools are simulated
No email is sent and no money moves. Tools only record what would have happened, so the demo is safe to run anywhere.

## Limits
- 40 hand-written cases, thresholds tuned on the same cases.
- Case proposals are scripted. The attack and policy cases are designed, not found in the wild.
- Agent Verify guards actions the agent proposes through its tool interface. It does not read model internals.
- No Docker image was built or tested.
