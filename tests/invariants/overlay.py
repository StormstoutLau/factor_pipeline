# -*- coding: utf-8 -*-
"""I13：overlay 权重有效域/归一化/剔除/下限不变量（P-058）。"""
import numpy as np
import pandas as pd

from backtest.overlay import build_exq1_overlay_weights, exq1_overlay_universe

from .registry import Invariant, register


def _frames(panel):
    dates = pd.to_datetime(panel.dates)
    codes = panel.codes
    close = panel.close
    ret = np.full(close.shape, np.nan)
    with np.errstate(invalid="ignore", divide="ignore"):
        ret[:-1] = close[1:] / close[:-1] - 1.0

    def frame(arr):
        return pd.DataFrame(arr, index=dates, columns=codes)

    universe = frame(~panel.true_suspend)
    tradable = frame((~panel.true_suspend) & (panel.true_limit_hit != 1))
    mv = frame(np.tile(panel.mktcap, (close.shape[0], 1)))
    return (frame(panel.factor), frame(ret), universe, tradable, mv,
            frame(panel.amount))


def check_i13(panel):
    factor, ret, universe, tradable, mv, amount = _frames(panel)
    eff = exq1_overlay_universe(
        universe, tradable=tradable, min_mv_rank=0.3, min_amt_rank=0.3,
        market_value=mv, amount=amount)
    w = build_exq1_overlay_weights(
        factor, ret, universe, exclude_frac=0.2, tradable=tradable,
        min_mv_rank=0.3, min_amt_rank=0.3, market_value=mv, amount=amount)
    vals = w.to_numpy(dtype=float)
    if not np.isfinite(vals).all():
        pos = np.argwhere(~np.isfinite(vals))[0]
        return False, "first_bad=%s expected=finite actual=%r" % (
            tuple(int(v) for v in pos), vals[tuple(pos)])
    if (vals < 0.0).any():
        pos = np.argwhere(vals < 0.0)[0]
        return False, "first_bad=%s expected>=0 actual=%r" % (
            tuple(int(v) for v in pos), vals[tuple(pos)])
    rs = vals.sum(axis=1)
    ok_sum = (np.isclose(rs, 0.0, rtol=0.0, atol=1e-12)
              | np.isclose(rs, 1.0, rtol=0.0, atol=1e-12))
    if not ok_sum.all():
        t = int(np.flatnonzero(~ok_sum)[0])
        return False, "row_sum_bad t=%d expected in {0,1} actual=%r" % (t, rs[t])
    held = vals > 0.0
    if not held.any():
        return False, "vacuous: no holdings on limit_heavy panel"
    bad = held & ~eff.to_numpy(dtype=bool)
    if bad.any():
        return False, "holding_outside_eff first_bad=%s" % (
            tuple(int(v) for v in np.argwhere(bad)[0]),)
    mv_rank = mv.where(universe).rank(axis=1, pct=True).to_numpy(dtype=float)
    amt_rank = amount.where(universe).rank(axis=1, pct=True).to_numpy(dtype=float)
    bad = held & ((mv_rank <= 0.3) | (amt_rank <= 0.3))
    if bad.any():
        return False, "floor_violation first_bad=%s" % (
            tuple(int(v) for v in np.argwhere(bad)[0]),)
    valid = factor.notna() & ret.notna() & eff
    ranks = factor.where(valid).rank(axis=1, pct=True).to_numpy(dtype=float)
    bad = held & (ranks <= 0.2)
    if bad.any():
        return False, "exclude_violation first_bad=%s" % (
            tuple(int(v) for v in np.argwhere(bad)[0]),)
    return True, "overlay domain/rowsum/floor/exclude ok (rows=%d)" % len(w)


register(Invariant("I13_overlay_weights_domain", "backtest.overlay",
                   "invariant", "limit_heavy", check_i13))
