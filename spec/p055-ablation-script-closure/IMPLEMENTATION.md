# 实施：消融脚本收尾与 L2 市值 NaN 守卫（P-055）

---
id: p055-ablation-script-closure-IMPLEMENTATION
type: implementation
version: 1.1
status: verified
date: 2026-12-16
depends: [p055-ablation-script-closure-DESIGN]
upstream: [p054-real-artifact-closure-CHECKLIST]
---

> **基于设计**：[DESIGN.md](./DESIGN.md) **v1.1**（D1-D5 / INV-1~7 / T055-1~12）
> **档位**：T1；**版本**：3.18.2 → **3.18.3**（patch）
> **落地文件**：`modules/factor_decoupler/core/dual_neutralizer.py`、`scripts/run_ablation_real.py`、新增 `tests/test_p055_ablation_script_closure.py`、`notebooks/ablation_real_results.json`、版本锚点与守卫、README/CHANGELOG、PROGRESS/PROJECT_STATUS

---

## 1. 落点

| # | 文件 | 位置 | 改动 |
|---|---|---|---|
| I-1 | `modules/factor_decoupler/core/dual_neutralizer.py` | `DualNeutralizer.transform` Stage 2（改动前 L183-L190） | `reindex(common_stocks)` + `isfinite` 有效子集 `lstsq`；缺失市值股票保留 Stage 1 残差；有效 <2/异常回退行业中性化；局部缺失 `logger.debug`，退化/异常 `logger.warning` |
| I-2 | `scripts/run_ablation_real.py` | 导入区 | `from factor_pipeline import __version__ as FACTOR_PIPELINE_VERSION` |
| I-3 | 同上 | `run_ablation` 返回 dict | 增加 `'runner': runner` |
| I-4 | 同上 | `analyze_and_save` 报告段 | `report_results` = baselines + 非 baseline 的 l1_results + L2 层 l2_results；`report_comparisons` = l1_comparisons + l2_comparisons；`results['runner'].generate_report(...)`；成功写 md，`report_written` 控制 `Saved:` 追加；保留 P-054 `out_dir` 契约 |
| I-5 | 同上 | `main` 横幅 | `print(f"Factor Pipeline {FACTOR_PIPELINE_VERSION} — Real A-Share Ablation")` |
| I-6 | `tests/test_p055_ablation_script_closure.py` | 新建 | T055-1~12：DualNeutralizer NaN 守卫 5 例 + 报告/横幅 3 例 + 工件/版本/契约 4 例 |
| I-7 | `notebooks/ablation_real_results.json` | 重跑产物 | `l2_n_comparisons` 0 → **3**；其余顶层 6 键、`l1_contributions` 5、`p_value_hac` 空值 0、`rho_step_by_config` 9 配置、`b3_baseline` 逐位不变 |
| I-8 | 版本锚点/守卫 | 11 pin + 4 守卫 + P-051/P-052 `TestVersionAnchor` + P-053/P-054 版本测试 | 3.18.2 → **3.18.3**；`tests/test_fix3_version_unification.py` / `verify_fix3_manual.py` 同步；CHANGELOG/README 新增 v3.18.3 段 |
| I-9 | 台账/文档 | `docs/PROGRESS.md` / `docs/PROJECT_STATUS.md` / `spec/p055-*` | 新增 P-055 done 行；PROJECT_STATUS 版本/范围/P3 视图；四文档 |

---

## 2. 代码与配置

### 2.1 `DualNeutralizer.transform`（I-1）

核心逻辑见 [DESIGN §3.1](./DESIGN.md)。关键点：

- `row.reindex(common_stocks)` 处理列缺失为 NaN；重复日期 `DataFrame` 取首行。
- `valid = np.isfinite(mc) & np.isfinite(residual_first)`；`valid.sum() >= 2` 才回归。
- `residual_final = residual_first.copy()`：未通过 `valid` 的股票保持 Stage 1 残差。
- `< 2` 有效样本或 `lstsq` 异常 → 调用 `_neutralize_residual(residual_first, industry_dum)`，异常再兜底 `residual_first`。
- 日志：部分缺失用 `logger.debug`（避免真实运行 300+ 行 warning）；有效不足/回归失败用 `logger.warning`。

### 2.2 `scripts/run_ablation_real.py`（I-2~I-5）

```python
from factor_pipeline import __version__ as FACTOR_PIPELINE_VERSION
...
    return {
        'baselines': baselines,
        'b3': b3,
        'l1_results': l1_results, 'l1_comparisons': l1_comps,
        'l2_results': l2_results, 'l2_comparisons': l2_comps,
        'runner': runner,
    }
...
    l2_layer_results = [
        r for r in results['l2_results']
        if getattr(getattr(r, 'config', None), 'layer', None) == 'L2'
    ]
    report_results = (
        list(results['baselines'])
        + [
            r for r in results['l1_results']
            if getattr(getattr(r, 'config', None), 'layer', None) != 'baseline'
        ]
        + l2_layer_results
    )
    report_comparisons = (
        list(results['l1_comparisons']) + list(results['l2_comparisons'])
    )
    report_written = False
    try:
        report = results['runner'].generate_report(
            report_results, report_comparisons)
        with open(os.path.join(out_dir, 'ablation_real_report.md'), 'w', encoding='utf-8') as f:
            f.write(report)
        report_written = True
    except Exception as e:
        print(f"   Report generation skipped (formatting issue): {e}")

    saved_tail = (
        f" + {os.path.join(out_dir, 'ablation_real_report.md')}"
        if report_written else ""
    )
    print(f"\nSaved: {os.path.join(out_dir, 'ablation_real_results.json')}{saved_tail}")
...
    print(f"Factor Pipeline {FACTOR_PIPELINE_VERSION} — Real A-Share Ablation")
```

- 报告字段：真实运行生成 `# Ablation Study Report`，`Experiments: 11`（B0-B3 4 + L1 5 + L2 2）、`Comparisons: 9`（L1 6 + L2 3），含第 3 节 L2 路由消融 `L2_dynamic` 行；无重复 B3 baseline 行。
- 失败分支保留 JSON（已先写出）；`Saved:` 只列 JSON，不含 md。

### 2.3 测试计划（I-6）

`tests/test_p055_ablation_script_closure.py`（12 例，TDD 红→绿）：

- `TestDualNeutralizerNaNGuard`：T055-1 全有限行为不变；T055-2 含 NaN/Inf/-Inf 市值不崩溃/有效子集 + 重复日期取首行；T055-3 全缺失/单有效退化 + `lstsq` 异常回退行业中性化；T055-4 `CompositeDecoupler` 端到端；T055-5 `AblationRunner.run_l2` 两臂产出。
- `TestRealScriptReport`：T055-6 报告经 runner 实例写 md（构造 `l1_results`/`l2_results` 含 baseline 层，断言仅 `baselines` 1 + 非 baseline L1 1 + L2 层 1 = 3 条且无重复 B3）；T055-7 报告失败仅写 JSON 且 `Saved:` 含 `tmp_path`、不含 md；T055-8 横幅精确 `print(f"Factor Pipeline {FACTOR_PIPELINE_VERSION} — Real A-Share Ablation")` 且 `FACTOR_PIPELINE_VERSION == '3.18.3'`、无 `Factor Pipeline v` 硬编码。
- `TestArtifactAndRelease`：T055-9 真实工件 `l2_n_comparisons > 0`；T055-10 报告 md 不存在且未跟踪；T055-11 版本 3.18.3 锚点/缓存键/运行时；T055-12 P-054 脚本契约（`turnover_raw = _load_pickle_checked(` / `_load_turnover_source()` / `out_dir = _OUT_DIR` / `Saved:` 行含 `out_dir`）。

### 2.4 版本与文档（I-8/I-9）

- 版本 3.18.3 替换范围：`pyproject.toml`、`__init__.py`、`config_v2.py`、`reporting.py`、`README.md`（新段）、`CHANGELOG.md`（新段）、`tests/test_fix3_version_unification.py`、`tests/test_backtest/verify_fix3_manual.py`、`tests/test_p042a_types_config_cleanup.py`、`tests/test_p042b_ci_adapters.py`、`tests/test_p042c_static_gate_tightening.py`、`tests/test_p042d_ruff_wide_rules.py`、`tests/test_p051_rho_step_integrity.py`、`tests/test_p052_rho_step_multifactor.py`、`tests/test_p053_ablation_artifact_repro.py`、`tests/test_p054_real_artifact_closure.py`。
- 转义链（`3\.18\.3` / `3\\.18\\.3`）按各守卫原有模式同步，避免破坏 P-042a~d 的链式自检。
- CHANGELOG v3.18.3 段置于 v3.18.2 之前；README v3.18.3 块置于版本摘要顶部；v3.18.2 历史段保留。

---

## 3. 测试与命令

| 命令 | 预期 | 实测 |
|---|---|---|
| `python -m pytest tests/test_p055_ablation_script_closure.py -q`（红） | T055-2/3/4/5/6/7/8/9/11 红 | **9 failed / 3 passed**（2.96 s） |
| 同上（绿） | 12 passed | **12 passed**（初版 4.53 s；Step 10 强化断言后 **4.38 s**） |
| 版本守卫+P-051~P-054 组合（10 文件） | 全绿 | **129 passed**（80.29 s） |
| `python scripts/run_ablation_real.py` | exit 0；L2 3 configs；报告生成 | **exit 0**（67.26 s；L2 3 configs；报告 11 Experiments / 9 Comparisons） |
| `python -m pytest tests -q`（全量） | 0 新增失败 | **2691 passed / 36 skipped / 0 failed**（1132.39 s，100 warnings；基线 2679/36/0 +12）。全量进程启动于 Step 10 强化断言之前（用例数同为 12），强化后 P-055 单独复跑 **12 passed**（4.38 s） |
| `ruff check .` | 通过 | **All checks passed!** |

> Step 10 独立只读审计 **PASS_WITH_FIXES**（0×P1 / 0×P2 / 5×P3 已处置）；P3-4/P3-5 测试强化后复跑 P-055 **12 passed**（4.38 s）；全量回归结果见上表；收口状态见 [CHECKLIST.md](./CHECKLIST.md) v1.1 accepted。

---

## 4. 文档与台账

- `spec/p055-ablation-script-closure/`：RESEARCH / DESIGN / IMPLEMENTATION / CHECKLIST 四文档。
- `docs/PROGRESS.md`：新增 P-055 行，done + 证据（四文档版本、T055 计数、P-055 实跑、版本 3.18.3）。
- `docs/PROJECT_STATUS.md`：§1 新增 v3.18.3 行并移动当前指针；§2 标题/范围改 v3.18.3 / P-001 ~ P-055；P3 视图补 P-055。
- `spec/p054-real-artifact-closure/CHECKLIST.md`：不回写历史；P-055 文档记录其 R-3 已关闭、R-1/L-2 相关只按 P-054 时点陈述。
- 不新增 ADR；不修改数据文件/依赖锁文件。

---

## 5. 回退

见 [DESIGN §6](./DESIGN.md)：生产模块 + 脚本 + 工件 + 版本锚点/守卫 + README/CHANGELOG + 台账 + 测试/spec；删除本地 `notebooks/ablation_real_report.md`（已删）；版本回 3.18.2；无数据/缓存键/依赖变更。

---

## 6. 未决/遗留

| # | 项 | 处置 |
|---|---|---|
| L-1 | `L2_dynamic` 读数为探索性（`ΔIC=-0.0046 / ΔSharpe=-0.2080`；BH 后不显著） | 仅记录，不作结论外推 |
| L-2 | `OptimizedDualNeutralizer` 不读 market_cap / `OptimizedCompositeDecoupler` 已弃用 | 零生产调用，不改 |
| L-3 | `test_more_factors.py` 的 `financial_factors/*.pkl` 未探针（P-054 L-2） | 维持原状 |
| L-4 | 报告 md 含时间戳但不跟踪 | 验证后删除；T055-10 守护 |

---

## 7. 变更记录

| 版本 | 日期 | 变更 |
|---|---|---|
| 1.0 | 2026-12-16 | Step 5 初稿：I-1~I-9、代码骨架、测试计划、版本/文档台账、回退与遗留 |
| 1.1 | 2026-12-16 | Step 10 收口：全量实测 2691/36/0（1132.39 s）与强化后 P-055 12 passed（4.38 s）回填；审计 PASS_WITH_FIXES（0×P1/0×P2/5×P3 已处置）；状态 verified |
