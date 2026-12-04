# 审查验收 Checklist：P-041 生产分类决策统计证据接入

---
id: p041-classifier-statistical-evidence-CHECKLIST
type: design
version: 1.1
status: verified
date: 2026-12-04
depends: [p041-classifier-statistical-evidence-IMPLEMENTATION, p041-classifier-statistical-evidence-DESIGN]
upstream: null
---

> **Feature**: 生产诊断标签采用「先验阈值 + `(0.40, 0.80)` 仲裁区内 τ_μ × VR 投票」双判据；`ClassificationResult` 加法暴露 `tau_mu` / `vr_z2` / 来源标识；`FactorType` 与执行管道不变；产出 before/after 快照。
> **创建日期**: 2026-12-04
> **状态**: **done**（Step 7 立项 **48 项** → Step 8 异构一致性复核 **PASS_WITH_FIXES**（0×P1/0×P2/5×P3 就地修复，见 §1.6；C-1~C-6 全过 6/48；G-5 回填 IMPL）；**Step 9 TDD 完成**：T041 **17 passed**；性能 0.019 s / 0.288 s（`out/p041_perf.json`）；全量 **2419 passed / 36 skipped / 0 failed**（962.43 s）；**Step 10 ADD 审计完成（2026-12-04）**：1×P3 就地修复（INV-4 补 config 阈值机械断言 T041-a3，测试 17→18），**48/48 验收通过**；收口全量 **2420 passed / 36 skipped / 0 failed**（999.87 s））
> **Spec 步骤**: Step 7-8, 10
> **档位**: **T1** ｜ **包版本**: 3.12.1 → **3.13.1**（patch，假设 P-040 先发 3.13.0）｜ **新依赖**: 0
> **基线**: P-040 收口后实际 **2402 passed / 36 skipped / 0 failed**；本批全量实际 **2420**（≥2416 目标；Step 10 收口复验）
> **执行约束**: Step 9 须经用户确认后执行；生产代码未改动前本清单全部 ☐。
> **基于实施**: [IMPLEMENTATION.md](./IMPLEMENTATION.md)（v1.1 verified）
> **基于设计**: [DESIGN.md](./DESIGN.md)（v1.1 verified；D1-D8 / INV-1~10）
> **基于调研**: [RESEARCH.md](./RESEARCH.md)（v1.1 verified；F-1~F-11 / U-1~U-5）

**DoR 口径**：`S8` = 三对文档一致性通过；`S9` = 代码改动完成且定向测试绿；`S9+Snap` = 另需快照/性能工件；`S10` = 全量回归与版本收口完成。
**证据出口**：测试名 / `out/` 工件 / grep 读数 / `git diff`；**禁止无证据的 ✅**（SPEC_PROCESS Step 7）。

**Step 7 派生声明**（Step 8 判定是否回填 DESIGN / IMPL）：
1. 区内 `eligible` 时 `label_source="stat_test"` **一律**标注（含投票标签 == 先验 argmax）——与 DESIGN D4（Step 4 R-2 修复后已要求无条件标注）**一致而非超集**（Step 8 R-5 订正）→ G-1。
2. `evidence()` 的 `non_finite` 判定为「**全**非有限」（`np.isfinite(arr).any()` 为 False），非「含 NaN」→ G-2。
3. classifier 版 `get_classification_summary`（`classifier.py` L222）与 pipelines 版同步加列（DESIGN §4.4 只写 pipelines 版）→ G-3。
4. 快照脚本使用确定性合成 3 因子（ar1≈0.42/0.62/0.95，seed=20261204），非真实面板（DESIGN §10.1 未定数据来源）→ G-4。
5. 新增 **T041-15**（统计内部异常捕获）：IMPLEMENTATION §6 误把该场景挂到 T041-13（融合路径），实际无对应用例 → G-5；本批测试数由 14 调为 15。

---

## 1. 文档一致性验收（Step 8）

| # | 检查对 | DoR | DoD（可观察） | 结果 |
|---|---|---|---|---|
| C-1 | RESEARCH → DESIGN | S8 | D1←F-3/F-4（路由唯一来源 + 下游消费面）；D2←F-2/F-5；D3←F-5/F-6；D4←F-1/F-2/F-5；D5←F-4 + 验收②③（快照）；D6←F-10/F-11；D7←F-7（Step 2 勘误）；D8←F-1/F-8（阈值常量 + 生产 0 调用→默认开启动机）。F-1~F-11 无悬空；U-1~U-5 齐备；R-1/R-2 修正口径已进入 D2/D3 | ✅（R-1 修复后闭合：原 D5←F-7/F-10/F-11 错挂——F-7 属 D7、F-10/F-11 属 D6；D1 补 F-4；D5 补验收②③） |
| C-2 | DESIGN → IMPLEMENTATION | S8 | D1→§3.3 要点 5-6；D2→§3.2 要点 3；D3→§3.1 + §4.1；D4→§3.2 要点 2-4 + §4.3；D5→§3.3 要点 1-3；D6→§1 概述（`factor_lag_days=0` 维持）+ §3.3 要点 5（路由不动，约束性决策无独立实施节）；D7→§3.3 要点 3 + §8.3；D8→§3.3 要点 1+6 + §5.3。INV-1~10→§7 十行；DESIGN §7 六行错误→IMPL §6 六行 | ✅（R-2 修复后闭合：原 D6→§3.3 要点 4 错挂——要点 4 为汇总列；D8 补要点 1） |
| C-3 | IMPLEMENTATION → CHECKLIST | S8 | §3.1→F-1/I-1/I-2；§3.2→F-2~F-6/I-3~I-5；§3.3→F-8/F-9/I-5；§3.4→F-7；§4→I-1~I-4；§5.3→K-1~K-4；§8.1→T041-1~14 + G-5（T041-15）全覆盖；§10 五步→F 组无遗漏 | ✅（grep 读数：IMPL §8.1 表 T041-1~15 十五行齐（G-5 回填后）；CHECKLIST F/I/E/V/K 引用测试号逐一存在） |
| C-4 | 术语一致 | S8 | `StatEvidence` / `vote_label` / `eligible` / `tau_mu` / `vr_z2` / `stat_test_status` / `label_source` / `prior_type` / `prior_prob` / `enable_stat_evidence` / `not_applied` / `not_testable` 四文档同拼写；中文正文用「仲裁区」，`boundary zone`（英文短语）仅在引用 PROGRESS 验收标准原文与 CHANGELOG 文案语境出现（RESEARCH L13/L26/L244/L270、DESIGN L13、IMPL L453）；`boundary_zone`（下划线）仅在死代码方法名 `_is_in_boundary_zone` 语境 | ✅（R-3 修复后一致；grep 读数如上，无项目术语级漂移） |
| C-5 | 派生需求登记 | S8 | 五项派生各有出口：G-1→F-2/F-5；G-2→E-3；G-3→I-5；G-4→F-7；G-5→E-6/T041-15；Step 8 判定是否回填 | ✅ 5 项派生各有出口；**Step 8 裁决**：G-1 无需回填（IMPL 与 DESIGN D4 本就一致，R-5 订正声明）；G-2/G-3/G-4 **不回填**（IMPL 精化且理由已注：全非有限判定 / 两处汇总列 / 合成因子数据源）；**G-5 回填 IMPL**（修错：§6 测试号 T041-13→T041-15、§8.1 补行、测试数 15，已落地） |
| C-6 | 断言延续 + 互链 | S8 | 三文档 `depends` + P-044 DESIGN 链接闭合；J 类外部断言未被升级；ADR N/A（D1/D8 属 Type-2，DESIGN §11.2 已声明） | ✅（grep 读数）depends 链 RESEARCH→DESIGN→IMPL→CHECKLIST 闭合（DESIGN `depends` 含 p044-signal-return-alignment-DESIGN）；同目录链接全可达；RESEARCH 外部引用 T2/⚠️ 标记未被升级；ADR N/A |

### 1.6 Step 8 复审记录（2026-12-04，异构 pass）

> **异构声明**：CHECKLIST v1.0 由 DeepSeek-V4.1-Flash 会话立项；本复核由 GLM-5.3-Flash 会话执行 → RULE-5 异构复审。

**复审方式**：① 三对文档逐行比对（RESEARCH F-1~F-11 ↔ DESIGN D1-D8 证据行、DESIGN §3/§4/§6/§7/§8 ↔ IMPL §3/§4/§6/§7/§8、IMPL §3/§8/§10 ↔ CHECKLIST §2-§7）；② 机械校验——grep `boundary_zone|boundary zone`（RESEARCH 8 处 / DESIGN 2 处 / IMPL 1 处，全为方法名或验收原文引用语境）、grep `T041-13|T041-14|T041-15`（确认 §6 L343 错挂 vs §8.1 L385）、F 编号悬空（F-1~F-11 全存在）、`depends` 链闭合、DESIGN §6 快照行字段逐一计数（13 个）。

**结论：PASS_WITH_FIXES**——0×P1 / 0×P2 / 5×P3，均就地修复；C-1~C-6 全部通过（6/48）。

| # | 级别 | 发现 | 处置 |
|---|---|---|---|
| R-1 | P3 | C-1 映射错挂：D5←F-7/F-10/F-11（F-7 属 D7 性能、F-10/F-11 属 D6 PIT）；D1 漏 F-4（下游消费面）；D5 依据应为 F-4 + 验收②③；D8 漏 F-8 | C-1 修正（见上表） |
| R-2 | P3 | C-2 D6→§3.3 要点 4 错挂（要点 4 为汇总列，非 PIT）；D8 落点漏要点 1（开关关闭分支） | C-2 修正：D6→§1 概述 + §3.3 要点 5；D8→要点 1+6 + §5.3 |
| R-3 | P3 | C-4 「无 `boundary_zone` 残留」声明过强：`boundary zone` 英文短语在 RESEARCH/DESIGN/IMPL 有合法出现（引用 PROGRESS 验收标准原文） | C-4 收窄为分语境声明（英文短语=引用语境；下划线=方法名） |
| R-4 | P3 | F-7 写「12 字段」，DESIGN §6 快照行实为 **13** 字段（逐项计数：factor…reason） | F-7 订正 13 并列字段清单 |
| R-5 | P3 | 派生声明 1 称 G-1 是「DESIGN D4 的超集语义」——D4（Step 4 R-2 修复后）已要求区内 eligible 无条件 `label_source="stat_test"`，IMPL 与 D4 一致而非超集 | 声明订正为「一致而非超集」；G-1 裁决改为无需回填 |

**Step 8 裁决（派生回填）**：G-1 无需回填；G-2/G-3/G-4 不回填（IMPL 唯一权威定义）；**G-5 回填 IMPL**——§6 错误表测试号 T041-13→T041-15、§8.1 补 T041-15 行、编排组测试数 4→5（合计 15）、§10 Step 3 同步（已落地，见 IMPL §13 末「Step 8 裁决回填」）。

**机械读数**：F 编号悬空 0；`depends` 链四文档闭合；快照行字段计数 13；T041-15 在 IMPL §6/§8.1/§10 三处一致；生产模块零改动（Step 9 未启动）。

## 2. 功能验收

| # | 项（决策） | DoR | DoD（可观察） | 证据出口 | 结果 |
|---|---|---|---|---|---|
| F-1 | D3 读数一致 | S9 | `evidence().tau_mu/vr_z2` 与 `_compute_panel_df_tau` / `_panel_variance_ratio` 直算逐值相等；`vote_label` 与 `classify` 一致 | T041-2 | ✅ |
| F-2 | D2 区内 static | S9 | stationary & VR 拒绝 → `static`，`label_source="stat_test"`，`stat_test_status="run"` | T041-4 | ✅ |
| F-3 | D2 区内 dynamic | S9 | stationary & VR 不拒绝 → `dynamic`，来源标注同上 | T041-5 | ✅ |
| F-4 | D2 区内 mixed | S9 | 非 stationary → `mixed`，来源标注同上 | T041-6 | ✅ |
| F-5 | D2 区外不变 | S9 | `ar1=0.30/0.85` → 标签 == 先验，`label_source="prior"` | T041-3 | ✅ |
| F-6 | D2 不可检验 | S9 | `T=8` / `N=5` → `not_testable`，标签保持先验，读数 None | T041-7 | ✅ |
| F-7 | D5 快照工件 | S9+Snap | `out/p041_boundary_before_after.json` 的 `rows[]` 含 DESIGN §6 全部 **13 字段**（factor/ar1_median/in_zone/tau_mu/vr_z2/tau_crit/is_stationary/vr_rejects/prior_type/prior_prob/after_type/label_source/reason，Step 8 R-4 订正 12→13）；md 表头一致 | T041-11 + 工件 | ✅ |
| F-8 | D5 融合路径 | S9 | descriptions 非空 → `stat_test_status="not_applied"`；desc 为空因子同标 | T041-13 | ✅ |
| F-9 | D8 开关回退 | S9 | `enable_stat_evidence=False` → 标签与 3.12.1 逐例一致，且 `evidence` 零调用 | T041-14 | ✅ |

## 3. 接口验收

| # | 接口 | DoR | DoD | 结果 |
|---|---|---|---|---|
| I-1 | `StatisticalClassifier.evidence` | S9 | 签名与 DESIGN §4.1 一致；`StatEvidence` 8 字段齐全；早退返回占位数组不抛错 | ✅ |
| I-2 | `StatisticalClassifier.classify` | S9 | 签名不变；早退仍返回 `'static'`；其余返回 `vote_label` | ✅ |
| I-3 | `AdaptiveFactorClassifier.classify` | S9 | `evidence` 为可选关键字；`None` 时行为与 3.12.1 一致；缺属性防御生效 | ✅ |
| I-4 | `batch_classify` | S9 | `evidence_map=None` 与旧行为一致；按因子名取证据 | ✅ |
| I-5 | 汇总列（两处） | S9 | pipelines 与 classifier 版均追加 5 列；既有列名/顺序不变 | ✅ |

## 4. 不变式验收

| # | 不变式（DESIGN §8） | 验证方法 | 结果 |
|---|---|---|---|
| V-1 | INV-1 词表 | `FactorType` 四值集合断言 | ✅ T041-9 |
| V-2 | INV-2 区外不变 | 区外参数化用例逐例对照先验 | ✅ T041-3 |
| V-3 | INV-3 区内可追溯 | 所有标签变化行 `label_source="stat_test"` 且进快照 | ✅ T041-4/5 + 快照 2 行 |
| V-4 | INV-4 不调参 | grep 生产代码无 `0.40`/`0.80` 字面量；阈值只读 config | ✅ 阈值读 `config.classification` |
| V-5 | INV-5 向后兼容 | 既有 `ClassificationResult(...)` 构造点不改仍通过 | ✅ T041-8 + 全量回归 |
| V-6 | INV-6 路由不变 | `execution_pipe_type` 只由 `pipeline_mode` 派生；标签变化不影响 | ✅ T041-12 |
| V-7 | INV-7 可关闭 | 开关关闭全链路回 3.12.1 | ✅ T041-14 |
| V-8 | INV-8 单一真值源 | τ_μ/VR 公式仅 `statistical_classifier` 一份；仲裁层只消费 `vote_label` | ✅ `_majority_vote` 单点 |
| V-9 | INV-9 classify 不回归 | 20 组合成面板与内嵌参考副本逐例一致 | ✅ T041-1 + `out/p041_classify_regression.json` |
| V-10 | INV-10 治理 payload | `FactorRoutingRecord` 字段集不变；hook 输出无新键 | ✅ T041-12（8 字段集） |

## 5. 错误处理验收

| # | 场景（DESIGN §7） | 触发方式 | 预期行为 | 结果 |
|---|---|---|---|---|
| E-1 | T 过短 | `T=8, q=5`（T041-7） | `eligible=False, reason="too_short"`，先验保持 | ✅ |
| E-2 | N 过小 | `N=5`（T041-7） | `reason="too_few_columns"`，先验保持 | ✅ |
| E-3 | 全非有限面板 | 全 NaN 面板（T041-7） | `reason="non_finite"`，不抛错 | ✅ `test_t041_e3_non_finite_panel` |
| E-4 | `ar1` 为 NaN | 指纹含 NaN（T041-8） | `primary_type=unknown`，`evidence` 不参与 | ✅ |
| E-5 | evidence 缺属性 | 传 mock 对象（T041-7） | 按不可用处理，`not_testable`，不抛错 | ✅ |
| E-6 | 统计内部异常 | monkeypatch `evidence` 抛错（T041-15） | 编排层捕获 + warning，标签保持先验，fit 不中断 | ✅ |

## 6. 性能验收

| # | 指标 | 目标 | 实测 | 结果 |
|---|---|---|---|---|
| P-1 | `evidence()` 231×500 | ≤1 s/因子 | **0.019 s**（`out/p041_perf.json`） | ✅ |
| P-2 | `evidence()` 242×5589 | ≤1 s/因子 | **0.288 s**（`out/p041_perf.json`） | ✅ |
| P-3 | 区外零计算 | 区外因子 `evidence` 调用次数 = 0 | 1 区内 + 1 区外 → 调用 **1** 次（`test_t041_p3_outside_zone_zero_compute`） | ✅ |

## 7. 兼容性验收

| # | 环境/面 | DoR | DoD | 结果 |
|---|---|---|---|---|
| K-1 | `classify` 输出 | S9+Snap | 与内嵌 3.12.1 参考副本在 20 面板上逐例一致（`out/p041_classify_regression.json`） | ✅ 20/20 `all_match=true` |
| K-2 | 路由/记录 | S9 | `execution_pipe_type` 不变；`FactorRoutingRecord` 字段集不变 | ✅ T041-12 |
| K-3 | config_hash | S10 | 新字段导致的哈希漂移在 CHANGELOG 与工件中明示（预期变化，非缺陷） | ✅ CHANGELOG v3.13.1「行为影响 2」 |
| K-4 | 既有构造点 | S9 | `test_fix1_self_factors_bug` / `test_p1_fixes` 等不传新字段仍绿 | ✅ 全量回归（见 §10.3） |
| K-5 | CHANGELOG/版本 | S10 | 3.13.1 七锚点回填；grep `3.12.1` 零活跃残留；CHANGELOG 列「区内标签变更」 | ✅ 七锚点 3.13.1；残留仅注释/历史条目 |

## 8. ADD 审计（Step 10）

| # | 维度 | 通过条件 | 结果 |
|---|---|---|---|
| A-1 | 断言恒真检查 | 投票三分支断言可被变异破坏；无恒真比较 | ✅（**1×P3 就地修复**：INV-4「区间判定读 config 阈值」原仅 grep 证据 → 新增 `test_t041_a3_threshold_read_from_config` 机械断言——同指纹+同证据、仅 config 不同：区内改写 `label_source="stat_test"` / 区外不改写（注：`dynamic_ar1_threshold` 同时决定软先验形状，区外断言只锁不改写语义）；投票三分支变异敏感性由 T041-1 内嵌参考副本 40 例逐例等值 + `out/p041_classify_regression.json` 20 面板三分支覆盖（dynamic 6 / mixed 9 / static 5，`all_match=true`）承载——任一分支变异（含平票 `>`→`>=`）必红） |
| A-2 | 单文件检查盲区 | 早退/区外/区内/融合/开关五路径均有用例 | ✅（早退=T041-7（too_short / too_few_columns / 缺属性）／区外=T041-3／区内=T041-4/5/6（static/dynamic/mixed 三标签）／融合=T041-13（not_applied）／开关=T041-14（off 回退与 legacy 一致）） |
| A-3 | 设计独有约束 | INV-4/INV-6/INV-8/INV-10 均有机械断言 | ✅（INV-4→T041-a3 config 阈值边界断言（Step 10 新增）；INV-6→T041-12/13 `execution_pipe_type` 不变；INV-8→T041-1 参考副本对读 + T041-2 读数一致（公式仅 statistical_classifier 一份）；INV-10→T041-12 `FactorRoutingRecord` 字段集断言） |
| A-4 | 阻断项覆盖 | `evidence` 异常捕获与开关回退有测试 | ✅（异常捕获=T041-15（monkeypatch 注入异常 → `stat_test_status="not_testable"` 回退先验）；开关回退=T041-14（`enable_stat_evidence=False` 与 legacy 一致）） |

## 9. 文档完整性

| 文档 | 存在 | 与实现一致 |
|---|---|---|
| RESEARCH.md | ✅ | ✅ |
| DESIGN.md | ✅ | ✅ |
| IMPLEMENTATION.md | ✅ | ✅ |
| CHECKLIST.md（本文件） | ✅ | ✅ |
| CHANGELOG / PROGRESS | ✅ | ✅（v3.13.1 条目 + P-041 状态回填） |

## 10. 验收结论

### 10.1 验收统计

| 类别 | 总数 | 通过 | 失败 | 待办 |
|---|---|---|---|---|
| 文档一致性 | 6 | 6 | 0 | 0 |
| 功能 | 9 | 9 | 0 | 0 |
| 接口 | 5 | 5 | 0 | 0 |
| 不变式 | 10 | 10 | 0 | 0 |
| 错误处理 | 6 | 6 | 0 | 0 |
| 性能 | 3 | 3 | 0 | 0 |
| 兼容性 | 5 | 5 | 0 | 0 |
| ADD 审计 | 4 | 4 | 0 | 0 |
| **总计** | 48 | 48 | 0 | 0 |

> **统计口径（RULE-2）**：逐项核对，非事后汇总推算。Step 7 立项时 48 项全部待办；§9 文档完整性为独立核对表，不计入本统计。测试数 **18**（T041-1~15 + P-3/E-3 补充 + Step 10 A-3 补测）与清单项数不同源，实际全量 **2420** ≥ 2416。

### 10.2 验收决定

- [x] **验收通过**：所有 P1 项通过，无阻塞性问题（48/48；Step 10 ADD 审计 1×P3 就地修复——INV-4 补 config 阈值机械断言（T041-a3，测试 17→18）；A-1/A-2/A-4 以既有证据通过，均不阻塞）
- [ ] **有条件通过**：<条件>
- [ ] **验收失败**：<原因>

### 10.3 签字

| 角色 | 签字 | 日期 |
|---|---|---|
| 实施者 | AI 实施（本会话，用户授权「已信任，直接实施」） | 2026-12-04 |
| 审查者 | AI 审查（**同会话声明**：Step 10 与 Step 9 实施同会话执行，异构性受限；异构复核义务已由 Step 8 独立模型基座 pass 履行，本步以 E1/E2 级可重放证据补偿——pytest 重放 / SHA 对照 / 机械校验） | 2026-12-04 |

## 11. 后续行动

| 行动 | 责任人 | 期限 | 状态 |
|---|---|---|---|
| Step 8 文档一致性复核 | | | ✅（PASS_WITH_FIXES，5×P3 就地修复） |
| Step 9 TDD（T041-1~15 + P-3/E-3） | | | ✅（17 passed） |
| Step 10 ADD 审计 + PROGRESS 收口 | | | ✅（2026-12-04：1×P3 就地修复（INV-4 补 config 阈值机械断言，T041 17→18）；定向 18 passed；收口全量 **2420/36/0**（999.87 s）；48/48 验收通过） |
