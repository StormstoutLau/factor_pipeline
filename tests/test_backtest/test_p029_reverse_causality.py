# -*- coding: utf-8 -*-
"""P-029 反向因果诊断测试（T029-1~16）。

T029-16 为静态守护（不加载脚本，可在脚本落地前先绿）；其余惰性 importlib 加载。
"""
import hashlib
import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "p029_reverse_causality.py"

QUARTER_ENDS_2020_2022 = [
    "2020-03-31", "2020-06-30", "2020-09-30", "2020-12-31",
    "2021-03-31", "2021-06-30", "2021-09-30", "2021-12-31",
    "2022-03-31", "2022-06-30", "2022-09-30",
]


def _load_module():
    assert SCRIPT.exists(), f"脚本不存在: {SCRIPT}"
    spec = importlib.util.spec_from_file_location(
        "p029_reverse_causality", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _idx(n, start="2020-01-01"):
    return pd.date_range(start, periods=n, freq="B")


def _ar1(rng, n, phi, burn=200):
    e = np.zeros(n + burn)
    for t in range(1, n + burn):
        e[t] = phi * e[t - 1] + rng.normal(0, 1)
    return e[burn:]


def _gen_independent(seed, n=400):
    rng = np.random.default_rng(seed)
    return rng.normal(0, 1, n), rng.normal(0, 1, n)


def _gen_f_lead_r(seed, n=400, phi_f=0.5, coef=0.5, noise=0.5):
    """f 为 AR(1)，r_t = coef * f_{t-2} + noise（因子领先两期）。"""
    rng = np.random.default_rng(seed)
    f = _ar1(rng, n, phi_f)
    r = np.zeros(n)
    r[2:] = coef * f[:-2] + rng.normal(0, noise, n - 2)
    r[:2] = rng.normal(0, 1, 2)
    return f, r


def _gen_r_lead_f(seed, n=400, phi_r=0.3, coef=0.5, noise=0.5):
    """r 为 AR(1)，f_t = coef * r_{t-1} + noise（收益领先一期）。"""
    rng = np.random.default_rng(seed)
    r = _ar1(rng, n, phi_r)
    f = np.zeros(n)
    f[1:] = coef * r[:-1] + rng.normal(0, noise, n - 1)
    f[0] = rng.normal()
    return f, r


def _gen_feedback(seed, n=400, a=0.4, b=0.4, noise=0.5):
    """双向反馈 + 自相关：f_t = a f_{t-1} + b r_{t-1} + u；r_t = a r_{t-1} + b f_{t-2} + v。"""
    rng = np.random.default_rng(seed)
    u = rng.normal(0, noise, n)
    v = rng.normal(0, noise, n)
    f = np.zeros(n)
    r = np.zeros(n)
    f[0], r[0] = rng.normal(), rng.normal()
    f[1] = a * f[0] + rng.normal(0, noise)
    r[1] = a * r[0] + rng.normal(0, noise)
    for t in range(2, n):
        f[t] = a * f[t - 1] + b * r[t - 1] + u[t]
        r[t] = a * r[t - 1] + b * f[t - 2] + v[t]
    return f, r


def _pit_panel(n_dates=120, n_stocks=4, seed=111, start="2021-01-04"):
    rng = np.random.default_rng(seed)
    idx = pd.date_range(start, periods=n_dates, freq="B")
    cols = ["S%03d" % i for i in range(n_stocks)]
    return pd.DataFrame(rng.normal(0, 1, (n_dates, n_stocks)),
                        index=idx, columns=cols)


def _step_panel(n_stocks=4, start="2020-01-01", end="2022-12-31"):
    idx = pd.date_range(start, end, freq="B")
    cols = ["S%03d" % i for i in range(n_stocks)]
    panel = pd.DataFrame(0.0, index=idx, columns=cols)
    for k, q in enumerate(QUARTER_ENDS_2020_2022):
        change = pd.Timestamp(q) + pd.Timedelta(days=30)
        panel.loc[panel.index >= change, :] = float(k + 1)
    return panel


def _row(profile, direction, lag):
    return next(r for r in profile["rows"]
                if r["direction"] == direction and r["lag"] == lag)


def test_t029_1_independent_pair_not_supported():
    mod = _load_module()
    f, r = _gen_independent(102)
    idx = _idx(400)
    profile = mod.lead_lag_profile(pd.Series(f, index=idx),
                                   pd.Series(r, index=idx), max_lag=10)
    assert profile["verdict"]["factor_to_return"] == "not_supported"
    assert profile["verdict"]["return_to_factor"] == "not_supported"
    for row in profile["rows"]:
        assert row["ci_low"] <= 0 <= row["ci_high"], row


def test_t029_2_factor_leads_return():
    mod = _load_module()
    f, r = _gen_f_lead_r(104)
    idx = _idx(400)
    profile = mod.lead_lag_profile(pd.Series(f, index=idx),
                                   pd.Series(r, index=idx), max_lag=10)
    assert profile["verdict"]["factor_to_return"] == "supported"
    assert profile["verdict"]["return_to_factor"] == "not_supported"
    rows = [row for row in profile["rows"]
            if row["direction"] == "factor_to_return"]
    strongest = max(rows, key=lambda row: abs(row["corr"]))
    assert strongest["lag"] == 2
    assert abs(strongest["corr"]) > 0.6


def test_t029_3_return_leads_factor():
    mod = _load_module()
    f, r = _gen_r_lead_f(104)
    idx = _idx(400)
    profile = mod.lead_lag_profile(pd.Series(f, index=idx),
                                   pd.Series(r, index=idx), max_lag=10)
    assert profile["verdict"]["return_to_factor"] == "supported"
    assert profile["verdict"]["factor_to_return"] == "not_supported"
    assert abs(_row(profile, "return_to_factor", 1)["corr"]) > 0.6


def test_t029_4_bidirectional_feedback_both_supported():
    mod = _load_module()
    f, r = _gen_feedback(104)
    idx = _idx(400)
    profile = mod.lead_lag_profile(pd.Series(f, index=idx),
                                   pd.Series(r, index=idx), max_lag=10)
    assert profile["verdict"]["factor_to_return"] == "supported"
    assert profile["verdict"]["return_to_factor"] == "supported"


def test_t029_5_hac_se_inflates_under_autocorrelation():
    import statsmodels.api as sm

    mod = _load_module()
    rng = np.random.default_rng(105)
    e = np.zeros(400)
    for t in range(1, 400):
        e[t] = 0.8 * e[t - 1] + rng.normal(0, 1)
    x = rng.normal(0, 1, 400)
    y = 0.3 * x + e
    idx = _idx(400)
    profile = mod.lead_lag_profile(pd.Series(x, index=idx),
                                   pd.Series(y, index=idx), max_lag=10)
    row = _row(profile, "factor_to_return", 1)
    xm = (x - x.mean()) / x.std(ddof=1)
    ym = (y - y.mean()) / y.std(ddof=1)
    iid = sm.OLS(ym, sm.add_constant(xm)).fit()
    iid_se = float(iid.bse[1])
    iid_width = float(iid.conf_int()[1][1] - iid.conf_int()[1][0])
    assert row["se"] > iid_se
    assert (row["ci_high"] - row["ci_low"]) > iid_width


def test_t029_6_block_bootstrap_deterministic():
    mod = _load_module()
    f, r = _gen_f_lead_r(104)
    idx = _idx(400)
    fs, rs = pd.Series(f, index=idx), pd.Series(r, index=idx)
    a = mod.lead_lag_profile(fs, rs, max_lag=2,
                             ci_method="block_bootstrap", seed=20261208)
    b = mod.lead_lag_profile(fs, rs, max_lag=2,
                             ci_method="block_bootstrap", seed=20261208)
    c = mod.lead_lag_profile(fs, rs, max_lag=2,
                             ci_method="block_bootstrap", seed=7)
    ra, rb, rc = (_row(prof, "factor_to_return", 2) for prof in (a, b, c))
    assert ra["ci_source"] == "block_bootstrap"
    assert ra["ci_low"] == rb["ci_low"] and ra["ci_high"] == rb["ci_high"]
    assert abs(ra["ci_low"] - rc["ci_low"]) < 0.1
    assert abs(ra["ci_high"] - rc["ci_high"]) < 0.1


def test_t029_7_short_sample_undetermined():
    mod = _load_module()
    rng = np.random.default_rng(107)
    f = rng.normal(0, 1, 15)
    r = rng.normal(0, 1, 15)
    idx = _idx(15)
    profile = mod.lead_lag_profile(pd.Series(f, index=idx),
                                   pd.Series(r, index=idx),
                                   max_lag=3, min_obs=30)
    assert all(row["n"] < 30 for row in profile["rows"])
    assert all(row["ci_low"] is None for row in profile["rows"])
    assert profile["verdict"]["factor_to_return"] == "undetermined"
    assert profile["verdict"]["return_to_factor"] == "undetermined"


def test_t029_8_direction_convention_lag2():
    mod = _load_module()
    rng = np.random.default_rng(108)
    n = 400
    f = rng.normal(0, 1, n)
    r = np.zeros(n)
    r[2:] = 0.6 * f[:-2] + rng.normal(0, 0.5, n - 2)
    r[:2] = rng.normal(0, 1, 2)
    idx = _idx(n)
    profile = mod.lead_lag_profile(pd.Series(f, index=idx),
                                   pd.Series(r, index=idx), max_lag=10)
    rows = {row["lag"]: row for row in profile["rows"]
            if row["direction"] == "factor_to_return"}
    assert max(rows, key=lambda k: abs(rows[k]["corr"])) == 2
    assert abs(rows[1]["corr"]) < 0.1
    assert rows[1]["ci_low"] <= 0 <= rows[1]["ci_high"]


def test_t029_9_pretrend_exposure_drifts_premium_not():
    mod = _load_module()
    exposure = pd.Series(np.linspace(1.0, 5.0, 300)
                         + np.random.default_rng(109).normal(0, 0.05, 300))
    premium = pd.Series(np.random.default_rng(110).normal(0, 1.0, 300))
    exp_stats = mod.rolling_trend_stats(exposure, window=60)
    prem_stats = mod.rolling_trend_stats(premium, window=60)
    assert exp_stats["n_windows"] == 241
    assert mod.classify_pretrend(exp_stats) == "drift_detected"
    assert mod.classify_pretrend(prem_stats) == "no_drift"


def test_t029_10_constant_series_no_drift():
    mod = _load_module()
    stats = mod.rolling_trend_stats(pd.Series([1.0] * 300), window=60)
    assert stats["n_windows"] == 0
    assert mod.classify_pretrend(stats) == "no_drift"
    short = mod.rolling_trend_stats(pd.Series([1.0, 2.0]), window=60)
    assert short["n_windows"] == 0
    assert mod.classify_pretrend(short) == "undetermined"


def test_t029_11_list_date_violation_not_supported():
    mod = _load_module()
    panel = _pit_panel()
    list_date = pd.Series({"S000": "2020-06-01", "S001": "2021-06-01",
                           "S002": "2020-06-01", "S003": "2020-06-01"})
    result = mod.pit_audit(panel, list_date=list_date, cache_dir=None)
    assert result["list_date"]["checked"] == 4
    assert result["list_date"]["violations"] == 1
    assert result["list_date"]["sample"]
    assert result["verdict"] == "not_supported"
    assert "list_date_violation" in result["blocking_reasons"]


def test_t029_12_missing_as_of_and_provenance_undetermined():
    mod = _load_module()
    panel = _pit_panel(seed=112)
    list_date = pd.Series({c: "2020-01-01" for c in panel.columns})
    mod._audit_api_as_of = lambda: {"factor_has_as_of": False,
                                    "price_has_as_of": True, "status": "ok"}
    mod._audit_provenance = lambda cache_dir, factor_name=None: {
        "factor_db_loaded_at_max": "unknown",
        "price_db_loaded_at_max": "unknown", "status": "ok"}
    result = mod.pit_audit(panel, list_date=list_date, cache_dir=None,
                           raw_panel=panel.copy())
    assert result["verdict"] == "undetermined"
    assert result["checks"]["list_date_ok"] is True
    assert result["checks"]["raw_input_covered"] is True
    assert "factor_as_of_missing" in result["blocking_reasons"]
    assert "provenance_unknown" in result["blocking_reasons"]


def test_t029_13_all_checks_pass_supported():
    mod = _load_module()
    panel = _step_panel()
    list_date = pd.Series({c: "2019-01-01" for c in panel.columns})
    mod._audit_api_as_of = lambda: {"factor_has_as_of": True,
                                    "price_has_as_of": True, "status": "ok"}
    mod._audit_provenance = lambda cache_dir, factor_name=None: {
        "factor_db_loaded_at_max": "2024-01-01",
        "price_db_loaded_at_max": "2024-01-01", "status": "ok"}
    result = mod.pit_audit(panel, list_date=list_date, cache_dir="cache",
                           raw_panel=panel.copy())
    assert result["checks"] == {
        "factor_as_of": True, "provenance_known": True,
        "list_date_ok": True, "raw_input_covered": True,
        "early_share_ok": True}
    assert result["verdict"] == "supported"
    assert result["blocking_reasons"] == []


def test_t029_14_quarter_step_change_lag():
    mod = _load_module()
    panel = _step_panel()
    list_date = pd.Series({c: "2019-01-01" for c in panel.columns})
    result = mod.pit_audit(panel, list_date=list_date, cache_dir=None)
    change = result["change_lag"]
    assert change["n_stocks"] == 4
    assert change["n_events"] == 44
    assert 29 <= change["median_days"] <= 32
    assert change["suspicious_sample"] == []


def test_t029_15_cli_e2e(tmp_path):
    mod = _load_module()
    rng = np.random.default_rng(115)
    idx = pd.date_range("2020-01-01", periods=120, freq="B")
    cols = ["S%03d" % i for i in range(12)]
    factor = pd.DataFrame(rng.normal(0, 1, (120, 12)), index=idx,
                          columns=cols)
    price = pd.DataFrame(
        100 + np.cumsum(rng.normal(0, 1, (120, 12)), axis=0),
        index=idx, columns=cols)
    list_date = pd.DataFrame({"list_date": pd.Timestamp("2019-06-01")},
                             index=cols)
    factor_path = tmp_path / "factor.parquet"
    price_path = tmp_path / "price.pkl"
    list_path = tmp_path / "list_date.pkl"
    factor.to_parquet(factor_path)
    price.to_pickle(price_path)
    list_date.to_pickle(list_path)
    digests = {p: hashlib.sha256(p.read_bytes()).hexdigest()
               for p in (factor_path, price_path, list_path)}
    out_json = tmp_path / "p029.json"
    out_md = tmp_path / "p029.md"
    code = mod.main([
        "--factor-path", str(factor_path),
        "--price-path", str(price_path),
        "--list-date-path", str(list_path),
        "--cache-dir", str(tmp_path / "no_cache"),
        "--freq", "daily", "--max-lag", "3", "--trend-window", "20",
        "--min-cross-section", "10", "--min-obs", "20",
        "--output-json", str(out_json), "--output-md", str(out_md),
    ])
    assert code == 0
    assert out_json.exists() and out_md.exists()
    text = out_json.read_text(encoding="utf-8")
    assert "NaN" not in text
    payload = json.loads(text)
    assert set(payload) == {"meta", "lead_lag", "pre_trend", "pit",
                            "verdicts"}
    assert "disclosure" in payload["meta"]
    assert len(payload["lead_lag"]["rows"]) == 6
    md = out_md.read_text(encoding="utf-8")
    assert md.count("| factor_to_return |") == 3
    assert md.count("| return_to_factor |") == 3
    for path, digest in digests.items():
        assert hashlib.sha256(path.read_bytes()).hexdigest() == digest


def test_t029_16_static_guard_no_production_reference():
    hits = []
    for dirname in ("backtest", "modules", "core", "adapters", "data"):
        directory = ROOT / dirname
        if not directory.is_dir():
            continue
        for path in directory.rglob("*.py"):
            if "p029_reverse_causality" in path.read_text(
                    encoding="utf-8", errors="ignore"):
                hits.append(str(path))
    for name in ("pipelines_v2.py", "config_v2.py", "reporting.py",
                 "__init__.py"):
        path = ROOT / name
        if path.exists() and "p029_reverse_causality" in path.read_text(
                encoding="utf-8", errors="ignore"):
            hits.append(str(path))
    for path in ROOT.glob("*.py"):
        if "p029_reverse_causality" in path.read_text(
                encoding="utf-8", errors="ignore"):
            hits.append(str(path))
    assert hits == []
