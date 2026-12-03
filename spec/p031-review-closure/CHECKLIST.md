# P-031 Claude 评审遗留收口（CHECKLIST，T2）

---
id: p031-review-closure-CHECKLIST
type: checklist
version: 1.1
status: accepted
date: 2026-12-01
depends: [p031-review-closure-DESIGN]
upstream: null
---

> **总体状态：accepted（v1.1，2026-12-01；全量回归 0 failed）**

## §1 功能

| # | 项 | 状态 | 证据 |
|---|---|---|---|
| F-1 | AET `estimable` 契约 + 嵌套校验 | ✅ | `aet_checker.py` L24-L161；P31-3/4 |
| F-2 | `aet_nested_controls` 从 pipeline → orchestrator → AET 透传 | ✅ | `pipelines_v2.py` L1814+ / `diagnostic_orchestrator.py` L92+；P31-2 |
| F-3 | 不可估计方法退出融合并重归一化 + 披露键 | ✅ | `threat_assessor.py` L88-L118；P31-1/1b |
| F-4 | OOS 未见日期现算 dummies（含可选市值） | ✅ | `adapters.py` `_build_dummies_for_date`；P31-5 |
| F-5 | 三处文档漂移修正 | ✅ | factor_health L736-L743/L1110-L1112；pipelines_v2 L695-L696；state_conditioned L10-L17 |

## §2 不变式

| # | 项 | 状态 | 证据 |
|---|---|---|---|
| I-1 | 显式嵌套下 AET 数值不变 | ✅ | P31-2（SR/τ 正常估计） |
| I-2 | `effective_weights` 和=1、只含参与方法 | ✅ | P31-1/1b/2 |
| I-3 | 默认 τ 不再含伪造 0.5（0.214 → Oster-only） | ✅ | P31-1 |
| I-4 | OOS 与纳入 fit 逐位一致 | ✅ | P31-5（`assert_frame_equal` atol 1e-12） |
| I-5 | 已缓存日期零变更 | ✅ | P31-6 |
| I-6 | 零新增依赖 + 版本 patch | ✅ | 3.11.3 六锚点 |

## §3 测试与回归

| # | 项 | 状态 | 证据 |
|---|---|---|---|
| T-1 | P31-1~P31-6 新增用例 | ✅ 12 passed | `tests/test_p031_review_closure.py` |
| T-2 | 内生性模块回归 | ✅ 104 passed | `test_endogeneity_check` + `test_endogeneity_regularizer` + `test_endogeneity_estimators` + P-031 |
| T-3 | 适配器/管线定向回归 | ✅ 81 passed | `test_pipelines_v2` + `integration/test_pipeline_truncation_invariance` + `unit/test_td3_neutralizer_semantics` + `test_adapters` + `unit/test_step8_ar_posterior_check` + `test_p1_fixes` |
| T-4 | 全量回归 | ✅ **2286 passed / 36 skipped / 0 failed**（1075.13 s，2026-12-01） | `out/p031_full_regression_rerun.log`；首跑 2 failed 为测试环境漂移 + 级联污染（见 §4），已修 `test_health_bridge.py::test_12`，两文件 **27 passed / 1 skipped** |
| T-5 | 版本 3.11.2 → 3.11.3 + CHANGELOG | ✅ | 6 锚点；版本测试 21 passed（含 P-031） |

## §4 结论

**accepted（v1.1，2026-12-01）**：P-031 全部功能 / 不变式 / 测试项通过；全量回归 **2286 passed / 36 skipped / 0 failed**（1075.13 s）。

首跑的 2 个失败经隔离定位为**测试环境漂移 + 级联污染**，非 P-031 行为回归：

1. `test_health_bridge.py::test_12_no_external_module_mutation` 硬编码加载外部 `F:/Coding/Factor_Fingerprint/core/health.py` 并断言 `volume_data` 存在；外部项目 v1.1.0（commit `5d1e715`，2026-12-01）已主动移除该参数（「被接受、被透传、被文档描述，但从未参与任何计算」）。
2. 该测试的 `sys.modules['core']` 清理在断言之后且无 `try/finally`；断言失败时临时 `core` 包残留（`__path__ = F:\Coding\Factor_Fingerprint\core`），级联导致后续 `test_fix7_import_order.py::test_core_not_pointing_to_fingerprint_after_load` 失败。

处置：将 test_12 改为校验**内部化生产模块** `factor_pipeline.modules.factor_fingerprint.core.health` 的 `evaluate_health` 签名与函数对象在适配器使用前后不变，移除外部路径与 `sys.modules` hack；两文件 **27 passed / 1 skipped**，全量复跑 **0 failed**。

遗留（不在 P-031 范围）：内部化副本仍保留未被使用的 `volume_data` 参数；若要与外部 v1.1.0 对齐，应另立清理批次。
