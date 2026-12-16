# -*- coding: utf-8 -*-
"""I15：pit_mask 上市前掩码不变量（P-048）。"""
import numpy as np
import pandas as pd

from backtest.pit_mask import apply_pre_listing_mask

from .registry import Invariant, register


def _same(a, b):
    return (a == b) | (np.isnan(a) & np.isnan(b))


def check_i15(panel):
    T, N = panel.close.shape
    dates = pd.to_datetime(panel.dates)
    codes = panel.codes
    orig = pd.DataFrame(panel.factor, index=dates, columns=codes)
    n_use = min(12, N)
    t0 = T // 3
    values = {}
    for j, code in enumerate(codes[:n_use]):
        mod = j % 4
        if mod == 0:
            values[str(code)] = dates[t0]
        elif mod == 1:
            values[str(code)] = dates[0]
        elif mod == 2:
            values[str(code)] = pd.NaT
        # mod == 3: 缺失（不进 Series）
    list_date = pd.Series(values)
    masked_frames, stats = apply_pre_listing_mask(
        {"f": orig}, list_date, enabled=True)
    arr0 = orig.to_numpy(dtype=float)
    arr1 = masked_frames["f"].to_numpy(dtype=float)
    for j, code in enumerate(codes):
        listed = values.get(str(code))
        col0, col1 = arr0[:, j], arr1[:, j]
        if listed is None or pd.isna(listed):
            if not _same(col0, col1).all():
                return False, "col=%s unmasked mismatch" % str(code)
            continue
        before = dates < listed
        if not np.isnan(col1[before]).all():
            return False, "col=%s pre-listing not NaN" % str(code)
        after = ~before
        if not _same(col0[after], col1[after]).all():
            return False, "col=%s post-listing altered" % str(code)
    removed = int(np.count_nonzero(~np.isnan(arr0) & np.isnan(arr1)))
    n_before = int(np.count_nonzero(~np.isnan(arr0)))
    n_after = int(np.count_nonzero(~np.isnan(arr1)))
    fstats = stats["factors"]["f"]
    if fstats["masked_cells"] != removed:
        return False, "masked_cells=%r actual=%r" % (fstats["masked_cells"], removed)
    if (fstats["before"], fstats["after"]) != (n_before, n_after):
        return False, "before/after=%r/%r actual=%r/%r" % (
            fstats["before"], fstats["after"], n_before, n_after)
    if fstats["before"] - fstats["after"] != fstats["masked_cells"]:
        return False, "before-after != masked_cells"
    raw_frames, stats0 = apply_pre_listing_mask(
        {"f": orig}, list_date, enabled=False)
    if not _same(raw_frames["f"].to_numpy(dtype=float), arr0).all():
        return False, "disabled path changed values"
    if stats0["factors"]["f"]["masked_cells"] != 0:
        return False, "disabled path masked_cells != 0"
    return True, "pit mask pre-listing/disabled identity ok"


register(Invariant("I15_pit_mask_pre_listing", "backtest.pit_mask",
                   "invariant", "clean", check_i15))
