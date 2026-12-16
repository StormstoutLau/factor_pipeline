# -*- coding: utf-8 -*-
"""I17：report 假设披露五键门禁与渲染（P-040）。"""
from backtest.report import (
    REQUIRED_ASSUMPTION_KEYS, AssumptionDisclosureError, BacktestReport,
    _validate_assumptions, build_assumptions, render_markdown,
)

from .registry import Invariant, register


def check_i17(panel):
    alignment = {
        "price_basis": "close",
        "execution_timing": "same_close",
        "pit_status": "declared_before_close",
    }
    assumptions = build_assumptions(tradability_block=None, alignment=alignment)
    for key in REQUIRED_ASSUMPTION_KEYS:
        if key not in assumptions or assumptions[key] is None:
            return False, "missing required key=%s" % key
    try:
        _validate_assumptions("f1", assumptions)
    except AssumptionDisclosureError as exc:
        return False, "valid assumptions rejected: %s" % exc
    for key in REQUIRED_ASSUMPTION_KEYS:
        bad = dict(assumptions)
        bad.pop(key)
        try:
            _validate_assumptions("f1", bad)
        except AssumptionDisclosureError:
            continue
        return False, "missing key %s not rejected" % key
    bad = dict(assumptions)
    bad["short_leg_unmodeled"] = "yes"
    try:
        _validate_assumptions("f1", bad)
        return False, "non-bool short_leg_unmodeled not rejected"
    except AssumptionDisclosureError:
        pass
    rep = BacktestReport(title="t", generated_by="inv",
                         factors={}, assumptions={"f1": assumptions})
    md = render_markdown(rep)
    if "## 假设与限制" not in md:
        return False, "markdown missing 假设与限制"
    header = "| factor | " + " | ".join(REQUIRED_ASSUMPTION_KEYS) + " |"
    if header not in md:
        return False, "markdown missing assumptions table header"
    row = "| f1 | " + " | ".join(
        str(assumptions[key]) for key in REQUIRED_ASSUMPTION_KEYS) + " |"
    if row not in md:
        return False, "markdown missing f1 row"
    return True, "assumptions gate + markdown ok"


register(Invariant("I17_report_assumptions_gate", "backtest.report",
                   "invariant", "clean", check_i17))
