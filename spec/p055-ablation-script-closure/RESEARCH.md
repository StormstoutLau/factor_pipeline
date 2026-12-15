# 调研：消融脚本收尾与 L2 市值 NaN 守卫（P-055）

---
id: p055-ablation-script-closure-RESEARCH
type: research
version: 1.1
status: verified
date: 2026-12-16
depends: []
upstream: [p054-real-artifact-closure-CHECKLIST]
---

> **档位**：T1（`scripts/` + `modules/factor_decoupler/` + `tests/` + 工件/版本台账）；**版本裁决**：U-2=A 升 patch **3.18.3**
> **来源**：P-054 真实运行实测（exit 0 / 50.83 s，报告生成跳过、L2 跳过）+ 本仓只读取证 + 用户问答裁决（U-1=A / U-2=A / U-3=A）

---

## 1. 问题与目标

| # | 问题 | 目标 |
|---|---|---|
| RQ-1 | `run_ablation_real.py` 每次运行都打印 `Report generation skipped (formatting issue): AblationRunner.generate_report() missing 1 required positional argument: 'comparisons'`，`ablation_real_report.md` 从未生成 | 定位并修复报告生成接线；报告包含 baseline / L1 / L2 结果且不重复 B3；失败时仍写 JSON 且不谎报 md |
| RQ-2 | 真实运行 `L2 skipped: SVD did not converge in Linear Least Squares`，artifact `l2_n_comparisons=0`，`L2_dynamic` 从未在真实数据上产出 | 定位 `DualNeutralizer` Stage 2 对 NaN 市值面板的缺陷并修复；全有限输入行为逐位不变；L2 两臂恢复产出 |
| RQ-3 | 启动横幅硬编码 `Factor Pipeline v3.1.0`，与当前包版本不一致 | 改用 `factor_pipeline.__version__` |
| RQ-4 | 生产模块 `dual_neutralizer.py` 将产生行为修复，版本与报告工件如何收口 | patch 3.18.3 全锚点同步；真实工件重跑刷新；报告 md 验证后删除不跟踪 |

---

## 2. 事实（E1 本仓/实测）

| # | 事实 | 证据 |
|---|---|---|
| F-1 | `AblationRunner.generate_report` 是实例方法 `def generate_report(self, results, comparisons)`；`run_ablation_real.analyze_and_save` 以类直接调用 `AblationRunner.generate_report(list, list)`，第一参数绑定为 `self`，缺 `comparisons` → `TypeError`，被 `except Exception` 捕获后跳过报告 | `backtest/ablation_runner.py:1640-1644`；`scripts/run_ablation_real.py:331-338`；P-054 实测 stdout；P-055 测试 T055-6 红阶段 |
| F-2 | `run_ablation` 已创建本地 `runner`（alpha=0.05 / n_bootstrap=500 / random_seed=SEED），但返回 dict 未带 `runner`；`analyze_and_save` 无法复用运行参数 | `scripts/run_ablation_real.py:211`（当前行号）、返回 dict 当前 L249-L255 |
| F-3 | 报告生成器按 `config.layer` 分节渲染；`l1_results` 含 B3 参照（6 configs = 5 L1 + B3），直接拼接 `baselines + l1_results` 会在 Baseline 表重复 B3；`l2_results` 含 `L2_unified`/`L2_dynamic`/B3 参照（3 configs），仅应把 L2 层结果送入报告 | `backtest/ablation_runner.py:1640-1770`；`scripts/run_ablation_real.py` 实测 `L1 6 configs` / `L2 3 configs`；P-055 首跑报告 12 Experiments 含重复 B3，过滤后 11 |
| F-4 | `DualNeutralizer.transform` Stage 2 在 `market_cap_data` 存在且日期命中时直接 `np.linalg.lstsq(mc_with_const, residual_first)`；真实 `market_cap` 面板 `231×94` 有 **39 个 NaN**；`np.linalg.lstsq` 在含 NaN/Inf 时抛 `LinAlgError: SVD did not converge in Linear Least Squares` | `modules/factor_decoupler/core/dual_neutralizer.py:183-190`；探针 traceback（`load_real_data` → `runner.run_l2` → `pipelines_v2.py:862` → `dual_neutralizer.py:416` → `:189`）；真实运行 NaN 统计 `mv nan 39` |
| F-5 | `DualNeutralizer` Stage 1 已按 `common_stocks = date_factor.dropna().index` 过滤因子 NaN，且 `len < 10` 时原样返回；Stage 2 无市值时走行业哑变量回归并 `try/except` 兜底；仅「有市值」分支缺少 NaN 守卫 | `modules/factor_decoupler/core/dual_neutralizer.py:157-197` |
| F-6 | `OptimizedDualNeutralizer`（`core/optimized.py`）`transform` 当前不使用 `market_cap_data`（无 Stage 2 市值回归分支）；`OptimizedCompositeDecoupler` 标注 v3.4.1 已弃用（零生产调用）。本批只修生产路径 `DualNeutralizer` | `modules/factor_decoupler/core/optimized.py:63-97, 316-343`；`__init__.py` 导出仅是兼容面 |
| F-7 | 生产路径 `DynamicFactorPipeline.fit` 在 `neutralizer_enabled` 或 `decoupler_enabled` 为真时调用 `CompositeDecoupler.fit(X_imputed)`，其内部调用 `DualNeutralizer.fit/transform`；默认 `dynamic_ab` 会触发该路径 | `pipelines_v2.py:835-868`；`modules/factor_decoupler/core/dual_neutralizer.py:412-416` |
| F-8 | 旧真实工件 `notebooks/ablation_real_results.json`（P-054 后）为 6 顶层键、`l2_n_comparisons=0`；修复后重跑 exit 0 / 67.26 s：L2 3 configs、`l2_n_comparisons=3`、`l1_contributions` 5 条、`rho_step_by_config` 9 配置、`b3_baseline` 逐位不变（重跑确定性） | 本轮真实运行 stdout；`notebooks/ablation_real_results.json`；报告 `notebooks/ablation_real_report.md` 4205 B（11 Experiments / 9 Comparisons，含 L2_dynamic），验证后删除 |
| F-9 | 当前版本 3.18.2 锚点 11 pin + P-042a~d 守卫 + `TestVersionAnchor`（P-051/P-052）+ P-053/P-054 版本守卫；缓存键 `v2.4.0-cache` 不变 | `pyproject.toml:7`、`__init__.py:59`、`config_v2.py:360`、`reporting.py:40`、`README.md:44`、`CHANGELOG.md:3`、`tests/test_fix3_version_unification.py:35`、`tests/test_backtest/verify_fix3_manual.py:21`、`tests/test_p042a~d`、`tests/test_p051...:389-412`、`tests/test_p052...:400-420`、`tests/test_p053...:151-156`、`tests/test_p054...:324-329` |
| F-10 | P-054 契约测试要求 `scripts/run_ablation_real.py` 保留字面量 `turnover_raw = _load_pickle_checked(`、`turnover_raw = _load_turnover_source()`、`out_dir = _OUT_DIR`、`Saved:` 行含 `out_dir`、`Saved: notebooks/` 不出现；P-055 不能破坏 | `tests/test_p054_real_artifact_closure.py::test_source_contracts`；`tests/test_p053_ablation_artifact_repro.py::test_output_dir_constant` |
| F-11 | 真实 data 的 `market_cap` 缺失是 per-stock/per-date 的局部 NaN（39 个；并非整行缺失），且 dynamic 管线 `X_imputed` 仍可能有前导/因子 NaN；修复需同时保留 `common_stocks` 过滤与 `len<10` 行为 | 实测 `mv nan 39`；`dual_neutralizer.py:157-163` |
| F-12 | P-055 测试文件 12 例：红阶段 **9 failed / 3 passed**（T055-2/3/4/5/6/7/8/9/11 红，T055-1/10/12 守护绿）；绿阶段 **12 passed**（4.53 s）；Step 10 强化断言后 **12 passed**（4.38 s） | `tests/test_p055_ablation_script_closure.py`；红/绿运行记录 |

---

## 3. 方案

| 方案 | 内容 | 结论 |
|---|---|---|
| **A（采纳）** | 报告：`run_ablation` 返回 `runner`，`analyze_and_save` 用 `results['runner'].generate_report(...)`；`report_results = baselines + 过滤掉 baseline 层级的 l1_results + L2 层级 l2_results`；`report_comparisons = l1_comparisons + l2_comparisons`；成功才在 `Saved:` 追加 report 路径。L2：`DualNeutralizer` Stage 2 用 `reindex` 对齐后取 `valid = isfinite(mc) & isfinite(residual_first)`；`valid.sum() >= 2` 时仅在有效子集做 `lstsq`，有效股票按回归残差、缺失市值股票保留 Stage 1 残差；`valid.sum() < 2` 或回归异常回退行业中性化；局部缺失记录 `logger.debug`，退化/失败记录 `logger.warning`（不注入 NaN）。版本：3.18.2 → 3.18.3。 | **采纳**（U-1=A / U-2=A / U-3=A） |
| B | 报告：在 `analyze_and_save` 内重新构造 `AblationRunner(PipelineV2Config(), alpha=0.05, n_bootstrap=500)` 调实例方法；不传递 runner。 | 否决：重复参数与运行配置漂移风险（alpha/n_bootstrap 可不同）；且 `run_ablation` 已有实例 |
| C | L2：对 market_cap 缺失做横截面中位数/均值填补后全样本回归 | 否决：引入人为市值暴露、改变有效股票权重；且缺失市值股票不应被虚构市值中性化。按有效子集回归 + 保留 Stage 1 残差更保守、可解释 |
| D | L2：在消融脚本层捕获 `LinAlgError` 并跳过 L2，仅登记 | 否决（用户 U-1=A）：生产 `dynamic_ab` 管线本身在含缺失市值数据上会崩溃，只修脚本掩盖真实缺陷；且 `L2_dynamic` 无法产出 |
| E | 报告 md 纳入 git | 否决（U-3=A）：报告含 `生成时间` 时间戳，会导致非确定性 diff；延续 P-054 U-2=A「验证后删除不跟踪」 |

**已否决的边界外方案**：修改 `OptimizedDualNeutralizer`（不读取 market_cap，零生产调用）→ 不必要；修改 `CompositeDecoupler`/`pipelines_v2` 的 Stage 结构 → 超出 NaN 守卫范围；保留 `logger.warning` 逐日输出 → 真实运行 300+ 行噪声。

---

## 4. 用户裁决（2026-12-16）

| # | 问题 | 裁决 |
|---|---|---|
| U-1 | L2_dynamic 真实数据因市值 NaN 崩溃如何处理 | **A：修复生产 NaN 守卫**（改 `modules/factor_decoupler/core/dual_neutralizer.py`） |
| U-2 | 若触及生产模块，版本如何处理 | **A：升 3.18.3**（patch；同步 11 pin + 守卫 + 版本测试） |
| U-3 | 修复后的 `notebooks/ablation_real_report.md` 是否纳入跟踪 | **A：验证后删除不跟踪**（延续 P-054 U-2=A） |

---

## 5. 影响面与不变式

- **生产行为**：含 NaN/Inf 市值的 `DualNeutralizer` Stage 2 不再崩溃；全有限输入路径逐位不变（T055-1）。缺失市值股票保留 Stage 1 残差；有效样本 <2 退回行业中性化。
- **消融输出**：真实工件 `l2_n_comparisons` 0 → 3；`l1_contributions` 5 条、`p_value_hac` 0 空值、`rho_step_by_config` 9 配置、`b3_baseline` 逐位不变；报告 md 生成后删除不跟踪。
- **兼容面**：P-054 脚本契约（T055-12）保留；缓存键 `v2.4.0-cache` 不变；零新增依赖；`p030_ipca_bayes_research.py` / `scripts/convert_legacy_pickles.py` / 数据文件不改。
- **未触面**：`OptimizedDualNeutralizer`、`OptimizedCompositeDecoupler`（已弃用零生产调用）；`test_more_factors.py` 的 `financial_factors/*.pkl`（P-054 L-2 遗留不变）。

---

## 6. 验收测试计划（T055-1~12）

| ID | 用例 | 文件 |
|---|---|---|
| T055-1 | 全有限市值行为不变 | `test_p055_ablation_script_closure.py::TestDualNeutralizerNaNGuard::test_finite_market_cap_behavior_unchanged` |
| T055-2 | 含 NaN 市值不崩溃 + 有效子集回归 | 同上 `test_nan_market_cap_does_not_crash` |
| T055-3 | 全缺失/单有效市值退化行业中性化 | 同上 `test_all_or_single_missing_market_cap_falls_back` |
| T055-4 | CompositeDecoupler 端到端 | 同上 `test_composite_decoupler_end_to_end_with_nan_market_cap` |
| T055-5 | `AblationRunner.run_l2` 两臂产出 | 同上 `test_run_l2_dynamic_with_nan_market_cap` |
| T055-6 | `analyze_and_save` 经 runner 实例写报告 | `TestRealScriptReport::test_analyze_and_save_uses_runner_and_writes_report` |
| T055-7 | 报告失败仍写 JSON 且不谎报 md | 同上 `test_report_failure_writes_json_only` |
| T055-8 | 横幅使用包版本 | 同上 `test_banner_uses_runtime_version` |
| T055-9 | 真实工件 L2 非空 | `TestArtifactAndRelease::test_real_artifact_has_l2_comparisons` |
| T055-10 | 报告 md 不存在且未跟踪 | 同上 `test_report_md_absent_and_untracked` |
| T055-11 | 版本 3.18.3 锚点/缓存键 | 同上 `test_version_3183_and_cache` |
| T055-12 | P-054 脚本契约保持（守护） | 同上 `test_protected_scripts_unchanged` |

---

## 7. 遗留与风险

| # | 项 | 处置 |
|---|---|---|
| R-1 | 报告 md 的时间戳导致非确定性；不跟踪 | 验证后删除；T055-10 守护 |
| R-2 | 缺失市值股票保留 Stage 1 残差 vs 中位数填补的语义差异 | 在 DESIGN 明确披露；T055-2/3 固化；不将缺失股票视为零市值或剔除 |
| R-3 | 逐日缺失市值日志曾用 warning 导致 300+ 行噪声 | 改为 `logger.debug`；仅在退化/回归失败时 warning |
| L-1 | 真实数据 L2_dynamic 读数 `ΔIC=-0.0046 / ΔSharpe=-0.2080` 为点估计；p_HAC 0.0008 但 BH 后不显著（报告 `✗`） | 仅记录，不做统计结论外推；P-055 只保证可产出 |
| L-2 | `OptimizedDualNeutralizer` 不读 market_cap；`OptimizedCompositeDecoupler` 已弃用 | 零生产调用，不在本批修改 |
| L-3 | `test_more_factors.py` 的 `financial_factors/*.pkl` 未探针（P-054 L-2） | 维持原状 |

---

## 8. 变更记录

| 版本 | 日期 | 变更 |
|---|---|---|
| 1.0 | 2026-12-16 | Step 1 初稿：RQ-1~RQ-4、F-1~F-12、方案 A-E、U-1=A/U-2=A/U-3=A、测试计划 T055-1~12、遗留与风险 |
| 1.1 | 2026-12-16 | Step 10 收口：订正 F-2/F-9 行号（P3-1）；补充 F-12 强化后 12 passed（4.38 s）；审计 PASS_WITH_FIXES（0×P1/0×P2/5×P3 已处置）；状态 verified |
