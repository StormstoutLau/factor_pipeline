# 静默降级与过时 manual 台账（P-042a）

> **统计时点**: 2026-12-06 树（P-047 收口后，版本 3.14.1）
> **范围**: `pipelines_v2.py` 全部 `except` 降级点 + `verify_*` 手工脚本
> **机器锚**: `grep -c '^\s*except Exception' pipelines_v2.py` == **11**
> **处置口径**: 本批**不改代码**，仅登记；后续批次按「处置」列执行
> **四选一枚举**: 保留+注释 / 收窄异常 / 删除死分支 / 转 P-042b

## 1. 降级点台账（15 处：11 纯 Exception + 4 非 Exception）

| 序号 | 位置（函数@行） | 异常 | 继续行为 | 下游影响 | 处置 | 证据 |
|---|---|---|---|---|---|---|
| G-01 | `<module>` @ L36 | `ImportError` | `_HAS_MULTIPLE_TESTING = False` | 多重检验跳过（可选依赖） | 保留+注释 | `pipelines_v2.py:36` |
| G-02 | `__init__` @ L1140 | `ImportError` | warning「CUSUM 监测器启用失败」 | 漂移监测缺失（可选依赖） | 保留+注释 | `pipelines_v2.py:1140` |
| G-03 | `_pipeline_version` @ L1168 | `Exception` | `return "unknown"` | 仅事件/日志展示，不参与数值 | 保留+注释 | `pipelines_v2.py:1168` |
| G-04 | `_env_fingerprint` @ L1189 | `AttributeError` | `blas = "unknown"` | 环境指纹字段缺失，仅元数据 | 保留+注释 | `pipelines_v2.py:1189` |
| G-05 | `fit` @ L1234 | `Exception` | 转 `RuntimeError` 重抛 | **非静默**：失败向上传播 | 保留+注释 | `pipelines_v2.py:1234` |
| G-06 | `transform` @ L1378 | `(ValueError, TypeError, RuntimeError)` | warning + `continue` | 单因子失败不阻断批次 | 保留+注释 | `pipelines_v2.py:1378` |
| G-07 | `_classify_diagnostics` @ L1549 | `Exception` | warning + 跳过该因子 evidence | 诊断证据可缺省 | 保留+注释 | `pipelines_v2.py:1549` |
| G-08 | `_fmt_ts` @ L1576 | `Exception` | `return None` | 时间戳格式化降级为空 | 收窄异常 | `pipelines_v2.py:1576` |
| G-09 | `_log_spec` @ L1595 | `Exception` | `_CACHE_VERSION = 'unknown'` | 规格日志缓存版本未知 | 保留+注释 | `pipelines_v2.py:1595` |
| G-10 | `_log_spec` @ L1621 | `Exception` | warning「规格日志写入失败」+ `return None` | 规格日志缺省，不阻断主流程 | 保留+注释 | `pipelines_v2.py:1621` |
| G-11 | `_attach_stage_meta` @ L1952 | `Exception` | `report['s2'] = None` | S2 诊断区块缺省 | 保留+注释 | `pipelines_v2.py:1952` |
| G-12 | `_attach_stage_meta` @ L1974 | `Exception` | `report['s3'] = None` | S3 诊断区块缺省 | 保留+注释 | `pipelines_v2.py:1974` |
| G-13 | `_attach_stage_meta` @ L1991 | `Exception` | `report['s4'] = None` | S4 诊断区块缺省 | 保留+注释 | `pipelines_v2.py:1991` |
| G-14 | `check_granger_causality` @ L2044 | `Exception` | 默认 report（`integration_order=0` 等） | 格兰杰检验降级默认读数 | 保留+注释 | `pipelines_v2.py:2044` |
| G-15 | `log_fingerprint_performance` @ L2134 | `Exception` | warning | 性能日志缺失，不阻断主流程 | 保留+注释 | `pipelines_v2.py:2134` |

**计数口径**：G-03/05/07/08/09/10/11/12/13/14/15 为纯 `except Exception`（11 处）；G-01/02 为 `ImportError`，G-04 为 `AttributeError`，G-06 为元组（4 处非 Exception）。

**历史归因**：S2/S3/S4 三处诊断自 v3.1.0（9ae1047）已存在；L1621 规格日志块源自 v3.4.0（1b5a144）；均非本批新增（RESEARCH F-9 / Step 2 复核）。

## 2. manual/verify 清理子表（22 个不被收集的脚本）

| # | 文件 | 名称模式 | 被收集 | 状态 | 处置 |
|---|---|---|---|---|---|
| 1 | `tests/test_backtest/verify_fix5_manual.py` | `verify_*` | 否 | 引用已删常量（`_FACTOR_TRADING_PATH` / `_FINGERPRINT_PATH`） | **删除（P-042a I-8）** |
| 2 | `tests/test_backtest/verify_fix1_manual.py` | `verify_*` | 否 | 历史手工脚本 | 保留登记 |
| 3 | `tests/test_backtest/verify_fix2_manual.py` | `verify_*` | 否 | 历史手工脚本 | 保留登记 |
| 4 | `tests/test_backtest/verify_fix3_manual.py` | `verify_*` | 否 | 版本一致性手工校验（3.14.2 同步） | 保留登记 |
| 5 | `tests/test_backtest/verify_fix4_manual.py` | `verify_*` | 否 | 历史手工脚本 | 保留登记 |
| 6 | `tests/test_backtest/verify_p0_1_manual.py` | `verify_*` | 否 | 历史手工脚本 | 保留登记 |
| 7 | `tests/test_backtest/verify_p0_2_manual.py` | `verify_*` | 否 | 历史手工脚本 | 保留登记 |
| 8 | `tests/test_backtest/verify_p1_manual.py` | `verify_*` | 否 | 历史手工脚本 | 保留登记 |
| 9 | `tests/test_backtest/verify_p2_1_manual.py` | `verify_*` | 否 | 历史手工脚本 | 保留登记 |
| 10 | `tests/test_backtest/verify_p2_2_manual.py` | `verify_*` | 否 | 历史手工脚本 | 保留登记 |
| 11 | `tests/test_backtest/verify_v3_0_0_t4_manual.py` | `verify_*` | 否 | 历史手工脚本 | 保留登记 |
| 12 | `tests/test_backtest/verify_cached_data_loader.py` | `verify_*` | 否 | 历史手工脚本 | 保留登记 |
| 13 | `tests/test_backtest/verify_factor_cache.py` | `verify_*` | 否 | 历史手工脚本 | 保留登记 |
| 14 | `tests/test_factor_fingerprint/verify_v3_0_0_t1_manual.py` | `verify_*` | 否 | 历史手工脚本 | 保留登记 |
| 15 | `tests/manual/verify_v2_5_0_manual.py` | `verify_*` | 否 | 历史手工脚本 | 保留登记 |
| 16 | `tests/manual/verify_v2_6_0_manual.py` | `verify_*` | 否 | 历史手工脚本 | 保留登记 |
| 17 | `tests/manual/verify_v2_6_0_e5_manual.py` | `verify_*` | 否 | 历史手工脚本 | 保留登记 |
| 18 | `tests/manual/verify_v2_6_0_e6_manual.py` | `verify_*` | 否 | 历史手工脚本 | 保留登记 |
| 19 | `tests/manual/verify_v2_6_0_e7_manual.py` | `verify_*` | 否 | 历史手工脚本 | 保留登记 |
| 20 | `tests/manual/verify_v2_6_0_e8_manual.py` | `verify_*` | 否 | 历史手工脚本 | 保留登记 |
| 21 | `tests/verify_integration_real_data.py` | `verify_*` | 否 | 真实数据集成脚本 | 保留登记 |
| 22 | `tests/verify_objective_function.py` | `verify_*` | 否 | 目标函数手工脚本 | 保留登记 |

**收集基线**：`tests/manual` 目录内 `test_*.py` 被收集 **104** 项（P-042a 前后一致，T042a-9 守护）；上表 22 个 `verify_*` 均不匹配 `test_*.py`，不产生收集项。

## 3. 后续批次建议

- **收窄异常**：G-08（`_fmt_ts`）可收窄为 `(ValueError, TypeError, OverflowError)`；执行前需逐行回读调用面。
- **保留+注释**：其余 14 处维持现状，按本表在源码处补「降级影响」注释（独立批次，避免与 P-042a 零逻辑变更冲突）。
- **P-042b 关联**：`adapters.py` 拆分（④）与 ruff/mypy（①）立项时复核本表是否新增降级点。
