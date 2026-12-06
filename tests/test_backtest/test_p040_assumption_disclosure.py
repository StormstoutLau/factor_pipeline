# -*- coding: utf-8 -*-
"""P-040 回测假设披露链 — TDD 测试（T040-1 ~ T040-10）。

红→绿纪律：本文件先在未实现 `backtest/report.py` 的版本上失败。
"""

import hashlib
import json
import os
import subprocess
import sys

import numpy as np
import pandas as pd
import pytest

from backtest.engine import FactorBacktestEngine
from backtest.report import (
    REQUIRED_ASSUMPTION_KEYS,
    ASSUMPTION_KEY_VALUES,
    AssumptionDisclosureError,
    BacktestReport,
    build_assumptions,
    build_report,
    render_markdown,
)
from backtest.tradability import TradabilityPolicy
from backtest.tradability_inputs import build_tradability_inputs
from backtest.tradability_loader import _PANEL_CACHE, TradabilitySpec

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))

# 改动前抓取的 p022 golden SHA256（T040-9）；此后任何字节变化都应失败。
GOLDEN_P022_SHA = (
    "56b01fa95273adb6912ad3e94a93abf9aff7d033656f013ecfd1d7a085ab925d"
)

# 改动前 off 路径数值摘要（T040-8），由 out/p040_default_baseline.json 固化。
OFF_BASELINE = {
    "turnover": "01044d376a4c821c2b346aa606e0add61d2d48f3c72060e13b6889ad4932e8c5",
    "rank_ic_series": "e34b8d55a018ff3dfd6681255a49f065775c87f673afae44d0a137ad61fd319e",
    "long_short_returns": "c3398d6368aeec8282379b3a5df45c3b010a0cf94080202d97b48b59b2fcb0d3",
    "spread": -0.18538708902852244,
}

_PANELS = {
    "close": pd.DataFrame(
        10.0 + np.arange(9)[:, None] * 0.1 + np.arange(4)[None, :],
        index=pd.date_range("2024-01-02", periods=9, freq="B"),
        columns=["600000.SH", "000001.SZ", "300001.SZ", "600001.SH"]),
}
_PANELS["high"] = _PANELS["close"] * 1.01
_PANELS["low"] = _PANELS["close"] * 0.99
_PANELS["open_"] = _PANELS["close"]
_PANELS["volume"] = pd.DataFrame(1e6, index=_PANELS["close"].index,
                                 columns=_PANELS["close"].columns)
_PANELS["adj"] = pd.DataFrame(1.0, index=_PANELS["close"].index,
                              columns=_PANELS["close"].columns)
_PANELS["suspend"] = pd.DataFrame(np.nan, index=_PANELS["close"].index,
                                  columns=_PANELS["close"].columns,
                                  dtype=object)
_PANELS["name"] = pd.DataFrame("普通", index=_PANELS["close"].index,
                               columns=_PANELS["close"].columns, dtype=object)
_POLICY = TradabilityPolicy(execute_at="next_open",
                            unknown_policy="fallback_raw", mode="full")


class _FakeDL:
    def __init__(self, n_dates=40, n_stocks=30, seed=7):
        rng = np.random.default_rng(seed)
        self.n_dates, self.n_stocks = n_dates, n_stocks
        log_ret = rng.normal(0.001, 0.02, (n_dates, n_stocks))
        self.price_data = {"close": 100 * np.exp(np.cumsum(log_ret, axis=0))}
        self.factor_data = {"f1": rng.normal(0, 1, (n_dates, n_stocks))}


@pytest.fixture(autouse=True)
def _clear_panel_cache():
    _PANEL_CACHE.clear()
    yield
    _PANEL_CACHE.clear()


def _digest(a):
    a = np.ascontiguousarray(np.asarray(a, dtype=float))
    return hashlib.sha256(a.tobytes()).hexdigest()


def _assumption(**overrides):
    base = {
        "price_basis": "raw_adj_ref",
        "return_price_basis": "close",
        "turnover_basis": "effective_long_only",
        "short_leg_unmodeled": True,
        "cost_model": "none",
    }
    base.update(overrides)
    return base


def _result(assumptions=None):
    return {
        "rank_icir": 0.12,
        "pearson_icir": 0.10,
        "hit_rate": 0.53,
        "turnover": 0.21,
        "ic_decay": np.array([0.1, 0.08, 0.05]),
        "spread": 0.03,
        "assumptions": _assumption() if assumptions is None else assumptions,
    }


# =============================================================================
# T040-1 / T040-2 / T040-3：engine 两条路径注入
# =============================================================================

def test_t040_1_off_path_assumptions():
    res = FactorBacktestEngine(
        _FakeDL(), config={"top_n": 0.5}).run()["f1"]
    a = res["assumptions"]
    assert a["price_basis"] == "unspecified"
    assert a["return_price_basis"] == "close"
    assert a["turnover_basis"] == "raw_positions"
    assert a["short_leg_unmodeled"] is False
    assert a["cost_model"] == "none"
    assert a["leg_scope"] == "long_short"
    assert "return_price_basis_source" not in a


def test_t040_2_on_path_assumptions():
    p = dict(_PANELS)
    inputs, _ = build_tradability_inputs(**p, policy=_POLICY)
    close = p["close"].to_numpy(float)
    res = FactorBacktestEngine(
        _FakeDL(close.shape[0], close.shape[1], seed=1),
        config={"top_n": 0.5}, tradability_inputs=inputs).run()["f1"]
    # tradability 既有三键名值不变（INV-3）
    blk = res["tradability"]
    assert blk["price_basis"] == "raw_adj_ref"
    assert blk["leg_scope"] == "long_only"
    assert blk["short_leg_unmodeled"] is True
    assert blk["turnover_basis"] == "effective_long_only"

    a = res["assumptions"]
    assert a["price_basis"] == "raw_adj_ref"
    assert a["turnover_basis"] == "effective_long_only"
    assert a["short_leg_unmodeled"] is True
    assert a["cost_model"] == "tradability_detailed"
    assert a["leg_scope"] == "long_only"


def test_t040_3_streaming_path_matches_whole(tmp_path):
    md = tmp_path / "market_data"
    md.mkdir(parents=True)
    for key, fname in (("close", "stock_close.pkl"),
                       ("high", "stock_high.pkl"),
                       ("low", "stock_low.pkl"),
                       ("open_", "stock_open.pkl"),
                       ("volume", "stock_volume.pkl"),
                       ("suspend", "stock_suspend.pkl"),
                       ("name", "stock_name.pkl"),
                       ("adj", "stock_adj.pkl")):
        _PANELS[key].to_pickle(md / fname)

    close = _PANELS["close"].to_numpy(float)
    dl = _FakeDL(close.shape[0], close.shape[1], seed=1)

    inputs, _ = build_tradability_inputs(**_PANELS, policy=_POLICY)
    whole = FactorBacktestEngine(
        dl, config={"top_n": 0.5},
        tradability_inputs=inputs).run()["f1"]["assumptions"]

    spec = TradabilitySpec(data_root=str(tmp_path), max_dates_per_chunk=3,
                           mode="auto")
    plan = spec.build_plan(_PANELS["close"].index, _PANELS["close"].columns)
    stream = FactorBacktestEngine(
        _FakeDL(close.shape[0], close.shape[1], seed=1),
        config={"top_n": 0.5},
        tradability_plan=plan).run()["f1"]["assumptions"]

    assert whole == stream


# =============================================================================
# T040-4：报告双出口
# =============================================================================

def test_t040_4_report_dual_exit():
    report = build_report({"f1": _result()})
    d = report.to_dict()
    assert set(d) == {"title", "generated_by", "factor_count",
                      "assumptions_table", "factors", "warnings"}
    assert d["factor_count"] == 1
    assert d["assumptions_table"]["f1"]["price_basis"] == "raw_adj_ref"
    json.dumps(d)  # 必须可序列化

    md = render_markdown(report)
    assert "假设与限制" in md
    assert "因子指标" in md
    assert "口径说明" in md
    assert "price_basis" in md

    empty = build_report({})
    assert empty.to_dict()["factor_count"] == 0
    assert "无因子" in render_markdown(empty)


# =============================================================================
# T040-5 / T040-6：门禁负例
# =============================================================================

def test_t040_5_gate_missing_block_and_key_and_enum():
    # Step 10 A-1：负例绑定各失败分支的消息——删 None 检查的变异会落入
    # 枚举分支（消息不同），match= 使该变异可被捕获而非被同型异常掩蔽
    with pytest.raises(AssumptionDisclosureError,
                       match="缺少 assumptions 区块"):
        build_report({"f1": {"rank_icir": 0.1}})

    missing = _assumption()
    del missing["cost_model"]
    with pytest.raises(AssumptionDisclosureError,
                       match="缺少必需 assumptions 键: cost_model"):
        build_report({"f1": _result(missing)})

    bad_enum = _assumption(cost_model="magic")
    with pytest.raises(AssumptionDisclosureError, match="取值越界"):
        build_report({"f1": _result(bad_enum)})

    none_val = _assumption(price_basis=None)
    with pytest.raises(AssumptionDisclosureError, match="不得为 None"):
        build_report({"f1": _result(none_val)})


def test_t040_6_bool_type_strict():
    with pytest.raises(AssumptionDisclosureError):
        build_report({"f1": _result(_assumption(short_leg_unmodeled=1))})
    # False 合法，不得被 truthiness 误判为缺失
    ok = build_report({"f1": _result(_assumption(short_leg_unmodeled=False))})
    assert ok.to_dict()["assumptions_table"]["f1"]["short_leg_unmodeled"] is False
    # Step 10 A-3（INV-5）：assumptions 不泄漏进 factors 摘要（cost_model 只
    # 标注），数组字段被丢弃
    assert ok.to_dict()["factors"]["f1"] == {
        "rank_icir": 0.12, "pearson_icir": 0.10, "hit_rate": 0.53,
        "turnover": 0.21, "spread": 0.03}
    # Step 10 A-4：cost_model 显式覆盖 → warning + assumptions_table 生效
    ov = build_report({"f1": _result()}, cost_model="shell_flat_bps")
    assert any(w.startswith("cost_model overridden by caller")
               for w in ov.warnings)
    assert ov.to_dict()["assumptions_table"]["f1"]["cost_model"] == \
        "shell_flat_bps"


# =============================================================================
# T040-7：口径消歧 + 回退
# =============================================================================

def test_t040_7_disambiguation_and_fallback():
    a = build_assumptions(
        tradability_block=None,
        alignment={"price_basis": "open", "execution_timing": "next_open"},
        cost_model="none")
    assert a["return_price_basis"] == "open"
    assert a["price_basis"] == "unspecified"  # 复权基准词表，不被 open 覆盖

    fb = build_assumptions(
        tradability_block=None, alignment={"execution_timing": "same_close"})
    assert fb["return_price_basis"] == "close"
    assert fb["return_price_basis_source"] == "fallback_same_close"

    engine_results = {"f1": dict(_result(fb))}
    report = build_report(engine_results)
    assert any("fell back" in w for w in report.warnings)
    # 披露键保留
    assert (report.to_dict()["assumptions_table"]["f1"]
            ["return_price_basis_source"]) == "fallback_same_close"


def test_required_keys_contract():
    assert tuple(REQUIRED_ASSUMPTION_KEYS) == (
        "price_basis", "return_price_basis", "turnover_basis",
        "short_leg_unmodeled", "cost_model")
    assert set(REQUIRED_ASSUMPTION_KEYS) <= set(ASSUMPTION_KEY_VALUES)


# =============================================================================
# T040-8 / T040-9：数值与 golden 零漂移
# =============================================================================

def test_t040_8_numeric_zero_drift():
    res = FactorBacktestEngine(
        _FakeDL(), config={"top_n": 0.5}).run()["f1"]
    assert _digest(res["turnover"]) == OFF_BASELINE["turnover"]
    assert _digest(res["rank_ic_series"]) == OFF_BASELINE["rank_ic_series"]
    assert _digest(res["long_short_returns"]) == \
        OFF_BASELINE["long_short_returns"]
    assert float(res["spread"]) == OFF_BASELINE["spread"]


def test_t040_9_golden_unchanged():
    path = os.path.join(_REPO_ROOT, "tests", "golden", "p022_baseline.json")
    with open(path, "rb") as f:
        assert hashlib.sha256(f.read()).hexdigest() == GOLDEN_P022_SHA


# =============================================================================
# T040-10：纯净导入（无循环）
# =============================================================================

def test_t040_10_pure_import_no_engine_dependency():
    report_path = os.path.join(_REPO_ROOT, "backtest", "report.py")
    with open(report_path, "r", encoding="utf-8") as f:
        src = f.read()
    assert "from .engine" not in src
    assert "import engine" not in src

    # 运行时插入路径（不进 PYTHONPATH）：P-042a 后仓根 types.py 已更名
    # domain_types.py，不再遮蔽标准库；cwd 取仓库父目录保留兼容。
    code = (
        "import sys; "
        f"sys.path.insert(0, {os.path.dirname(_REPO_ROOT)!r}); "
        f"sys.path.insert(0, {_REPO_ROOT!r}); "
        "import backtest.report; print('ok')"
    )
    env = dict(os.environ)
    env.pop("PYTHONPATH", None)
    proc = subprocess.run(
        [sys.executable, "-c", code],
        cwd=os.path.dirname(_REPO_ROOT), env=env,
        capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    assert "ok" in proc.stdout
