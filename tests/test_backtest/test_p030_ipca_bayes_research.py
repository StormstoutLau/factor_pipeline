# -*- coding: utf-8 -*-
"""P-030 Stage B 测试（T030-1~13）."""
from __future__ import annotations

import importlib.util
import inspect
import json
import re
import time
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "p030_ipca_bayes_research.py"


def _load_module():
    spec = importlib.util.spec_from_file_location("p030_research", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


mod = _load_module()


def _synthetic_ipca(
    n_periods: int = 60,
    n_stocks: int = 300,
    n_features: int = 4,
    k: int = 2,
    *,
    seed: int = 7,
    noise: float = 0.01,
):
    rng = np.random.default_rng(seed)
    z = rng.normal(size=(n_periods, n_stocks, n_features))
    gamma = rng.normal(size=(n_features, k)) * 0.5
    f = rng.normal(size=(n_periods, k))
    beta = z @ gamma
    r = np.einsum("tnk,tk->tn", beta, f) + rng.normal(
        scale=noise, size=(n_periods, n_stocks)
    )
    return z, r, f, gamma


def _write_synthetic_inputs(
    root: Path, *, n_months: int = 40, n_stocks: int = 320, seed: int = 11
) -> dict:
    rng = np.random.default_rng(seed)
    dates = pd.date_range("2020-01-31", periods=n_months, freq=pd.offsets.MonthEnd())
    codes = [f"S{i:04d}" for i in range(n_stocks)]
    factor_root = root / "factors"
    (factor_root / "construction_factors").mkdir(parents=True)
    (factor_root / "price_volume_factors").mkdir(parents=True)
    for name in mod.FS_A:
        values = rng.normal(size=(n_months, n_stocks))
        frame = pd.DataFrame(values, index=dates, columns=codes)
        sub = "price_volume_factors" if name.startswith("UTR_") else "construction_factors"
        frame.to_pickle(factor_root / sub / f"{name}.pkl")
    market = root / "market"
    market.mkdir(parents=True)
    close = pd.DataFrame(
        10.0 + np.cumsum(rng.normal(scale=0.01, size=(n_months, n_stocks)), axis=0),
        index=dates, columns=codes,
    )
    adj = pd.DataFrame(1.0, index=dates, columns=codes)
    amount = pd.DataFrame(1e6, index=dates, columns=codes)
    close.to_pickle(market / "stock_close.pkl")
    adj.to_pickle(market / "stock_adj.pkl")
    amount.to_pickle(market / "stock_amount.pkl")
    list_date = pd.DataFrame(
        {"list_date": pd.Timestamp("2019-01-01")}, index=codes
    )
    list_date.to_pickle(market / "list_date_df.pkl")
    return {
        "factor_root": str(factor_root),
        "price_path": str(market / "stock_close.pkl"),
        "adj_path": str(market / "stock_adj.pkl"),
        "amount_path": str(market / "stock_amount.pkl"),
        "list_date_path": str(market / "list_date_df.pkl"),
        "start": "2020-01-01",
        "end": "2024-12-31",
        "k_max": 1,
        "bootstrap_seed": 20261209,
        "output_json": str(root / "out.json"),
        "output_md": str(root / "out.md"),
    }


# ----------------------------------------------------------------
# T030-1 ~ T030-3：IPCA / K 扫描 / PCA
# ----------------------------------------------------------------

def test_t030_1_als_recovers_synthetic_subspace():
    z, r, f_true, gamma_true = _synthetic_ipca()
    result = mod.als_ipca(z, r, 2, seed=7, n_restarts=3, max_iter=100)
    angles = mod.subspace_angles(result["f"], f_true)
    assert float(np.max(angles)) <= 5.0
    assert result["explained_variance"] >= 0.9
    # Γ（特征载荷）子空间也应恢复（旋转不变口径）
    gamma_angles = mod.subspace_angles(result["gamma"], gamma_true)
    assert float(np.max(gamma_angles)) <= 5.0
    # D2 载荷稳定性：前后半样本 Γ 子空间主角度 + Procrustes 相关
    stability = mod.half_sample_stability(z, r, 2, seed=7)
    assert stability["status"] == "ok"
    assert stability["max_subspace_angle"] <= 15.0
    assert len(stability["procrustes_corr"]) == 2
    assert min(abs(c) for c in stability["procrustes_corr"]) > 0.8


def test_t030_1b_normalize_preserves_predictions():
    rng = np.random.default_rng(9)
    f = rng.normal(size=(30, 2))
    gamma = rng.normal(size=(4, 2))
    f2, gamma2 = mod._normalize(f, gamma)
    assert np.allclose(f @ gamma.T, f2 @ gamma2.T)
    assert np.allclose(np.linalg.norm(gamma2, axis=0), 1.0)
    assert np.allclose(f2.T @ f2, np.diag(np.diag(f2.T @ f2)), atol=1e-10)


def test_t030_2_k_sweep_and_k_gt_p_guard():
    z, r, _, _ = _synthetic_ipca(
        n_periods=40, n_stocks=310, n_features=6, k=3, seed=13
    )
    for k in (1, 2, 3):
        result = mod.als_ipca(z, r, k, seed=13, n_restarts=1, max_iter=60)
        assert result["k"] == k
        assert np.isfinite(result["explained_variance"])
    assert inspect.signature(mod.als_ipca).parameters["max_iter"].default == 200
    with pytest.raises(ValueError, match="K 必须在"):
        mod.als_ipca(z, r, 7, seed=13)


def test_t030_3_pca_baseline_fields():
    _, r, _, _ = _synthetic_ipca(seed=3)
    pca = mod.pca_baseline(r, 2)
    assert pca["status"] == "ok"
    assert pca["n_complete"] == r.shape[1]
    assert pca["coverage"] == 1.0
    assert pca["comparability"] == "complete_case_subset"
    # IPCA 面板载荷逐月变化，原始面板不是低秩矩阵；无条件 PCA 解释方差只要求
    # 落在 (0, 1] 且分因子贡献可加、降序（退化检测交给报告层比较）。
    assert 0.0 < pca["explained_variance"] <= 1.0
    assert len(pca["explained_variance_by_factor"]) == 2
    assert pca["explained_variance_by_factor"][0] >= pca["explained_variance_by_factor"][1]
    assert np.isclose(
        sum(pca["explained_variance_by_factor"]), pca["explained_variance"]
    )


# ----------------------------------------------------------------
# T030-4 ~ T030-5：月频对齐 / 上市前掩码
# ----------------------------------------------------------------

def test_t030_4_monthly_alignment_uses_next_month_return():
    dates = pd.bdate_range("2020-01-01", "2020-06-30")
    n = len(dates)
    price = pd.DataFrame(
        {"A": np.arange(n, dtype=float) + 100.0,
         "B": np.arange(n, dtype=float) + 200.0},
        index=dates,
    )
    price_m = mod.month_end_last(price)
    ret_m = mod.monthly_returns(price_m)
    p1, p2 = pd.Period("2020-01", "M"), pd.Period("2020-02", "M")
    expected = price_m.loc[p2, "A"] / price_m.loc[p1, "A"] - 1.0
    assert np.isclose(ret_m.loc[p1, "A"], expected)
    assert ret_m.loc[p1, "A"] != 0.0
    assert pd.isna(ret_m.iloc[-1]["A"])
    # 月末最后值：逐列取最后非空（停牌 NaN 不覆盖月内有效值）
    frame = pd.DataFrame(
        {"A": [1.0, np.nan], "B": [2.0, 3.0]},
        index=pd.to_datetime(["2020-01-30", "2020-01-31"]),
    )
    month = mod.month_end_last(frame)
    assert month.loc[pd.Period("2020-01", "M"), "A"] == 1.0
    assert month.loc[pd.Period("2020-01", "M"), "B"] == 3.0


def test_t030_5_mask_pre_listing_counts_and_source_untouched():
    dates = pd.bdate_range("2020-01-01", "2020-03-31")
    frame = pd.DataFrame({"A": 1.0, "B": 2.0}, index=dates)
    list_date = pd.Series(
        {"A": pd.Timestamp("2020-02-15"), "B": pd.Timestamp("2020-01-01")}
    )
    masked, counts = mod.mask_pre_listing({"f": frame}, list_date)
    before = masked["f"].loc[masked["f"].index < pd.Timestamp("2020-02-15"), "A"]
    after = masked["f"].loc[masked["f"].index >= pd.Timestamp("2020-02-15"), "A"]
    assert before.isna().all()
    assert after.notna().all()
    assert frame["A"].notna().all()  # 源数据只读
    assert counts["f"]["before"] > counts["f"]["after"]
    assert counts["f"]["masked_cells"] > 0


# ----------------------------------------------------------------
# T030-6 ~ T030-8：贝叶斯 / 披露 / 零耦合
# ----------------------------------------------------------------

def test_t030_6_bayes_prior_sensitivity_l2_monotonic():
    rng = np.random.default_rng(21)
    n_periods, n_stocks, n_features = 40, 310, 6
    x = rng.normal(size=(n_periods, n_stocks, n_features))
    beta = rng.normal(size=n_features) * 0.5
    r = x @ beta + rng.normal(scale=0.1, size=(n_periods, n_stocks))
    result = mod.bayes_prior_sensitivity(x, r)
    assert result["status"] == "ok"
    l2 = [
        result[f"tau_{tau:g}"]["l2_distance_to_ols"]
        for tau in mod.TAU_GRID
    ]
    assert all(l2[i] >= l2[i + 1] - 1e-9 for i in range(len(l2) - 1))
    assert l2[0] > l2[-1]
    assert len(result["ols_mean"]) == n_features
    # τ=10 应接近 OLS（先验收缩可忽略）；比值字段存在
    ols_norm = np.linalg.norm(result["ols_mean"])
    assert l2[-1] <= 0.05 * ols_norm
    assert "l2_ratio_to_ols" in result["tau_10"]


def test_t030_7_disclosure_keys_and_text():
    disclosure = mod.build_disclosure(
        "FS-A:converted_6:winsor_rank_z", 70, 300,
        "2020-01-02", "2026-01-15", False, None,
    )
    for key in (
        "causal_claim", "pit_status", "industry_control", "style_control",
        "construction_id", "premium_stage", "evidence_level",
        "pricing_claim", "data_window", "text",
    ):
        assert key in disclosure
    assert disclosure["pit_status"] == "not_supported"
    assert "不替代 P-028" in disclosure["text"]
    assert "不宣称定价改进" in disclosure["text"]
    assert "研究级" in disclosure["text"]
    masked = mod.build_disclosure(
        "FS-A:converted_6:winsor_rank_z", 70, 300,
        "2020-01-02", "2026-01-15", True, {"f": {"masked_cells": 3}},
    )
    assert masked["pit_status"] == "masked_pre_listing"


def test_t030_8_no_production_coupling():
    text = SCRIPT.read_text(encoding="utf-8")
    for token in (
        "import factor_pipeline", "from factor_pipeline",
        "residual_threat_tau", "tau_stage", "effective_weights",
        "estimate_with_errors",
    ):
        assert token not in text
    assert "def fit" not in text
    assert "def transform" not in text


# ----------------------------------------------------------------
# T030-9 ~ T030-12：CLI / 性能 / 守卫 / 共线
# ----------------------------------------------------------------

def test_t030_9_run_json_keys_and_exit_codes(tmp_path):
    config = _write_synthetic_inputs(tmp_path, n_months=40)
    result, code = mod.run(config)
    assert code == 0
    assert set(result.keys()) == {
        "meta", "ipca", "pca", "bayes", "disclosure",
        "warnings", "available_windows",
    }
    assert "FS-A:K1" in result["ipca"]
    item = result["ipca"]["FS-A:K1"]
    assert item["stability"]["status"] in {"ok", "skipped"}
    assert item["angles_vs_pca"] is not None
    assert "ipca_degenerates_to_pca" in item
    assert result["pca"]["FS-A:K1"]["coverage"] is not None
    assert "FS-A" in result["meta"]["dropped_months"]
    assert result["meta"]["collinearity"]["FS-A"]["correlation"] is not None
    assert "monthly_nan_ratio" in result["available_windows"]["current_ratio"]
    assert result["disclosure"]["text"]
    payload = mod._jsonable(result)
    json.dumps(payload, ensure_ascii=False)

    missing, code_missing = mod.run({**config, "factor_root": str(tmp_path / "nope")})
    assert code_missing == 2
    assert missing["status"] == "input_missing"

    # 目录存在但因子文件缺失 → 同样按输入缺失 exit 2
    absent, code_absent = mod.run({**config, "factor_root": str(tmp_path)})
    assert code_absent == 2
    assert absent["status"] == "input_missing"

    short_root = tmp_path / "short"
    short_root.mkdir()
    short = _write_synthetic_inputs(short_root, n_months=20)
    _, code_short = mod.run(short)
    assert code_short == 3

    # 单月股票 <300 → 全部 thin_month → 月数 0 → exit 3
    thin_root = tmp_path / "thin"
    thin_root.mkdir()
    thin = _write_synthetic_inputs(thin_root, n_months=40, n_stocks=100)
    _, code_thin = mod.run(thin)
    assert code_thin == 3

    # INV-10：同 seed 两次运行除时间戳外逐位一致
    repeat, code_repeat = mod.run(config)
    assert code_repeat == 0
    left, right = mod._jsonable(result), mod._jsonable(repeat)
    left["meta"].pop("generated_at")
    right["meta"].pop("generated_at")
    assert left == right


def test_t030_9b_main_returns_4_on_computation_failure(tmp_path):
    config = _write_synthetic_inputs(tmp_path, n_months=40)
    bad_price = tmp_path / "bad_price.pkl"
    bad_price.write_text("not a pickle", encoding="utf-8")
    code = mod.main([
        "--factor-root", config["factor_root"],
        "--price-path", str(bad_price),
        "--adj-path", config["adj_path"],
        "--amount-path", config["amount_path"],
        "--list-date-path", config["list_date_path"],
        "--start", config["start"], "--end", config["end"],
        "--k-max", "1",
        "--output-json", str(tmp_path / "out.json"),
        "--output-md", str(tmp_path / "out.md"),
    ])
    assert code == 4


def test_t030_10_performance_budget():
    z, r, _, _ = _synthetic_ipca(
        n_periods=72, n_stocks=600, n_features=6, k=3, seed=31
    )
    started = time.perf_counter()
    for k in (1, 2, 3):
        mod.als_ipca(z, r, k, seed=31, n_restarts=1, max_iter=60)
    elapsed = time.perf_counter() - started
    assert elapsed < 120.0


def test_t030_11_low_coverage_month_is_dropped():
    dates = pd.period_range("2020-01", periods=4, freq="M")
    stocks = pd.Index([f"S{i:03d}" for i in range(310)])
    good = pd.DataFrame(1.0, index=dates, columns=stocks)
    bad = good.copy()
    bad.iloc[0, :] = np.nan  # 首月覆盖 0%
    ret = pd.DataFrame(0.0, index=dates, columns=stocks)
    records, warnings, dropped, extreme = mod.prepare_panel(
        {"ok": good, "bad": bad}, ret, ["ok", "bad"]
    )
    assert len(records) == 3
    assert any("low_feature_coverage" in w for w in warnings)
    assert any(item["reason"] == "low_coverage" for item in dropped)


def test_t030_12_collinearity_drop_and_no_crash():
    rng = np.random.default_rng(5)
    x = rng.normal(size=(40, 310, 3))
    x[:, :, 1] = x[:, :, 0]  # 完全共线
    x[:, :, 2] = 1.0          # 零方差
    result = mod.check_collinearity(x, ["a", "b", "c"])
    assert result["status"] == "ok"
    assert result["kept_features"] in (["a"], ["b"])
    assert "c" in result["dropped"]
    assert result["dropped"]
    assert len(result["keep"]) < 3


def test_t030_13_dml_guard():
    text = SCRIPT.read_text(encoding="utf-8").lower()
    assert not re.search(r"\bdef\s+dml\b|\bimport\s+dml\b|double_ml|treatment", text)
