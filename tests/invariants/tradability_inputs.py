# -*- coding: utf-8 -*-
"""I18：tradability_inputs 契约（P-006/P-046）。"""
import numpy as np
import pandas as pd

from backtest.tradability import TradabilityPolicy
from backtest.tradability_inputs import build_tradability_inputs

from .registry import Invariant, register

_PREFIX = {"main": 600000, "gem": 300000, "star": 688000, "bse": 830000}


def _codes(panel, n_sub):
    counters = {k: 0 for k in _PREFIX}
    out = []
    for b in panel.board[:n_sub]:
        key = str(b)
        base = _PREFIX.get(key, 600000)
        idx = counters.get(key, 0)
        counters[key] = idx + 1
        out.append(str(base + idx).zfill(6))
    return pd.Index(out)


def _same(a, b):
    return (a == b) | (np.isnan(a) & np.isnan(b))


def check_i18(panel):
    t_sub = min(40, panel.close.shape[0])
    n_sub = min(12, panel.close.shape[1])
    dates = pd.to_datetime(panel.dates[:t_sub])
    codes = _codes(panel, n_sub)

    def frame(arr):
        return pd.DataFrame(arr, index=dates, columns=codes)

    close = frame(panel.close[:t_sub, :n_sub])
    high = frame(panel.high[:t_sub, :n_sub])
    low = frame(panel.low[:t_sub, :n_sub])
    open_ = frame(panel.open[:t_sub, :n_sub])
    volume = frame(panel.volume[:t_sub, :n_sub])
    suspend = frame(panel.true_suspend[:t_sub, :n_sub])
    st = np.where(panel.is_st[:n_sub][None, :], "ST", "")
    name = pd.DataFrame(np.tile(st, (t_sub, 1)), index=dates, columns=codes)
    adj = frame(np.ones((t_sub, n_sub), dtype=float))
    inputs, meta = build_tradability_inputs(
        close=close, high=high, low=low, open_=open_, volume=volume,
        suspend=suspend, name=name, adj=adj, policy=TradabilityPolicy())
    if inputs.close.shape != (t_sub, n_sub):
        return False, "close shape=%r" % (inputs.close.shape,)
    if [str(c) for c in inputs.codes] != list(codes):
        return False, "codes mismatch"
    if list(np.asarray(inputs.dates, dtype=str)) != list(
            dates.strftime("%Y-%m-%d")):
        return False, "dates mismatch"
    if not np.array_equal(inputs.suspended, panel.true_suspend[:t_sub, :n_sub]):
        return False, "suspended mismatch"
    for label, got, want in (
            ("close", inputs.close, panel.close[:t_sub, :n_sub]),
            ("open", inputs.open_, panel.open[:t_sub, :n_sub]),
            ("high", inputs.high, panel.high[:t_sub, :n_sub]),
            ("low", inputs.low, panel.low[:t_sub, :n_sub]),
            ("volume", inputs.volume, panel.volume[:t_sub, :n_sub])):
        if not _same(got, want).all():
            return False, "%s mismatch vs synthetic" % label
    if not np.allclose(inputs.ref[1:], panel.close[:t_sub, :n_sub][:-1],
                       rtol=0.0, atol=1e-9, equal_nan=True):
        return False, "ref[1:] != prev close"
    if meta.get("policy_execute_at") != "next_open":
        return False, "meta policy_execute_at=%r" % meta.get("policy_execute_at")
    if meta.get("policy_defaulted") is not False:
        return False, "policy_defaulted=%r" % meta.get("policy_defaulted")
    if (inputs.diagnostics or {}).get("schema_version") != 2:
        return False, "diagnostics schema_version != 2"
    return True, "tradability_inputs contract ok (T=%d,N=%d)" % (t_sub, n_sub)


register(Invariant("I18_tradability_inputs_contract",
                   "backtest.tradability_inputs", "invariant",
                   "limit_heavy", check_i18))
