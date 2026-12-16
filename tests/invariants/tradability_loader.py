# -*- coding: utf-8 -*-
"""I19：tradability_loader 默认契约与标签对齐等价（P-021）。"""
import numpy as np
import pandas as pd

from backtest.tradability_loader import (
    TradabilitySpec, _take_bool, _take_codes,
)

from .registry import Invariant, register


def check_i19(panel):
    spec = TradabilitySpec()
    if spec.policy.execute_at != "next_open":
        return False, "default execute_at=%r" % spec.policy.execute_at
    if spec.policy.t_plus_1 is not True:
        return False, "default t_plus_1=%r" % spec.policy.t_plus_1
    if (spec.mode != "auto" or spec.min_coverage != 0.99
            or spec.max_dates_per_chunk != 60):
        return False, "default spec fields mismatch"
    T = min(30, panel.close.shape[0])
    N = min(8, panel.close.shape[1])
    src_index = pd.to_datetime(panel.dates[:T])
    src_cols = pd.Index([str(c) for c in panel.codes[:N]])
    arr = np.arange(T * N, dtype=np.float32).reshape(T, N)
    flags = (arr.astype(int) % 2 == 0)
    index = src_index[::-1][:20]
    cols = pd.Index(list(src_cols[[3, 1, 7]]) + ["999999"])
    got = _take_codes(arr, src_index, src_cols, index, cols)
    expected = pd.DataFrame(arr, index=src_index, columns=src_cols).reindex(
        index=index, columns=cols).to_numpy(dtype=np.float32)
    same = (got == expected) | (np.isnan(got) & np.isnan(expected))
    if not same.all():
        return False, "_take_codes first_diff=%s" % (
            tuple(int(v) for v in np.argwhere(~same)[0]),)
    for fill in (False, True):
        got_b = _take_bool(flags, src_index, src_cols, index, cols, fill=fill)
        exp_b = pd.DataFrame(flags, index=src_index, columns=src_cols).reindex(
            index=index, columns=cols, fill_value=fill).to_numpy(dtype=bool)
        if not np.array_equal(got_b, exp_b):
            return False, "_take_bool(fill=%r) first_diff=%s" % (
                fill, tuple(int(v) for v in np.argwhere(got_b != exp_b)[0]))
    return True, "loader defaults + take_codes/take_bool alignment ok"


register(Invariant("I19_tradability_loader_alignment",
                   "backtest.tradability_loader", "equivalence",
                   "clean", check_i19))
