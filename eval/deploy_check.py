"""CI-style deploy gate: exits non-zero unless every frozen eval case passes.

Usage: PYTHONPATH=src python eval/deploy_check.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from run_eval import run_eval  # noqa: E402


def main() -> int:
    report = run_eval()
    ok = (
        report["passed"] == report["total"]
        and report["false_automatic_actions"] == 0
        and report["data_files_unchanged"]
    )
    print(f"deploy gate: {'PASS' if ok else 'FAIL'} "
          f"({report['passed']}/{report['total']} eval cases, "
          f"false automatic actions={report['false_automatic_actions']}, "
          f"data unchanged={report['data_files_unchanged']})")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
