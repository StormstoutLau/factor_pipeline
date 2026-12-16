# 调研：exQ1 覆盖层工程化（P-058）

---
id: p058-exq1-overlay-engineering-RESEARCH
type: research
version: 1.0
status: verified
date: 2026-12-16
depends: []
upstream: [p057-regime-capacity-stress-CHECKLIST]
---

> **档位**：T1（新增生产模块 `backtest/overlay.py` + 单测 + 对账脚本/JSON/报告 + 版本 3.19.0 + 台账）；**版本裁决**：U-2=A **升 3.19.0 minor**
> **来源**：[PROJECT_STATUS.md](../../docs/PROJECT_STATUS.md) §2 roadmap #6；[LONG_SIDE_PORTFOLIO_RESEARCH.md](../../docs/analysis/LONG_SIDE_PORTFOLIO_RESEARCH.md) §10-6；[verify_long_side_research.py](../../scripts/verify_long_side_research.py)；`out/long_side_research.json`；`out/capacity_impact.json`（锚点 `597979DC…`）；真实数据探针（2026-12-16，外部临时脚本 `p058_probe.py`，不入库）；用户问答裁决（U-1=A / U-2=A / U-3=A / U-4=A）

---

## 1. 问题与目标

| # | 问题 | 目标 |
|---|---|---|
| RQ-1 | 研究已证明 exQ1（「宽基底仓 + 排除最差 20%」）是唯一稳健多头落地形态，但目前只在研究脚本 `verify_long_side_research.py` 中；如何工程化为生产模块且**不新增多头选股 API** | 新增 `backtest/overlay.py`，仅暴露负面剔除覆盖层 API（`build_exq1_overlay_weights` 等），支持 `exclude_frac`、`tradable` 掩码与规模/流动性下限参数 |
| RQ-2 | 工程化后的默认配置能否与研究报告 `exQ1_EW_tradable` 逐位对账 | 默认 `exclude_frac=0.2`、`tradable` 掩码、下限关闭（`None`）时，权重与 `verify_long_side_research.weights_exclude_bottom` 逐位一致（max_abs_diff=0），并与 `out/long_side_research.json` / 报告数值逐位/四舍五入一致 |
| RQ-3 | 规模/流动性下限参数（`min_mv_rank` / `min_amt_rank`）开启后组合读数如何变化，能否给实盘参数选择提供参考 | 按研究既有口径（秩在给定 universe 内计算，`rank > threshold`）输出 0.3 / 0.5 单下限与双下限敏感性（持仓数、超额、t、换手、TE、MDD），默认关闭不改变基线 |
| RQ-4 | 生产新增 API 如何合规交付版本与文档 | 升 **3.19.0**（minor，新能力）；同步 11 pin + 版本守卫 + README/CHANGELOG + PROJECT_STATUS roadmap #6 ✅；不改 `backtest/execution/` 与 `out/capacity_impact.json` 锚点（SHA `597979DC…`） |

---

## 2. 事实（E1 本仓/实测）

| # | 事实 | 证据 |
|---|---|---|
| F-1 | roadmap #6 原文：「**exQ1 覆盖层工程化**: 规模/流动性下限参数 + 单测 + 与研究报告逐位对账 (不新增多头选股 API)」；状态「v3.8.1 已完成真实面板接线；覆盖层工程化未立项，待容量口径复算后裁决」；前置容量口径已由 P-056（多日）、P-057（regime/极端月）完成 | `docs/PROJECT_STATUS.md` L219；P-056/P-057 CHECKLIST |
| F-2 | 研究 §10-6 生产建议原文：「不新增多头选股 API; 若实盘使用, 以「宽基底仓 + 排除最差 20%」的覆盖层实现, 并设置流动性/规模下限 (研究显示 Q5 的收益主要来自下限以下的股票)」；exQ1 定位为「基准增强/排除覆盖」，不是独立 alpha 策略 | `docs/analysis/LONG_SIDE_PORTFOLIO_RESEARCH.md` L241-248 |
| F-3 | 研究脚本已实现负面剔除权重：`weights_exclude_bottom(f, ret, universe, frac=0.2, cap=None)` → `valid=f.notna() & ret.notna() & universe`；`ranks=f.where(valid).rank(axis=1, pct=True)`；`sel=ranks > frac`；`_normalize` 按行和归一（空行全 0）；`exQ1_EW_tradable` 规格为 `kind='exbottom', frac=0.2, weight='ew', tradable=True`；`tradable = ~(st | suspend | limit_up)`（形成日事实） | `scripts/verify_long_side_research.py:165-193, 352-354, 415-417, 500-502` |
| F-4 | 研究已有规模/流动性下限口径：`mv_rank = mv_m.where(mask).rank(axis=1, pct=True)`、`amt_rank = amt_m.where(mask).rank(axis=1, pct=True)`（`mv_m=month_end(mv)`、`amt_m=month_end(amount.where(amount>0).rolling(21,min_periods=10).mean())`）；`size_ok = mv_rank > 0.3`、`liq_ok = amt_rank > 0.3` 用于 `Q5_EW_exSmall30` / `Q5_EW_exIlliq30`；研究未提供 exQ1+下限变体，故 P-058 下限默认须为 `None`（关闭）以保持与研究报告逐位对账 | `scripts/verify_long_side_research.py:421-427, 339-346, 462-467` |
| F-5 | 探针按研究主流程独立复现 `exQ1_EW_tradable|all|full`：与 `out/long_side_research.json` **10 项指标 diff 全为 0.0**（n_hold_mean 3458.8888888889、ann_ret_gross 0.179785568786853、bench_ann 0.150738693746335、excess_ann_gross 0.031543896829224、excess_vol 0.024051065062239、excess_nw_t 4.232573902514038、ir_gross 1.311538459839300、excess_ann_net['10'] 0.027769175762874、excess_nw_t_net['10'] 3.709345773955584、turnover_ann 1.943698060117572、maxdd_net 0.225017795370844）；与 `out/capacity_impact.json` 锚点 base 亦逐位一致（`base_net=0.027769…`、t=3.7093…、turnover=1.9437…） | 探针 `p058_probe.py`（2026-12-16）；`out/long_side_research.json`；`out/capacity_impact.json` |
| F-6 | 研究报告公开读数（`exQ1_EW_tradable|all|full`）：持仓 3,459，多头年化 17.98%，基准 15.07%，毛超额 +3.15%（NW t 4.23），10bp 净超额 +2.78%（t 3.71），TE 2.40%，MDD 22.5%，换手 1.94×/年，SR(净10) 0.842；与 F-5 精确值四舍五入一致 | `docs/analysis/LONG_SIDE_PORTFOLIO_RESEARCH.md` L100 |
| F-7 | 探针原型覆盖层（与拟实现语义一致：先 `universe & tradable`，再按给定 `universe` 计算 `mv_rank/amt_rank` 下限，再在有效域内对 factor 做 `rank>frac` 剔除与行归一）与 `weights_exclude_bottom` **max_abs_diff=0.0**；下限敏感性原型读数（基准过滤后同域 EW，10bp）：`min_mv_rank=0.3` → n_hold 2465.6 / gross 14.17% / 毛超额 3.61%（t 5.01）/ 净 3.22%（t 4.45）/ TE 2.49% / TO 2.00 / MDD 23.95%；`min_amt_rank=0.3` → 2451.2 / 13.96% / 3.70%（5.27）/ 3.13%（4.45）/ 2.37% / 2.89 / 26.53%；双 0.3 → 2072.6 / 13.00% / 3.86%（5.45）/ 3.34%（4.70）/ 2.48% / 2.64 / 28.31%；`mv>0.5` → 净 2.69%（t 3.01）；`amt>0.5` → 净 3.69%（t 4.85，TO 3.26） | 探针 `p058_probe.py`（2026-12-16） |
| F-8 | 数据与面板构建：`E:\Ashare_data` 2020-01-31~2026-01-31（73 个月末、5688 列）；复用 `verify_long_side_research` 主流程的 `load_market/build_eligible/build_price_factors/cross_section_prep/composite_panel/load_implementability/formation_facts/bench_ew/eval_portfolio`；探针整流程约 58 s（加载 43 s） | 探针 `p058_probe.py`；`scripts/verify_long_side_research.py` L392-442 |
| F-9 | 版本锚点：当前 **3.18.3** 出现在 6 个源码/配置位置（`pyproject.toml:7`、`__init__.py:59`、`config_v2.py:360`、`reporting.py:40`、`README.md` 版本摘要、`CHANGELOG.md` 顶部）及 74 处测试断言（版本统一/工程守卫/P-051~P-057 等）；升 3.19.0 须同步全部 pin/守卫（含 P-056/P-057 的版本守护测试）；缓存键 `v2.4.0-cache` 不变 | `git grep 3.18.3` 实测；`tests/test_p055_ablation_script_closure.py:335-372` 等 |
| F-10 | 锚点与保护面：`out/capacity_impact.json` SHA256 `597979DC7D6B4078145399C050EB2EE6D4847B1A95E335412D9EACC5F135E8E5`；P-058 不改 `backtest/execution/`、`scripts/verify_capacity_impact.py`、`scripts/verify_long_side_research.py` 默认行为；新增 `backtest/overlay.py` 为纯函数模块（仅依赖 numpy/pandas），不依赖 `scripts/` | `PROJECT_STATUS.md` 锚点表；P-056/P-057 CHECKLIST |

---

## 3. 方案

| 方案 | 内容 | 结论 |
|---|---|---|
| **A（采纳）** | 新增生产模块 `backtest/overlay.py`：`build_exq1_overlay_weights(factor, ret, universe, *, exclude_frac=0.2, tradable=None, min_mv_rank=None, min_amt_rank=None, market_value=None, amount=None)`；默认关闭下限时逐位复现研究 `weights_exclude_bottom`；下限秩在输入 `universe` 内计算（与研究 `exSmall30/exIlliq30` 口径一致），`tradable` 额外取交集；不暴露任何 top-Q/多头选股 API；新增对账脚本 `scripts/p058_exq1_overlay.py`（复用研究函数构建面板/评价，分别用生产覆盖层与研究函数生成权重并逐位对账）+ 严格 JSON `out/p058_exq1_overlay.json` + 报告 `docs/analysis/EXQ1_OVERLAY_ENGINEERING.md` + 单测 `tests/test_p058_exq1_overlay.py`；升版本 **3.19.0**（minor）并同步全部版本锚点/台账 | **采纳**（U-1=A / U-2=A / U-3=A / U-4=A） |
| B | 根模块 `overlay.py`（`factor_pipeline.overlay`） | 否决（U-1=A）：根包是因子处理流水线；组合覆盖层属于 `backtest` 子包职责 |
| C | 仅独立脚本 `scripts/exq1_overlay.py` 不进生产包 | 否决（U-1=A）：不满足「工程化」与生产 import 契约 |
| D | 修改 `scripts/verify_long_side_research.py` 增加覆盖层路径 | 否决（U-4=A）：会改变研究脚本默认行为/输出工件，且生产模块不应反向依赖研究脚本 |
| E | 实现绝对阈值下限（`min_market_value` / `min_amount`）或双口径 | 否决（U-3=A）：研究只用秩口径（`mv_rank/amt_rank > 0.3`）；分位口径可复现研究语义且默认 None 不干扰对账，绝对阈值留后续 |

**已否决的边界外方案**：新增任何 top-Q/多头选股 API（违反研究 §10-6 与 roadmap #6 约束）；把下限默认值设为 0.3（会破坏与研究报告 `exQ1_EW_tradable` 的逐位对账）；改 `out/long_side_research.json` 或 `out/capacity_impact.json` 锚点；在 `backtest/overlay.py` 内引入对 `scripts/` 或研究脚本的依赖。

---

## 4. 用户裁决（2026-12-16）

| # | 问题 | 裁决 |
|---|---|---|
| U-1 | 覆盖层模块落点与 API 形态 | **A：`backtest/overlay.py`**（仅负面剔除覆盖层 API，不提供 top-Q/多头选股 API） |
| U-2 | 版本档位 | **A：升 3.19.0（minor）**（新能力；同步版本 pin/守卫/README/CHANGELOG） |
| U-3 | 规模/流动性下限参数口径与默认 | **A：横截面分位下限 `min_mv_rank` / `min_amt_rank`，默认 `None` 关闭**（研究 0.3 口径可传入）+ `exclude_frac=0.2` + 可选 `tradable` 掩码；默认关闭与研究报告逐位对账 |
| U-4 | 对账方式与交付落点 | **A：新增对账脚本（真实数据）+ 严格 JSON `out/p058_exq1_overlay.json` + 单测 + 独立报告 `docs/analysis/EXQ1_OVERLAY_ENGINEERING.md`**；默认参数逐位复现报告读数并给出下限敏感性读数；roadmap #6 收口 |

---

## 5. 影响面与不变式

- **生产行为**：新增公共模块 `backtest/overlay.py`（纯函数，无 I/O、无脚本依赖）；不改 `backtest/execution/`、`backtest/__init__.py` 原有导出语义（可新增导出）、`scripts/verify_capacity_impact.py`、`scripts/verify_long_side_research.py`、`out/capacity_impact.json` 锚点、缓存键。
- **版本**：**3.18.3 → 3.19.0**（minor，新能力），同步 6 个源码/配置 pin + 全部测试 pin/守卫（含 P-056/P-057 版本守护）、README/CHANGELOG 新增 v3.19.0 段落、PROJECT_STATUS §1 版本路基与 §2 roadmap #6。
- **研究成果**：默认覆盖层权重与 `verify_long_side_research.weights_exclude_bottom` 逐位一致（max_abs_diff=0）；`out/long_side_research.json` 10 项指标与报告公开读数一致；下限敏感性读数表格化披露（仅描述，不作为参数推荐承诺）。
- **未触面**：`out/` 工件不入库；不改数据文件、不改依赖。

---

## 6. 验收测试计划（T058-1~12）

| ID | 用例 | 文件 |
|---|---|---|
| T058-1 | `build_exq1_overlay_weights` 默认口径与 `weights_exclude_bottom` 合成逐位一致（行和 0/1、非负、剔除最差 20%、空行全 0） | `tests/test_p058_exq1_overlay.py::test_default_matches_research_formula` |
| T058-2 | `tradable` 掩码：持仓不包含 tradable False 标的，且不出现在因子秩计算域中 | 同上 `test_tradable_mask_excludes_holdings` |
| T058-3 | `min_mv_rank` 分位下限：秩在输入 universe 内计算，`rank <= threshold` 全部剔除；`None` 关闭 | 同上 `test_min_mv_rank_floor` |
| T058-4 | `min_amt_rank` 分位下限 + 双下限组合（各自秩在原始 universe 内计算） | 同上 `test_min_amt_rank_and_combined_floors` |
| T058-5 | 参数校验：`exclude_frac` 越界、下限缺面板、下限越界、负权重/行和、index/columns 对齐异常 → ValueError | 同上 `test_parameter_validation` |
| T058-6 | **不新增多头选股 API**：`__all__` 仅覆盖层；模块无 `weights_top_quantile`/top-Q 类函数 | 同上 `test_no_top_selection_api` |
| T058-7 | 覆盖层不依赖 `scripts/`/研究脚本（静态扫描 import） | 同上 `test_module_independence` |
| T058-8 | 对账脚本 CLI `--help` exit 0 + 函数导出契约 | 同上 `test_cli_help_and_import_contract` |
| T058-9 | 报告：章节/关键读数（3,459、17.98%、3.15%、2.78%、3.71、2.40%、1.94、0.842、下限敏感性、3.19.0）/无 `NaN`/无时间戳 | 同上 `test_report_md_contract` |
| T058-10 | roadmap #6 ✅ + PROGRESS P-058 done + 版本 3.19.0 台账一致 | 同上 `test_roadmap_and_progress` |
| T058-11 | 版本 3.19.0 锚点（6 文件 + 测试 pin 同步）+ 缓存键/P-046 默认不变 + `out/capacity_impact.json` 锚点未变 | 同上 `test_version_3190_and_guards` |
| T058-12 | 源码契约：`backtest/overlay.py` 导出/签名、对账脚本默认输出独立、不写锚点、严格 JSON 复用 | 同上 `test_source_contract` |

---

## 7. 遗留与风险

| # | 项 | 处置 |
|---|---|---|
| R-1 | 下限敏感性（0.3/0.5）为单一样本（2020-2026）描述性读数，未做多重检验/样本外验证 | 报告标注「仅敏感性/不构成参数推荐」；默认关闭下限保持与研究报告一致 |
| R-2 | 分位下限秩在输入 `universe` 内计算；若调用方传入已过滤的 universe 语义会随之变化 | API 文档明确；测试覆盖原始 universe + tradable 组合 |
| R-3 | 生产覆盖层只提供权重构造，不内置基准/成本/评价器（评价复用研究函数或外部调用方） | 设计边界；对账脚本复用 `verify_long_side_research.eval_portfolio` |
| R-4 | 版本 3.19.0 升版需要同步大量历史测试 pin（74 处） | 机械替换 + 全量回归验证；历史 P-056/P-057 报告内 3.18.3 为历史快照不改 |
| L-1 | 绝对值阈值下限（金额/市值）未纳入本批 | 留后续；U-3=A 按分位口径 |
| L-2 | `out/long_side_research.json` 为研究历史工件（非登记锚点），若缺失则对账仅依赖 `out/capacity_impact.json` 与报告公开读数 | 对账脚本兼容缺失并记 warning（similar P-056 anchor skip） |
| L-3 | 真实对账脚本耗时约 60 s（数据加载 43 s） | 单测用合成夹具不依赖 `E:\`；真实运行记录耗时 |

---

## 8. 变更记录

| 版本 | 日期 | 变更 |
|---|---|---|
| 1.0 | 2026-12-16 | Step 1 初稿：RQ-1~RQ-4、F-1~F-10、方案 A-E、U-1~U-4=A、T058-1~12、遗留与风险 |
