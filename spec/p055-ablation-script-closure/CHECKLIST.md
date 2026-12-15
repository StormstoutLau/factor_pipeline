# 验收：消融脚本收尾与 L2 市值 NaN 守卫（P-055）

---
id: p055-ablation-script-closure-CHECKLIST
type: checklist
version: 1.1
status: accepted
date: 2026-12-16
depends: [p055-ablation-script-closure-IMPLEMENTATION]
---

> **基于实施**：[IMPLEMENTATION.md](./IMPLEMENTATION.md) v1.1；**基于设计**：[DESIGN.md](./DESIGN.md) v1.1
> **档位**：T1（`scripts/` + `modules/factor_decoupler/` + `tests/` + 工件/版本台账）；**版本**：3.18.2 → **3.18.3**（patch）
> **结论**：Step 1-10 完成；T055-1~12 红 9F/3P → 绿 12 passed（Step 10 强化断言后 4.38 s）；真实脚本 exit 0 / 67.26 s（L2 3 configs、报告 11 Experiments / 9 Comparisons，验证后删除）；版本守卫+P-051~P-054 组合 129 passed；全量 **2691 passed / 36 skipped / 0 failed**（1132.39 s）；`ruff check .` 通过；保护面 `PROTECTED_PATHS_EMPTY`；Step 10 独立只读审计 **PASS_WITH_FIXES**（0×P1 / 0×P2 / 5×P3 已处置）→ **accepted**。

---

## 1. 用例验收（T055-1~12）

| ID | 用例 | 落点 | 结果 |
|---|---|---|---|
| T055-1 | 全有限市值行为不变 | `TestDualNeutralizerNaNGuard::test_finite_market_cap_behavior_unchanged` | ✅ |
| T055-2 | 含 NaN 市值不崩溃 + 有效子集回归 | 同上 `test_nan_market_cap_does_not_crash` | ✅ |
| T055-3 | 全缺失/单有效市值退化行业中性化 | 同上 `test_all_or_single_missing_market_cap_falls_back` | ✅ |
| T055-4 | `CompositeDecoupler` 端到端 | 同上 `test_composite_decoupler_end_to_end_with_nan_market_cap` | ✅ |
| T055-5 | `AblationRunner.run_l2` 两臂产出 | 同上 `test_run_l2_dynamic_with_nan_market_cap` | ✅ |
| T055-6 | `analyze_and_save` 经 runner 实例写报告 | `TestRealScriptReport::test_analyze_and_save_uses_runner_and_writes_report` | ✅ |
| T055-7 | 报告失败仅写 JSON 且 `Saved:` 不谎报 md | 同上 `test_report_failure_writes_json_only` | ✅ |
| T055-8 | 横幅使用运行时包版本 | 同上 `test_banner_uses_runtime_version` | ✅ |
| T055-9 | 真实工件 `l2_n_comparisons > 0` | `TestArtifactAndRelease::test_real_artifact_has_l2_comparisons` | ✅（=3） |
| T055-10 | 报告 md 不存在且未跟踪 | 同上 `test_report_md_absent_and_untracked` | ✅ |
| T055-11 | 版本 3.18.3 锚点/缓存键/运行时 | 同上 `test_version_3183_and_cache` | ✅ |
| T055-12 | P-054 脚本契约保持（守护） | 同上 `test_protected_scripts_unchanged` | ✅ |

**计数**：`tests/test_p055_ablation_script_closure.py` **12 passed**（红阶段 9 failed / 3 passed，2.96 s；绿阶段初版 4.53 s；Step 10 强化断言后 4.38 s）。

---

## 2. 不变式核验（INV-1~7）

| # | 判据 | 证据 | 结果 |
|---|---|---|---|
| INV-1 | 全有限市值输入下 `DualNeutralizer` 输出与旧实现逐位一致（`atol=1e-10`） | T055-1（手工逐日两阶段回归对照） | ✅ |
| INV-2 | 含 NaN/Inf 市值面板下不抛 `LinAlgError`、不引入额外 NaN；有效子集回归、缺失股票保留 Stage 1 残差 | T055-2（手工期望逐值对照） | ✅ |
| INV-3 | 有效市值 < 2 或回归失败回退行业中性化/Stage 1 残差，保持形状/索引/列 | T055-3（整日 NaN + 仅 1 有效） | ✅ |
| INV-4 | `CompositeDecoupler` / `AblationRunner.run_l2` 在含 NaN 市值下产出（`L2_unified` + `L2_dynamic`） | T055-4/5 | ✅ |
| INV-5 | `analyze_and_save` 经 runner 实例写 md（含 L2、无重复 B3）；失败仍写 JSON 且 `Saved:` 不含 md；横幅读取包版本 | T055-6/7/8；真实运行报告 11 Experiments（4 baseline + 5 L1 + 2 L2）/ 9 Comparisons | ✅ |
| INV-6 | 真实工件 `l2_n_comparisons > 0`（实测 3），P-054 JSON 契约/字段保持；报告 md 不存在且未跟踪 | T055-9/10/12；P-054 `test_real_artifact_contract` 复跑通过 | ✅ |
| INV-7 | 版本 3.18.3 全锚点与守卫一致；缓存键 `v2.4.0-cache` 不变；零新增依赖；数据/转换/p030 脚本零改动 | T055-11；版本守卫+P-051~P-054 组合 129 passed；保护面 diff 为空（`PROTECTED_PATHS_EMPTY`）；`pyproject.toml` 仅版本行变更 | ✅ |

---

## 3. 回归矩阵

| 命令 | 结果 |
|---|---|
| `python -m pytest tests/test_p055_ablation_script_closure.py -q` | **12 passed**（初版 4.53 s；Step 10 强化断言后 **4.38 s**） |
| `python -m pytest tests/test_p042a_types_config_cleanup.py tests/test_p042b_ci_adapters.py tests/test_p042c_static_gate_tightening.py tests/test_p042d_ruff_wide_rules.py tests/test_fix3_version_unification.py tests/test_backtest/verify_fix3_manual.py tests/test_p051_rho_step_integrity.py tests/test_p052_rho_step_multifactor.py tests/test_p053_ablation_artifact_repro.py tests/test_p054_real_artifact_closure.py -q` | **129 passed**（80.29 s） |
| `python scripts/run_ablation_real.py`（重跑真实工件+报告） | **exit 0**（67.26 s）；L2 3 configs（18 s）；报告生成（11 Experiments / 9 Comparisons）；`Saved:` 含两个绝对路径（`out_dir` 绑定）；报告验证后删除 |
| `ruff check .` | **All checks passed!** |
| `python -m pytest tests -q`（全量） | **2691 passed / 36 skipped / 0 failed**（1132.39 s，100 warnings；基线 2679/36/0 +12）。全量进程启动于 Step 10 强化断言之前（用例数同为 12），强化后 P-055 单独复跑 **12 passed**（4.38 s） |
| 保护面 `git diff --stat -- backtest requirements.txt requirements.lock scripts/convert_legacy_pickles.py scripts/p030_ipca_bayes_research.py` + `git diff --check` | `PROTECTED_PATHS_EMPTY`（输出为空）；`git diff --check` 通过；仅 `dual_neutralizer.py` 生产改动；`pyproject.toml` 仅版本行 3.18.2 → 3.18.3 预期变更；数据文件/转换/p030 零改动 |

### 3.1 红阶段记录

- **改动前**：`python -m pytest tests/test_p055_ablation_script_closure.py -q` → **9 failed / 3 passed**（2.96 s）。
  - 红：T055-2/3/4/5（`np.linalg.LinAlgError: SVD did not converge in Linear Least Squares`，于 `dual_neutralizer.py:189`）；T055-6（报告文件未生成）；T055-7（`Saved:` 谎报 md）；T055-8（横幅硬编码 `v3.1.0`）；T055-9（旧工件 `l2_n_comparisons=0`）；T055-11（版本 3.18.2 未升 3.18.3）。
  - 绿（守护）：T055-1（全有限行为不变）、T055-10（报告 md 本就不存在/未跟踪）、T055-12（P-054 契约保持）。
- **绿阶段**：**12 passed**（初版 4.53 s；Step 10 强化断言后 **4.38 s**）；版本守卫+P-051~P-054 组合 **129 passed**（80.29 s）；真实脚本 **exit 0**（67.26 s）；`ruff check .` 通过。

### 3.2 真实工件重跑实测

| 项 | P-054 工件（v3.18.2） | P-055 工件（v3.18.3） |
|---|---|---|
| 顶层键 | 6 键 | **6 键**（不变） |
| `data_info` | 231×94×3；`factor_names` 含 `turnover` | **相同** |
| `l1_contributions` | 5 条；`p_value_hac` 空值 0 | **相同** |
| `rho_step_by_config` | 9 配置 | **相同** |
| `l2_n_comparisons` | **0**（L2 SVD 崩溃被跳过） | **3**（`L2_unified`/`L2_dynamic`/B3 参照比较；L2_dynamic `ΔIC=-0.0046 / ΔSharpe=-0.2080`） |
| `b3_baseline` | P-054 读数 | **逐位不变**（`ic_mean=-0.00032939065675895727` 等） |
| 严格解析 / `NaN` 字面量 | 通过 / 无 | **通过 / 无**（P-054 T054-11 复跑通过） |
| 报告 md | 未生成（bug） | **生成 4205 B**（11 Experiments / 9 Comparisons，含 L2_dynamic 行与去重 B3 baseline），验证后删除、不跟踪 |

### 3.3 真实脚本运行记录

- 命令：`python scripts/run_ablation_real.py`（cwd=`f:\Coding\factor_pipeline`）
- 退出码 / 耗时：**exit 0 / 67.26 s**（首跑 63.06 s，日志级别调整后复跑 67.26 s）
- 关键输出：`Factor Pipeline 3.18.3 — Real A-Share Ablation`；`Selected: 252 periods × 100 stocks`；`B3: IC_mean=-0.0003, ICIR=nan, Sharpe=0.11 (13s)`；`L1 6 configs, 6 comparisons (0 significant) (28s)`；`L2: 3 configs (18s)`；`L2 路由消融 (3 比较)`；`Saved: ...ablation_real_results.json + ...ablation_real_report.md`；`ALL DONE`。
- 报告生成验证：`# Ablation Study Report`，`Experiments: 11`，`Comparisons: 9`，L2 表含 `L2_unified` 与 `L2_dynamic`，ρ_step 表含 `decoupler` 列；验证后已删除 `notebooks/ablation_real_report.md`，`git ls-files` 未跟踪。
- 真实数据事实：`market_cap` 有 39 个 NaN（局部 per-stock/per-date）；修复后无 `LinAlgError`，不再输出 300+ 行逐日 warning（局部缺失改 `logger.debug`）。

---

## 4. 版本/缓存

| 项 | 结果 |
|---|---|
| 包版本 | **3.18.2 → 3.18.3**（U-2=A；11 pin + P-042a~d 守卫 + P-051~P-055 版本测试同步） |
| 缓存键 | `v2.4.0-cache` 不变 |
| 生产改动 | 仅 `modules/factor_decoupler/core/dual_neutralizer.py`；`OptimizedDualNeutralizer`/`OptimizedCompositeDecoupler` 不改 |
| 其他保护面 | 数据文件、`scripts/convert_legacy_pickles.py`、`scripts/p030_ipca_bayes_research.py` 零改动；零新增依赖 |

---

## 5. 回退

见 DESIGN §6：`dual_neutralizer.py` + `run_ablation_real.py` + 工件 + 版本锚点/守卫 + README/CHANGELOG + PROGRESS/PROJECT_STATUS + P-055 test/spec；删除本地 `notebooks/ablation_real_report.md`（已删）；版本回 3.18.2；无数据/缓存/依赖变更。

---

## 6. 遗留与偏离

| # | 项 | 处置 |
|---|---|---|
| R-1 | 报告 md 含时间戳、不跟踪 | 验证后删除；T055-10 守护 |
| R-2 | 缺失市值股票保留 Stage 1 残差（不填补/不删除） | DESIGN 披露；T055-2/3 固化 |
| R-3 | 逐日缺失市值日志噪声 | 局部缺失 `logger.debug`，仅退化/失败 `logger.warning` |
| L-1 | `L2_dynamic` 读数为探索性（BH 后不显著） | 仅记录，不作结论外推 |
| L-2 | `OptimizedDualNeutralizer` 不读 market_cap / `OptimizedCompositeDecoupler` 已弃用 | 零生产调用，不改 |
| L-3 | `test_more_factors.py` 的 `financial_factors/*.pkl` 未探针（P-054 L-2） | 维持原状 |
| L-4 | P-054 CHECKLIST R-3 的「报告未生成」为 P-054 历史快照 | 不回写历史；P-055 已关闭该遗留（见 F-1/F-8） |

---

## 7. Step 10 独立审计

| 项 | 结果 |
|---|---|
| 审计方式 | Step 10 独立只读审计：general-purpose 子代理，仅 Read/Grep/Glob + 只读 git 命令；不修改文件、不运行 pytest/python |
| 发现 | **0×P1 / 0×P2 / 5×P3**（P3-1~P3-5） |
| 总评 | **PASS_WITH_FIXES**（5×P3 已全部处置） |
| 复核要点 | D1-D5 与实现一致；INV-1~7；T055-1~12；真实工件 `l2_n_comparisons=3` 与报告验证后删除；版本 3.18.3 锚点/守卫一致、缓存键不变；保护面零改动（已核实） |
| P3-1 | RESEARCH F-2/F-9 行号偏差 | 已订正：F-2 `scripts/run_ablation_real.py:211` / 返回 dict 当前 L249-L255；F-9 `tests/test_p053...:151-156` |
| P3-2 | IMPLEMENTATION §3 ruff 实测仍为占位 | 已回填 **`All checks passed!`** |
| P3-3 | PROGRESS P-055 行全量回归占位 | 已回填全量 **2691 passed / 36 skipped / 0 failed**（1132.39 s）+ 强化后 P-055 12 passed + Step 10 审计结果 |
| P3-4 | T055-6/7/8/12 断言偏弱 | 已强化：T055-6 dummy runner 记录 `runner.calls == [(3, 0)]`（1 baseline + 1 非 baseline L1 + 1 L2，去重 B3）；T055-7 断言 `Saved:` 含 `str(tmp_path)`、不含 md；T055-8 精确断言横幅 print 行与 `FACTOR_PIPELINE_VERSION == '3.18.3'`、无 `Factor Pipeline v`；T055-12 补 `out_dir = _OUT_DIR` 与唯一 `Saved:` 行；强化后 12 passed（4.38 s） |
| P3-5 | 缺 Inf/-Inf、重复日期、`lstsq` 异常回退测试 | 已补入：T055-2 增加 `Inf/-Inf` 市值与重复日期 DataFrame 取首行；T055-3 增加 monkeypatch `np.linalg.lstsq` 第 3 次抛 `LinAlgError` 回退行业中性化（第 4 次回归成功）；强化后 12 passed（4.38 s） |

---

## 8. 变更记录

| 版本 | 日期 | 变更 |
|---|---|---|
| 1.0 | 2026-12-16 | Step 7/9 初稿：T055-1~12、INV-1~7、红→绿记录、真实工件/报告实测、回归矩阵（全量待回填）、审计位 |
| 1.1 | 2026-12-16 | Step 10 收口：审计回填（PASS_WITH_FIXES 0×P1/0×P2/5×P3 已处置）；全量 **2691/36/0**（1132.39 s）与保护面 `PROTECTED_PATHS_EMPTY` 回填；强化后 T055 12 passed（4.38 s）；状态 accepted |
