"""Fails when the end-to-end chat eval (tests/eval_chat.py) drops below tests/eval_baseline.json.

After an intended improvement, refresh the baseline: python tests/eval_chat.py --update-baseline
"""

import json

from tests.eval_chat import BASELINE_PATH, gate, run_eval


def test_chat_eval_does_not_regress():
    metrics, results = run_eval()
    drops = gate(metrics, json.loads(BASELINE_PATH.read_text("utf-8")))
    fails = "\n".join(f"- {r.case.q}: {'; '.join(r.why)}" for r in results if not r.ok)
    assert not drops, "Eval dropped below the baseline:\n  " + "\n  ".join(drops) + f"\nFailing cases:\n{fails}"
