#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""P-030 Stage B：IPCA / 贝叶斯收缩研究脚本（独立只读，不接生产）.

设计依据：spec/p030-ipca-dml-bayesian-research/DESIGN.md v1.3
- DML 关闭；IPCA（K∈{1,2,3} 预注册）+ PCA 对照；贝叶斯仅先验敏感性。
- 月频面板：特征 t → 收益 t+1；固定 winsor_rank_z；缺失填 0；禁止时序插补。
- 估计路径不依赖 factor_pipeline；仅 numpy / pandas / scipy；零新增依赖。
- 输出 JSON / Markdown；退出码 0/2/3/4。

用法：
    python scripts/p030_ipca_bayes_research.py \
        --factor-root E:\\Ashare_data\\_converted \
        --price-path E:\\Ashare_data\\market_data\\stock_close.pkl \
        --adj-path E:\\Ashare_data\\market_data\\stock_adj.pkl \
        --amount-path E:\\Ashare_data\\market_data\\stock_amount.pkl \
        --list-date-path E:\\Ashare_data\\market_data\\list_date_df.pkl \
        --output-json out/p030_research.json --output-md out/p030_research.md
"""
from __future__ import annotations

import argparse
import json
import sys
import warnings
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd
from scipy import stats

TOOL = "p030_ipca_bayes_research"
VERSION = "1.0"

FS_A: Tuple[str, ...] = (
    "current_ratio", "debt_ratio", "LT_debt_ratio",
    "ocf_yoy_processed", "UTR_turnover", "UTR_turnover_new",
)
PRICE_FACTORS: Tuple[str, ...] = (
    "momentum_1m", "reversal_1w", "volatility_1m", "amihud_1m",
)
TAU_GRID: Tuple[float, ...] = (0.01, 0.1, 1.0, 10.0)
MIN_MONTHS = 36
MIN_STOCKS = 300
MIN_FEATURE_COVERAGE = 0.5
COND_LIMIT = 1e8
DEGENERATE_ANGLE_LIMIT = 15.0   # 退化判据：子空间主角度 < 15°（RESEARCH §4）
MAX_ABS_RETURN = 1.0            # 收益极值屏蔽阈值（沿 P-028 cross_section_prep）
DISCLOSURE_TEXT = (
    "研究性估计；不替代 P-028 披露结论；不进入 τ 决策；"
    "不构成因果识别；不宣称定价改进；证据等级：研究级"
)


# ============================================================
# I/O
# ============================================================

def _read_table(path: Path) -> pd.DataFrame:
    path = Path(path)
    if path.suffix.lower() == ".parquet":
        return pd.read_parquet(path)
    return pd.read_pickle(path)


def _load_factor(factor_root: Path, name: str) -> pd.DataFrame:
    for sub in ("construction_factors", "price_volume_factors"):
        for ext in (".parquet", ".pkl"):
            path = Path(factor_root) / sub / f"{name}{ext}"
            if path.exists():
                df = _read_table(path)
                df.index = pd.to_datetime(df.index)
                df.columns = [str(c) for c in df.columns]
                return df
    raise FileNotFoundError(f"因子文件不存在: {name} under {factor_root}")


def load_factors(factor_root: Path, names: Sequence[str]) -> Dict[str, pd.DataFrame]:
    return {name: _load_factor(factor_root, name) for name in names}


def load_market(
    price_path: Path,
    adj_path: Path,
    amount_path: Path,
    list_date_path: Optional[Path] = None,
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, Optional[pd.Series]]:
    close = _read_table(price_path)
    adj = _read_table(adj_path)
    amount = _read_table(amount_path)
    for df in (close, adj, amount):
        df.index = pd.to_datetime(df.index)
        df.columns = [str(c) for c in df.columns]
    close = close.loc[:, ~close.columns.duplicated()]
    # 列校验必须在 reindex 之前：reindex 后列已对齐，交集恒等于全集（S6-F1）
    adj_orig_cols = set(adj.columns)
    amount_orig_cols = set(amount.columns)
    for label, orig_cols in (("adj", adj_orig_cols), ("amount", amount_orig_cols)):
        overlap = close.columns.intersection(pd.Index(sorted(orig_cols)))
        if len(overlap) == 0:
            raise ValueError(f"{label} 与 close 列名无交集：无法构造复权价/成交额")
        if len(overlap) < len(close.columns):
            warnings.warn(
                f"{label} 缺少 {len(close.columns) - len(overlap)} 列，按 NaN 处理"
            )
    adj = adj.reindex(index=close.index, columns=close.columns)
    amount = amount.reindex(index=close.index, columns=close.columns)
    list_date = None
    if list_date_path is not None:
        raw = _read_table(list_date_path)
        if isinstance(raw, pd.DataFrame):
            series = raw["list_date"] if "list_date" in raw.columns else raw.iloc[:, 0]
        else:
            series = raw
        series.index = [str(c) for c in series.index]
        list_date = pd.to_datetime(series.reindex(close.columns))
    return close, adj, amount, list_date


def build_price_factors(adj_price: pd.DataFrame, amount: pd.DataFrame) -> Dict[str, pd.DataFrame]:
    """沿 P-028 verify_layer3_hac_real.build_factors 口径.

    amount 保持源单位（千元），与 P-028 一致；横截面 rank 变换对尺度不变。
    """
    log_ret = np.log(adj_price).diff()
    amt = amount.where(amount > 0)
    return {
        "momentum_1m": log_ret.rolling(21, min_periods=15).sum(),
        "reversal_1w": -log_ret.rolling(5, min_periods=4).sum(),
        "volatility_1m": -log_ret.rolling(21, min_periods=15).std(),
        "amihud_1m": -(log_ret.abs() / amt).rolling(21, min_periods=15).mean() * 1e8,
    }


# ============================================================
# 时间 / 掩码 / 窗口
# ============================================================

def month_end_last(df: pd.DataFrame) -> pd.DataFrame:
    """每月最后一个有效交易日（按 period 对齐；逐列取最后非空值，沿 P-028 口径）."""
    if df.empty:
        return df
    tmp = df.copy()
    tmp.index = pd.to_datetime(tmp.index)
    out = tmp.resample(pd.offsets.MonthEnd()).last().dropna(how="all")
    out.index = out.index.to_period("M")
    return out


def monthly_returns(price_m: pd.DataFrame) -> pd.DataFrame:
    return price_m.shift(-1) / price_m - 1.0


def mask_pre_listing(
    factors: Dict[str, pd.DataFrame],
    list_date: pd.Series,
) -> Tuple[Dict[str, pd.DataFrame], Dict[str, Dict[str, int]]]:
    """把 date < list_date 的值置 NaN（仅在内存，不改源数据）."""
    out: Dict[str, pd.DataFrame] = {}
    counts: Dict[str, Dict[str, int]] = {}
    for name, df in factors.items():
        df2 = df.copy()
        before = int(df2.notna().sum().sum())
        dates = pd.to_datetime(df2.index) if not isinstance(df2.index, pd.PeriodIndex) \
            else df2.index.to_timestamp(how="end")
        for col in df2.columns:
            if col not in list_date.index:
                continue
            ld = list_date.loc[col]
            if pd.isna(ld):
                continue
            df2.loc[dates < pd.Timestamp(ld), col] = np.nan
        after = int(df2.notna().sum().sum())
        counts[name] = {
            "before": before,
            "after": after,
            "masked_cells": before - after,
        }
        out[name] = df2
    return out, counts


def available_windows(factors: Dict[str, pd.DataFrame]) -> Dict[str, Dict[str, Any]]:
    out: Dict[str, Dict[str, Any]] = {}
    for name, df in factors.items():
        valid = df.notna()
        row_any = valid.any(axis=1)
        first = df.index[row_any].min() if row_any.any() else None
        last = df.index[row_any].max() if row_any.any() else None
        monthly = 1.0 - valid.mean(axis=1)
        if not monthly.empty:
            monthly.index = pd.to_datetime(monthly.index).to_period("M")
            monthly = monthly.groupby(level=0).mean()
        out[name] = {
            "first": str(first),
            "last": str(last),
            "nan_ratio": float(1.0 - valid.values.mean()) if df.size else 1.0,
            "monthly_nan_ratio": {str(k): float(v) for k, v in monthly.items()},
            "nan_ratio_semantics": {
                "overall": "daily_cell_share",
                "monthly": "daily_mean_by_month",
            },
            "n_columns": int(df.shape[1]),
        }
    return out


# ============================================================
# 截面变换 / 面板装配
# ============================================================

def winsor_rank_z(series: pd.Series) -> pd.Series:
    """1/99 缩尾 → rank → normal → zscore；缺失保持 NaN."""
    x = series.astype(float)
    valid = x.dropna()
    if len(valid) < 3:
        return pd.Series(np.nan, index=series.index)
    lo, hi = valid.quantile([0.01, 0.99])
    x = x.clip(lower=lo, upper=hi)
    ranks = x.rank(method="average")
    n = int(ranks.notna().sum())
    norm = stats.norm.ppf((ranks - 0.5) / n)
    mu = np.nanmean(norm)
    sd = np.nanstd(norm, ddof=1)
    if not np.isfinite(sd) or sd == 0:
        return pd.Series(0.0, index=series.index)
    return pd.Series((norm - mu) / sd, index=series.index)


def prepare_panel(
    factors_m: Dict[str, pd.DataFrame],
    ret_m: pd.DataFrame,
    feature_names: Sequence[str],
    *,
    min_stocks: int = MIN_STOCKS,
    min_coverage: float = MIN_FEATURE_COVERAGE,
) -> Tuple[List[Tuple[pd.Period, pd.Index, np.ndarray, np.ndarray]],
           List[str], List[Dict[str, Any]], Dict[str, int]]:
    """返回 [(period, stocks, Z(n×P), r(n))]，并记录 low_coverage / 小样本月份.

    收益先 dropna，再按 ``MAX_ABS_RETURN`` 屏蔽极值（逐月计数，禁止静默丢弃），
    最后才做 thin_month 判定；屏蔽可能使原本 ≥ min_stocks 的月份变薄。
    """
    periods = sorted(
        set(ret_m.index).intersection(*[set(factors_m[n].index) for n in feature_names])
    )
    records: List[Tuple[pd.Period, pd.Index, np.ndarray, np.ndarray]] = []
    warnings: List[str] = []
    dropped: List[Dict[str, Any]] = []
    extreme_counts: Dict[str, int] = {}
    for period in periods:
        r = ret_m.loc[period].dropna()
        n_before = int(len(r))
        r = r[r.abs() <= MAX_ABS_RETURN]
        n_extreme = n_before - int(len(r))
        if n_extreme:
            extreme_counts[str(period)] = n_extreme
        if len(r) < min_stocks:
            dropped.append({"period": str(period), "reason": "thin_month",
                            "n_stocks": int(len(r))})
            continue
        z_cols: Dict[str, pd.Series] = {}
        low = []
        for name in feature_names:
            f = factors_m[name].loc[period].reindex(r.index)
            coverage = float(f.notna().mean())
            if coverage < min_coverage:
                low.append(f"{name}:{coverage:.3f}")
                continue
            z_cols[name] = winsor_rank_z(f)
        if low:
            warnings.append(f"{period}: low_feature_coverage {'; '.join(low)}")
            dropped.append({"period": str(period), "reason": "low_coverage",
                            "features": low})
            continue
        z = pd.DataFrame(z_cols).fillna(0.0)
        records.append((period, r.index, z.values.astype(float), r.values.astype(float)))
    return records, warnings, dropped, extreme_counts


def panel_to_arrays(
    records: Sequence[Tuple[pd.Period, pd.Index, np.ndarray, np.ndarray]],
) -> Tuple[List[pd.Period], List[str], np.ndarray, np.ndarray]:
    periods = [rec[0] for rec in records]
    stocks = sorted({str(s) for rec in records for s in rec[1]})
    index = {s: i for i, s in enumerate(stocks)}
    n_periods = len(records)
    n_stocks = len(stocks)
    n_features = records[0][2].shape[1]
    x = np.full((n_periods, n_stocks, n_features), np.nan, dtype=float)
    r = np.full((n_periods, n_stocks), np.nan, dtype=float)
    for t, (_, names, z, ret) in enumerate(records):
        cols = [index[str(s)] for s in names]
        x[t, cols, :] = z
        r[t, cols] = ret
    return periods, stocks, x, r


def check_collinearity(
    x: np.ndarray,
    feature_names: Sequence[str],
    *,
    cond_limit: float = COND_LIMIT,
) -> Dict[str, Any]:
    """输出相关矩阵 / 条件数 / 秩；按平均绝对相关从高到低剔除冗余特征."""
    flat = x.reshape(-1, x.shape[2])
    flat = flat[np.isfinite(flat).all(axis=1)]
    if flat.shape[0] < 10:
        return {"status": "insufficient", "keep": list(range(len(feature_names))),
                "kept_features": list(feature_names),
                "dropped": [], "condition_number": None, "rank": None,
                "correlation": None}
    keep = list(range(len(feature_names)))
    dropped: List[str] = []
    # 先剔除零方差 / 非有限方差列，避免 NaN 相关在 nanmean 中被静默忽略
    variances = np.nanvar(flat, axis=0)
    keep = [
        i for i in keep
        if np.isfinite(variances[i]) and variances[i] > 0
    ]
    dropped = [feature_names[i] for i in range(len(feature_names)) if i not in keep]

    def _stats(cols: List[int]) -> Tuple[float, int]:
        sub = flat[:, cols]
        if sub.shape[1] < 2:
            return 1.0, 1
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            corr = np.corrcoef(sub, rowvar=False)
        if not np.isfinite(corr).all():
            return float("inf"), int(np.linalg.matrix_rank(sub))
        return float(np.linalg.cond(corr)), int(np.linalg.matrix_rank(corr))

    cond, rank = _stats(keep)
    while len(keep) > 1 and (cond > cond_limit or rank < len(keep)):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            corr = np.corrcoef(flat[:, keep], rowvar=False)
            off = np.abs(corr - np.eye(len(keep)))
            mean_abs = np.nanmean(off, axis=1)
        if not np.isfinite(mean_abs).any():
            # 兜底：无有效相关时按方差最小剔除（正常路径已在入口剔除零方差）
            variances = np.nanvar(flat[:, keep], axis=0)
            drop_idx = int(np.argmin(variances))
        else:
            drop_idx = int(np.nanargmax(mean_abs))
        dropped.append(feature_names[keep[drop_idx]])
        keep.pop(drop_idx)
        cond, rank = _stats(keep)
    corr_final = (np.corrcoef(flat[:, keep], rowvar=False).tolist()
                  if len(keep) > 1 else [[1.0]])
    return {
        "status": "ok",
        "keep": keep,
        "kept_features": [feature_names[i] for i in keep],
        "dropped": dropped,
        "condition_number": cond,
        "rank": rank,
        "correlation": corr_final,
    }


# ============================================================
# IPCA / PCA
# ============================================================

def _normalize(f: np.ndarray, gamma: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    """旋转归一化：Γ 列单位范数、f 列正交；不强制 f'f/T=I（与 Γ 单位范数不可同时满足）."""
    q, r = np.linalg.qr(f)
    gamma = gamma @ r.T
    scale = np.linalg.norm(gamma, axis=0)
    scale[scale == 0] = 1.0
    gamma = gamma / scale
    f = q * scale
    valid = np.isfinite(f).all(axis=1)
    signs = np.sign(f[valid][0]) if valid.any() else np.sign(f.sum(axis=0))
    signs[signs == 0] = 1.0
    return f * signs, gamma * signs


def explained_variance(
    x: np.ndarray, r: np.ndarray, f: np.ndarray, gamma: np.ndarray,
) -> float:
    """IPCA 解释方差：无截距、SST 以全局均值为基准，可为负.

    仅衡量 IPCA 预测解释力；与 PCA 的逐股去均值方差份额不可直接比较。
    """
    pred = np.einsum("tnp,pk,tk->tn", x, gamma, f)
    mask = np.isfinite(r)
    if mask.sum() < 3:
        return float("nan")
    resid = r[mask] - pred[mask]
    sst = np.sum((r[mask] - np.nanmean(r[mask])) ** 2)
    if sst <= 0:
        return float("nan")
    return float(1.0 - np.sum(resid ** 2) / sst)


def als_ipca(
    x: np.ndarray,
    r: np.ndarray,
    k: int,
    *,
    max_iter: int = 200,
    tol: float = 1e-6,
    seed: int = 0,
    n_restarts: int = 2,
) -> Dict[str, Any]:
    """IPCA ALS：r_{i,t+1}=f_{t+1}'Γ'z_{i,t}+ε；f 正交、Γ 列单位范数."""
    n_periods, _, n_features = x.shape
    if k < 1 or k > n_features:
        raise ValueError(f"K 必须在 [1, P={n_features}] 内，收到 {k}")
    best: Optional[Dict[str, Any]] = None
    for restart in range(max(1, n_restarts)):
        rng = np.random.default_rng(seed + restart)
        f = rng.normal(size=(n_periods, k))
        f, _ = np.linalg.qr(f)
        gamma = np.zeros((n_features, k), dtype=float)
        prev = -np.inf
        n_iter = 0
        ev = float("nan")
        converged = False  # 每轮 restart 重置，避免前轮 True 残留
        for n_iter in range(1, max_iter + 1):
            xtx = np.zeros((n_features * k, n_features * k), dtype=float)
            xty = np.zeros(n_features * k, dtype=float)
            for t in range(n_periods):
                mask = np.isfinite(r[t])
                if mask.sum() < k + 1:
                    continue
                z = x[t, mask, :]
                ret = r[t, mask]
                xtx += np.kron(z.T @ z, np.outer(f[t], f[t]))
                xty += np.kron(z.T @ ret, f[t])
            gamma = np.linalg.solve(
                xtx + 1e-12 * np.eye(n_features * k), xty
            ).reshape(n_features, k)
            f_new = np.zeros((n_periods, k), dtype=float)
            for t in range(n_periods):
                mask = np.isfinite(r[t])
                if mask.sum() < k + 1:
                    f_new[t] = f[t]
                    continue
                beta = x[t, mask, :] @ gamma
                f_new[t] = np.linalg.lstsq(beta, r[t, mask], rcond=None)[0]
            f, gamma = _normalize(f_new, gamma)
            ev = explained_variance(x, r, f, gamma)
            if np.isfinite(ev) and abs(ev - prev) < tol:
                converged = True
                break
            prev = ev
        candidate = {
            "k": int(k),
            "restart": int(restart),
            "n_iter": int(n_iter),
            "explained_variance": float(ev),
            "converged": bool(converged),
            "f": f,
            "gamma": gamma,
        }
        if best is None or (np.isfinite(ev) and ev > best["explained_variance"]):
            best = candidate
    assert best is not None
    return best


def pca_baseline(
    r: np.ndarray, k: int, *, min_stocks: int = MIN_STOCKS,
) -> Dict[str, Any]:
    """无条件 PCA 对照：complete-case 股票子样本（披露覆盖率与可比性口径）.

    EV = 逐股去均值后的方差份额（前 K 奇异值平方和占比）；与 IPCA EV 不可直接比较。
    """
    mask = np.isfinite(r).all(axis=0)
    n_complete = int(mask.sum())
    n_total = int(r.shape[1])
    base = {
        "k": int(k),
        "n_stocks_total": n_total,
        "n_complete": n_complete,
        "coverage": float(n_complete / n_total) if n_total else 0.0,
        "comparability": "complete_case_subset",
    }
    if n_complete < min_stocks:
        return {**base, "status": "skipped",
                "reason": "insufficient_complete_stocks"}
    rc = r[:, mask]
    rc = rc - rc.mean(axis=0, keepdims=True)
    u, s, _ = np.linalg.svd(rc, full_matrices=False)
    total = float(np.sum(s ** 2))
    if total <= 0:
        return {**base, "status": "error", "reason": "zero_variance"}
    by_factor = (s[:k] ** 2 / total).tolist()
    f = u[:, :k] * s[:k]
    return {
        **base,
        "status": "ok",
        "explained_variance": float(np.sum(by_factor)),
        "explained_variance_by_factor": by_factor,
        "f": f,
    }


def subspace_angles(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    qa, _ = np.linalg.qr(a)
    qb, _ = np.linalg.qr(b)
    s = np.linalg.svd(qa.T @ qb, compute_uv=False)
    s = np.clip(s, -1.0, 1.0)
    return np.degrees(np.arccos(s))


def _degeneracy_flag(
    angles: Optional[Sequence[float]],
    pca_status: Optional[str],
    coverage: Optional[float],
    *,
    limit: float = DEGENERATE_ANGLE_LIMIT,
) -> Tuple[Optional[bool], bool]:
    """退化判定：子空间主角度最大值 < limit；返回 (degenerate, applicable).

    不适用（PCA 不可用 / 覆盖率 <0.8 / 角度缺失）时 degenerate=None。
    注：K > 真实因子数时角度可能接近 90°，判据不适用（文档披露）。
    """
    applicable = (
        angles is not None
        and len(angles) > 0
        and pca_status == "ok"
        and coverage is not None
        and float(coverage) >= 0.8
    )
    if not applicable:
        return None, False
    return bool(float(np.max(np.asarray(angles))) < limit), True


def _procrustes(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """求正交旋转 R 使 b @ R 对齐 a（列空间同维）."""
    u, _, vt = np.linalg.svd(b.T @ a)
    return u @ vt


def half_sample_stability(
    x: np.ndarray, r: np.ndarray, k: int, *, seed: int = 0,
) -> Dict[str, Any]:
    """前后半样本载荷稳定性：Γ 子空间主角度 + Procrustes 对齐后相关系数."""
    n_periods = x.shape[0]
    mid = n_periods // 2
    if mid < 6 or n_periods - mid < 6:
        return {"status": "skipped", "reason": "insufficient_months"}
    first = als_ipca(x[:mid], r[:mid], k, seed=seed, n_restarts=1)
    second = als_ipca(x[mid:], r[mid:], k, seed=seed + 1, n_restarts=1)
    angles = subspace_angles(first["gamma"], second["gamma"])
    rot = _procrustes(first["gamma"], second["gamma"])
    aligned = second["gamma"] @ rot
    corr: List[float] = []
    for j in range(k):
        a, b = first["gamma"][:, j], aligned[:, j]
        if np.std(a) > 0 and np.std(b) > 0:
            corr.append(float(np.corrcoef(a, b)[0, 1]))
        else:
            corr.append(float("nan"))
    return {
        "status": "ok",
        "n_first": int(mid),
        "n_second": int(n_periods - mid),
        "explained_variance_first": float(first["explained_variance"]),
        "explained_variance_second": float(second["explained_variance"]),
        "explained_variance_range": [
            float(min(first["explained_variance"], second["explained_variance"])),
            float(max(first["explained_variance"], second["explained_variance"])),
        ],
        "max_subspace_angle": float(np.max(angles)),
        "subspace_angles": angles.tolist(),
        "procrustes_corr": corr,
    }


# ============================================================
# 贝叶斯先验敏感性
# ============================================================

def bayes_prior_sensitivity(
    x: np.ndarray, r: np.ndarray, tau_grid: Sequence[float] = TAU_GRID,
) -> Dict[str, Any]:
    """月频横截面回归 + 高斯先验 N(0,τ²)；σ² 用 OLS 残差 plug-in."""
    n_periods, _, n_features = x.shape
    ols_rows: List[np.ndarray] = []
    post: Dict[float, List[np.ndarray]] = {float(t): [] for t in tau_grid}
    for t in range(n_periods):
        mask = np.isfinite(r[t])
        if mask.sum() < n_features + 2:
            continue
        z = x[t, mask, :]
        ret = r[t, mask]
        z = z - z.mean(axis=0, keepdims=True)
        ret = ret - ret.mean()
        xtx = z.T @ z
        xty = z.T @ ret
        try:
            beta = np.linalg.solve(xtx + 1e-12 * np.eye(n_features), xty)
        except np.linalg.LinAlgError:
            continue
        resid = ret - z @ beta
        dof = int(mask.sum()) - n_features - 1
        if dof <= 0:
            continue
        sigma2 = float(resid @ resid / dof)
        if not np.isfinite(sigma2) or sigma2 <= 0:
            continue
        ols_rows.append(beta)
        for tau in post:
            a = xtx / sigma2 + np.eye(n_features) / (tau * tau)
            b = xty / sigma2
            post[tau].append(np.linalg.solve(a, b))
    if not ols_rows:
        return {"status": "insufficient"}
    ols = np.vstack(ols_rows)
    ols_mean = ols.mean(axis=0)
    out: Dict[str, Any] = {
        "status": "ok",
        "n_periods": int(ols.shape[0]),
        "n_features": int(n_features),
        "ols_mean": ols_mean.tolist(),
        "ols_sd": ols.std(axis=0, ddof=1).tolist(),
        "tau_grid": [float(t) for t in post],
    }
    for tau, rows in post.items():
        if not rows:
            continue
        arr = np.vstack(rows)
        mean = arr.mean(axis=0)
        l2 = float(np.linalg.norm(mean - ols_mean))
        ols_norm = float(np.linalg.norm(ols_mean))
        l2_ratio = float(np.linalg.norm(mean) / ols_norm) if ols_norm > 0 else None
        sign_stability = float(np.mean(np.sign(arr) == np.sign(mean)))
        out[f"tau_{tau:g}"] = {
            "posterior_mean": mean.tolist(),
            "posterior_sd": arr.std(axis=0, ddof=1).tolist(),
            "l2_distance_to_ols": l2,
            "l2_ratio_to_ols": l2_ratio,
            "sign_stability": sign_stability,
        }
    return out


# ============================================================
# 披露 / 输出
# ============================================================

def build_disclosure(
    construction_id: str,
    n_months: int,
    n_stocks: int,
    start: str,
    end: str,
    mask_applied: bool,
    mask_counts: Optional[Dict[str, Dict[str, int]]],
    *,
    features: Optional[Sequence[str]] = None,
) -> Dict[str, Any]:
    return {
        "causal_claim": "none",
        "pit_status": "masked_pre_listing" if mask_applied else "not_supported",
        "industry_control": "not_applied",
        "style_control": "not_applied",
        "construction_id": construction_id,
        "premium_stage": "monthly_next_return",
        "evidence_level": "research",
        "pricing_claim": "none",
        "features": list(features) if features is not None else None,
        "data_window": {
            "start": start, "end": end,
            "n_months": int(n_months), "n_stocks": int(n_stocks),
        },
        "mask_counts": mask_counts,
        "text": DISCLOSURE_TEXT,
    }


def _jsonable(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {str(k): _jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_jsonable(v) for v in obj]
    if isinstance(obj, np.bool_):
        return bool(obj)
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating,)):
        value = float(obj)
        return value if np.isfinite(value) else None
    if isinstance(obj, np.ndarray):
        return obj.tolist()
    if isinstance(obj, pd.Period):
        return str(obj)
    if isinstance(obj, pd.Timestamp):
        return obj.isoformat()
    if isinstance(obj, float):
        return obj if np.isfinite(obj) else None
    return obj


def _fmt(value: Any, digits: int = 4) -> str:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return "-"
    return f"{number:.{digits}f}" if np.isfinite(number) else "-"


def render_markdown(result: Dict[str, Any]) -> str:
    lines = [
        "# P-030 Stage B — IPCA / 贝叶斯收缩研究",
        "",
        f"- 生成时间: {result['meta']['generated_at']}",
        f"- 工具: {TOOL} v{VERSION}",
        f"- 窗口: {result['meta']['start']} ~ {result['meta']['end']}",
        f"- 披露: {result['disclosure']['text']}",
        "",
        "## IPCA（每特征集 × K）",
        "",
        "| 特征集 | K | 解释方差 | 迭代 | PCA 解释方差 | 子空间主角度(°) | 前后半样本载荷主角度(°) | 退化标记 |",
        "|---|---:|---:|---:|---:|---|---|---|",
    ]
    for key, item in result["ipca"].items():
        pca = result["pca"].get(key, {})
        angles = item.get("angles_vs_pca")
        angle_text = "-" if angles is None else ", ".join(f"{a:.1f}" for a in angles)
        stability = item.get("stability", {})
        stab_text = (
            f"{stability['max_subspace_angle']:.1f}"
            if stability.get("status") == "ok" else "-"
        )
        degenerate = item.get("ipca_degenerates_to_pca")
        degenerate_text = "-" if degenerate is None else ("yes" if degenerate else "no")
        lines.append(
            f"| {item['feature_set']} | {item['k']} | "
            f"{_fmt(item['explained_variance'])} | {item['n_iter']} | "
            f"{_fmt(pca.get('explained_variance'))} | {angle_text} | "
            f"{stab_text} | {degenerate_text} |"
        )
    lines += ["", "## 贝叶斯先验敏感性（FS-A）", "",
              "| τ | 后验均值→OLS 的 L2 距离 | L2 范数比 | 符号稳定率 |",
              "|---:|---:|---:|---:|"]
    bayes = result.get("bayes", {})
    for tau in bayes.get("tau_grid", []):
        item = bayes.get(f"tau_{tau:g}", {})
        if item:
            lines.append(
                f"| {tau:g} | {_fmt(item['l2_distance_to_ols'], 6)} | "
                f"{_fmt(item.get('l2_ratio_to_ols'))} | "
                f"{_fmt(item['sign_stability'], 3)} |"
            )
    lines += ["", "## 披露", "", f"- {result['disclosure']['text']}",
              f"- construction_id: {result['disclosure']['construction_id']}",
              f"- pit_status: {result['disclosure']['pit_status']}"]
    if result.get("warnings"):
        lines += ["", "## 警告", ""] + [f"- {w}" for w in result["warnings"]]
    return "\n".join(lines) + "\n"


# ============================================================
# 主流程
# ============================================================

def run(config: Dict[str, Any]) -> Tuple[Dict[str, Any], int]:
    for key in ("factor_root", "price_path", "adj_path", "amount_path"):
        if not Path(config[key]).exists():
            return {"status": "input_missing", "missing": key}, 2
    list_date_path = config.get("list_date_path")
    if list_date_path and not Path(list_date_path).exists():
        return {"status": "input_missing", "missing": "list_date_path"}, 2

    start = pd.Timestamp(config.get("start", "2020-01-02"))
    end = pd.Timestamp(config.get("end", "2026-01-15"))
    k_max = int(config.get("k_max", 3))
    if k_max < 1:
        return {"status": "invalid_k_max", "k_max": k_max}, 2
    seed = int(config.get("bootstrap_seed", 20261209))
    mask_applied = bool(config.get("mask_pre_listing", False))

    try:
        raw_factors = load_factors(Path(config["factor_root"]), FS_A)
        close, adj, amount, list_date = load_market(
            Path(config["price_path"]), Path(config["adj_path"]),
            Path(config["amount_path"]),
            Path(list_date_path) if list_date_path else None,
        )
    except FileNotFoundError as exc:
        return {"status": "input_missing", "missing": str(exc)}, 2
    except ValueError as exc:
        return {"status": "input_invalid", "detail": str(exc)}, 2
    adj_price = close * adj
    raw_factors.update(build_price_factors(adj_price, amount))
    raw_factors = {k: v.loc[(v.index >= start) & (v.index <= end)] for k, v in raw_factors.items()}
    adj_price = adj_price.loc[(adj_price.index >= start) & (adj_price.index <= end)]

    mask_counts = None
    if mask_applied:
        if list_date is None:
            return {"status": "input_missing", "missing": "list_date_path"}, 2
        raw_factors, mask_counts = mask_pre_listing(raw_factors, list_date)

    factors_m = {k: month_end_last(v) for k, v in raw_factors.items()}
    price_m = month_end_last(adj_price)
    ret_m = monthly_returns(price_m)
    windows = available_windows(raw_factors)

    result: Dict[str, Any] = {
        "meta": {
            "tool": TOOL, "version": VERSION,
            "generated_at": datetime.now().isoformat(timespec="seconds"),
            "start": str(start.date()), "end": str(end.date()),
            "k_max": k_max, "seed": seed,
            "mask_pre_listing": mask_applied,
            "dropped_months": {},
            "collinearity": {},
            "extreme_returns": {},
        },
        "ipca": {}, "pca": {}, "bayes": {},
        "disclosure": {}, "warnings": [], "available_windows": windows,
    }
    any_enough = False
    for fs_name, names in (("FS-A", FS_A), ("FS-B", FS_A + PRICE_FACTORS)):
        records, warn, dropped, extreme = prepare_panel(factors_m, ret_m, names)
        result["warnings"].extend([f"{fs_name}: {w}" for w in warn])
        result["meta"]["dropped_months"][fs_name] = dropped
        if extreme:
            result["meta"]["extreme_returns"][fs_name] = {
                "total": int(sum(extreme.values())),
                "by_month": extreme,
            }
            result["warnings"].append(
                f"{fs_name}: extreme_returns={sum(extreme.values())}"
            )
        if len(records) < MIN_MONTHS:
            result["warnings"].append(
                f"{fs_name}: months={len(records)} < {MIN_MONTHS} -> skipped"
            )
            continue
        periods, stocks, x, r = panel_to_arrays(records)
        avg_stocks = float(np.mean([np.isfinite(rec[3]).sum() for rec in records]))
        any_enough = True
        coll = check_collinearity(x, names)
        result["warnings"].extend(
            [f"{fs_name}: dropped_collinear={coll['dropped']}"] if coll["dropped"] else []
        )
        result["meta"]["collinearity"][fs_name] = {
            "condition_number": coll["condition_number"],
            "rank": coll["rank"],
            "dropped": coll["dropped"],
            "correlation": coll["correlation"],
        }
        keep = coll["keep"]
        x = x[:, :, keep]
        kept_names = [names[i] for i in keep]
        construction_id = (
            f"{fs_name}:converted_6:winsor_rank_z" if fs_name == "FS-A"
            else f"{fs_name}:converted_6+price_4:winsor_rank_z"
        )
        for k in range(1, min(k_max, len(kept_names)) + 1):
            try:
                ipca = als_ipca(x, r, k, seed=seed)
            except ValueError as exc:
                result["warnings"].append(f"{fs_name}:K{k}: {exc}")
                continue
            pca = pca_baseline(r, k)
            angles = None
            if pca.get("status") == "ok":
                angles = subspace_angles(ipca["f"], pca["f"]).tolist()
            ipca_ev = float(ipca["explained_variance"])
            pca_ev = pca.get("explained_variance")
            degenerate, degeneracy_applicable = _degeneracy_flag(
                angles, pca.get("status"), pca.get("coverage")
            )
            key = f"{fs_name}:K{k}"
            result["ipca"][key] = {
                "feature_set": fs_name,
                "features": kept_names,
                "k": int(k),
                "n_months": len(periods),
                "n_stocks": len(stocks),
                "explained_variance": ipca_ev,
                "n_iter": int(ipca["n_iter"]),
                "converged": bool(ipca["converged"]),
                "angles_vs_pca": angles,
                "ipca_degenerates_to_pca": degenerate,
                "degeneracy_rule": "subspace_angle_lt_15deg",
                "degeneracy_applicable": bool(degeneracy_applicable),
                "stability": half_sample_stability(x, r, k, seed=seed + k),
                "collinearity": {
                    "condition_number": coll["condition_number"],
                    "rank": coll["rank"],
                },
            }
            result["pca"][key] = {
                "feature_set": fs_name,
                "k": int(k),
                "status": pca.get("status"),
                "n_complete": pca.get("n_complete"),
                "n_stocks_total": pca.get("n_stocks_total"),
                "coverage": pca.get("coverage"),
                "comparability": pca.get("comparability"),
                "explained_variance": pca_ev,
                "explained_variance_by_factor": pca.get("explained_variance_by_factor"),
            }
        if fs_name == "FS-A":
            result["bayes"] = bayes_prior_sensitivity(x, r)
        disclosure = build_disclosure(
            construction_id, len(periods), int(round(avg_stocks)),
            str(start.date()), str(end.date()), mask_applied, mask_counts,
            features=kept_names,
        )
        if not result["disclosure"]:
            result["disclosure"] = disclosure
        result["disclosure"].setdefault("by_feature_set", {})[fs_name] = dict(disclosure)
    if not any_enough:
        return {"status": "insufficient_data", "warnings": result["warnings"]}, 3
    if "text" not in result["disclosure"]:
        result["disclosure"] = build_disclosure(
            "FS-A:converted_6:winsor_rank_z", 0, 0,
            str(start.date()), str(end.date()), mask_applied, mask_counts,
        )
    return result, 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="P-030 Stage B IPCA / 贝叶斯研究")
    parser.add_argument("--factor-root", default=r"E:\Ashare_data\_converted")
    parser.add_argument("--price-path", default=r"E:\Ashare_data\market_data\stock_close.pkl")
    parser.add_argument("--adj-path", default=r"E:\Ashare_data\market_data\stock_adj.pkl")
    parser.add_argument("--amount-path", default=r"E:\Ashare_data\market_data\stock_amount.pkl")
    parser.add_argument("--list-date-path", default=r"E:\Ashare_data\market_data\list_date_df.pkl")
    parser.add_argument("--start", default="2020-01-02")
    parser.add_argument("--end", default="2026-01-15")
    parser.add_argument("--k-max", type=int, default=3)
    parser.add_argument("--bootstrap-seed", type=int, default=20261209)
    parser.add_argument("--output-json", default="out/p030_research.json")
    parser.add_argument("--output-md", default="out/p030_research.md")
    parser.add_argument("--mask-pre-listing", action="store_true")
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    config = vars(args)
    try:
        result, code = run(config)
    except Exception as exc:  # noqa: BLE001 - CLI 统一退出码 4
        print(f"[p030] computation failed: {exc}", file=sys.stderr)
        return 4
    payload = _jsonable(result)
    if code == 0:
        json_path = Path(args.output_json)
        md_path = Path(args.output_md)
        json_path.parent.mkdir(parents=True, exist_ok=True)
        md_path.parent.mkdir(parents=True, exist_ok=True)
        json_path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        md_path.write_text(render_markdown(result), encoding="utf-8")
        print(f"[p030] status=ok exit=0 json={json_path}")
    else:
        print(
            f"[p030] status={result.get('status', 'unknown')} exit={code} "
            "(no artifact written)",
            file=sys.stderr,
        )
    return code


if __name__ == "__main__":
    raise SystemExit(main())
