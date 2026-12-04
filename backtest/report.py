# -*- coding: utf-8 -*-
"""P-040 回测假设披露链 — 报告层。

由 ``FactorBacktestEngine`` 的结果构造 5 键 ``assumptions`` 区块，并在汇总为
``BacktestReport`` 时再次校验；缺键/枚举越界即抛 ``AssumptionDisclosureError``。

本模块只依赖标准库与 numpy，**不 import ``backtest.engine``**（INV-8 单向依赖）。
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from importlib import metadata
from typing import Any, Dict, Mapping, Optional, Tuple

import numpy as np

# 必需键：缺失即视为实现缺陷
REQUIRED_ASSUMPTION_KEYS: Tuple[str, ...] = (
    "price_basis",
    "return_price_basis",
    "turnover_basis",
    "short_leg_unmodeled",
    "cost_model",
)

# 枚举词表（DESIGN §6）；short_leg_unmodeled 为布尔，校验前先判 isinstance
ASSUMPTION_KEY_VALUES: Dict[str, Tuple[Any, ...]] = {
    "price_basis": ("raw_close", "raw_adj_ref", "high_low", "unspecified"),
    "return_price_basis": ("close", "open"),
    "turnover_basis": ("effective_long_only", "raw_positions"),
    "short_leg_unmodeled": (True, False),
    "cost_model": ("tradability_detailed", "shell_flat_bps", "none"),
}

# 报告摘要只保留可 JSON 序列化的标量字段（数组类丢弃）
_SUMMARY_SCALAR_KEYS: Tuple[str, ...] = (
    "rank_icir", "pearson_icir", "hit_rate", "turnover", "ic_decay", "spread",
)


class AssumptionDisclosureError(ValueError):
    """回测结果缺少必需 assumptions 键，或值不在词表内。"""


def _pkg_version() -> str:
    try:
        return metadata.version("factor-pipeline")
    except metadata.PackageNotFoundError:
        return "unknown"


def build_assumptions(
    *,
    tradability_block: Optional[Mapping[str, Any]],
    alignment: Mapping[str, Any],
    cost_model: str = "none",
) -> Dict[str, Any]:
    """由 tradability 子块与 alignment 构造 5 键 assumptions（DESIGN D4）。"""
    if tradability_block is None:
        assumptions: Dict[str, Any] = {
            "price_basis": "unspecified",
            "return_price_basis": alignment.get("price_basis") or "close",
            "turnover_basis": "raw_positions",
            "short_leg_unmodeled": False,
            "cost_model": cost_model,
            "leg_scope": "long_short",
        }
    else:
        assumptions = {
            "price_basis": tradability_block.get("price_basis",
                                                 "raw_adj_ref"),
            "return_price_basis": alignment.get("price_basis") or "close",
            "turnover_basis": tradability_block.get("turnover_basis",
                                                    "effective_long_only"),
            "short_leg_unmodeled": bool(
                tradability_block.get("short_leg_unmodeled", True)),
            "cost_model": cost_model,
            "leg_scope": tradability_block.get("leg_scope", "long_only"),
        }

    if alignment.get("price_basis") is None:
        assumptions["return_price_basis_source"] = "fallback_same_close"
    for key in ("execution_timing", "pit_status"):
        if alignment.get(key) is not None:
            assumptions[key] = alignment[key]
    return assumptions


def _validate_assumptions(factor_name: str,
                          assumptions: Mapping[str, Any]) -> None:
    """必需键存在且非 None；short_leg_unmodeled 必须 bool；其余需在词表内。"""
    for key in REQUIRED_ASSUMPTION_KEYS:
        if key not in assumptions:
            raise AssumptionDisclosureError(
                f"factor={factor_name} 缺少必需 assumptions 键: {key}")
        value = assumptions[key]
        if value is None:
            raise AssumptionDisclosureError(
                f"factor={factor_name} assumptions 键 {key} 不得为 None")
        if key == "short_leg_unmodeled":
            if not isinstance(value, bool):
                raise AssumptionDisclosureError(
                    f"factor={factor_name} assumptions 键 "
                    f"short_leg_unmodeled 必须为 bool, 实际 "
                    f"{type(value).__name__}")
            continue
        if value not in ASSUMPTION_KEY_VALUES[key]:
            raise AssumptionDisclosureError(
                f"factor={factor_name} assumptions 键 {key} 取值越界: "
                f"{value!r}")


def _scalar_summary(metrics: Mapping[str, Any]) -> Dict[str, Any]:
    """白名单 + 仅标量；数组/非有限值不进摘要（保证 JSON 可序列化）。"""
    out: Dict[str, Any] = {}
    for key in _SUMMARY_SCALAR_KEYS:
        if key not in metrics:
            continue
        value = metrics[key]
        if isinstance(value, (bool, str, bytes, dict, list, tuple, set)):
            continue
        try:
            arr = np.asarray(value)
        except Exception:
            continue
        if arr.ndim != 0:
            continue
        try:
            num = float(arr)
        except (TypeError, ValueError):
            continue
        out[key] = num if math.isfinite(num) else None
    return out


@dataclass(frozen=True)
class BacktestReport:
    """回测披露报告（纯数据；不写文件）。"""

    title: str
    generated_by: str
    factors: Dict[str, Dict[str, Any]]
    assumptions: Dict[str, Dict[str, Any]]
    warnings: Tuple[str, ...] = ()

    def to_dict(self) -> Dict[str, Any]:
        return {
            "title": self.title,
            "generated_by": self.generated_by,
            "factor_count": len(self.assumptions),
            "assumptions_table": {
                name: dict(values)
                for name, values in self.assumptions.items()},
            "factors": {
                name: dict(values)
                for name, values in self.factors.items()},
            "warnings": list(self.warnings),
        }


def build_report(
    engine_results: Mapping[str, Mapping[str, Any]],
    *,
    title: str = "Backtest Report",
    cost_model: Optional[str] = None,
) -> BacktestReport:
    """汇总引擎结果为披露报告；逐因子校验 assumptions（缺失即抛错）。"""
    assumptions_map: Dict[str, Dict[str, Any]] = {}
    factors: Dict[str, Dict[str, Any]] = {}
    warnings = []
    for name, metrics in engine_results.items():
        if "assumptions" not in metrics:
            raise AssumptionDisclosureError(
                f"factor={name} 缺少 assumptions 区块")
        assumptions = dict(metrics["assumptions"])
        if cost_model is not None:
            assumptions["cost_model"] = cost_model
            warnings.append(f"cost_model overridden by caller: {cost_model}")
        _validate_assumptions(name, assumptions)
        if assumptions.get("return_price_basis_source") == "fallback_same_close":
            warnings.append(
                f"factor={name}: return_price_basis fell back to close")
        assumptions_map[name] = assumptions
        factors[name] = _scalar_summary(metrics)
    return BacktestReport(
        title=title,
        generated_by=f"backtest.report:{_pkg_version()}",
        factors=factors,
        assumptions=assumptions_map,
        warnings=tuple(warnings),
    )


def _markdown_table(header, rows):
    lines = ["| " + " | ".join(header) + " |",
             "| " + " | ".join(["---"] * len(header)) + " |"]
    for row in rows:
        lines.append("| " + " | ".join(str(c) for c in row) + " |")
    return lines


def render_markdown(report: BacktestReport) -> str:
    """固定三节：假设与限制 / 因子指标 / 口径说明。"""
    parts = [f"# {report.title}", ""]
    parts.append(f"- generated_by: {report.generated_by}")
    parts.append(f"- factor_count: {len(report.assumptions)}")
    parts.append("")

    parts.append("## 假设与限制")
    parts.append("")
    if not report.assumptions:
        parts.append("无因子")
    else:
        rows = []
        for name, values in report.assumptions.items():
            rows.append([name] + [values.get(k) for k in
                                  REQUIRED_ASSUMPTION_KEYS])
        parts.extend(_markdown_table(
            ["factor"] + list(REQUIRED_ASSUMPTION_KEYS), rows))
    if report.warnings:
        parts.append("")
        parts.append("**warnings**")
        parts.append("")
        parts.extend(f"- {w}" for w in report.warnings)
    parts.append("")

    parts.append("## 因子指标")
    parts.append("")
    if not report.factors:
        parts.append("无因子")
    else:
        keys = [k for k in _SUMMARY_SCALAR_KEYS
                if any(k in values for values in report.factors.values())]
        if keys:
            rows = [[name] + [values.get(k) for k in keys]
                    for name, values in report.factors.items()]
            parts.extend(_markdown_table(["factor"] + keys, rows))
        else:
            parts.append("无标量指标")
    parts.append("")

    parts.append("## 口径说明")
    parts.append("")
    parts.append("- `price_basis`：输入价格复权基准；`unspecified` 表示未声明。")
    parts.append("- `return_price_basis`：指标收益的成交价类型。")
    parts.append("- `turnover_basis`：换手计算口径。")
    parts.append("- `short_leg_unmodeled`：空头腿是否未建模。")
    parts.append("- `cost_model`：成本口径标识（只标注，不合并数值）。")
    return "\n".join(parts) + "\n"
