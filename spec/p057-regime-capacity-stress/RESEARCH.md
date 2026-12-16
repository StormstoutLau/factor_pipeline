# 调研：流动性 regime / 极端月 exQ1 容量压力测试（P-057）

---
id: p057-regime-capacity-stress-RESEARCH
type: research
version: 1.1
status: verified
date: 2026-12-16
depends: []
upstream: [p056-multiday-capacity-recompute-CHECKLIST]
---

> **档位**：T1（新增 `scripts/p057_regime_capacity.py` + `tests/test_p057_regime_capacity.py` + 报告/spec/台账；不改生产模块与默认路径）；**版本裁决**：U-2=A **不升版本**（保持 **3.18.3**）
> **来源**：[PROJECT_STATUS.md](../../docs/PROJECT_STATUS.md) §2 roadmap #5；[PORTFOLIO_CAPACITY_IMPACT_STRESS.md](../../docs/analysis/PORTFOLIO_CAPACITY_IMPACT_STRESS.md) §8；[PORTFOLIO_CAPACITY_MULTIDAY_RECOMPUTE.md](../../docs/analysis/PORTFOLIO_CAPACITY_MULTIDAY_RECOMPUTE.md)；`out/capacity_impact.json`（现行锚点 `597979DC…`）；真实数据探针（2026-12-16，外部临时脚本 `p057_probe.py`，不入库）；用户问答裁决（U-1=A / U-2=A / U-3=A / U-4=A）

---

## 1. 问题与目标

| # | 问题 | 目标 |
|---|---|---|
| RQ-1 | 全样本 p95≤10% 容量 184 亿是「全样本均值」；在月末全市场成交额（21 日 ADV 合计）最差的 regime（Q1）下，exQ1 的 p95/p99 参与率、容量与分层容量收缩多少 | 按既有五分位 regime 口径输出 Q1~Q5 的 p50/p95/p99 参与率、cap 5/10/20% 容量、分层 cap10、min_regime 与 median |
| RQ-2 | 旧报告 §8 点名「样本含极端流动性收缩（2024-02）、未做成交量预测、容量对 regime 敏感」；极端月的尾部参与率、容量、冲击成本与执行天数压力如何 | 对 2024-02（旧报告所指）与样本最差流动性月 2024-08 单月复算 p95/p99、容量、100 亿锚点冲击/净超额与 `execution_days` 分布 |
| RQ-3 | 现有机制已提供 κ co-impact 三情景（1.0 / 1.5 / 2.0）与 AveW 4 窗（24/36/48/60，spread>0.30 降级）；压力边界如何；h=2/3 多日拆分能否缓释 regime 收缩 | 以最差 regime p95 为基准计算 κ 三情景容量；计算窗长容量与 AveW（spread/degraded/primary）；按 P-056 缩放律给出 Q1~Q5 与极端月 h=2/3 容量对照 |
| RQ-4 | 在不改生产默认路径、不升版本（3.18.3）前提下如何交付可复现证据、独立报告与台账收口 | 新增独立研究脚本 + 合成测试 + 严格 JSON + 新建独立报告；P-056 报告与旧容量报告文首加指针；roadmap #5 标 ✅ |

---

## 2. 事实（E1 本仓/实测）

| # | 事实 | 证据 |
|---|---|---|
| F-1 | 旧容量报告（2026-11-17 快照）§8 明确披露：「ADV 用过去 21 日，未做成交量预测 → 流动性收缩期低估参与率 → 容量随流动性 regime 下移；需压力测试」「样本 2020-2026，含极端流动性收缩 (2024-02) → 容量对 regime 敏感，报告的是全样本均值；极端月 p99 更高」；roadmap #5 状态「v3.8.0 机制已成 + v3.8.1 分钟面板接线已完成；真实 regime 复算尚未立项」 | `docs/analysis/PORTFOLIO_CAPACITY_IMPACT_STRESS.md` §7.2-2 / §8 L258/L262；`docs/PROJECT_STATUS.md` roadmap #5（L218） |
| F-2 | P-056 已建立现行基线（h=1，锚点口径）与多日缩放：h=1 基础净超额 0.027769（t 3.7093）、100 亿净 0.0183897（t 2.4194）、p95≤10% 容量 183.96 亿、p99≤10% 68.70 亿、低/中/高 tier cap10 = 89.34 / 201.00 / 607.96 亿；h=2/3 固定均匀拆分下容量按 h 倍缩放（p95≤10% 367.91 / 551.87 亿，低层 178.69 / 268.03 亿） | `out/capacity_impact.json` `results.exQ1_EW_tradable`；`docs/analysis/PORTFOLIO_CAPACITY_MULTIDAY_RECOMPUTE.md` §3/§5 |
| F-3 | 现行锚点 `out/capacity_impact.json`（v3.18.3，2026-12-15，SHA256 `597979DC…`）exQ1_EW_tradable 读数：`base_net=0.027769175762874333`、`base_net_t=3.709345773955584`、`turnover_ann=1.9436980601175724`、`n_months=72`；1e10 行 `p95=0.05436067345603368`、`p99=0.14555599685891407`、`impact_sqrt_c0.5=0.009379445296912085`、`net_sqrt_c0.5=0.018389730465962244`；容量 `0.10.p95=18395651422.69`、`0.10.p99=6870208178.16`；`tiers.10000000000.low.cap10_aum=8934370395.59` | `out/capacity_impact.json` `results.exQ1_EW_tradable` |
| F-4 | 现有机制（v3.8.0）位于 `backtest/execution/shell/runner.py`：`regime_capacity(values)` 返回 `regimes / min_regime / median`；`apply_kappa(p95, aum_ref, cap, kappa, capacity_fn)=capacity_fn(p95*kappa, aum_ref, cap)`，情景键取 `sorted(set((1.0, cfg.kappa, 2.0)))`（`cfg.kappa=1.5`）；`average_capacity(values)` 返回 `avew`（等权均值）、`spread=(max-min)/abs(median)`、`degraded=spread>0.30`、`primary=min if degraded else avew`；`CalibrationConfig.windows=(24, 36, 48, 60)`、`p_cap=0.10`、`d_max=5` | `backtest/execution/shell/runner.py:101-135, 661-673`；`backtest/execution/config.py:29-36` |
| F-5 | `build_portfolio_panels`（W7）已内建 regime / 窗口计算：`adv=P['amt_m']` 为月末快照的 21 日滚动日均成交额（元）；`amt_total=adv.sum(axis=1).dropna()` 即全市场 21 日 ADV 合计；按 `pd.qcut(amt_total.rank(method='first'), 5, labels=['Q1'..'Q5'])` 分 5 个 regime 并按 regime 内月份计算 `p95(part)`；`window_capacity[str(width)]` 为各窗长（24/36/48/60）滚动 `p95` 参与率的中位数；`part=(traded*1e10)/adv`，`traded=month_trades(w)` | `scripts/verify_capacity_impact.py:144-155, 351-402`；`build_panels` L126-128 |
| F-6 | **口径观察（不改生产）**：`build_portfolio_panels` 的 `window_capacity` 值为「月窗 p95 参与率中位数」（如 0.0556），而 `runner.average_capacity` 的 docstring 与测试（`test_execution_capacity.py` 中 `{"24": 12e9, ...}`）按容量值聚合；即生产 shell 路径把参与率直接传入 `average_capacity`。本批按容量口径先折算 `cap*aum_ref/p95` 再聚合（与 `regime_p95 → capacity` 语义一致），并在报告披露该观察（L-1），不改生产 | `scripts/verify_capacity_impact.py:374-384`；`backtest/execution/shell/runner.py:112-130, 671-673`；`tests/test_execution_capacity.py:28-33` |
| F-7 | 探针用当前代码重算全样本（h=1，AUM=1e10）：p95=0.05436067345603368、p99=0.14555599685891407、cap10 p95=18395651422.69、cap10 p99=6870208178.16，与现行锚点 F-3 逐位一致；说明可复用 `verify_capacity_impact.build_panels/make_weights/month_trades/impact_panel/capacity_from_p95/tier_capacity` 作为 P-057 数据层 | 外部临时探针 `p057_probe.py`（2026-12-16）；与 F-3 对照 |
| F-8 | 探针五分位 regime（样本 73 个月末；分桶月份数 Q1~Q5 = 15/14/15/14/15；交易 cells 55,754/54,245/59,261/53,125/65,866；regime 内全市场 21 日 ADV 合计均值 704.8/828.2/951.3/1141.6/1888.1 十亿元）：**Q1（最差）** p50=0.000732、p95=0.087531、p99=0.213124 → cap10 p95 **114.24 亿**、p99 **46.92 亿**；**Q2** p95=0.067664、p99=0.174333 → 147.79 / 57.36 亿；**Q3** p95=0.050809、p99=0.130438 → 196.81 / 76.66 亿；**Q4** p95=0.045157、p99=0.117814 → 221.45 / 84.88 亿；**Q5（最好）** p95=0.029368、p99=0.062853 → 340.51 / 159.10 亿。`min_regime`=Q1 114.24 亿（为全样本 183.96 亿的 62.1%）、`median`=Q3 196.81 亿；p95 与容量沿 Q1→Q5 单调 | 探针 `p057_probe.py`；F-3 全样本对照 |
| F-9 | 探针极端月：**2024-02**（`2024-02-29`，旧报告所指）：全市场 21 日 ADV 合计 912.38 十亿元、样本第 44 百分位（Q3）、4,413 cells，p50=0.000550、p95=0.049488、**p99=0.193490** → cap10 p95 **202.07 亿**、p99 **51.68 亿**（p99 容量较全样本 68.70 亿 -24.8%，p95 容量反高于全样本）；**2024-08**（`2024-08-31`，样本最差流动性月）：ADV 合计 589.55 十亿元（73 月最低，Q1）、4,621 cells，p50=0.000809、p95=0.086324、**p99=0.313663** → cap10 p95 **115.84 亿**、p99 **31.88 亿**（较全样本 p95 -37.0%、p99 -53.6%） | 探针 `p057_probe.py` |
| F-10 | 探针样本最差 5 月（全市场 21 日 ADV 合计）：2024-08（589.55 十亿）、2020-05（626.06）、2020-04（627.78）、2024-07（658.03）、2020-01（696.54）；最高月 2026-01（3008.88 十亿）。**2024-02 并非总量最差月**（排名 44 百分位，Q3），其压力主要体现在 p99 尾部（0.1935 vs 全样本 0.1456）；最差流动性月 2024-08 的 p95/p99 均显著高于全样本。两侧均提示「极端月」需同时看总量 regime 与尾部 p99 | 探针 `p057_probe.py` |
| F-11 | 探针窗长容量（cap10 p95，`windows=(24,36,48,60)`，窗内滚动 p95 参与率中位数 → 容量）：24 窗 median p95=0.055609 → **179.83 亿**；36 窗 0.055370 → **180.60 亿**；48 窗 0.055422 → **180.43 亿**；60 窗 0.053013 → **188.63 亿**；等权均值（avew）=（179.827+180.605+180.433+188.632）/4=**182.37 亿**，spread=(188.632−179.827)/median(180.519)=**4.87%** < 30% → 不降级（primary=avew） | 探针 `p057_probe.py`；`runner.average_capacity` 口径 F-4 |
| F-12 | 数据窗口与标定：日频 `E:\Ashare_data` 2020-01-31~2026-01-31（73 个月末、72 有效绩效月）；分钟窗 2020-01-31~2023-03-31（实际止 2023-03-30，39 月）；**2024-02 与 2024-08 均位于分钟窗外** → 属日频外推区（显著披露）。标定复用 `out/capacity_calibration.json`（2026-11-22，evidence_level=minutes，config_hash `1844c385…`，当前 `CalibrationConfig().config_hash()=e9f3d667…`；`c_calib_point=2.9107`、`c_r2=0.5606`、`c_identifiable=False` → `c_effective=0.5`）；P-056 `load_calibration` 已实现回退与 `calibration_config_hash_vintage` warning，本批直接复用 | `docs/analysis/PORTFOLIO_CAPACITY_MULTIDAY_RECOMPUTE.md` §2/§7；`out/capacity_calibration.json`；`scripts/p056_multiday_capacity.py:238-313` |
| F-13 | h=2/3 容量缩放律（P-056 已验证）：固定均匀拆分下 `cap_h = h × cap_1`（p95/p99 与分层同）；本批按同一缩放律给出 Q1~Q5 与极端月 h=2/3 容量对照（不重算延迟成本与净超额，仅容量缩放） | `docs/analysis/PORTFOLIO_CAPACITY_MULTIDAY_RECOMPUTE.md` §5；`spec/p056-multiday-capacity-recompute/DESIGN.md` D3/INV-2 |
| F-14 | 既有可复用基础设施与契约：`verify_capacity_impact.py` 提供 `build_panels/make_weights/month_trades/impact_panel/evaluate/tier_capacity/capacity_from_p95/nw_t/AUM_GRID/VARIANTS/FEE_BPS`；`p056_multiday_capacity.py` 提供 `write_strict_json/jsonable/load_calibration/participation_quantiles/capacity_table/multiday_impact/execution_days_profile`；`tests/test_p056_multiday_capacity.py` 为合成夹具（不依赖 E:\）+ CLI/源码/版本/报告契约测试范式；`out/capacity_impact.json` 为只读锚点（SHA `597979DC…`） | `scripts/verify_capacity_impact.py`；`scripts/p056_multiday_capacity.py`；`tests/test_p056_multiday_capacity.py` |

---

## 3. 方案

| 方案 | 内容 | 结论 |
|---|---|---|
| **A（采纳）** | 新增独立研究脚本 `scripts/p057_regime_capacity.py`：复用 `verify_capacity_impact.py` 日频装配/冲击/容量函数、`p056_multiday_capacity` 的严格 JSON/标定加载/参与率/容量/多日冲击/执行天数函数、`backtest.execution.shell.runner` 的 `regime_capacity/apply_kappa/average_capacity` 机制；对 exQ1_EW_tradable 按月末全市场 21 日 ADV 合计五分位（Q1 最差→Q5）与极端月（2024-02、2024-08）复算参与率/容量/分层容量、κ∈{1.0,1.5,2.0} 情景、AveW 4 窗（24/36/48/60）；主口径 h=1，附 h=2/3 容量缩放对照；输出严格 JSON `out/p057_regime_capacity.json` + 新建独立报告 `docs/analysis/PORTFOLIO_CAPACITY_REGIME_STRESS.md`；P-056 报告与旧容量报告文首加指针；roadmap #5 收口；不改生产默认路径、不升版本（3.18.3） | **采纳**（U-1=A / U-2=A / U-3=A / U-4=A） |
| B | 把 regime/κ/AveW 结果接入生产 `backtest/execution/shell` 输出或锚点 JSON | 否决（U-2=A）：会改生产默认路径/锚点并需升版本；且发现在产 shell 的 `window_capacity` 单位观察（F-6），不宜在研究批顺手改生产 |
| C | 改 `scripts/verify_capacity_impact.py` 默认输出吸收 regime 结果 | 否决（U-2=A）：会改变现行验证脚本行为并触发 `out/capacity_impact.json` 锚点重跑；独立脚本可完全复用其函数 |
| D | 只做 2024-02 单月复算，不做五分位 regime / κ / AveW | 否决（U-3=A）：无法回答「流动性格局分层」的主要问题，且 2024-02 并非总量最差月（F-10） |

**已否决的边界外方案**：修改 `backtest/execution/` 或 `scripts/verify_capacity_impact.py` 默认行为（超出独立研究批约束）；把单月截面分位当作可统计 t 值的推断（单月/每 regime n≈15 月仅作描述）；把 regime 容量 min 值当作可承诺容量或用于交易决策（仅证据级压力边界）。

---

## 4. 用户裁决（2026-12-16）

| # | 问题 | 裁决 |
|---|---|---|
| U-1 | P-057 批次范围与组合口径 | **A：exQ1_EW_tradable，h=1 主 + h=2/3 容量缩放对照**（五分位 regime + 极端月 2024-02/2024-08 + κ 三情景 + AveW 4 窗） |
| U-2 | 落地方式与版本 | **A：独立研究批，不改生产、不升版本**（保持 3.18.3；`out/capacity_impact.json` 锚点不变） |
| U-3 | regime 定义与压力情景口径 | **A：复用既有五分位（月末 21 日 ADV 全市场合计，Q1 最差→Q5）+ 极端月 2024-02 与最差月 2024-08 + κ∈{1.0,1.5,2.0} 作用于最差 regime p95 + AveW 24/36/48/60 + spread>0.30 降级；分钟窗止 2023-03 外推披露** |
| U-4 | 新结论与旧报告落点 | **A：新建独立报告 `docs/analysis/PORTFOLIO_CAPACITY_REGIME_STRESS.md` + P-056 报告与旧容量报告文首加指针**（旧报告正文保留） |

---

## 5. 影响面与不变式

- **生产行为**：零改动（不改 `backtest/execution/`、`scripts/verify_capacity_impact.py`、`out/capacity_impact.json`、版本锚点、缓存键、数据文件）。
- **研究成果**：新增独立脚本 + 合成测试 + 严格 JSON 证据 + 新建报告；P-056 报告与旧容量报告仅文首加指针；roadmap #5 标 ✅；结论给出五分位 regime 容量（Q1 最差 cap10 p95 114 亿 / p99 47 亿，min_regime=Q1 为全样本 62.1%，median=197 亿）、极端月压力（2024-02 p99 cap10 52 亿；2024-08 p95 116 亿 / p99 32 亿）、κ 三情景（≈114/76/57 亿）、AveW≈182 亿（spread≈4.9%）与 h=2/3 缩放对照。
- **已有锚点**：`out/capacity_impact.json`（`597979DC…`）保持不变；`out/capacity_calibration.json` 不覆盖。
- **未触面**：`backtest/execution` 默认 `cost_quantile='p95'`/`execution_days=1` 不变；`.gitignore` 下 `out/` 工件不跟踪；旧报告正文不修改（仅指针）。

---

## 6. 验收测试计划（T057-1~11）

| ID | 用例 | 文件 |
|---|---|---|
| T057-1 | `assign_regimes` 五分位分配（单调/确定性/非法输入） | `tests/test_p057_regime_capacity.py::test_assign_regimes` |
| T057-2 | `regime_capacity_table` 分位/容量/分层切片公式 | 同上 `test_regime_capacity_table` |
| T057-3 | `kappa_scenarios` 公式、键集与单调性 | 同上 `test_kappa_scenarios` |
| T057-4 | `window_capacity_profile` 窗长 p95/容量/AveW/spread/降级 | 同上 `test_window_capacity_profile` |
| T057-5 | 极端月块 + 单月压力计算（`month_stress`） | 同上 `test_extreme_month_block_and_stress` |
| T057-6 | regime/极端月容量 h 倍缩放恒等式 | 同上 `test_regime_capacity_scaling_h` |
| T057-7 | CLI `--help` 退出码 0 + 函数导出契约 | 同上 `test_cli_help_and_import_contract` |
| T057-8 | 新报告章节/关键读数/无时间戳/不出现 NaN | 同上 `test_report_md_contract` |
| T057-9 | P-056 报告与旧报告指针 + roadmap #5 + PROGRESS | 同上 `test_pointers_and_roadmap` |
| T057-10 | 版本 3.18.3/缓存键/P-046 默认不变 | 同上 `test_no_version_bump_guard` |
| T057-11 | 源码契约（复用 vci/p056/runner、默认输出独立、不写锚点） | 同上 `test_source_contract` |

---

## 7. 遗留与风险

| # | 项 | 处置 |
|---|---|---|
| R-1 | 分钟数据止 2023-03-30，2024-02/2024-08 及 2023-04 后均为日频外推 | 报告 §2/§8 与 JSON `evidence_warnings` 显著披露；c 沿用 `c_effective=0.5` |
| R-2 | 每个 regime 仅 14-15 个月，regime 内净超额/impact 为描述性子样本（t 值不具推断力） | 报告标注 n 与「仅描述」；不据此做显著性结论 |
| R-3 | 极端月为单月切片（约 4.4~4.6 千 cells），分位尾部受单月样本影响 | 只作压力情景读数，不外推为概率；与全样本/regime 并列对照 |
| R-4 | 固定 h 日均匀拆分假设与 h 倍缩放继承自 P-056；本批不重算延迟成本 | 报告 §6/§8 说明适用条件；h=2/3 仅容量缩放对照 |
| R-5 | 2024-02 在总量口径并非最差月（Q3），压力体现在 p99 尾部；最差总量月为 2024-08 | 报告并列两个极端月并解释差异；不混称 |
| L-1 | 生产 shell `average_capacity` 直接接收 `window_capacity` p95 参与率值（F-6 观察） | 本批按容量口径折算后聚合，报告 §8 披露观察，不改生产 |
| L-2 | roadmap #6 exQ1 覆盖层工程化、#7 低风险倾斜表达研究 | 不在本批范围（U-1=A），留后续 |
| L-3 | 标定工件 vintage（config_hash 1844c385… vs 当前 e9f3d667…）与 c 不可识别回退 0.5 | 复用 P-056 `load_calibration` 并显式披露 |
| L-4 | `out/capacity_impact.json` 锚点仅含全样本，不含 regime_p95/window_capacity | 本批以锚点全样本基线对账 + 独立 JSON 存 regime 证据；不改锚点 |

---

## 8. 变更记录

| 版本 | 日期 | 变更 |
|---|---|---|
| 1.0 | 2026-12-16 | Step 1 初稿：RQ-1~RQ-4、F-1~F-14、方案 A-D、U-1~U-4=A、测试计划 T057-1~11、遗留与风险 |
| 1.1 | 2026-12-16 | Step 9/10 收口：真实运行 exit 0 / 59 s、checks 11/11、T057-1~11 绿 11 passed；全量 **2713 passed / 36 skipped / 0 failed**（1600.70 s）；Step 10 审计 PASS_WITH_FIXES（0×P1/0×P2/0×P3）；状态 verified |
