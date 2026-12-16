# 验收：多日执行模型 exQ1 容量真实口径复算（P-056）

---
id: p056-multiday-capacity-recompute-CHECKLIST
type: checklist
version: 1.1
status: accepted
date: 2026-12-16
depends: [p056-multiday-capacity-recompute-IMPLEMENTATION]
---

> **基于实施**：[IMPLEMENTATION.md](./IMPLEMENTATION.md) v1.1；**基于设计**：[DESIGN.md](./DESIGN.md) v1.1
> **档位**：T1（独立研究脚本 + 测试 + 报告/spec/台账）；**版本**：保持 **3.18.3**（不升版本）
> **结论**：Step 1-10 完成；T056-1~11 首次 3 failed / 8 passed（5.40 s）→ 绿 **11 passed**（3.94 s）；真实运行 exit 0 / 56.37 s、JSON 严格解析无非有限值/无时间戳、checks 8/8（含 anchor_reconcile max_abs_diff 全 0）、报告 8 章；`ruff check .` 通过；保护面为空、锚点 `597979DC…` 未变；全量 **2700 passed / 36 skipped / 2 MemoryError failed**（1705.84 s），2 例 `MemoryError` 孤立复跑 **2 passed**（86.95 s）→ 等效 **2702 passed / 36 skipped / 0 failed**（基线 2691/36/0 +11）；Step 10 独立只读审计 **PASS_WITH_FIXES**（0×P1 / 0×P2 / 3×P3 已处置/确认）→ **accepted**。

---

## 1. 用例验收（T056-1~11）

| ID | 用例 | 落点 | 结果 |
|---|---|---|---|
| T056-1 | `execution_days_profile` 合成计数/占比/均值 | `tests/test_p056_multiday_capacity.py::test_execution_days_profile` | ✅ |
| T056-2 | `delay_drag_from_curve`/marginals 公式与 NaN | 同上 `test_delay_drag_from_curve` | ✅ |
| T056-3 | `delay_stats` 年化/NW t/空序列 | 同上 `test_delay_stats` | ✅ |
| T056-4 | 多日均匀拆分冲击 = 单日/√h 与截断 | 同上 `test_multiday_impact_scaling` | ✅ |
| T056-5 | 容量与分层 cap10 按 h 倍缩放 | 同上 `test_capacity_scaling_h` | ✅ |
| T056-6 | CLI `--help` + 函数导出契约 | 同上 `test_cli_help_and_import_contract` | ✅ |
| T056-7 | 新报告章节/关键读数/无时间戳 | 同上 `test_report_md_contract` | ✅ |
| T056-8 | 旧报告指针 + roadmap #4 + PROGRESS | 同上 `test_old_report_pointer_and_roadmap` | ✅ |
| T056-9 | 版本 3.18.3/缓存键/P-046 默认不变 | 同上 `test_no_version_bump_guard` | ✅ |
| T056-10 | 源码契约（复用/默认输出/不写锚点） | 同上 `test_source_contract` | ✅ |
| T056-11 | 严格 JSON NaN/Inf→null | 同上 `test_strict_json_sanitizer` | ✅ |

**计数**：首次 `pytest tests/test_p056_multiday_capacity.py -q` → **3 failed / 8 passed**（5.40 s）；绿阶段 **11 passed**（3.94 s）。

---

## 2. 不变式核验（INV-1~7）

| # | 判据 | 证据 | 结果 |
|---|---|---|---|
| INV-1 | h=1 基线与现行锚点 `out/capacity_impact.json` 逐位一致（≤1e-9） | 真实运行 `checks.anchor_reconcile=True`，max_abs_diff 全为 0（base_net/turnover_ann/p95@1e10/impact@1e10/net@1e10/cap_p95_0.10/tier_low_cap10） | ✅ |
| INV-2 | 多日冲击/容量公式与 h 倍缩放、单调、无新增 NaN | T056-4/5；真实运行 `checks.monotone_h1/h2/h3`、`capacity_scaling_h` 全 True；p95≤10% 容量 184→368→552 亿、低层 89→179→268 亿 | ✅ |
| INV-3 | 延迟拖累权重/NaN/h=1=0/不宣称显著 | T056-2/3；真实运行 `checks.delay_h1_zero=True`；h=2 -0.1912%/t -0.90、h=3 -0.1210%/t -0.38；old-vs-new -0.1935%/-1.28、-0.2521%/-1.14 | ✅ |
| INV-4 | `execution_days_profile` 分类完备/占比/均值/单调 | T056-1；真实运行 `checks.execution_profile_consistent=True`；profiles 覆盖 11 个 AUM（1~552 亿） | ✅ |
| INV-5 | 严格 JSON 无 NaN/Inf/时间戳；报告确定性可追溯 | T056-11；`out/p056_multiday_capacity.json` 严格解析通过、无 `NaN`/`Infinity`/`generated_at`；报告 11,553 B、8 章、无 `NaN` 字面量 | ✅ |
| INV-6 | 不升版本 3.18.3/缓存键不变；生产默认路径与锚点不变 | T056-9/10；保护面 `git diff --stat` 为空；`out/capacity_impact.json` SHA256 `597979DC…` 未变 | ✅ |
| INV-7 | 测试不依赖 E:\ 数据全绿；报告/旧指针/roadmap 契约；全量 0 新增失败 | T056-1~11 11 passed；旧报告文首指针 + roadmap #4 ✅ + PROGRESS done；全量 2700 passed/36 skipped/2 MemoryError failed（1705.84 s），2 例孤立复跑 2 passed（86.95 s）→ 等效 2702/36/0 | ✅ |

---

## 3. 回归矩阵

| 命令 | 结果 |
|---|---|
| `python -m pytest tests/test_p056_multiday_capacity.py -q` | 首次 **3 failed / 8 passed**（5.40 s）→ 绿 **11 passed**（3.94 s） |
| `python scripts/p056_multiday_capacity.py --calibration-json out/capacity_calibration.json --output-json out/p056_multiday_capacity.json --report-md docs/analysis/PORTFOLIO_CAPACITY_MULTIDAY_RECOMPUTE.md` | **exit 0 / 56.37 s**；JSON 6 顶层键、严格解析无非有限值/无时间戳（33,842 B）；`checks` **8/8 通过**；报告生成（11,553 B，8 章） |
| `python scripts/p056_multiday_capacity.py --help` | exit 0（T056-6 子进程覆盖） |
| `ruff check .` | **All checks passed!** |
| `python -m pytest tests -q`（全量） | **2700 passed / 36 skipped / 2 failed**（1705.84 s，100 warnings）；2 failed 均为环境 `MemoryError`：`test_minute_panels.py::test_T396_9_force_coverage_e2e`（子进程 import MemoryError）、`test_p042a_types_config_cleanup.py::TestP042aTypesConfigCleanup::test_09_manual_cleanup_collection_unchanged`（pytest 收集 MemoryError）；两例孤立复跑 **2 passed**（86.95 s）→ 等效 **2702 passed / 36 skipped / 0 failed**（基线 2691/36/0 +11） |
| 保护面 `git diff --stat -- backtest requirements.txt requirements.lock scripts/convert_legacy_pickles.py scripts/p030_ipca_bayes_research.py scripts/verify_capacity_impact.py` | **空**（零生产/默认脚本改动）；`git diff --check` 通过 |
| `out/capacity_impact.json` 锚点 SHA256 | **`597979DC7D6B4078145399C050EB2EE6D4847B1A95E335412D9EACC5F135E8E5`**（未变） |

---

## 4. 真实运行与工件

| 项 | 结果 |
|---|---|
| 分钟窗标定工件 | 复用既有 `out/capacity_calibration.json`（2026-11-22，evidence_level=minutes，config_hash `1844c385…`，v3.8.1 口径；当前代码全量分钟重跑 39 月缓存因耗时约 26 分钟未完成，已停止）；JSON `evidence_warnings` 记 `calibration_config_hash_vintage: 1844c385… (current e9f3d667…)`、`minute_window_c_unidentifiable: c_effective=0.50`；c_calib_point=2.9107、c_r2=0.5606、c_identifiable=False → c_effective=0.5 |
| 多日复算 JSON | `out/p056_multiday_capacity.json`（6 顶层键：meta/baseline/multiday/delay_cost/execution_days/checks；33,842 B；严格 JSON 无 NaN/Inf/时间戳；不纳入 git） |
| 新报告 | `docs/analysis/PORTFOLIO_CAPACITY_MULTIDAY_RECOMPUTE.md`（11,553 B；§1 核心结论~§8 复现；由 `render_markdown(payload)` 确定性生成） |
| 基线 h=1 | exQ1_EW_tradable 基础净超额 +2.78%（t 3.71），100 亿冲击 0.94%、净 +1.84%（t 2.42）；p95≤10% 容量 184 亿、p99≤10% 69 亿；低/中/高 tier cap10 = 89 / 201 / 608 亿；锚点对账 max_abs_diff 全 0 |
| 多日 h=2 | 100 亿冲击 0.66%、延迟 -0.19%（t -0.90）、净 +2.30%（t 3.45）；p95≤10% 容量 368 亿、p99≤10% 137 亿；tier 179 / 402 / 1216 亿；500 亿净 +1.49%（t 2.21） |
| 多日 h=3 | 100 亿冲击 0.54%、延迟 -0.12%（t -0.38）、净 +2.35%（t 3.69）；p95≤10% 容量 552 亿、p99≤10% 206 亿；tier 268 / 603 / 1824 亿；500 亿净 +1.69%（t 2.63） |
| `execution_days` 尾部（p_cap=0.10, d_max=5） | 100 亿：>1 日 1.81%、5 日内不可完成 0.13%、均值 1.024；184 亿：4.68% / 0.33% / 1.066；368 亿：10.26% / 1.13% / 1.163；552 亿：13.65% / 2.27% / 1.237 |
| 延迟成本主口径/对照 | 主口径（形成期曲线）h=2 -0.1912% (t -0.90)、h=3 -0.1210% (t -0.38)；old-vs-new h=2 -0.1935% (t -1.28)、h=3 -0.2521% (t -1.14)；负号=延迟略减损，不显著 |
| 分段（100 亿） | S1：h=1 +3.64%/3.28 → h=2 +3.90%/3.64 → h=3 +3.77%/3.43；S2：+0.64%/0.69 → +1.25%/1.72 → +1.42%/2.24 |
| 旧报告指针 | 已在 `PORTFOLIO_CAPACITY_IMPACT_STRESS.md` 文首加 P-056 指针（正文未改） |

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

见 DESIGN §7：R-1 分钟窗外推、R-2 固定均匀拆分、R-3 延迟不显著、R-4 旧报告快照差异、L-1 `net(h)` rho 观察、L-2 roadmap #5 留后续、L-4 标定工件 vintage（config_hash 1844c385…）。

---

## 7. Step 10 独立审计

| 项 | 结果 |
|---|---|
| 审计方式 | Step 10 独立只读审计：Explore 只读子代理，仅 Read/Grep/Glob/LS 等只读工具；不修改文件、不运行 pytest/python/命令 |
| 发现 | **0×P1 / 0×P2 / 3×P3**（S10-1~S10-3，均为文档/台账确认类，无代码缺陷） |
| 总评 | **PASS_WITH_FIXES**（3×P3 已处置/确认） |
| 已核实要点 | 数学口径：`multiday_impact` 用 `impact_panel(traded, adv, sig, aum/h)` 得 h 日总冲击（单日/√h 无截断）、`delay_drag_from_curve` 权重 `(h-j)/h` 与 NaN/h=1 处理、`execution_days_profile` 过滤与占比自洽；报告 §1/§5 数字与 JSON 一致（184/368/552 亿、低层 89/179/268 亿、净 +1.84/+2.30/+2.35%、延迟 -0.19%/-0.12%）；`anchor_reconcile` max_abs_diff 全 0；披露覆盖分钟窗外推/c 回退/标定 vintage/固定拆分/延迟不显著/旧报告差异/`net(h)` rho 观察；T056-1~11 有效且不依赖 E:\ 数据；版本 3.18.3、缓存键 `v2.4.0-cache`、保护面与锚点未变 |
| S10-1 | CHECKLIST Step 10 审计项仍为“待回填” | 已回填本节（含总评/发现/已核实要点） |
| S10-2 | 报告 §2 假设集中披露，建议审计结论明确假设限制解释力 | 已核实报告 §1 结论与 §7 已显式声明「以 h 日均匀拆分、分钟窗参数外推与尾部可执行性为条件，不构成容量承诺」；无需改数值/代码 |
| S10-3 | JSON 元数据披露（vintage/c/外推/固定拆分）为关键证据 | 属披露确认项：`meta`/`evidence_warnings`/`checks` 已完整记录，无需改动 |

---

## 8. 变更记录

| 版本 | 日期 | 变更 |
|---|---|---|
| 1.0 | 2026-12-16 | Step 7/9 初稿/实测回填：T056-1~11 首次 3F/8P → 绿 11 passed；真实运行 exit 0 / 56.37 s、checks 8/8；全量与审计占位 |
| 1.1 | 2026-12-16 | Step 10 收口：全量 2700/36/2 MemoryError → 2 例孤立复跑通过等效 2702/36/0 回填；审计 PASS_WITH_FIXES（0×P1/0×P2/3×P3 已处置/确认）回填；状态 accepted |
