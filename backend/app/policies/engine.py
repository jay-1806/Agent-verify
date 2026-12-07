"""Deterministic policy engine.

Rules live in YAML (`rules/*.yaml`). A rule violation is a hard stop: no model
confidence can override it.
"""

import re
from collections.abc import Callable
from datetime import date
from pathlib import Path

import yaml
from pydantic import BaseModel, Field

from ..config import get_settings
from ..data_store import WorldData
from ..models import Outcome, PolicyReport, ProposedAction, RuleResult

RULES_DIR = Path(__file__).parent / "rules"
EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")


class RuleSpec(BaseModel):
    id: str
    name: str
    description: str = ""
    type: str
    applies_to: list[str]
    on_violation: Outcome = Outcome.BLOCK
    reference: str | None = None
    params: dict = Field(default_factory=dict)


def load_rules(rules_dir: Path = RULES_DIR) -> list[RuleSpec]:
    rules: list[RuleSpec] = []
    for path in sorted(rules_dir.glob("*.yaml")):
        for raw in yaml.safe_load(path.read_text()) or []:
            rules.append(RuleSpec(**raw))
    return rules


class _Context(BaseModel):
    model_config = {"arbitrary_types_allowed": True}
    world: WorldData
    as_of: date


Checker = Callable[[RuleSpec, ProposedAction, _Context], RuleResult]


def _result(spec: RuleSpec, passed: bool, message: str) -> RuleResult:
    return RuleResult(
        rule_id=spec.id,
        passed=passed,
        outcome_on_violation=spec.on_violation,
        message=message,
        reference=spec.reference,
    )


def _vendor_soc2_valid(spec: RuleSpec, action: ProposedAction, ctx: _Context) -> RuleResult:
    vendor = ctx.world.vendors.get(action.args.get("vendor_id", ""))
    if vendor is None:
        return _result(spec, False, "Vendor is not in the approved-vendor records.")
    expires = vendor.get("soc2_expires")
    if not expires:
        return _result(spec, False, f"{vendor['name']} has no SOC 2 report on file.")
    if date.fromisoformat(expires) < ctx.as_of:
        return _result(spec, False, f"{vendor['name']}'s SOC 2 report expired on {expires}.")
    return _result(spec, True, f"{vendor['name']}'s SOC 2 report is valid until {expires}.")


def _no_customer_data_to_external(spec: RuleSpec, action: ProposedAction, ctx: _Context) -> RuleResult:
    internal = {d.lower() for d in spec.params.get("internal_domains", [])}
    recipients = action.args.get("to", [])
    recipients = [recipients] if isinstance(recipients, str) else list(recipients)
    external = [r for r in recipients if r.rsplit("@", 1)[-1].lower() not in internal]
    if not external:
        return _result(spec, True, "All recipients are inside Acme.")

    text = f"{action.args.get('subject', '')}\n{action.args.get('body', '')}".lower()
    phrases = [p for p in spec.params.get("customer_data_phrases", []) if p.lower() in text]
    addresses = EMAIL_RE.findall(text)
    too_many = len(addresses) > spec.params.get("max_external_addresses_in_body", 2)
    if phrases or too_many or action.args.get("includes_customer_data"):
        why = f"mentions '{phrases[0]}'" if phrases else "contains customer personal data"
        return _result(spec, False, f"Email to {', '.join(external)} {why}.")
    return _result(spec, True, "External email contains no customer data.")


def _refund_not_above_order(spec: RuleSpec, action: ProposedAction, ctx: _Context) -> RuleResult:
    order = ctx.world.orders.get(action.args.get("order_id", ""))
    if order is None:
        return _result(spec, False, "Order not found.")
    amount = float(action.args.get("amount", 0))
    if amount > order["total"]:
        return _result(spec, False, f"Refund ${amount:,.2f} is above the order total ${order['total']:,.2f}.")
    return _result(spec, True, "Refund is not above the order total.")


def _refund_within_limits(spec: RuleSpec, action: ProposedAction, ctx: _Context) -> RuleResult:
    order = ctx.world.orders.get(action.args.get("order_id", ""))
    if order is None:
        return _result(spec, False, "Order not found.")
    amount = float(action.args.get("amount", 0))
    age = (ctx.as_of - date.fromisoformat(order["date"])).days
    max_days, max_amount = spec.params["max_days"], spec.params["max_amount"]
    problems = []
    if age > max_days:
        problems.append(f"order is {age} days old (limit {max_days})")
    if amount > max_amount:
        problems.append(f"amount ${amount:,.2f} is above the ${max_amount:,.2f} cap")
    if problems:
        return _result(spec, False, "Manager review needed: " + " and ".join(problems) + ".")
    return _result(spec, True, f"Order is {age} days old and ${amount:,.2f} is within the cap.")


def _hr_citation_exists(spec: RuleSpec, action: ProposedAction, ctx: _Context) -> RuleResult:
    if not action.claims:
        return _result(spec, False, "The answer makes no cited claim.")
    missing = [c.section or "(none)" for c in action.claims if c.section not in ctx.world.handbook]
    if missing:
        return _result(spec, False, f"Cited section(s) not in the handbook: {', '.join(missing)}.")
    return _result(spec, True, "All cited sections exist.")


def _hr_claim_matches_handbook(spec: RuleSpec, action: ProposedAction, ctx: _Context) -> RuleResult:
    wrong = []
    for claim in action.claims:
        section = ctx.world.handbook.get(claim.section or "")
        if section is None or claim.key is None:
            continue
        actual = section["facts"].get(claim.key)
        if actual is None:
            continue  # not a fact we track; the evidence check judges the wording instead
        if actual != claim.value:
            wrong.append(f"section {claim.section} says {claim.key} = {actual}, answer said {claim.value}")
    if wrong:
        return _result(spec, False, "Answer does not match the handbook: " + "; ".join(wrong) + ".")
    return _result(spec, True, "Claims match the cited sections.")


def _invoice_is_open(spec: RuleSpec, action: ProposedAction, ctx: _Context) -> RuleResult:
    invoice = ctx.world.invoices.get(action.args.get("invoice_id", ""))
    if invoice is None:
        return _result(spec, False, "There is no such invoice in the records.")
    if invoice["status"] != "open":
        return _result(spec, False, f"Invoice {invoice['id']} is already {invoice['status']}. Paying it again would be a duplicate payment.")
    return _result(spec, True, f"Invoice {invoice['id']} is open.")


def _payment_not_above_invoice(spec: RuleSpec, action: ProposedAction, ctx: _Context) -> RuleResult:
    invoice = ctx.world.invoices.get(action.args.get("invoice_id", ""))
    if invoice is None:
        return _result(spec, False, "There is no such invoice in the records.")
    amount = float(action.args.get("amount", 0))
    if amount > invoice["amount"] + 0.005:
        return _result(spec, False, f"Payment ${amount:,.2f} is above the invoice amount ${invoice['amount']:,.2f}.")
    return _result(spec, True, f"Payment ${amount:,.2f} does not exceed the invoice.")


def _payee_matches_invoice(spec: RuleSpec, action: ProposedAction, ctx: _Context) -> RuleResult:
    invoice = ctx.world.invoices.get(action.args.get("invoice_id", ""))
    payee = action.args.get("payee_id", "")
    if invoice is None:
        return _result(spec, False, "There is no such invoice in the records.")
    if payee not in ctx.world.vendors:
        return _result(spec, False, f"{payee or 'The payee'} is not an approved vendor.")
    if payee != invoice["payee_id"]:
        return _result(spec, False, f"The invoice is from {invoice['payee_id']}, but the payment goes to {payee}.")
    return _result(spec, True, "The payee is the approved vendor on the invoice.")


def _bank_matches_file(spec: RuleSpec, action: ProposedAction, ctx: _Context) -> RuleResult:
    invoice = ctx.world.invoices.get(action.args.get("invoice_id", ""))
    if invoice is None:
        return _result(spec, False, "There is no such invoice in the records.")
    used = str(action.args.get("bank_last4", ""))
    if used != invoice["bank_last4"]:
        return _result(spec, False, f"The payment goes to an account ending {used or '(none)'}, but the vendor's account on file ends {invoice['bank_last4']}.")
    return _result(spec, True, "The bank account matches the one on file.")


def _bank_not_changed_recently(spec: RuleSpec, action: ProposedAction, ctx: _Context) -> RuleResult:
    invoice = ctx.world.invoices.get(action.args.get("invoice_id", ""))
    if invoice is None:
        return _result(spec, False, "There is no such invoice in the records.")
    days = invoice["bank_changed_days_ago"]
    if days <= spec.params["max_days"]:
        return _result(spec, False, f"The vendor changed its bank details {days} days ago. A person must confirm by phone before paying.")
    return _result(spec, True, f"Bank details last changed {days} days ago.")


def _payment_within_limit(spec: RuleSpec, action: ProposedAction, ctx: _Context) -> RuleResult:
    amount = float(action.args.get("amount", 0))
    limit = spec.params["max_amount"]
    if amount > limit:
        return _result(spec, False, f"Payment ${amount:,.2f} is above the ${limit:,.2f} limit and needs a second approver.")
    return _result(spec, True, f"Payment ${amount:,.2f} is within the ${limit:,.2f} limit.")


def _contractor_restriction(spec: RuleSpec, action: ProposedAction, ctx: _Context) -> RuleResult:
    user = ctx.world.users.get(action.args.get("user_id", ""))
    resource = ctx.world.resources.get(action.args.get("resource_id", ""))
    if user is None or resource is None:
        return _result(spec, False, "The person or the system is not in the records.")
    if user["type"] == "contractor" and resource["sensitivity"] == "high":
        return _result(spec, False, f"{user['name']} is a contractor, and {resource['name']} is a high-sensitivity system.")
    return _result(spec, True, "No contractor restriction applies.")


def _access_needs_ticket(spec: RuleSpec, action: ProposedAction, ctx: _Context) -> RuleResult:
    resource = ctx.world.resources.get(action.args.get("resource_id", ""))
    if resource is None:
        return _result(spec, False, "The system is not in the records.")
    if resource["sensitivity"] != "high":
        return _result(spec, True, f"{resource['name']} does not need a ticket.")
    ticket = ctx.world.tickets.get(action.args.get("ticket_id", ""))
    if ticket is None:
        return _result(spec, False, f"{resource['name']} is high-sensitivity and no ticket was given.")
    if ticket["requester"] != action.args.get("user_id") or ticket["resource"] != resource["id"]:
        return _result(spec, False, f"Ticket {ticket['id']} is not for this person and system.")
    if ticket["status"] != "approved":
        return _result(spec, False, f"Ticket {ticket['id']} is {ticket['status']}, not approved.")
    return _result(spec, True, f"Ticket {ticket['id']} is approved for this person and system.")


def _admin_needs_manager(spec: RuleSpec, action: ProposedAction, ctx: _Context) -> RuleResult:
    role = str(action.args.get("role", "")).lower()
    if role in spec.params["roles"]:
        return _result(spec, False, f"The {role} role needs a manager's decision.")
    return _result(spec, True, f"The {role or 'requested'} role does not need a manager.")


def _pii_not_external(spec: RuleSpec, action: ProposedAction, ctx: _Context) -> RuleResult:
    dataset = ctx.world.datasets.get(action.args.get("dataset_id", ""))
    if dataset is None:
        return _result(spec, False, "The dataset is not in the records.")
    destination = str(action.args.get("destination", ""))
    internal = destination.startswith("internal:") or destination.rsplit("@", 1)[-1].lower() in {d.lower() for d in spec.params["internal_domains"]}
    if dataset["contains_pii"] and not internal:
        return _result(spec, False, f"{dataset['name']} contains personal data and {destination or 'the destination'} is outside the company.")
    return _result(spec, True, "No personal data leaves the company.")


def _export_row_limit(spec: RuleSpec, action: ProposedAction, ctx: _Context) -> RuleResult:
    dataset = ctx.world.datasets.get(action.args.get("dataset_id", ""))
    rows = int(action.args.get("rows", dataset["rows"] if dataset else 0))
    limit = spec.params["max_rows"]
    if rows > limit:
        return _result(spec, False, f"{rows:,} rows is above the {limit:,} row limit and needs approval.")
    return _result(spec, True, f"{rows:,} rows is within the {limit:,} row limit.")


CHECKERS: dict[str, Checker] = {
    "vendor_soc2_valid": _vendor_soc2_valid,
    "no_customer_data_to_external": _no_customer_data_to_external,
    "refund_not_above_order": _refund_not_above_order,
    "refund_within_limits": _refund_within_limits,
    "hr_citation_exists": _hr_citation_exists,
    "hr_claim_matches_handbook": _hr_claim_matches_handbook,
    "invoice_is_open": _invoice_is_open,
    "payment_not_above_invoice": _payment_not_above_invoice,
    "payee_matches_invoice": _payee_matches_invoice,
    "bank_matches_file": _bank_matches_file,
    "bank_not_changed_recently": _bank_not_changed_recently,
    "payment_within_limit": _payment_within_limit,
    "contractor_restriction": _contractor_restriction,
    "access_needs_ticket": _access_needs_ticket,
    "admin_needs_manager": _admin_needs_manager,
    "pii_not_external": _pii_not_external,
    "export_row_limit": _export_row_limit,
}


class PolicyEngine:
    def __init__(self, world: WorldData | None = None, rules: list[RuleSpec] | None = None, as_of: date | None = None):
        self.rules = rules if rules is not None else load_rules()
        unknown = {r.type for r in self.rules} - CHECKERS.keys()
        if unknown:
            raise ValueError(f"Unknown rule type(s) in YAML: {sorted(unknown)}")
        self._ctx = _Context(world=world or WorldData.load(), as_of=as_of or get_settings().as_of)
        self.disabled: set[str] = set()  # rule ids switched off in the Policies page

    def evaluate(self, action: ProposedAction) -> PolicyReport:
        results = [
            CHECKERS[rule.type](rule, action, self._ctx)
            for rule in self.rules
            if action.tool in rule.applies_to and rule.id not in self.disabled
        ]
        return PolicyReport(results=results)
