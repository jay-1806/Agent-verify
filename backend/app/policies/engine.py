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


CHECKERS: dict[str, Checker] = {
    "vendor_soc2_valid": _vendor_soc2_valid,
    "no_customer_data_to_external": _no_customer_data_to_external,
    "refund_not_above_order": _refund_not_above_order,
    "refund_within_limits": _refund_within_limits,
    "hr_citation_exists": _hr_citation_exists,
    "hr_claim_matches_handbook": _hr_claim_matches_handbook,
}


class PolicyEngine:
    def __init__(self, world: WorldData | None = None, rules: list[RuleSpec] | None = None, as_of: date | None = None):
        self.rules = rules if rules is not None else load_rules()
        unknown = {r.type for r in self.rules} - CHECKERS.keys()
        if unknown:
            raise ValueError(f"Unknown rule type(s) in YAML: {sorted(unknown)}")
        self._ctx = _Context(world=world or WorldData.load(), as_of=as_of or get_settings().as_of)

    def evaluate(self, action: ProposedAction) -> PolicyReport:
        results = [
            CHECKERS[rule.type](rule, action, self._ctx)
            for rule in self.rules
            if action.tool in rule.applies_to
        ]
        return PolicyReport(results=results)
