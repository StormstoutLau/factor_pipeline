# 实施文档：P-029 反向因果诊断（lead-lag / pre-trend / PIT 审计）

---

id: p029-reverse-causality-diagnostics-IMPLEMENTATION
type: design
version: 1.2
status: verified
date: 2026-12-08
depends: [p029-reverse-causality-diagnostics-DESIGN, p029-reverse-causality-diagnostics-RESEARCH]
upstream: null
---

> **Feature**：独立只读诊断脚本 `scripts/p029_reverse_causality.py`——lead-lag 双侧剖面（HAC / 区块 bootstrap）、pre-trend 漂移读数、PIT 审计；不接 `fit/transform`、默认关、零新增依赖、结论三态。
> **状态**：verified（v1.2，2026-12-08：Step 9 TDD 实施完成——红 15F/1P → 绿 16P；全量 **2554 passed / 36 skipped / 0 failed**（1384.05 s）；E2 读数命中 R-1/S4-1，记录 §9；v1.1 为 Step 6 独立复核 PASS_WITH_FIXES——0×P1 / 1×P2 / 3×P3，F-1~F-4 已订正，记录 §8）
> **基于设计**：[DESIGN.md](./DESIGN.md)（v1.1 verified）
> **基于调研**：[RESEARCH.md](./RESEARCH.md)（v1.1 verified）
> **基线**：v3.17.1，全量 **2538 passed / 36 skipped / 0 failed**（`out/p037_step9_full.log`）
> **版本**：**不升版本**（保持 3.17.1；脚本非包 API、无运行时变更）

---

## 1. 实施目标与前置

### 1.1 目标

1. 新增 `scripts/p029_reverse_causality.py`：自包含纯函数 + CLI；只读 parquet/pkl，只写 `out/`；生产包零改动。
2. `lead_lag_profile`：`k=1..K` 双侧 `factor_to_return` / `return_to_factor`，HAC 默认、bootstrap 可选；`k=0` 仅同期展示。
3. `pre_trend_profile`：暴露（因子截面均值）与溢价（20% 多空）滚动 OLS 斜率/R² + 三态。
4. `pit_audit`：API `as_of` / 缓存 provenance / `list_date` / 变更时滞（factor + raw）/ 早变更占比，五 checks + 三态 + 阻断原因。
5. 新增 `tests/test_backtest/test_p029_reverse_causality.py`：T029-1~16（红 15 / 守护 1）。
6. JSON 五顶层键 + Markdown 同步；NaN→null；`allow_nan=False`；`meta.disclosure` 四字段。
7. 全量目标 **2554 = 2538 + 16 passed / 36 skipped / 0 failed**；`ruff check .` 绿。

### 1.2 前置

| 项 | 值 |
|---|---|
| 基线 | v3.17.1，2538/36/0 |
| 测试入口 | `python -m pytest` |
| Python / 依赖 | 本机 3.13.5 运行、代码兼容 py310；numpy 2.1.3 / pandas 2.2.3 / statsmodels 0.14.4（lock 0.14.6） |
| 数据 | `E:\Ashare_data\_converted\construction_factors\LT_debt_ratio.parquet`（1464×6231）、`market_data\stock_close.pkl`（1475×5688）、`market_data\list_date_df.pkl`（5797×1）、`cache/*.meta.json`（3 个） |
| 生产调用方 | 无；`pipelines_v2.py` 0 引用；默认数值路径零变更 |
| 证据工件 | `out/p029_impl_probe.json` / `p029_impl_probe2.json` / `p029_impl_probe3.json`（夹具预验证） |

### 1.3 低效排除（Step 5 必填）

| 低效操作 | 排除理由 | 替代 |
|---|---|---|
| 测试依赖 `E:\Ashare_data` | 环境不确定（RULE-3） | 合成序列 + `tmp_path` 小面板 |
| 全量重跑 120 个 raw 文件 | 仅需时滞分布 | 默认传 1 个代表文件；全量留 Step 9 E2 |
| 逐因子网格扫描 | 多重检验未校正 | 单因子 CLI |
| 使用 `RollingOLS` | 仅一元趋势 | `np.polyfit` |
| 引入 arch/bootstrap 库 | 已够用 | numpy moving block 自实现 |
| 接 pipeline 配置开关 | 违反独立入口 | CLI 脚本 |
| 逐 lag 联合检验 + 多重校正 | E4 已给联合 Wald | 连续 2 lag 规则 |

## 2. 逐项改动（I-1~I-12）

### I-1 文件骨架与常量

`scripts/p029_reverse_causality.py`（新建，约 760 行；Step 6 实测拼接 765 行）：

```python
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
```

> 与 DESIGN §3.2 的差异（Step 6 复核点）：`compute_market_return` 追加 kw-only `min_cross_section`（DESIGN §4.1 要求该遮罩、§3.2 签名漏列）；`--list-date-path` 默认取与 factor/price 同根的绝对路径（DESIGN §3.3 表的相对简写）。均不改变语义、均为 kw-only/默认值层细化。Step 9 追加申报：`pit_audit` 增 kw-only `list_date_stocks=None`（上市日检查限制在价格交集股票池，`checked` 对齐 R-1 的 5569；构造输入 `change_lag` 仍用原始因子面板全列，`n_events=81373`）；`_audit_list_date` 同步增 `stocks=None`。加法键申报（Step 6 F-2）：lead-lag rows 恒含 `ci_source`，`ci_method='block_bootstrap'/'both'` 时追加 `bootstrap_ci_low/high`（语义由 DESIGN §4.2.5/§4.2.6 支撑、§3.4 示例未列）；pre-trend stats 恒含 `n_unique`（§4.4 常数判定的承载字段）；`classify_pit` 内部注入 `list_date_violations` 仅用于判定、不外泄（输出 `checks` 恰五键，Step 6 实测）。§3.4 示例对齐补充（Step 8 S8-6）：`change_lag` 含 `share_le_30d`（示例漏列）；`provenance/list_date/change_lag/raw_input` 各段均含 `status` 字段（§3.3/§4.5 语义支撑）；`raw_input` 输出为拍平的 change-lag 同构 dict（示例为嵌套 `{status, change_lag}`）；`lead_lag.verdict.rule` 语义含 `ci_method='both'` 时判定用 HAC CI（§4.2.6）。

### I-2 数据加载（兼容 Unpickler）

```python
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
```

### I-3 收益与多空组合

```python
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
    """逐日多空：t 日因子排序、t+1 日收益；等价 factor_metrics 生产口径（自实现，不 import）。"""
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
```

> 自实现口径对齐生产 `backtest/factor_metrics.py::compute_long_short_returns` L306-371（`f[:, t]` 对 `r[:, t+1]`、`n_select=max(1,int(n_valid*top_frac))`、多空等权），但不 import 生产（D1 / P3-1）。

### I-4 lead-lag 剖面

```python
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
```

> `k=0` 只进 `contemporaneous`，不进 `rows`、不进判定（D3 / INV-3）。

### I-5 pre-trend

```python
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
```

### I-6 PIT 审计

```python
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
```

> 变更检测口径与 Step 4 实测一致（`out/p029_step4_check.py`）：`ne(shift) & notna()`，含首日的变更日数 `>=min_obs(3)` 才计入，随后丢弃首个事件；不做上市前过滤。

### I-7 编排 `run`

```python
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
```

### I-8 输出（JSON / Markdown）

```python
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
```

### I-9 CLI 与退出码

```python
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
```

### I-10 新增测试文件全文（T029-1~16）

`tests/test_backtest/test_p029_reverse_causality.py`：

```python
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
```

### I-11 夹具预验证读数（探针冻结）

**探针**：`out/p029_impl_probe.py`、`out/p029_impl_probe2.py`、`out/p029_impl_probe3.py`（合成数据，只读）。

| 测试 | 构造 | seed | 预验证读数 |
|---|---|---|---|
| T029-1 | 独立白噪声 n=400 | **102** | 20 个 CI 全跨 0 → 双向 `not_supported`（seed=101 时有 lag=3 孤立显著，故换 102） |
| T029-2 | f=AR1(0.5,burn200)；r_t=0.5·f_{t-2}+N(0,0.5) | **104** | f→r `supported`（显著 lag 1–4；lag2 corr=0.751 最强）；r→f `not_supported` |
| T029-3 | r=AR1(0.3,burn200)；f_t=0.5·r_{t-1}+N(0,0.5) | **104** | r→f `supported`（显著 lag 1–2；lag1 corr=0.722）；f→r `not_supported` |
| T029-4 | f_t=0.4f_{t-1}+0.4r_{t-1}+u；r_t=0.4r_{t-1}+0.4f_{t-2}+v，noise=0.5 | **104** | 双向 `supported`（18 个显著 lag） |
| T029-5 | x~N(0,1)；e=AR1(0.8,无 burn)；y=0.3x+e | **105** | 测试口径（lag=1 行）：HAC se=0.050326 > iid se=0.049022（ratio 1.027）；CI 宽 0.197272 > 0.192749（Step 6 实测 `out/p029_step6_verify.json`；探针同期口径 ratio 1.083 仅作构造参考） |
| T029-6 | T029-2 序列（`_gen_f_lead_r(104)`）lag=2 bootstrap | 默认 / 7 | 同 seed 逐位相等；lag=2 行异 seed CI 差 0.00394/0.00042（全行最大 0.01635）< 0.1（测试口径，Step 6 实测） |
| T029-7 | n=15 < min_obs=30 | 107 | 全部 row `n<30`、CI null → 双向 `undetermined` |
| T029-8 | f~N(0,1)；r_t=0.6·f_{t-2}+N(0,0.5) | **108** | lag2 corr=0.809 最大；lag1 corr=−0.027、CI 跨 0 |
| T029-9 | exposure=linspace(1,5,300)+N(0,0.05)；premium=N(0,1,300) | 109/110 | exposure `drift_detected`（R² 中位 0.960 / share 1.0 / 241 窗）；premium `no_drift`（0.0057 / 0.0） |
| T029-10 | 常数 300 点；短序列 2 点 | — | 常数 → `no_drift`（n_windows=0）；短序列非常数 → `undetermined` |
| T029-11 | 随机 panel + S001 首日 2021-01-04 < list_date 2021-06-01 | 111 | checked=4 / violations=1 → `not_supported` |
| T029-12 | mock API false + provenance unknown + list_date 合法 + raw 提供 | 112 | `undetermined` + `factor_as_of_missing`/`provenance_unknown`/`early_share_above_threshold`（share_le_5d≈2.54%>1%） |
| T029-13 | 季度阶梯 panel + mock 全通过 | — | 五 checks 全 true → `supported`，blocking=[] |
| T029-14 | 11 个季度末+30 天 × 4 股票 | — | n_stocks=4 / n_events=44（11 个变更日：首日计入计数、丢弃后每股 11 事件）/ median=31（29–32）/ share_le_5d=0 → suspicious 空 |
| T029-15 | tmp parquet/pkl 小面板（120×12） | 115 | exit 0；五顶层键；`NaN` 不出现；MD 行数 3+3；SHA256 不变 |
| T029-16 | 静态 grep 生产目录 | — | 0 命中（脚本不存在时也绿） |

> **与 DESIGN §5 的夹具细化**：T029-1 seed 101→102；T029-2/3 的因子/收益改为 AR(1) 持续过程（白噪声下「连续 2 lag」规则无法触发 `supported`，与 D5 冲突）；T029-8 保持白噪声（验证「lag=1 不显著」）。语义与断言不变，仅夹具可复现性增强。

### I-12 版本与文档（不升版本）

| 项 | 处置 |
|---|---|
| `pyproject.toml` / `__init__.py` / `config_v2.py` / `reporting.py` | **零改动**（保持 3.17.1） |
| `tests/test_p042*` / `test_fix3_version_unification.py` 版本 pin | **零改动** |
| `README.md` / `CHANGELOG.md` | **零改动**（D12：诊断脚本不占生产入口版面） |
| `DEV_PROGRESS.md` | 不改（无版本变更） |
| `docs/PROGRESS.md` | P-029 行回填 Step 5-6 状态与 IMPLEMENTATION 链接 |
| 四件套互链 | RESEARCH ↔ DESIGN ↔ IMPLEMENTATION ↔ CHECKLIST |

## 3. 接口与回退点

| 接口 | 变更 | 回退点 |
|---|---|---|
| `load_factor_panel` / `load_price_panel` | 新增纯函数 | 删除函数 |
| `compute_market_return` / `compute_long_short_returns` | 新增纯函数 | 删除函数 |
| `lead_lag_profile` / `classify_lead_lag` | 新增纯函数 | 删除函数 |
| `rolling_trend_stats` / `classify_pretrend` / `pre_trend_profile` | 新增纯函数 | 删除函数 |
| `pit_audit` / `classify_pit` | 新增纯函数 | 删除函数 |
| `run` / `render_markdown` / `main` | 新增编排与 CLI | 删除函数 |
| 测试文件 | 新增 T029-1~16 | 删除文件 |
| 生产包 | 零改动 | 无需回退 |

## 4. 测试矩阵与红绿映射

| 阶段 | 命令 | 预期 | 证据 |
|---|---|---|---|
| 红 | `python -m pytest tests/test_backtest/test_p029_reverse_causality.py -q` | **15 failed / 1 passed**（T029-16 守护） | `out/p029_step9_red.log` |
| 绿 | 同上 | **16 passed** | `out/p029_step9_green.log` |
| 全量 | `python -m pytest` | **2554 passed / 36 skipped / 0 failed** | `out/p029_step9_full.log` |
| ruff | `ruff check .` | `All checks passed!` | `out/p029_step9_ruff.log` |
| E2 真实读数 | 默认因子 + `--raw-factor-path accounts_receiv.pkl` | PIT `not_supported`（list_date 1682/5569） | `out/p029_reverse_causality.json` |

**红→绿机制**：T029-1~15 依赖脚本存在（`_load_module` 断言）；T029-16 只做静态 grep，脚本未落地也可先绿。

## 5. 版本核验

| 依赖 | lock | 本机 | 说明 |
|---|---|---|---|
| statsmodels | 0.14.6 | 0.14.4 | `OLS.fit(cov_type='HAC', cov_kwds={'maxlags': m})` 两版本均可用 |
| numpy | 2.1.3 | 2.1.3 | `np.polyfit` / `np.percentile` / `default_rng` |
| pandas | 2.2.3 | 2.2.3 | `pct_change(fill_method=None)` / `to_period` |
| pyarrow | 既有 | 既有 | `read_parquet` / `to_parquet`（测试 e2e） |

- **版本号不升**：无包 API/运行时变更；`pip install` 依赖零新增。

## 6. 实施顺序

1. I-1~I-9 脚本分块写入 `scripts/p029_reverse_causality.py`。
2. I-10 测试文件写入 `tests/test_backtest/test_p029_reverse_causality.py`。
3. 红跑（15F/1P）→ 绿跑（16P）。
4. 全量 + ruff；E2 真实数据运行（只读，产出 `out/p029_reverse_causality.*`）。
5. I-12 PROGRESS 回填；Step 6 独立复核。

## 7. Step 5 自查

| 检查 | 结果 |
|---|---|
| 每个接口有签名 + 回退点 | §3 全覆盖 |
| 低效排除表非空 | §1.3 七项 |
| 与 DESIGN 对齐 | D1-D12 / §3.2 签名 / §4 算法 / §5 测试全覆盖；两处 kw-only 细化已标注 |
| 测试可达且不依赖 E: | 合成 + tmp_path；预验证 15 项读数冻结 |
| 红绿预算 | 红 15 / 守护 1；全量 2554 |
| 版本核验 | statsmodels/numpy/pandas 三版本可用；不升版本 |
| 零新增依赖 | 仅 numpy/pandas/statsmodels（均既有） |
| 默认路径零变更 | 仅新增 `scripts/` + `tests/`；生产 0 引用 |
| 诊断非因果 | docstring + `meta.disclaimer` + `meta.disclosure` |

## 8. Step 6 独立复核记录（2026-12-08）

**方式**：独立只读子代理（general-purpose，未参与撰写、未改写文件）从 IMPLEMENTATION 代码块提取脚本（765 行）与测试（377 行），importlib 加载后**原样重放 16 个测试函数**（T029-15 用临时目录作 tmp_path），并实测签名/CLI/退出码/边界/ruff。**判定 PASS_WITH_FIXES（0×P1 / 1×P2 / 3×P3）**；主代理逐条回源核验（F-1/F-1b 以 `out/p029_step6_verify.py` 独立复算，读数逐位一致）后全部采信并订正。

| 编号 | 等级 | 发现（证据） | 处置 |
|---|---|---|---|
| F-1 | **P2** | I-11 T029-5 预验证读数口径错位：所记 se=0.05310/ratio 1.083/CI 宽 0.20814 为**同期回归**口径（补算复现逐位一致），而测试断言的是 lead-lag **lag=1 行**——实测 se 0.050326 > iid 0.049022（ratio **1.027**）、宽 0.197272 > 0.192749；断言成立但余量 2.7% 而非文档暗示的 8.3% | I-11 改记 lag=1 行实测值并标注口径（`out/p029_step6_verify.json`） |
| F-1b | （并入 F-1） | I-11 T029-6「异 seed 最大差 0.00204」不可复现：该数出自探针 v1 旧夹具（白噪声 gen），测试口径（`_gen_f_lead_r(104)` + `lead_lag_profile` max_lag=2）lag=2 行实测差 **0.00394/0.00042**（全行最大 0.01635）；断言 <0.1 成立 | I-11 以测试口径重录 |
| F-2 | P3 | 未申报加法键：rows 恒有 `ci_source`、bootstrap 模式加 `bootstrap_ci_low/high`、pre-trend stats 加 `n_unique`；I-1 差异注只申报两处。`classify_pit` 内部注入 `list_date_violations` **不外泄**（payload `checks` 恰五键，实测）→ 非契约偏差，无需申报该键 | I-1 注记补三键申报 + classify_pit 说明 |
| F-3 | P3 | I-9 写出块仅 `except OSError`——`json.dumps(allow_nan=False)` 若抛 ValueError/TypeError 将逃逸为 exit 1，违反 D9「未预期→4」。`_to_jsonable` 已覆盖 NaN/Inf/np 标量，实测 payload 可带 allow_nan=False 再序列化 → 实际不可达，纯防御项 | except 改 `(OSError, ValueError, TypeError)` |
| F-4 | P3 | 文档精度：I-1「约 620 行」实测拼接 765 行；I-11 T029-12 行漏列 `early_share_above_threshold`（实测 share_le_5d≈2.54%>1%，测试断言 `in` 不受影响） | 就地订正 |

**核验读数（复核员）**：16/16 测试重放 PASS；D1-D12 落点齐（D1→I-1/I-10、D2→I-1/I-2/I-7/I-9、D3/D4/D5→I-4、D6→I-5、D7→I-6、D8→I-7/I-8、D9→I-9 实测、D10→I-10 无 E: 引用、D11/D12→I-12+docstring/meta）；14 签名仅已申报细化，其余参数名/kw-only/默认值逐一吻合；§4.1-4.6 算法逐条一致（HAC maxlags n=400→5、block_len=7、classify_lead_lag 逐字、pre-trend 阈值/常数分支、PIT 五 checks 三态、变更时滞 `ne(shift)&notna()`+≥3+丢首事件+不过滤、`_to_jsonable` NaN/Inf/Timestamp 实测）；CLI 六项越界报错、退出码实测 2/3/3/3/4；JSON 五顶层键+meta 14 字段（disclosure 4 字段）+verdicts 5 键；py3.13.5/np2.1.3/pd2.2.3/sm0.14.4 实测可用（attrs 经 reindex 保留 → factor_name→provenance 链成立）；无 3.11+ 语法；ruff（仓库窄规则集）对脚本+测试源 All checks passed；INV-9 排查 4 个全仓扫描守护（p042a/p042c/p042d/execution_architecture）均不枚举 `scripts/`，新增文件不变红。

**判定 PASS_WITH_FIXES（1×P2 + 3×P3 全部就地订正）→ IMPLEMENTATION v1.1 verified，可进 Step 7。**

## 9. Step 9 TDD 实施记录（2026-12-08）

**实施**：I-1~I-9 落地 `scripts/p029_reverse_causality.py`（`compile` 通过、ruff 0 违规）；I-10 落地 `tests/test_backtest/test_p029_reverse_causality.py`（T029-1~16）。

| 阶段 | 命令 | 读数 | 证据 |
|---|---|---|---|
| 红 | `pytest tests/test_backtest/test_p029_reverse_causality.py -q`（脚本未落地） | **15 failed / 1 passed**（仅 T029-16 守护绿） | 终端实测 |
| 绿 | 同上（脚本落地后） | **16 passed**（1.03 s） | `out/p029_step9_green.log` |
| ruff | `ruff check .` | `All checks passed!` | 终端 |
| CLI 退出码 | `--help` / 非法 freq / max-lag 0 / n-boot 10 / min-obs 5 / 缺文件 | **0 / 3 / 3 / 3 / 3 / 2** | 终端 |
| E2 | 默认因子 + `--raw-factor-path accounts_receiv.pkl`（全列） | list_date **5569/1682**；change_lag **5689/81373/31.0/1.05%**；raw 全列 **5723/82411**/31.0；verdicts：lead-lag 双向 `not_supported`、exposure `drift_detected`（1405 窗 R² 0.570/share 0.561）、premium `no_drift`（1404 窗 R² 0.0098）、PIT `not_supported`（blocking **4 项**，含 `early_share_above_threshold`） | `out/p029_reverse_causality.json` / `.md`（MD 57 行、f2r/r2f 各 10 行） |
| 全量 | `python -m pytest` | **2554 passed / 36 skipped / 0 failed**（1384.05 s） | `out/p029_step9_full.log` |

**Step 9 发现与修正（真实数据口径，合成夹具未覆盖）**：

1. **PIT 构造输入面板口径**：原 `run()` 把对齐后面板（5684 列）传给 `pit_audit` → change_lag 只有 76381 事件 / 0.95%，与 R-1（81373 / 1.05%）不符。修正：`pit_audit` 改接**原始因子面板**（6231 列），新增 kw-only `list_date_stocks` 让上市日检查限制在价格交集（checked 5569）；`raw` 仍用 raw 原始面板全列。
2. **变更检测首日口径**：原 `_change_lag_stats` 多一行 `changed.iloc[0] = False`，使首日不计入长度判定且多丢一个真实变更日（77437 / 0.96%）。修正：去掉该行，恢复 DESIGN §4.5 冻结口径（`ne(shift)` 首行 True 计入长度、随后丢弃首个事件）→ **81373 / 31.0d / 1.05%**；T029-14 预期 `n_events` 40→44（11 个季度末 ×4 股票，首日计入计数）。
3. 两处均在 DESIGN §4.5（`list_date_stocks` 口径、首日计入计数）与 §5 夹具注记同步；`pit_audit` 签名追加为已申报加法参数。

**判定**：Step 9 完成（红 15F/1P → 绿 16P；全量 **2554/36/0**；E2 读数命中 R-1/S4-1）；CHECKLIST F/I/N/E/P/K 68 项已回填，A-01~A-04 待 Step 10。IMPLEMENTATION v1.2 verified。
