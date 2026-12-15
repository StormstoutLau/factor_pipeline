# 设计：消融脚本收尾与 L2 市值 NaN 守卫（P-055）

---
id: p055-ablation-script-closure-DESIGN
type: design
version: 1.1
status: verified
date: 2026-12-16
depends: [p055-ablation-script-closure-RESEARCH]
upstream: [p054-real-artifact-closure-CHECKLIST]
---

> **基于调研**：[RESEARCH.md](./RESEARCH.md) **v1.1**（F-1~F-12 / U-1=A / U-2=A / U-3=A）
> **档位**：T1（`scripts/` + `modules/factor_decoupler/` + `tests/` + 工件/版本台账）；**版本**：3.18.2 → **3.18.3**（patch）
> **约束**：不改数据文件、不改 `scripts/convert_legacy_pickles.py` / `scripts/p030_ipca_bayes_research.py`；零新增依赖；缓存键 `v2.4.0-cache` 不变

---

## 1. 目标与非目标

**目标**

1. 修复 `DualNeutralizer.transform` Stage 2 对含 NaN/Inf 市值面板的 `np.linalg.lstsq` 崩溃，使 `dynamic_ab` 真实路径与 `AblationRunner.run_l2` 正常产出。
2. 修复 `scripts/run_ablation_real.py` 报告生成接线（实例方法调用）、L2 结果进入报告、baseline 去重、失败时 `Saved:` 不谎报；横幅读取包版本。
3. 重跑真实消融脚本，刷新 `notebooks/ablation_real_results.json`（`l2_n_comparisons` 0 → 3）；`notebooks/ablation_real_report.md` 验证后删除、不跟踪。
4. 版本 patch 3.18.3 全锚点同步（11 pin + P-042a~d 守卫 + P-051~P-055 版本测试），并同步 CHANGELOG / README / PROGRESS / PROJECT_STATUS。

**非目标**

- 不修改 `OptimizedDualNeutralizer` / `OptimizedCompositeDecoupler`（后者已弃用零生产调用，前者不读取 market_cap）。
- 不修改 `CompositeDecoupler` 的 Stage 结构、`pipelines_v2.py` 的 dynamic 流程、`backtest/ablation_runner.py` 的算法。
- 不处理 `test_more_factors.py` 的 `financial_factors/*.pkl`（P-054 L-2 遗留）。
- 不将 `notebooks/ablation_real_report.md` 纳入 git；不改 `scripts/convert_legacy_pickles.py`、数据文件或缓存键。

---

## 2. 关键决策

| # | 决策 | 依据 |
|---|---|---|
| **D1** | `DualNeutralizer.transform` Stage 2：用 `market_cap_data.loc[date]`（DataFrame 重复日期取首行）+ `reindex(common_stocks)` 得到 `mc`；`valid = np.isfinite(mc) & np.isfinite(residual_first)`；`valid.sum() >= 2` 时仅在有效子集 `np.linalg.lstsq`，`residual_final = residual_first.copy()`，有效股票写入回归残差，缺失/非有限市值股票保留 Stage 1 残差；`valid.sum() < 2` 或 `lstsq` 异常时回退 `_neutralize_residual`（行业中性化），再失败保留 `residual_first`；局部缺失记 `logger.debug`，退化/异常记 `logger.warning` | RESEARCH F-4/F-5/F-11、U-1=A、R-2/R-3 |
| **D2** | `scripts/run_ablation_real.py`：`run_ablation` 返回 dict 增 `'runner': runner`；`analyze_and_save` 用 `results['runner'].generate_report(...)`；`report_results = baselines + l1_results 中非 baseline 层 + l2_results 中 L2 层`；`report_comparisons = l1_comparisons + l2_comparisons`；成功写 md 后 `report_written=True`，`Saved:` 行按成功与否用 `os.path.join(out_dir, ...)` 拼接，保留 P-054 源码契约与单行 `Saved:` 含 `out_dir` | RESEARCH F-1/F-2/F-3/F-10、U-3=A |
| **D3** | 启动横幅：`from factor_pipeline import __version__ as FACTOR_PIPELINE_VERSION`；打印 `f"Factor Pipeline {FACTOR_PIPELINE_VERSION} — Real A-Share Ablation"`，删除硬编码 `v3.1.0` | RESEARCH F-1、RQ-3 |
| **D4** | 版本 3.18.2 → **3.18.3**（patch）：`pyproject.toml` / `__init__.py` / `config_v2.py` / `reporting.py` / `README.md` 新段 / `CHANGELOG.md` 新段 + `tests/test_fix3_version_unification.py` / `tests/test_backtest/verify_fix3_manual.py` + `test_p042a~d` 守卫 + `test_p051`/`test_p052` `TestVersionAnchor` + `test_p053`/`test_p054` 版本测试 + P-055 版本测试 | RESEARCH F-9、U-2=A |
| **D5** | 真实工件重跑：`python scripts/run_ablation_real.py` 刷新 JSON（`l2_n_comparisons=3`，其余 P-054 契约保持）；`ablation_real_report.md` 本地生成验证（11 Experiments / 9 Comparisons，含 L2_dynamic）后删除；`PROGRESS` / `PROJECT_STATUS` 登记 P-055 done 与版本 3.18.3 | RESEARCH F-8、U-3=A、P-054 U-2=A |

**已否决**

| 方案 | 否决理由 |
|---|---|
| 在 `analyze_and_save` 内重新 `AblationRunner(...)` 构造实例 | 参数与 `run_ablation` 实例可能漂移（alpha/n_bootstrap）；复用现成 runner 更单一真值源 |
| 对 market_cap 用横截面中位数/均值填补 | 虚构市值暴露、改变权重；缺失股票应由 Stage 1 残差兜底；中位数填补不可解释 |
| 仅脚本层捕获 `LinAlgError` 并跳过 L2 | U-1=A 明确修生产 NaN 守卫；`dynamic_ab` 生产路径本身会崩溃，跳过掩盖缺陷 |
| 将 `ablation_real_report.md` 纳入 git | 报告含生成时间戳，产生非确定性 diff；延续 P-054 U-2=A 验证后删除 |
| 修改 `OptimizedDualNeutralizer` | 不读取 market_cap，零生产调用；超出本批范围 |

---

## 3. 接口与行为契约

### 3.1 `DualNeutralizer.transform` Stage 2（D1）

```python
row = self.market_cap_data.loc[date]
if isinstance(row, pd.DataFrame):
    row = row.iloc[0]
mc = row.reindex(common_stocks).to_numpy(dtype=float)
valid = np.isfinite(mc) & np.isfinite(residual_first)
if int(valid.sum()) >= 2:
    mc_valid = mc[valid].reshape(-1, 1)
    mc_with_const = np.column_stack([np.ones(len(mc_valid)), mc_valid])
    try:
        mc_beta = np.linalg.lstsq(
            mc_with_const, residual_first[valid], rcond=None)[0]
        residual_final = residual_first.copy()
        residual_final[valid] = (
            residual_first[valid] - mc_with_const @ mc_beta)
        if not valid.all():
            logger.debug(...)
    except Exception as e:
        logger.warning(f"日期 {date} 第二阶段市值回归失败，回退行业中性化: {e}")
        try:
            residual_final = self._neutralize_residual(
                residual_first, industry_dum)
        except Exception as exc:
            logger.warning(f"日期 {date} 第二阶段回归失败: {exc}")
            residual_final = residual_first
else:
    logger.warning(f"日期 {date} 有效市值样本不足 ({int(valid.sum())} < 2)，回退行业中性化")
    try:
        residual_final = self._neutralize_residual(residual_first, industry_dum)
    except Exception as e:
        logger.warning(f"日期 {date} 第二阶段回归失败: {e}")
        residual_final = residual_first
```

- 全有限输入：`valid.all()` → 与原实现同一设计矩阵/同样 `lstsq`，逐位一致（T055-1）。
- 部分 NaN/Inf：有效股票参与回归并按回归残差；缺失股票保留 Stage 1 残差（不填补、不删除、不引入 NaN）。
- `<2` 有效市值：整日期回退行业中性化（等价于无市值分支）；任何异常回退不抛出，保持行数/列/索引不变。
- Stage 1 的 `common_stocks = date_factor.dropna().index` 与 `len < 10` 原样返回不变。

### 3.2 `scripts/run_ablation_real.py`（D2/D3）

- `run_ablation` 返回 dict 增加 `'runner': runner`（原键不变）。
- `analyze_and_save` 报告段：
  - `l2_layer_results = [r for r in results['l2_results'] if getattr(getattr(r, 'config', None), 'layer', None) == 'L2']`
  - `report_results = list(results['baselines']) + [r for r in results['l1_results'] if layer != 'baseline'] + l2_layer_results`
  - `report_comparisons = list(results['l1_comparisons']) + list(results['l2_comparisons'])`
  - `report = results['runner'].generate_report(report_results, report_comparisons)`；写 `os.path.join(out_dir, 'ablation_real_report.md')`；成功 `report_written=True`，失败打印既有提示且不中断 JSON 已写。
  - `saved_tail = f" + {os.path.join(out_dir, 'ablation_real_report.md')}" if report_written else ""`
  - `print(f"\nSaved: {os.path.join(out_dir, 'ablation_real_results.json')}{saved_tail}")`（唯一含 `Saved:` 的行，满足 T054-5 `all('out_dir' in line)` 与 `Saved: notebooks/` 不出现）。
- 启动横幅：`print(f"Factor Pipeline {FACTOR_PIPELINE_VERSION} — Real A-Share Ablation")`；`FACTOR_PIPELINE_VERSION` 来自 `factor_pipeline.__version__`。
- 真实运行预期：exit 0；面板不变（231×94×3）；L1 5 条贡献；L2 3 configs/3 comparisons；`l2_n_comparisons=3`；报告 11 Experiments / 9 Comparisons。

### 3.3 版本与文档台账（D4/D5）

- 版本锚点：`pyproject.toml` / `__init__.py` / `config_v2.py` / `reporting.py` / `README.md` `### v3.18.3` / `CHANGELOG.md` `## v3.18.3` / `tests/test_fix3_version_unification.py` / `tests/test_backtest/verify_fix3_manual.py` = 3.18.3。
- 守卫：`tests/test_p042a~d` 中当前版本字面量（含 `3\.18\.3` / `3\\.18\\.3` 转义链）同步；`tests/test_p051_rho_step_integrity.py` / `test_p052_rho_step_multifactor.py` 的 `TestVersionAnchor` 同步；`test_p053` T053-10 / `test_p054` T054-14 同步；P-055 T055-11 新增 3.18.3 守卫。
- `CHANGELOG.md` 顶部新增 v3.18.3 段（v3.18.2 历史段保留）；`README.md` 版本摘要顶部新增 v3.18.3 块；`README.en.md` 当前无 3.18.2 引用，不强制改。
- `spec/p054-real-artifact-closure/CHECKLIST.md` R-3 的「报告未生成」为 P-054 历史快照；本批 `RESEARCH F-1/F-8` 与 `PROGRESS` P-055 说明其已被关闭，不回写历史验收记录。
- `docs/PROGRESS.md` 新增 P-055 行（done；四文档版本、T055 计数、定向/全量、真实运行实测）；`docs/PROJECT_STATUS.md` §1 版本行/当前指针与 §2 范围/P3 视图更新为 3.18.3 / P-055。

---

## 4. 不变式（INV）

| # | 判据 | 承载 |
|---|---|---|
| INV-1 | 全有限市值输入下 `DualNeutralizer` 输出与旧实现逐位一致（`atol=1e-10`） | T055-1 |
| INV-2 | 含 NaN/Inf 市值面板下 Stage 2 不抛 `LinAlgError`、不引入额外 NaN；有效子集回归、缺失股票保留 Stage 1 残差 | T055-2 |
| INV-3 | 有效市值 < 2 或回归失败时回退行业中性化/Stage 1 残差，保持形状/索引/列 | T055-3 |
| INV-4 | `CompositeDecoupler` 与 `AblationRunner.run_l2` 在含 NaN 市值下产出（`L2_unified` + `L2_dynamic`） | T055-4/5 |
| INV-5 | `analyze_and_save` 经 runner 实例写 md（含 L1/L2、无重复 B3）；报告失败仍写 JSON 且 `Saved:` 不含 md；横幅读取包版本 | T055-6/7/8 |
| INV-6 | 真实工件 `l2_n_comparisons > 0`（实测 3），P-054 JSON 契约/字段保持；报告 md 不存在且未跟踪 | T055-9/10/12 |
| INV-7 | 版本 3.18.3 全锚点与守卫一致；缓存键 `v2.4.0-cache` 不变；零新增依赖；数据/转换/p030 脚本零改动 | T055-11 + `git diff --stat` |

---

## 5. 用例

| ID | 用例 | 落点 |
|---|---|---|
| T055-1 | 全有限市值行为不变 | `test_p055_ablation_script_closure.py::TestDualNeutralizerNaNGuard::test_finite_market_cap_behavior_unchanged` |
| T055-2 | 含 NaN 市值不崩溃 + 有效子集回归 | 同上 `test_nan_market_cap_does_not_crash` |
| T055-3 | 全缺失/单有效市值退化 | 同上 `test_all_or_single_missing_market_cap_falls_back` |
| T055-4 | CompositeDecoupler 端到端 | 同上 `test_composite_decoupler_end_to_end_with_nan_market_cap` |
| T055-5 | `run_l2` 两臂产出 | 同上 `test_run_l2_dynamic_with_nan_market_cap` |
| T055-6 | 报告实例调用 + 写 md | `TestRealScriptReport::test_analyze_and_save_uses_runner_and_writes_report` |
| T055-7 | 报告失败仅写 JSON 且不谎报 | 同上 `test_report_failure_writes_json_only` |
| T055-8 | 横幅运行时版本 | 同上 `test_banner_uses_runtime_version` |
| T055-9 | 真实工件 L2 非空 | `TestArtifactAndRelease::test_real_artifact_has_l2_comparisons` |
| T055-10 | 报告 md 不跟踪 | 同上 `test_report_md_absent_and_untracked` |
| T055-11 | 版本 3.18.3/缓存键 | 同上 `test_version_3183_and_cache` |
| T055-12 | P-054 脚本契约保持 | 同上 `test_protected_scripts_unchanged` |

---

## 6. 回退

1. `git checkout -- modules/factor_decoupler/core/dual_neutralizer.py scripts/run_ablation_real.py notebooks/ablation_real_results.json pyproject.toml __init__.py config_v2.py reporting.py README.md CHANGELOG.md docs/PROGRESS.md docs/PROJECT_STATUS.md tests/test_fix3_version_unification.py tests/test_backtest/verify_fix3_manual.py tests/test_p042a_types_config_cleanup.py tests/test_p042b_ci_adapters.py tests/test_p042c_static_gate_tightening.py tests/test_p042d_ruff_wide_rules.py tests/test_p051_rho_step_integrity.py tests/test_p052_rho_step_multifactor.py tests/test_p053_ablation_artifact_repro.py tests/test_p054_real_artifact_closure.py`；删除 `tests/test_p055_ablation_script_closure.py` 与 `spec/p055-ablation-script-closure/`；若 `notebooks/ablation_real_report.md` 存在则删除。
2. 版本 3.18.3 → 3.18.2 反向同步 11 pin + 守卫；删除 README/CHANGELOG 的 v3.18.3 段。
3. 无数据/缓存键/依赖变更。

---

## 7. 风险与遗留

| # | 项 | 处置 |
|---|---|---|
| R-1 | 报告 md 含时间戳、不跟踪 | 验证后删除；T055-10 守护 |
| R-2 | 缺失市值股票保留 Stage 1 残差（非中位数填补） | 在 RESEARCH/DESIGN 披露；T055-2/3 固化 |
| R-3 | 逐日缺失市值日志若用 warning 会产生 300+ 行噪声 | 改 `logger.debug`；仅退化/失败 warning |
| L-1 | `L2_dynamic` 读数为探索性（BH 后不显著） | 仅记录，不作结论外推 |
| L-2 | `OptimizedDualNeutralizer` 不读 market_cap / `OptimizedCompositeDecoupler` 已弃用 | 零生产调用，不改 |
| L-3 | `test_more_factors.py` 的 `financial_factors/*.pkl` 未探针 | 维持 P-054 L-2 口径，不改 |
| L-4 | `docs/PROJECT_STATUS.md` 旧路线图 #4-#8 未立项 | 本批不处理 |

---

## 8. 变更记录

| 版本 | 日期 | 变更 |
|---|---|---|
| 1.0 | 2026-12-16 | Step 3 初稿：D1-D5、§3 契约、INV-1~7、T055-1~12、回退、风险遗留 |
| 1.1 | 2026-12-16 | Step 10 收口：审计 PASS_WITH_FIXES（0×P1/0×P2/5×P3，均文档/测试强化，设计契约 D1-D5/INV-1~7 无变更）；状态 verified；验收见 [CHECKLIST.md](./CHECKLIST.md) v1.1 accepted |
