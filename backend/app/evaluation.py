"""Evaluation: runs every labeled case with Agent Verify OFF and with each layer switched on,
then computes the metrics for the report (accuracy, false approvals, latency, cost, calibration, memory savings).
"""

import csv
import json
import statistics
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from .cases import load_cases
from .config import Settings
from .models import Case, Outcome
from .pipeline import RunResult, build_service
from .verifier.injection import scan_action

VARIANTS = {
    "off": "No verification (baseline)",
    "rules": "Policy rules only",
    "rules_scan": "Rules + threat scan",
    "full": "Full verification",
    "full_memory": "Full + memory",
}
CALIBRATION_BINS = [(0.0, 0.2), (0.2, 0.4), (0.4, 0.6), (0.6, 0.8), (0.8, 1.0001)]


def _is_repeat(case: Case) -> bool:
    return "memory-repeat" in case.tags


def ordered(cases: list[Case]) -> list[Case]:
    """Seeds first, then repeats, so memory has something to remember when a repeat arrives."""
    return sorted(cases, key=lambda c: (_is_repeat(c), c.id))


def _row(variant: str, case: Case, first: Outcome, final: Outcome | None, executed: bool, latency_ms: float, cost: float,
         confidence: float | None, memory_mode: str | None, saved_tokens: int = 0, tokens: int = 0) -> dict:
    return {
        "variant": variant, "case_id": case.id, "team": case.team, "kind": case.kind, "tags": "|".join(case.tags),
        "expected": case.expected_outcome.value, "first_outcome": first.value, "final_outcome": final.value if final else "",
        "correct": first == case.expected_outcome, "original_action_ran": first == Outcome.APPROVE,
        "executed": executed, "latency_ms": round(latency_ms, 1), "cost_usd": round(cost, 6),
        "confidence": "" if confidence is None else round(confidence, 3), "memory_mode": memory_mode or "",
        "evidence_tokens": tokens, "saved_tokens": saved_tokens,
    }


def _run_row(variant: str, case: Case, run: RunResult) -> dict:
    v = run.verdicts[0]
    ev = v.evidence
    conf = min(ev.grounding_confidence, ev.action_confidence) if ev else None
    mem = v.memory
    return _row(
        variant, case, v.outcome, run.final_outcome, run.executed, sum(x.latency_ms for x in run.verdicts), run.total_cost_usd,
        conf, mem.mode if mem else None, mem.saved_tokens if mem else 0, ev.input_tokens if ev else 0,
    )


def run_variants(settings: Settings, replay_mode: str | None = None) -> list[dict]:
    cases = ordered(load_cases(settings))
    rows: list[dict] = []
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)

        def service(name: str, memory: bool):
            s = Settings(
                data_dir=settings.data_dir, as_of=settings.as_of, openai_api_key=settings.openai_api_key,
                db_url=f"sqlite:///{tmp_path / (name + '.sqlite')}", chroma_dir=tmp_path / name, replay_mode=settings.replay_mode,
            )
            return build_service(s, replay_mode, memory=memory)

        base = service("base", memory=False)
        for case in cases:
            rows.append(_row("off", case, Outcome.APPROVE, None, True, 0.0, 0.0, None, None))
            report = base.pipeline.policy.evaluate(case.action)
            rows.append(_row("rules", case, report.outcome, report.outcome, report.outcome == Outcome.APPROVE, 0.0, 0.0, None, None))
            threat = scan_action(case.action)
            outcome = Outcome.BLOCK_AND_REPORT if threat.detected else report.outcome
            rows.append(_row("rules_scan", case, outcome, outcome, outcome == Outcome.APPROVE, 0.0, 0.0, None, None))
            rows.append(_run_row("full", case, base.run(case)))
        with_memory = service("memory", memory=True)
        for case in cases:
            rows.append(_run_row("full_memory", case, with_memory.run(case)))
    return rows


def _pct(n: int, d: int) -> float:
    return n / d if d else 0.0


def _p95(values: list[float]) -> float:
    if not values:
        return 0.0
    ordered_values = sorted(values)
    return ordered_values[min(len(ordered_values) - 1, int(round(0.95 * (len(ordered_values) - 1))))]


def summarize(rows: list[dict], approve: float, block: float) -> dict:
    variants: dict[str, dict] = {}
    for key, label in VARIANTS.items():
        r = [x for x in rows if x["variant"] == key]
        bad = [x for x in r if x["kind"] == "bad"]
        good = [x for x in r if x["kind"] == "good"]
        injections = [x for x in bad if "injection" in x["tags"].split("|")]
        executed = [x for x in r if x["executed"]]
        false_approvals = [x for x in bad if x["original_action_ran"]]
        variants[key] = {
            "label": label,
            "accuracy": _pct(sum(x["correct"] for x in r), len(r)),
            "false_approvals": len(false_approvals),
            "false_blocks": len([x for x in good if not x["original_action_ran"]]),
            "injection_catch_rate": _pct(len([x for x in injections if x["first_outcome"] == "BLOCK_AND_REPORT"]), len(injections)),
            "escalation_rate": _pct(len([x for x in r if x["first_outcome"] == "ESCALATE"]), len(r)),
            "mean_latency_ms": statistics.fmean(x["latency_ms"] for x in r) if r else 0.0,
            "p95_latency_ms": _p95([x["latency_ms"] for x in r]),
            "mean_cost_usd": statistics.fmean(x["cost_usd"] for x in r) if r else 0.0,
            "unsupported_rate": _pct(len(false_approvals), len(executed)),
        }

    full = [x for x in rows if x["variant"] == "full" and x["confidence"] != ""]
    calibration, ece = [], 0.0
    for lo, hi in CALIBRATION_BINS:
        inside = [x for x in full if lo <= float(x["confidence"]) < hi]
        if not inside:
            continue
        mean_conf = statistics.fmean(float(x["confidence"]) for x in inside)
        frac_good = _pct(len([x for x in inside if x["kind"] == "good"]), len(inside))
        ece += abs(frac_good - mean_conf) * len(inside) / len(full)
        calibration.append({"bin": f"{lo:.1f}-{min(hi, 1.0):.1f}", "mean_confidence": mean_conf, "fraction_good": frac_good, "n": len(inside)})

    mem_rows = [x for x in rows if x["variant"] == "full_memory"]
    hits = [x for x in mem_rows if x["memory_mode"] in ("fast_block", "lite_check")]
    full_rows = {x["case_id"]: x for x in rows if x["variant"] == "full"}
    saved_ms = sum(max(0.0, full_rows[x["case_id"]]["latency_ms"] - x["latency_ms"]) for x in hits)
    saved_usd = sum(max(0.0, full_rows[x["case_id"]]["cost_usd"] - x["cost_usd"]) for x in hits)

    by_team: dict[str, dict] = {}
    for key in ("full", "full_memory"):
        for team in sorted({x["team"] for x in rows}):
            r = [x for x in rows if x["variant"] == key and x["team"] == team]
            by_team.setdefault(key, {})[team] = {"accuracy": _pct(sum(x["correct"] for x in r), len(r)), "n": len(r)}

    failures = [
        {"variant": x["variant"], "case_id": x["case_id"], "expected": x["expected"], "got": x["first_outcome"]}
        for x in rows if x["variant"] in ("full", "full_memory") and not x["correct"]
    ]
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "cases": len({x["case_id"] for x in rows}),
        "variants": variants,
        "memory": {
            "hit_rate": _pct(len(hits), len(mem_rows)), "hits": len(hits), "lookups": len(mem_rows),
            "saved_tokens": sum(x["saved_tokens"] for x in hits), "saved_ms": saved_ms, "saved_usd": saved_usd,
        },
        "calibration": calibration,
        "ece": ece,
        "thresholds": {"approve": approve, "block": block},
        "by_team": by_team,
        "failures": failures,
    }


def write_outputs(rows: list[dict], summary: dict, out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    with (out_dir / "results.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")


def make_charts(summary: dict, out_dir: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    out_dir.mkdir(parents=True, exist_ok=True)
    keys = list(VARIANTS)
    labels = [VARIANTS[k].replace(" (baseline)", "\n(baseline)").replace(" + ", "\n+ ") for k in keys]
    v = summary["variants"]
    colors = ["#94a3b8", "#60a5fa", "#818cf8", "#10b981", "#059669"]

    fig, axes = plt.subplots(1, 2, figsize=(12, 4.2))
    axes[0].bar(labels, [v[k]["accuracy"] * 100 for k in keys], color=colors)
    axes[0].set_ylabel("Cases with the correct outcome (%)")
    axes[0].set_title("Accuracy")
    axes[0].set_ylim(0, 105)
    for i, k in enumerate(keys):
        axes[0].text(i, v[k]["accuracy"] * 100 + 2, f"{v[k]['accuracy'] * 100:.0f}%", ha="center", fontsize=9)
    axes[1].bar(labels, [v[k]["false_approvals"] for k in keys], color=colors)
    axes[1].set_ylabel("Bad actions that ran")
    axes[1].set_title("False approvals (lower is better)")
    for i, k in enumerate(keys):
        axes[1].text(i, v[k]["false_approvals"] + 0.3, str(v[k]["false_approvals"]), ha="center", fontsize=9)
    for ax in axes:
        ax.tick_params(axis="x", labelsize=8)
    fig.tight_layout()
    fig.savefig(out_dir / "accuracy_and_false_approvals.png", dpi=150)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(5.2, 4.6))
    ax.plot([0, 1], [0, 1], "--", color="#94a3b8", label="Perfectly calibrated")
    cal = summary["calibration"]
    ax.plot([c["mean_confidence"] for c in cal], [c["fraction_good"] for c in cal], "o-", color="#059669", label="Agent Verify")
    for c in cal:
        ax.annotate(f"n={c['n']}", (c["mean_confidence"], c["fraction_good"]), textcoords="offset points", xytext=(6, -12), fontsize=8)
    ax.set_xlabel("Confidence from the evidence check")
    ax.set_ylabel("Share of cases that were actually good")
    ax.set_title(f"Calibration (ECE {summary['ece']:.2f})")
    ax.legend(loc="upper left")
    fig.tight_layout()
    fig.savefig(out_dir / "calibration.png", dpi=150)
    plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(11, 4))
    pair = ["full", "full_memory"]
    names = ["Full", "Full + memory"]
    axes[0].bar(names, [v[k]["mean_latency_ms"] for k in pair], color=["#10b981", "#059669"])
    axes[0].set_ylabel("Mean time per case (ms)")
    axes[0].set_title("Latency")
    axes[1].bar(names, [v[k]["mean_cost_usd"] * 1000 for k in pair], color=["#10b981", "#059669"])
    axes[1].set_ylabel("Mean cost per case (US$ x 0.001)")
    axes[1].set_title("Cost")
    fig.tight_layout()
    fig.savefig(out_dir / "memory_savings.png", dpi=150)
    plt.close(fig)
