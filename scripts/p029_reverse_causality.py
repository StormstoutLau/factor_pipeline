# -*- coding: utf-8 -*-
"""P-029 反向因果诊断（lead-lag / pre-trend / PIT 审计）——独立只读脚本。

诊断非因果：`supported` 仅指统计领先关系，不构成结构识别。
不接 fit/transform、不新增 pipeline 开关、零新增运行时依赖（numpy/pandas/statsmodels）。

用法:
    python scripts/p029_reverse_causality.py \
        --factor-path E:\\Ashare_data\\_converted\\construction_factors\\LT_debt_ratio.parquet \
        --price-path E:\\Ashare_data\\market_data\\stock_close.pkl \
        --list-date-path E:\\Ashare_data\\market_data\\list_date_df.pkl \
        --raw-factor-path E:\\Ashare_data\\raw_fundamentals\\balance_sheet\\assets\\accounts_receiv.pkl \
        --freq daily --max-lag 10 \
        --output-json out/p029_reverse_causality.json \
        --output-md out/p029_reverse_causality.md

退出码: 0 完成 / 2 输入或数据错误 / 3 参数校验错误 / 4 未预期异常
"""
from __future__ import annotations

import argparse
import importlib
import inspect
import json
import math
import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm

__all__ = [
    "load_factor_panel", "load_price_panel", "compute_market_return",
    "compute_long_short_returns", "lead_lag_profile", "rolling_trend_stats",
    "pre_trend_profile", "pit_audit", "classify_lead_lag", "classify_pretrend",
    "classify_pit", "run", "render_markdown", "main",
]

DEFAULT_MAX_LAG = 10
DEFAULT_SEED = 20261208
DEFAULT_TREND_WINDOW = 60
DEFAULT_MIN_CROSS_SECTION = 100
DEFAULT_MIN_OBS = 30
MIN_BOOT = 50
PIT_CHECK_KEYS = ("factor_as_of", "provenance_known", "list_date_ok",
                  "raw_input_covered", "early_share_ok")
DISCLAIMER = "诊断非因果；不构成结构识别"
DEFAULT_FACTOR = r"E:\Ashare_data\_converted\construction_factors\LT_debt_ratio.parquet"
DEFAULT_PRICE = r"E:\Ashare_data\market_data\stock_close.pkl"
DEFAULT_LIST_DATE = r"E:\Ashare_data\market_data\list_date_df.pkl"
DEFAULT_CACHE_DIR = "cache"
FREQ_DEFAULTS = {
    "daily": {"max_lag": 10, "trend_window": 60, "anchor": "quarter"},
    "monthly": {"max_lag": 3, "trend_window": 24, "anchor": "month"},
}


class _StringDtypeShim:
    """接收旧版 pickle 的 3 参数 StringDtype 构造，交给本机 pandas。"""

    def __new__(cls, *args, **kwargs):
        storage = next(
            (a for a in args if isinstance(a, str) and a in ("python", "pyarrow")),
            None,
        )
        return pd.StringDtype(storage=storage)


class _CompatUnpickler(pickle.Unpickler):
    def find_class(self, module, name):
        if name == "StringDtype":
            return _StringDtypeShim
        return super().find_class(module, name)


def _load_pickle_compat(path):
    with open(path, "rb") as fh:
        return _CompatUnpickler(fh).load()


def _as_panel(frame, *, name):
    if not isinstance(frame, pd.DataFrame):
        raise ValueError(f"{name} 不是 DataFrame（得到 {type(frame).__name__}）")
    out = frame.copy()
    out.index = pd.to_datetime(out.index)
    out.columns = [str(c) for c in out.columns]
    return out.sort_index()


def load_factor_panel(path, *, freq):
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"因子文件不存在: {p}")
    if freq not in FREQ_DEFAULTS:
        raise ValueError(f"freq 必须是 daily/monthly，收到 {freq!r}")
    if p.suffix.lower() == ".parquet":
        raw = pd.read_parquet(p)
    else:
        raw = _load_pickle_compat(p)
    panel = _as_panel(raw, name=str(p))
    panel.attrs["factor_name"] = p.stem
    panel.attrs["freq"] = freq
    gaps = pd.Series(panel.index).diff().dt.days.dropna()
    if len(gaps) > 0:
        median_gap = float(gaps.median())
        limit = 7 if freq == "daily" else 45
        if median_gap > limit:
            raise ValueError(
                f"索引中位间隔 {median_gap:.1f}d 与 freq={freq} 不符（上限 {limit}d）"
            )
    return panel


def load_price_panel(path):
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"价格文件不存在: {p}")
    if p.suffix.lower() == ".parquet":
        raw = pd.read_parquet(p)
    else:
        raw = _load_pickle_compat(p)
    return _as_panel(raw, name=str(p))


def compute_market_return(price, *, min_cross_section=DEFAULT_MIN_CROSS_SECTION):
    returns = price.pct_change(fill_method=None)
    counts = returns.notna().sum(axis=1)
    out = returns.mean(axis=1, skipna=True)
    out[counts < min_cross_section] = np.nan
    out.name = "market_return"
    return out


def compute_long_short_returns(
    factor, price, *, top_frac=0.2,
    min_cross_section=DEFAULT_MIN_CROSS_SECTION,
):
    """逐日多空：t 日因子排序、t+1 日收益；等价生产口径（自实现，不 import）。"""
    dates = factor.index.intersection(price.index).sort_values()
    stocks = factor.columns.intersection(price.columns)
    f = factor.reindex(index=dates, columns=stocks).to_numpy(dtype=float)
    prices = price.reindex(index=dates, columns=stocks)
    returns = prices.pct_change(fill_method=None).to_numpy(dtype=float)
    out = np.full(len(dates), np.nan)
    for t in range(len(dates) - 1):
        fv = f[t]
        rv = returns[t + 1]
        valid = np.isfinite(fv) & np.isfinite(rv)
        n_valid = int(valid.sum())
        if n_valid < min_cross_section:
            continue
        n_select = max(1, int(n_valid * top_frac))
        if n_select < 1 or n_valid < n_select * 2:
            continue
        f_valid = fv[valid]
        r_valid = rv[valid]
        order = np.argsort(f_valid)
        short_ret = float(np.mean(r_valid[order[:n_select]]))
        long_ret = float(np.mean(r_valid[order[-n_select:]]))
        out[t] = long_ret - short_ret
    return pd.Series(out, index=dates, name="ls_return")


def _default_hac_lags(n, max_lag):
    return int(min(max_lag, max(1, math.floor(4 * (n / 100) ** (2 / 9)))))


def _empty_row(direction, lag, n):
    return {"direction": direction, "lag": int(lag), "corr": None, "beta": None,
            "se": None, "t": None, "p": None, "ci_low": None, "ci_high": None,
            "ci_source": None, "n": int(n)}


def _block_bootstrap_ci(x, y, *, n_boot, seed):
    n = len(x)
    block = min(max(2, int(round(n ** (1 / 3)))), n)
    n_blocks = int(math.ceil(n / block))
    rng = np.random.default_rng(seed)
    corrs = np.empty(n_boot)
    for b in range(n_boot):
        starts = rng.integers(0, n - block + 1, size=n_blocks)
        idx = np.concatenate([np.arange(s, s + block) for s in starts])[:n]
        corrs[b] = np.corrcoef(x[idx], y[idx])[0, 1]
    return float(np.percentile(corrs, 2.5)), float(np.percentile(corrs, 97.5))


def _lag_row(x, y, *, direction, lag, max_lag, ci_method, hac_maxlags,
             n_boot, seed, min_obs):
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    mask = np.isfinite(x) & np.isfinite(y)
    n = int(mask.sum())
    if n < min_obs:
        return _empty_row(direction, lag, n)
    xv, yv = x[mask], y[mask]
    xs, ys = float(xv.std(ddof=1)), float(yv.std(ddof=1))
    if xs < 1e-12 or ys < 1e-12:
        return _empty_row(direction, lag, n)
    xz = (xv - xv.mean()) / xs
    yz = (yv - yv.mean()) / ys
    m = hac_maxlags if hac_maxlags is not None else _default_hac_lags(n, max_lag)
    model = sm.OLS(yz, sm.add_constant(xz)).fit(
        cov_type="HAC", cov_kwds={"maxlags": int(m)})
    ci = model.conf_int()[1]
    row = {"direction": direction, "lag": int(lag),
           "corr": float(np.corrcoef(xv, yv)[0, 1]),
           "beta": float(model.params[1]), "se": float(model.bse[1]),
           "t": float(model.tvalues[1]), "p": float(model.pvalues[1]),
           "ci_low": float(ci[0]), "ci_high": float(ci[1]),
           "ci_source": "hac", "n": n}
    if ci_method in ("block_bootstrap", "both"):
        lo, hi = _block_bootstrap_ci(xv, yv, n_boot=int(n_boot), seed=int(seed))
        row["bootstrap_ci_low"] = lo
        row["bootstrap_ci_high"] = hi
        if ci_method == "block_bootstrap":
            row["ci_low"], row["ci_high"] = lo, hi
            row["ci_source"] = "block_bootstrap"
    return row


def classify_lead_lag(rows, *, direction):
    usable = [r for r in rows if r["direction"] == direction
              and r["ci_low"] is not None and r["ci_high"] is not None]
    if not usable:
        return "undetermined"
    sig = [r for r in usable if r["ci_low"] > 0 or r["ci_high"] < 0]
    if not sig:
        return "not_supported"
    sig.sort(key=lambda r: r["lag"])
    for a, b in zip(sig, sig[1:]):
        if b["lag"] == a["lag"] + 1 and (a["beta"] > 0) == (b["beta"] > 0):
            return "supported"
    return "undetermined"


def lead_lag_profile(factor_mean, market_return, *, max_lag=DEFAULT_MAX_LAG,
                     ci_method="hac", hac_maxlags=None, n_boot=500,
                     seed=DEFAULT_SEED, min_obs=DEFAULT_MIN_OBS):
    if ci_method not in ("hac", "block_bootstrap", "both"):
        raise ValueError(f"ci_method 非法: {ci_method!r}")
    dates = factor_mean.index.intersection(market_return.index).sort_values()
    f = factor_mean.reindex(dates).astype(float)
    r = market_return.reindex(dates).astype(float)
    rows = []
    for k in range(1, int(max_lag) + 1):
        rows.append(_lag_row(f.iloc[:-k].to_numpy(), r.iloc[k:].to_numpy(),
                             direction="factor_to_return", lag=k,
                             max_lag=int(max_lag), ci_method=ci_method,
                             hac_maxlags=hac_maxlags, n_boot=n_boot,
                             seed=seed, min_obs=min_obs))
        rows.append(_lag_row(r.iloc[:-k].to_numpy(), f.iloc[k:].to_numpy(),
                             direction="return_to_factor", lag=k,
                             max_lag=int(max_lag), ci_method=ci_method,
                             hac_maxlags=hac_maxlags, n_boot=n_boot,
                             seed=seed, min_obs=min_obs))
    mask = np.isfinite(f.to_numpy()) & np.isfinite(r.to_numpy())
    n0 = int(mask.sum())
    if (n0 >= min_obs
            and float(f.to_numpy()[mask].std(ddof=1)) > 1e-12
            and float(r.to_numpy()[mask].std(ddof=1)) > 1e-12):
        corr0 = float(np.corrcoef(f.to_numpy()[mask], r.to_numpy()[mask])[0, 1])
    else:
        corr0 = None
    return {
        "rows": rows,
        "contemporaneous": {"corr": corr0, "n": n0},
        "verdict": {
            "factor_to_return": classify_lead_lag(rows, direction="factor_to_return"),
            "return_to_factor": classify_lead_lag(rows, direction="return_to_factor"),
            "rule": ("同方向连续 >=2 个 lag 的 95% CI 不含 0 且符号一致 -> supported；"
                     "该方向 0 个显著 lag -> not_supported；其余 -> undetermined"),
        },
    }


def rolling_trend_stats(series, *, window):
    s = pd.Series(series).astype(float)
    values = s.to_numpy()
    finite = values[np.isfinite(values)]
    n_unique = int(len(np.unique(finite)))
    empty = {"n_windows": 0, "median_r2": None, "median_slope": None,
             "share_r2_gt_0.5": None, "n_unique": n_unique}
    if int(window) < 2 or len(values) < int(window):
        return empty
    r2s, slopes = [], []
    t = np.arange(int(window), dtype=float)
    for i in range(len(values) - int(window) + 1):
        y = values[i:i + int(window)]
        if not np.isfinite(y).all():
            continue
        ss_tot = float(((y - y.mean()) ** 2).sum())
        if ss_tot <= 1e-18:
            continue
        slope, intercept = np.polyfit(t, y, 1)
        resid = y - (slope * t + intercept)
        r2s.append(1.0 - float((resid ** 2).sum()) / ss_tot)
        slopes.append(float(slope))
    if not r2s:
        return empty
    return {"n_windows": len(r2s), "median_r2": float(np.median(r2s)),
            "median_slope": float(np.median(slopes)),
            "share_r2_gt_0.5": float(np.mean(np.asarray(r2s) > 0.5)),
            "n_unique": n_unique}


def classify_pretrend(stats):
    if int(stats.get("n_windows", 0)) == 0:
        return "no_drift" if int(stats.get("n_unique", 0)) <= 1 else "undetermined"
    median_r2 = stats.get("median_r2")
    share = stats.get("share_r2_gt_0.5")
    if median_r2 is None or share is None:
        return "undetermined"
    if median_r2 >= 0.5 and share >= 0.5:
        return "drift_detected"
    if median_r2 <= 0.1:
        return "no_drift"
    return "undetermined"


def pre_trend_profile(factor_panel, price_panel, *,
                      window=DEFAULT_TREND_WINDOW,
                      min_cross_section=DEFAULT_MIN_CROSS_SECTION):
    dates = factor_panel.index.intersection(price_panel.index).sort_values()
    stocks = factor_panel.columns.intersection(price_panel.columns)
    f = factor_panel.reindex(index=dates, columns=stocks).astype(float)
    counts = f.notna().sum(axis=1)
    exposure = f.mean(axis=1, skipna=True)
    exposure[counts < min_cross_section] = np.nan
    premium = compute_long_short_returns(
        factor_panel, price_panel, min_cross_section=min_cross_section)
    exp_stats = rolling_trend_stats(exposure, window=int(window))
    prem_stats = rolling_trend_stats(premium, window=int(window))
    return {"window": int(window), "exposure": exp_stats, "premium": prem_stats,
            "verdict": {"exposure": classify_pretrend(exp_stats),
                        "premium": classify_pretrend(prem_stats)}}


def _audit_api_as_of():
    result = {"factor_has_as_of": False, "price_has_as_of": False,
              "status": "unavailable"}
    try:
        root = Path(__file__).resolve().parents[1]
        parent = str(root.parent)
        if parent not in sys.path:
            sys.path.insert(0, parent)
        fp_mod = importlib.import_module("factor_pipeline.backtest.factor_pivot")
        cdl_mod = importlib.import_module(
            "factor_pipeline.backtest.cached_data_loader")
        factor_sig = inspect.signature(fp_mod.FactorPivotAdapter.get_pivoted)
        cached_sig = inspect.signature(
            cdl_mod.CachedDataLoader.get_pivoted_factors)
        price_sig = inspect.signature(
            cdl_mod.CachedDataLoader.get_price_matrix)
        result["factor_has_as_of"] = (
            "as_of" in factor_sig.parameters
            and "as_of" in cached_sig.parameters)
        result["price_has_as_of"] = "as_of" in price_sig.parameters
        result["status"] = "ok"
    except Exception:  # noqa: BLE001 - 审计失败降级，不影响其余读数
        return result
    return result


def _audit_provenance(cache_dir, *, factor_name=None):
    out = {"factor_db_loaded_at_max": "no_cache_meta",
           "price_db_loaded_at_max": "no_cache_meta", "status": "ok"}
    if cache_dir is None or not Path(cache_dir).is_dir():
        out["status"] = "no_cache_dir"
        return out
    directory = Path(cache_dir)
    factor_glob = (f"*factor_matrix*{factor_name}*.meta.json"
                   if factor_name else "*factor_matrix*.meta.json")
    for key, pattern in (("factor_db_loaded_at_max", factor_glob),
                         ("price_db_loaded_at_max",
                          "*price_matrix*close*.meta.json")):
        values = []
        for meta_path in sorted(directory.glob(pattern)):
            try:
                payload = json.loads(meta_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                values.append("unreadable")
                continue
            signature = payload.get("source_signature") or {}
            values.append(str(signature.get("db_loaded_at_max", "unknown")))
        if not values:
            out[key] = "no_cache_meta"
        elif len(set(values)) == 1:
            out[key] = values[0]
        else:
            out[key] = "mixed"
    return out


def _audit_list_date(factor_panel, list_date, *, stocks=None):
    if list_date is None:
        return {"status": "missing", "checked": 0, "violations": None,
                "sample": []}
    if isinstance(list_date, pd.DataFrame):
        if "list_date" not in list_date.columns:
            raise ValueError("list_date 表缺少 list_date 列")
        series = list_date["list_date"]
    else:
        series = pd.Series(list_date)
    series = series.dropna()
    lookup = {str(k): pd.Timestamp(v) for k, v in series.items()}
    checked = 0
    violations = 0
    sample = []
    columns = (stocks if stocks is not None else factor_panel.columns)
    for stock in columns:
        first = factor_panel[stock].first_valid_index()
        if first is None or str(stock) not in lookup:
            continue
        checked += 1
        listing = lookup[str(stock)]
        if pd.notna(listing) and pd.Timestamp(first) < listing:
            violations += 1
            if len(sample) < 20:
                sample.append(
                    f"{stock}:{pd.Timestamp(first).date()}<{listing.date()}")
    return {"status": "ok", "checked": checked, "violations": violations,
            "sample": sample}


def _change_lag_stats(panel, *, anchor, early_days, min_obs):
    if panel is None:
        return {"status": "skipped"}
    if anchor not in ("quarter", "month"):
        raise ValueError(f"anchor 非法: {anchor!r}")
    freq = "Q" if anchor == "quarter" else "M"
    n_stocks = 0
    lags = []
    suspicious = []
    for col in panel.columns:
        s = panel[col]
        changed = s.ne(s.shift()) & s.notna()
        dates = s.index[changed.to_numpy()]
        if len(dates) < int(min_obs):
            continue
        n_stocks += 1
        for d in dates[1:]:
            d = pd.Timestamp(d)
            period_start = d.to_period(freq).start_time
            prev_end = period_start - pd.Timedelta(days=1)
            lag = int((d - prev_end).days)
            lags.append(lag)
            if lag <= int(early_days) and len(suspicious) < 20:
                suspicious.append(f"{col}:{d.date()}:{lag}d")
    if not lags:
        return {"status": "no_events", "anchor": anchor, "n_stocks": 0,
                "n_events": 0, "median_days": None, "p10_days": None,
                "p90_days": None, "share_le_5d": None, "share_le_15d": None,
                "share_le_30d": None, "share_ge_45d": None,
                "suspicious_sample": []}
    arr = np.asarray(lags, dtype=float)
    return {
        "status": "ok", "anchor": anchor, "n_stocks": n_stocks,
        "n_events": int(len(arr)), "median_days": float(np.median(arr)),
        "p10_days": float(np.percentile(arr, 10)),
        "p90_days": float(np.percentile(arr, 90)),
        "share_le_5d": float(np.mean(arr <= 5)),
        "share_le_15d": float(np.mean(arr <= 15)),
        "share_le_30d": float(np.mean(arr <= 30)),
        "share_ge_45d": float(np.mean(arr >= 45)),
        "suspicious_sample": suspicious,
    }


def classify_pit(checks):
    if int(checks.get("list_date_violations", 0)) > 0:
        return "not_supported"
    if all(bool(checks.get(k)) for k in PIT_CHECK_KEYS):
        return "supported"
    return "undetermined"


def pit_audit(factor_panel, *, raw_panel=None, list_date=None, cache_dir=None,
              anchor="quarter", early_days=5, early_share_threshold=0.01,
              min_obs=3, list_date_stocks=None):
    api = _audit_api_as_of()
    factor_name = factor_panel.attrs.get("factor_name")
    provenance = _audit_provenance(cache_dir, factor_name=factor_name)
    list_res = _audit_list_date(factor_panel, list_date,
                                stocks=list_date_stocks)
    change = _change_lag_stats(factor_panel, anchor=anchor,
                               early_days=early_days, min_obs=min_obs)
    raw_change = (_change_lag_stats(raw_panel, anchor=anchor,
                                    early_days=early_days, min_obs=min_obs)
                  if raw_panel is not None else {"status": "skipped"})
    early_share = change.get("share_le_5d")
    violations = int(list_res.get("violations") or 0)
    checks = {
        "factor_as_of": bool(api.get("factor_has_as_of")),
        "provenance_known": provenance.get("factor_db_loaded_at_max")
        not in (None, "unknown", "no_cache_meta", "mixed", "unreadable"),
        "list_date_ok": list_res.get("status") == "ok" and violations == 0,
        "raw_input_covered": raw_panel is not None,
        "early_share_ok": (early_share is not None
                           and early_share <= float(early_share_threshold)),
    }
    internal = dict(checks)
    internal["list_date_violations"] = violations
    verdict = classify_pit(internal)
    blocking = []
    if violations > 0:
        blocking.append("list_date_violation")
    elif list_res.get("status") == "missing":
        blocking.append("list_date_missing")
    if not checks["factor_as_of"]:
        blocking.append("factor_as_of_missing")
    if not checks["provenance_known"]:
        blocking.append("provenance_unknown")
    if not checks["raw_input_covered"]:
        blocking.append("raw_input_not_covered")
    if not checks["early_share_ok"]:
        blocking.append("early_share_above_threshold")
    return {"api": api, "provenance": provenance, "list_date": list_res,
            "change_lag": change, "raw_input": raw_change, "checks": checks,
            "verdict": verdict, "blocking_reasons": blocking}


def run(config):
    freq = config.get("freq", "daily")
    defaults = FREQ_DEFAULTS[freq]
    max_lag = int(config.get("max_lag", defaults["max_lag"]))
    trend_window = int(config.get("trend_window", defaults["trend_window"]))
    min_cross_section = int(
        config.get("min_cross_section", DEFAULT_MIN_CROSS_SECTION))
    min_obs = int(config.get("min_obs", DEFAULT_MIN_OBS))
    factor = load_factor_panel(config["factor_path"], freq=freq)
    price = load_price_panel(config["price_path"])
    factor_name = Path(config["factor_path"]).stem

    list_date = None
    list_date_path = config.get("list_date_path")
    if list_date_path:
        candidate = Path(list_date_path)
        if candidate.exists():
            list_date = _load_pickle_compat(candidate)

    raw_panel = None
    raw_path = config.get("raw_factor_path")
    if raw_path:
        raw_panel = load_factor_panel(raw_path, freq=freq)

    dates = factor.index.intersection(price.index).sort_values()
    stocks = factor.columns.intersection(price.columns)
    if len(stocks) < min_cross_section:
        raise RuntimeError(
            f"交集股票数 {len(stocks)} < min_cross_section {min_cross_section}")
    f = factor.reindex(index=dates, columns=stocks).astype(float)
    counts = f.notna().sum(axis=1)
    factor_mean = f.mean(axis=1, skipna=True)
    factor_mean[counts < min_cross_section] = np.nan
    price_aligned = price.reindex(index=dates, columns=stocks).astype(float)
    market_return = compute_market_return(
        price_aligned, min_cross_section=min_cross_section)

    lead_lag = lead_lag_profile(
        factor_mean, market_return, max_lag=max_lag,
        ci_method=config.get("ci_method", "hac"),
        hac_maxlags=config.get("hac_maxlags"),
        n_boot=int(config.get("n_boot", 500)),
        seed=int(config.get("seed", DEFAULT_SEED)), min_obs=min_obs)
    pre_trend = pre_trend_profile(
        f, price_aligned, window=trend_window,
        min_cross_section=min_cross_section)
    pit = pit_audit(
        factor, raw_panel=raw_panel, list_date=list_date,
        cache_dir=config.get("cache_dir"), anchor=defaults["anchor"],
        early_days=5, early_share_threshold=0.01, min_obs=3,
        list_date_stocks=stocks)

    meta = {
        "tool": "p029_reverse_causality", "version": "1.0",
        "generated_at": pd.Timestamp.now().isoformat(timespec="seconds"),
        "factor": factor_name, "freq": freq,
        "start": str(dates[0].date()) if len(dates) else None,
        "end": str(dates[-1].date()) if len(dates) else None,
        "n_dates": int(len(dates)), "n_stocks": int(len(stocks)),
        "max_lag": max_lag, "ci_method": config.get("ci_method", "hac"),
        "seed": int(config.get("seed", DEFAULT_SEED)),
        "disclaimer": DISCLAIMER,
        "disclosure": {"industry_control": "not_applied",
                       "style_control": "not_applied",
                       "industry_data_end": "2023-06-13",
                       "causal_claim": "none"},
    }
    verdicts = {
        "lead_lag_factor_to_return": lead_lag["verdict"]["factor_to_return"],
        "lead_lag_return_to_factor": lead_lag["verdict"]["return_to_factor"],
        "pre_trend_exposure": pre_trend["verdict"]["exposure"],
        "pre_trend_premium": pre_trend["verdict"]["premium"],
        "pit": pit["verdict"],
    }
    return {"meta": meta, "lead_lag": lead_lag, "pre_trend": pre_trend,
            "pit": pit, "verdicts": verdicts}


def _to_jsonable(obj):
    if isinstance(obj, dict):
        return {str(k): _to_jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_to_jsonable(v) for v in obj]
    if isinstance(obj, np.bool_):
        return bool(obj)
    if isinstance(obj, np.integer):
        return int(obj)
    if isinstance(obj, (np.floating, float)):
        value = float(obj)
        if math.isnan(value) or math.isinf(value):
            return None
        return value
    if isinstance(obj, pd.Timestamp):
        return obj.isoformat()
    if obj is pd.NaT:
        return None
    return obj


def _fmt(value):
    if value is None:
        return "—"
    return f"{float(value):.4f}"


def render_markdown(result):
    meta = result["meta"]
    lines = [
        "# P-029 反向因果诊断", "",
        f"> 生成时间: {meta['generated_at']} | 因子: {meta['factor']} | "
        f"频率: {meta['freq']} | 区间: {meta['start']} ~ {meta['end']}",
        f"> 股票数: {meta['n_stocks']} | 日期数: {meta['n_dates']} | "
        f"max_lag: {meta['max_lag']} | CI: {meta['ci_method']}",
        f"> {meta['disclaimer']}", "",
        "## 结论", "",
    ]
    for key, value in result["verdicts"].items():
        lines.append(f"- `{key}`: **{value}**")
    lines += ["", "## Lead-lag", "",
              "| direction | lag | corr | beta | se | ci_low | ci_high | n |",
              "|---|---|---|---|---|---|---|---|"]
    for row in result["lead_lag"]["rows"]:
        lines.append(
            f"| {row['direction']} | {row['lag']} | {_fmt(row['corr'])} | "
            f"{_fmt(row['beta'])} | {_fmt(row['se'])} | "
            f"{_fmt(row['ci_low'])} | {_fmt(row['ci_high'])} | {row['n']} |")
    lines += ["", "## Pre-trend", "",
              "| series | n_windows | median_r2 | median_slope | "
              "share_r2_gt_0.5 | verdict |",
              "|---|---|---|---|---|---|"]
    for name in ("exposure", "premium"):
        stats = result["pre_trend"][name]
        lines.append(
            f"| {name} | {stats['n_windows']} | {_fmt(stats['median_r2'])} | "
            f"{_fmt(stats['median_slope'])} | "
            f"{_fmt(stats['share_r2_gt_0.5'])} | "
            f"{result['pre_trend']['verdict'][name]} |")
    lines += ["", "## PIT 审计", "", "| check | value |", "|---|---|"]
    for key in PIT_CHECK_KEYS:
        lines.append(f"| {key} | {result['pit']['checks'][key]} |")
    blocking = ", ".join(result["pit"]["blocking_reasons"]) or "无"
    lines += ["", f"> PIT verdict: **{result['pit']['verdict']}**；"
                  f"blocking: {blocking}", ""]
    return "\n".join(lines)


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        self.print_usage(sys.stderr)
        raise SystemExit(3)


def _build_parser():
    parser = _Parser(
        prog="p029_reverse_causality",
        description="P-029 反向因果诊断（诊断非因果；独立只读）")
    parser.add_argument("--factor-path", default=DEFAULT_FACTOR)
    parser.add_argument("--price-path", default=DEFAULT_PRICE)
    parser.add_argument("--raw-factor-path", default=None)
    parser.add_argument("--list-date-path", default=DEFAULT_LIST_DATE)
    parser.add_argument("--cache-dir", default=DEFAULT_CACHE_DIR)
    parser.add_argument("--freq", default="daily", choices=["daily", "monthly"])
    parser.add_argument("--max-lag", type=int, default=None)
    parser.add_argument("--ci-method", default="hac",
                        choices=["hac", "block_bootstrap", "both"])
    parser.add_argument("--hac-maxlags", type=int, default=None)
    parser.add_argument("--n-boot", type=int, default=500)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--trend-window", type=int, default=None)
    parser.add_argument("--min-cross-section", type=int,
                        default=DEFAULT_MIN_CROSS_SECTION)
    parser.add_argument("--min-obs", type=int, default=DEFAULT_MIN_OBS)
    parser.add_argument("--output-json",
                        default="out/p029_reverse_causality.json")
    parser.add_argument("--output-md",
                        default="out/p029_reverse_causality.md")
    return parser


def _validate_args(args):
    defaults = FREQ_DEFAULTS[args.freq]
    max_lag = args.max_lag if args.max_lag is not None else defaults["max_lag"]
    trend_window = (args.trend_window if args.trend_window is not None
                    else defaults["trend_window"])
    if max_lag < 1:
        raise ValueError("max-lag 必须 >= 1")
    if trend_window < 10:
        raise ValueError("trend-window 必须 >= 10")
    if args.min_cross_section < 10:
        raise ValueError("min-cross-section 必须 >= 10")
    if args.min_obs < 10:
        raise ValueError("min-obs 必须 >= 10")
    if args.n_boot < MIN_BOOT:
        raise ValueError(f"n-boot 必须 >= {MIN_BOOT}")
    if args.hac_maxlags is not None and args.hac_maxlags < 0:
        raise ValueError("hac-maxlags 必须 >= 0")
    return max_lag, trend_window


def main(argv=None):
    parser = _build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        code = exc.code if isinstance(exc.code, int) else 0
        return 0 if code == 0 else 3
    try:
        max_lag, trend_window = _validate_args(args)
    except ValueError as exc:
        print(f"[参数错误] {exc}", file=sys.stderr)
        return 3
    config = {
        "factor_path": args.factor_path, "price_path": args.price_path,
        "raw_factor_path": args.raw_factor_path,
        "list_date_path": args.list_date_path, "cache_dir": args.cache_dir,
        "freq": args.freq, "max_lag": max_lag,
        "ci_method": args.ci_method, "hac_maxlags": args.hac_maxlags,
        "n_boot": args.n_boot, "seed": args.seed,
        "trend_window": trend_window,
        "min_cross_section": args.min_cross_section, "min_obs": args.min_obs,
    }
    try:
        result = run(config)
    except (FileNotFoundError, ValueError, RuntimeError) as exc:
        print(f"[数据错误] {exc}", file=sys.stderr)
        return 2
    except Exception as exc:  # noqa: BLE001
        print(f"[未预期异常] {type(exc).__name__}: {exc}", file=sys.stderr)
        return 4
    payload = _to_jsonable(result)
    json_path = Path(args.output_json)
    md_path = Path(args.output_md)
    try:
        json_path.parent.mkdir(parents=True, exist_ok=True)
        md_path.parent.mkdir(parents=True, exist_ok=True)
        json_path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2,
                       allow_nan=False, sort_keys=True),
            encoding="utf-8")
        md_path.write_text(render_markdown(payload), encoding="utf-8")
    except (OSError, ValueError, TypeError) as exc:
        print(f"[写出失败] {exc}", file=sys.stderr)
        return 2
    print(f"JSON -> {json_path}")
    print(f"MD   -> {md_path}")
    print("verdicts: " + json.dumps(payload["verdicts"], ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
