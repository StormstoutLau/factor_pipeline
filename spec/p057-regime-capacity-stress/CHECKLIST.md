# 验收：流动性 regime / 极端月 exQ1 容量压力测试（P-057）

---
id: p057-regime-capacity-stress-CHECKLIST
type: checklist
version: 1.2
status: accepted
date: 2026-12-16
depends: [p057-regime-capacity-stress-IMPLEMENTATION]
---

> **基于实施**：[IMPLEMENTATION.md](./IMPLEMENTATION.md) v1.0；**基于设计**：[DESIGN.md](./DESIGN.md) v1.0
> **档位**：T1（独立研究脚本 + 测试 + 报告/spec/台账）；**版本**：保持 **3.18.3**（不升版本）
> **结论**：Step 1-10 完成；真实运行 exit 0 / 59 s（复审处置后重生成 52 s）、checks **11/11**、JSON 严格解析无非有限值/无时间戳（33,117 B、8 顶层键）、报告 9 章（13,409 B）；T057-1~11 首次 **2 failed / 9 passed**（4.14 s）→ 绿 **11 passed**（3.64 s），P-056/P-057 组合 **22 passed**（7.88 s）；`ruff check .` 通过；保护面为空、锚点 `597979DC…` 未变；全量 **2713 passed / 36 skipped / 0 failed**（1600.70 s，基线 2702/36/0 + 11）；Step 10 独立只读审计 **PASS_WITH_FIXES**（0×P1 / 0×P2 / 0×P3，已回填 §7）；异构复审 **PASS_WITH_FIXES**（0×P1 / 0×P2 / 2×P3 已处置，§7.1）→ **accepted**。

---

## 1. 用例验收（T057-1~11）

| ID | 用例 | 落点 | 结果 |
|---|---|---|---|
| T057-1 | `assign_regimes` 五分位/单调/非法输入 | `tests/test_p057_regime_capacity.py::test_assign_regimes` | ✅ |
| T057-2 | `regime_capacity_table` 分位/容量/分层切片 | 同上 `test_regime_capacity_table` | ✅ |
| T057-3 | `kappa_scenarios` 公式/键集/单调 | 同上 `test_kappa_scenarios` | ✅ |
| T057-4 | `window_capacity_profile` 窗长容量/AveW/降级 | 同上 `test_window_capacity_profile` | ✅ |
| T057-5 | `extreme_month_block` + `month_stress` | 同上 `test_extreme_month_block_and_stress` | ✅ |
| T057-6 | `capacity_by_horizon` h 倍缩放 | 同上 `test_regime_capacity_scaling_h` | ✅ |
| T057-7 | CLI `--help` + 函数导出契约 | 同上 `test_cli_help_and_import_contract` | ✅ |
| T057-8 | 新报告 9 章/关键读数/无时间戳/无 `NaN` | 同上 `test_report_md_contract` | ✅ |
| T057-9 | 两报告指针 + roadmap #5 + PROGRESS | 同上 `test_pointers_and_roadmap` | ✅ |
| T057-10 | 版本 3.18.3/缓存键/P-046/κ/窗口默认不变 | 同上 `test_no_version_bump_guard` | ✅ |
| T057-11 | 源码契约（复用 vci/p056/runner、默认输出独立、不写锚点） | 同上 `test_source_contract` | ✅ |

**计数**：首次 `pytest tests/test_p057_regime_capacity.py -q` → **2 failed / 9 passed**（4.14 s）；绿阶段 **11 passed**（3.64 s）。

---

## 2. 不变式核验（INV-1~8 / checks 11 项）

| # | 判据 | 证据 | 结果 |
|---|---|---|---|
| INV-1 | 全样本 h=1 基线与现行锚点 `out/capacity_impact.json` 逐位一致（≤1e-9） | 真实运行 `checks.anchor_reconcile=True`，9 项 `max_abs_diff` 全 0（base_net/turnover_ann/p95/p99/cap_p95_0.10/cap_p99_0.10/tier_low_cap10/impact@1e10/net@1e10） | ✅ |
| INV-2 | regime 分桶完备（73 月全部落入 Q1..Q5；15/14/15/14/15）；p95/p99 沿 Q1→Q5 单调不增、容量单调不减 | `checks.regime_partition_complete=True`、`checks.regime_monotone=True`；p95 8.753→2.937%、cap10 p95 114.24→340.51 亿 | ✅ |
| INV-3 | `min_regime`=Q1 cap10 p95 容量且=最小值；`median`=五容量中位数 | `checks.min_regime_worst=True`；min_regime 114.24 亿、median 196.81 亿 | ✅ |
| INV-4 | κ 同 cap 严格递减且 κ=1.0=Q1 cap p95 容量 | `checks.kappa_monotone=True`；cap10 114.24>76.16>57.12 亿；cap5/20 同 | ✅ |
| INV-5 | AveW 等权均值/spread/降级/primary 口径一致 | `checks.avew_consistent=True`；4 窗 179.83/180.60/180.43/188.63 亿 → avew 182.37 亿、spread 4.88%（<30% 不降级）、primary=avew | ✅ |
| INV-6 | 极端月 2024-02/2024-08 存在；最差总量月=2024-08-31；两极端月 p99≥全样本 p99、2024-08 p95≥全样本 p95；执行天数 profile 自洽 | `checks.extreme_months_present=True`、`checks.extreme_tail_elevated=True`、`checks.execution_profile_consistent=True`；2024-02 p99 19.35% vs 全样本 14.56%、2024-08 p99 31.37%/p95 8.63% | ✅ |
| INV-7 | 容量 h 倍缩放：所有 regime/极端月 × cap × p95/p99 × h∈{2,3} 满足 `cap_h=h×cap_1`（rel≤1e-9） | `checks.capacity_scaling_h=True`（`n_pairs` 覆盖 5 regime + 2 极端月）；Q1 228.49/342.73 亿等 | ✅ |
| INV-8 | 严格 JSON 无 NaN/Inf/时间戳；报告确定性可追溯；版本 3.18.3/缓存键不变/保护面空/锚点不变 | JSON 33,117 B 严格解析、无 `NaN`/`Infinity`/`generated_at`；报告 13,409 B 9 章；T057-8~11；保护面空；SHA256 `597979DC…` | ✅ |

---

## 3. 回归矩阵

| 命令 | 结果 |
|---|---|
| `python -m pytest tests/test_p057_regime_capacity.py -q` | 首次 **2 failed / 9 passed**（4.14 s）→ 绿 **11 passed**（3.64 s） |
| `python scripts/p057_regime_capacity.py --calibration-json out/capacity_calibration.json --output-json out/p057_regime_capacity.json --report-md docs/analysis/PORTFOLIO_CAPACITY_REGIME_STRESS.md` | **exit 0 / 59 s**（复审处置后重生成 52 s）；JSON 8 顶层键 33,117 B 无非有限值/无时间戳；`checks` **11/11**；报告 9 章 13,409 B |
| `python -m pytest tests/test_p056_multiday_capacity.py tests/test_p057_regime_capacity.py -q` | **22 passed**（7.08 s） |
| `ruff check .` | **All checks passed!** |
| `python -m pytest tests -q`（全量） | **2713 passed / 36 skipped / 0 failed**（1600.70 s，100 warnings；基线 2702/36/0 + 11） |
| 保护面 `git diff --stat -- backtest requirements.txt requirements.lock scripts/convert_legacy_pickles.py scripts/p030_ipca_bayes_research.py scripts/verify_capacity_impact.py` | **空**（零生产/默认脚本改动） |
| `out/capacity_impact.json` 锚点 SHA256 | **`597979DC7D6B4078145399C050EB2EE6D4847B1A95E335412D9EACC5F135E8E5`**（未变） |

---

## 4. 真实运行与工件

| 项 | 结果 |
|---|---|
| 标定工件 | 复用既有 `out/capacity_calibration.json`（2026-11-22，evidence_level=minutes，config_hash `1844c385…`，v3.8.1 口径；当前 `CalibrationConfig().config_hash()=e9f3d667…`）；`evidence_warnings` 记 `calibration_config_hash_vintage`、`minute_window_c_unidentifiable: c_effective=0.50`；c_calib_point=2.9107、c_r2=0.5606、c_identifiable=False → c_effective=0.5 |
| 严格 JSON 工件 | `out/p057_regime_capacity.json`（8 顶层键：meta/baseline/regimes/regime_summary/kappa/window_capacity/extreme_months/checks；33,117 B；`baseline.stress_excluded_months=["2026-01-31"]`；严格 JSON 无 NaN/Inf/时间戳；不纳入 git） |
| 新报告 | `docs/analysis/PORTFOLIO_CAPACITY_REGIME_STRESS.md`（13,409 B；§1 核心结论~§9 复现；确定性生成） |
| 基线 h=1 | base_net +2.78%（t 3.71）；p95≤10% 184 亿、p99≤10% 69 亿、低 tier 89 亿；100 亿冲击 0.94%、净 +1.84%（t 2.42）；锚点 9 项 max_abs_diff 全 0 |
| regime Q1/Q5 | Q1 cap10 p95 114.24 亿 / p99 46.92 亿 / 低层 58.63 亿 / p95 8.75% / p99 21.31%；Q5 340.51 亿 / 159.10 亿 / 228.65 亿 / 2.94% / 6.29%；min_regime 114.24 亿（62.1%）、median 196.81 亿 |
| regime 描述性 stress（100 亿） | Q1 毛超额年化 +0.29%、冲击 1.06%、净 -1.17%（t -0.77，n=15，仅描述）；Q5 +5.18%/0.72%/+4.09%（t 3.93，n=14） |
| 极端月 2024-02 | 2024-02-29（Q3，912.4 十亿，43.8%，4,413 cells）：p95 4.95%、p99 19.35%、cap10 p95/p99 202.07/51.68 亿；h=2 404.14/103.36 亿、h=3 606.21/155.05 亿；月度毛超额 -0.69%、冲击 0.14%、净 -0.86%；execution >1 日 2.15%、不可完成 0.02%、均值 1.035 |
| 极端月 2024-08 | 2024-08-31（Q1，样本最差总量月 589.6 十亿，1.4%，4,621 cells）：p95 8.63%、p99 31.37%、cap10 p95/p99 115.84/31.88 亿；h=2 231.69/63.76 亿、h=3 347.53/95.64 亿；月度毛超额 -0.40%、冲击 0.09%、净 -0.52%；execution >1 日 3.53%、不可完成 0.65%、均值 1.051 |
| κ 三情景（cap10） | κ=1.0/1.5/2.0 → 114.24 / 76.16 / 57.12 亿（cap5 57.12/38.08/28.56 亿；cap20 228.49/152.33/114.24 亿） |
| AveW 4 窗 | 24/36/48/60 窗 → 179.83/180.60/180.43/188.63 亿；avew 182.37 亿、spread 4.88%（<30% 不降级）、primary 182.37 亿 |
| 指针与台账 | P-056 报告与旧容量报告文首各加 P-057 指针（正文不改）；roadmap #5 ✅；§2 P3 摘要与 PROGRESS P-057 行同步 |

---

## 5. 版本/缓存/保护面

| 项 | 结果 |
|---|---|
| 版本 | 保持 **3.18.3**（不升版本；U-2=A） |
| 缓存键 | `v2.4.0-cache` 不变 |
| 生产改动 | 零（不改 `backtest/execution/`、`scripts/verify_capacity_impact.py`、版本锚点） |
| 锚点 | `out/capacity_impact.json` 不变（SHA `597979DC…`） |
| 新依赖 | 零 |

---

## 6. 遗留与偏离

见 DESIGN §7：R-1 分钟窗外推、R-2 regime 子样本仅描述、R-3 单月切片尾部、R-4 固定 h 拆分/h 缩放继承 P-056、R-5 2024-02 总量非最差月、L-1 生产 shell `window_capacity`/`average_capacity` 口径观察（仅披露）、L-2 roadmap #6/#7 留后续、L-3 标定 vintage、L-4 运行耗时 ~59 s。

---

## 7. Step 10 独立审计

| 项 | 结果 |
|---|---|
| 审计方式 | Step 10 独立只读审计：Explore 只读子代理，仅使用 Read/Grep/Glob/LS 等只读工具；不修改文件、不运行 pytest/python/命令 |
| 发现 | **0×P1 / 0×P2 / 0×P3**（仅收口中事项：CHECKLIST §7 审计回填与全量回归回填，均已在收口完成） |
| 总评 | **PASS_WITH_FIXES**（0×P1 / 0×P2 / 0×P3；无代码/口径/一致性缺陷） |
| 已核实要点 | 数学口径：`assign_regimes` 复用月末全市场 21 日 ADV 合计五分位（Q1 最差→Q5），`regime_capacity_table` 分位/`capacity_from_p95`/`tier_capacity` 切片正确，`kappa_scenarios` 的 `apply_kappa` 公式与单调性正确，`window_capacity_profile` 按 p95→容量→`average_capacity` 折算与 spread/degraded/primary 正确，`month_stress`（fee=2·turn·fee_bps/1e4、net=ex−fee−impact）与 `extreme_month_block`/`capacity_by_horizon`（`aum_ref/h` 与 `cap_h=h×cap_1`）正确；报告 §1~§9 与 JSON/spec 关键数字一致（184/114/341/202/52/116/32 亿、κ 114/76/57 亿、AveW 182 亿、h 缩放）；披露覆盖分钟窗外推、c 回退/vintage、regime 子样本描述性、单月切片、固定 h 拆分、2024-02/2024-08 角色差异与 `window_capacity` 口径观察；T057-1~11 为合成夹具不依赖 `E:\` 且覆盖公式/边界/契约；不改生产/版本 3.18.3/缓存键/锚点 |

### 7.1 异构复审（RULE-5，2026-12-16）

| 项 | 结果 |
|---|---|
| 复审方式 | 异构独立复审：**GLM-5.3-Flash 复审 DeepSeek-V4.1-Flash 实施**（RULE-5 基座异构成立）；复审人独立编写只读探针（临时脚本，不入库），从原始面板（`vci.build_panels` + 独立公式）重算并逐项对账 JSON/报告/锚点，共 **117 项对账全部通过** |
| 独立对账覆盖 | 锚点 base_net/turnover_ann/p95/p99；Q1~Q5 p95/p99/cap10 p95/p99/n_months（原始重算 vs JSON 逐位一致）；Q1 tier low cap10；2024-02/2024-08 p95/p99/cap10/h2/h3；κ 全组合 `cap·aum_ref/(worst_p95·κ)`；AveW 均值/spread/primary；regime×h×cap×p95/p99 全组合 `cap_h=h×cap_1`；p95 沿 Q1→Q5 单调不增、容量单调不减；最差总量月=2024-08-31；`min_regime==Q1 cap10 p95`；checks 11/11；strict JSON |
| 发现 | **0×P1 / 0×P2 / 2×P3**（均为报告措辞/披露 clarity，已当场处置）：**P3-1** 报告 §1/§4.2/§8 对「单月 vs 全样本」描述性对比使用「显著高于/弱于/抬升」措辞，违反项目「不宣称显著性」语言纪律 → 改「明显」×4 并重生成（`has_sig=False` 复核）；**P3-2** §3.3 Q5 有效月 14 vs 月份 15 未解释 → 探针证实排除月=2026-01-31（末月 market_value 停更不进入绩效），payload 增 `stress_excluded_months` + §3.3 动态脚注（链接数据缺口诊断） |
| 处置后复核 | 重生成 exit 0 / 52 s；checks 11/11；JSON 33,117 B（新增 `baseline.stress_excluded_months=["2026-01-31"]`）、报告 13,409 B（无「显著」措辞、含脚注）；T056+T057 组合 **22 passed**（7.88 s）；`ruff check` 通过；锚点 `597979DC…` 未变；全量 2713/36/0 不受影响（仅报告文本与 additive JSON 字段，无生产/测试语义变更） |
| 总评 | **PASS_WITH_FIXES**（0×P1 / 0×P2 / 2×P3 已处置） |

---

## 8. 变更记录

| 版本 | 日期 | 变更 |
|---|---|---|
| 1.0 | 2026-12-16 | Step 7/9 初稿/实测回填：T057-1~11 首次 2F/9P → 绿 11 passed；真实运行 exit 0 / 59 s、checks 11/11；全量/审计待回填 |
| 1.1 | 2026-12-16 | Step 10 收口：组合 22 passed（7.08 s）、全量 2713/36/0（1600.70 s）回填；审计 PASS_WITH_FIXES（0×P1/0×P2/0×P3）回填 §7；状态 accepted |
| 1.2 | 2026-12-16 | §7.1 异构复审（GLM-5.3-Flash 复审 DeepSeek-V4.1-Flash 实施）PASS_WITH_FIXES（0×P1/0×P2/2×P3 已处置：措辞「显著」→「明显」、§3.3 排除月动态脚注）；重生成工件 byte 更新（JSON 33,117 B / 报告 13,409 B） |
