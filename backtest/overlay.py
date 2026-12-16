# -*- coding: utf-8 -*-
"""组合覆盖层 — exQ1 负面剔除覆盖层（P-058）。

研究依据 (docs/analysis/LONG_SIDE_PORTFOLIO_RESEARCH.md §10-6):
    exQ1 是唯一稳健多头落地形态；不新增多头选股 API。实盘使用时以
    「宽基底仓 + 排除最差 20%」的覆盖层实现，并可设置规模/流动性下限。

设计契约 (spec/p058-exq1-overlay-engineering/DESIGN.md):
    - 仅提供负面剔除覆盖层权重与有效域解析，不提供 top-Q/多头选股 API；
    - 纯函数 (numpy/pandas)，无 I/O，不依赖 scripts/ 研究脚本；
    - 默认参数 exclude_frac=0.2、tradable=None、下限 None 关闭，
      与 scripts/verify_long_side_research.weights_exclude_bottom 逐位一致。
"""
import numpy as np
import pandas as pd

__all__ = ['build_exq1_overlay_weights', 'exq1_overlay_universe']


def _require_frame(name, frame, index, columns):
    if not isinstance(frame, pd.DataFrame):
        raise ValueError('%s 必须是 DataFrame' % name)
    if not frame.index.equals(index) or not frame.columns.equals(columns):
        raise ValueError('%s 的 index/columns 必须与 factor 对齐' % name)


def _validate_unit_interval(value, name):
    try:
        out = float(value)
    except (TypeError, ValueError):
        raise ValueError('%s 必须是数值' % name)
    if not np.isfinite(out) or out < 0.0 or out >= 1.0:
        raise ValueError('%s 必须在 [0,1) 内' % name)
    return out


def _bool_frame(name, frame, index, columns):
    _require_frame(name, frame, index, columns)
    return frame.eq(True)


def exq1_overlay_universe(universe, *, tradable=None, min_mv_rank=None,
                          min_amt_rank=None, market_value=None,
                          amount=None):
    """解析覆盖层有效域: universe & tradable & 分位下限掩码。

    分位下限秩在输入 universe（未叠加 tradable/下限前）内计算，与研究报告
    size_ok = mv_rank > 0.3 / liq_ok = amt_rank > 0.3 口径一致。
    """
    if not isinstance(universe, pd.DataFrame):
        raise ValueError('universe 必须是 DataFrame')
    idx, cols = universe.index, universe.columns
    base = _bool_frame('universe', universe, idx, cols)
    eff = base
    if tradable is not None:
        eff = eff & _bool_frame('tradable', tradable, idx, cols)
    mv_thr = (None if min_mv_rank is None
              else _validate_unit_interval(min_mv_rank, 'min_mv_rank'))
    amt_thr = (None if min_amt_rank is None
               else _validate_unit_interval(min_amt_rank, 'min_amt_rank'))
    if mv_thr is not None:
        if market_value is None:
            raise ValueError('min_mv_rank 需要 market_value 面板')
        _require_frame('market_value', market_value, idx, cols)
        rank = market_value.where(base).rank(axis=1, pct=True)
        eff = eff & (rank > mv_thr)
    if amt_thr is not None:
        if amount is None:
            raise ValueError('min_amt_rank 需要 amount 面板')
        _require_frame('amount', amount, idx, cols)
        rank = amount.where(base).rank(axis=1, pct=True)
        eff = eff & (rank > amt_thr)
    return eff


def build_exq1_overlay_weights(factor, ret, universe, *, exclude_frac=0.2,
                               tradable=None, min_mv_rank=None,
                               min_amt_rank=None, market_value=None,
                               amount=None):
    """构建 exQ1 负面剔除覆盖层等权权重（行和 ∈ {0,1}，空行全 0）。

    语义与 verify_long_side_research.weights_exclude_bottom 对齐:
        valid = factor.notna() & ret.notna() & universe_eff
        ranks = factor.where(valid).rank(axis=1, pct=True)
        sel = ranks > exclude_frac; 行归一（空行全 0）
    """
    if not isinstance(factor, pd.DataFrame):
        raise ValueError('factor 必须是 DataFrame')
    if not isinstance(ret, pd.DataFrame):
        raise ValueError('ret 必须是 DataFrame')
    _require_frame('ret', ret, factor.index, factor.columns)
    if not isinstance(universe, pd.DataFrame):
        raise ValueError('universe 必须是 DataFrame')
    _require_frame('universe', universe, factor.index, factor.columns)
    frac = _validate_unit_interval(exclude_frac, 'exclude_frac')
    eff = exq1_overlay_universe(
        universe, tradable=tradable, min_mv_rank=min_mv_rank,
        min_amt_rank=min_amt_rank, market_value=market_value,
        amount=amount)
    valid = factor.notna() & ret.notna() & eff
    ranks = factor.where(valid).rank(axis=1, pct=True)
    sel = ranks > frac
    weights = sel.astype(float)
    den = weights.sum(axis=1).replace(0.0, np.nan)
    return weights.div(den, axis=0).fillna(0.0)
