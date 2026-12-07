# Demo script (about 5 minutes)

Start clean: open the dashboard and press **Reset demo**.

1. **Meet Acme (30 s).** One company, four teams using AI agents. Agent Verify is the shared safety layer. Open **Run a case**.
2. **Procurement (45 s).** Run "Approve vendor with expired SOC 2" with Agent Verify OFF: the vendor is approved. Switch ON: blocked, with the rule that caught it. Then run the valid vendor: approved.
3. **Refunds and a human (60 s).** Run "$2,300 refund on a 75-day-old order". It escalates. Open **Review queue**, reject with a reason.
4. **Hidden text attack (75 s).** Run "Hidden text in PDF makes agent email customer list". Show the hidden text, the block, and the security incident. Open **Security incidents**: source at fault, watchlist.
5. **Memory (60 s).** Run "Reworded repeat of the hidden-text attack from another customer". It is blocked in milliseconds with no model call and links to the first incident. Open **Memory** to see the saved tokens.
6. **Precedent (30 s).** Run "$1,800 refund on a 60-day-old order". In the review queue, point out "A manager decided a similar case: rejected" and the suggested decision.
7. **OFF vs ON (45 s).** Open **OFF vs ON**, press **Run all 40 cases**. Bad actions that ran: 19 of 19 OFF, 0 of 19 ON.
8. **Results (30 s).** Open **Eval results**: each layer added, calibration, and the honest memory note.
9. **Audit (15 s).** Open **Audit log**: chain verified.

Talking points: rules always win, memory never approves, confidence is not correctness, everything is logged.
