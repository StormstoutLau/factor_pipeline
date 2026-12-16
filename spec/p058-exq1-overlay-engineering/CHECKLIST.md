# 验收：exQ1 覆盖层工程化（P-058）

---
id: p058-exq1-overlay-engineering-CHECKLIST
type: checklist
version: 1.2
status: accepted
date: 2026-12-16
depends: [p058-exq1-overlay-engineering-IMPLEMENTATION]
---

> **基于实施**：[IMPLEMENTATION.md](./IMPLEMENTATION.md) v1.0；**基于设计**：[DESIGN.md](./DESIGN.md) v1.1
> **档位**：T1（新增生产模块 `backtest/overlay.py` + 单测 + 对账脚本/JSON/报告 + 版本 3.19.0 + 台账）；**版本**：**3.19.0**（minor，U-2=A）
> **结论**：Step 1-10 完成；真实对账 exit 0（首次 87.97 s @3.18.3；升版 3.19.0 后刷新 exit 0）、checks **7/7**、JSON 严格解析无非有限值/无时间戳（20,255 B、5 顶层键）、报告 7 章（8,909 B）；T058-1~12 红 **3 failed / 9 passed**（5.02 s）→ 绿 **12 passed**（3.25 s）；受影响版本守卫 + P-051~P-057 组合 **153 passed**（112.58 s）；`ruff check .` 通过；保护面为空、锚点 `597979DC…` 未变；全量 **2725 passed / 36 skipped / 0 failed**（分段覆盖，2761 nodes = 基线 2749 + 12）；Step 10 独立只读审计 **PASS_WITH_FIXES**（0×P1 / 0×P2 / 3×P3 收口中事项已回填，§7）→ **accepted**。

---

## 1. 用例验收（T058-1~12）

| ID | 用例 | 落点 | 结果 |
|---|---|---|---|
| T058-1 | 默认口径与 `weights_exclude_bottom` 合成逐位一致（行和/非负/空行/Nan 过滤） | `tests/test_p058_exq1_overlay.py::test_default_matches_research_formula` | ✅ |
| T058-2 | `tradable` 掩码：不持仓且不进入因子秩域 | 同上 `test_tradable_mask_excludes_holdings` | ✅ |
| T058-3 | `min_mv_rank` 分位下限：秩在输入 universe 内计算、默认 None 关闭 | 同上 `test_min_mv_rank_floor` | ✅ |
| T058-4 | `min_amt_rank` + 双下限独立交集 | 同上 `test_min_amt_rank_and_combined_floors` | ✅ |
| T058-5 | 参数校验（越界/缺面板/对齐/类型） | 同上 `test_parameter_validation` | ✅ |
| T058-6 | 不新增多头选股 API（`__all__` 仅两项 + 无 top-Q 名称） | 同上 `test_no_top_selection_api` | ✅ |
| T058-7 | 模块独立性（AST 仅 numpy/pandas，无 scripts/研究依赖） | 同上 `test_module_independence` | ✅ |
| T058-8 | 脚本 CLI `--help` exit 0 + 函数导出契约 | 同上 `test_cli_help_and_import_contract` | ✅ |
| T058-9 | 报告 7 章/关键读数/无时间戳/无 `NaN` | 同上 `test_report_md_contract` | ✅ |
| T058-10 | roadmap #6 ✅ + PROGRESS P-058 done + 报告名 | 同上 `test_roadmap_and_progress` | ✅ |
| T058-11 | 版本 3.19.0 锚点 + 缓存键/P-046 默认不变 | 同上 `test_version_3190_and_guards` | ✅ |
| T058-12 | 源码契约（复用/默认输出独立/不写锚点/无 top 选股函数） | 同上 `test_source_contract` | ✅ |

**计数**：首次 `pytest tests/test_p058_exq1_overlay.py -q` → **3 failed / 9 passed**（5.02 s）；报告刷新/版本升版后 1 failed / 11 passed（3.58 s，仅 T058-10 台账）；台账同步后 **12 passed**（3.25 s；ruff 清理后复跑 3.36 s）。

---

## 2. 不变式核验（INV-1~8 / checks 7 项）

| # | 判据 | 证据 | 结果 |
|---|---|---|---|
| INV-1 | 默认口径权重与研究 `weights_exclude_bottom` 逐位一致（max_abs_diff=0）；行和 ∈{0,1}、非负、空行全 0 | 真实运行 `checks.overlay_matches_research=True`（`weights_max_abs_diff=0.0`）；T058-1；`checks.weights_row_sum_ok=True` | ✅ |
| INV-2 | `tradable=False` 标的不持仓且不进入因子秩计算域 | T058-2；对账脚本 `tradable` 掩码与 `u_base=mask&tradable` 逐位复现研究 | ✅ |
| INV-3 | 下限秩在输入 `universe` 内计算；`rank > threshold` 才保留；双下限独立交集；默认 None 关闭 | T058-3（含含 `tradable=False` 列的 rank 边界）、T058-4；真实运行 `checks.floor_exclusions_ok=True`（6 变体 0 违规） | ✅ |
| INV-4 | 非法参数（越界/缺面板/对齐不一致/非 DataFrame）全部 `ValueError` | T058-5（19 组负例） | ✅ |
| INV-5 | 不新增多头选股 API：`__all__` 仅覆盖层两项，无 top-Q 函数；模块纯 numpy/pandas 不依赖 scripts | T058-6/7；真实运行 `checks.no_top_selection_api=True`（allowed 仅 2 项、4 个 forbidden 名称均缺） | ✅ |
| INV-6 | 与 `out/long_side_research.json` 14 项指标 diff ≤1e-9、报告公开读数四舍五入一致、`out/capacity_impact.json` base 3 项一致 | 真实运行 `research_artifact_reconcile=True`（14 项 max_abs_diff 全 0.0）、`published_rounding_ok=True`（11 项通过，`nonexact=['te']` 0.01pp 展示尾数差已披露）、`capacity_anchor_reconcile=True`（base_net/base_net_t/turnover_ann 全 0.0） | ✅ |
| INV-7 | 严格 JSON 无 NaN/Inf/时间戳；报告 7 章确定性；下限敏感性全部行和/排除/持仓域自洽 | JSON 20,255 B 严格解析、无 `NaN`/`Infinity`/`generated_at`；报告 8,909 B 7 章无 `NaN`/`generated_at`；T058-9；`checks.floor_exclusions_ok=True` | ✅ |
| INV-8 | 版本 3.19.0 全部 pin/守卫同步；缓存键/P-046 默认/容量锚点未变；保护面零改动（除设计内文件） | T058-11；153 passed 版本/守卫组合；`verify_fix3_manual.py` 5/5；保护面空；SHA256 `597979DC…` | ✅ |

---

## 3. 回归矩阵

| 命令 | 结果 |
|---|---|
| `python -m pytest tests/test_p058_exq1_overlay.py -q` | 首次 **3 failed / 9 passed**（5.02 s）→ 绿 **12 passed**（3.25 s） |
| `python scripts/p058_exq1_overlay.py --research-json out/long_side_research.json --output-json out/p058_exq1_overlay.json --report-md docs/analysis/EXQ1_OVERLAY_ENGINEERING.md` | **exit 0**（首次 87.97 s @3.18.3；升版 3.19.0 后刷新 exit 0 无 warning）；JSON 5 顶层键 20,255 B 无非有限值/无时间戳；`checks` **7/7**；报告 7 章 8,909 B |
| `python -m pytest tests/test_p042a_types_config_cleanup.py tests/test_p042b_ci_adapters.py tests/test_p042c_static_gate_tightening.py tests/test_p051_rho_step_integrity.py tests/test_p052_rho_step_multifactor.py tests/test_p053_ablation_artifact_repro.py tests/test_p054_real_artifact_closure.py tests/test_p055_ablation_script_closure.py tests/test_p056_multiday_capacity.py tests/test_p057_regime_capacity.py tests/test_fix3_version_unification.py -q` | **153 passed**（112.58 s） |
| `python tests/test_backtest/verify_fix3_manual.py` | **5/5 通过** |
| `ruff check .` | **All checks passed!** |
| `python -m pytest tests -q`（全量，分段覆盖） | **2725 passed / 36 skipped / 0 failed**（2761 nodes = 基线 2749 + 12；11 段文件集合覆盖 2755 收集测试 → 2725 passed / 30 skipped + 6 个采集阶段 skip 模块；首轮后台运行中断暴露的 T054-13 台账断言失败已还原 `P-001 ~ P-055` 并复跑 27 passed） |
| 保护面 `git diff --stat -- backtest/execution requirements.txt requirements.lock scripts/verify_capacity_impact.py scripts/verify_long_side_research.py scripts/convert_legacy_pickles.py scripts/p030_ipca_bayes_research.py` | **空**（新增 `backtest/overlay.py` + `backtest/__init__.py` 导出为设计内改动） |
| `out/capacity_impact.json` 锚点 SHA256 | **`597979DC7D6B4078145399C050EB2EE6D4847B1A95E335412D9EACC5F135E8E5`**（未变） |

---

## 4. 真实运行与工件

| 项 | 结果 |
|---|---|
| 严格 JSON 工件 | `out/p058_exq1_overlay.json`（5 顶层键：meta/baseline/reconciliation/floor_sensitivity/checks；20,255 B；严格 JSON 无 NaN/Inf/时间戳；`meta.package_version='3.19.0'`；不纳入 git） |
| 新报告 | `docs/analysis/EXQ1_OVERLAY_ENGINEERING.md`（8,909 B；§1 核心结论~§7 复现；确定性生成） |
| 默认口径权重对账 | `weights_max_abs_diff=0.0`；`checks.overlay_matches_research=True` |
| 研究工件对账 | `out/long_side_research.json` `exQ1_EW_tradable|all|full` 14 项 `max_abs_diff` 全 0.0（n_months=72） |
| 容量锚点对账 | `out/capacity_impact.json` base 3 项（base_net/base_net_t/turnover_ann）`max_abs_diff` 全 0.0 |
| 公开读数核对 | 11 项通过（`nonexact=['te']`：报告 2.40% vs 工件 2.4051%，容差 0.01pp 内，报告 §3.2 脚注披露）；持仓 3459、17.98%、15.07%、+3.15%、t 4.23、+2.78%、t 3.71、MDD 22.50%、换手 1.94、SR 0.842 |
| 下限敏感性（10bp） | baseline 3459 / +2.78%（t 3.71）/ TE 2.41% / TO 1.94 / MDD 22.50%；`min_mv_rank_0.3` 2466 / +3.22%（4.45）/ 2.49% / 2.00 / 23.95%；`min_amt_rank_0.3` 2451 / +3.13%（4.45）/ 2.37% / 2.89 / 26.53%；`min_mv_amt_rank_0.3` 2073 / +3.34%（4.70）/ 2.48% / 2.64 / 28.31%；`min_mv_rank_0.5` 1767 / +2.69%（3.01）/ 2.78% / 2.01 / 27.24%；`min_amt_rank_0.5` 1756 / +3.69%（4.85）/ 2.47% / 3.26 / 33.14%（仅描述，不构成参数推荐） |
| checks | **7/7 通过**：`weights_row_sum_ok`、`overlay_matches_research`、`research_artifact_reconcile`、`published_rounding_ok`、`capacity_anchor_reconcile`、`floor_exclusions_ok`、`no_top_selection_api` |
| 台账 | roadmap #6 ✅；§1 版本路基新增 v3.19.0 并更新当前标记；§2 标题/待办范围/P3 摘要；PROGRESS P-058 行 done |

---

## 5. 版本/缓存/保护面

| 项 | 结果 |
|---|---|
| 版本 | **3.19.0**（minor，新能力；U-2=A） |
| 版本 pin | `pyproject.toml` / `__init__.py` / `config_v2.py` / `reporting.py` / `README.md` `### v3.19.0` / `CHANGELOG.md` `## v3.19.0`（位于 v3.18.3 前） |
| 测试 pin/守卫 | 13 测试文件同步（plain + 转义 regex）；历史 P-056/P-057 报告内 `3.18.3` 保留 |
| 缓存键 | `v2.4.0-cache` 不变 |
| 生产改动 | 新增 `backtest/overlay.py` + `backtest/__init__.py` 导出（设计内）；不改 `backtest/execution/`、`scripts/verify_capacity_impact.py`、`scripts/verify_long_side_research.py` |
| 锚点 | `out/capacity_impact.json` 不变（SHA `597979DC…`） |
| 新依赖 | 零 |

---

## 6. 遗留与偏离

见 DESIGN §6 / IMPLEMENTATION §6：R-1/L-1 下限敏感性仅描述（单一样本、不构成参数推荐）、R-2/L-2 下限秩随输入 universe 变化、R-3/L-3 生产模块不含评价器/基准、R-4/L-4 升版测试 pin 同步面大、L-5 TE 展示尾数差 0.01pp（脚注披露）、L-6 绝对值下限未纳入（U-3=A）、L-7 真实对账耗时 ~88 s。

---

## 7. Step 10 独立审计

| 项 | 结果 |
|---|---|
| 审计方式 | Step 10 独立只读审计：Explore 只读子代理，仅使用 Read/Grep/Glob/LS 等只读工具；不修改文件、不运行 pytest/python/命令 |
| 发现 | **0×P1 / 0×P2 / 3×P3**（均属收口中事项而非实现缺陷：PROJECT_STATUS / PROGRESS 全量回归与审计状态 PENDING、IMPLEMENTATION 全量状态 PENDING；均在收口中回填） |
| 总评 | **PASS_WITH_FIXES**（0×P1 / 0×P2 / 3×P3 收口中事项已回填；无代码/口径/一致性实质缺陷） |
| 已核实要点 | 数学口径：`exq1_overlay_universe` / `build_exq1_overlay_weights` 与 DESIGN §2 D2/D3 及研究 `weights_exclude_bottom` 逐位一致；下限秩在输入 `universe` 内计算、双下限独立交集、空行全 0；API 合规：仅两项公开 API、无 top-Q/多头选股函数、纯 numpy/pandas 无 scripts 依赖；对账脚本复用研究主流程，权重 max_abs_diff=0、研究工件 14 项 diff 全 0、容量锚点 3 项 diff 全 0、checks 7/7；报告 7 章结构与 JSON 一致、无 `NaN`/无时间戳；6 个版本 pin 3.19.0、README/CHANGELOG 位置正确、测试版本守卫同步；T058-1~12 覆盖 INV-1~8；保护面未改 `backtest/execution/`、`verify_capacity_impact.py`、`verify_long_side_research.py`、锚点、缓存键，`backtest/__init__.py` 仅新增两项导出 |

---

## 7.1 异构复审（RULE-5，2026-12-16）

| 项 | 结果 |
|---|---|
| 复审方式 | 异构独立复审：**GLM-5.3-Flash 复审 DeepSeek-V4.1-Flash 实施**（RULE-5 基座异构成立，与 P-057 复审方向互逆）；复审人独立编写只读探针（临时脚本 `p058_review_probe.py`，不入库），从原始面板（`vmm.load_market`/`vh.month_end`/`cross_section_prep`/`composite_panel` + 手工复现权重/有效域/下限秩公式，不调用 `backtest/overlay.py` 生成参考）重算并逐项对账 JSON/报告/锚点，共 **88 项对账全部通过**（探针 exit 0 / 31.77 s） |
| 独立对账覆盖 | 独立权重 vs `weights_exclude_bottom` max_abs_diff=0、vs 生产模块 max_abs_diff=0、行和∈{0,1}/非负；12 项基线指标逐位一致（n_hold 3458.89/17.98%/15.07%/+3.15%/t 4.23/TE 2.4051%/+2.78%/t 3.71/TO 1.9437/MDD 22.50%/SR 0.8419）；JSON 两条 baseline 路径逐键一致；锚点 base_net/base_net_t/turnover_ann 3 项一致；5 个下限变体 ×（n_hold/gross/net10/net_t/TE/TO/MDD 逐位 + floor 排除违规 0 + 生产 API vs 独立权重 diff=0 + 有效域 vs 独立 diff=0 + eff_mean 一致）= 50 项；`floor_variants` 顺序；strict JSON（无 NaN/Infinity/generated_at、顶层 5 键、version 3.19.0、checks 7/7、meta.warnings 双披露）；API 边界（`__all__` 仅 2 项、4 个 forbidden 名称缺失）；报告 diff 列 11×`0.00e+00`、无 NaN/时间戳；研究工件 14 项 diff 全 0；锚点对账 3 项全 0；公开读数 11 项通过 |
| 发现 | **0×P1 / 0×P2 / 2×P3**（均为脚本代码卫生，已当场处置）：**P3-1** `published_rounding_check` docstring 错别字「展示単位」（日文汉字 単）→ 修「展示单位」；**P3-2** `build_payload` 下限循环 `use_tradable = (tradable if label == 'baseline' else tradable)` 冗余三元表达式（两分支同值）→ 简化为直接 `tradable` |
| 处置后复核 | 修复后重跑对账脚本 exit 0 / 31.03 s、checks 7/7；JSON SHA256 `28A42909…` 与报告 SHA256 `E601C9C8…` 修复前后**逐位不变**（修复无输出影响 + 确定性成立）；T058-1~12 **12 passed**（3.11 s）；`ruff check .` 通过；锚点 `597979DC…` 未变；保护面为空 |
| 总评 | **PASS_WITH_FIXES**（0×P1 / 0×P2 / 2×P3 已处置） |

---

## 8. 变更记录

| 版本 | 日期 | 变更 |
|---|---|---|
| 1.0 | 2026-12-16 | Step 7/9 初稿/实测回填：T058-1~12 首次 3F/9P → 绿 12 passed；真实对账 exit 0、checks 7/7；153 passed 版本/守卫组合；ruff/保护面/锚点；全量/审计待回填 |
| 1.1 | 2026-12-16 | Step 10 收口：全量 2725/36/0（分段覆盖，2761 nodes = 基线 +12）回填；Step 10 独立只读审计 PASS_WITH_FIXES（0×P1/0×P2/3×P3 收口中事项）回填 §7；状态 accepted |
| 1.2 | 2026-12-16 | §7.1 异构复审（GLM-5.3-Flash 复审 DeepSeek-V4.1-Flash 实施）PASS_WITH_FIXES（0×P1/0×P2/2×P3 已处置：docstring「展示単位」→「展示单位」、`use_tradable` 冗余三元简化）；独立探针 88 项对账全通过；修复后重生成工件逐位不变（JSON `28A42909…` / 报告 `E601C9C8…`）、T058 12 passed / ruff 通过 / 锚点未变 |
