# -*- coding: utf-8 -*-
"""v3.8.1 分钟面板编排（T381-01 ~ T381-20）。

红形态：``ImportError: cannot import name 'MinutePanelBuilder'``。
设计依据：DESIGN_V3.8.1；实施依据：EXECUTION_V3.8.1 §2.7 / §5。
"""
import dataclasses
import json
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parent.parent
MINUTE_ROOT = Path(r"E:\Level 1 Data")
DATA_ROOT = Path(r"E:\Ashare_data")


def has_pyarrow():
    from backtest.execution.shell.loaders import has_pyarrow as probe
    return bool(probe())


needs_pyarrow = pytest.mark.skipif(not has_pyarrow(),
                                   reason="calib extra（pyarrow）未安装")
needs_minutes = pytest.mark.skipif(not MINUTE_ROOT.is_dir(),
                                   reason="分钟数据缺失 E:\\Level 1 Data")
needs_daily = pytest.mark.skipif(not DATA_ROOT.is_dir(),
                                 reason="日频数据缺失 E:\\Ashare_data")


@pytest.fixture()
def cfg():
    from backtest.execution.config import CalibrationConfig
    return CalibrationConfig(minute_root=None)


class FakeLoader(object):
    """测试缝：直接返回构造好的 MinuteDayAggregate。"""

    def __init__(self, by_month):
        self.by_month = by_month

    def available_months(self):
        return sorted(self.by_month)

    def load_month_regression(self, ym):
        return self.by_month[ym]


def _agg(ym, codes=(1, 2, 600000, 600001), days=20, lam=2.5):
    """已知 λ 的合成「股票×日」聚合：x=0.01，r=λx。"""
    from backtest.execution.shell.loaders import MinuteDayAggregate
    codes = [int(c) for c in codes]
    n = len(codes) * int(days)
    date = []
    stock = []
    for d in range(int(days)):
        for c in codes:
            date.append("%s-%02d" % (ym, d + 1))
            stock.append(c)
    x = 0.01
    return MinuteDayAggregate(
        date=np.asarray(date, dtype=object),
        stock_code=np.asarray(stock, dtype=np.int64),
        signed_day=np.full(n, 1e9 * x, dtype=float),
        amount_day=np.full(n, 1e9, dtype=float),
        ret_day=np.full(n, float(lam) * x, dtype=float),
        sigma=np.full(n, 0.02, dtype=float),
        n_bars=np.full(n, 240, dtype=np.int64),
        limit_lock=np.zeros(n, dtype=bool))


def _daily_ref(days=None):
    from backtest.execution.shell.panels import DailyRef
    idx = pd.to_datetime(["2023-01-31", "2023-02-28", "2023-03-31"])
    cols = ["000001", "000002", "600000", "600001"]
    adv = pd.DataFrame(1e9, index=idx, columns=cols)
    universe = pd.DataFrame(True, index=idx, columns=cols)
    industry = pd.DataFrame("银行", index=idx, columns=cols)
    mv_rank = pd.DataFrame(3, index=idx, columns=cols)
    return DailyRef(adv=adv, universe=universe, industry=industry,
                    mv_rank=mv_rank,
                    days_by_month=dict(days or {"2023-01": 20, "2023-02": 20,
                                                "2023-03": 23}))


@pytest.fixture()
def daily_ref():
    return _daily_ref()


def _cfg_window(cfg, start="2023-01-01", end="2023-03-31"):
    return dataclasses.replace(cfg, minute_start=start, minute_end=end)


def _write_day(path, records):
    import pyarrow as pa
    import pyarrow.feather as feather
    columns = {}
    for key in ("time", "stock_code", "open", "high", "low", "close",
                "volume", "amount"):
        columns[key] = [rec[key] for rec in records]
    feather.write_feather(pa.table(columns), str(path))


def _rising(base=10.0, amount=1e6):
    return [
        dict(time=930, stock_code=1, open=base, high=base * 1.002,
             low=base * 0.998, close=base * 1.001, volume=100.0,
             amount=amount),
        dict(time=931, stock_code=1, open=base * 1.001, high=base * 1.004,
             low=base * 0.999, close=base * 1.003, volume=100.0,
             amount=amount),
    ]


# ---------------------------------------------------------------- R1（E0）
def test_keep_mask_bounds():
    """T381-01: 分钟代码过滤下界为 1，剔除 390000-399999。"""
    from backtest.execution.shell.loaders import (EXCLUDE_CODE, MAX_STOCK_CODE,
                                                  MIN_STOCK_CODE, _keep_mask)
    assert MIN_STOCK_CODE == 1
    assert MAX_STOCK_CODE == 1000000
    assert EXCLUDE_CODE == (390000, 400000)
    codes = np.array([1, 600000, 390001, 1000000, 0, 399999, 400000])
    assert _keep_mask(codes).tolist() == [True, True, False, False, False,
                                          False, True]


def test_code_alignment_zfill(cfg, daily_ref):
    """T381-02: 整数代码 -> 6 位字符串，_adv_lookup 可取到当月值。"""
    from backtest.execution.shell.panels import MinutePanelBuilder
    builder = MinutePanelBuilder(cfg, loader=FakeLoader({}), daily=daily_ref)
    assert "%06d" % 1 == "000001"
    adv = builder._adv_lookup("2023-01")
    assert adv[1] == pytest.approx(1e9)
    assert np.isfinite(adv[600000])


@needs_pyarrow
def test_intraday_return(tmp_path):
    """T381-05: ret_day == close_last/open_first - 1；跨月不串。"""
    from backtest.execution.shell.loaders import MinuteLoader
    root = tmp_path / "min"
    root.mkdir()
    day1 = [
        dict(time=930, stock_code=1, open=10.0, high=10.2, low=9.9,
             close=10.1, volume=1.0, amount=1e6),
        dict(time=931, stock_code=1, open=10.1, high=11.2, low=10.0,
             close=11.0, volume=1.0, amount=1e6)]
    day2 = [
        dict(time=930, stock_code=1, open=20.0, high=20.2, low=18.9,
             close=19.5, volume=1.0, amount=1e6),
        dict(time=931, stock_code=1, open=19.5, high=19.8, low=18.8,
             close=19.0, volume=1.0, amount=1e6)]
    _write_day(root / "2023-01-03.feather", day1)
    _write_day(root / "2023-01-04.feather", day2)
    _write_day(root / "2023-02-01.feather", _rising())
    agg = MinuteLoader(root).load_month_regression("2023-01")
    assert agg.ret_day.size == 2
    assert agg.ret_day[0] == pytest.approx(11.0 / 10.0 - 1.0)
    assert agg.ret_day[1] == pytest.approx(19.0 / 20.0 - 1.0)


# ---------------------------------------------------------------- R2
@needs_pyarrow
def test_minute_amount_reconcile(tmp_path):
    """T381-03: Σ分钟 amount / (Σ日频 amount×1e3) ∈ [0.999, 1.001]。"""
    from backtest.execution.shell.loaders import MinuteLoader
    root = tmp_path / "min"
    root.mkdir()
    _write_day(root / "2023-01-03.feather", [
        dict(time=t, stock_code=1, open=10.0, high=10.5, low=9.8,
             close=10.2, volume=100.0, amount=123456.0)
        for t in (930, 931)])
    _write_day(root / "2023-01-04.feather", [
        dict(time=t, stock_code=1, open=10.2, high=10.6, low=10.0,
             close=10.4, volume=100.0, amount=23456.0)
        for t in (930, 931)])
    agg = MinuteLoader(root).load_month_regression("2023-01")
    minute_sum = 2 * 123456.0 + 2 * 23456.0
    daily_k = minute_sum / 1e3          # 日频 amount 单位为千元
    ratio = float(agg.amount_day.sum()) / (daily_k * 1e3)
    assert 0.999 <= ratio <= 1.001


@needs_pyarrow
def test_bvc_signed_and_limit_lock(tmp_path):
    """T381-04: s_t 符号随 2Φ(r/σ)−1；锁定 bar 的 s_t=0 而 amount 全量。"""
    from backtest.execution.shell.loaders import MinuteLoader
    root = tmp_path / "min"
    root.mkdir()
    _write_day(root / "2023-01-03.feather", [
        dict(time=930, stock_code=1, open=10.0, high=10.05, low=9.95,
             close=10.0, volume=100.0, amount=1e6),
        dict(time=931, stock_code=1, open=10.0, high=10.15, low=10.0,
             close=10.1, volume=100.0, amount=1e6),
        dict(time=932, stock_code=1, open=10.1, high=10.35, low=10.1,
             close=10.3, volume=100.0, amount=1e6),
        dict(time=933, stock_code=1, open=10.3, high=10.65, low=10.3,
             close=10.6, volume=100.0, amount=1e6)])
    _write_day(root / "2023-01-04.feather", [
        dict(time=930, stock_code=1, open=10.3, high=10.3, low=10.3,
             close=10.3, volume=0.0, amount=3e6)])
    agg = MinuteLoader(root).load_month_regression("2023-01")
    assert agg.signed_day[0] > 0.0
    assert agg.limit_lock[1] is np.True_ or bool(agg.limit_lock[1])
    assert agg.signed_day[1] == 0.0
    assert agg.amount_day[1] == pytest.approx(3e6)


def test_lambda_recovery():
    """T381-06: r_d = λx_d -> fit_lambda_hac 估回 λ（rtol 1e-8）。"""
    from backtest.execution.shell.runner import fit_lambda_hac
    rng = np.random.default_rng(12)
    x = rng.uniform(1e-3, 0.05, 400)
    out = fit_lambda_hac(x, 2.5 * x)
    assert abs(out["lambda"] - 2.5) < 1e-8


def test_hac_vs_iid_p():
    """T381-07: AR(1) 正残差下 HAC 的 p 大于 iid 的 p。"""
    from backtest.execution.core.classification import normal_cdf
    from backtest.execution.shell.runner import fit_lambda_hac
    rng = np.random.default_rng(13)
    n = 400
    x = np.zeros(n)
    eps = np.zeros(n)
    for t in range(1, n):
        x[t] = 0.6 * x[t - 1] + rng.normal(0.0, 0.01)
        eps[t] = 0.6 * eps[t - 1] + rng.normal(0.0, 0.40)
    out = fit_lambda_hac(x, 2.0 * x + eps)
    t_iid = abs(out["lambda"]) / out["se_iid"]
    p_iid = float(2.0 * (1.0 - normal_cdf(np.array([t_iid]))[0]))
    assert 0.0 < out["p"] < 1.0
    assert out["p"] > p_iid


# ---------------------------------------------------------------- R3
def test_fill_ratio_definition(cfg, daily_ref):
    """T381-08: fill_ratio == 1 − n_sig/n_total。"""
    from backtest.execution.shell.panels import MinutePanelBuilder
    builder = MinutePanelBuilder(cfg, loader=FakeLoader({}), daily=daily_ref)
    rows = [{"code": i, "month": "2023-01",
             "lambda": 1.0 if i < 3 else 0.5,
             "p": 0.01 if i < 3 else 0.5, "n_days": 20,
             "industry": "银行", "mv_bucket": 3} for i in range(10)]
    out = builder._fill_lambda(rows)
    assert out["lambda_stats"]["n_sig"] == 3
    assert out["lambda_stats"]["n_total"] == 10
    assert out["lambda_stats"]["fill_ratio"] == pytest.approx(0.7)


def test_fill_ratio_degrade(cfg, daily_ref):
    """T381-09: fill_ratio>0.30 -> c_interval_only=True 且写 warning。"""
    from backtest.execution.shell.panels import MinutePanelBuilder
    builder = MinutePanelBuilder(cfg, loader=FakeLoader({}), daily=daily_ref)
    rows = [{"code": i, "month": "2023-01", "lambda": 1.0, "p": 0.5,
             "n_days": 20, "industry": "银行", "mv_bucket": 3}
            for i in range(10)]
    out = builder._fill_lambda(rows)
    assert out["lambda_stats"]["fill_ratio"] == pytest.approx(1.0)
    assert out["lambda_stats"]["c_interval_only"] is True
    assert any("lambda_fill_ratio" in w for w in out["evidence_warnings"])


@needs_pyarrow
def test_partial_month(tmp_path, cfg):
    """T381-10: 22 文件/23 日 -> partial；19 日 -> 整月剔除。"""
    from backtest.execution.shell.loaders import MinuteLoader
    from backtest.execution.shell.panels import MinutePanelBuilder
    root = tmp_path / "min"
    root.mkdir()
    for d in range(1, 23):
        _write_day(root / ("2023-01-%02d.feather" % d), _rising())
    for d in range(1, 20):
        _write_day(root / ("2023-02-%02d.feather" % d), _rising())
    cfg2 = dataclasses.replace(cfg, minute_start="2023-01-01",
                               minute_end="2023-02-28", lambda_min_days=5)
    daily = _daily_ref({"2023-01": 23, "2023-02": 23})
    out = MinutePanelBuilder(cfg2, loader=MinuteLoader(root),
                             daily=daily).build()
    cov = out["coverage"]
    assert "2023-01" in cov.partial_months
    assert "2023-02" not in cov.months
    assert any("2023-02" in w for w in out["evidence_warnings"])


def test_coverage_gate():
    """T381-11: 覆盖度 0.671 -> (False, msgs)；PanelCoverage 对象同参可入。"""
    from backtest.execution.shell.panels import PanelCoverage, coverage_gate
    cov = {"universe_ratio": {"2023-01": 0.671, "2023-02": 0.68},
           "board_counts": {"沪主板": 100, "深主板": 0}}
    ok, msgs = coverage_gate(cov)
    assert ok is False
    assert msgs
    assert any("深市主板" in m or "中位" in m for m in msgs)
    obj = PanelCoverage(
        window=("2020-01", "2023-03"), months=["2023-01", "2023-02"],
        partial_months=[], missing_months=[],
        stock_median=4900.0,
        universe_ratio={"2023-01": 0.671, "2023-02": 0.68},
        limit_lock_ratio=0.05,
        board_counts={"沪主板": 100, "深主板": 0})
    ok_obj, msgs_obj = coverage_gate(obj)
    assert ok_obj is False
    assert msgs_obj == msgs


# ---------------------------------------------------------------- v3.9.4
def test_coverage_intersection(cfg, daily_ref):
    """T394-5: 交集比值 + 原式披露；stock_median 仍取 counts。"""
    from backtest.execution.shell.panels import MinutePanelBuilder

    builder = MinutePanelBuilder(cfg, loader=FakeLoader({}), daily=daily_ref)
    builder._month_codes = {"2023-01": np.asarray([1, 2, 999999])}
    cov = builder._coverage(["2023-01"], [], [], {"2023-01": 6},
                            {"2023-01": 0.0})
    assert cov.universe_ratio["2023-01"] == 0.5       # |{1,2}| / 4
    assert cov.ratio_raw["2023-01"] == 1.5            # 6 / 4（旧式分子）
    assert cov.stock_median == 6.0                    # INV-4
    assert cov.as_dict()["ratio_raw"]["2023-01"] == 1.5


def test_panel_coverage_ratio_raw_default():
    """T394-8: 旧构造（不传 ratio_raw）可用；as_dict 含空 dict。"""
    from backtest.execution.shell.panels import PanelCoverage

    cov = PanelCoverage(window=("2023-01", "2023-01"), months=["2023-01"],
                        partial_months=[], missing_months=[],
                        stock_median=1.0,
                        universe_ratio={"2023-01": 0.5},
                        limit_lock_ratio=0.0, board_counts={"深主板": 1})
    assert cov.ratio_raw == {}
    assert cov.as_dict()["ratio_raw"] == {}


def test_panel_hash_stable(cfg, daily_ref):
    """T394-7: 同一输入两次 _panel_hash 相同；payload 无 coverage 键（回归护栏，非红）。"""
    import inspect
    from backtest.execution.shell.panels import MinutePanelBuilder

    b1 = MinutePanelBuilder(cfg, loader=FakeLoader({}), daily=daily_ref)
    b2 = MinutePanelBuilder(cfg, loader=FakeLoader({}), daily=daily_ref)
    assert b1._panel_hash(["2023-01"], 3, 100) == b2._panel_hash(
        ["2023-01"], 3, 100)
    # INV-2/D8：hash payload 不含覆盖度键（复审 F2，以源码文本断言补齐）
    src = inspect.getsource(MinutePanelBuilder._panel_hash)
    assert "coverage" not in src


# ---------------------------------------------------------------- R4
def _impact_fit(p, impact, sigma):
    from backtest.execution.core.impact import (LinearImpact, LogImpact,
                                                PowerImpact, SqrtImpact,
                                                cross_val_rmse, select_models)
    models = (SqrtImpact(), LinearImpact(), LogImpact(), PowerImpact())
    cv = cross_val_rmse(list(models), p, impact, sigma)
    primary, _tied = select_models(cv)
    fitted = {}
    for model in models:
        try:
            fitted[model.name] = model.fit(p, impact, sigma)
        except ValueError:
            fitted[model.name] = None
    return {"primary": primary, "params": fitted.get(primary),
            "sigma_median": float(np.median(sigma)),
            "cv_rmse": {k: (None if not np.isfinite(v) else float(v))
                        for k, v in cv.items()}}


def test_assemble_and_run_calibration(cfg):
    """T381-12: 装配 -> run_calibration；impact_fit.params == models[primary]。"""
    from backtest.execution.shell.panels import (assemble_panels,
                                                 build_daily_panels)
    from backtest.execution.shell.runner import run_calibration
    rng = np.random.default_rng(7)
    n = 60
    p = rng.uniform(1e-3, 0.05, n)
    sigma = np.full(n, 0.02)
    impact = 0.5 * sigma * np.sqrt(p) + rng.normal(0.0, 1e-4, n)
    fit = _impact_fit(p, impact, sigma)
    minute = {"impact_samples": {"p": p, "impact": impact, "sigma": sigma},
              "evidence_warnings": []}
    ex_m = pd.Series(rng.normal(0.01, 0.02, 30),
                     index=pd.date_range("2020-01-31", periods=30, freq="ME"))
    portfolio = {
        "aum_ref": 1e10,
        "excess_m": ex_m,
        "excess_d": pd.Series(rng.normal(0.0005, 0.01, 100)),
        "turnover_m": pd.Series([0.2] * 30),
        "regime_p95": {"calm": 0.005, "vol": 0.01},
        "window_capacity": {"24": 12e9, "36": 11e9, "48": 10e9, "60": 9e9},
        "notional": np.array([1e6, 2e6]),
        "adv": np.array([1e9, 2e9]),
        "p_cost": 0.01,
        "sigma_port": 0.02,
    }
    daily = build_daily_panels(cfg, None, portfolio, impact_fit=fit)
    panels = assemble_panels(minute, daily, "minutes")
    out = run_calibration(
        cfg, capacity_fn=lambda p95, ref, cap: float(cap) / float(p95),
        panels=panels)
    assert out["capacity"]["regimes"]
    assert out["capacity"]["avew"]["primary"] is not None
    assert out["decay"]["net"]
    assert out["decay"]["execution"] is not None
    primary = out["selection"]["primary"]
    assert fit["params"] == out["models"][primary]["params"]


def test_panel_hash_stability(cfg, daily_ref):
    """T381-13: 同输入双跑相等；改 windows 即变。"""
    from backtest.execution.shell.panels import MinutePanelBuilder
    cfg2 = _cfg_window(cfg)
    by_month = {"2023-01": _agg("2023-01"), "2023-02": _agg("2023-02"),
                "2023-03": _agg("2023-03")}
    h1 = MinutePanelBuilder(cfg2, loader=FakeLoader(by_month),
                            daily=daily_ref).build()["panel_hash"]
    h2 = MinutePanelBuilder(cfg2, loader=FakeLoader(by_month),
                            daily=daily_ref).build()["panel_hash"]
    assert h1 == h2
    cfg3 = dataclasses.replace(cfg2, windows=(24, 36))
    h3 = MinutePanelBuilder(cfg3, loader=FakeLoader(by_month),
                            daily=daily_ref).build()["panel_hash"]
    assert h3 != h1


def test_missing_months(cfg, daily_ref):
    """T381-14: FakeLoader 缺 1 月 -> missing_months 记录且 build 不抛。"""
    from backtest.execution.shell.panels import MinutePanelBuilder
    cfg2 = _cfg_window(cfg)
    by_month = {"2023-01": _agg("2023-01"), "2023-02": _agg("2023-02")}
    out = MinutePanelBuilder(cfg2, loader=FakeLoader(by_month),
                             daily=daily_ref).build()
    assert "2023-03" in out["coverage"].missing_months
    assert "2023-01" in out["coverage"].months


def test_no_pyarrow_degrade(monkeypatch, cfg, tmp_path, daily_ref):
    """T381-15: has_pyarrow=False -> CalibrationUnavailable；evidence 回 ohlc。"""
    from backtest.execution.ports import CalibrationUnavailable
    from backtest.execution.shell import panels
    from backtest.execution.shell.loaders import resolve_evidence_level
    monkeypatch.setattr(panels, "has_pyarrow", lambda: False)
    cfg2 = dataclasses.replace(cfg, data_root=str(tmp_path))
    builder = panels.MinutePanelBuilder(cfg2, loader=FakeLoader({}),
                                        daily=daily_ref)
    with pytest.raises(CalibrationUnavailable):
        builder.build()
    assert resolve_evidence_level(cfg2) == "ohlc"


def test_impact_samples_month_meta(cfg, daily_ref):
    """TP10-5: build() 输出月标签数组与 meta 三键，粒度仍 daily。"""
    from backtest.execution.shell.panels import MinutePanelBuilder
    cfg2 = _cfg_window(cfg)
    by_month = {"2023-01": _agg("2023-01"), "2023-02": _agg("2023-02"),
                "2023-03": _agg("2023-03")}
    out = MinutePanelBuilder(cfg2, loader=FakeLoader(by_month),
                             daily=daily_ref).build()
    samples = out["impact_samples"]
    meta = out["impact_samples_meta"]
    assert "month" in samples
    assert (len(samples["month"]) == len(samples["p"])
            == len(samples["impact"]) == len(samples["sigma"]))
    assert meta["cluster"] == "month"
    assert meta["ci"] == "month_cluster_pairs"
    assert meta["granularity"] == "daily"
    assert meta["n_clusters"] == len(set(samples["month"]))
    assert set(samples["month"]) <= set(out["coverage"].months)


def test_month_true_subset_when_adv_missing(cfg, daily_ref):
    """C-V3/INV-3 真子集边界：某月 ADV 全缺 -> month 为 coverage.months
    真子集且 build 不报错（Step 10 ADD P2-1 补测）。"""
    from backtest.execution.shell.panels import MinutePanelBuilder
    cfg2 = _cfg_window(cfg)
    by_month = {"2023-01": _agg("2023-01"), "2023-02": _agg("2023-02"),
                "2023-03": _agg("2023-03")}
    adv = daily_ref.adv.copy()
    adv.loc["2023-02"] = np.nan
    ref = dataclasses.replace(daily_ref, adv=adv)
    out = MinutePanelBuilder(cfg2, loader=FakeLoader(by_month),
                             daily=ref).build()
    samples = out["impact_samples"]
    assert set(samples["month"]) < set(out["coverage"].months)
    assert "2023-02" not in set(samples["month"])


def test_panel_cache(tmp_path, cfg, daily_ref):
    """T381-16: 缓存写入 -> 命中；改 config_hash -> 未命中。"""
    from backtest.execution.shell.panels import MinutePanelBuilder
    cfg2 = _cfg_window(cfg)
    by_month = {"2023-01": _agg("2023-01"), "2023-02": _agg("2023-02"),
                "2023-03": _agg("2023-03")}
    out1 = MinutePanelBuilder(cfg2, loader=FakeLoader(by_month),
                              daily=daily_ref, cache_dir=tmp_path).build()
    out2 = MinutePanelBuilder(cfg2, loader=FakeLoader(by_month),
                              daily=daily_ref, cache_dir=tmp_path).build()
    assert out2["cache"]["hits"] >= 3
    assert out2["panel_hash"] == out1["panel_hash"]
    cfg3 = dataclasses.replace(cfg2, windows=(24, 36))
    out3 = MinutePanelBuilder(cfg3, loader=FakeLoader(by_month),
                              daily=daily_ref, cache_dir=tmp_path).build()
    assert out3["cache"]["hits"] == 0


# ---------------------------------------------------------------- R5（真实数据）
@pytest.fixture(scope="module")
def real_context():
    if not (MINUTE_ROOT.is_dir() and DATA_ROOT.is_dir()):
        pytest.skip("真实数据缺失（分钟/日频）")
    sys.path.insert(0, str(ROOT))
    sys.path.insert(0, str(ROOT / "scripts"))
    import verify_capacity_impact as vci
    return vci, vci.build_panels(str(DATA_ROOT))


@pytest.fixture(scope="module")
def real_month(real_context):
    vci, panels = real_context
    from backtest.execution.config import CalibrationConfig
    from backtest.execution.shell.panels import MinutePanelBuilder
    config = CalibrationConfig()
    builder = MinutePanelBuilder(config, daily=vci.daily_ref(panels, config))
    t0 = time.time()
    out = builder.build(months=["2023-03"])
    return vci, panels, config, out, time.time() - t0


@needs_minutes
@needs_daily
def test_real_month_panel(real_month):
    """T381-17: 2023-03 单月覆盖度 >= 0.90、深主板 > 0。"""
    _vci, _panels, _cfg, out, elapsed = real_month
    cov = out["coverage"].as_dict()
    assert cov["universe_ratio"]["2023-03"] >= 0.90
    assert cov["board_counts"]["深主板"] > 0
    target = ROOT / "out" / "v381_minute_202303.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps({
        "elapsed_s": elapsed, "coverage": cov,
        "lambda_stats": out["lambda_stats"],
        "impact_samples": out["impact_samples_meta"]},
        ensure_ascii=False, indent=2), encoding="utf-8")


@needs_minutes
@needs_daily
def test_report_four_sections(real_month):
    """T381-18: md 含面板覆盖度 / λ / 窗长容量 / 持有期净收益。"""
    from backtest.execution.shell.panels import (assemble_panels,
                                                 build_daily_panels)
    from backtest.execution.shell.report import render_markdown
    from backtest.execution.shell.runner import run_calibration
    vci, panels, config, minute_out, _elapsed = real_month
    portfolio = vci.build_portfolio_panels(panels, config)
    daily = build_daily_panels(config, panels, portfolio,
                               impact_fit=minute_out["impact_fit"])
    merged = assemble_panels(minute_out, daily, "minutes")
    result = run_calibration(
        config, capacity_fn=vci.capacity_from_p95,
        breakeven_fn=vci.breakeven_aum, panels=merged)
    result = vci.attach_panel_meta(result, minute_out, daily, config)
    md = render_markdown(result)
    for heading in ("面板覆盖度", "λ 显著性与填充", "窗长容量", "持有期净收益"):
        assert heading in md


# ---------------------------------------------------------------- R6
@needs_minutes
@needs_daily
def test_report_json_checks(tmp_path):
    """T381-20: --calibrate --report-json 的 checks 含三项且 status 可判定。"""
    script = ROOT / "scripts" / "verify_capacity_impact.py"
    report = tmp_path / "report.json"
    calib = tmp_path / "calib.json"
    proc = subprocess.run(
        [sys.executable, str(script), "--calibrate", "--no-minute",
         "--calibration-json", str(calib), "--report-json", str(report)],
        capture_output=True, text=True, timeout=1800)
    assert proc.returncode == 0, proc.stderr[-2000:]
    payload = json.loads(report.read_text(encoding="utf-8"))
    ids = [c["id"] for c in payload["checks"]]
    assert {"calibrate", "evidence_level", "coverage"} <= set(ids)
    assert payload["status"] in ("pass", "fail")


# ---------------------------------------------------------------- v3.9.2 口径修复
def _agg_varying(ym):
    """v3.9.2 T1：ret_day 日间变化、分钟 sigma 固定 0.02 的合成聚合。"""
    from backtest.execution.shell.loaders import MinuteDayAggregate
    days = 12
    ret = np.tile(np.array([0.02, -0.01, 0.005, 0.03, -0.02,
                            0.01, 0.0, 0.015, -0.005, 0.025, -0.015, 0.008]), 2)
    signed = np.tile(np.array([1.0, 1.6, 1.2, 2.0, 0.8, 1.4,
                               1.1, 1.8, 0.9, 1.3, 1.5, 0.7]) * 1e8, 2)
    n = ret.size
    return MinuteDayAggregate(
        date=np.asarray(["%s-%02d" % (ym, i % days + 1) for i in range(n)],
                        dtype=object),
        stock_code=np.repeat(np.array([1, 600000], dtype=np.int64), days),
        signed_day=signed, amount_day=np.full(n, 1e9),
        ret_day=ret, sigma=np.full(n, 0.02),
        n_bars=np.full(n, 240, dtype=np.int64),
        limit_lock=np.zeros(n, dtype=bool))


def test_impact_sigma_is_daily_scale(cfg, daily_ref):
    """T1（v3.9.2）：冲击样本 sigma 取日收益 std，不再用分钟 bar sigma。"""
    from backtest.execution.shell.panels import MinutePanelBuilder
    builder = MinutePanelBuilder(cfg, loader=FakeLoader({}), daily=daily_ref)
    agg = _agg_varying("2023-01")
    builder._month_lambda("2023-01", agg)
    expected = float(np.std(np.asarray(agg.ret_day)[:12], ddof=1))
    assert builder._samples
    for row in builder._samples:
        assert abs(row[2] - expected) < 1e-12
        assert abs(row[2] - 0.02) > 1e-9


def _panel_portfolio(ex_d):
    return {"aum_ref": 1e10,
            "excess_m": pd.Series([0.01, 0.02, 0.015]),
            "excess_d": pd.Series(ex_d),
            "turnover_m": pd.Series([0.2, 0.2, 0.2]),
            "p_cost": 0.01, "sigma_port": 0.02}


def test_c_gate_falls_back_on_noise(cfg):
    """T2（v3.9.2）：c 标不可识别时，成本回退 c=0.5。"""
    from backtest.execution.shell.panels import build_daily_panels
    fit = {"primary": "sqrt", "params": {"c": 15.0},
           "sigma_median": 0.005, "identifiable": False,
           "cv_rmse": {}, "tied": ["sqrt"]}
    daily = build_daily_panels(cfg, None, _panel_portfolio([0.01, -0.01] * 50),
                               impact_fit=fit)
    assert daily["impact_bps_source"] == "default_fallback"
    assert daily["cost_by_h"][20] == pytest.approx(8e6)
    assert any("c 不可识别" in w for w in daily["evidence_warnings"])


def test_rho_uses_daily_series(cfg):
    """T4（v3.9.2）：rho 来自日频序列，并带频率元数据。"""
    from backtest.execution.shell.panels import build_daily_panels
    ex_d = list(np.random.default_rng(3).normal(0.0005, 0.01, 120))
    daily = build_daily_panels(cfg, None, _panel_portfolio(ex_d))
    assert daily["rho_freq"] == "daily"
    assert daily["rho_n"] == len(ex_d)
    assert daily["rho_series"] == [float(v) for v in ex_d]


def test_rho_nonpositive_falls_back(cfg):
    """T5（v3.9.2）：rho<=0 回退 1.0，retention 不再符号翻转。"""
    from backtest.execution.shell.panels import build_daily_panels
    daily = build_daily_panels(cfg, None, _panel_portfolio([0.01, -0.01] * 50))
    assert daily["rho"] == 1.0
    assert any("无衰减" in w for w in daily["evidence_warnings"])


def test_temporary_basis_flagged(cfg):
    """T6（v3.9.2）：temporary 标注为组合 AR(1) 代理，不进入容量。"""
    from backtest.execution.shell.panels import build_daily_panels
    daily = build_daily_panels(cfg, None, _panel_portfolio([0.01, -0.01] * 50))
    assert daily["temporary_basis"] == "portfolio_ar1_proxy"
    assert any("非 T+1" in w for w in daily["evidence_warnings"])


def test_daily_panels_emit_decay_matrix(cfg):
    """T393-10: 校准分支输出衰减 A 矩阵；无 a_by_period 时不写新键。"""
    from backtest.execution.shell.panels import build_daily_panels
    portfolio = _panel_portfolio([0.01, -0.01] * 50)
    rows = [[float(h) * 1e-3 for h in range(1, 61)],
            [float(h) * 2e-3 for h in range(1, 61)],
            [np.nan] * 60]
    portfolio["a_by_period"] = rows
    daily = build_daily_panels(cfg, None, portfolio)
    assert daily["decay_h_max"] == 60
    assert daily["decay_a_by_period"][0][:3] == [1e-3, 2e-3, 3e-3]
    assert daily["decay_a_by_period"][2][0] is None
    assert daily["alpha0_anchored"] == pytest.approx(0.03)

    plain = build_daily_panels(cfg, None,
                               _panel_portfolio([0.01, -0.01] * 50))
    for key in ("decay_a_by_period", "decay_h_max", "alpha0_anchored"):
        assert key not in plain


# ---------------------------------------------------------------- v3.9.5 P-003
def test_T3100_10_panels_fallback_and_real_branch(cfg):
    """T3100-10: 无事件 → 回退旧代理（warning 逐字）；有事件 → 真实现装配。"""
    from backtest.execution.shell.panels import (_has_reversal_events,
                                                 build_daily_panels)

    fallback = build_daily_panels(
        cfg, None, _panel_portfolio([0.01, -0.01] * 50))
    assert fallback["temporary_basis"] == "portfolio_ar1_proxy"
    assert set(fallback["temporary"]) == {"r1", "rev1"}
    assert ("temporary_share 为组合日超额 AR(1) 代理，非 T+1 反转，不进入容量"
            in fallback["evidence_warnings"])
    assert len(fallback["temporary_proxy_ar1"]) == 3
    assert fallback["temporary_proxy_basis"] == "portfolio_ar1_proxy"
    assert fallback["reversal_counts"] == {}

    ev = {"rt": [0.02, 0.01], "rt1": [-0.01, 0.02],
          "side": [1, -1], "weight": [0.5, 0.5], "month": [0, 1]}
    assert _has_reversal_events({"reversal": ev}) is True
    assert _has_reversal_events({"reversal": {"r1": [0.1], "rev1": [0.1]}}) \
        is False
    assert _has_reversal_events({"reversal": dict(ev, month=[0])}) is False

    portfolio = _panel_portfolio([0.01, -0.01] * 50)
    portfolio["reversal"] = dict(ev, price_basis="adj_close_to_close_cs")
    portfolio["reversal_counts"] = {
        "n_events": 2, "n_months": 2, "n_buy": 1, "n_sell": 1,
        "n_first_period": 0, "n_suspended_t": 0, "n_suspended_t1": 0,
        "n_limit_up_t": 0, "n_limit_down_t": 0, "n_limit_t1": 0,
        "n_st": 0, "n_tiny": 0, "n_extreme": 0, "n_missing": 0,
        "n_limit_down_unavailable": False}
    real = build_daily_panels(cfg, None, portfolio)
    assert real["temporary_basis"] == "cross_section_t1"
    assert set(real["temporary"]) == {"rt", "rt1", "side", "weight",
                                      "month", "price_basis"}
    assert real["temporary"]["price_basis"] == "adj_close_to_close_cs"
    assert real["reversal_counts"]["n_events"] == 2
    assert any("截面 T+1 反转" in w for w in real["evidence_warnings"])
    assert not any("非 T+1" in w for w in real["evidence_warnings"])


# ---------------------------------------------------------------- v3.14.0 P-046
def _fit_p046():
    return {"primary": "sqrt", "params": {"c": 0.5}, "identifiable": True,
            "cv_rmse": {}, "tied": ["sqrt"]}


def _port_p046(**kw):
    base = _panel_portfolio([0.01, -0.01] * 50)
    base.update({"p_cost_p95": 0.02, "p_cost_median": 0.01,
                 "sigma_p95": 0.02, "sigma_median": 0.02})
    base.update(kw)
    return base


def test_T046_1_execution_days_divides_p(cfg):
    """T046-1: execution_days 折算应用参与率（D1/INV-5）。"""
    from backtest.execution.shell.panels import build_daily_panels
    d1 = build_daily_panels(cfg, None, _port_p046(), impact_fit=_fit_p046())
    cfg5 = dataclasses.replace(cfg, execution_days=5)
    d5 = build_daily_panels(cfg5, None, _port_p046(), impact_fit=_fit_p046())
    expect = d1["cost_breakdown_bps"]["impact"] / (5 ** 0.5)
    assert d5["cost_breakdown_bps"]["impact"] == pytest.approx(expect)


def test_T046_2_p_support_extrapolated(cfg):
    """T046-2: 应用 p95 / 标定 p99 > 3x → extrapolated + warning（不改数）。"""
    from backtest.execution.shell.panels import build_daily_panels
    samples = {"p": np.full(20, 0.01),
               "impact": np.linspace(0.001, 0.002, 20),
               "sigma": np.full(20, 0.02)}
    daily = build_daily_panels(cfg, None, _port_p046(p_cost_p95=0.05),
                               impact_fit=_fit_p046(),
                               impact_samples=samples)
    ps = daily["p_support"]
    assert ps["p99"] == pytest.approx(0.01)
    assert ps["ratio"] == pytest.approx(5.0)
    assert ps["extrapolated"] is True
    assert any("p_support_extrapolated" in w
               for w in daily["evidence_warnings"])
    daily2 = build_daily_panels(cfg, None, _port_p046(),
                                impact_fit=_fit_p046(),
                                impact_samples=samples)
    assert daily2["p_support"]["extrapolated"] is False


def test_T046_4_p95_above_median(cfg):
    """T046-4: 重尾下 p95 成本 > median 成本（INV-4）。"""
    from backtest.execution.shell.panels import build_daily_panels
    daily = build_daily_panels(cfg, None, _port_p046(),
                               impact_fit=_fit_p046())
    for h in (5, 10, 20):
        assert daily["cost_by_h"][h] > daily["cost_by_h_median"][h]


def test_T046_5_median_fallback_bitwise(cfg):
    """T046-5: median 回退与旧公式逐位一致（INV-2/INV-3）。"""
    from backtest.execution.shell.panels import build_daily_panels
    cfgm = dataclasses.replace(cfg, cost_quantile="median")
    daily = build_daily_panels(cfgm, None, _port_p046(),
                               impact_fit=_fit_p046())
    assert daily["cost_by_h"][20] == pytest.approx(8e6)
    assert daily["cost_by_h"] == daily["cost_by_h_median"]
    with pytest.raises(ValueError):
        build_daily_panels(dataclasses.replace(cfg, cost_quantile="p99"),
                           None, _port_p046(), impact_fit=_fit_p046())


def test_T046_7_breakdown_identity(cfg):
    """T046-7: 五分项齐全；分项和 == FEE_BPS（INV-1）。"""
    from backtest.execution.shell.panels import (COMMISSION_BPS, FEE_BPS,
                                                 STAMP_BPS, TRANSFER_BPS,
                                                 build_daily_panels)
    daily = build_daily_panels(cfg, None, _port_p046(),
                               impact_fit=_fit_p046())
    bd = daily["cost_breakdown_bps"]
    assert set(bd) == {"commission", "stamp_symmetric", "transfer",
                       "spread_buffer", "impact"}
    assert bd["stamp_symmetric"] == pytest.approx(STAMP_BPS / 2.0)
    total = (bd["commission"] + bd["stamp_symmetric"] + bd["transfer"]
             + bd["spread_buffer"])
    assert total == pytest.approx(FEE_BPS, rel=1e-12)
    assert (COMMISSION_BPS, STAMP_BPS, TRANSFER_BPS) == (2.5, 5.0, 0.1)


def test_T046_8_spread_disclosed(cfg):
    """T046-8: 价差显式排除；残差缓冲 4.9；cost_per_side = FEE_BPS+impact。"""
    from backtest.execution.shell.panels import FEE_BPS, build_daily_panels
    daily = build_daily_panels(cfg, None, _port_p046(),
                               impact_fit=_fit_p046())
    assert daily["spread_included"] is False
    assert daily["cost_breakdown_bps"]["spread_buffer"] == pytest.approx(4.9)
    assert daily["cost_per_side_bps"] == pytest.approx(
        FEE_BPS + daily["cost_breakdown_bps"]["impact"])


def test_T046_16_limit_lock_disclosed(cfg):
    """T046-16: 涨跌停未剔除显式披露（N-2/D10）。"""
    from backtest.execution.shell.panels import build_daily_panels
    daily = build_daily_panels(cfg, None, _port_p046(),
                               impact_fit=_fit_p046())
    assert daily["limit_lock_excluded"] is False
    assert "limit_lock_not_excluded" in daily["evidence_warnings"]


# ---------------------------------------------------------------- v3.9.6 P-015
def _trim_month(tmp_path, ym="2020-02"):
    """复制一个月 feather 到 tmp，按代码排序后裁掉约 30%（保留 ≈70%）。"""
    pyarrow_feather = pytest.importorskip("pyarrow.feather")
    src = MINUTE_ROOT
    dst = tmp_path / "minutes"
    dst.mkdir(parents=True, exist_ok=True)
    files = sorted(src.glob("%s-*.feather" % ym))
    assert files, "无 %s 分钟文件" % ym
    for f in files:
        frame = pyarrow_feather.read_table(str(f)).to_pandas()
        codes = np.sort(frame["stock_code"].unique())
        # 按代码尾号裁剪（跨文件一致）；若按文件内下标裁，
        # 月度并集会重新补回被裁代码，覆盖度近似不变。
        drop = set(int(c) for c in codes.tolist() if int(c) % 10 <= 2)
        keep = [c for c in codes if int(c) not in drop]
        pyarrow_feather.write_feather(
            frame[frame["stock_code"].isin(keep)], str(dst / f.name))
    assert len(list(dst.glob("*.feather"))) == len(files)
    return dst


def _vci():
    """导入 scripts/verify_capacity_impact.py（进程内 CLI 测试用）。"""
    for path in (str(ROOT), str(ROOT / "scripts")):
        if path not in sys.path:
            sys.path.insert(0, path)
    import verify_capacity_impact as vci
    return vci


def test_T396_8_minute_root_cli_contract():
    """T396-8: --minute-root 参数存在且默认 None（不传时 cfg 默认值不变）。"""
    script = ROOT / "scripts" / "verify_capacity_impact.py"
    proc = subprocess.run([sys.executable, str(script), "--help"],
                          capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stderr[-2000:]
    assert "--minute-root" in proc.stdout
    from backtest.execution.config import CalibrationConfig
    assert CalibrationConfig().minute_root == r"E:\Level 1 Data"


@needs_pyarrow
@needs_minutes
@needs_daily
def test_T396_9_force_coverage_e2e(tmp_path):
    """T396-9: 真实低覆盖 → 严格 exit 2；--force-coverage → exit 0 且留痕。"""
    minutes = _trim_month(tmp_path)
    script = ROOT / "scripts" / "verify_capacity_impact.py"
    base = [sys.executable, str(script), "--calibrate",
            "--minute-root", str(minutes)]

    strict_json = tmp_path / "strict.json"
    strict = subprocess.run(
        base + ["--calibration-json", str(strict_json)],
        capture_output=True, text=True, timeout=1800)
    assert strict.returncode == 2, (strict.stdout[-2000:],
                                    strict.stderr[-2000:])
    assert "coverage_gate_forced" not in strict.stdout

    forced_json = tmp_path / "forced.json"
    forced = subprocess.run(
        base + ["--calibration-json", str(forced_json), "--force-coverage"],
        capture_output=True, text=True, timeout=1800)
    assert forced.returncode == 0, (forced.stdout[-2000:],
                                    forced.stderr[-2000:])
    assert "门禁失败放行" in forced.stdout

    text = forced_json.read_text(encoding="utf-8")
    assert "coverage_gate_forced:" in text
    payload = json.loads(text)
    ratio = payload["panels"]["coverage"]["universe_ratio"]
    assert ratio, "校准工件缺 universe_ratio"
    assert min(ratio.values()) < 0.90


def test_T397_1_empty_overrides_equivalence():
    """T397-1: 不传 --minute-root 时 cfg 与 **{} 完全等价（INV-4）。"""
    from backtest.execution.config import CalibrationConfig

    root = r"E:\Ashare_data"
    a = CalibrationConfig(data_root=root)
    b = CalibrationConfig(data_root=root, **{})
    assert a == b
    assert a.config_hash() == b.config_hash()
    assert a.minute_root == r"E:\Level 1 Data"


@needs_pyarrow
def test_T397_2_empty_minute_root_raises(tmp_path):
    """T397-2: 空分钟根 → build() 抛 CalibrationUnavailable（不静默返回空面板）。"""
    from backtest.execution.config import CalibrationConfig
    from backtest.execution.ports import CalibrationUnavailable
    from backtest.execution.shell.loaders import MinuteLoader
    from backtest.execution.shell.panels import DailyRef, MinutePanelBuilder

    cfg = CalibrationConfig(minute_root=str(tmp_path))
    builder = MinutePanelBuilder(
        cfg,
        loader=MinuteLoader(str(tmp_path), sigma_bars=cfg.bvc_sigma_bars),
        daily=DailyRef(days_by_month={}))
    with pytest.raises(CalibrationUnavailable, match="无可用月份"):
        builder.build()


@needs_pyarrow
def test_T397_4_minute_unavailable_exit2(tmp_path, monkeypatch, capsys):
    """T397-4: 空分钟根 → 一行 [minute] 提示 + 返回 2（无 traceback）。"""
    from backtest.execution.shell.panels import DailyRef

    vci = _vci()
    monkeypatch.setattr(sys, "argv", [
        "verify_capacity_impact.py", "--calibrate",
        "--minute-root", str(tmp_path)])
    monkeypatch.setattr(vci, "build_panels",
                        lambda root, adv_window=21: {})
    monkeypatch.setattr(vci, "daily_ref", lambda market, cfg: DailyRef())

    rc = vci.main()
    out = capsys.readouterr().out
    assert rc == 2, out[-2000:]
    assert "[minute]" in out and "无可用月份" in out
    assert "Traceback" not in out


# ---------------------------------------------------------------- P-008（T398）
def _align_ref(days=12, rows_by_day=None, extra_dates=()):
    """DailyRef + 逐日行数/交易日列表（P-008 运行时对齐用）。"""
    base = _daily_ref({"2023-01": int(days)})
    dates = ["2023-01-%02d" % (i + 1) for i in range(int(days))]
    base.dates_by_month = {"2023-01": dates + list(extra_dates)}
    base.rows_by_day = rows_by_day
    return base


def _build_p008(agg, ref, cfg):
    from backtest.execution.shell.panels import MinutePanelBuilder
    return MinutePanelBuilder(
        cfg, loader=FakeLoader({"2023-01": agg}), daily=ref).build()


def _rows_12(pet=4):
    return {"2023-01-%02d" % (i + 1): int(pet) for i in range(12)}


def test_T398_1_truncation_outlier(cfg):
    """T398-1: 逐日偏差 >5% → outlier_days + truncation warning。"""
    c = _cfg_window(cfg, "2023-01-01", "2023-01-31")
    rows = _rows_12()
    rows["2023-01-01"] = 20
    out = _build_p008(_agg("2023-01", days=12),
                      _align_ref(12, rows_by_day=rows), c)
    align = out["data_alignment"]
    assert [o["date"] for o in align["outlier_days"]] == ["2023-01-01"]
    assert align["outlier_days"][0]["diff_pct"] == -80.0
    assert align["outlier_days"][0]["minute"] == 4
    assert align["outlier_days"][0]["daily"] == 20
    assert any("data_alignment_truncation" in w and "2023-01-01" in w
               for w in out["evidence_warnings"])


def test_T398_2_missing_minute_day(cfg):
    """T398-2: 日频有、分钟无 → missing_minute_days + warning。"""
    c = _cfg_window(cfg, "2023-01-01", "2023-01-31")
    rows = _rows_12()
    rows["2023-01-13"] = 4
    out = _build_p008(
        _agg("2023-01", days=12),
        _align_ref(12, rows_by_day=rows, extra_dates=("2023-01-13",)), c)
    align = out["data_alignment"]
    assert align["missing_minute_days"] == [{"date": "2023-01-13", "daily": 4}]
    assert align["matched_days"] == 12
    assert align["daily_days"] == 13
    assert any("data_alignment_missing_day" in w and "2023-01-13" in w
               for w in out["evidence_warnings"])


def test_T398_3_zero_amount_count_keeps_lambda(cfg):
    """T398-3: 零成交只计数；λ / σ / panel_hash 与基线逐位相同。"""
    c = _cfg_window(cfg, "2023-01-01", "2023-01-31")
    rows = _rows_12()
    agg0 = _agg("2023-01", days=12)
    agg1 = _agg("2023-01", days=12)
    agg1.amount_day[:3] = 0.0
    out0 = _build_p008(agg0, _align_ref(12, rows_by_day=rows), c)
    out1 = _build_p008(agg1, _align_ref(12, rows_by_day=rows), c)
    assert out0["data_alignment"]["zero_amount"]["pairs"] == 0
    assert out1["data_alignment"]["zero_amount"]["pairs"] == 3
    assert out1["lambda_stats"] == out0["lambda_stats"]
    assert out1["panel_hash"] == out0["panel_hash"]


def test_T398_4_panel_hash_ignores_alignment(cfg):
    """T398-4: 注入/不注入 rows_by_day，panel_hash 逐位相同（INV-2）。"""
    c = _cfg_window(cfg, "2023-01-01", "2023-01-31")
    rows = _rows_12()
    out_no = _build_p008(_agg("2023-01", days=12),
                         _align_ref(12, rows_by_day=None), c)
    out_yes = _build_p008(_agg("2023-01", days=12),
                          _align_ref(12, rows_by_day=rows), c)
    assert out_no["panel_hash"] == out_yes["panel_hash"]
    assert out_no["data_alignment"]["daily_rows_available"] is False
    assert out_yes["data_alignment"]["daily_rows_available"] is True


def test_T398_5_partial_mode_warning(cfg):
    """T398-5: 旧 DailyRef（无 rows_by_day）→ partial warning，不抛异常。"""
    c = _cfg_window(cfg, "2023-01-01", "2023-01-31")
    out = _build_p008(_agg("2023-01", days=12),
                      _align_ref(12, rows_by_day=None), c)
    align = out["data_alignment"]
    assert align["daily_rows_available"] is False
    assert align["matched_days"] is None
    assert align["total"]["daily"] is None
    assert any("data_alignment_partial" in w
               for w in out["evidence_warnings"])


def test_T398_8_monthly_schema(cfg):
    """T398-8: monthly 每行键集固定 7 键，无私有键泄漏。"""
    c = _cfg_window(cfg, "2023-01-01", "2023-01-31")
    out = _build_p008(_agg("2023-01", days=12),
                      _align_ref(12, rows_by_day=_rows_12()), c)
    monthly = out["data_alignment"]["monthly"]
    assert len(monthly) == 1
    assert set(monthly[0]) == {
        "month", "minute", "daily", "diff_pct", "minute_days",
        "daily_days", "zero_amount"}
    assert not any(k.startswith("_") for k in monthly[0])
