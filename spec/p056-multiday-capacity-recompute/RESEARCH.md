# 调研：多日执行模型 exQ1 容量真实口径复算（P-056）

---
id: p056-multiday-capacity-recompute-RESEARCH
type: research
version: 1.1
status: verified
date: 2026-12-16
depends: []
upstream: [p055-ablation-script-closure-CHECKLIST]
---

> **档位**：T1（新增 `scripts/p056_multiday_capacity.py` + `tests/test_p056_multiday_capacity.py` + 报告/spec/台账；不改生产模块与默认路径）；**版本裁决**：U-2=A **不升版本**（保持 **3.18.3**）
> **来源**：[PROJECT_STATUS.md](../../docs/PROJECT_STATUS.md) §2 roadmap #4；[PORTFOLIO_CAPACITY_IMPACT_STRESS.md](../../docs/analysis/PORTFOLIO_CAPACITY_IMPACT_STRESS.md)（2026-11-17 历史快照）；`out/capacity_impact.json`（现行锚点 `597979DC…`）；真实数据探针（2026-12-16，外部临时脚本，不入库）；用户问答裁决（U-1=A / U-2=A / U-3=A / U-4=A）

---

## 1. 问题与目标

| # | 问题 | 目标 |
|---|---|---|
| RQ-1 | 旧容量报告「exQ1 保守 90-100 亿 / 建议上限 200 亿」依赖月末单时点成交假设，§8 明确披露「高估月末集中冲击、建议拆 2-3 日、未建模延迟成本」 | 核清现行锚点基线与旧报告口径差异，建立可复算的 h=1 基线 |
| RQ-2 | 拆 2-3 日成交后，参与率下降带来的容量提升有多大（总量 p95/p99 与低/中/高流动性层） | 量化 h=1/2/3 日均匀拆分下的参与率、冲击成本、容量与净超额 |
| RQ-3 | 延迟 1-2 日成交带来的 alpha 衰减（延迟成本）有多大，是否抵消容量提升 | 用形成期冻结权重经验曲线估计边际 alpha 与实际延迟拖累，并做 old-vs-new 稳健性对照 |
| RQ-4 | 在不改生产默认路径、不升版本前提下如何交付可复现证据与结论 | 独立研究脚本 + 严格 JSON 工件 + 新建独立报告 + 旧报告加指针 + roadmap #4 收口 |

---

## 2. 事实（E1 本仓/实测）

| # | 事实 | 证据 |
|---|---|---|
| F-1 | 旧报告 2026-11-17 结论：exQ1_EW_tradable 基础净超额 +2.78% (t 3.71)，100 亿全成本净 +1.80% (t 2.34)，p95≤10% 容量 184 亿，p99≤10% 容量 69 亿，低流动性层 cap10 ≈ 98 亿，盈亏平衡 801 亿 (c=0.5) / 200 亿 (c=1.0)；§7 「保守 90-100 亿 / 建议上限 200 亿」；§8 单日成交假设、未建模延迟成本 | `docs/analysis/PORTFOLIO_CAPACITY_IMPACT_STRESS.md` §1/§3.2/§7/§8 |
| F-2 | 现行锚点 `out/capacity_impact.json`（v3.18.3，2026-12-15，SHA256 `597979DC…`）exQ1_EW_tradable 读数：`base_net=0.027769175762874333`（t 3.709345773955584）、`turnover_ann=1.9436980601175724`、`n_months=72`；AUM=1e10 行 `p95=0.05436067345603368`、`p99=0.14555599685891407`、`impact_sqrt_c0.5=0.009379445296912085`、`net_sqrt_c0.5=0.018389730465962244`（t 2.4194240186916747）；capacity p95 0.05/0.10/0.20 = 91.98 / 183.96 / 367.91 亿；p99≤10% = 68.70 亿；低/中/高 tier cap10 = 89.34 / 201.00 / 607.96 亿；breakeven sqrt_c0.5=876.54 亿、sqrt_c1.0=219.13 亿；S1/S2 @100 亿 net=3.64%/0.64%（t 3.28/0.69） | `out/capacity_impact.json` `results.exQ1_EW_tradable` |
| F-3 | 探针用当前代码重算 `build_panels`（21.70 s）与锚点逐位一致（例：100 亿 net 1.839% t 2.42、p95≤10% 容量 184 亿、低 tier 89 亿），说明可复用 `verify_capacity_impact.py` 的日频装配函数作为 P-056 数据层 | 外部临时探针 `p056_probe.py`（2026-12-16）；与 F-2 读数逐位对照 |
| F-4 | 多日执行/衰减基础设施已存在于 `backtest/execution/`：`execution_days(notional, adv, p_cap=0.10, d_max=5)` 返回 `ceil(notional/(p_cap·ADV))`，超过 `d_max` 记 NaN（不可在限期内完成）；`CalibrationConfig` 默认 `p_cap=0.10`、`d_max=5`、`execution_days=1`、`cost_quantile='p95'`、`minute_start=2020-01-31`、`minute_end=2023-03-31`；`verify_capacity_impact.py` 已提供 `build_panels` / `make_weights` / `month_trades` / `impact_panel` / `evaluate` / `formation_decay_curve` / `tier_capacity` / `capacity_from_p95` / `nw_t` | `backtest/execution/core/decay.py:65-78`；`backtest/execution/config.py:25-43`；`scripts/verify_capacity_impact.py:144-177, 318-348, 351-422, 469-559` |
| F-5 | 数据窗口：`E:\Ashare_data` 日频 2020-01-31~2026-01-31（73 个月末，72 个有效绩效月）；`E:\Level 1 Data` 分钟文件 2250 个、2014-01-02~**2023-03-30**；现有校准窗 2020-01~2023-03（39 月），**2023-04 之后无分钟数据** | 目录实测；`backtest/execution/config.py`；`out/capacity_calibration.md` |
| F-6 | 现有 `out/capacity_calibration.json` 生成于 2026-11-22，`config_hash=1844c385…`（早于 P-046；当前 `CalibrationConfig().config_hash()=e9f3d667…`）；其分钟窗读数：`c_calib_point=2.9106899085868725`、`c_r2=0.56060753996336`、`c_identifiable=False`、`c_effective=0.5`、`rho=0.11417071978599226`、`alpha0=0.002628658069101988`、`evidence_level=minutes`；warning「c 不可识别 → 容量按默认 0.5」「net(h) 负」 | `out/capacity_calibration.json`；`out/capacity_calibration.md` §6/§7/§9 |
| F-7 | 当前代码 `CalibrationConfig` 已含 P-046 口径（`cost_quantile='p95'`、`execution_days`），当前 `config_hash=e9f3d667…`，旧分钟面板缓存 meta `config_hash=1844c385…` 失效；本批尝试用当前代码 `--calibrate --panel-cache --calibration-json out/p056_capacity_calibration.json` 重跑，但 39 月分钟缓存重建约 1 月/分钟（13/39 后停止，避免阻塞全量回归），最终**复用既有分钟窗工件** `out/capacity_calibration.json`（evidence_level=minutes；config_hash `1844c385…`；c 样本字段 c_calib_point=2.9107、c_r2=0.5606、c_identifiable=False、c_effective=0.5 与当前一致）；脚本在 `evidence_warnings` 显式记录 `calibration_config_hash_vintage` 并在报告 §7 披露 | 实测重跑中断记录；`out/capacity_calibration.json`；P-056 JSON `meta.calibration`/`evidence_warnings` |
| F-8 | 多日均匀拆分冲击模型：每日交易 `traded/h`、每日参与率 `p/h`、每日冲击 `cσ√min(p/h,1)`，h 日总冲击 = `Σ_i traded_i·cσ_i·√min(p_i/h,1)` = 单日冲击 / √h（无截断时），等价于 `impact_panel(traded, adv, sig, aum/h)` 的 `sqrt_c0.5` 按 `c/0.5` 缩放（注意：`impact_panel(traded/h,...,aum)` 只给单日切片成本，需再乘 h 才是 h 日总成本；采用前者更简洁）；容量按参与率分位线性缩放：`cap_h = h × cap_1`（p95/p99 同）；分层容量亦按 h× 缩放 | 探针 `p056_probe.py` 修正口径输出与公式推导；`verify_capacity_impact.py:469-485` |
| F-9 | 多日执行探针（h=1/2/3，固定均匀拆分，c=0.5，主延迟拖累按 F-11；h 日总冲击）：100 亿冲击 0.9379% → 0.6648% → 0.5432%、净超额 1.84% (t 2.42) → 2.30% (t 3.45) → 2.35% (t 3.69)；500 亿冲击 2.06% → 1.47% → 1.21%、净超额 0.72% (t 0.92) → 1.50% (t 2.21) → 1.69% (t 2.63)；10 亿净超额 2.48% (t 3.30) → 2.76% (t 4.15) → 2.73% (t 4.28)；p95≤10% 容量 184 → 368 → 552 亿；p95≤20% 368 → 736 → 1104 亿；p95≤5% 92 → 184 → 276 亿；低 tier cap10 89 → 179 → 268 亿，中 tier 201 → 402 → 603 亿，高 tier 608 → 1216 → 1824 亿 | 探针 `p056_probe.py`（2026-12-16，已修正 h 日总成本口径） |
| F-10 | `execution_days` 分布（`p_cap=0.10`、`d_max=5`；`traded>0` 有限 trade cells n=288,251）：100 亿时需 >1 日 1.81%、>2 日 0.43%、不可在 5 日内完成 388 cells（0.13%）；184 亿时 >1 日 4.68%、>2 日 1.34%、不可完成 962（0.33%）；300 亿时 >1 日 8.46%、不可完成 2248（0.78%）；500 亿时 >1 日 12.87%、>2 日 5.64%、不可完成 5587（1.94%）；平均所需天数 100 亿 1.024 → 500 亿 1.218 | 探针 `p056_probe.py`；`backtest/execution/core/decay.py:65-78` |
| F-11 | 主延迟成本口径（形成期冻结权重经验曲线 `formation_decay_curve`，h_max=60）：72 个有效期；均值 `A(1)=-0.000319`、`A(2)=0.000016`、`A(3)=0.000161`；日边际 `m1=-0.000319`、`m2=0.000335`、`m3=0.000145`；均匀 h 日拆分延迟拖累（`Σ_{j=1}^{h-1}((h-j)/h)·m_j`）：h=2 月均 -0.000159（年化 **-0.1912%**，NW t **-0.90**），h=3 月均 -0.000101（年化 **-0.1210%**，NW t **-0.38**）——负号表示延迟反而略减损（样本内微弱，统计上不可区分） | 探针 `p056_probe.py`；`verify_capacity_impact.py:318-348` |
| F-12 | 延迟成本稳健性对照（old-vs-new 权重：`diff_j=(w_new−w_old)·(r−rb)` 于形成后第 j 日，71 期）：`new_day1` 均值 -0.000232（年化 -0.279%，t -0.66）、`diff_day1` 均值 -0.000323（年化 -0.387%，t -1.28）；old-vs-new 延迟拖累 h=2 年化 **-0.1935%**（t -1.28）、h=3 **-0.2521%**（t -1.14），与主口径同号（延迟略优、不显著） | 探针 `p056_probe_delay.py`（2026-12-16） |
| F-13 | 现有框架 `net(h)` 口径观察：`build_daily_panels` 用日频超额 AR(1) 得 `rho=0.1142` 且 `alpha0` 为月度超额均值（0.002629）；`net_curve` 用 `rho**h`（h=5/10/20 日）导致 `net(h)` 全负（旧工件 h=5/10/20 为 -1.56e7/-7.78e6/-3.89e6 元）。若把 `rho` 当日频保留率，延迟 1 日即损失约 89% 月度 alpha，与 F-11 实测（day1 边际 -0.03%/月、t -0.66）明显不一致；本批**不采用**该 `net(h)` 作为延迟成本主值，改以形成期经验曲线，并在报告披露该观察（不改生产） | `backtest/execution/shell/panels.py:766-779`；`backtest/execution/core/decay.py:81-89`；`out/capacity_calibration.json` |
| F-14 | 现行生产口径（P-046）已修复执行/容量 8 缺陷：默认 `cost_quantile='p95'`（真实数据成本 p95/median=5.389×）、`execution_days`、`sigma` 与标定同源（intraday 21d）、`capacity_constrained` 等；本批不改这些默认口径，沿用 `verify_capacity_impact.impact_panel` 逐票分布方式计算单/多日冲击，避免与旧报告口径断裂 | `spec/p046-execution-capacity-caliber/CHECKLIST.md` §13.4；`backtest/execution/shell/panels.py:719-915` |

---

## 3. 方案

| 方案 | 内容 | 结论 |
|---|---|---|
| **A（采纳）** | 新增独立研究脚本 `scripts/p056_multiday_capacity.py`：复用 `verify_capacity_impact.py` 的日频装配/冲击/容量函数与 `execution_days`；对 exQ1_EW_tradable 计算 h=1/2/3 日均匀拆分的参与率/冲击/净超额/容量/分层容量/`execution_days` 分布；延迟成本主口径用形成期冻结经验曲线 `formation_decay_curve`（边际日 alpha 加权），old-vs-new 权重对照；全样本日频 2020-2026 + 分钟窗 2020-2023 标定参数（c_effective=0.5、p_cap/d_max）分层披露；输出严格 JSON `out/p056_multiday_capacity.json` 与新建报告 `docs/analysis/PORTFOLIO_CAPACITY_MULTIDAY_RECOMPUTE.md`；旧报告加指针；不改生产默认路径、不升版本（3.18.3） | **采纳**（U-1=A / U-2=A / U-3=A / U-4=A） |
| B | 扩展 `scripts/verify_capacity_impact.py` 默认容量口径或改造 `backtest/execution` 的 `net(h)` | 否决：会变更默认路径/锚点或生产行为，需升版本与全量锚点重跑；用户裁决为独立研究批不改生产不升版本 |
| C | 直接使用现有 `net(h)` 的日 AR(1) `rho` 作为延迟 alpha 衰减率 | 否决：`rho` 为日频收益 AR(1) 而 `alpha0` 为月度均值，`rho**1` 即失去 ~89% 月度 alpha，与形成期经验曲线矛盾（F-13）；仅作为披露观察 |
| D | 只用分钟覆盖窗 2020-01~2023-03 做严格 `minutes` 复算，不外推 | 否决（U-3=A）：仅 39 月且缺 S2 后半段；改用全样本日频组合 + 分钟标定参数分层披露，外推期明确披露 |

**已否决的边界外方案**：修改 `backtest/execution/` / `scripts/verify_capacity_impact.py` 默认行为（超出「独立研究批、不改生产」）；将报告 md/JSON 纳入默认路径改写现行 `out/capacity_impact.json` 锚点；把 `formation_decay_curve` 的 day1 负超额直接解释为「延迟套利」（样本内不显著，仅作延迟拖累读数）。

---

## 4. 用户裁决（2026-12-16）

| # | 问题 | 裁决 |
|---|---|---|
| U-1 | P-056 批次范围 | **A：仅 #4 多日执行复算**（不含 #5 regime/极端月压力测试） |
| U-2 | 落地方式与版本 | **A：独立研究批、不改生产、不升版本**（保持 3.18.3；`out/capacity_impact.json` 锚点不变） |
| U-3 | 数据样本与证据等级口径 | **A：全样本日频（2020-02~2026-01）+ 分钟窗（2020-01~2023-03）标定参数分层披露**（2023-04 后外推显著披露） |
| U-4 | 新结论与旧报告落点 | **A：新建独立报告 `docs/analysis/PORTFOLIO_CAPACITY_MULTIDAY_RECOMPUTE.md` + 旧报告文首加指针**（旧报告保留历史快照） |

---

## 5. 影响面与不变式

- **生产行为**：零改动（不改 `backtest/execution/`、`scripts/verify_capacity_impact.py`、版本锚点、缓存键、数据文件）。
- **研究成果**：新增独立脚本 + 测试 + 严格 JSON 证据 + 新报告；旧报告仅文首加指针；roadmap #4 收口；结论预计将「保守 90-100 亿」细化为 h=1 基线（低 tier cap10 ≈ 89 亿，现行锚点）与 h=2/3 多日执行口径（低 tier ≈ 179/268 亿，需披露执行尾部与分钟窗外推）。
- **已有锚点**：`out/capacity_impact.json`（`597979DC…`）保持不变；`out/capacity_calibration.json` 旧工件不覆盖（新校准写 `out/p056_capacity_calibration.json`）。
- **未触面**：`backtest/execution` 默认 `cost_quantile='p95'`/`execution_days=1` 不变；`.gitignore` 下 `out/` 工件不跟踪；旧报告正文不修改（仅指针）。

---

## 6. 验收测试计划（T056-1~11）

| ID | 用例 | 文件 |
|---|---|---|
| T056-1 | `execution_days_profile` 合成输入：>1 日占比、不可完成占比、均值/分布正确 | `tests/test_p056_multiday_capacity.py::test_execution_days_profile` |
| T056-2 | `delay_drag_from_curve` 合成 A 矩阵：h=1/2/3 权重公式与 NaN 处理 | 同上 `test_delay_drag_from_curve` |
| T056-3 | 延迟拖累统计（年化均值/NW t/样本数）与负号口径 | 同上 `test_delay_stats` |
| T056-4 | 多日均匀拆分冲击恒等式（`traded/h` 等价于每日 p/h，含截断与无截断） | 同上 `test_multiday_impact_scaling` |
| T056-5 | 容量与分层容量 h 倍缩放（p95/p99/cap levels） | 同上 `test_capacity_scaling_h` |
| T056-6 | 脚本 CLI `--help` 退出码 0 + 复用 `verify_capacity_impact`/`execution_days` 合同 | 同上 `test_cli_help_and_import_contract` |
| T056-7 | 新报告结构/关键结论/无时间戳确定性 | 同上 `test_report_md_contract` |
| T056-8 | 旧报告指针 + roadmap #4 收口 + PROJECT_STATUS 状态 | 同上 `test_old_report_pointer_and_roadmap` |
| T056-9 | 版本零改动（3.18.3）、缓存键 `v2.4.0-cache`、保护面不变 | 同上 `test_no_version_bump_guard` |
| T056-10 | 脚本源码契约：复用既有函数、默认输出路径、不写 `out/capacity_impact.json` | 同上 `test_source_contract` |
| T056-11 | 严格 JSON 序列化：NaN/Inf → null，`json.loads` 严格解析通过 | 同上 `test_strict_json_sanitizer` |

---

## 7. 遗留与风险

| # | 项 | 处置 |
|---|---|---|
| R-1 | 分钟数据止于 2023-03-30；2023-04 后为日频外推 | 报告/工件 `evidence_warnings` 显著披露（U-3=A） |
| R-2 | 固定 h 日均匀拆分是简化模型（未建模日内 VWAP/TWAP、成交量日内分布、冲击跨日反馈） | 报告 §限制 披露；`execution_days` 分布提供尾部诊断 |
| R-3 | 延迟拖累在样本内为负（延迟略优）但不显著（|t|<1.3） | 仅报告读数与置信程度，不宣称延迟套利；提供 old-vs-new 稳健性对照 |
| R-4 | c 在分钟窗不可识别（r2 0.5606、点值超区间 → c_effective=0.5） | 沿用 P-046 默认回退 0.5，报告披露并保留 c=0.1/1.0 敏感性（或主值 0.5） |
| L-1 | 现有 `net(h)` 日 AR(1) rho 口径与月度 alpha0 量纲不匹配（F-13） | 仅披露，不修生产（U-2=A）；未来独立批次可评估 |
| L-2 | roadmap #5 流动性 regime/极端月压力测试 | 不在本批范围（U-1=A），留后续 |
| L-3 | 旧报告 2026-11-17 快照数值与现行锚点略有差异（数据刷新：低 tier 98→89 亿等） | 新报告以现行锚点为准并注明差异；旧报告原文保留 |
| L-4 | 分钟窗标定工件为 2026-11-22 既有 `out/capacity_calibration.json`（config_hash 1844c385…，v3.8.1 口径）；当前 P-046 代码 config_hash e9f3d667… 的全量分钟重跑因 39 月缓存重建耗时未完成 | 复用既有分钟窗工件并显式披露 vintage；c 不可识别回退 0.5 一致；P-046 cost_quantile 不改逐票 impact_panel 公式；报告 §2/§7 与 JSON `evidence_warnings` 留痕 |

---

## 8. 变更记录

| 版本 | 日期 | 变更 |
|---|---|---|
| 1.0 | 2026-12-16 | Step 1 初稿：RQ-1~RQ-4、F-1~F-14、方案 A-E、U-1~U-4=A、测试计划 T056-1~11、遗留与风险 |
| 1.1 | 2026-12-16 | Step 9/10 收口：修正 F-8/F-9 多日总冲击口径（=单日/√h，`impact_panel(aum/h)`）；F-7/L-4 标定工件 vintage 实况；审计 PASS_WITH_FIXES（0×P1/0×P2/3×P3）；状态 verified |
