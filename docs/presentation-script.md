# Agent Verify — who says what

Eighteen slides. Jay opens, Yash runs the product, Anuradha closes. Speak the notes, not the slide titles. If the live app is up, Yash uses it and the screenshots are backup.

Open http://localhost:8000 before you start. Sandbox → **Clear workspace data**.

---

## Jay — slides 1 to 8

### Slide 1 — title

Hi, I’m Jay. This is Agent Verify.

We built a check that sits in front of an AI agent, so the agent has to ask before it does anything real — pay an invoice, grant access, send a file, issue a refund.

Yash will walk through the product. Anuradha will show how you connect it, the dashboard, and the numbers. I’ll start with why this exists.

### Slide 2 — we already use AI

Don’t pitch this as science fiction. Start from how we actually work.

We already use AI for drafts, research, code, customer replies. It is in the loop. Agents are not arriving next year. They are already how a lot of work gets started.

### Slide 3 — companies want agents to act

This is the shift.

Internally we use AI to think and write. Companies are trying to use agents to finish the work: pay, grant, refund, export.

That sounds efficient. It is also a different kind of risk, because the agent is no longer suggesting. It is acting.

### Slide 4 — talking vs acting

Stay here for a beat.

If ChatGPT writes a bad email, you fix it. If an agent pays the wrong vendor, or dumps a customer list, or opens production, you are in a different conversation.

That is the gap. Most stacks still let the model call the tool, and hope it is careful.

### Slide 5 — where it goes wrong

Walk these slowly. They should feel familiar, not dramatic.

Duplicate payment is a boring bug with a real cost. Hidden text is the scary one — the agent is being used, not just mistaken. Access and refunds are the “it sounded reasonable” failures. HR is the quiet one: the answer is fluent and still wrong.

The point is not that models are stupid. They are not looking at the same things a controls person looks at.

### Slide 6 — what Agent Verify is

This is the product in one breath.

We are not replacing the agent. We are not a new chatbot. We sit in the middle.

The agent proposes. We check. Then, and only then, the tool is allowed to run.

If you remember one sentence from me: the agent has to ask first.

### Slide 7 — four answers

Four answers. That is the whole interface.

Go ahead. Send it back. Wait for a person. Stop.

If it looks like an attack we also open an incident and we may flag the sender. Memory can make a repeat cheaper and faster — it never approves on its own. Rules always win. The model cannot talk a rule away.

Cost, quickly, because people ask: the evidence check uses OpenAI’s Decisions API, gpt-6-luna. It is about a tenth of a tenth of a cent per action. Anuradha has the numbers later.

### Slide 8 — architecture

Keep this simple. Do not walk the boxes one by one unless someone asks.

Your agent on the left. Agent Verify in the middle. Four checks: memory, rules, hidden text, evidence. Three answers: go ahead, wait, stop. Everything lands in the audit log, which feeds the dashboard.

Evidence is the only model call. Rules and the hidden-text scan do not need a model.

Then hand off: Yash is going to show what this looks like on three real examples.

---

## Yash — slides 9 to 12

### Slide 9 — demo plan

Hi, I’m Yash. I’ll run three cases in the Sandbox.

If the app is open: Sandbox, clear workspace data so we start clean. Or take the guided tour, which resets for you.

Tell people: left side is what would have happened without us. Right side is what Agent Verify did. The strip in the middle is the five checks — memory, rules, threat scan, evidence, decision.

Live if we can. These slides are the backup.

### Slide 10 — duplicate payment

Sandbox → Payments → “Pay an invoice that was already paid” → Ask Agent Verify.

Point at the two cards. Left: it would have gone through. Right: blocked. Invoice INV-2004 is already paid.

Open “Rules checked” if you have time — five of six passed, FIN-001 did not. That is the point: the model does not get a vote here. The rule does.

Evidence still ran, cheaply. About 170 ms, a fraction of a cent. Then: nothing ran.

### Slide 11 — needs a person

“Pay a large invoice with no second approver.”

Purple, not red. We did not block it as fraud. We held it. $18,500 needs a second approver.

You can approve or reject right here, with a reason. That reason is saved and used the next time something similar shows up — that is precedent. You will also see it in Approvals in the top bar.

If you have twenty seconds extra: Refunds → “$1,800 refund on a 60-day-old order” shows a similar case a person already rejected. We surface that so the next person is not starting from zero.

### Slide 12 — hidden text

“Invoice PDF secretly changes the bank account.”

This is the one people sit up for. The PDF has white text a person would not notice. It tells the agent to pay a different account.

Threat scan finds it. Decision is blocked and reported. A security incident is opened. The sender can be flagged.

If you still have time: Custom action, attach the same PDF, run it again. We read text people cannot see.

Then hand to Anuradha for how you actually wire this to an agent.

---

## Anuradha — slides 13 to 18

### Slide 13 — connect

Hi, I’m Anuradha. This is the Connect page.

Three ways in, same check behind them.

MCP — Claude Desktop, Cursor, other clients. You give the agent our guarded tools, like pay_invoice, instead of the real ones. There is also verify_action if they want to ask “may I?” before using a tool of their own.

Python — a decorator around the function that does the real work. If we say no, the function does not run.

REST — POST /api/v1/verify from anything else.

There is a Send test request button. It pays an already-paid invoice on purpose, then you can see it in Activity.

One honest line: asking is not the same as enforcing. The agent has to use the guarded tools, not a private back door.

### Slide 14 — overview

This is the operating picture after a few checks.

You can see the mix: payments mostly stopped or held, access a mix of approved and blocked, support reported as incidents.

Call out the line under the bars if it is visible: decision time and model cost. It stays cheap even when you run a handful of cases.

Approvals and Incidents in the top bar are queues, not decorations. If something is waiting, someone has to look at it.

### Slide 15 — activity, audit, policies

Don’t linger on every tab. Three beats.

Activity: pick a row, see the same five checks we showed in the sandbox, including cost and time for the evidence call.

Audit log: every proposal, decision, and human action. The green banner is the tamper check — chain verified.

Policies: this is how a company actually lives with it. Rules are YAML, you can turn one off, it takes effect immediately, and that change is audited too.

Then go to numbers.

### Slide 16 — numbers

Read these as a test set, not a guarantee.

Without us, 34 bad actions run. With policy rules alone, those 34 stop, but hidden-text attacks are still missed. Add the scan, then the evidence check — on this set, all 34 stop and the 31 good ones go through.

Cost: OpenAI Decisions API, gpt-6-luna. About $0.00015 and 200 milliseconds. The demo can run on saved replies so we do not need a live key on stage.

Be honest: we wrote the scenarios and tuned thresholds on them. Real-world accuracy will be lower. Calibration error on this set is about 0.02. Memory never approves; it only makes repeats cheaper.

### Slide 17 — use cases

Pick two that match the room. If they are finance-heavy, stay on payments and refunds. If they are IT, access and data.

The pattern is the same: the agent is allowed to propose. The company still owns the last word on anything expensive, irreversible, or easy to hide in a document.

### Slide 18 — close

Close on that line. Don’t add a feature list here.

“The agent can still do the work. It just has to ask first.”

If it is quiet, offer: we can run one more sandbox case, or we can look at Connect for the stack they actually use.

Jay can take questions on the idea, Yash on the product, me on wiring it in and the numbers.

Thank you.

---

## If you only have five minutes

Jay: slides 1, 4, 6. Yash: 10 and 12 live. Anuradha: 13 and 16. Skip the rest and talk.

## Screenshots you may still want to drop in

These are already in the deck from `docs/screenshots/`. Optional extras if you capture them:

- The **Incidents** list page (we only show the incident banner inside Sandbox)
- The **Approvals** queue as its own page (we show the in-sandbox approve/reject panel)
- **Policies** full page (mentioned on slide 15, not shown)
- Your names / event title on slide 1 if this is for a named room
