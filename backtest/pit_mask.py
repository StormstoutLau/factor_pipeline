# -*- coding: utf-8 -*-
"""上市前记录掩码 — PIT 数据侧修复（P-048 Stage B）。

post-load 纯函数：在缓存读取之后按 ``list_date`` 掩码 ``date < list_date``
的因子取值。默认关闭，不修改源数据，不接入 ``fit/transform`` 或生产默认路径。

方向约定：``index=交易日, columns=股票代码``（与 ``_converted`` 面板 /
``data_contract._pit_checks`` / ``engine.factor_data`` 一致）。DuckDB
``FactorPivotAdapter.get_pivoted`` 输出为 ``index=stock_code,
columns=trade_date``，调用方必须先转置；方向不符时本模块显式报错。
"""

from __future__ import annotations

import logging
from typing import Any, Dict, Mapping, Optional, Tuple

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

MASK_RULE = "date_lt_list_date"

PIT_STATUS_NOT_SUPPORTED = "not_supported"
PIT_STATUS_MASKED_PRE_LISTING = "masked_pre_listing"
PIT_STATUS_UNKNOWN = "unknown"

PIT_DISCLOSURE = {
    PIT_STATUS_NOT_SUPPORTED: (
        "未做上市前记录掩码；provenance 已披露；无公告日 / 修订日 / 历史成分 / "
        "退市覆盖，PIT 为 not_supported。"
    ),
    PIT_STATUS_MASKED_PRE_LISTING: (
        "上市前记录已按 list_date 掩码（opt-in，口径 date < list_date，"
        "不含上市后成熟期）；provenance 已披露；无公告日 / 修订日 / 历史成分 / "
        "退市覆盖，PIT 仍为 not_supported。"
    ),
    PIT_STATUS_UNKNOWN: (
        "provenance 或 list_date 不可得（见状态集），PIT 为 unknown；"
        "不得据此推断无前视。"
    ),
}


def disclosure_text(pit_status: str) -> str:
    """返回 ``pit_status`` 对应的分态披露文案。

    三态文案互不混用；非法状态显式报错，禁止用单一文案覆盖三态。
    """
    try:
        return PIT_DISCLOSURE[pit_status]
    except KeyError as exc:
        raise ValueError(
            f"未知 pit_status: {pit_status!r}；"
            f"可选值: {sorted(PIT_DISCLOSURE)}"
        ) from exc


def apply_pre_listing_mask(
    frames: Mapping[str, pd.DataFrame],
    list_date: Optional[pd.Series],
    *,
    enabled: bool = False,
) -> Tuple[Dict[str, pd.DataFrame], Dict[str, Any]]:
    """按 ``list_date`` 掩码上市前记录（``date < list_date``）。

    Args:
        frames: ``{factor_name: DataFrame(index=dates, columns=stocks)}``。
        list_date: ``Series(index=stocks, values=上市日)``；缺失按预注册策略处理。
        enabled: 默认 ``False`` —— 不校验、不复制、原值返回。

    Returns:
        ``(masked_frames, stats)``。``stats`` 含每因子 before/after/
        masked_cells、两类缺失计数、``mask_rule`` 与 ``warnings``。

    Raises:
        ValueError: ``enabled=True`` 且 ``list_date`` 为 None/空 Series；
            或 panel 方向不符合 ``index=dates, columns=stocks``。
    """
    if not enabled:
        return dict(frames), _disabled_stats(frames)

    if list_date is None:
        raise ValueError("list_date 为 None：调用方必须显式传入上市日")
    if not isinstance(list_date, pd.Series):
        raise TypeError(
            f"list_date 必须为 pd.Series，实际为 {type(list_date).__name__}"
        )
    if list_date.empty:
        raise ValueError("list_date 为空 Series：调用方必须显式传入上市日")

    lookup = _build_list_date_lookup(list_date)
    masked_frames: Dict[str, pd.DataFrame] = {}
    factor_stats: Dict[str, Dict[str, Any]] = {}
    warnings = []

    for name, frame in frames.items():
        _validate_panel_direction(name, frame)
        masked, stats = _mask_frame(frame, lookup)
        masked_frames[name] = masked
        factor_stats[str(name)] = stats
        if stats["unmasked_missing_list_date"]:
            warnings.append(
                f"{name}: {stats['unmasked_missing_list_date']} 只股票缺 "
                f"list_date（未掩码）: {stats['missing_list_date_stocks']}"
            )
        if stats["unmasked_nat_list_date"]:
            warnings.append(
                f"{name}: {stats['unmasked_nat_list_date']} 只股票 list_date "
                f"为 NaT（未掩码）: {stats['nat_list_date_stocks']}"
            )

    for message in warnings:
        logger.warning("[PIT_MASK] %s", message)

    return masked_frames, {
        "enabled": True,
        "mask_rule": MASK_RULE,
        "factors": factor_stats,
        "warnings": warnings,
    }


def _disabled_stats(frames: Mapping[str, pd.DataFrame]) -> Dict[str, Any]:
    """默认关闭时的统计：before == after，masked_cells == 0。"""
    factors: Dict[str, Dict[str, Any]] = {}
    for name, frame in frames.items():
        before = _count_notna(frame)
        factors[str(name)] = {
            "before": before,
            "after": before,
            "masked_cells": 0,
            "unmasked_missing_list_date": 0,
            "unmasked_nat_list_date": 0,
            "missing_list_date_stocks": [],
            "nat_list_date_stocks": [],
        }
    return {
        "enabled": False,
        "mask_rule": MASK_RULE,
        "factors": factors,
        "warnings": [],
    }


def _build_list_date_lookup(list_date: pd.Series) -> Dict[str, Any]:
    """索引统一 ``str()`` 归一化；NaT 保留为 ``pd.NaT``。"""
    lookup: Dict[str, Any] = {}
    for key, value in list_date.items():
        if pd.isna(value):
            lookup[str(key)] = pd.NaT
        else:
            lookup[str(key)] = pd.Timestamp(value)
    return lookup


def _validate_panel_direction(name: str, frame: pd.DataFrame) -> None:
    """校验 panel 为 ``index=dates, columns=stocks``；不做日期样猜测。"""
    if frame.empty:
        return
    if not isinstance(frame.index, pd.DatetimeIndex):
        raise ValueError(
            f"{name}: panel 方向不符 —— 需要 index=交易日、columns=股票代码；"
            f"实际 index 类型 {type(frame.index).__name__}。"
            "DuckDB pivoted 输出（index=stock_code）请先转置。"
        )
    if isinstance(frame.columns, pd.DatetimeIndex) or pd.api.types.is_datetime64_any_dtype(
        frame.columns
    ):
        raise ValueError(
            f"{name}: panel 方向不符 —— columns 必须是股票代码，实际为日期类型。"
            "DuckDB pivoted 输出请先转置。"
        )


def _mask_frame(
    frame: pd.DataFrame,
    lookup: Dict[str, Any],
) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """对单个因子面板执行掩码，返回副本与计数。"""
    values = frame.to_numpy(copy=True)
    if not np.issubdtype(values.dtype, np.floating):
        values = values.astype("float64")

    before = int(np.count_nonzero(~pd.isna(values)))
    dates = pd.DatetimeIndex(frame.index)
    missing_stocks = []
    nat_stocks = []

    for position, stock in enumerate(frame.columns):
        stock_key = str(stock)
        listed = lookup.get(stock_key)
        if listed is None:
            missing_stocks.append(stock_key)
            continue
        if pd.isna(listed):
            nat_stocks.append(stock_key)
            continue
        values[dates < listed, position] = np.nan

    after = int(np.count_nonzero(~pd.isna(values)))
    masked = pd.DataFrame(values, index=frame.index, columns=frame.columns)
    return masked, {
        "before": before,
        "after": after,
        "masked_cells": before - after,
        "unmasked_missing_list_date": len(missing_stocks),
        "unmasked_nat_list_date": len(nat_stocks),
        "missing_list_date_stocks": missing_stocks,
        "nat_list_date_stocks": nat_stocks,
    }


def _count_notna(frame: pd.DataFrame) -> int:
    """非空单元格计数（默认关闭路径）。"""
    return int(np.count_nonzero(~pd.isna(frame.to_numpy())))
