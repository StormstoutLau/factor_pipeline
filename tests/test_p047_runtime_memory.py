# -*- coding: utf-8 -*-
"""P-047 T047-1~11：空 IC 摘要、n_dates 护栏、worker 契约、脚本纯函数。"""

from __future__ import annotations

import json
import sys
import warnings
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parent.parent
for _p in (str(ROOT), str(ROOT.parent), str(ROOT / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from backtest.engine import FactorBacktestEngine  # noqa: E402


class _FakeDL(object):
    """替身 DataLoader：因子/价格均为 (T, N) ndarray。"""

    def __init__(self, factors, close):
        self.n_dates, self.n_stocks = close.shape
        self.price_data = {"close": np.asarray(close, dtype=float)}
        self.factor_data = {k: np.asarray(v, dtype=float)
                            for k, v in factors.items()}


def _panel(T=20, N=8, seed=7, all_nan=False):
    rng = np.random.RandomState(seed)
    close = 10.0 * np.exp(np.cumsum(rng.randn(T, N) * 0.01, axis=0))
    factor = (np.full((T, N), np.nan) if all_nan
              else rng.randn(T, N))
    return _FakeDL({"f1": factor}, close)


def _no_runtime_warning(caught):
    return [w for w in caught if issubclass(w.category, RuntimeWarning)]


# T047-1：全 NaN IC → None + insufficient + 无告警 + JSON null
def test_t047_1_summary_all_nan_ic():
    engine = FactorBacktestEngine(_panel(all_nan=True))
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        summary = engine.summary()
    assert not _no_runtime_warning(caught)
    metric = summary["f1"]
    assert metric["mean_rank_ic"] is None
    assert metric["ic_status"] == "insufficient"
    payload = json.dumps(summary)            # 不抛
    assert '"mean_rank_ic": null' in payload   # None → null，区分旧 NaN 路径


# T047-2：空序列 + 恰 2 个有效值（INV-3 全分支）
def test_t047_2_summarize_ic_empty_and_partial():
    from backtest.engine import _summarize_ic

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        assert _summarize_ic(np.array([])) == (None, "insufficient")
        arr = np.array([0.1, np.nan, 0.3])
        mean_ic, status = _summarize_ic(arr)
    assert status == "insufficient"
    assert mean_ic == float(np.nanmean(arr))
    assert not _no_runtime_warning(caught)


def _assert_n_dates_guard(T):
    close = np.full((T, 4), 10.0)
    factor = np.zeros((T, 4)) if T == 0 else np.ones((T, 4))
    with pytest.raises(ValueError) as excinfo:
        FactorBacktestEngine(_FakeDL({"f1": factor}, close))
    msg = str(excinfo.value)
    assert f"n_dates={T}" in msg
    assert "2 个交易日" in msg


# T047-3：n_dates=0
def test_t047_3_n_dates_zero_guard():
    _assert_n_dates_guard(0)


# T047-4：n_dates=1
def test_t047_4_n_dates_one_guard():
    _assert_n_dates_guard(1)


# T047-5：正常路径（逐位 + ic_status ok + 无告警）
def test_t047_5_normal_path_unchanged():
    engine = FactorBacktestEngine(_panel(T=20))
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        results = engine.run()
        summary = engine.summary()
    metric = summary["f1"]
    assert metric["ic_status"] == "ok"
    assert metric["mean_rank_ic"] == float(
        np.nanmean(results["f1"]["rank_ic_series"]))
    assert not _no_runtime_warning(caught)


def _parallel_inputs(T=12, N=5, n_factors=3, seed=11):
    rng = np.random.RandomState(seed)
    dates = pd.date_range("2020-01-01", periods=T, freq="B")
    stocks = [f"S{i}" for i in range(N)]
    price = pd.DataFrame(10.0 + rng.randn(N, T).cumsum(axis=1),
                         index=stocks, columns=dates)
    factors = {f"f{i}": pd.DataFrame(rng.randn(N, T),
                                     index=stocks, columns=dates)
               for i in range(n_factors)}
    return factors, price


# T047-6：worker_args 10 元契约（首元素 chunk + 位置 4/8/9 透传）
def test_t047_6_worker_args_ten_tuple(monkeypatch):
    from backtest.parallel_runner import ParallelFactorRunner

    factors, price = _parallel_inputs()
    fwd = np.zeros((price.shape[1] - 1, price.shape[0]))
    runner = ParallelFactorRunner(n_workers=2)
    captured = {}

    def _capture(args, n_workers):
        captured.update(args=args, n_workers=n_workers)
        return {}

    monkeypatch.setattr(runner, "_run_with_processes", _capture)
    runner._run_group(list(factors), factors, price, fwd, None)

    tasks = captured["args"]
    assert captured["n_workers"] == 2
    assert len(tasks) == 2
    assert all(len(task) == 10 for task in tasks)
    assert tasks[0][0] == ["f0", "f1"]          # _split_factors(3, 2)
    assert list(tasks[0][1]) == tasks[0][0]
    assert tasks[0][2] is price and tasks[0][3] is fwd
    assert tasks[1][0] == ["f2"]
    assert set(tasks[0][1]).isdisjoint(tasks[1][1])
    assert all(task[4] is None and task[8] is None and task[9] == 0
               for task in tasks)            # config/availability/lag 透传


# T047-7：非 tradability 路径无 chunk（spec/open 均为 None）
def test_t047_7_non_tradability_path(monkeypatch):
    from backtest.parallel_runner import ParallelFactorRunner

    factors, price = _parallel_inputs(n_factors=2)
    runner = ParallelFactorRunner(n_workers=4)
    captured = {}
    monkeypatch.setattr(
        runner, "_run_with_processes",
        lambda args, n: captured.update(args=args, n=n) or {})

    runner._run_group(list(factors), factors, price,
                      np.zeros((price.shape[1] - 1, price.shape[0])), None)
    assert captured["n"] == 2                    # min(4, 2)
    for task in captured["args"]:
        assert task[5] is None and task[6] is None
        assert task[7] == "auto"
        assert list(task[1]) == task[0]


# T047-8：真实 probe 纯函数/工件 schema
def test_t047_8_real_probe_helpers():
    import verify_runtime_real_probe as vrpr

    T, N = 40, 6
    dates = pd.date_range("2023-01-02", periods=T, freq="B")
    codes = [f"S{i}" for i in range(N)]
    rng = np.random.RandomState(5)
    close = pd.DataFrame(10.0 + rng.randn(T, N).cumsum(axis=0),
                         index=dates, columns=codes)
    open_ = close * (1.0 + rng.randn(T, N) * 0.001)
    adj = pd.DataFrame(1.0, index=dates, columns=codes)
    amount = pd.DataFrame(5000.0, index=dates, columns=codes)   # 千元

    panel = vrpr.build_panel(close, open_, adj, amount,
                             start="2023-01-02", end="2023-12-31", top_n=300)
    assert panel["n_dates"] == T and panel["n_stocks"] == N
    np.testing.assert_allclose(panel["close_adj"], close.to_numpy())
    assert np.isnan(panel["factor"][:20]).all()                  # 前 20 日无窗口
    assert np.isfinite(panel["factor"][20:]).all()

    sha1 = vrpr.compute_input_sha(panel)
    assert sha1 == vrpr.compute_input_sha(panel)
    changed = panel.copy()
    changed["close"] = changed["close"].copy()
    changed["close"][0, 0] += 1.0
    assert vrpr.compute_input_sha(changed) != sha1

    arms = {"same_close": {"status": "ok", "summary": {}},
            "next_open": {"status": "skipped", "reason": "no open"}}
    artifact = vrpr.build_artifact(
        {"input_sha256": sha1, "loader": "lightweight"}, panel, arms)
    assert set(artifact) == {"meta", "panel", "arms", "checks"}
    assert set(artifact["arms"]) == {"same_close", "next_open"}
    json.dumps(artifact)
    md = vrpr.render_md(artifact)                # S8-10：render_md 冒烟
    assert sha1 in md and "same_close" in md


# T047-9：DEFAULT_MIN_DATES=20 兜底（monkeypatch，摆脱外部包）
def test_t047_9_default_min_dates(monkeypatch):
    from backtest.data_bridge import DataBridge

    class _LoaderClass(object):
        @staticmethod
        def from_pandas_dataframes(close, factor_dict):
            return SimpleNamespace(
                n_dates=int(close.shape[0]), n_stocks=int(close.shape[1]),
                price_data={"close": close.to_numpy(dtype=float)},
                factor_data={k: v.to_numpy(dtype=float)
                             for k, v in factor_dict.items()},
            )

    bridge = DataBridge()
    monkeypatch.setattr(bridge, "_ensure_dataloader", lambda: _LoaderClass)

    dates20 = pd.date_range("2020-01-01", periods=20, freq="B")
    stocks = ["s1", "s2", "s3"]
    price = pd.DataFrame(100.0, index=stocks, columns=dates20)
    ok = pd.DataFrame(1.0, index=stocks, columns=dates20)
    short = pd.DataFrame(1.0, index=stocks, columns=dates20[:19])

    dl = bridge.create_dataloader({"ok": ok, "short": short}, price)
    assert set(dl.factor_data) == {"ok"}
    dl2 = bridge.create_dataloader({"short": short}, price,
                                   min_dates={"short": 10})
    assert set(dl2.factor_data) == {"short"}


# T047-10：④ 基准纯函数/工件 schema
def test_t047_10_memory_bench_helpers():
    import verify_runtime_memory as vrm

    factors, price = vrm.make_synthetic(n_dates=30, n_stocks=8,
                                        n_factors=2, seed=1)
    fwd = np.zeros((29, 8))
    args = vrm.build_worker_args(factors, price, fwd, 2)
    assert len(args) == 2 and all(len(task) == 10 for task in args)

    stats = vrm.payload_stats(args)
    assert stats["n_tasks"] == 2 and len(stats["per_task_mb"]) == 2
    assert stats["total_mb"] == pytest.approx(sum(stats["per_task_mb"]),
                                              abs=1e-3)
    assert stats["protocol"] == 5

    assert vrm.gate_decision(100.0, None)["pass"] is None
    assert vrm.gate_decision(100.0, 200.0)["pass"] is True
    assert vrm.gate_decision(300.0, 200.0)["pass"] is False
    assert vrm.extrapolate_mb(10.0, (30, 8), (60, 8)) == pytest.approx(20.0)


# T047-11：空因子合法语义不误伤
def test_t047_11_empty_factors_still_legal():
    close = np.full((20, 4), 10.0)
    engine = FactorBacktestEngine(_FakeDL({}, close))
    assert engine.run() == {}
    assert engine.summary() == {}
