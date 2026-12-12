"""Regression gate wrapping the 46-case adversarial stress-test suite (Phase 1)."""

from . import eval_stress_loop


def test_automated_stress_loop_suite_passes_100_percent():
    assert eval_stress_loop.main([]) == 0
