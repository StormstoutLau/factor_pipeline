# -*- coding: utf-8 -*-
"""P-059：新模块端到端集成（E2E-1~3，合成面板，不依赖 E:\\）。"""
import numpy as np
import pandas as pd
import pytest

from backtest.alignment import PITViolationError, build_aligned_returns, validate_pit
from backtest.overlay import build_exq1_overlay_weights, exq1_overlay_universe
from backtest.pit_mask import apply_pre_listing_mask
from backtest.tradability import TradabilityPolicy
from backtest.tradability_inputs import build_tradability_inputs
from factor_pipeline.pipelines_v2 import (
    FactorProcessingPipelineV2, PipelineV2Config,
)
from factor_pipeline.streaming import transform_pipeline_streaming
from tests.synthetic import SCENARIOS, build_panel

_PREFIX = {"main": 600000, "gem": 300000, "star": 688000, "bse": 830000}


def _codes(panel, n):
    counters = {k: 0 for k in _PREFIX}
    out = []
    for b in panel.board[:n]:
        key = str(b)
        idx = counters.get(key, 0)
        counters[key] = idx + 1
        out.append(str(_PREFIX.get(key, 600000) + idx).zfill(6))
    return pd.Index(out)


def _overlay_frames(panel):
    dates = pd.to_datetime(panel.dates)
    close = panel.close
    ret = np.full(close.shape, np.nan)
    with np.errstate(invalid="ignore", divide="ignore"):
        ret[:-1] = close[1:] / close[:-1] - 1.0

    def frame(arr):
        return pd.DataFrame(arr, index=dates, columns=panel.codes)

    return (frame(panel.factor), frame(ret),
            frame(~panel.true_suspend),
            frame((~panel.true_suspend) & (panel.true_limit_hit != 1)),
            frame(np.tile(panel.mktcap, (close.shape[0], 1))),
            frame(panel.amount))


def _assert_overlay_weights(w, eff, factor, ret, exclude_frac=0.2):
    """权重域/行和/非退化/持仓域/剔除约束（rank 独立重算）。"""
    vals = w.to_numpy(dtype=float)
    assert np.isfinite(vals).all() and (vals >= 0).all()
    rs = vals.sum(axis=1)
    assert ((np.isclose(rs, 0.0, rtol=0.0, atol=1e-12))
            | (np.isclose(rs, 1.0, rtol=0.0, atol=1e-12))).all()
    held = vals > 0
    assert held.any()
    assert not (held & ~eff.to_numpy(dtype=bool)).any()
    valid = factor.notna() & ret.notna() & eff
    ranks = factor.where(valid).rank(axis=1, pct=True).to_numpy(dtype=float)
    assert not (held & (ranks <= exclude_frac)).any()


def test_overlay_e2e_from_synthetic_panel():
    """E2E-1：合成面板 → overlay 有效域/权重闭环。"""
    panel = build_panel(SCENARIOS["limit_heavy"])
    factor, ret, universe, tradable, mv, amount = _overlay_frames(panel)
    eff = exq1_overlay_universe(universe, tradable=tradable)
    w = build_exq1_overlay_weights(
        factor, ret, universe, exclude_frac=0.2, tradable=tradable)
    w2 = build_exq1_overlay_weights(
        factor, ret, universe, exclude_frac=0.2, tradable=tradable,
        min_mv_rank=None, min_amt_rank=None)
    np.testing.assert_array_equal(w.to_numpy(), w2.to_numpy())
    _assert_overlay_weights(w, eff, factor, ret)

    wf = build_exq1_overlay_weights(
        factor, ret, universe, exclude_frac=0.2, tradable=tradable,
        min_mv_rank=0.3, min_amt_rank=0.3, market_value=mv, amount=amount)
    efff = exq1_overlay_universe(
        universe, tradable=tradable, min_mv_rank=0.3, min_amt_rank=0.3,
        market_value=mv, amount=amount)
    _assert_overlay_weights(wf, efff, factor, ret)
    held = wf.to_numpy(dtype=float) > 0
    mv_rank = mv.where(universe).rank(axis=1, pct=True).to_numpy(dtype=float)
    amt_rank = amount.where(universe).rank(axis=1, pct=True).to_numpy(dtype=float)
    assert not (held & ((mv_rank <= 0.3) | (amt_rank <= 0.3))).any()


def test_streaming_matches_batch_e2e():
    """E2E-2：合成面板 → 批量 vs 流式管线逐位一致。"""
    panel = build_panel(SCENARIOS["clean"])
    t_sub = min(60, panel.close.shape[0])
    n_sub = min(15, panel.close.shape[1])
    dates = pd.to_datetime(panel.dates[:t_sub])
    codes = panel.codes[:n_sub]
    df = pd.DataFrame(panel.factor[:t_sub, :n_sub], index=dates, columns=codes)
    industry = pd.Series(panel.industry[:n_sub], index=codes)
    mktcap = pd.DataFrame(
        np.tile(panel.mktcap[:n_sub], (t_sub, 1)), index=dates, columns=codes)
    pipe = FactorProcessingPipelineV2(PipelineV2Config())
    pipe.fit({'f1': df}, industry_data=industry, market_cap_data=mktcap,
             keep_intermediate=False)
    sub = pipe.factor_pipelines['f1']['static']
    batch = sub.transform(df)
    for window in (20, 7):
        stream = transform_pipeline_streaming(
            pipe, {'f1': df}, window=window)['f1']
        pd.testing.assert_frame_equal(stream, batch, check_exact=True)


def test_pit_mask_tradability_alignment_e2e():
    """E2E-3：合成面板 → tradability_inputs + pit_mask + alignment 联动。"""
    panel = build_panel(SCENARIOS["limit_heavy"])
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
    inputs, _meta = build_tradability_inputs(
        close=close, high=high, low=low, open_=open_, volume=volume,
        suspend=suspend, name=name, adj=adj, policy=TradabilityPolicy())
    assert np.array_equal(inputs.suspended,
                          panel.true_suspend[:t_sub, :n_sub])
    assert list(np.asarray(inputs.dates, dtype=str)) == list(
        dates.strftime("%Y-%m-%d"))
    assert [str(c) for c in inputs.codes] == list(codes)

    orig = pd.DataFrame(panel.factor[:t_sub, :n_sub],
                        index=dates, columns=codes)
    list_date = pd.Series({
        codes[0]: dates[t_sub // 3], codes[1]: dates[0], codes[2]: pd.NaT})
    masked, stats = apply_pre_listing_mask(
        {"f": orig}, list_date, enabled=True)
    m = masked["f"]
    assert m.index.equals(dates) and m.columns.equals(codes)
    cut = dates[t_sub // 3]
    assert m.loc[m.index < cut, codes[0]].isna().all()
    right = m.loc[m.index >= cut, codes[0]]
    expect = orig.loc[orig.index >= cut, codes[0]]
    assert ((right == expect) | (right.isna() & expect.isna())).all()
    assert stats["factors"]["f"]["masked_cells"] > 0

    r, rmeta = build_aligned_returns(inputs.close, inputs.open_, "next_open")
    assert r.shape == inputs.close.shape
    assert np.isnan(r[0]).all() and np.isnan(r[-1]).all()
    exp = inputs.open_[2:] / inputs.open_[1:-1] - 1.0
    mid = r[1:-1]
    assert ((mid == exp) | (np.isnan(mid) & np.isnan(exp))).all()
    assert rmeta.get("price_basis") == "open"
    assert validate_pit("next_open", "before_close", 0) == "declared_ok"
    with pytest.raises(PITViolationError):
        validate_pit("same_close", "close", 0)
