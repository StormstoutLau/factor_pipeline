# 调研：模拟数据/不变量与集成测试覆盖新模块（P-059）

---
id: p059-test-coverage-new-modules-RESEARCH
type: research
version: 1.1
status: verified
date: 2026-12-16
depends: []
upstream: [p058-exq1-overlay-engineering-CHECKLIST]
---

> **档位**：T1（测试补齐 + `verify_all.py` 聚合改动；零生产默认路径变更）；**版本裁决**：U-4=A **不升版本，保持 3.19.0**
> **来源**：[PROGRESS.md](../../docs/PROGRESS.md) P-059 行（2026-12-16 立项）；[EXECUTION_V3.9.0_VALIDATION_SKELETON.md](../../docs/EXECUTION_V3.9.0_VALIDATION_SKELETON.md)（E1/E2/E5 原始交付）；[RESEARCH_SYNTHETIC_VALIDATION_TRACEABILITY.md](../../docs/research/RESEARCH_SYNTHETIC_VALIDATION_TRACEABILITY.md)；v3.9.0 之后的批次 spec（P-018/P-044/P-048/P-058 等）；2026-12-16 进度分析缺口盘点；用户问答裁决（U-1=C / U-2=B / U-3=A / U-4=A）

---

## 1. 问题与目标

| # | 问题 | 目标 |
|---|---|---|
| RQ-1 | v3.9.0 交付的模拟数据验证/不变量（计算准确性）体系只覆盖 5 个模块（12 条），v3.9.0 之后新增的生产模块均未接入；如何在保持测试侧隔离、零新增依赖与 `<5 s` 不变量预算的前提下补齐 | **全清单 8 个新模块**（`overlay` / `streaming` / `pit_mask` / `alignment` / `report` / `tradability_inputs` / `tradability_loader` / `execution.shell.alignment`）各登记 ≥1 条性质断言进 `tests/invariants`（复用 `tests/synthetic` 6 场景，必要时在场景内构造派生输入），新增后注册表全绿、唯一、`<5 s` |
| RQ-2 | `tests/integration/` 停留在早期 imputer / 管线截断不变式（3 文件 34 例），新模块无端到端集成用例；如何用 `tests/synthetic` 合成面板补齐至少 1 组新模块 E2E | 在 `tests/integration/` 新增端到端用例 **3 组**（overlay 权重闭环 / streaming↔批量等价 / pit_mask+tradability+alignment 联动），不依赖 `E:\` 真实数据，保留既有 34 例全绿 |
| RQ-3 | `scripts/verify_all.py` 只识别带 `tool` 键的旧 4 脚本 `--report-json` 契约；v3.9.0 之后新增验证脚本为多族独立输出 schema，无法被聚合；如何在**不破坏历史断言语义**的前提下纳入 | 采用**双 schema 适配**：扩展 `verify_all.py` 识别新增验证脚本的多族 schema 并扩充 `TOOLS`；同步更新 `tests/test_verify_all.py` T390-36/37 并在 DESIGN/IMPLEMENTATION 登记行为变更依据；不改新脚本历史 JSON 契约 |
| RQ-4 | 补齐测试的交付边界：档位、版本、是否触及生产代码 / 默认路径 / 锚点 / 缓存键 | 纯测试与只读聚合改动；默认路径零变更、锚点 `597979DC…` 与缓存键 `v2.4.0-cache` 不变；**不升版本**（保持 3.19.0）；按 T1 四文档与全量回归收口 |

---

## 2. 事实（E1 本仓/实测）

| # | 事实 | 证据 |
|---|---|---|
| F-1 | 待办来源与验收边界：P-059「测试补齐：模拟数据/不变量与集成测试覆盖新模块」，状态 `pending` → 立项 `in-progress`，优先级 P3；范围 ①不变量纳入新模块 ②`tests/integration/` 扩展 ③`verify_all.py` 纳入新脚本或登记豁免 ④纯测试/聚合、默认路径与锚点不变 | [PROGRESS.md](../../docs/PROGRESS.md) L81（P-059 行）；[PROJECT_STATUS.md](../../docs/PROJECT_STATUS.md) L158 |
| F-2 | 合成场景库：`tests/synthetic/` 提供 6 个内置场景 `clean` / `limit_heavy` / `suspend_gap` / `st_mixed` / `stale_factor` / `adj_jump`；`PanelSpec` 支持 `n_dates/n_stocks/seed/board_mix/limit_*_ratio/suspend_*/st_ratio/factor_missing/loaded_lag_days/adj_jump_days`；`SyntheticPanel` 含 (T,N) 数组 `open/high/low/close/volume/amount/factor/loaded_at/true_limit_hit/true_suspend` 及 `mktcap/industry/is_st/board`；**无 `list_date`、`ret`、`universe`、`tradable` 列**（需由 `close/true_*` 派生）；同 spec 两次构建逐位一致；合成库禁止 `import backtest.*` | [panel.py](../../tests/synthetic/panel.py) L1-5、L33-69；[scenarios.py](../../tests/synthetic/scenarios.py) L7-14；[test_synthetic_panel.py](../../tests/test_synthetic_panel.py) T390-02 确定性 |
| F-3 | 不变量注册表机制：`Invariant(name, module, kind, scenario, check)`；`_KINDS = ("bound", "monotonic", "invariant", "equivalence")`；`register` 校验重名/未知 kind/未知 scenario；`get_panel(name)` 按场景缓存面板；`run_all` 结果缓存并在异常时给出可定位 detail；`tests/invariants/test_registry.py` 以 12 条参数化 + 2 条自检执行 | [registry.py](../../tests/invariants/registry.py) L11-69；[test_registry.py](../../tests/invariants/test_registry.py) L9-29 |
| F-4 | 现有不变量仅 12 条 / 5 模块：I1-I2 `backtest.engine`、I3 `backtest.factor_metrics`（文件在 backtest_engine.py）、I4-I5 `backtest.factor_metrics`、I6-I7 `backtest.data_bridge`、I8-I11 `backtest.execution.core`（classification/impact/decay/bootstrap）、I12 `modules.factor_adaptive_winsor`；v3.9.0 引入后仅 P-044 为 I2 补 2 行 `_execution_timing="same_close"` + ruff 1 行，**零新增不变量/场景** | `tests/invariants/*.py` 12 处 `register(Invariant(...))`；`git show d669295 -- tests/invariants/backtest_engine.py`；`git log -- tests/invariants tests/synthetic` |
| F-5 | 合成库使用面极窄：全仓 `from tests.synthetic import ...` 仅 3 处（`tests/invariants/registry.py`、`tests/invariants/test_registry.py`、`tests/test_synthetic_panel.py`）；其余测试均以内联 fixture 构造小面板 | `grep "from tests.synthetic"` 实测 |
| F-6 | v3.9.0 之后新增生产模块（`git log --diff-filter=A`）与现有专属测试（收集数）：`backtest/overlay.py`（P-058，12 例）/`streaming.py`（P-018，13 例）/`backtest/pit_mask.py`（P-048，11 例）/`backtest/alignment.py`（P-044，15 例）/`backtest/report.py`（P-040，11 例）/`specification_logger/environment.py`（P-039，11 例）/`backtest/tradability_inputs.py`（P-006，14 例）/`backtest/tradability_loader.py`（P-021，6 例；tradability 系列另含 test_tradability.py 25、pipeline 6、consistency 8 等）/`backtest/execution/shell/alignment.py`（P-008，4 例）；研究脚本 P-056 11 / P-057 11 / P-058 12。**上述模块均未进 `tests/invariants`，也未用 `tests/synthetic` 场景，也无 `tests/integration/` 用例** | `git log --since=2026-11-19 --diff-filter=A --name-only -- "*.py"`；`pytest --collect-only -q` 实测（2026-12-16） |
| F-7 | 集成测试现状：`tests/integration/` 3 文件共 **34 例**（`test_imputer_e2e_causal.py`、`test_imputer_ablation_lookahead.py`、`test_pipeline_truncation_invariance.py`）；另有 `tests/test_integration.py` 11 例（PipelineDAG + PipelineCache）、`tests/test_p3_phase4_integration.py` 6 例（optuna，`importorskip`）、`tests/test_backtest/test_e2e_cached_pipeline.py` 收集 **0**（`Factor_Trading_v3_0` 缺失 importorskip）；`tests/verify_integration_real_data.py` 为手动脚本不参与收集 | `pytest --collect-only -q` 实测 |
| F-8 | 候选新模块 API 与可测性质锚：`overlay.py`：`exq1_overlay_universe(universe, *, tradable=None, min_mv_rank=None, min_amt_rank=None, market_value=None, amount=None)`、`build_exq1_overlay_weights(factor, ret, universe, *, exclude_frac=0.2, ...)`，纯 numpy/pandas，权重行和∈{0,1}、非负、持仓⊆有效域、`rank <= threshold` 剔除；`streaming.py`：`transform_static_streaming(sub_pipeline, panel, *, window=60, sink=None, report=None)` 返回值与 `sub_pipeline.transform(panel)` 逐位一致，`transform_pipeline_streaming(pipeline, factor_data, *, window=60, ...)` 仅 static 且无 `post_transform_hooks`；`pit_mask.py`：`apply_pre_listing_mask(frames, list_date, *, enabled=False)` 返回 `(masked_frames, stats)`，`enabled=False` 原样返回（identity），`enabled=True` 口径 `date < list_date` 掩码为 NaN；`alignment.py`：`build_aligned_returns(close, open_, timing)`（same_close：`returns[0]=NaN`、`returns[1:]=close[1:]/close[:-1]-1`）、`compute_overnight_gap(close, open_)`（形状 (T-1,N)、`open[1:]/close[:-1]-1`）、`align_turnover`/`validate_pit`/`build_alignment_info`；`report.py`：`build_assumptions(*, tradability_block, alignment, cost_model="none")` 产出必需键，`_validate_assumptions` 缺失/非 bool/越界 → `AssumptionDisclosureError`，`render_markdown(BacktestReport)`；`tradability_inputs.py`：`build_tradability_inputs(close, high, low, open_, volume, suspend, name, ...)`；`tradability_loader.py`：`TradabilitySpec`/`TradabilityPlan`/`load_stk_limit`/`load_name_compact` 等；`execution/shell/alignment.py`：`audit_alignment(cfg, loader, close, start=None, end=None)` + `_identity_failed`/`_apply_identity_guard` 恒等残差守卫 | [overlay.py](../../backtest/overlay.py) L42/L76；[streaming.py](../../streaming.py) L227/L305；[pit_mask.py](../../backtest/pit_mask.py) L60-122；[alignment.py](../../backtest/alignment.py) L120-173/L265-278；[report.py](../../backtest/report.py) L54-113；[tradability_inputs.py](../../backtest/tradability_inputs.py) L87；[tradability_loader.py](../../backtest/tradability_loader.py) L227/L594/L1062；[alignment.py](../../backtest/execution/shell/alignment.py) L78-99；[EXQ1_OVERLAY_ENGINEERING.md](../../docs/analysis/EXQ1_OVERLAY_ENGINEERING.md) §2 |
| F-9 | `verify_all.py` 现状：`TOOLS = ("verify_capacity_impact", "verify_stat_evidence", "verify_portfolio_backtest", "contract_gate")`；`collect(reports_dir)` 只收顶层 dict 且 `payload.get("tool")` 非空的 JSON；`_status` 优先取 `status`，否则由 `checks` 全部 ok 推导；默认 `--reports-dir out/verification`；`--strict` 时缺失 → exit 1。只有旧 4 脚本支持 `--report-json` 且写 `"tool"` 键 | [verify_all.py](../../scripts/verify_all.py) L14-15、L18-39、L42-47、L59-118；脚本 grep `--report-json` 仅 4 命中 |
| F-10 | 新验证脚本的产物与 schema 分三族：**族①（p056/p057/p058 对账）**：`out/p058_exq1_overlay.json` 顶层 `[meta, baseline, reconciliation, floor_sensitivity, checks]`；`out/p056_multiday_capacity.json` 顶层 `[meta, baseline, multiday, delay_cost, execution_days, checks]`；`out/p057_regime_capacity.json` 顶层 `[meta, baseline, regimes, regime_summary, kappa, window_capacity, extreme_months, checks]`；三者 `checks` 均为 `list[{id, ok, detail}]`，顶层无 `tool`/`status`；**族②（`verify_pipeline_streaming.py`）**：`--mode/--out`（默认 `out/p018_streaming_<mode>.json`），artifact 含 `mode/generated_at/env/panel/config` +（equivalence 时 `equivalence/equivalence_pass`；否则 `runs/summary/compare/gate`），无 `checks`/`tool`；**族③（`verify_runtime_memory.py`）**：`--out`（默认 `out/p047_memory_bench.json`），artifact 含 `meta/payload/cases/gate`，无 `checks`/`tool`。三族产物均不在默认 `out/verification/` 目录 | 读取三份 `out/*.json` 实测；[verify_pipeline_streaming.py](../../scripts/verify_pipeline_streaming.py) L202-286；[verify_runtime_memory.py](../../scripts/verify_runtime_memory.py) L228-325 |
| F-11 | 历史断言约束：`tests/test_verify_all.py::test_t390_36_aggregate` 写入旧 3 工具报告后断言 `summary["missing"] == ["contract_gate"]` 且 `len(tools)==3`；`test_t390_37_missing_tolerance` 断言 `set(missing) == {"verify_portfolio_backtest", "contract_gate"}` 且 `tools` 顺序等于前两项。**若直接扩充 `TOOLS`，这两条既有断言必红**，U-3=A 裁决为同步更新并在 DESIGN/IMPLEMENTATION 登记行为变更依据 | [test_verify_all.py](../../tests/test_verify_all.py) L35-62 |
| F-12 | 预算与纪律：v3.9.0 实测 `pytest -q tests/invariants` 12 条 + 2 自检 **0.42 s**（门槛 `<5 s`）；合成库约束「禁止 import backtest.*」；测试不依赖 `E:\` 真实数据（RULE-3 环境确定性）；当前版本 **3.19.0**、缓存键 `v2.4.0-cache`、容量锚点 `597979DC7D6B4078145399C050EB2EE6D4847B1A95E335412D9EACC5F135E8E5`；当前工作区有 P-059 台账登记未提交（`docs/PROGRESS.md`、`docs/PROJECT_STATUS.md`、`spec/p059-…/RESEARCH.md`） | [EXECUTION_V3.9.0_VALIDATION_SKELETON.md](../../docs/EXECUTION_V3.9.0_VALIDATION_SKELETON.md) L686；[PROJECT_STATUS.md](../../docs/PROJECT_STATUS.md) §2.1；`git status --short` |

---

## 3. 方案（已裁决组合）

**已采纳组合**：**不变量扩至全清单 8 模块（U-1=C）+ 集成 3 组 E2E（U-2=B）+ `verify_all` 双 schema 适配（U-3=A）+ 不升版本 3.19.0（U-4=A）**。

| 维度 | 采纳内容 | 被否决/备选 |
|---|---|---|
| ① 不变量 | 在 `tests/invariants/` 新增 8 个模块文件（`overlay.py` / `streaming.py` / `pit_mask.py` / `alignment.py` / `report.py` / `tradability_inputs.py` / `tradability_loader.py` / `execution_shell_alignment.py`，文件名 DESIGN 定稿），各登记 ≥1 条性质断言（候选 I13~I20，见 §6.1），复用 `tests/synthetic` 场景（`clean`/`limit_heavy`/`suspend_gap` 等），派生输入在 invariant 内部构造，不改合成库生成逻辑 | 否决 U-1=A（仅 4 模块）与 B（6 模块）——用户选 C 全清单 8 模块 |
| ② 集成测试 | 新增 `tests/integration/test_new_modules_e2e.py`（或 DESIGN 定名），用 `tests/synthetic` 面板覆盖 **3 组**：E2E-1 overlay 权重闭环；E2E-2 streaming↔批量管线逐位等价；E2E-3 pit_mask + tradability_inputs + alignment 联动链路；既有 34 例保持全绿 | 否决 U-2=A（2 组）与 C（仅 overlay 1 组）——用户选 B（3 组） |
| ③ 聚合 | `scripts/verify_all.py` 增加双 schema 适配：保留旧 `tool/checks` 路径，同时新增新验证脚本的 registry 映射与三族 schema 归一化（`checks` 列表 / `equivalence_pass`/`gate` 等 → `status`），扩充 `TOOLS`；同步更新 `tests/test_verify_all.py` T390-36/37 期望并在 DESIGN/IMPLEMENTATION 登记依据；**不改** p056/p057/p058/verify_pipeline_streaming/verify_runtime_memory 的历史 JSON 契约 | 否决 U-3=B（豁免登记，仅登记不聚合）与 C（给 5 个新脚本加统一 `--report-json`，触及历史 JSON 契约、成本最高） |
| ④ 版本 | **不升版本**（保持 3.19.0）：纯测试 + 只读聚合脚本改动；锚点 `597979DC…`、缓存键 `v2.4.0-cache` 不变；档位 T1，四文档收口 | 否决 U-4=B（升 patch 3.19.1） |
| ⑤ 范围外（不做） | 不改任何生产模块行为（`backtest/*`、`streaming.py`、`modules/`）；不改 `tests/synthetic` 既有 6 场景语义；不引入 Hypothesis 等新依赖；pytest 不跑真实数据对账脚本（保持无 `E:\` 依赖）；不处理 DL-1/DL-2 台账陈旧项；不重构 `verify_all` 现有输出字段语义 | — |

---

## 4. 用户裁决（2026-12-16）

| # | 问题 | 裁决 |
|---|---|---|
| U-1 | 不变量覆盖范围 | **C：全清单 8 模块**——`overlay` / `streaming` / `pit_mask` / `alignment` / `report` / `tradability_inputs` / `tradability_loader` / `execution.shell.alignment` 各 ≥1 条不变量 |
| U-2 | 集成测试补齐方式 | **B：3 组 E2E**——overlay 权重闭环 + streaming↔批量等价 + pit_mask/tradability/alignment 联动 |
| U-3 | `verify_all` 聚合口径 | **A：双 schema 适配**——扩展 `verify_all.py` 识别新增脚本多族 schema 并扩充 `TOOLS`；同步更新 T390-36/37 并登记行为变更依据；不改新脚本历史 JSON 契约 |
| U-4 | 版本与交付形态 | **A：不升版本 3.19.0**（T1；四文档收口；锚点/缓存键不变） |

> 四项未决项均已关闭（判据：裁决落档 + 进入 DESIGN 约束）。

---

## 5. 影响面与不变式（草案）

| # | 不变式（INV） | 验证方式 |
|---|---|---|
| INV-1 | 新增不变量后 `tests/invariants` 收集数 = 14 + 新增数，全部通过且 `<5 s` 预算内 | `pytest -q tests/invariants` 实测计时 |
| INV-2 | 不新增不变量重名；每条 `kind ∈ {bound, monotonic, invariant, equivalence}`、`scenario ∈ SCENARIOS` | `test_registry_unique_and_nonempty` 扩展/保持 |
| INV-3 | 生产默认路径零变更：不改 `backtest/*`、`streaming.py` 等生产源码；容量锚点 `597979DC…` 不变；缓存键 `v2.4.0-cache` 不变；版本保持 3.19.0（U-4=A） | 锚点表/版本守卫测试/文件白名单 |
| INV-4 | `tests/integration/` 既有 34 例保持全绿，新增 3 组 E2E 不依赖 `E:\` 与外部包 | `pytest --collect-only` + 定向回归 |
| INV-5 | `verify_all.py` 既有 4 工具语义与退出码不变；新纳入项的 `missing`/`--strict` 行为与 U-3=A 一致；T390-36/37 更新仅反映工具清单扩展，不改变 `pass/warn/fail` 与退出码语义 | `tests/test_verify_all.py`（含 T390-36/37 更新） |
| INV-6 | 全量回归 0 新增失败；`ruff check .` 通过；无新增依赖 | 全量回归 + ruff |

- **未触面**：`out/capacity_impact.json`、`out/long_side_research.json` 等锚点/研究工件；`tests/synthetic` 既有 6 场景生成逻辑；生产模块文件；版本 pin；历史批次 JSON 产物（p056/p057/p058 等）。

---

## 6. 验收测试计划（T059-1~14 草案，Step 5 细化）

### 6.1 不变量候选矩阵（U-1=C：8 模块）

| 候选 ID | 模块（`Invariant.module`） | 建议 kind | 场景 | 性质断言概要（DESIGN 定稿） |
|---|---|---|---|---|
| I13 | `backtest.overlay` | invariant | `limit_heavy` | `build_exq1_overlay_weights`：权重非负、行和∈{0,1}、持仓⊆有效域（`universe ∩ tradable`）、剔除最差 `exclude_frac`、下限 `rank <= threshold` 不持仓（`exq1_overlay_universe` 同步检查） |
| I14 | `streaming` | equivalence | `clean` | 已 fit static 子管线（子样本规模受控）：`transform_static_streaming(sub, panel, window=...)` 与 `sub.transform(panel)` 逐位一致（NaN 等价）；可附 `iter_periods` 分块无重叠/拼接等价 |
| I15 | `backtest.pit_mask` | invariant | `clean` | `apply_pre_listing_mask(enabled=True)`：`date < list_date` 置 NaN、`date >= list_date` 保持原值、缺失/NaT `list_date` 不掩码；`enabled=False` 原样返回（identity） |
| I16 | `backtest.alignment` | equivalence | `clean` | `build_aligned_returns(close, open, "same_close")`：`returns[0]=NaN`、`returns[1:]=close[1:]/close[:-1]-1`；`compute_overnight_gap` 形状 (T-1,N) 且 `=open[1:]/close[:-1]-1`；扰动未来不影响历史 |
| I17 | `backtest.report` | invariant | `clean` | `build_assumptions(None, alignment)` 含全部 `REQUIRED_ASSUMPTION_KEYS` 且非 None、经 `_validate_assumptions` 通过；缺键/非法值/非 bool 的 `short_leg_unmodeled` → `AssumptionDisclosureError`；`render_markdown` 无异常且含必需列 |
| I18 | `backtest.tradability_inputs` | invariant | `suspend_gap` / `limit_heavy` | `build_tradability_inputs` 在合成面板派生输入上：输出面板/字段与日期×股票对齐、停牌与涨跌停事实一致（不误判/不遗漏）、必需价格无静默 NaN、判定与规则表一致（具体字段 DESIGN 定稿） |
| I19 | `backtest.tradability_loader` | bound/invariant | `clean` | 纯契约切面（不触文件 IO）：`TradabilitySpec`/`TradabilityPlan` 默认值与 P-044 口径一致（如默认 `execute_at='same_close'`）及索引/列对齐契约；具体切面 DESIGN 定稿 |
| I20 | `backtest.execution.shell.alignment` | bound/invariant | `clean` | 恒等残差守卫：构造最小 payload 验证残差为 0 通过、非零触发 `_identity_failed`/guard（纯函数切面；具体切面 DESIGN 定稿） |

> 补充说明：I17-I20 中 `report`/`tradability_loader`/`execution.shell.alignment` 含 IO 或编排成分，DESIGN 须为每个模块选取**纯函数或轻量替身**切面并保证 `<5 s` 总预算；若某模块确无可行纯切面，须在 DESIGN 显式登记并改用最接近的公开契约断言（见 R-6）。

### 6.2 集成 E2E 3 组（U-2=B）

| 组 | 用例（草案） | 落点 |
|---|---|---|
| E2E-1 | 合成面板（`clean`/`limit_heavy`）派生 factor/ret/universe/tradable/mktcap/amount → `exq1_overlay_universe` + `build_exq1_overlay_weights` → 权重域/行和/剔除/下限/持仓约束闭环 | `tests/integration/test_new_modules_e2e.py::test_overlay_e2e_from_synthetic_panel` |
| E2E-2 | 合成面板 → `FactorProcessingPipelineV2`（unified，static 子管线已 fit）→ 批量 `transform` vs `transform_pipeline_streaming` 逐位等价（子样本受控） | `tests/integration/test_new_modules_e2e.py::test_streaming_matches_batch_e2e` |
| E2E-3 | 合成面板 → `build_tradability_inputs` + `apply_pre_listing_mask` + `build_aligned_returns`/`validate_pit`（/`build_alignment_info`）联动：上市前掩码、交易约束与信号-收益对齐口径一致 | `tests/integration/test_new_modules_e2e.py::test_pit_mask_tradability_alignment_e2e` |

### 6.3 验收用例矩阵

| ID | 用例（草案） | 落点 |
|---|---|---|
| T059-1 | 注册表新增不变量（I13~I20）收集并全绿；数量/唯一/kind/scenario 合法；总耗时 `<5 s` | `tests/invariants/test_registry.py` 更新或新测试 |
| T059-2~T059-9 | 逐模块不变量红→绿/负例敏感性（I13~I20 各至少 1 条专项断言或变异感知检查，见 DESIGN） | `tests/invariants/*.py` + 对应测试 |
| T059-10 | E2E-1 overlay 闭环通过 | `tests/integration/test_new_modules_e2e.py` |
| T059-11 | E2E-2 streaming↔批量等价通过 | 同上 |
| T059-12 | E2E-3 pit_mask+tradability+alignment 联动通过 | 同上 |
| T059-13 | `verify_all` 双 schema 适配：三族 schema 归一化、`TOOLS` 扩充、`missing`/`--strict`/退出码、T390-36/37 更新 | `tests/test_verify_all.py`（或新测试） |
| T059-14 | 守护：不升版本 3.19.0、锚点/缓存键不变、既有 34 集成例全绿、`ruff check .`、全量回归 0 新增失败 | 版本/锚点守卫 + 定向 + 全量 |

---

## 7. 遗留与风险

| # | 项 | 处置 |
|---|---|---|
| R-1 | `streaming` 不变量需 fit `StaticFactorPipeline`，在 120×60 面板上可能超过单条 300 ms；若超预算则取子样本或改测 `iter_periods`/`FfillCarry` 性质，**不破坏 `<5 s` 总预算** | DESIGN 定子样本规模；实测计时 |
| R-2 | `tests/synthetic` 无 `list_date`/`ret`/`universe`/`tradable` 字段，需在 invariant 内部由 `close/true_suspend/true_limit_hit/mktcap/amount` 派生；若改共享 `PanelSpec` 会触及 T390-02~06 历史断言 | 不改合成库生成逻辑，派生在 invariant/测试内部完成 |
| R-3 | 直接扩充 `verify_all.TOOLS` 会破坏 T390-36/37 历史断言（F-11） | U-3=A 已裁决：同步更新 T390-36/37 并在 DESIGN/IMPLEMENTATION 登记行为变更依据（仅工具清单扩展，不改 `pass/warn/fail` 与退出码语义） |
| R-4 | 新验证脚本产物分三族 schema（F-10）且默认路径在 `out/` 根（非 `out/verification/`）；聚合器需明确 registry 映射/文件路径/归一化规则，并保留对非法/无关 JSON 的跳过行为 | DESIGN 给出映射表与归一化规则 + 负例测试（顶层非 dict/无 checks/缺文件 skip） |
| R-5 | 测试不依赖真实数据与外部包（RULE-3）：overlay/streaming 集成用例只能用合成面板，不能调用 `verify_long_side_research.py` 的真实数据路径 | 集成用例用 `tests/synthetic`；真实对账继续由 `scripts/p058_exq1_overlay.py` 人工复现 |
| R-6 | U-1=C 含 `tradability_loader` / `execution.shell.alignment` 等 IO/编排型模块，纯性质断言切面需在 DESIGN 逐模块确认；若切面不可行需登记替代契约断言 | DESIGN 逐模块列锚点与切面；IMPLEMENTATION 披露任何偏离 |
| R-7 | 新增 8 条左右不变量 + 3 组 E2E 可能使全量回归时间增长；须控制单测规模与不依赖慢资源 | 子样本/轻量替身；实测耗时记录 |
| L-1 | P-059 台账登记改动（`docs/PROGRESS.md`、`docs/PROJECT_STATUS.md`）与本 RESEARCH 尚未提交 | 收口时随批次一并提交（不单独重启历史提交） |

---

## 8. 变更记录

| 版本 | 日期 | 变更 |
|---|---|---|
| 1.0 | 2026-12-16 | Step 1 初稿：RQ-1~RQ-4、F-1~F-12、方案 A~F、U-1~U-4 待裁决、INV-1~INV-6、T059-1~8 草案、R-1~R-5/L-1~L-2 |
| 1.1 | 2026-12-16 | Step 1 裁决收口：用户裁决 U-1=C（全清单 8 模块）/ U-2=B（3 组 E2E）/ U-3=A（双 schema 适配）/ U-4=A（不升版本 3.19.0）；补 F-10 三族 schema 事实与 F-8 其余模块 API 锚；§3 改为采纳组合；§6 扩为 I13~I20 + E2E 3 组 + T059-1~14；补 R-6/R-7；状态 verified |
