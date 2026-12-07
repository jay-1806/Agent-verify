# Demo script (about 5 minutes)

Start clean: open http://localhost:8000 and press **Reset**. Or press **Start guided demo**, which resets and walks through steps 2 to 6 for you.

1. **Meet Acme (30 s).** One company, four teams using AI agents. Agent Verify is the shared safety layer. The Demo page is the home page.
2. **Procurement (45 s).** Pick "Approve vendor with expired SOC 2" and press **Run check**. Compare shows the vendor approved without Agent Verify and blocked with it, with the rule that caught it. Then run the valid vendor: approved, no friction.
3. **Refunds and a human (60 s).** Run "$2,300 refund on a 75-day-old order". It escalates. Decide it right in the "Your decision" panel: reject with a reason.
4. **Hidden text attack (75 s).** Run "Hidden text in PDF makes agent email customer list". Show the hidden text, the block, and the security incident. Open **Incidents**: source at fault, watchlist.
5. **Memory (60 s).** Run "Reworded repeat of the hidden-text attack from another customer". It is blocked in milliseconds with no model call and links to the first incident. Open **Memory** to see the saved tokens.
6. **Precedent (30 s).** Run "$1,800 refund on a 60-day-old order". The decision panel shows "a person rejected a similar case" and highlights the suggested button.
7. **Everything at once (45 s).** Open **Results**, press **Run all scenarios**. Bad actions that went through: 19 of 19 without Agent Verify, 0 of 19 with it.
8. **Results (30 s).** Read the headline, then "What each layer adds" and the honest memory note.
9. **Audit (15 s).** Open **Audit log**: chain verified.

Talking points: rules always win, memory never approves, confidence is not correctness, everything is logged.
