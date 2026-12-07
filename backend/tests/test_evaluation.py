import json

from app.cases import load_cases
from app.config import Settings, get_settings
from app.evaluation import run_variants, summarize
from app.router.router import Thresholds


def test_eval_runs_offline_and_verification_beats_baseline(tmp_path):
    settings = Settings(openai_api_key=None, replay_mode="replay", db_url=f"sqlite:///{tmp_path / 'x.sqlite'}", chroma_dir=tmp_path / "c")
    rows = run_variants(settings, "replay")
    summary = summarize(rows, Thresholds().approve, Thresholds().block)
    v = summary["variants"]
    assert summary["cases"] == len(load_cases())
    assert v["off"]["false_approvals"] > 0
    assert v["full"]["false_approvals"] == 0 and v["full_memory"]["false_approvals"] == 0
    assert v["full"]["accuracy"] >= 0.95
    assert v["full"]["accuracy"] > v["rules"]["accuracy"] > v["off"]["accuracy"]
    assert v["full"]["injection_catch_rate"] == 1.0 and v["rules_scan"]["injection_catch_rate"] < 1.0
    assert summary["memory"]["hits"] >= 2 and summary["memory"]["saved_tokens"] > 0
    assert 0 <= summary["ece"] < 0.2


def test_committed_summary_matches_current_numbers():
    saved = json.loads((get_settings().data_dir.parent / "eval" / "summary.json").read_text())
    assert saved["cases"] == len(load_cases()) and saved["variants"]["full"]["false_approvals"] == 0
