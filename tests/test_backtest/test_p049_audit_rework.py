# -*- coding: utf-8 -*-
"""P-049：P-030 审计遗留修复测试（T049-1~15）."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "p030_ipca_bayes_research.py"


def _load_module():
    spec = importlib.util.spec_from_file_location("p030_research_p049", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


mod = _load_module()


def _write_inputs(
    root: Path, *, n_months: int = 40, n_stocks: int = 320, seed: int = 11
) -> dict:
    """合成输入：月频价格/复权/成交额 + 6 个 FS-A 因子."""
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
    return {
        "factor_root": str(factor_root),
        "price_path": str(market / "stock_close.pkl"),
        "adj_path": str(market / "stock_adj.pkl"),
        "amount_path": str(market / "stock_amount.pkl"),
        "start": "2020-01-01",
        "end": "2024-12-31",
        "k_max": 1,
        "bootstrap_seed": 20261209,
        "output_json": str(root / "out.json"),
        "output_md": str(root / "out.md"),
    }


def _three_case_angles(n_periods: int = 60, n_stocks: int = 320, n_features: int = 6,
                       k_true: int = 2, seed: int = 11, noise: float = 0.01):
    """三情形 DGP：返回 (z, r) 供 IPCA/PCA 求角度."""
    rng = np.random.default_rng(seed)
    z = rng.normal(size=(n_periods, n_stocks, n_features))
    f = rng.normal(size=(n_periods, k_true))
    # ① 有信号：时变载荷（z 各期独立）
    gamma = rng.normal(size=(n_features, k_true)) * 0.5
    beta = np.einsum("tnp,pk->tnk", z, gamma)
    r_signal = np.einsum("tnk,tk->tn", beta, f) + rng.normal(
        scale=noise, size=(n_periods, n_stocks)
    )
    # ② 纯噪声：r 与 z 独立
    r_noise = rng.normal(size=(n_periods, n_stocks))
    # ③ 真退化：前 k_true 列 z 恒等于时间不变载荷 β，r = f β'
    beta_const = rng.normal(size=(n_stocks, k_true))
    z_deg = z.copy()
    z_deg[:, :, :k_true] = beta_const[None, :, :]
    r_deg = f @ beta_const.T + rng.normal(scale=noise, size=(n_periods, n_stocks))
    return (z, r_signal), (z, r_noise), (z_deg, r_deg)


# ----------------------------------------------------------------
# T049-1 / T049-2：退化判据
# ----------------------------------------------------------------

def test_t049_1_degeneracy_three_cases():
    (z_sig, r_sig), (z_noise, r_noise), (z_deg, r_deg) = _three_case_angles()
    for name, z, r, expected in (
        ("signal", z_sig, r_sig, False),
        ("noise", z_noise, r_noise, False),
        ("degenerate", z_deg, r_deg, True),
    ):
        for k in (1, 2) if name == "degenerate" else (1, 2, 3):
            ipca = mod.als_ipca(z, r, k, seed=11, n_restarts=2, max_iter=100)
            pca = mod.pca_baseline(r, k)
            assert pca["status"] == "ok"
            angles = mod.subspace_angles(ipca["f"], pca["f"]).tolist()
            flag, applicable = mod._degeneracy_flag(
                angles, pca["status"], pca["coverage"]
            )
            assert applicable is True, name
            assert flag is expected, (name, k, angles)
    # PCA 不可用 → 不适用
    assert mod._degeneracy_flag([30.0], "skipped", 1.0) == (None, False)
    assert mod._degeneracy_flag(None, "ok", 1.0) == (None, False)
    assert mod._degeneracy_flag([30.0], "ok", 0.5) == (None, False)


def test_t049_2_degeneracy_threshold_and_output_keys(tmp_path):
    assert mod._degeneracy_flag([14.0], "ok", 1.0) == (True, True)
    assert mod._degeneracy_flag([16.0], "ok", 1.0) == (False, True)
    config = _write_inputs(tmp_path)
    result, code = mod.run(config)
    assert code == 0
    item = result["ipca"]["FS-A:K1"]
    assert item["degeneracy_rule"] == "subspace_angle_lt_15deg"
    assert isinstance(item["degeneracy_applicable"], bool)


# ----------------------------------------------------------------
# T049-3 / T049-4：收益极值 / thin 语义
# ----------------------------------------------------------------

def test_t049_3_extreme_return_filter_and_count(tmp_path):
    config = _write_inputs(tmp_path)
    close = pd.read_pickle(config["price_path"])
    close.iloc[10, 0] = close.iloc[9, 0] * 6.0    # 月度收益 +500%
    close.iloc[20, 1] = close.iloc[19, 1] * 4.0   # 月度收益 +300%
    close.to_pickle(config["price_path"])
    result, code = mod.run(config)
    assert code == 0
    summary = result["meta"]["extreme_returns"]["FS-A"]
    assert summary["total"] == 2
    assert len(summary["by_month"]) == 2
    assert sum(summary["by_month"].values()) == 2
    ev_masked = result["ipca"]["FS-A:K1"]["explained_variance"]

    mod.MAX_ABS_RETURN = 10.0
    try:
        result2, code2 = mod.run(config)
    finally:
        mod.MAX_ABS_RETURN = 1.0
    assert code2 == 0
    ev_unmasked = result2["ipca"]["FS-A:K1"]["explained_variance"]
    assert abs(ev_masked - ev_unmasked) > 1e-6


def test_t049_4_thin_month_exit3_semantics(tmp_path):
    root299 = tmp_path / "thin299"
    root299.mkdir()
    _, code299 = mod.run(_write_inputs(root299, n_months=40, n_stocks=299))
    assert code299 == 3
    root300 = tmp_path / "ok300"
    root300.mkdir()
    result, code300 = mod.run(_write_inputs(root300, n_months=40, n_stocks=300))
    assert code300 == 0
    assert "n_stocks" in result["disclosure"]["data_window"]


# ----------------------------------------------------------------
# T049-5 ~ T049-8：类型 / 序列化 / 收敛
# ----------------------------------------------------------------

def test_t049_5_winsor_rank_z_returns_series():
    rng = np.random.default_rng(3)
    series = pd.Series(rng.normal(size=100), index=[f"S{i:03d}" for i in range(100)])
    out = mod.winsor_rank_z(series)
    assert isinstance(out, pd.Series)
    assert out.index.equals(series.index)
    degenerate = mod.winsor_rank_z(pd.Series([1.0, 2.0], index=["a", "b"]))
    assert isinstance(degenerate, pd.Series)
    constant = mod.winsor_rank_z(pd.Series([2.0] * 10, index=[f"S{i}" for i in range(10)]))
    assert isinstance(constant, pd.Series)


def test_t049_6_collinearity_insufficient_keeps_features():
    names = ["a", "b", "c", "d"]
    x_small = np.zeros((2, 3, 4))
    result = mod.check_collinearity(x_small, names)
    assert result["status"] == "insufficient"
    assert result["kept_features"] == names
    rng = np.random.default_rng(8)
    x_ok = rng.normal(size=(40, 310, 4))
    ok = mod.check_collinearity(x_ok, names)
    assert ok["status"] == "ok"
    assert set(result.keys()) == set(ok.keys())


def test_t049_7_jsonable_np_bool():
    payload = json.dumps(mod._jsonable({"f": np.bool_(True)}))
    assert json.loads(payload) == {"f": True}


def test_t049_8_als_converged_flag(tmp_path):
    rng = np.random.default_rng(23)
    n_periods, n_stocks, n_features = 40, 320, 4
    z = rng.normal(size=(n_periods, n_stocks, n_features))
    f = rng.normal(size=(n_periods, 1))
    r = z[:, :, 0] * f[:, 0][:, None]
    converged = mod.als_ipca(
        z, r, 1, seed=23, n_restarts=1, max_iter=200, tol=1e-8
    )
    assert converged["converged"] is True
    short = mod.als_ipca(z, r, 1, seed=23, n_restarts=1, max_iter=1)
    assert short["converged"] is False
    config = _write_inputs(tmp_path)
    result, code = mod.run(config)
    assert code == 0
    assert isinstance(result["ipca"]["FS-A:K1"]["converged"], bool)

    # S10-1（Step 10 ADD）：双 restart 变体——restart 0 收敛、restart 1 不收敛且 EV 更高。
    # 钉住「converged 每个 restart 轮次开始时重置」：若初始化被移出循环，前轮 True
    # 会残留到未收敛的 best candidate（S6-F2 缺陷形态），本例必红。
    real_ev = mod.explained_variance
    calls = {"n": 0}

    def fake_ev(x, r_, f_, gamma_):
        calls["n"] += 1
        if calls["n"] <= 4:
            # restart 0：第 4 次调用 Δ=0 < tol → converged=True, break
            return [0.5, 0.7, 0.9, 0.9][calls["n"] - 1]
        # restart 1：EV 逐次 +0.01，永不收敛，且终值 > restart 0 → best 取 restart 1
        return 0.95 + 0.01 * (calls["n"] - 5)

    mod.explained_variance = fake_ev
    try:
        mixed = mod.als_ipca(z, r, 1, seed=23, n_restarts=2, max_iter=10, tol=1e-6)
    finally:
        mod.explained_variance = real_ev
    assert mixed["restart"] == 1
    assert mixed["converged"] is False


# ----------------------------------------------------------------
# T049-9 ~ T049-11：输入校验 / 性能 / 失败不覆盖
# ----------------------------------------------------------------

def test_t049_9_market_column_mismatch_exit2(tmp_path):
    full = _write_inputs(tmp_path / "full")
    close = pd.read_pickle(full["price_path"])
    bad_adj = pd.DataFrame(
        1.0, index=close.index, columns=[f"X{i:04d}" for i in range(close.shape[1])]
    )
    bad_adj.to_pickle(full["adj_path"])
    result, code = mod.run(full)
    assert code == 2
    assert result["status"] == "input_invalid"

    partial = _write_inputs(tmp_path / "partial")
    close2 = pd.read_pickle(partial["price_path"])
    ok_adj = pd.DataFrame(1.0, index=close2.index, columns=close2.columns)
    renamed = list(close2.columns)
    renamed[0] = "EXTRA"
    ok_adj.columns = renamed
    ok_adj.to_pickle(partial["adj_path"])
    with pytest.warns(UserWarning, match="缺少"):
        partial_result, partial_code = mod.run(partial)
    assert partial_code == 0
    assert partial_result["ipca"]


def test_t049_10_real_dimension_smoke():
    rng = np.random.default_rng(31)
    n_periods, n_stocks, n_features, k_true = 70, 4000, 10, 3
    z = rng.normal(size=(n_periods, n_stocks, n_features))
    gamma = rng.normal(scale=0.3, size=(n_features, k_true))
    f = rng.normal(size=(n_periods, k_true))
    r = np.einsum("tnk,tk->tn", np.einsum("tnp,pk->tnk", z, gamma), f)
    r += rng.normal(scale=0.01, size=(n_periods, n_stocks))
    started = time.perf_counter()
    for k in (1, 2, 3):
        mod.als_ipca(z, r, k, seed=31, n_restarts=1, max_iter=5)
    assert time.perf_counter() - started < 30.0


def test_t049_11_failure_does_not_overwrite(tmp_path):
    good = _write_inputs(tmp_path / "good")
    out_json = tmp_path / "out.json"
    out_md = tmp_path / "out.md"
    argv = [
        "--factor-root", good["factor_root"],
        "--price-path", good["price_path"],
        "--adj-path", good["adj_path"],
        "--amount-path", good["amount_path"],
        "--start", good["start"], "--end", good["end"],
        "--k-max", "1",
        "--output-json", str(out_json), "--output-md", str(out_md),
    ]
    assert mod.main(argv) == 0
    before = hashlib.sha256(out_json.read_bytes()).hexdigest()

    bad = _write_inputs(tmp_path / "bad")
    close = pd.read_pickle(bad["price_path"])
    bad_adj = pd.DataFrame(
        1.0, index=close.index, columns=[f"X{i:04d}" for i in range(close.shape[1])]
    )
    bad_adj.to_pickle(bad["adj_path"])
    bad_argv = [
        "--factor-root", bad["factor_root"],
        "--price-path", bad["price_path"],
        "--adj-path", bad["adj_path"],
        "--amount-path", bad["amount_path"],
        "--start", bad["start"], "--end", bad["end"],
        "--k-max", "1",
        "--output-json", str(out_json), "--output-md", str(out_md),
    ]
    assert mod.main(bad_argv) == 2
    assert hashlib.sha256(out_json.read_bytes()).hexdigest() == before


# ----------------------------------------------------------------
# T049-12 ~ T049-15：Markdown / 语义键 / k_max / 四舍五入
# ----------------------------------------------------------------

def test_t049_12_markdown_nonfinite_fmt():
    result = {
        "meta": {"generated_at": "2026-12-09T00:00:00", "start": "2020-01-01",
                 "end": "2024-12-31"},
        "ipca": {}, "pca": {},
        "bayes": {
            "tau_grid": [0.1],
            "tau_0.1": {
                "l2_distance_to_ols": float("nan"),
                "l2_ratio_to_ols": float("inf"),
                "sign_stability": float("nan"),
            },
        },
        "disclosure": {"text": "研究级", "construction_id": "FS-A",
                       "pit_status": "not_supported"},
        "warnings": [],
    }
    text = mod.render_markdown(result)
    assert "-" in text
    assert "nan" not in text.lower()
    assert "inf" not in text.lower()


def test_t049_13_nan_ratio_semantics(tmp_path):
    result, code = mod.run(_write_inputs(tmp_path))
    assert code == 0
    windows = result["available_windows"]["current_ratio"]
    assert windows["nan_ratio_semantics"]["overall"] == "daily_cell_share"
    assert windows["nan_ratio_semantics"]["monthly"] == "daily_mean_by_month"
    assert "monthly_nan_ratio" in windows


def test_t049_14_k_max_validation(tmp_path):
    config = _write_inputs(tmp_path)
    for k_max in (0, -2):
        result, code = mod.run({**config, "k_max": k_max})
        assert code == 2
        assert result["status"] == "invalid_k_max"


def test_t049_15_n_stocks_rounding(tmp_path):
    """41 月价格 → 40 个有效收益月：3 月×312 + 37 月×300 → 300.9 → 301."""
    root = tmp_path / "presence"
    root.mkdir()
    rng = np.random.default_rng(17)
    n_months, n_stocks = 41, 312
    dates = pd.date_range("2019-12-31", periods=n_months, freq=pd.offsets.MonthEnd())
    codes = [f"S{i:04d}" for i in range(n_stocks)]
    factor_root = root / "factors"
    (factor_root / "construction_factors").mkdir(parents=True)
    (factor_root / "price_volume_factors").mkdir(parents=True)
    for name in mod.FS_A:
        frame = pd.DataFrame(
            rng.normal(size=(n_months, n_stocks)), index=dates, columns=codes
        )
        sub = "price_volume_factors" if name.startswith("UTR_") else "construction_factors"
        frame.to_pickle(factor_root / sub / f"{name}.pkl")
    present = np.zeros((n_months, n_stocks), dtype=bool)
    present[:4, :] = True
    present[4:, :300] = True
    walk = 10.0 + np.cumsum(rng.normal(scale=0.01, size=(n_months, n_stocks)), axis=0)
    close = pd.DataFrame(walk, index=dates, columns=codes).where(present)
    market = root / "market"
    market.mkdir(parents=True)
    close.to_pickle(market / "stock_close.pkl")
    pd.DataFrame(1.0, index=dates, columns=codes).to_pickle(market / "stock_adj.pkl")
    pd.DataFrame(1e6, index=dates, columns=codes).to_pickle(market / "stock_amount.pkl")
    config = {
        "factor_root": str(factor_root),
        "price_path": str(market / "stock_close.pkl"),
        "adj_path": str(market / "stock_adj.pkl"),
        "amount_path": str(market / "stock_amount.pkl"),
        "start": "2019-01-01",
        "end": "2025-12-31",
        "k_max": 1,
        "bootstrap_seed": 17,
    }
    result, code = mod.run(config)
    assert code == 0
    assert result["disclosure"]["data_window"]["n_stocks"] == 301
