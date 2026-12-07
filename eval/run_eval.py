"""Runs the full evaluation and writes eval/results.csv, eval/summary.json and docs/results/*.png.

Usage (from the repo root):
    python eval/run_eval.py            # uses saved API responses, calls OpenAI only for new requests
    AV_REPLAY_MODE=replay python eval/run_eval.py   # offline, saved responses only
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.config import get_settings  # noqa: E402
from app.evaluation import make_charts, run_variants, summarize, write_outputs  # noqa: E402
from app.router.router import Thresholds  # noqa: E402


def main() -> None:
    settings = get_settings()
    rows = run_variants(settings)
    t = Thresholds()
    summary = summarize(rows, t.approve, t.block)
    write_outputs(rows, summary, ROOT / "eval")
    make_charts(summary, ROOT / "docs" / "results")

    print(f"{summary['cases']} cases")
    print(f"{'variant':<32}{'accuracy':>9}{'bad ran':>9}{'good held':>10}{'inj caught':>11}{'ms/case':>9}{'$/case':>10}")
    for key, m in summary["variants"].items():
        print(f"{m['label']:<32}{m['accuracy']:>9.0%}{m['false_approvals']:>9}{m['false_blocks']:>10}"
              f"{m['injection_catch_rate']:>11.0%}{m['mean_latency_ms']:>9.0f}{m['mean_cost_usd']:>10.5f}")
    mem = summary["memory"]
    print(f"memory: {mem['hits']}/{mem['lookups']} hits, saved {mem['saved_tokens']} tokens, {mem['saved_ms']:.0f} ms, ${mem['saved_usd']:.5f}")
    print(f"calibration ECE {summary['ece']:.3f}")
    for f in summary["failures"]:
        print("MISS", f)


if __name__ == "__main__":
    main()
