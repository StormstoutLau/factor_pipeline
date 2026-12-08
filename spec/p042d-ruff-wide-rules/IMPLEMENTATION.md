# 实施文档：P-042d ruff 宽集扩张与存量清零

---
id: p042d-ruff-wide-rules-IMPLEMENTATION
type: design
version: 1.1
status: verified
date: 2026-12-08
depends: [p042d-ruff-wide-rules-DESIGN, p042d-ruff-wide-rules-RESEARCH]
upstream: null
---

> **Feature**：ruff 阻塞集 6 → 10 规则（追加 `E722/F841/F401/E402`），三阶段清零 563 条；版本 **3.17.0** + **ADR-062**。
> **状态**：verified（v1.1，2026-12-08：Step 6 复核后订正 T042d-6 的 import 区口径与 4 项 P3，见 §8）
> **基于设计**：[DESIGN.md](./DESIGN.md)（v1.1 verified）
> **基于调研**：[RESEARCH.md](./RESEARCH.md)（v1.1 verified）
> **基线**：v3.16.0，全量 **2512 passed / 36 skipped / 0 failed**；ruff 6 规则全仓绿；mypy 167 files Success

---

## 1. 实施目标与前置

### 1.1 目标

1. `pyproject.toml`：`select` 扩为 10 规则；新增恰 2 条 `per-file-ignores`（`scripts/**` / `notebooks/**` 的 `E402`）。
2. 阶段 A：E722 18 条改 `except Exception:`；F841 84 条按动作表清理（仅 3 条 safe，其余手工/unsafe 逐条 diff）。
3. 阶段 B：F401 349 条清理——普通 328 自动删、可选探测 6 保留 + `# noqa`、8 条误分类的 try 内死导入删除、`adapters/__init__.py` 7 条改 `as` 别名。
4. 阶段 C：E402 112 条——scripts 48 / notebooks 11 文件级豁免；tests 44 行级 noqa；核心 9 条重排。
5. 版本 3.17.0（11 pin）+ ADR-062 + 5 个既有守卫同步；新增 `tests/test_p042d_ruff_wide_rules.py`（10 例：红 7 + 守护 3）。
6. 全量 `python -m pytest` = **2522 passed / 36 skipped / 0 failed**；`ruff check .` exit 0。

### 1.2 工具与环境

| 项 | 值 |
|---|---|
| 隔离 venv | `out/p042b_toolvenv`（ruff 0.17.6 / mypy 2.4.1） |
| ruff 命令 | 仓根 `f:\Coding\factor_pipeline`，显式 `--config pyproject.toml` |
| 测试入口 | `python -m pytest`（P-042b U-9 方案 A；Anaconda 环境无 ruff） |
| 零新增依赖 | 不改 `requirements.in` / `requirements.lock` / CI test job / tox deps |
| 前置 | v3.16.0 全量绿；`out/p042d_evidence.txt` 为 563 条逐条证据 |

### 1.3 低效排除（Step 5 必填）

| 低效操作 | 排除理由 | 替代 |
|---|---|---|
| 全仓 `ruff format` | 超出本批范围（非目标），会淹没 563 条真实 diff | 只做规则修复 |
| `--unsafe-fixes` 全量盲跑 | F841 81 条含副作用右侧表达式 | 手工动作表 + unsafe diff 仅作交叉核对 |
| 逐文件跑全量 pytest | 单次约 1500 s，反馈环过大 | 阶段定向 + 末尾一次全量 |
| 为 E402 全仓加 112 处 noqa | 噪声大、难审计 | 方案 A：2 条 per-file-ignores + 44 行级 noqa + 核心 9 重排 |
| 给 F841/F401 加文件级豁免 | 隐藏债务，门禁失效 | 逐条清理或行级 noqa（仅 6 条可选探测） |
| 顺手改 mypy 白名单 / CI / lock | 违反 P-042d 非目标与 INV-3/INV-4 | 保持不动 |
| 重写 winsor / neutralizer 降级逻辑 | E722 只需收窄异常类型 | 仅 `except:` → `except Exception:` |
| 为 F841 引入 `# noqa` | 死变量无保留价值 | 删除或保留右侧表达式 |

## 2. 逐文件实施步骤（I-1~I-10）

### I-1 `pyproject.toml` 门禁配置

```toml
[tool.ruff]
target-version = "py310"
extend-exclude = ["out"]

[tool.ruff.lint]
select = ["E9", "F63", "F7", "F82", "F541", "E741", "E722", "F841", "F401", "E402"]

[tool.ruff.lint.per-file-ignores]
"scripts/**" = ["E402"]
"notebooks/**" = ["E402"]
```

- 顺序保持既有 6 条在前、新 4 条按 `E722,F841,F401,E402` 追加（T042d-1 精确断言）。
- `per-file-ignores` 仅此 2 条（T042d-2 精确断言 `==`，防止后续悄悄扩张）。
- `extend-exclude = ["out"]` 不变；`out/` 下的取证脚本/工具 venv 不参与门禁。

### I-2 阶段 A：E722（18 条，全部在 `modules/`）

统一 `except:` → `except Exception:`，**只改异常类型，保留 except 后原有降级逻辑**（`pass` / 默认值 / `continue` / 回退分支）。

| 文件 | 行号 | 函数上下文 |
|---|---|---|
| `modules/factor_adaptive_winsor/core/data_diagnoser.py` | 414 | `_detect_multimodality` |
| 同上 | 450 / 458 / 467 | `_analyze_time_series`（自相关 / 趋势 / 季节性） |
| `modules/factor_adaptive_winsor/core/enhanced_transformers.py` | 841 / 877 | `_smooth_upper_transition` / `_smooth_lower_transition` |
| 同上 | 1388 / 1426 | `_kde_based_thresholds` / `_mixture_model_thresholds` |
| `modules/factor_adaptive_winsor/core/evaluators.py` | 180 | `_calculate_information_preservation` |
| 同上 | 220 / 224 | `_calculate_rank_preservation` |
| 同上 | 428 | `_validate_statistical_properties` |
| 同上 | 524 / 544 | `_validate_modeling_suitability` |
| 同上 | 606 | `_validate_business_rules` |
| `modules/factor_adaptive_winsor/core/transformers.py` | 929 / 944 | `_apply_quantile` / `_fallback_standardization` |
| `modules/factor_neutralizer/core/FactorNeutralizer.py` | 638 | `_load_market_value_data` |

验收：`ruff check . --select E722` = 0；winsor / neutralizer 定向测试全绿。

### I-3 阶段 A：F841（84 条）

**动作分类**（总数 84；按 `out/p042d_evidence.txt` 逐条判定）：

| 动作 | 条数 | 语义 |
|---|---|---|
| `DEL` | 47 | 右侧为字面量 / 纯读取 / 纯计算，删除整条语句（多行语句删完整续行） |
| `EXPR` | 31 | 右侧为构造器 / 流水线执行 / 写盘 / 诊断调用，去掉赋值、保留调用为裸表达式（零行为变化） |
| `AS_E` | 3 | `except Exception as e:` → `except Exception:` |
| `AS_F` | 1 | `with open(...) as f:` → 去掉 `as f` |
| `UNPACK` | 2（同一行） | `panels.py:773` 的 `rho, lo, hi = 1.0, 1.0, 1.0` → `rho = 1.0`；并预清 766/769 的同构赋值（避免级联 F841） |

**DEL（47）**——删除整条语句：

- `backtest/unified_drift.py:267` `icir`
- `modules/endogeneity_estimators/core/profile_gmm.py:93` `FtF`、`:94` `FtR`
- `modules/factor_adaptive_winsor/core/enhanced_transformers.py:340` `kurtosis`、`:483` `trans_ranks`、`:1193` `inv_xi`
- `modules/factor_adaptive_winsor/core/transformers.py:182` `skewness`、`:912` `max_val`
- `modules/factor_fingerprint/core/monitor.py:147` `current_class`
- `modules/factor_fingerprint/core/semantic_fusion.py:226` `prior_prob`、`:227` `likelihood_prob`
- `notebooks/demo_v3_1_0.py:284` `n_periods`
- `optimizer.py:638` `last_before`、`:639` `last_after`、`:778` `n_total`、`:779` `n_periods`
- `scripts/verify_hac_stata.py:148` `se_s`
- `tests/integration/test_imputer_ablation_lookahead.py:78` `ground_truth`
- `tests/integration/test_imputer_e2e_causal.py:95` `filled_mask`
- `tests/test_backtest/test_drift_improvements.py:184` `combined`（续行 184-186 全删）
- `tests/test_backtest/test_factor_metrics.py:336` `valid`
- `tests/test_backtest/test_look_ahead_bias.py:26/88/122/149/175` `dates`（5 条）
- `tests/test_backtest/test_multiple_testing.py:109` `sorted_p`、`:875` `x`
- `tests/test_backtest/test_p0_2_pipeline_in_loop.py:164` `trial_scores`、`:166` `original_objective`
- `tests/test_endogeneity_estimators/test_estimators.py:706` `returns`
- `tests/test_factor_fingerprint/test_regime_switching.py:138` `rng`
- `tests/test_factor_orthogonalizer/test_adapter.py:302/317` `first_name`
- `tests/test_factor_orthogonalizer/test_core_algorithms.py:564` `F_non_contig`
- `tests/test_factor_significance.py:149` `factor_dict`（149-151 全删）、`:152` `y_df`
- `tests/test_fix7_import_order.py:87` `core_before`
- `tests/test_grouped_orthogonalizer.py:152` `fd`、`:340` `t0`、`:342` `t1`、`:345` `t2`
- `tests/test_p3_phase3_optimizer.py:151` `expected`
- `tests/test_tradability_p023.py:669` `hashes`（续行 669-670 全删）
- `tests/unit/test_fix_p0_df_tau.py:26` `T`、`:37` `rho`
- `tests/verify_objective_function.py:231` `train_ret`

**EXPR（31）**——保留调用为裸表达式：

- `demo.py:114` `pipeline`、`demo_v2.py:310` `classifications`
- `modules/factor_neutralizer/utils/error_handling.py:335` `error_handler`
- `pipelines_v2.py:2102` `ic_series`
- `tests/test_backtest/test_ablation_runner.py:984/1230/1364/1485/1652` `comparisons`、`:1120/1139/1155/1274/1286/1762/1783` `results`（12 条）
- `tests/test_backtest/test_engine.py:345` `engine`
- `tests/test_backtest/test_power_curve.py:87` `power`
- `tests/test_backtest/test_specification_logger.py:68` `commit_hash`
- `tests/test_endogeneity_check/test_endogeneity.py:410` `s1`
- `tests/test_factor_fingerprint/test_tail_regime_score.py:37` `fp`（去赋值保留构造；实测按 EXPR 处置，见 S9-3）
- `tests/test_factor_orthogonalizer/test_adapter.py:495` `result`
- `tests/test_factor_orthogonalizer/test_core_algorithms.py:110` `T`
- `tests/test_integration.py:228` `result1`
- `tests/test_p1_fixes.py:481/505/527` `adapter`（去掉 `adapter = `，调用仍在 `assertRaises` 内）
- `tests/test_p2_fixes.py:401` `result`
- `tests/unit/test_task6_intermediate_logging.py:38/54` `result`
- `tests/unit/test_td3_neutralizer_semantics.py:298` `adapter`

**AS_E（3）**：

- `modules/factor_adaptive_winsor/core/enhanced_transformers.py:645`
- `modules/factor_neutralizer/core/FactorNeutralizer.py:323`
- `tests/verify_objective_function.py:241`

**AS_F（1）**：`backtest/specification_logger/spec_log.py:37`。

**UNPACK（1 行 2 变量 + 级联预清）**：`backtest/execution/shell/panels.py` 的 766/769/773 三行统一只绑定 `rho`：

```python
rho = 1.0                      # 原 rho, lo, hi = 1.0, 1.0, 1.0
...
rho, _, _ = estimate_rho(ex_d.to_numpy())   # 原 rho, lo, hi = estimate_rho(...)
...
rho = 1.0                      # 原 rho, lo, hi = 1.0, 1.0, 1.0
```

`lo`/`hi` 在该函数内 773 之后无消费（其余出现属其他函数），行为不变。

**级联清理**：上述修改后重跑 `ruff check . --select F841`，处理新暴露的 F841（已知候选：`test_multiple_testing.py:874` 的 `rng`、`panels.py:766/769` 的 `lo`/`hi` 可能因删除/改写而浮现）。以最终 0 条为准。

### I-4 阶段 B：F401（349 条）

**B-1 `adapters/__init__.py` 7 条改 `as` 别名（不改 `__all__`）**：

```python
from ._imports import _import_external_class as _import_external_class
from ._imports import _temp_sys_path as _temp_sys_path
from .garch import GarchWhiteningAdapter, HAS_ARCH as HAS_ARCH, _arch_model as _arch_model
from .processing import (
    ProcessingAdapter,
    _MIN_RANK_CROSS_SECTION_OBS as _MIN_RANK_CROSS_SECTION_OBS,
    _TRANSFORMATION_ALIASES as _TRANSFORMATION_ALIASES,
    _TRANSFORMATION_METHODS as _TRANSFORMATION_METHODS,
)
```

- `__all__` 保持 6 名公共类；7 个私有名仍可通过 `adapters.<name>` 访问（T042d-4 守护）。

**B-2 可选依赖探测保留 + `# noqa: F401`（6 条）**：

| 文件:行 | 导入 | 注释 |
|---|---|---|
| `modules/factor_neutralizer/core/FactorNeutralizer.py:67` | `from numba import jit, prange` | Numba 可用性探测；仅 `NUMBA_AVAILABLE` 被消费 |
| `tests/test_backtest/test_p0_2_pipeline_in_loop.py:55/83/132` | `import optuna` | 可用性探测，未安装则 `pytest.skip` |
| `tests/test_backtest/verify_p0_2_manual.py:82` | `import optuna` | 可用性探测，未安装则跳过 |

**B-3 try 内死导入删除（8 条）**——Step 5 回源订正：证据脚本按“最近的 `try:`”启发式把这 8 条标为 `try_import`，实际并非可选依赖探测，删除不影响降级语义：

| 文件:行 | 名称 | 说明 |
|---|---|---|
| `pipelines_v2.py:34` | `_apply_bonferroni_shared` | try 内死别名；兄弟 `_apply_bh_fdr_shared` 才是消费项 |
| `pipelines_v2.py:43` | `SemanticPrior` / `ArbitratedResult` | 顶层 `from factor_pipeline...` 多行导入内的未使用名 |
| `pipelines_v2.py:51` | `DecouplerConfig` | 顶层 `from ... import (...)` 内未使用名 |
| `pipelines_v2.py:1707` | `import numpy as _np` | 方法内未使用局部导入（`np` 已在模块顶部） |
| `notebooks/demo_v3_3_0.py:602/603/604` | `InteractiveFEChecker` / `LewbelInternalIVChecker` / `EndogeneityThreatAssessor` | cell 级导入块内未使用名 |

**B-4 普通未使用 328 条自动修复**：

```powershell
& 'F:\Coding\factor_pipeline\out\p042b_toolvenv\Scripts\python.exe' `
  -m ruff check --config pyproject.toml . --select F401 --fix
& 'F:\Coding\factor_pipeline\out\p042b_toolvenv\Scripts\python.exe' `
  -m ruff check --config pyproject.toml . --select F401
```

- 先完成 B-1/B-2/B-3 再自动修，避免 `--fix` 误删再导出与探测导入。
- 审查热点（实测）：`tests/test_p1_fixes.py` 17、`modules/factor_imputer/*` 81、`pipelines_v2.py`（手工后余 2）、`notebooks`（手工后余 9）、`tests/test_backtest/test_unified_drift.py` 6、`backtest/execution/shell/runner.py` 6。
- 审查规则：对 `from factor_pipeline...` 的删除逐条确认无“为副作用而导入”与无跨模块属性访问；对标准库/数值库导入直接接受。
- 自动修后重跑一次（级联：某导入删除后可能使同文件另一导入变成未使用）。

**B-5 烟测**：

```powershell
python -c "import factor_pipeline; import factor_pipeline.adapters as a; import factor_pipeline.pipelines_v2 as p; print(len(a.__all__), p.FactorProcessingPipelineV2.__name__)"
```

### I-5 阶段 C：E402（112 条）

**C-1 文件级豁免（59 条）**：`scripts/**` 48 + `notebooks/**` 11 → I-1 的 2 条 `per-file-ignores`。理由见 RESEARCH §3.1（入口脚本/交互式 notebook 的运行结构，按文件性质而非历史负担豁免）。

**C-2 tests 行级 noqa（计划 44 条 / 实际 43 条）**：在 ruff 报告行尾追加 `  # noqa: E402`。

> 实施口径：F401 自动修删除了 1 条同时命中 E402 的 tests 未使用 import，E402 总数由 112 降为 110（另 1 条为核心 `transformers.py` 的 enhanced_transformers 导入，见 C-3）。

| 文件 | 行号 | 条数 |
|---|---|---|
| `tests/test_adapters/test_module_enabled.py` | 159 | 1 |
| `tests/test_backtest/test_e2e_cached_pipeline.py` | 36-37 | 2 |
| `tests/test_backtest/test_engine.py` | 21-22 | 2 |
| `tests/test_backtest/test_p0_duckdb_pivot.py` | 34-35 | 2 |
| `tests/test_backtest/verify_cached_data_loader.py` | 32-34 | 3 |
| `tests/test_backtest/verify_factor_cache.py` | 34-35 | 2 |
| `tests/test_backtest/verify_fix1_manual.py` | 23-24, 43 | 3 |
| `tests/test_backtest/verify_fix2_manual.py` | 22, 27 | 2 |
| `tests/test_backtest/verify_fix3_manual.py` | 104, 143 | 2 |
| `tests/test_backtest/verify_fix4_manual.py` | 54 | 1 |
| `tests/test_backtest/verify_v3_0_0_t4_manual.py` | 29-30 | 2 |
| `tests/test_break_monitor_scheduler.py` | 23 | 1 |
| `tests/test_dag.py` | 23 | 1 |
| `tests/test_deprecated_nonprod_decouplers.py` | 20 | 1 |
| `tests/test_dynamic_component_separability.py` | 25-27 | 3 |
| `tests/test_factor_decoupler/test_composite_component_flags.py` | 25 | 1 |
| `tests/test_factor_fingerprint/verify_v3_0_0_t1_manual.py` | 28 | 1 |
| `tests/test_o2_review_gaps.py` | 25-28, 31 | 5 |
| `tests/test_p047_runtime_memory.py` | 21 | 1 |
| `tests/test_structural_break_monitor.py` | 23, 27 | 2 |
| `tests/test_tradability.py` | 156-157 | 2 |
| `tests/test_unified_routing.py` | 27 | 1 |
| `tests/unit/test_imputer_lookahead_fix.py` | 400-401, 930 | 3 |

> 合计 **23 文件 / 计划 44 条**；实际新增 **43 条**（`verify_fix1_manual.py` 计划 3 条中 1 行 `import re` 为 F401 死导入，随自动修复删除）。多行 `from ... import (` 的 noqa 加在起始行；路径注入后的必要导入语义不变。

**C-3 核心 9 条重排（计划 9 条 / 实际 8 条 / 5 文件）**：

> 实施口径：`modules/factor_adaptive_winsor/core/transformers.py:18` 的 enhanced_transformers 导入被 F401 判定为未使用并删除，该 E402 随之消失；其余 8 条按下表重排。

| 文件 | 违规行 | 现状 | 目标 |
|---|---|---|---|
| `__init__.py` | 34 / 35 / 42 | `import logging` + `logger = ...`（L31-32）夹在 import 块中间 | `logger = ...` 移到 L42 与 L45 的 try 块**之间**（try 的 except 分支 L56 使用 logger，不能越过 try）；`import logging` 留在 import 区 |
| `optimizer.py` | 35 / 38 | scipy 与 factor_pipeline 导入位于 logger（L24）与 optuna try 块（L27-32）之后 | scipy / factor_pipeline 导入上移到 L22 之后、logger 之前；optuna try 块与 `HAS_OPTUNA` 语义不变 |
| `performance.py` | 19 | `import statsmodels.api as sm` 在 logger（L16）之后 | 上移到 L13-14 之后、logger 之前 |
| `pipelines_v2.py` | 62 | `from scipy import stats as _scipy_stats` 在 logger（L54）之后 | 连同 P2.5 注释上移到 L52 之后、logger 之前 |
| `backtest/health_bridge.py` | 31 | factor_fingerprint 导入在 logger（L27）之后 | 上移到 logger 之前 |
| `modules/factor_adaptive_winsor/core/transformers.py` | 18 | `from .enhanced_transformers import (...)` 在 logger（L17）之后 | logger 移到该导入块（L18-22）之后 |

验收：`ruff check . --select E402` = 0（豁免面之外无残留）；T042d-6 守护。

> **import 区口径**：T042d-6 把“仅含 import/赋值的顶层 `try/except` 块”视为 import 区（与 ruff E402 对 `try: import ...` 的放行一致）。因此 `pipelines_v2.py` 的 L32-37 try 块保持原位，只需把 L62 的 scipy 导入上移到 logger 之前；`optimizer.py` 的 optuna try 块同理保持“import 区”语义。

### I-6 版本 3.17.0（11 pin）与既有守卫同步

| # | 文件 | 编辑 |
|---|---|---|
| 1 | `pyproject.toml` L7 | `version = "3.17.0"` |
| 2 | `__init__.py` | `__version__ = "3.17.0"`（重排后行号以实际为准） |
| 3 | `config_v2.py` L360 | `default="3.17.0"` |
| 4 | `reporting.py` L40 | `pipeline_version: str = "3.17.0"` |
| 5 | `tests/test_fix3_version_unification.py` L35 | `EXPECTED_VERSION = "3.17.0"` |
| 6 | `tests/test_backtest/verify_fix3_manual.py` L21 | `EXPECTED_VERSION = "3.17.0"` |
| 7 | `README.md` | 新增 `### v3.17.0 ...` 块（置于 L44 v3.16.0 前） |
| 8 | `CHANGELOG.md` | 新增 `## v3.17.0 ...` 首条 |
| 9 | `tests/test_p042b_ci_adapters.py` test_16 | 8 条锚点 + L168-169 交叉断言（正则字面量在 L169） = 9 处 → 3.17.0 |
| 10 | `tests/test_p042a_types_config_cleanup.py` test_11 | 6 条正则 + L252/L253 README/CHANGELOG = 8 处 → 3.17.0 |
| 11 | `tests/test_p042c_static_gate_tightening.py` test_09 | 10 条锚点 + L188 `3\\.16\\.0` = 11 处 → 3.17.0 |

**既有 select 守卫同步（2 个）**：

| 文件 | 用例 | 变更 |
|---|---|---|
| `tests/test_p042b_ci_adapters.py` | `test_09_ruff_config` | `select` 6 → 10（与 I-1 完全一致） |
| `tests/test_p042c_static_gate_tightening.py` | `test_02_ruff_blocking_rules` | `select` 6 → 10（与 I-1 完全一致） |

> 合计 **5 个既有测试**（3 版本 + 2 select）必须同步，否则首跑 5 红。

### I-7 ADR-062 与占用表

在 `DECISIONS.md` 的 ADR-061 之后、`## 路线图`（L3935）之前追加：

```markdown
## ADR-062: ruff 宽集扩张与 E402 入口脚本豁免 (v3.17.0)

**日期**: 2026-12-08
**状态**: 已采纳（v3.17.0, 2026-12-08）
**优先级**: P2

### 背景
- ruff 阻塞集停留在 6 规则；E722/F841/F401/E402 共 563 条存量（实测：18/84/349/112）。
- E402 的 103 条集中在入口脚本（48）、交互式 notebook（11）与 tests 路径注入（44），属运行结构；核心模块仅 9 条真乱序。

### 决策
1. `select` 追加 `E722/F841/F401/E402`（共 10 规则）。
2. E722 统一 `except Exception:`，保留降级逻辑；不再吞 `BaseException`。
3. F841 手工/unsafe + 逐条 diff；右侧副作用表达式保留为裸表达式。
4. F401：普通未使用删除；可选依赖探测保留并 `# noqa: F401`；`__init__.py` 私有再导出改 `as` 别名，`__all__` 不变。
5. E402：`scripts/**` 与 `notebooks/**` 文件级豁免；`tests/**` 行级 noqa；核心 9 条重排。

### 影响
- 门禁新增 4 规则；CI/tox 命令不变（`ruff check .` 自动继承）。
- 删除 328 条未使用 import、84 条死变量；18 处异常捕获不再吞 `BaseException`。
- 版本 3.16.0 → 3.17.0（minor）。

### 替代方案
| 方案 | 拒绝理由 |
|---|---|
| E402 全部行级 noqa（112 处） | 噪声大、难审计 |
| tests 也文件级豁免 | 掩盖真乱序 |
| 不纳入 E402（只清 451 条） | 违背 563 全量裁决 |

### 回滚
恢复 `select` 6 规则并删除 `per-file-ignores`；按 A/B/C 阶段回退提交；版本回 3.16.0。
```

占用表 `DECISIONS.md` L64 之后追加：

```markdown
| ADR-062 | ruff 宽集扩张与 E402 入口脚本豁免 | v3.17.0, 2026-12-08 |
```

### I-8 新增测试文件全文

`tests/test_p042d_ruff_wide_rules.py`：

```python
# -*- coding: utf-8 -*-
"""P-042d ruff 宽集扩张与存量清零（T042d-1~10）"""
import ast
import sys
import unittest
from pathlib import Path

try:
    import tomllib
except ImportError:  # Python 3.10
    import tomli as tomllib

_ROOT = Path(__file__).resolve().parent.parent
_PARENT = _ROOT.parent
if str(_PARENT) not in sys.path:
    sys.path.insert(0, str(_PARENT))

_SELECT = ["E9", "F63", "F7", "F82", "F541", "E741", "E722", "F841", "F401", "E402"]
_CORE_E402 = [
    "__init__.py",
    "optimizer.py",
    "performance.py",
    "pipelines_v2.py",
    "backtest/health_bridge.py",
    "modules/factor_adaptive_winsor/core/transformers.py",
]


def _read(rel):
    return (_ROOT / rel).read_text(encoding="utf-8")


def _pyproject():
    return tomllib.loads(_read("pyproject.toml"))


def _is_docstring(node):
    return (
        isinstance(node, ast.Expr)
        and isinstance(node.value, ast.Constant)
        and isinstance(node.value.value, str)
    )


def _is_import_region(node):
    """顶层 import，或仅含 import/赋值的 try/except 导入块（对齐 ruff E402 语义）。"""
    if isinstance(node, (ast.Import, ast.ImportFrom)):
        return True
    if isinstance(node, ast.Try) and not node.orelse and not node.finalbody:
        return all(
            isinstance(stmt, (ast.Import, ast.ImportFrom, ast.Assign))
            for stmt in node.body
        )
    return False


class TestRuffConfig(unittest.TestCase):
    def test_01_select_ten_rules(self):
        cfg = _pyproject()
        self.assertEqual(cfg["tool"]["ruff"]["lint"]["select"], _SELECT)

    def test_02_per_file_ignores_exact(self):
        cfg = _pyproject()
        self.assertEqual(
            cfg["tool"]["ruff"]["lint"]["per-file-ignores"],
            {"scripts/**": ["E402"], "notebooks/**": ["E402"]},
        )

    def test_03_no_bare_except_in_modules(self):
        offenders = []
        for path in sorted((_ROOT / "modules").rglob("*.py")):
            tree = ast.parse(path.read_text(encoding="utf-8-sig"))
            for node in ast.walk(tree):
                if isinstance(node, ast.ExceptHandler) and node.type is None:
                    offenders.append(f"{path.relative_to(_ROOT)}:{node.lineno}")
        self.assertEqual(offenders, [], f"裸 except {len(offenders)} 处: {offenders[:5]}")


class TestImportContracts(unittest.TestCase):
    def test_04_adapters_contract(self):
        import factor_pipeline.adapters as adapters
        public = {
            "PipelineStep", "ImputerAdapter", "ProcessingAdapter",
            "NeutralizerAdapter", "GarchWhiteningAdapter", "OrthogonalizerAdapter",
        }
        private = {
            "_import_external_class", "_temp_sys_path", "HAS_ARCH", "_arch_model",
            "_TRANSFORMATION_ALIASES", "_TRANSFORMATION_METHODS",
            "_MIN_RANK_CROSS_SECTION_OBS",
        }
        self.assertEqual(set(adapters.__all__), public)
        for name in public | private:
            self.assertTrue(hasattr(adapters, name), name)

    def test_05_optional_imports_kept(self):
        neutralizer = _read("modules/factor_neutralizer/core/FactorNeutralizer.py")
        self.assertIn("from numba import jit, prange", neutralizer)
        self.assertIn("NUMBA_AVAILABLE", neutralizer)
        optimizer = _read("optimizer.py")
        self.assertIn("import optuna", optimizer)
        self.assertIn("HAS_OPTUNA", optimizer)

    def test_06_core_imports_on_top(self):
        offenders = []
        for rel in _CORE_E402:
            tree = ast.parse(_read(rel))
            body = list(tree.body)
            if body and _is_docstring(body[0]):
                body = body[1:]
            first_non_import = next(
                (i for i, n in enumerate(body) if not _is_import_region(n)),
                len(body),
            )
            for node in body[first_non_import:]:
                if isinstance(node, (ast.Import, ast.ImportFrom)):
                    offenders.append(f"{rel}:{node.lineno}")
        self.assertEqual(offenders, [], f"模块级 import 不在顶部: {offenders}")


class TestReleaseLedger(unittest.TestCase):
    def test_07_version_eleven_pins(self):
        anchors = [
            ("pyproject.toml", 'version = "3.17.0"'),
            ("__init__.py", '__version__ = "3.17.0"'),
            ("config_v2.py", 'default="3.17.0"'),
            ("reporting.py", 'pipeline_version: str = "3.17.0"'),
            ("tests/test_fix3_version_unification.py", 'EXPECTED_VERSION = "3.17.0"'),
            ("tests/test_backtest/verify_fix3_manual.py", 'EXPECTED_VERSION = "3.17.0"'),
            ("README.md", "### v3.17.0"),
            ("CHANGELOG.md", "## v3.17.0"),
            ("tests/test_p042b_ci_adapters.py", "3.17.0"),
            ("tests/test_p042a_types_config_cleanup.py", r"3\.17\.0"),
            ("tests/test_p042c_static_gate_tightening.py", r"3\.17\.0"),
        ]
        for rel, needle in anchors:
            self.assertIn(needle, _read(rel), rel)
        self.assertIn(r"3\\.17\\.0", _read("tests/test_p042b_ci_adapters.py"))

    def test_08_adr_062(self):
        text = _read("DECISIONS.md")
        self.assertIn("## ADR-062", text)
        self.assertIn("| ADR-062 |", text)

    def test_09_release_docs(self):
        readme = _read("README.md")
        changelog = _read("CHANGELOG.md")
        self.assertIn("### v3.17.0", readme)
        self.assertIn("## v3.17.0", changelog)
        self.assertLess(changelog.index("## v3.17.0"), changelog.index("## v3.16.0"))


class TestImportSmoke(unittest.TestCase):
    def test_10_import_smoke(self):
        import factor_pipeline
        import factor_pipeline.adapters as adapters
        import factor_pipeline.pipelines_v2 as pv2
        self.assertEqual(len(adapters.__all__), 6)
        self.assertTrue(hasattr(pv2, "FactorProcessingPipelineV2"))
        self.assertTrue(factor_pipeline.__version__.startswith("3."))


if __name__ == "__main__":
    unittest.main(verbosity=2)
```

### I-9 发布/台账文档

| 文件 | 变更 |
|---|---|
| `README.md` | 新增 `### v3.17.0 ruff 宽集扩张：E722/F841/F401/E402 清零 (2026.12, 已实施)` 块：状态行（T042d-1~10、红 7 → 绿 10）、文档链接、版本/缓存（3.17.0 / `v2.4.0-cache`）、核心变更（563 = 18+84+349+112；E402 方案 A；全量 2522） |
| `CHANGELOG.md` | 新增 `## v3.17.0 — ruff 宽集扩张与存量清零（P-042d）(已实施, 2026-12-08)`：概览 / 变更（配置、E722、F841、F401、E402、测试、版本）/ 可见变化（不再吞 `BaseException`；删除死 import/变量） |
| `docs/DEV_PROGRESS.md` | §2 追加 v3.17.0 模块影响注记；§5 版本表新增 v3.17.0 行（IMPLEMENTATION/DESIGN 链接 + ADR-062） |
| `docs/PROGRESS.md` | Step 10 收口时更新 P-042 行（P-042d done） |

### I-10 执行顺序与回退点

**顺序**（TDD 红→绿）：

1. 写 `tests/test_p042d_ruff_wide_rules.py` → 跑「新文件 + 5 个既有守卫」（`test_p042b_ci_adapters.py::test_09_ruff_config`、`::test_16_version_3150_eight_anchors`、`test_p042a_types_config_cleanup.py::test_11_version_3142_eight_anchors`、`test_p042c_static_gate_tightening.py::test_02_ruff_blocking_rules`、`::test_09_version_anchors`）→ 预期 **12 red / 3 green**（新增 7 红 + 既有 5 红；T042d-4/5/10 绿）。只跑新文件时为 **7 red / 3 green**（10 用例）。
2. I-1 配置 → T042d-1/2 转绿；`test_p042b-09` / `test_p042c-02` 仍红（待 I-6）。
3. I-2/I-3 阶段 A → winsor / neutralizer 定向测试；`ruff --select E722,F841` = 0。
4. I-4 阶段 B → `ruff --select F401` = 0；导入烟测。
5. I-5 阶段 C → `ruff --select E402` = 0；全仓 `ruff check .` = 0。
6. I-6 版本/守卫 → 5 个既有守卫转绿；T042d-7 转绿。
7. I-7/I-9 ADR + 发布文档 → T042d-8/9 转绿。
8. 定向：T042d 10 + test_p042b 17 + test_p042a 11 + test_p042c 12；全量 `python -m pytest` 目标 2522/36/0。

**回退点**：

| 阶段 | 回退 |
|---|---|
| A | `git revert` 阶段 A 提交（E722/F841 文件），恢复 select 至 8 规则 |
| B | `git revert` 阶段 B 提交；恢复 `adapters/__init__.py` 原导入 |
| C | 删除 2 条 `per-file-ignores`；`git revert` tests noqa 与核心重排 |
| 版本/ADR | 11 pin 回 3.16.0；ADR-062 标撤回；README/CHANGELOG 回退 |

## 3. 接口与回退

### 3.1 接口签名

| 接口 | 变更 | 兼容性 |
|---|---|---|
| ruff `select` | 6 → 10 | 门禁面扩大；CI 命令不变 |
| `per-file-ignores` | 新增 2 条（E402） | 仅 scripts/notebooks；tests 不豁免 |
| `adapters.__all__` | 不变（6 名） | T042d-4 |
| `adapters` 私有名 | 改 `as` 别名后仍可 `adapters.<name>` 访问 | 13 名可导入 |
| E722 异常面 | 18 处不再吞 `BaseException` | 行为修复，CHANGELOG 披露 |
| 公开函数签名 | 无变更 | `git diff` + 全量回归 |
| 版本 | 3.16.0 → 3.17.0 | 11 pin |

### 3.2 回退点

见 I-10。无数据迁移、无缓存键变更（沿用 `v2.4.0-cache`）。

## 4. 红→绿计划

| 状态 | 用例 | 依据 |
|---|---|---|
| 红（7 新增） | T042d-1/2/3/6/7/8/9 | select 仍 6、无 per-file-ignores、18 裸 except、核心 9 乱序、版本 3.16.0、无 ADR-062、无 v3.17.0 块 |
| 绿（3 守护） | T042d-4/5/10 | adapters 契约、numba/optuna 探测、导入烟测现状可运行 |
| 红（5 既有） | test_p042b-09 / test_p042b-16 / test_p042a-11 / test_p042c-02 / test_p042c-09 | select 扩 10 + 版本 bump |

**首跑预算**：**12 red / 3 green**（新增 7 红 + 既有 5 红；3 守护绿）。全量目标 **2522 = 2512 + 10**。

## 5. 验证矩阵

| # | 验证 | 命令/方法 | 通过条件 |
|---|---|---|---|
| V-1 | ruff 10 规则 | 仓根 `ruff check .`（工具 venv） | exit 0，`All checks passed` |
| V-2 | 四条规则清零 | `ruff check . --select E722,F841,F401,E402` | 0 条 |
| V-3 | E402 豁免面 | 读 `per-file-ignores` + `ruff check . --select E402` | 0 条（豁免外无残留） |
| V-4 | 定向测试 | winsor / neutralizer / test_p1_fixes / test_task6 | 全绿 |
| V-5 | 新增测试 | `python -m pytest tests/test_p042d_ruff_wide_rules.py -v` | 10 passed |
| V-6 | 既有守卫 | test_p042b / test_p042a / test_p042c | 全绿 |
| V-7 | 全量回归 | `python -m pytest` | 2522 passed / 36 skipped / 0 failed |
| V-8 | mypy | 父目录 `--config-file factor_pipeline/pyproject.toml` | `Success: 167 files` |
| V-9 | 版本 | T042d-7 | 11/11 = 3.17.0 |
| V-10 | ADR/发布 | T042d-8/9 | 命中 |
| V-11 | 导入烟测 | `python -c "import factor_pipeline, factor_pipeline.adapters, factor_pipeline.pipelines_v2"` | exit 0 |
| V-12 | 依赖/CI | `git diff -- requirements.in requirements.lock .github/workflows/ci.yml tox.ini` | 空 |

## 6. 不变式映射

| INV | 实施落点 | 验证 |
|---|---|---|
| INV-1 数值路径零变更 | I-2 只改异常类型；I-3 删除/裸表达式；I-4 仅 import；I-5 仅顺序/注释 | V-4/V-7 |
| INV-2 公开接口不变 | I-4 B-1 `as` 别名；`__all__` 6 名 | T042d-4 |
| INV-3 零新增依赖 | 不改 requirements/lock | V-12 |
| INV-4 CI/tox 命令不变 | 仅 select 内容变化 | V-12 |
| INV-5 select 10 + ignores 2 | I-1 | T042d-1/2 |
| INV-6 全仓 ruff 绿 | I-1~I-5 | V-1/V-2 |
| INV-7 E722 仅 `except Exception` | I-2 | T042d-3 + V-4 |
| INV-8 版本 11 pin | I-6 | T042d-7 |
| INV-9 ADR-062 无冲突 | I-7 | T042d-8 |
| INV-10 测试入口 `python -m pytest` | 全部命令 | V-5/V-7 |

## 7. Step 5 自查

| 项 | 结论 |
|---|---|
| 563 条全部有落点 | E722 18 / F841 84 / F401 349（7+6+8+328）/ E402 112（48+11+44+9） |
| 决策与 DESIGN 一致 | D1~D7 全覆盖；D3 的 try 子类按 Step 5 回源订正为 6 保留 + 8 删除（计数不变） |
| 测试可实现 | T042d 全部 AST/文本/导入级，无 ruff 子进程依赖 |
| 红绿预算自洽 | 12 red / 3 green；2522 = 2512 + 10 |
| 守卫同步完整 | 5 个既有（3 版本 + 2 select）+ 11 pin |
| 回退点覆盖 | A/B/C + 版本四段 |
| 无越界改动 | 不改 mypy / CI / lock / format / 其他规则 |

## 8. Step 6 独立复核（2026-12-08）

**方式**：独立只读子代理（general-purpose，未参与撰写）执行 A-E 核验：563 条计数与 evidence 逐条比对、I-8 代码内存 `compile`、T042d-1~10 当前红绿探针、5 个既有守卫处数、11 pin 行号、核心重排 AST 模拟、可选探测真伪、toml 解析与幻觉扫描。复核者未改写任何仓库文件。

**首轮判定**：不可 verified（**1×P1** / 0×P2 / 4×P3）。主代理逐条回源核验后全部采信并订正。

| 编号 | 等级 | 发现（证据） | 处置 |
|---|---|---|---|
| R-1 | **P1** | T042d-6 把顶层 `Try` 节点视作首个非 import，而 `pipelines_v2.py` 的 L32-37 是 `try/except ImportError` 导入块、L38/47/49 的 import 在其后；仅上移 L62 后 AST 仍报 38/47/49（实测 offender=4），但 ruff 0.17.6 只报 L62——测试口径与 ruff 不一致，T042d-6 无法转绿 | I-8 增 `_is_import_region()`：将“仅含 import/赋值的顶层 try/except”视为 import 区（对齐 ruff E402 语义）；I-5 补口径说明。用新口径探针实测当前 6 文件 offender 恰为核心 9 条（`__init__:34/35/42`、`optimizer:35/38`、`performance:19`、`pipelines_v2:62`、`health_bridge:31`、`transformers:18`），改完后为 0 |
| R-2 | P3 | `test_factor_significance.py:149 factor_dict` 为 L149-151 多行 dict，未标注“全删” | DEL 条目补“（149-151 全删）” |
| R-3 | P3 | `__init__.py` 若把 logger 移到“全部 import 之后”（即越过 L45 try），try 的 except 分支 L56 使用 logger 会 NameError | I-5 明确为“移到 L42 与 L45 try 之间” |
| R-4 | P3 | I-10 step 1 说“定向跑新文件预期 12 red”，单跑新文件实为 7 red / 3 green | 改为「新文件 + 5 个既有守卫」合并口径，并注明单跑读数 |
| R-5 | P3 | `panels.py:773` 只改本行，766/769 仍绑定 `lo`/`hi`，可能级联 F841 | UNPACK 动作扩为 766/769/773 三行统一只绑定 `rho`（`rho, _, _ = estimate_rho(...)`），行为不变 |

**复核读数（吻合项）**：E722 18 / F841 84（48+30+3+1+2）/ F401 7+6+8+328 / E402 48+11+44+9；I-8 `compile` OK；红绿探针 1/2/3/6/7/8/9 红、4/5/10 绿；5 个守卫处数 9/8/11 与 2 个 select 各 1 处；11 pin 行号全对；toml 解析后 `per-file-ignores` 精确匹配；`FactorProcessingPipelineV2` 真实存在；8 条删除确为死导入、6 条保留确为探测。

**判定 PASS_WITH_FIXES（1×P1 / 0×P2 / 4×P3，就地修复）→ IMPLEMENTATION v1.1 verified，可进 Step 7。**

## 9. Step 9 TDD 实施记录（2026-12-08）

**红态**：
- 仅落测试文件（未改配置）时：`out/p042d_step9_red.log` = **7 failed / 8 passed**（新增 7 红 + 3 守护绿 + 5 个既有守卫暂绿）。
- 配置落地后（select 10 + ignores 2）：5 个既有守卫转红，合并口径 **12 red / 3 green**，与 DESIGN §4 预算一致。

**实施落点**：

| 面 | 落点 | 结果 |
|---|---|---|
| D7 门禁 | `pyproject.toml`：`select` 10 规则 + 2 条 `per-file-ignores` | T042d-1/2 绿；全仓 `All checks passed!` |
| D1 E722 | 18 处 `except:` → `except Exception:`（winsor 17 / neutralizer 1），降级逻辑保留 | `ruff --select E722` = 0；winsor/neutralizer 定向全绿 |
| D2 F841 | 84 条按动作表清理（DEL 47 / 裸表达式 31 / `as e` 3 / `as f` 1 / 解包 2），另级联 7 条 | `ruff --select F841` = 0 |
| D3 F401 | init 7 条 `as` 别名；探测 6 条 `# noqa`；try 死导入 8 条删除；普通 **328 条自动修** | `ruff --select F401` = 0；导入烟测通过 |
| D4 E402 | scripts/notebooks 豁免；tests **43 条** `--add-noqa`；核心 **8 条 / 5 文件**重排 | `ruff --select E402` = 0；T042d-6 绿 |
| D5 版本/ADR | 11 pin = 3.17.0；ADR-062 + 占用表；README/CHANGELOG/DEV_PROGRESS | T042d-7/8/9 绿 |
| 测试 | 新增 `tests/test_p042d_ruff_wide_rules.py`（T042d-1~10） | 10 passed |

**Step 9 中修正**：

| 编号 | 等级 | 内容 | 处置 |
|---|---|---|---|
| S9-1 | P3 | `modules/__init__.py` 含 UTF-8 BOM，`ast.parse(text)` 报 U+FEFF 语法错误 | T042d-3 改 `read_text(encoding="utf-8-sig")`（同步 IMPL I-8） |
| S9-2 | P2 | F401 自动修删除 2 条同时命中 E402 的未使用 import（核心 `transformers.py` 的 enhanced 导入 + tests 1 条），E402 由 112 → 110 | 核心重排 9→8、tests noqa 44→43；DESIGN §12 S9-1 与 CHECKLIST F-12/F-13 同步 |
| S9-3 | P3 | `test_tail_regime_score.py:37` 的 `fp` 为 17 行多行构造，整块删除匹配面大 | 执行时改为 `EXPR`（去赋值保留构造），行为不变；DEL 48→47、EXPR 30→31 |
| S9-4 | P2 | `test_ablation_runner.py` 的 `replace_all` 误改 2 处“会被后续断言使用”的赋值，触发 F821 | 恢复 `results = runner.run_l1(...)`（785）与 `comparisons = runner.compare_all(...)`（1556）；复验 F821 = 0 |
| S9-5 | P3 | F841 级联 7 条：`demo.py:100`、`optimizer.py:586/587/620/637`、`test_core_algorithms.py:563`、`test_multiple_testing.py:874` | 逐条删除/确认无副作用；`ruff --select F841` = 0 |

**定向验证**：T042d + 5 守卫 + Fix3 = **24 passed**；受影响批次（tests/unit + 7 个受影响文件 + 正交化 + 显著性 + 可交易性 + integration）= **747 passed / 23 skipped**；mypy **167 files Success**；导入烟测 `import factor_pipeline / adapters / pipelines_v2` 通过。

**全量**：`out/p042d_step9_full.log` = **2522 passed / 36 skipped / 0 failed**（1141.60 s，0:19:01），与预算 2512 + 10 一致。
