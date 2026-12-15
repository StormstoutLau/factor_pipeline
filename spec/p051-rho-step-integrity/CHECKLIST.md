# 验收：ρ_step 数据完整性（U-14，P-051）

---
id: p051-rho-step-integrity-CHECKLIST
type: checklist
version: 1.0
status: done
date: 2026-12-15
depends: [p051-rho-step-integrity-IMPLEMENTATION]
---

> **基于实施**：[IMPLEMENTATION.md](./IMPLEMENTATION.md) v1.1；**基于设计**：[DESIGN.md](./DESIGN.md) v1.2
> **档位**：T1（Layer-1：`backtest/ablation_runner.py` + `tests/`）；**版本**：3.18.0 → **3.18.1**（patch）
> **结论**：T051-1~16 全绿；定向回归 118 passed（92 + 26）；版本守卫 85 passed；Step 10 独立只读审计 **PASS**（0×P1 / 0×P2 / 0×P3）。

---

## 1. 用例验收（T051-1~16）

| ID | 用例 | 落点 | 结果 |
|---|---|---|---|
| T051-1 | 轴向：逐日截面（秩反转 → −1；恒等 → 1） | `test_p051_rho_step_integrity.py::TestCrossSectionalAxis::test_rowwise_rank_reversal_is_minus_one` / `test_identity_is_one` | ✅ |
| T051-2 | 轴向：单调变换（逐行 z-score → 1） | 同上 `test_rowwise_monotonic_zscore` | ✅ |
| T051-3 | 轴向：部分重排（0<ρ<1） | 同上 `test_partial_row_swap_between_zero_and_one` | ✅ |
| T051-4 | 轴向：NaN 跳过 / 全无效 → NaN | 同上 `test_nan_cells_are_skipped` / `test_all_nan_panel_returns_nan` | ✅ |
| T051-5 | static 键映射（相邻键对逐级秩反转 → 每步 −1） | `TestStaticKeyMapping::test_each_step_pairs_correct_keys` | ✅ |
| T051-6 | 缺键 → NaN（非 1.0）；空中间字典 | 同上 `test_missing_keys_become_nan` / `test_empty_intermediate_all_nan` | ✅ |
| T051-7 | 计算异常 → NaN + warning | 同上 `test_compute_exception_becomes_nan` | ✅ |
| T051-8 | dynamic 映射（imputation/decoupling；缩尾/中性化 NaN） | `TestDynamicKeyMapping::test_mapping` | ✅ |
| T051-9 | mixed 映射（imputation/outlier/neutralize/transform + final） | `TestMixedKeyMapping::test_mapping` | ✅ |
| T051-10 | 正交化：无 hook→1.0；有 hook 秩反转→<0.5；重跑失败→NaN | `TestOrthogonalizerCounterfactual`（3 例） | ✅ |
| T051-11 | 报告：NaN→`N/A`；列集合不变（无 decoupler 列） | `TestReportRendering`（2 例） | ✅ |
| T051-12 | 端到端 static：B3 五键非 NaN + neutralizer<1 + ortho=1.0；B0 全 1.0；中间键 ⊇ 映射键 | `TestEndToEndStatic`（3 例） | ✅ |
| T051-13 | 版本守卫 3.18.1（6 pin + 2 断言 + 运行时） | `TestVersionAnchor`（3 例） | ✅ |
| T051-14 | dynamic 空中间数据仍保留 `decoupler`（NaN）；无 `factor_pipelines` → 5 键 NaN | `TestUnmeasurable`（2 例） | ✅ |
| T051-15 | 未知 `pipe_type` → 五键全 NaN | 同上 `test_unknown_pipe_type_all_nan` | ✅ |
| T051-16 | 旧单测迁移（`dates × stocks` / 行内 z-score / P1-8 双分支） | `tests/test_backtest/test_ablation_runner.py::TestRhoStep` + `TestAblationRunnerSingle` | ✅ |

**计数**：新增文件 **26 passed**；`test_ablation_runner.py` **92 passed**。

---

## 2. 不变式核验（INV-1~9）

| # | 判据 | 证据 | 结果 |
|---|---|---|---|
| INV-1 | 键集合不变：unified/B0 = 5 键；dynamic = 6 键 | T051-5/6/8/9/14；`_collect_rho_steps` `steps += DYNAMIC_L1_MODULES` | ✅ |
| INV-2 | B0 五键全 1.0 | T051-12 `test_b0_all_identity` | ✅ |
| INV-3 | static 五键全非 NaN 且 `neutralizer<1`（v1.2 修订：单调模块 1.0 属正确测量） | T051-12 `test_b3_all_keys_measured`；读数见 §5 | ✅ |
| INV-4 | 缺键/None/异常一律 NaN，无「缺失→1.0」分支 | T051-6/7/15；代码内仅 `orthogonalizer` 无 hook 分支写 1.0（恒等语义） | ✅ |
| INV-5 | 轴向：秩反转 → −1 | T051-1 | ✅ |
| INV-6 | 正交化三分支（1.0 / 实测 / NaN） | T051-10（3 例） | ✅ |
| INV-7 | 生产路径零影响（`rho_step` 不进生产；hooks 为空时不重跑） | `_run_pipeline` 仅 backtest 内部；`git diff` 仅诊断层 | ✅ |
| INV-8 | 报告 NaN→`N/A`、列集合不变；无 JSON 落盘入口 | T051-11；`scripts/run_ablation.py` 不含 rho_step 落盘 | ✅ |
| INV-9 | 可回退：代码 2 文件 + 1 新测试 + 12 版本文件 | §6 | ✅ |

---

## 3. 回归矩阵

| 命令 | 结果 |
|---|---|
| `python -m pytest tests/test_p051_rho_step_integrity.py -q` | **26 passed** |
| `python -m pytest tests/test_backtest/test_ablation_runner.py -q` | **92 passed** |
| `python -m pytest tests/test_p051_rho_step_integrity.py tests/test_fix3_version_unification.py tests/test_backtest/verify_fix3_manual.py tests/test_p042a_types_config_cleanup.py tests/test_p042b_ci_adapters.py tests/test_p042c_static_gate_tightening.py tests/test_p042d_ruff_wide_rules.py -q` | **85 passed** |
| `python -m pytest tests -q`（全量） | **2635 passed / 36 skipped / 0 failed**（1358.40 s） |

**红阶段记录**：改动后首次定向复跑 `test_ablation_runner.py` 为 **2 failed / 89 passed**（`test_monotonic_transform_rho_one` 旧按列口径、`test_rho_step_orthogonalizer_not_always_one` mock 缺 pre_hook），按 DESIGN R-5 迁移后转绿；新建测试首轮 **6 failed / 20 passed**（空中间数据断言含 ortho 恒等、`_panel` 日期长度、版本未 bump），修正后全绿。

**全量计数自洽**：基线 2608 passed + 新增 26（T051-1~15 文件）+ 1（P1-8 拆为「有 hook / 无 hook」两支）= **2635**，skipped 36 不变、0 failed。

---

## 4. 版本锚点（11 pin + 4 守卫）

| 类别 | 文件 | 值 |
|---|---|---|
| pin | `pyproject.toml` / `__init__.py` / `config_v2.py` / `reporting.py` | 3.18.1 |
| pin | `README.md`（`### v3.18.1` 段）/ `CHANGELOG.md`（`## v3.18.1` 段） | 3.18.1 |
| pin | `tests/test_fix3_version_unification.py` / `tests/test_backtest/verify_fix3_manual.py`（`EXPECTED_VERSION`） | 3.18.1 |
| 守卫 | `tests/test_p042a/b/c/d_*.py`（含转义字面量 `3\.18\.1` / `3\\.18\\.1` 链式 pin） | 3.18.1 |

**未改**：`CODE_VERSION="v2.4.0-cache"`、缓存 key version `v1`（无缓存失效）；CHANGELOG/README 的 v3.18.0 历史段逐字保留。

---

## 5. ρ_step 读数对照（合成面板 24×20、2 因子、3% 缺失、3 行业）

复现：`AblationRunner(PipelineV2Config()).run_single(AblationConfig(baseline_level='B3'), ...)`；数据生成与 `TestEndToEndStatic._data` 一致（seed=42）。

| 模块 | 旧实现 | 新实现 | 旧实现原因 / 新实现说明 |
|---|---|---|---|
| `imputer` | 1.0 | **1.0** | 旧：键 `imputation` 不存在→回落；新：插补只改缺失单元，`before` 为 NaN 的股票两侧均剔除，观测值秩不变 |
| `winsorizer` | 1.0 | **1.0** | 旧：`before` 缺 `imputation`→回落；新：裁剪为截面单调映射，秩不变 |
| `scaler` | 1.0 | **1.0** | 旧：`after` 缺 `standardization`→自比 `outlier`；新：`transform`→`standardize` 单调，秩不变 |
| `neutralizer` | 1.0 | **0.9212** | 旧：`standardization`/`neutralization` 均缺→回落；新：行业中性化真实改变截面排序 |
| `orthogonalizer` | 1.0 | **1.0** | 默认 `enabled=False`→无 hook，恒等；`enabled=True` 时为 **0.99998**（近似独立因子的对称正交化，秩几近不变） |
| `B0` | 1.0 ×5 | **1.0 ×5** | 恒等语义不变 |

**结论**：本批唯一可见读数是 `neutralizer`（1.0 → 0.9212）；其余 1.0 为真实测量而非静默回落，映射正确性由 T051-5/8/9 的「逐级秩反转 → 每步 −1」证明。任何对外结论不得声称「5 步读数全部改变」。

---

## 6. 回退

1. `git checkout -- backtest/ablation_runner.py tests/test_backtest/test_ablation_runner.py`；删除 `tests/test_p051_rho_step_integrity.py`。
2. 版本锚点 3.18.1 → 3.18.0（11 pin + 4 守卫）：
   `pyproject.toml` / `__init__.py` / `config_v2.py` / `reporting.py` / `README.md` / `CHANGELOG.md` / `tests/test_fix3_version_unification.py` / `tests/test_backtest/verify_fix3_manual.py` / `tests/test_p042a_types_config_cleanup.py` / `tests/test_p042b_ci_adapters.py` / `tests/test_p042c_static_gate_tightening.py` / `tests/test_p042d_ruff_wide_rules.py`。
3. 无数据迁移、无缓存失效、无 SHA 工件变更。

---

## 7. 遗留与偏离

| # | 项 | 处置 |
|---|---|---|
| L-1 | 多因子仍以首因子代表（U-5） | 本批不改；报告口径注明「单因子代表」 |
| L-2 | mixed 管线生产不可达（`fit` 仅 static/dynamic） | 映射保留，T051-9 手工实例验证 |
| L-3 | ρ_step 无 JSON 落盘入口 | 如未来落盘须按 RFC 8259 将 NaN → `null` |
| L-4 | `imputer/winsorizer/scaler` 读数恒 1.0 | 非缺陷（截面单调算子）；已由 DESIGN v1.2 §3.6 + R-6 登记，报告按真实值展示 |
| 偏离-1 | DESIGN v1.1 的 INV-3「≥3 个 <1」在实测下不可达 | Step 9 实测后升 DESIGN v1.2：改为「5 键非 NaN + neutralizer<1」；理由与证据见 DESIGN §3.6 |

---

## 8. Step 10 独立审计

| 项 | 结果 |
|---|---|
| 审计方式 | 独立只读子代理（不修改文件），核对 DESIGN v1.2 §3/§4/§5、代码 4 处落点、测试 3 文件、版本锚点 |
| 发现 | **P1 0 / P2 0 / P3 0** |
| 总评 | **PASS** |
| 复核要点 | INV-4 无静默回落；键集合契约（5/6 键）；逐日截面无列向残留；反事实 `finally` 恢复；报告 `N/A`；版本链一致；历史 3.18.0 段未被改写；生产 `fit/transform` 零触碰 |

---

## 9. 变更记录

| 版本 | 日期 | 变更 |
|---|---|---|
| 1.0 | 2026-12-15 | 初稿：T051-1~16 验收、INV-1~9 核验、回归矩阵、版本锚点、读数对照、回退、遗留、Step 10 审计 |
