# -*- coding: utf-8 -*-
"""P-044 T044-1~T044-14：信号-收益对齐与成交政策一致性。

测试优先用合成小面板断言逐格值；引擎用替身 DataLoader
（仅消费 n_dates / n_stocks / factor_data / price_data），
不依赖外部 factor-trading 安装（RULE-3 环境确定性）。
"""

from __future__ import annotations

import inspect
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from backtest.alignment import (
    AlignmentUnavailableError,
    EXECUTION_TIMINGS,
    PITViolationError,
    align_turnover,
    build_aligned_returns,
    build_alignment_info,
    compute_overnight_gap,
    resolve_timing,
    summarize_overnight_gap,
    validate_pit,
)
from backtest.engine import FactorBacktestEngine
from backtest.factor_metrics import compute_ic_series, compute_turnover
from backtest.tradability import (
    TradabilityInputs,
    TradabilityPolicy,
    apply_tradability_with_diagnostics,
)
from backtest.tradability_inputs import build_tradability_inputs


# =============================================================================
# 工具
# =============================================================================

class _FakeDL(object):
    """替身 DataLoader：因子/价格均为 (T, N) ndarray。"""

    def __init__(self, factors, close):
        self.n_dates, self.n_stocks = close.shape
        self.price_data = {"close": np.asarray(close, dtype=float)}
        self.factor_data = {k: np.asarray(v, dtype=float)
                            for k, v in factors.items()}


def _known_panel():
    """6×2 已知面板（DESIGN D2 表逐格可手算）。"""
    close = np.array([
        [10.0, 20.0],
        [11.0, 22.0],
        [12.0, 24.0],
        [13.0, 26.0],
        [14.0, 28.0],
        [15.0, 30.0],
    ])
    open_ = np.array([
        [9.5, 19.0],
        [10.5, 21.0],
        [11.5, 23.0],
        [12.5, 25.0],
        [13.5, 27.0],
        [14.5, 29.0],
    ])
    return close, open_


def _trad_inputs(close, open_, policy):
    """构造最小可用 TradabilityInputs（形状/规则全部合法）。"""
    close = np.asarray(close, dtype=float)
    open_ = np.asarray(open_, dtype=float)
    T, N = close.shape
    dates = np.array([f"2024-01-{i + 2:02d}" for i in range(T)])
    return TradabilityInputs(
        close=close,
        high=close * 1.01,
        low=close * 0.99,
        open_=open_,
        volume=np.full((T, N), 1e6),
        suspended=np.zeros((T, N), dtype=bool),
        dates=dates,
        board=np.array(["main"] * N),
        is_st=np.zeros((T, N), dtype=bool),
        adj=np.ones((T, N)),
        policy=policy,
        meta={"price_basis": "raw_adj_ref"},
        diagnostics={"schema_version": 2},
    )


def _frames(close, open_):
    """ndarray → build_tradability_inputs 需要的 DataFrame 面板（dates×stocks）。"""
    T, N = close.shape
    dates = pd.date_range("2024-01-02", periods=T, freq="B")
    codes = ["600000.SH", "000001.SZ", "300001.SZ", "600001.SH", "000002.SZ",
             "300002.SZ", "600002.SH", "000003.SZ", "300003.SZ", "600003.SH"][:N]
    close_df = pd.DataFrame(close, index=dates, columns=codes)
    return {
        "close": close_df,
        "high": close_df * 1.01,
        "low": close_df * 0.99,
        "open_": pd.DataFrame(open_, index=dates, columns=codes),
        "volume": pd.DataFrame(1e6, index=dates, columns=codes),
        "suspend": pd.DataFrame(np.nan, index=dates, columns=codes,
                                dtype=object),
        "name": pd.DataFrame("普通", index=dates, columns=codes),
        "adj": pd.DataFrame(1.0, index=dates, columns=codes),
    }


def _write_spec_fixture(tmp_path, n_dates=8, n_stocks=4):
    """写出 TradabilitySpec 读取所需的最小 market_data 面板。"""
    md = tmp_path / "market_data"
    md.mkdir(parents=True, exist_ok=True)
    dates = pd.date_range("2024-01-02", periods=n_dates, freq="B")
    codes = ["600000.SH", "000001.SZ", "300001.SZ", "600001.SH"][:n_stocks]
    close = pd.DataFrame(10.0, index=dates, columns=codes)
    close.to_pickle(md / "stock_close.pkl")
    (close * 1.005).to_pickle(md / "stock_high.pkl")
    (close * 0.995).to_pickle(md / "stock_low.pkl")
    close.to_pickle(md / "stock_open.pkl")
    pd.DataFrame(1e6, index=dates, columns=codes).to_pickle(
        md / "stock_volume.pkl")
    pd.DataFrame(np.nan, index=dates, columns=codes,
                 dtype=object).to_pickle(md / "stock_suspend.pkl")
    pd.DataFrame("普通", index=dates, columns=codes).to_pickle(
        md / "stock_name.pkl")
    pd.DataFrame(1.0, index=dates, columns=codes).to_pickle(
        md / "stock_adj.pkl")
    return dates, codes


# =============================================================================
# T044-1 三种 timing 的逐格值
# =============================================================================

def test_t044_1_build_aligned_returns_three_timings():
    close, open_ = _known_panel()
    got_a, meta_a = build_aligned_returns(close, None, "same_close")
    assert np.isnan(got_a[0]).all()
    np.testing.assert_allclose(got_a[1:, 0], [0.1, 12 / 11 - 1, 13 / 12 - 1, 14 / 13 - 1, 15 / 14 - 1])
    np.testing.assert_allclose(
        got_a[1:, 1],
        [22 / 20 - 1, 24 / 22 - 1, 26 / 24 - 1, 28 / 26 - 1, 30 / 28 - 1])
    assert meta_a["price_basis"] == "close"
    assert meta_a["return_window"] == "close_t->close_t+1"

    got_b, meta_b = build_aligned_returns(close, open_, "next_open")
    assert np.isnan(got_b[0]).all() and np.isnan(got_b[-1]).all()
    np.testing.assert_allclose(
        got_b[1:5, 0],
        [11.5 / 10.5 - 1, 12.5 / 11.5 - 1, 13.5 / 12.5 - 1, 14.5 / 13.5 - 1])
    assert meta_b["execution_time"] == "open_t+1"
    assert meta_b["price_basis"] == "open"

    got_c, meta_c = build_aligned_returns(close, None, "next_close")
    assert np.isnan(got_c[0]).all() and np.isnan(got_c[-1]).all()
    np.testing.assert_allclose(
        got_c[1:5, 0],
        [12 / 11 - 1, 13 / 12 - 1, 14 / 13 - 1, 15 / 14 - 1])
    assert meta_c["execution_time"] == "close_t+1"

    with pytest.raises(ValueError):
        build_aligned_returns(close, open_, "bad_timing")
    with pytest.raises(AlignmentUnavailableError):
        build_aligned_returns(close, None, "next_open")
    with pytest.raises(AlignmentUnavailableError):
        build_aligned_returns(close, open_[:-1], "next_open")


# =============================================================================
# T044-2 auto 解析矩阵（纯函数 + engine）
# =============================================================================

def test_t044_2_resolve_timing_matrix():
    assert resolve_timing("auto") == "same_close"
    assert resolve_timing("auto", has_open=True) == "next_open"
    assert resolve_timing(
        "auto", tradability_policy=SimpleNamespace(execute_at="same_close"),
        has_open=True) == "same_close"
    assert resolve_timing(
        "same_close",
        tradability_policy=SimpleNamespace(execute_at="next_open")) == "same_close"
    with pytest.raises(ValueError):
        resolve_timing("auto",
                       tradability_policy=SimpleNamespace(execute_at="bad"))
    with pytest.raises(ValueError):
        resolve_timing("bad")


def test_t044_2_engine_auto_resolution():
    close, open_ = _known_panel()
    rng = np.random.RandomState(1)
    factor = rng.randn(*close.shape)
    dl = _FakeDL({"f1": factor}, close)

    a = FactorBacktestEngine(dl).run()["f1"]["alignment"]
    assert a["execution_timing"] == "same_close"
    assert a["pit_status"] == "assumed_before_close"

    b = FactorBacktestEngine(dl, open_prices=open_).run()["f1"]["alignment"]
    assert b["execution_timing"] == "next_open"

    inputs = _trad_inputs(close, open_,
                          TradabilityPolicy(execute_at="same_close"))
    a2 = FactorBacktestEngine(
        dl, tradability_inputs=inputs).run()["f1"]["alignment"]
    assert a2["execution_timing"] == "same_close"

    inputs_b = _trad_inputs(close, open_,
                            TradabilityPolicy(execute_at="next_open"))
    b2 = FactorBacktestEngine(
        dl, tradability_inputs=inputs_b).run()["f1"]["alignment"]
    assert b2["execution_timing"] == "next_open"

    with pytest.raises(ValueError):
        FactorBacktestEngine(dl, execution_timing="bogus")


# =============================================================================
# T044-3 完美预测因子：next_open IC≈1
# =============================================================================

def test_t044_3_next_open_ic_perfect_predictor():
    rng = np.random.RandomState(7)
    T, N = 10, 10
    close = 10.0 + np.cumsum(rng.randn(T, N) * 0.05, axis=0)
    open_ = close * (1.0 + rng.randn(T, N) * 0.002)
    factor = np.zeros((T, N))
    factor[:-2] = open_[2:] / open_[1:-1] - 1.0
    dl = _FakeDL({"f1": factor}, close)

    res_b = FactorBacktestEngine(dl, open_prices=open_).run()["f1"]
    ic_b = np.nanmean(res_b["rank_ic_series"])
    assert abs(ic_b - 1.0) <= 1e-9

    res_a = FactorBacktestEngine(dl).run()["f1"]
    ic_a = np.nanmean(res_a["rank_ic_series"])
    assert not np.isclose(ic_a, 1.0, atol=0.2)


# =============================================================================
# T044-4 PIT 契约
# =============================================================================

def test_t044_4_pit_violation_and_lag():
    with pytest.raises(PITViolationError):
        validate_pit("same_close", "close", 0)
    assert validate_pit("next_open", "close", 0) == "declared_ok"
    assert validate_pit("next_close", "before_close", 0) == "declared_ok"
    assert validate_pit("same_close", None, 0) == "assumed_before_close"
    assert validate_pit(
        "same_close", "before_close", 0) == "declared_before_close"
    assert validate_pit("next_open", None, 0) == "unknown"
    with pytest.raises(ValueError):
        validate_pit("same_close", "before_close", 1)
    with pytest.raises(ValueError):
        validate_pit("same_close", "bad", 0)

    close, _ = _known_panel()
    dl = _FakeDL({"f1": np.zeros(close.shape)}, close)
    with pytest.raises(PITViolationError):
        FactorBacktestEngine(dl, factor_availability="close")


# =============================================================================
# T044-5 turnover 双轨
# =============================================================================

def test_t044_5_turnover_alignment_and_length():
    to = np.array([0.1, 0.2, 0.3])
    a, idx_a, t_a = align_turnover(to, "same_close")
    np.testing.assert_allclose(a, to)
    assert idx_a == "trade_date" and t_a == "close_t"
    a[0] = 9.9
    assert to[0] == 0.1  # 必须是拷贝

    b, idx_b, t_b = align_turnover(to, "next_open")
    assert b.shape == (4,)
    np.testing.assert_allclose(b[:3], to)
    assert np.isnan(b[-1])
    assert idx_b == "signal_date" and t_b == "open_t+1"

    c, idx_c, t_c = align_turnover(to, "next_close")
    assert c.shape == (4,) and idx_c == "signal_date"
    assert t_c == "close_t+1"

    with pytest.raises(ValueError):
        align_turnover(to, "bad")


# =============================================================================
# T044-6 三处默认统一
# =============================================================================

def test_t044_6_tradability_defaults_unified(tmp_path):
    from backtest.tradability_loader import TradabilitySpec

    assert TradabilityPolicy().execute_at == "next_open"
    spec = TradabilitySpec(data_root=str(tmp_path))
    assert spec.policy.execute_at == "next_open"

    close, open_ = _known_panel()
    frames = _frames(close, open_)
    inputs, meta = build_tradability_inputs(
        frames["close"], frames["high"], frames["low"], frames["open_"],
        frames["volume"], frames["suspend"], frames["name"],
        adj=frames["adj"], policy=None)
    assert inputs.policy.execute_at == "next_open"
    assert meta["policy_defaulted"] is True
    assert meta["policy_execute_at"] == "next_open"

    inputs2, meta2 = build_tradability_inputs(
        frames["close"], frames["high"], frames["low"], frames["open_"],
        frames["volume"], frames["suspend"], frames["name"],
        adj=frames["adj"],
        policy=TradabilityPolicy(execute_at="same_close"))
    assert inputs2.policy.execute_at == "same_close"
    assert meta2["policy_defaulted"] is False


# =============================================================================
# T044-7 Spec.build 不再强制 next_open
# =============================================================================

def test_t044_7_spec_build_no_force_override(tmp_path):
    from backtest.tradability_loader import TradabilitySpec

    dates, codes = _write_spec_fixture(tmp_path)
    spec = TradabilitySpec(
        data_root=str(tmp_path),
        policy=TradabilityPolicy(execute_at="same_close"))
    inputs, _ = spec.build(dates, codes)
    assert inputs is not None
    assert inputs.policy.execute_at == "same_close"

    spec_bad = TradabilitySpec(
        data_root=str(tmp_path), mode="execution_only_open",
        policy=TradabilityPolicy(execute_at="same_close"))
    with pytest.raises(ValueError):
        spec_bad.build(dates, codes)

    spec_ok = TradabilitySpec(
        data_root=str(tmp_path), mode="execution_only_open",
        policy=TradabilityPolicy(execute_at="next_open"))
    inputs_ok, _ = spec_ok.build(dates, codes)
    assert inputs_ok is not None
    assert inputs_ok.policy.execute_at == "next_open"


# =============================================================================
# T044-8 diagnostics price_basis
# =============================================================================

def test_t044_8_diagnostics_price_basis():
    close, open_ = _known_panel()
    T, N = close.shape
    target = np.zeros((T, N))
    target[1:, 0] = 0.5
    target[1:, 1] = -0.5
    prev_close = np.full((T, N), np.nan)
    prev_close[1:] = close[:-1]
    common = dict(
        high=close * 1.01, low=close * 0.99, close=close, open_=open_,
        volume=np.full((T, N), 1e6),
        suspended=np.zeros((T, N), dtype=bool),
        board=np.array(["main"] * N),
        is_st=np.zeros((T, N), dtype=bool),
        dates=np.array([f"2024-01-{i + 2:02d}" for i in range(T)]),
        adj=np.ones((T, N)))
    _, _, diag_a = apply_tradability_with_diagnostics(
        target, prev_close, policy=TradabilityPolicy(execute_at="same_close"),
        **common)
    assert diag_a["price_basis"] == "high_low"
    _, _, diag_b = apply_tradability_with_diagnostics(
        target, prev_close, policy=TradabilityPolicy(execute_at="next_open"),
        **common)
    assert diag_b["price_basis"] == "open"


# =============================================================================
# T044-9 alignment 13 字段 + consistent
# =============================================================================

_ALIGNMENT_KEYS = {
    "execution_timing", "signal_time", "execution_time", "return_start",
    "return_window", "price_basis", "tradability_price_basis",
    "turnover_timing", "turnover_index", "factor_availability",
    "pit_status", "consistent", "notes",
}


def test_t044_9_alignment_block_13_fields():
    close, open_ = _known_panel()
    rng = np.random.RandomState(3)
    dl = _FakeDL({"f1": rng.randn(*close.shape)}, close)

    a = FactorBacktestEngine(dl).run()["f1"]
    assert set(a["alignment"]) == _ALIGNMENT_KEYS
    assert a["alignment"]["consistent"] is True
    assert a["alignment"]["turnover_index"] == "trade_date"
    assert json.dumps(a["alignment"])  # JSON 友好

    a2 = FactorBacktestEngine(
        dl, tradability_inputs=_trad_inputs(
            close, open_, TradabilityPolicy(execute_at="same_close"))
    ).run()["f1"]["alignment"]
    assert a2["consistent"] is False
    assert a2["tradability_price_basis"] == "high_low"
    assert a2["price_basis"] == "close"

    b = FactorBacktestEngine(
        dl, tradability_inputs=_trad_inputs(
            close, open_, TradabilityPolicy(execute_at="next_open"))
    ).run()["f1"]["alignment"]
    assert b["consistent"] is True
    assert b["turnover_index"] == "signal_date"
    assert b["tradability_price_basis"] == "open"


# =============================================================================
# T044-10 反转因子 A vs B1
# =============================================================================

def test_t044_10_reversal_before_after():
    rng = np.random.RandomState(11)
    T, N = 150, 30
    eps = rng.randn(T, N) * 0.01
    r = np.zeros((T, N))
    for t in range(1, T):
        r[t] = -0.6 * r[t - 1] + eps[t]
    close = 10.0 * np.exp(np.cumsum(r, axis=0))
    gap = rng.randn(T, N) * 0.02
    open_ = np.empty_like(close)
    open_[0] = close[0]
    open_[1:] = close[:-1] * np.exp(gap[1:])
    factor = np.zeros((T, N))
    factor[1:] = -r[1:]

    dl = _FakeDL({"f1": factor}, close)
    ic_a = float(np.nanmean(
        FactorBacktestEngine(dl).run()["f1"]["rank_ic_series"]))
    ic_b = float(np.nanmean(
        FactorBacktestEngine(dl, open_prices=open_).run()["f1"][
            "rank_ic_series"]))
    assert ic_a > 0.2, "A 口径下反转因子应显著（IC 正）"
    assert ic_b < ic_a - 0.05, "B1 吃掉隔夜段后 IC 应下降"


# =============================================================================
# T044-11 overnight_gap 聚合
# =============================================================================

def test_t044_11_overnight_gap_aggregate():
    close, open_ = _known_panel()
    rng = np.random.RandomState(5)
    dl = _FakeDL({"f1": rng.randn(*close.shape)}, close)

    res = FactorBacktestEngine(dl, open_prices=open_).run()["f1"]
    gap_block = res["overnight_gap"]
    assert set(gap_block) == {"mean", "std", "rank_corr_ls"}
    assert all(isinstance(v, float) for v in gap_block.values())

    assert "overnight_gap" not in FactorBacktestEngine(dl).run()["f1"]
    assert "overnight_gap" not in FactorBacktestEngine(
        dl, execution_timing="next_close").run()["f1"]

    gap = compute_overnight_gap(close, open_)
    assert gap.shape == (5, 2)
    np.testing.assert_allclose(gap[:, 0], open_[1:, 0] / close[:-1, 0] - 1)
    nan_summary = summarize_overnight_gap(
        np.full((4, 2), np.nan), np.array([0.1, 0.2, 0.3, 0.4]))
    assert np.isnan(nan_summary["rank_corr_ls"])


# =============================================================================
# T044-12 legacy same_close 复现
# =============================================================================

def test_t044_12_legacy_same_close_repro():
    rng = np.random.RandomState(21)
    T, N = 20, 8
    close = 10.0 + np.cumsum(rng.randn(T, N) * 0.1, axis=0)
    factor = rng.randn(T, N)
    dl = _FakeDL({"f1": factor}, close)

    engine = FactorBacktestEngine(dl)
    res = engine.run()["f1"]

    positions = engine._build_positions(factor)
    np.testing.assert_allclose(res["turnover"], compute_turnover(positions),
                               equal_nan=True)

    fwd = engine._compute_fwd_returns()
    padded = np.hstack([np.full((N, 1), np.nan), fwd.T])
    expected_ic = compute_ic_series(factor.T, padded, method="rank")
    np.testing.assert_allclose(res["rank_ic_series"], expected_ic,
                               equal_nan=True)


# =============================================================================
# T044-13 文档同步
# =============================================================================

def test_t044_13_docs_sync_next_open():
    root = Path(__file__).resolve().parents[1]
    skeleton = (root / "docs" /
                "EXECUTION_V3.9.0_VALIDATION_SKELETON.md").read_text(
                    encoding="utf-8").splitlines()
    line = skeleton[411]
    assert "next_open" in line
    assert "legacy" in line or "high/low" in line or "high_low" in line

    src = (root / "backtest" / "tradability.py").read_text(encoding="utf-8")
    assert 'execute_at: str = "next_open"' in src
    assert "legacy" in src.lower()


# =============================================================================
# T044-14 共享 fwd_returns 守卫 + worker 条件传参
# =============================================================================

def _patch_bridge(monkeypatch):
    from backtest.data_bridge import DataBridge

    classes = {DataBridge}
    try:
        from factor_pipeline.backtest.data_bridge import DataBridge as DB2
        classes.add(DB2)
    except ImportError:
        pass

    def _fake_dl(self, factors, price):
        close = price.to_numpy(dtype=float).T
        return _FakeDL({k: v.to_numpy(dtype=float).T
                        for k, v in factors.items()}, close)

    for cls in classes:
        monkeypatch.setattr(cls, "validate_shapes", lambda self, f, p: (True, ""))
        monkeypatch.setattr(cls, "create_dataloader", _fake_dl)


def test_t044_14_shared_fwd_returns_guard(tmp_path, monkeypatch):
    from backtest.parallel_runner import _run_worker

    rng = np.random.RandomState(31)
    T, N = 12, 6
    close = 10.0 + np.cumsum(rng.randn(T, N) * 0.1, axis=0)
    open_ = close * (1.0 + rng.randn(T, N) * 0.001)
    factor = rng.randn(T, N)
    dl = _FakeDL({"f1": factor}, close)
    shared = np.zeros((T - 1, N))

    with pytest.raises(ValueError):
        FactorBacktestEngine(
            dl, fwd_returns=shared, open_prices=open_)

    engine = FactorBacktestEngine(dl, open_prices=open_)
    with pytest.raises(AlignmentUnavailableError):
        engine.compute_fwd_returns()

    _patch_bridge(monkeypatch)
    dates = pd.date_range("2024-01-02", periods=T, freq="B")
    codes = [f"60000{i}.SH" for i in range(N)]
    factor_df = pd.DataFrame(factor.T, index=codes, columns=dates)
    price_df = pd.DataFrame(close.T, index=codes, columns=dates)
    open_df = pd.DataFrame(open_, index=dates, columns=codes)

    # next_open：worker 必须忽略共享 fwd（传 None），不得报形状/口径冲突
    out = _run_worker((["f1"], {"f1": factor_df}, price_df, shared,
                       None, None, open_df, "next_open", None, 0))
    assert "f1" in out

    # same_close：共享 fwd 可用
    out_a = _run_worker((["f1"], {"f1": factor_df}, price_df, shared,
                         None, None, None, "same_close", None, 0))
    assert "f1" in out_a
