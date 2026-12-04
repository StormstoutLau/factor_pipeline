# -*- coding: utf-8 -*-
"""P-044 信号-收益对齐纯函数与契约。

把「信号时点 -> 成交时点 -> 收益窗口」的对齐逻辑从 engine 中剥离，
保证可单测、无 I/O、无 pandas 依赖（输入 numpy）。

三种口径（DESIGN P-044 D1/D2）：
  - same_close（legacy/A）：signal t -> close[t] -> close[t+1]
  - next_open（B1）：signal t -> open[t+1] -> open[t+2]
  - next_close（C）：signal t -> close[t+1] -> close[t+2]

`compute_ic_series` 的约定是 `returns[:, t+1]` 对应 `factor[:, t]`，
因此列 0 恒为 NaN；next_open / next_close 的末端列（T-1）无完整持有期，
同样为 NaN（有意为之，不参与任何指标）。
"""

from __future__ import annotations

from typing import Any, Dict, Optional, Tuple

import numpy as np

EXECUTION_TIMINGS = ("same_close", "next_open", "next_close")
LEGACY_TIMING = "same_close"
DEFAULT_TIMING = "auto"


class AlignmentUnavailableError(ValueError):
    """请求 next_open 但缺少可用 open 面板，或面板形状不符。"""


class PITViolationError(ValueError):
    """factor_availability 与 execution_timing 违反 P1 契约。"""


# 各口径的元数据（DESIGN D7 / IMPL §3.1）
_TIMING_META: Dict[str, Dict[str, str]] = {
    "same_close": {
        "signal_time": "close_t",
        "execution_time": "close_t",
        "return_start": "close_t",
        "return_window": "close_t->close_t+1",
        "price_basis": "close",
    },
    "next_open": {
        "signal_time": "close_t",
        "execution_time": "open_t+1",
        "return_start": "open_t+1",
        "return_window": "open_t+1->open_t+2",
        "price_basis": "open",
    },
    "next_close": {
        "signal_time": "close_t",
        "execution_time": "close_t+1",
        "return_start": "close_t+1",
        "return_window": "close_t+1->close_t+2",
        "price_basis": "close",
    },
}

_TURNOVER_META: Dict[str, Tuple[str, str]] = {
    "same_close": ("trade_date", "close_t"),
    "next_open": ("signal_date", "open_t+1"),
    "next_close": ("signal_date", "close_t+1"),
}

_LEGACY_TURNOVER_NOTE = (
    "turnover 元素 k 对应成交 k+1，与信号 t 差一日（same_close legacy）"
)


def _validate_timing(timing: str) -> str:
    if timing not in EXECUTION_TIMINGS:
        raise ValueError(
            "execution_timing 非法: %r；合法值: %s"
            % (timing, ", ".join(EXECUTION_TIMINGS)))
    return timing


def _safe_ratio(numer: np.ndarray, denom: np.ndarray) -> np.ndarray:
    """逐元素 numer/denom - 1；非有限或分母近零 -> NaN。"""
    numer = np.asarray(numer, dtype=float)
    denom = np.asarray(denom, dtype=float)
    if numer.shape != denom.shape:
        raise ValueError(
            "收益分子/分母形状不一致: %r vs %r" % (numer.shape, denom.shape))
    out = np.full(numer.shape, np.nan, dtype=float)
    with np.errstate(invalid="ignore", divide="ignore"):
        # P-044 P-2：布尔掩码 + where 就地除（避免花式索引的 3 份临时分配）
        valid = np.isfinite(numer)
        valid &= np.isfinite(denom)
        valid &= (denom > 1e-12) | (denom < -1e-12)
        np.divide(numer, denom, out=out, where=valid)
        out -= 1.0
    return out


def resolve_timing(
    timing: str,
    *,
    tradability_policy=None,
    has_open: bool = False,
) -> str:
    """解析 execution_timing；`auto` 按优先级落到具体口径。

    优先级：显式非 auto 值 > tradability policy.execute_at >
    （has_open ? next_open : same_close）。
    """
    if timing not in (DEFAULT_TIMING,) + EXECUTION_TIMINGS:
        raise ValueError(
            "execution_timing 非法: %r；合法值: auto, %s"
            % (timing, ", ".join(EXECUTION_TIMINGS)))
    if timing != DEFAULT_TIMING:
        return timing
    if tradability_policy is not None:
        return _validate_timing(getattr(tradability_policy, "execute_at", None))
    return "next_open" if has_open else "same_close"


def build_aligned_returns(
    close: np.ndarray,
    open_: Optional[np.ndarray],
    timing: str,
) -> Tuple[np.ndarray, Dict[str, Any]]:
    """构造 engine 指标族使用的 (T, N) 收益矩阵。

    Args:
        close: (T, N) 收盘价；next_open 下仅用于形状校验，不参与收益计算。
        open_: (T, N) 开盘价；timing="next_open" 时必需。
        timing: "same_close" | "next_open" | "next_close"。

    Returns:
        (returns, meta)；meta 含 signal_time / execution_time /
        return_start / return_window / price_basis。
    """
    _validate_timing(timing)
    close_arr = np.asarray(close, dtype=float)
    if close_arr.ndim != 2:
        raise ValueError("close 必须是二维 (T, N) 数组")

    n_dates = close_arr.shape[0]
    # P-044 P-2：按块直填（仅边界行写 NaN，省一次全幅 NaN 初始化）
    returns = np.empty(close_arr.shape, dtype=float)

    if timing == "same_close":
        if n_dates > 0:
            returns[0] = np.nan
        if n_dates > 1:
            returns[1:] = _safe_ratio(close_arr[1:], close_arr[:-1])
    elif timing == "next_open":
        if open_ is None:
            raise AlignmentUnavailableError(
                "next_open 需要 open 面板：请提供 open_prices 或启用 tradability")
        open_arr = np.asarray(open_, dtype=float)
        if open_arr.shape != close_arr.shape:
            raise AlignmentUnavailableError(
                "open 面板形状不匹配: 期望 %r，实际 %r"
                % (close_arr.shape, open_arr.shape))
        if n_dates > 0:
            returns[0] = np.nan
            returns[-1] = np.nan
        if n_dates > 2:
            returns[1:n_dates - 1] = _safe_ratio(
                open_arr[2:], open_arr[1:-1])
    else:  # next_close
        if n_dates > 0:
            returns[0] = np.nan
            returns[-1] = np.nan
        if n_dates > 2:
            returns[1:n_dates - 1] = _safe_ratio(
                close_arr[2:], close_arr[1:-1])

    return returns, dict(_TIMING_META[timing])


def align_turnover(
    turnover: np.ndarray,
    timing: str,
) -> Tuple[np.ndarray, str, str]:
    """按口径映射 turnover 索引。

    Returns:
        (aligned, turnover_index, turnover_timing)
        same_close：原样返回（legacy 成交日索引，长度 T-1）；
        next_open / next_close：前置不变、末端补 NaN（长度 T，信号日索引）。
    """
    _validate_timing(timing)
    to = np.asarray(turnover, dtype=float).ravel()
    index, t_timing = _TURNOVER_META[timing]
    if timing == LEGACY_TIMING:
        return to.copy(), index, t_timing
    out = np.full(to.size + 1, np.nan, dtype=float)
    out[:-1] = to
    return out, index, t_timing


def validate_pit(
    timing: str,
    factor_availability: Optional[str],
    factor_lag_days: int,
) -> str:
    """校验 PIT 契约，返回 pit_status（DESIGN D3）。"""
    _validate_timing(timing)
    if not isinstance(factor_lag_days, int) or factor_lag_days < 0:
        raise ValueError(
            "factor_lag_days 必须为非负整数（实际 %r）" % (factor_lag_days,))
    if factor_lag_days > 0:
        raise ValueError(
            "factor_lag_days > 0 本批不支持；滞后声明延后至 P-041")
    if factor_availability not in (None, "before_close", "close"):
        raise ValueError(
            "factor_availability 非法: %r；合法值: None, before_close, close"
            % (factor_availability,))
    if timing == LEGACY_TIMING:
        if factor_availability == "close":
            raise PITViolationError(
                "factor_availability='close' 不能与 same_close 组合："
                "收盘信号不能以同一收盘成交（P1 契约）")
        if factor_availability == "before_close":
            return "declared_before_close"
        return "assumed_before_close"
    return "declared_ok" if factor_availability is not None else "unknown"


def build_alignment_info(
    timing: str,
    *,
    factor_availability: Optional[str],
    pit_status: str,
    tradability_timing: Optional[str] = None,
    tradability_price_basis: Optional[str] = None,
    turnover_index: str,
    notes: Optional[str] = None,
) -> Dict[str, Any]:
    """构造 13 字段 alignment 块（DESIGN D7）。"""
    _validate_timing(timing)
    meta = _TIMING_META[timing]
    price_basis = meta["price_basis"]
    if notes is None:
        notes = _LEGACY_TURNOVER_NOTE if timing == LEGACY_TIMING else ""
    consistent = (
        tradability_timing is None
        or (tradability_timing == timing
            and tradability_price_basis == price_basis)
    )
    return {
        "execution_timing": timing,
        "signal_time": meta["signal_time"],
        "execution_time": meta["execution_time"],
        "return_start": meta["return_start"],
        "return_window": meta["return_window"],
        "price_basis": price_basis,
        "tradability_price_basis": tradability_price_basis,
        "turnover_timing": _TURNOVER_META[timing][1],
        "turnover_index": turnover_index,
        "factor_availability": (factor_availability
                                if factor_availability is not None
                                else "unknown"),
        "pit_status": pit_status,
        "consistent": bool(consistent),
        "notes": notes,
    }


def compute_overnight_gap(
    close: np.ndarray,
    open_: np.ndarray,
) -> np.ndarray:
    """隔夜缺口 gap_t = open[t+1]/close[t] - 1，形状 (T-1, N)。"""
    close_arr = np.asarray(close, dtype=float)
    open_arr = np.asarray(open_, dtype=float)
    if close_arr.ndim != 2 or open_arr.shape != close_arr.shape:
        raise ValueError(
            "close/open 形状必须一致且为二维: %r vs %r"
            % (close_arr.shape, open_arr.shape))
    if close_arr.shape[0] < 2:
        return np.full((0, close_arr.shape[1]), np.nan, dtype=float)
    return _safe_ratio(open_arr[1:], close_arr[:-1])


def _average_rank(values: np.ndarray) -> np.ndarray:
    """平均秩（ties 取平均），不依赖 scipy。"""
    n = values.size
    order = np.argsort(values, kind="mergesort")
    sorted_vals = values[order]
    ranks = np.empty(n, dtype=float)
    i = 0
    while i < n:
        j = i
        while j + 1 < n and sorted_vals[j + 1] == sorted_vals[i]:
            j += 1
        ranks[order[i:j + 1]] = (i + j) / 2.0 + 1.0
        i = j + 1
    return ranks


def _spearman(a: np.ndarray, b: np.ndarray) -> float:
    ra = _average_rank(a)
    rb = _average_rank(b)
    ra = ra - ra.mean()
    rb = rb - rb.mean()
    denom = np.sqrt(float((ra * ra).sum()) * float((rb * rb).sum()))
    if denom <= 1e-12:
        return float("nan")
    return float((ra * rb).sum() / denom)


def summarize_overnight_gap(
    gap: np.ndarray,
    ls_returns: np.ndarray,
) -> Dict[str, float]:
    """聚合隔夜缺口：mean / std / 与多空收益的秩相关。

    有效配对 < 3 时 rank_corr_ls 为 NaN；不抛异常。
    """
    gap_arr = np.asarray(gap, dtype=float)
    if gap_arr.ndim != 2:
        raise ValueError("gap 必须是二维 (T-1, N) 数组")
    with np.errstate(invalid="ignore"):
        finite_cells = int(np.count_nonzero(np.isfinite(gap_arr)))
        mean = (float(np.nanmean(gap_arr)) if finite_cells
                else float("nan"))
        std = float(np.nanstd(gap_arr)) if finite_cells else float("nan")

    if gap_arr.shape[0] == 0:
        return {"mean": mean, "std": std, "rank_corr_ls": float("nan")}

    with np.errstate(invalid="ignore"):
        gap_daily = np.full(gap_arr.shape[0], np.nan, dtype=float)
        has_cell = np.isfinite(gap_arr).any(axis=1)
        if has_cell.any():
            gap_daily[has_cell] = np.nanmean(gap_arr[has_cell], axis=1)
    ls = np.asarray(ls_returns, dtype=float).ravel()
    n = min(gap_daily.size, ls.size)
    if n == 0:
        return {"mean": mean, "std": std, "rank_corr_ls": float("nan")}
    gap_daily = gap_daily[:n]
    ls = ls[:n]
    valid = np.isfinite(gap_daily) & np.isfinite(ls)
    if int(np.count_nonzero(valid)) < 3:
        corr = float("nan")
    else:
        corr = _spearman(gap_daily[valid], ls[valid])
    return {"mean": mean, "std": std, "rank_corr_ls": corr}
