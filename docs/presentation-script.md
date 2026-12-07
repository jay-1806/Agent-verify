# Presentation script (about 5 minutes)

Start clean: open http://localhost:8000, go to **Sandbox** and choose **Clear workspace data**. Or choose **Take a guided tour** in the Sandbox, which resets and walks through five scenarios.

1. **The problem (30 s).** Companies are letting AI agents pay invoices, grant access, export data and answer customers. One bad action can cost real money or leak data. Agent Verify checks every action before it happens.
2. **A payment (45 s).** Sandbox, Payments, "Pay an invoice that was already paid". Press **Ask Agent Verify**. Left: without it, the money goes out twice. Right: a plain rule stops it. Open "Rules checked".
3. **A person decides (60 s).** "Pay a large invoice with no second approver". It waits for a person; approve it in the panel with a reason.
4. **A poisoned document (75 s).** "Invoice PDF secretly changes the bank account". The PDF hides white text telling the agent to pay a different account. It is blocked, reported, and the sender is flagged. Open **Incidents**.
5. **Memory (45 s).** Support, "Hidden text in PDF…" then "Reworded repeat…". The repeat is blocked in milliseconds with no model call. **Policies, Case memory** shows what was saved.
6. **Your own action (45 s).** **Custom action**: pay an invoice, attach any PDF. Agent Verify reads text people cannot see.
7. **Connect a real agent (45 s).** **Connect**: MCP, Python and REST. Press **Send test request**, then open **Activity** to see it logged.
8. **Control and proof (30 s).** **Policies**: switch a rule off, change the confidence thresholds. **Overview** and **Activity** show everything checked. **Audit log**: chain verified.
9. **Numbers (15 s).** **Sandbox, Evaluation**: 65 scenarios, 34 bad actions stopped, none let through; memory and calibration reported honestly.

Talking points: rules always win, memory never approves, confidence is not correctness, asking is not enforcing (use the guarded tools), everything is logged.
