# exQ1 覆盖层工程化（P-058）

> **日期**: 2026-12-16
> **上游**: [LONG_SIDE_PORTFOLIO_RESEARCH.md](LONG_SIDE_PORTFOLIO_RESEARCH.md)（§10-6 生产建议）/ [PORTFOLIO_CAPACITY_REGIME_STRESS.md](PORTFOLIO_CAPACITY_REGIME_STRESS.md)（P-057）
> **模块**: [backtest/overlay.py](../../backtest/overlay.py)
> **脚本**: [p058_exq1_overlay.py](../../scripts/p058_exq1_overlay.py)
> **数据**: 全样本日频 2020-01-31 → 2026-01-31（73 个月末，5688 只股票）
> **版本**: 3.19.0（minor；新增向后兼容覆盖层 API）
> **口径**: exQ1_EW_tradable（宽基底仓 + 排除最差 20% 等权）；默认下限 None（关闭）；手续费 [0, 10, 20, 30] bp；对账参考 10 bp

## §1 核心结论

- **默认口径逐位对账**：生产覆盖层 `backtest/overlay.py` 与研究报告 `weights_exclude_bottom` 权重 max_abs_diff = **0.000000**；`exQ1_EW_tradable|all|full` 读数 持仓 3459 只、多头年化 17.98%、基准 15.07%、毛超额 +3.15%（NW t 4.23）、10bp 净超额 +2.78%（t 3.71）、TE 2.41%、MDD 22.50%、换手 1.94×/年、SR(净10) 0.842。
- **对账结论**：研究报告公开读数四舍五入核对：通过（11 项）；`out/long_side_research.json` 逐键对账：通过（14 项，max_abs_diff≤1e-9）；`out/capacity_impact.json` base 对账：通过。
- **API 边界（不新增多头选股 API）**：`backtest/overlay.py` 仅暴露 `build_exq1_overlay_weights` 与 `exq1_overlay_universe`，不提供 top-Q/多头选股函数；纯 numpy/pandas，不依赖 `scripts/`。
- **下限参数**：`min_mv_rank` / `min_amt_rank` 为横截面分位、秩在输入 universe 内计算，默认 **None 关闭**（保持与研究报告逐位对账）；开启后读数见 §4（仅敏感性描述，不构成参数推荐）。
- **版本**：3.19.0（minor，新能力）；缓存键 `v2.4.0-cache` 与容量锚点不变。

## §2 模块与 API 契约

- 模块：`backtest/overlay.py`（`__all__ = ['build_exq1_overlay_weights', 'exq1_overlay_universe']`）。
- `exq1_overlay_universe(universe, *, tradable=None, min_mv_rank=None, min_amt_rank=None, market_value=None, amount=None)`：`eff = universe & tradable? & floor_masks?`；分位下限秩在输入 universe（未叠加 tradable/下限前）内计算：`rank = panel.where(universe).rank(axis=1, pct=True) > threshold`；双下限各自独立在原 universe 上计算后取交集。
- `build_exq1_overlay_weights(factor, ret, universe, *, exclude_frac=0.2, tradable=None, min_mv_rank=None, min_amt_rank=None, market_value=None, amount=None)`：`valid = factor.notna() & ret.notna() & eff`；`ranks = factor.where(valid).rank(axis=1, pct=True)`；`sel = ranks > exclude_frac`；等权行归一（空行全 0，行和∈{0,1}）。
- 校验：DataFrame 对齐严格相等；`exclude_frac`/`min_*_rank` ∈ [0,1)，下限缺面板/越界/非 DataFrame/对齐不一致 → `ValueError`。
- 兼容导出：`backtest/__init__.py` 同步导出上述两项。

## §3 默认口径逐位对账

### 3.1 权重与核心指标（`exQ1_EW_tradable|all|full`）

| 指标 | 生产覆盖层 | 研究工件 | diff |
|---|---|---|---|
| 持仓数 n_hold_mean | 3458.89 | 3458.89 | 0.00e+00 |
| 多头年化 ann_ret_gross | 17.98% | 17.98% | 0.00e+00 |
| 基准 bench_ann | 15.07% | 15.07% | 0.00e+00 |
| 毛超额 excess_ann_gross | +3.15% | +3.15% | 0.00e+00 |
| 毛超额 NW t | 4.23 | 4.23 | 0.00e+00 |
| TE excess_vol | 2.41% | 2.41% | 0.00e+00 |
| 10bp 净超额 | +2.78% | +2.78% | 0.00e+00 |
| 10bp 净超额 NW t | 3.71 | 3.71 | 0.00e+00 |
| 换手 turnover_ann | 1.944 | 1.944 | 0.00e+00 |
| MDD maxdd_net | 22.50% | 22.50% | 0.00e+00 |
| SR(净10) sharpe_net | 0.842 | 0.842 | 0.00e+00 |

- `out/long_side_research.json` 逐键对账明细：{"skipped": false, "path": "out/long_side_research.json", "max_abs_diff": {"n_months": 0.0, "n_hold_mean": 0.0, "ann_ret_gross": 0.0, "bench_ann": 0.0, "excess_ann_gross": 0.0, "excess_vol": 0.0, "excess_nw_t": 0.0, "ir_gross": 0.0, "excess_ann_net_10": 0.0, "excess_nw_t_net_10": 0.0, "turnover_ann": 0.0, "maxdd_net": 0.0, "sharpe_net": 0.0, "ann_ret_net": 0.0}, "artifact_values": {"n_months": 72, "n_hold_mean": 3458.8888888888887, "ann_ret_gross": 0.17978556878685303, "bench_ann": 0.15073869374633547, "excess_ann_gross": 0.03154389682922386, "excess_vol": 0.02405106506223909, "excess_nw_t": 4.232573902514038, "ir_gross": 1.3115384598393003, "excess_ann_net_10": 0.027769175762874333, "excess_nw_t_net_10": 3.709345773955584, "turnover_ann": 1.9436980601175724, "maxdd_net": 0.225017795370844, "sharpe_net": 0.8418914611574105, "ann_ret_net": 0.1758981726666179}, "n_compared": 14, "ok": true}

### 3.2 研究报告公开读数四舍五入核对

| 项 | 生产覆盖层 | 报告值 | 结果 |
|---|---|---|---|
| n_hold | 3459 | 3459 | 通过 |
| ann_ret_gross | 17.98 | 17.98 | 通过 |
| bench_ann | 15.07 | 15.07 | 通过 |
| excess_ann_gross | 3.15 | 3.15 | 通过 |
| excess_nw_t | 4.23 | 4.23 | 通过 |
| excess_ann_net_10 | 2.78 | 2.78 | 通过 |
| excess_nw_t_net_10 | 3.71 | 3.71 | 通过 |
| te | 2.41 | 2.40 | 通过 |
| maxdd_net | 22.5 | 22.5 | 通过 |
| turnover_ann | 1.94 | 1.94 | 通过 |
| sharpe_net | 0.842 | 0.842 | 通过 |

- 说明：TE 公开值 2.40% 与工件精确值 2.4051%（四舍五入 2.41%）存在 0.01pp 尾数差，属研究报告展示舍入；以工件精确值为准，容差 0.01 展示单位内判定通过。

### 3.3 容量锚点（`out/capacity_impact.json` base）

- 对账明细：{"skipped": false, "path": "out/capacity_impact.json", "max_abs_diff": {"base_net": 0.0, "base_net_t": 0.0, "turnover_ann": 0.0}, "ok": true}

## §4 规模/流动性下限敏感性

- 取数：`backtest/overlay.py` 以 `tradable` 掩码 + 下限参数构建；基准为同有效域 EW（`bench_ew(eff, ret)`）；10bp 成本；仅敏感性描述，不构成参数推荐。

| 变体 | min_mv_rank | min_amt_rank | 有效域均值 | 持仓 | 多头年化 | 毛超额 | NW t | 10bp 净超额 | 净 t | TE | 换手 | MDD |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| baseline | None | None | 4299.7 | 3459 | 17.98% | +3.15% | 4.23 | +2.78% | 3.71 | 2.41% | 1.94 | 22.50% |
| min_mv_rank_0.3 | 0.3 | None | 3042.1 | 2466 | 14.17% | +3.61% | 5.01 | +3.22% | 4.45 | 2.49% | 2.00 | 23.95% |
| min_amt_rank_0.3 | None | 0.3 | 3025.2 | 2451 | 13.96% | +3.70% | 5.27 | +3.13% | 4.45 | 2.37% | 2.89 | 26.53% |
| min_mv_amt_rank_0.3 | 0.3 | 0.3 | 2557.2 | 2073 | 13.00% | +3.86% | 5.45 | +3.34% | 4.70 | 2.48% | 2.64 | 28.31% |
| min_mv_rank_0.5 | 0.5 | None | 2179.2 | 1767 | 12.31% | +3.08% | 3.46 | +2.69% | 3.01 | 2.78% | 2.01 | 27.24% |
| min_amt_rank_0.5 | None | 0.5 | 2166.7 | 1756 | 11.64% | +4.33% | 5.69 | +3.69% | 4.85 | 2.47% | 3.26 | 33.14% |

- 下限变体持仓均满足：行和∈{0,1}、非负、持仓⊆有效域、不包含 `rank <= threshold` 标的（`checks.floor_exclusions_ok`）。

## §5 合规边界（不新增多头选股 API）

- 研究 §10-6：不新增多头选股 API；exQ1 定位为「基准增强/排除覆盖」，不是独立 alpha 策略。
- `backtest/overlay.py` 导出仅两项：`build_exq1_overlay_weights`、`exq1_overlay_universe`；`checks.no_top_selection_api` 确认无 `weights_top_quantile` / `weights_top_n` / `build_top_quantile_weights` / `select_top_quantile`。
- 模块仅 import `numpy`/`pandas`，不依赖 `scripts/` 研究脚本；评价/基准由对账脚本复用研究 `eval_portfolio`/`bench_ew`。

## §6 限制与观察

- **下限敏感性仅描述**：单一样本（2020-2026）、基准为同有效域 EW；未做样本外/多重检验，不构成参数推荐（默认下限保持 None 关闭）。
- **秩口径依赖输入 universe**：下限秩在输入 `universe`（未叠加 tradable/下限）内计算；若调用方传入已过滤 universe，语义随输入变化。
- **评价不在生产模块**：`backtest/overlay.py` 仅产出权重与有效域；基准/费用/指标由调用方或对账脚本负责。
- **历史工件**：`out/long_side_research.json` 为研究历史工件（非登记锚点；缺失时对账 skip+warning）；容量锚点 `out/capacity_impact.json` 未变。
- **版本同步**：3.19.0（minor）同步 6 源码/配置 pin + 全部测试 pin/守卫；P-056/P-057 报告内 `3.18.3` 为历史快照文本，不改。

## §7 复现

1. 对账与敏感性（写 `out/p058_exq1_overlay.json` 与报告）：
   `python scripts/p058_exq1_overlay.py --research-json out/long_side_research.json --output-json out/p058_exq1_overlay.json --report-md docs/analysis/EXQ1_OVERLAY_ENGINEERING.md`
2. 工件：`out/p058_exq1_overlay.json`（严格 JSON，无非有限值、无时间戳；不纳入 git）。
3. references：`out/long_side_research.json` 与 `out/capacity_impact.json` 均只读。
