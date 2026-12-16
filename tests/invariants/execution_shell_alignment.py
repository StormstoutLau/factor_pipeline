# -*- coding: utf-8 -*-
"""I20：execution.shell.alignment 双恒等残差守卫（P-046/P-008）。"""
from backtest.execution.shell.alignment import (
    _apply_identity_guard, _identity_failed,
)

from .registry import Invariant, register


def check_i20(panel):
    totals = {
        "A_matched": 100, "C": 100, "D": 50, "A_full": 100,
        "minute_only": 100, "daily_matched": 200,
        "daily_full": 250, "minute": 100,
    }
    if _identity_failed(totals):
        return False, "exact totals 被判残差非 0"
    out = _apply_identity_guard({"x": 1}, totals)
    if out != {"x": 1} or "alignment_identity_failed" in out:
        return False, "success path injected flag: %r" % (out,)
    for key in ("A_matched", "D"):
        bad = dict(totals)
        bad[key] = bad[key] + 1
        if not _identity_failed(bad):
            return False, "perturb %s not detected" % key
        flagged = _apply_identity_guard({}, bad)
        if flagged.get("alignment_identity_failed") is not True:
            return False, "perturb %s not flagged" % key
    return True, "identity guard exact/nonzero ok"


register(Invariant("I20_execution_alignment_identity",
                   "backtest.execution.shell.alignment", "invariant",
                   "clean", check_i20))
