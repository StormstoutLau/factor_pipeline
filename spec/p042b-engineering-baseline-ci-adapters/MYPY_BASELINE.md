# MYPY 基线台账（P-042b）

---

id: p042b-engineering-baseline-ci-adapters-MYPY_BASELINE
type: ledger
version: 1.0
status: final
date: 2026-12-07
depends: [p042b-engineering-baseline-ci-adapters-DESIGN, p042b-engineering-baseline-ci-adapters-IMPLEMENTATION]
upstream: null
---

> **用途**: 记录 `[[tool.mypy.overrides]]` 白名单的冻结基线，作为逐条移除的触发依据（DESIGN §4.4）。
> **冻结环境**: mypy 2.4.1 / Python 3.13.5 运行；冻结时目标 `python_version = "3.9"`（P-042c 起为 `3.10`）。
> **冻结命令**（父目录执行，与 CI lint job 同构）:
>
> ```powershell
> cd F:\Coding
> factor_pipeline\out\p042b_toolvenv\Scripts\python.exe -m mypy `
>   --config-file factor_pipeline/pyproject.toml `
>   factor_pipeline/modules factor_pipeline/backtest
> ```
>
> 冻结时输出：`Success: no issues found in 167 source files`（exit 0）。

## 1. 白名单台账

| TD-ID | module 模式 | 基线错误数 | 冻结日期 | 移除触发 | 责任人 |
|---|---|---|---|---|---|
| TD-TYPE-01 | `factor_pipeline.modules.factor_imputer.*` | 135 | 2026-12-07 | 错误清零 / P-042c 重测 | 项目维护者 |
| TD-TYPE-02 | `factor_pipeline.modules.factor_adaptive_winsor.*` | 51 | 2026-12-07 | 错误清零 / P-042c 重测 | 项目维护者 |
| TD-TYPE-03 | `factor_pipeline.backtest.*` | 77 | 2026-12-07 | 错误清零 / P-042c 重测 | 项目维护者 |
| TD-TYPE-04 | `factor_pipeline.modules.factor_neutralizer.*` + `factor_pipeline.modules.factor_orthogonalizer.*` | 38（19 + 19） | 2026-12-07 | **已移除（P-042c，2026-12-07）**：38 条清零 | 项目维护者 |
| TD-TYPE-05 | `factor_pipeline.modules.factor_fingerprint.*` + `factor_pipeline.modules.factor_decoupler.*` | 28（18 + 10） | 2026-12-07 | 错误清零 / P-042c 重测 | 项目维护者 |
| TD-TYPE-06 | `factor_pipeline.modules.endogeneity_check.*` + `factor_pipeline.modules.factor_health.*` + `factor_pipeline.modules.statistical_classifier.*` | 9（5 + 3 + 1） | 2026-12-07 | **已移除（P-042c，2026-12-07）**：9 条清零 | 项目维护者 |
| **合计（冻结时）** | 6 条 override / 9 个 module 模式 | **338** | — | — | — |
| **现行（P-042c 后）** | 4 条 override / 7 个 module 模式 | **291** | — | TD-TYPE-04/06 已移除 | — |

## 2. 约束核验

| 约束（DESIGN §4.4） | 实测 | 结论 |
|---|---|---|
| 条目 ≤ 6 | 6 条 override | 满足 |
| 被忽略错误总数 ≤ 400 | 338 | 满足 |
| 每条有 TD-ID 与移除触发 | 6/6 | 满足 |
| 白名单模式无重叠、无遗漏 | 9 个模式覆盖 `modules/` + `backtest/` 下全部 34 个报错文件 | 满足 |

## 3. 基线分布（冻结时点，共 152 条未白名单外错误）

| 子树 | 文件数 | 错误数 |
|---|---|---|
| `backtest/` | 15 | 77（governance 18 / multiple_testing_ledger 16 / markov_regime_identifier 6 / fingerprint_performance_logger 6 / state_conditioned_performance 6 / ablation_runner 5 / data_contract 4 / three_channel_decomposition 4 / tradability 3 / engine 3 / cache_manager 2 / tradability_loader 1 / threshold_drift_monitor 1 / specification_logger/spec_log 1 / alignment 1） |
| `modules/factor_neutralizer/` | 3 | 19（FactorNeutralizer 9 / logger_config 5 / config_manager 5） |
| `modules/factor_orthogonalizer/` | 5 | 19（ridge 8 / symmetric 5 / pca 3 / rolling 2 / gram_schmidt 1） |
| `modules/factor_fingerprint/` | 4 | 18（health 7 / semantic 6 / monitor 4 / semantic_fusion 1） |
| `modules/factor_decoupler/` | 4 | 10（dual_neutralizer 5 / hidden_effect 2 / unified_decoupler 2 / ar_model 1） |
| `modules/endogeneity_check/` | 1 | 5 |
| `modules/factor_health/` | 1 | 3 |
| `modules/statistical_classifier/` | 1 | 1 |
| **合计** | **34** | **152** |

> 另有 TD-TYPE-01/02 覆盖的 `factor_imputer` 135 与 `factor_adaptive_winsor` 51 条（P-042b RESEARCH §5 已取证），合计被忽略 338 条。

## 4. 已知限制

- **mypy 2.4.1 不再支持 `python_version = "3.9"`**：运行输出 `python_version: Python 3.9 is not supported (must be 3.10 or higher)`，实际按 3.10 语义检查；exit code 仍为 0。保持 `3.9` 是为与 `requires-python = ">=3.9"` 声明一致的最小目标版本；3.9 下限与 CI 矩阵的一致性重审已登记为 P-042c 候选（CHECKLIST §11 F-3）。
- **ruff 基线**：阻塞集 `E9,F63,F7,F82` 冻结前全仓 10 条（全 F821），本批修复后为 0；宽集（`E4,E7,E9,F` 926 条）不在本批范围（P-042c）。
- **F-3 已关闭（P-042c，2026-12-07）**：`requires-python` / classifier / ruff `target-version` / mypy `python_version` 四处统一为 3.10；TD-TYPE-04/06 已移除，白名单 6 → 4 条，被忽略错误 338 → 291 条。

## 5. 解除流程

1. 对目标子树跑冻结命令，记录当前错误数；
2. 若已清零：删除对应 `[[tool.mypy.overrides]]` 块与 `# TD-TYPE-xx` 注释，重跑至 exit 0；
3. 若仍有错误：更新本台账「基线错误数」与冻结日期，不新增无 TD 编号的白名单；
4. 任一条目新增导致总数 > 400 或条目 > 6 时，须先立项，不得直接扩充。
