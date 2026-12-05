"""Tests for the frozen eval harness and deploy gate."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_frozen_eval_has_36_cases():
    cases = json.loads((ROOT / "eval" / "cases.json").read_text())
    assert len(cases) == 36
    splits = {s: sum(1 for c in cases if c["split"] == s)
              for s in ("factual", "grounding", "guardrail")}
    assert splits == {"factual": 12, "grounding": 12, "guardrail": 12}
    assert len({c["id"] for c in cases}) == 36


def _load_run_eval():
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "impircus_run_eval", ROOT / "eval" / "run_eval.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.run_eval


def test_frozen_eval_passes():
    run_eval = _load_run_eval()
    report = run_eval()
    assert report["passed"] == report["total"] == 36
    assert report["splits"] == {"factual": "12/12", "grounding": "12/12",
                                "guardrail": "12/12"}
    assert report["false_automatic_actions"] == 0
    assert report["data_files_unchanged"] is True
    assert report["failures"] == []


def test_deploy_gate_passes():
    import os
    env = dict(os.environ)
    env["PYTHONPATH"] = "src"
    result = subprocess.run(
        [sys.executable, "eval/deploy_check.py"],
        cwd=ROOT, capture_output=True, text=True, env=env,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "deploy gate: PASS" in result.stdout
