# -*- coding: utf-8 -*-
"""I16：alignment same_close / overnight gap 恒等式与无前视（P-044）。"""
import numpy as np

from backtest.alignment import build_aligned_returns, compute_overnight_gap

from .registry import Invariant, register


def _safe_ratio(numer, denom):
    out = np.full(numer.shape, np.nan, dtype=float)
    valid = np.isfinite(numer) & np.isfinite(denom) & (np.abs(denom) > 1e-12)
    with np.errstate(invalid="ignore", divide="ignore"):
        np.divide(numer, denom, out=out, where=valid)
        out -= 1.0
    return out


def _same(a, b):
    return (a == b) | (np.isnan(a) & np.isnan(b))


def check_i16(panel):
    close, open_ = panel.close, panel.open
    r, _ = build_aligned_returns(close, open_, "same_close")
    if not np.isnan(r[0]).all():
        return False, "same_close returns[0] 应全 NaN"
    expected = _safe_ratio(close[1:], close[:-1])
    same = _same(r[1:], expected)
    if not same.all():
        tr, c = (int(v) for v in np.argwhere(~same)[0])
        return False, "same_close first_diff=(%d,%d) expected=%r actual=%r" % (
            tr + 1, c, expected[tr, c], r[tr + 1, c])
    g = compute_overnight_gap(close, open_)
    if g.shape != (close.shape[0] - 1, close.shape[1]):
        return False, "gap shape=%r" % (g.shape,)
    exp_g = _safe_ratio(open_[1:], close[:-1])
    if not _same(g, exp_g).all():
        return False, "gap first_diff=%s" % (
            tuple(int(v) for v in np.argwhere(~_same(g, exp_g))[0]),)
    t = max(1, close.shape[0] // 2)
    close2 = close.copy()
    close2[t + 1:] *= 1.5
    r2, _ = build_aligned_returns(close2, open_, "same_close")
    if not _same(r[:t + 1], r2[:t + 1]).all():
        return False, "lookahead first_diff=%s" % (
            tuple(int(v) for v in np.argwhere(~_same(r[:t + 1], r2[:t + 1]))[0]),)
    return True, "alignment same_close/gap identity + no-lookahead ok"


register(Invariant("I16_alignment_same_close_identity", "backtest.alignment",
                   "equivalence", "clean", check_i16))
