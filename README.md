[English](README.en.md) | [中文](README.md)

![Factor Pipeline](docs/badges/factor_pipeline_cli.svg)

# Factor Processing Pipeline

## 统一因子处理流水线

**Factor Processing Pipeline** 是一个面向量化投资领域的统一因子处理编排系统。系统从 v1.0 的"固定流程"演进至 v3.9.3 的"**alpha 衰减模型选择 (非参累计乘子 m(h) + 单参数累计比 φ + 形成期 block bootstrap) + 校准读数口径一致性修复 (σ 日频 + c 识别门槛 + rho 日频) + 真实分钟面板编排接线 (λ 面板 + 覆盖度门禁) + 模拟数据验证骨架 (6 场景合成面板 + 12 条常驻不变量 + 步骤级 JSONL 追溯 + 交易现实性独立函数) + 执行/容量证据层 (多日执行 + α 衰减 + regime 容量压力) + 统计证据链 (样本外协议 + DSR/PBO + 规格曲线联合推断 + 效应量/G2) + 治理底座 (GR-1~GR-4 + 研究入口契约) + 多断点支持 + 多断点标签路径 + NaN 间隙守卫 + 自相关稳健断点 + 因子路由统一化治理**"（ADR-055~058：CPCV/holdout 全局锁 / DSR 与 PBO 口径 / 规格曲线 v2 联合推断 / 效应量 CI 与 G2 门禁；ADR-050~054：治理记录契约 / 数据契约与 A 股口径枚举 / golden master 基线 / 多重检验台账 / 研究入口契约门禁；ADR-046：Bai-Perron 全局最小 SSR + Stata 对拍；ADR-047：opt-in 多断点标签路径 + 形式检验/材料性两级门控；ADR-048：NaN 间隙守卫 — 边界跨缺失时 ES 降级 suspect；ADR-049：sup-F AR(1) sieve bootstrap — 自相关下 size 从 50% 回到 5%；ADR-042–045：统一横截面秩管道、非生产解耦器弃用、断点监控节拍器、Dynamic 组件可分离），此前已完成 v3.0.0 的**指纹维度扩展与迁移检测增强** (ADR-024 指纹 21 维 + ADR-002a KS BH-FDR) 与 v3.3.1–v3.3.7 的**全链路因果性修复链**。核心能力涵盖**统一横截面秩处理管道 (默认)**、**因子指纹只读诊断层 (21 维)**、**Layer 3 溢价健康诊断 (单/多断点 + 连续性守卫 + 自相关稳健临界值)**、**`dynamic_ab` 整臂 A/B 实验管道**、**结构突变监控 (opt-in 只告警)**、**可选 GARCH 白化**、**回测引擎集成**、**L2 磁盘缓存层**、**多因子横截面正交化 (5 种算法)**、**规格日志 (opt-in)**、**治理记录/数据契约/golden 基线/多重检验台账 (v3.6.0)**、**统计证据链 (v3.7.0)** 与**模拟数据验证骨架/步骤级追溯 (v3.9.0)**。

> **GitHub**: https://github.com/StormstoutLau/factor_pipeline

---

## 为什么构建这套管线

这套管线不是"又一个因子库",而是一台**因子测谎仪**。

它源于一个朴素的观察:量化行业充斥着"自信表演"——精美的回测曲线、复杂的模型术语、看似严谨的统计检验,但很少有人回答最根本的问题:**这个因子是真的吗?这个模型在什么条件下会失效?我应该相信它到什么程度?**

大多数因子处理框架默认"因子是有效的,我们来加工它"。这套管线反其道而行:**先诊断,再处理,持续监测**。21 维因子指纹不是装饰,是给每个因子做体检;KS 迁移检测的 BH-FDR 校正不是炫技,是诚实地处理多重比较的假阳性风险;三条差异化管道不是功能堆砌,是承认"静态因子、动态因子、混合因子需要不同的处理逻辑"。

换句话说,这不只是一套代码,而是一种**认识论立场**:不信任因子、不信任模型、不信任自己的判断,然后用统计工具精确测量"在多大程度上可以相信"。

---

## 目录

- [版本更新摘要](#版本更新摘要)
- [架构设计](#架构设计)
- [模块组成](#模块组成)
- [三条差异化管道](#三条差异化管道)
- [处理顺序校验](#处理顺序校验)
- [与开源社区对比](#与开源社区对比)
- [快速开始](#快速开始)
- [配置说明](#配置说明)
- [API 参考](#api-参考)
- [文件结构](#文件结构)

---

## 版本更新摘要

### v3.19.0 exQ1 覆盖层工程化 (2026.12, 已实施)

> **状态**: 已实施，新增 `backtest/overlay.py`（负面剔除覆盖层 `build_exq1_overlay_weights` / `exq1_overlay_universe`，不新增多头选股 API）与 T058-1~12 全绿；默认口径与研究报告 `exQ1_EW_tradable` 逐位对账（权重 max_abs_diff=0、14 项指标 diff=0）；新增对账脚本/严格 JSON/报告；详见 [CHANGELOG](CHANGELOG.md) v3.19.0
> **文档**: [调研](spec/p058-exq1-overlay-engineering/RESEARCH.md) / [设计](spec/p058-exq1-overlay-engineering/DESIGN.md) / [实施](spec/p058-exq1-overlay-engineering/IMPLEMENTATION.md) / [验收](spec/p058-exq1-overlay-engineering/CHECKLIST.md)
> **版本 / 缓存**: 3.19.0 / `v2.4.0-cache`（无缓存键变更）

**核心变更**: 新增组合覆盖层模块 `backtest/overlay.py`，仅提供 exQ1 负面剔除覆盖层权重与有效域解析（支持 `exclude_frac`、`tradable`、`min_mv_rank`/`min_amt_rank` 分位下限，默认下限关闭）；不提供 top-Q/多头选股 API；默认口径逐位复现研究 `exQ1_EW_tradable` 读数；对账脚本 `scripts/p058_exq1_overlay.py` 输出严格 JSON 与 [EXQ1_OVERLAY_ENGINEERING.md](docs/analysis/EXQ1_OVERLAY_ENGINEERING.md) 报告。

### v3.18.3 消融脚本收尾与 L2 市值 NaN 守卫 (2026.12, 已实施)

> **状态**: 已实施，新增 T055-1~12 全绿；修复 `DualNeutralizer` Stage 2 含 NaN 市值回归崩溃、`run_ablation_real.py` 报告生成接线与版本横幅；真实工件重跑，L2 路由消融恢复产出；详见 [CHANGELOG](CHANGELOG.md) v3.18.3
> **文档**: [调研](spec/p055-ablation-script-closure/RESEARCH.md) / [设计](spec/p055-ablation-script-closure/DESIGN.md) / [实施](spec/p055-ablation-script-closure/IMPLEMENTATION.md) / [验收](spec/p055-ablation-script-closure/CHECKLIST.md)
> **版本 / 缓存**: 3.18.3 / `v2.4.0-cache`（无缓存键变更）

**核心变更**: `DualNeutralizer.transform` Stage 2 对含 NaN/Inf 市值面板按有效子集回归、缺失股票保留 Stage 1 残差、不足 2 样本回退行业中性化；`run_ablation_real.py` 以 runner 实例调用 `generate_report` 并纳入 L2 结果，启动横幅读取包版本；真实工件重跑后 `l2_n_comparisons > 0`。

### v3.18.2 消融诊断 ρ_step 多因子口径与落盘 (2026.12, 已实施)

> **状态**: 已实施，新增 T052-1~14 全绿；`ρ_step` 由「仅首因子代表」改为逐因子计算后取等权均值、新增逐因子明细、两个消融脚本落盘 JSON（递归 NaN→null）；生产 `fit/transform` 数值路径与缓存键零变更；详见 [CHANGELOG](CHANGELOG.md) v3.18.2
> **文档**: [调研](spec/p052-rho-step-multifactor/RESEARCH.md) / [设计](spec/p052-rho-step-multifactor/DESIGN.md) / [实施](spec/p052-rho-step-multifactor/IMPLEMENTATION.md) / [验收](spec/p052-rho-step-multifactor/CHECKLIST.md)
> **版本 / 缓存**: 3.18.2 / `v2.4.0-cache`（无缓存键变更）

**核心变更**: `_collect_rho_steps` 逐因子按自身 `(pipe_type, data)` 解析 before/after，每步取各因子有限值的 `mean`（无有限值 → NaN），与 IC/Sharpe 的 `nanmean` 等权口径对齐；新增 `AblationResult.rho_step_by_factor` 逐因子明细（B0 亦按因子填 `1.0`）；`build_rho_step_payload` + `to_json_safe` 使 `run_ablation.py` / `run_ablation_real.py` 落盘 `rho_step_by_config`，`json.dump(..., allow_nan=False)` 守门（NaN/Inf → `null`）。步骤键集合（unified 5 / dynamic 6）与报告列集合不变。

### v3.18.1 消融诊断 ρ_step 数据完整性 (2026.12, 已实施)

> **状态**: 已实施，新增 T051-1~15 全绿；`ρ_step` 键映射按三型管线对齐、轴向改逐日截面、不可测统一 NaN（报告显示 `N/A`）、正交化改反事实重跑；生产 `fit/transform` 与缓存键零变更；详见 [CHANGELOG](CHANGELOG.md) v3.18.1
> **文档**: [调研](spec/p051-rho-step-integrity/RESEARCH.md) / [设计](spec/p051-rho-step-integrity/DESIGN.md) / [实施](spec/p051-rho-step-integrity/IMPLEMENTATION.md)
> **版本 / 缓存**: 3.18.1 / `v2.4.0-cache`（无缓存键变更）

**核心变更**: `RHO_INTERMEDIATE_KEYS` 三型映射（static/dynamic/mixed）；`compute_rho_step` 逐日截面 Spearman；缺键/异常/未知 `pipe_type` → NaN（不再伪 1.0）；`post_transform_hooks` 非空时反事实重跑取正交化前值。读数变化仅限消融诊断：`neutralizer` 由 1.0 → 实测约 0.92，`imputer/winsorizer/scaler` 的 1.0 为真实读数（截面单调算子）。

### v3.18.0 因子处理管线流式通道 (2026.12, 已实施)

> **状态**: 已实施，新增 T018-1~13 全绿（含五步逐位、`W≥2` 窗口逐位、三类缺失面板、不支持即失败）；新增 `streaming.py`（opt-in 逐期通道）+ `scripts/verify_pipeline_streaming.py`（内存/等价性证据）；`pipelines_v2.py` 两处 `keep_intermediate` 默认参数（缺省行为逐位不变）；详见 [CHANGELOG](CHANGELOG.md) v3.18.0
> **文档**: [调研](spec/p018-factor-pipeline-streaming/RESEARCH.md) / [设计](spec/p018-factor-pipeline-streaming/DESIGN.md) / [实施](spec/p018-factor-pipeline-streaming/IMPLEMENTATION.md) / [验收](spec/p018-factor-pipeline-streaming/CHECKLIST.md)
> **版本 / 缓存**: 3.18.0 / `v2.4.0-cache`（无缓存键变更）

**核心变更**: 新增 opt-in 流式通道（`iter_periods` / `FfillCarry` / `transform_static_streaming` / `transform_pipeline_streaming`），transform 侧副本常驻 10 份 → 0 份；仅支持 static 五步，GARCH / 正交化 / dynamic / `robust|min_max|quantile` 显式拒绝；流式通道不写 `_intermediate_data`（诊断仍走批量入口）；默认路径未改动（G4：三跑一致 `597979DC…`、HEAD A/B 零影响；历史锚点 `82728CE1…` 为旧工件）。**收益读数**：正式口径 tracemalloc 1412.17 → 963.60 MB（−31.8%），未达 INV-9 的 ≤60% 门禁（fit 侧 987.4 MB 为下界），经批准保留 opt-in 并登记偏离，不宣称收益达标（见 [CHECKLIST](spec/p018-factor-pipeline-streaming/CHECKLIST.md) §5.3）。

### v3.17.2 PIT 数据侧修复：上市前掩码与 provenance 披露 (2026.12, 已实施)

> **状态**: 已实施，新增 T048-1~11（红 1 error（收集期）→ 绿 11P）；新增 `backtest/pit_mask.py`（opt-in，口径 `date < list_date`）、`FactorPivotAdapter.get_loaded_at_max`、`CachedDataLoader.status()["provenance"]`（六态）；`as_of` 契约不实施（偏离已批准）；默认路径/缓存键零变更；详见 [CHANGELOG](CHANGELOG.md) v3.17.2
> **文档**: [调研](spec/p048-pit-data-repair/RESEARCH.md) / [设计](spec/p048-pit-data-repair/DESIGN.md) / [实施](spec/p048-pit-data-repair/IMPLEMENTATION.md) / [验收](spec/p048-pit-data-repair/CHECKLIST.md)
> **版本 / 缓存**: 3.17.2 / `v2.4.0-cache`（无缓存键变更）

**核心变更**: 新增 post-load 纯函数 `apply_pre_listing_mask`（opt-in 默认关，方向强制 `index=dates / columns=stocks`，缺失 `list_date` 预注册唯一策略）；`FactorPivotAdapter` 加法探测 `MAX(loaded_at)`；`status()` 加法键 `provenance`（`value/unknown/no_cache_meta/no_cache_dir/unreadable/mixed`）；三态披露文案分列；不修源数据、不伪造公告日、不改外部包。

### v3.17.1 E9 三通道检验口径与滚动窗口 (2026.12, 已实施)

> **状态**: 已实施，新增 T037-1~16（红 15F/1P → 绿 16P）；E9 默认异方差检验改为 White 型（三通道 + 平方/交叉项，LM+F），保留 `bp_trend`/`none`；接通 `min_observations`；新增 `rolling_decompose`（window/expanding）；详见 [CHANGELOG](CHANGELOG.md) v3.17.1
> **文档**: [调研](spec/p037-e9-three-channel-caliber/RESEARCH.md) / [设计](spec/p037-e9-three-channel-caliber/DESIGN.md) / [实施](spec/p037-e9-three-channel-caliber/IMPLEMENTATION.md) / [验收](spec/p037-e9-three-channel-caliber/CHECKLIST.md)
> **版本 / 缓存**: 3.17.1 / `v2.4.0-cache`（无缓存键变更）

**核心变更**: E9 默认检验由「趋势 BP」改为 White 型辅助回归（`het_white`，满秩 df=9；`bp_trend` 保留，df=2）；`heteroskedasticity_test`/`min_observations` 从死参数变为生效；新增 `rolling_decompose`（逐窗 records + summary）；负 σ 日志取 abs；E9 不入生产，默认数值路径/SHA 零变更；全量 2538 passed / 36 skipped。

### v3.17.0 ruff 宽集扩张：E722/F841/F401/E402 清零 (2026.12, 已实施)

> **状态**: 已实施，新增 T042d-1~10（红 7F → 绿 10P）；ruff 阻塞集 6 → 10 规则，563 条存量清零（E722 18 / F841 84 / F401 349 / E402 112）；详见 [CHANGELOG](CHANGELOG.md) v3.17.0
> **文档**: [调研](spec/p042d-ruff-wide-rules/RESEARCH.md) / [设计](spec/p042d-ruff-wide-rules/DESIGN.md) / [实施](spec/p042d-ruff-wide-rules/IMPLEMENTATION.md) / [验收](spec/p042d-ruff-wide-rules/CHECKLIST.md)
> **版本 / 缓存**: 3.17.0 / `v2.4.0-cache`（无缓存键变更）

**核心变更**: `select` 追加 `E722/F841/F401/E402`；18 处裸 `except:` 改 `except Exception:`（不再吞 `BaseException`）、84 处死变量清理、349 处未使用 import 清理（`adapters/__init__.py` 7 条改 `as` 别名，`__all__` 仍 6 名）、E402 采用方案 A（`scripts/**`/`notebooks/**` 文件级豁免 + `tests/**` 行级 noqa + 核心 8 条重排，另 1 条随 F401 删除）；全量 2522 passed / 36 skipped；零新增依赖、默认数值路径零变更。

### v3.16.0 静态门禁收紧：Python 下限 3.10 / ruff 扩张 / mypy 收敛 (2026.12, 已实施)

> **状态**: 已实施，新增 T042c-1~12（红 9F → 绿 12P）；`requires-python` 提升至 `>=3.10`，ruff 阻塞集扩展 `F541 + E741`，mypy 白名单 TD-TYPE-04/06 清零（6 → 4 条）；详见 [CHANGELOG](CHANGELOG.md) v3.16.0
> **文档**: [调研](spec/p042c-static-gate-tightening/RESEARCH.md) / [设计](spec/p042c-static-gate-tightening/DESIGN.md) / [实施](spec/p042c-static-gate-tightening/IMPLEMENTATION.md) / [验收](spec/p042c-static-gate-tightening/CHECKLIST.md)
> **版本 / 缓存**: 3.16.0 / `v2.4.0-cache`（无缓存键变更）

**核心变更**: `requires-python` / classifier / ruff `target-version` / mypy `python_version` 四处统一 `3.10`（3.9 安装被拒绝，**breaking**）；ruff 增补 `F541`（303 处无占位符 f-string）与 `E741`（12 处歧义命名）；mypy 移除 TD-TYPE-04/06 白名单，47 条注解/断言类错误清零；全量 2512 passed / 36 skipped；零新增运行时依赖、默认数值路径零变更。

### v3.15.0 工程基线收口：CI 静态检查 / adapters 拆分 (2026.12, 已实施)

> **状态**: 已实施，新增 T042b-1~17（红 14F → 绿 17P）；CI 新增 ruff/mypy lint job，`adapters.py` 拆为 `adapters/` 包；详见 [CHANGELOG](CHANGELOG.md) v3.15.0
> **文档**: [调研](spec/p042b-engineering-baseline-ci-adapters/RESEARCH.md) / [设计](spec/p042b-engineering-baseline-ci-adapters/DESIGN.md) / [实施](spec/p042b-engineering-baseline-ci-adapters/IMPLEMENTATION.md)
> **版本 / 缓存**: 3.15.0 / `v2.4.0-cache`（无缓存键变更）

**核心变更**: `ruff`（`E9,F63,F7,F82`）与 `mypy`（`modules/` + `backtest/`，`follow_imports=silent`）进入 CI；`adapters.py` → `adapters/` 包（6 公共类 + 私有再导出），`factor_pipeline.adapters.X` 导入路径不变；修复 10 处未定义名与 1 处非法类型注释。

### v3.14.2 工程基线收口：types 更名 / 死配置 / 降级清单 (2026.12, 已实施)

> **状态**: 已实施，新增 T042a-1~11（红 11F → 绿 11P）；仓根 `types.py` → `domain_types.py`（消除 stdlib 遮蔽）、删除 `BacktestConfig` 三死配置与 `volume_data` 死参数、降级/过时 manual 清单落档；详见 [CHANGELOG](CHANGELOG.md) v3.14.2
> **文档**: [调研](spec/p042a-engineering-baseline-types-config/RESEARCH.md) / [设计](spec/p042a-engineering-baseline-types-config/DESIGN.md) / [实施](spec/p042a-engineering-baseline-types-config/IMPLEMENTATION.md) / [验收](spec/p042a-engineering-baseline-types-config/CHECKLIST.md)
> **版本 / 缓存**: 3.14.2 / `v2.4.0-cache`（无缓存键变更）

**核心变更**: `factor_pipeline.types` → `factor_pipeline.domain_types`（无兼容 shim）；`BacktestConfig` 删除 `factor_trading_path` / `factor_db_path` / `fingerprint_path`（旧键被 pydantic 忽略）；`FactorHealthMonitor.evaluate_health(_batch)` 删除 `volume_data` 参数；新增 [降级台账](spec/p042a-engineering-baseline-types-config/DEGRADATION_INVENTORY.md)（15 处降级点 + 22 个 manual 登记）。

### v3.14.1 运行时/内存/真实数据冒烟基线 (2026.12, 已实施)

> **状态**: 已实施，新增 T047-1~11（红 9F → 绿 11P）；空 IC 摘要 `ic_status`、`n_dates<2` 护栏、并行 worker 10 元契约修复；详见 [CHANGELOG](CHANGELOG.md) v3.14.1
> **文档**: [调研](spec/p047-runtime-memory-smoke-baseline/RESEARCH.md) / [设计](spec/p047-runtime-memory-smoke-baseline/DESIGN.md) / [实施](spec/p047-runtime-memory-smoke-baseline/IMPLEMENTATION.md)
> **版本 / 缓存**: 3.14.1 / `v2.4.0-cache`（无缓存键变更）

**核心变更**: `summary()` 新增 `ic_status`（空 IC → `mean_rank_ic=None`，无 RuntimeWarning）；`n_dates<2` 构造期 `ValueError`；`_run_group` 载荷补 `chunk` 恢复 10 元契约（修复并行入口）；新增内存基准与真实数据 probe 证据脚本。

### v3.14.0 execution 容量/成本口径一致性批次 (2026.12, 已实施)

> **状态**: 已实施，新增 T046-1~17（红 17F → 绿 17P）；成本/容量口径 8 缺陷 + 4 残余收口；默认读数切换（成本 p95、σ 日内同源）与回退开关见 [CHANGELOG](CHANGELOG.md) v3.14.0
> **文档**: [调研](spec/p046-execution-capacity-caliber/RESEARCH.md) / [设计](spec/p046-execution-capacity-caliber/DESIGN.md) / [实施](spec/p046-execution-capacity-caliber/IMPLEMENTATION.md) / [验收](spec/p046-execution-capacity-caliber/CHECKLIST.md)
> **版本 / 缓存**: 3.14.0 / `v2.4.0-cache` (config_hash 变更 → 分钟缓存一次性重算)

**核心变更**: 成本默认 p95（与容量同源，median 可逐位回退）；应用 σ 改日内 `close/open-1`；`execution_days` 折算 + 支撑域外推标记；成本五分项恒等（佣金 2.5 / 印花对称 2.5 / 过户 0.1 / 价差残差 4.9 / 冲击）；空/常数样本降级不崩溃；CS/AR 增 `align`；对齐恒等式守卫接线；触发率三分；`adv_window_days` 接线；报告披露覆盖期/成本口径/价差未接入。

### v3.13.3 modules 统计实现缺陷批次 (2026.12, 已实施)

> **状态**: 已实施，新增 `tests/test_p045_statistical_defects.py` 15 例（红 14F/1P → 绿 15P）；14 项统计实现缺陷修正/披露；默认开关零变更；全量回归见 [CHANGELOG](CHANGELOG.md) v3.13.3
> **文档**: [调研](spec/p045-modules-statistical-defects/RESEARCH.md) / [设计](spec/p045-modules-statistical-defects/DESIGN.md) / [实施](spec/p045-modules-statistical-defects/IMPLEMENTATION.md) / [验收](spec/p045-modules-statistical-defects/CHECKLIST.md)
> **版本 / 缓存**: 3.13.3 / `v2.4.0-cache` (缓存代际未变)

**核心变更**: IFE 惩罚项符号（Bai-Ng IC_p1）、DOLS ADF MacKinnon p、Lewbel 掩码与不可估计标记、E6 因果 expanding 填充、MAR NaN 防护、列边际二项卡方、条件数 `max/min`、去除四处 `bfill`、SVD 阈值 `np.max`、Andrews alpha 显式报错、全不可估计推荐 `'unknown'`、S1 直调 `_little_mcar_test`；AET `abs(SR)` 仅语义披露。

### v3.13.2 S1 Little 输入契约与 N>80 护栏 (2026.12, 已实施)

> **状态**: 已实施，新增 `tests/test_p043_little_contract.py` 9 例；`N>80` 且存在缺失 → 不可检验契约 + `RuntimeWarning`；全量回归见 [CHANGELOG](CHANGELOG.md) v3.13.2
> **文档**: [设计](spec/p043-little-input-contract/DESIGN.md) / [实施](spec/p043-little-input-contract/IMPLEMENTATION.md) / [验收](spec/p043-little-input-contract/CHECKLIST.md)
> **版本 / 缓存**: 3.13.2 / `v2.4.0-cache` (缓存代际未变)

**核心变更**: `MissingTypeDiagnoser._little_mcar_test` 增加精确 EM 工程护栏（`N>80` 且有缺失 → `p=NaN` / `df=0` / `is_mcar=False` + 告警），S1 输出 `little_mcar_status='not_testable'` 并回退 MAR/0.3 先验；三处 docstring 明确「列=变量（因子宽表）」；`N<=80` 路径与 J2 标定读数逐位不变。

### v3.13.1 生产分类决策统计证据接入 (2026.12, 已实施)

> **状态**: 已实施，新增 `tests/test_p041_classifier_evidence.py` 17 例；仲裁区内 before/after 快照锁定；全量回归见 [CHANGELOG](CHANGELOG.md) v3.13.1
> **文档**: [设计](spec/p041-classifier-statistical-evidence/DESIGN.md) / [实施](spec/p041-classifier-statistical-evidence/IMPLEMENTATION.md) / [验收](spec/p041-classifier-statistical-evidence/CHECKLIST.md)
> **版本 / 缓存**: 3.13.1 / `v2.4.0-cache` (缓存代际未变)

**核心变更**: `(0.40, 0.80)` 仲裁区内用 τ_μ × VR 投票改写诊断标签（区外零计算、标签不变）；`ClassificationResult` 加法暴露 `prior_type` / `tau_mu` / `vr_z2` / `stat_test_status` / `label_source`；执行管道与治理 payload 不变。

### v3.13.0 回测假设披露链 (2026.12, 已实施)

> **状态**: 已实施，新增 `backtest/report.py` + `tests/test_backtest/test_p040_assumption_disclosure.py` 11 例；默认数值与 `p022_baseline.json` 逐位一致；全量回归见 [CHANGELOG](CHANGELOG.md) v3.13.0
> **文档**: [设计](spec/p040-backtest-assumption-disclosure/DESIGN.md) / [实施](spec/p040-backtest-assumption-disclosure/IMPLEMENTATION.md) / [验收](spec/p040-backtest-assumption-disclosure/CHECKLIST.md)
> **版本 / 缓存**: 3.13.0 / `v2.4.0-cache` (缓存代际未变)

**核心变更**: 回测结果逐因子强制 5 键 `assumptions`（价格基准 / 收益成交价 / 换手口径 / 空头腿未建模 / 成本模型）；新增独立报告层 `build_report` / `render_markdown`，缺键或枚举越界抛 `AssumptionDisclosureError`；成本口径只标注不合并。

### v3.12.1 结论可复现性基线 (2026.12, 已实施)

> **状态**: 已实施，新增 T039 测试 4 文件共 22 例；定向 cache / spec_log / lock / CI **113 passed / 0 failed**；缓存 on/off 工件 SHA 逐位一致（`out/p039_sha_compare.json`）；全量回归见 [CHANGELOG](CHANGELOG.md) v3.12.1
> **文档**: [设计](spec/p039-reproducibility-baseline/DESIGN.md) / [实施](spec/p039-reproducibility-baseline/IMPLEMENTATION.md) / [验收](spec/p039-reproducibility-baseline/CHECKLIST.md)
> **版本 / 缓存**: 3.12.1 / `v2.4.0-cache` (L2 全量指纹，旧代缓存失效)

**核心变更**: `requirements.lock`（uv universal + hashes）+ CI `--require-hashes` / 外部 commit SHA pin / `pip check`；新增 `cache_fingerprint.py` 全量内容指纹并接入 L1（sidecar 校验输出 hash）与 L2（`CODE_VERSION` bump）；`SpecificationLogger.log_run` 新增 `environment`（lock hash / 解析器 / Python / 平台 / 外部 commit）。

### v3.12.0 信号-收益对齐 (2026.12, 已实施)

> **状态**: 已实施，新增 `tests/test_p044_alignment.py`（T044-1~14 共 15 例）；tradability + engine + 并行/管道相关面 125 passed / 24 skipped / 0 failed；默认 A 路径双跑 SHA `76580f8704…` 逐位一致；全量回归见 [CHANGELOG](CHANGELOG.md) v3.12.0
> **文档**: [设计](spec/p044-signal-return-alignment/DESIGN.md) / [实施](spec/p044-signal-return-alignment/IMPLEMENTATION.md) / [验收](spec/p044-signal-return-alignment/CHECKLIST.md)
> **版本 / 缓存**: 3.12.0 / `v2.3.0-cache` (缓存代际未变)

**核心变更**: 新增 `execution_timing` 单一开关（`same_close` / `next_open` / `next_close`）与 13 字段 `alignment` 披露块；tradability 生产默认改为 `next_open`（信号 t → `open[t+1]` 成交 → `open[t+2]` 收益），`same_close` 保留 legacy `close[t]→close[t+1]` 逐位兼容；`next_open` 下输出 `overnight_gap` 三聚合；`compute_fwd_returns` 非 A 口径抛 `AlignmentUnavailableError`。

### v3.7.0 P1 统计证据链 (2026.11, 已实施)

> **状态**: 已实施, 新增测试文件 5 个共 55 例 + 扩展 8 例; 全量回归 1929 passed / 15 skipped / 0 failed (+63); 四段自检 `scripts/verify_stat_evidence.py` 全 PASS; 版本统一 15 passed (版本一致性 + golden master); 异构复审 PASS_WITH_FIXES (H1 已修复)
> **文档**: [ADR-055~058](DECISIONS.md) / 设计 (private, 未提交) / [实施](docs/EXECUTION_V3.7.0_STAT_EVIDENCE_CHAIN.md) / [验收](docs/audit/CHECKLIST_V3.7.0_STAT_EVIDENCE_CHAIN.md) / [一致性](docs/audit/CONSISTENCY_REVIEW_V3.7.0_STAT_EVIDENCE_CHAIN.md)
> **版本 / 缓存**: 3.7.0 / `v2.3.0-cache` (缓存代际未变)

**治理动因**: v3.6.0 解决了"记录可复现"，但结论本身仍缺统计防线——单路径回测、多重试验未折算、规格曲线只能看摘要、显著性无效应量与区间、holdout 可被反复研究。

**决策**: 新增 `cross_validation.py`（PurgedKFold + CPCV + `HoldoutRegistry` DuckDB 全局锁）、`overfitting.py`（DSR + PBO/CSCV + `trim_to_divisible`）、`effect_size.py`（Newey-West HAC + stationary bootstrap CI）三个平级模块（互不 import）；`specification_logger` 升 v2（逐规格序列 + `joint_inference` null-imposed bootstrap + `content_hash`）；台账增加 `stage` 与 `holdout_checker` 回调；`governance` 增加 `G2Policy`/`evaluate_g2` 纯函数（FDR/FWER 分轨，失败 `downgrade` 不阻断）。**默认路径逐位不变**。

### v3.6.0 治理底座 P0 四件套 (2026.11, 已实施)

> **状态**: 已实施, 本批新增 56 例 (E1-E8 + T41-T50); 全量回归 **1920 passed / 7 skipped / 13 subtests** (742.43s; 基线 1864 + 56); 异构复审 PASS_WITH_NOTES (5 视角 × 8 探针); 性能 3/8 达标 (P2 性能债已登记)
> **文档**: [ADR-050~054](DECISIONS.md) / 设计 (private, 未提交) / [实施](docs/EXECUTION_V3.6.0_GOVERNANCE_BASE.md) / [验收](docs/audit/CHECKLIST_V3.6.0_GOVERNANCE_BASE.md) / [一致性](docs/audit/CONSISTENCY_REVIEW_V3.6.0_GOVERNANCE_BASE.md)
> **版本 / 缓存**: 3.6.0 / `v2.3.0-cache` (缓存代际未变)

**治理动因**: 研究结论缺少可复现载体（记录散落、血缘断链仅 warning、口径自由字符串、多重检验无台账），真实数据缺口可静默进入结论。

**决策**: 新增四个平级模块（互不 import）——`governance.py`（记录契约 + DuckDB/JSONL 存储 + `AncestorEntry`）、`data_contract.py`（字段级契约 + qfq 锁定 + known_gaps）、`golden_master.py`（parquet + manifest 基线）、`multiple_testing_ledger.py`（family 预注册 + 三分母 + backfill 隔离）；管线加 `set_governance_hook`（默认 None）；研究入口加 `--contract*` 门禁（默认关闭，FAIL → exit 2）。**默认路径逐位不变**。

### v3.5.3 sup-F 自相关稳健临界值 (2026.11, 已实施)

> **状态**: 已实施, 新增 11 passed (F1-F11); layer3 60 passed; 全量回归 1797 passed / 15 skipped / 0 failed; 异构复审 PASS_WITH_FIXES (5 视角 × 8 探针)
> **文档**: [ADR-049](DECISIONS.md) / [调研](docs/research/RESEARCH_V3.5.3_AUTOCORR_ROBUST_BREAKPOINT.md) / 设计 (private, 未提交) / [实施](docs/EXECUTION_V3.5.3_AUTOCORR_ROBUST_BREAKPOINT.md) / [审计](docs/audit/2026-11-17-v3.5.3-autocorr-robust-breakpoint-audit.md)
> **版本 / 缓存**: 3.5.3 / `v2.3.0-cache` (缓存代际未变)

**治理动因**: Andrews (1993) sup-F 渐近临界值假设无序列相关；β_t 存在 AR(1) 时默认路径严重过度拒绝（φ=0.5 名义 5% → 实测 50%）。既有 `sup_f_method='bootstrap'` 实为 iid 高斯重采样，与 docstring 声称的自相关保留不一致。

**决策**: 将 bootstrap 路径重写为 **AR(1) sieve 残差自助**（OLS 估 φ → 中心化残差有放回重采样 → burn-in 50 递归生成 → sup-F* 分位），作为 opt-in `sup_f_method='bootstrap'`；`FactorHealthDiagnoser` 透传三参数并新增 `chow_critical` / `breakpoint_sup_f_method` 两键；默认 `'asymptotic'` 路径逐位不变。

| 项 | 实测 (T=240, 300 次重复) |
|---|---|
| φ=0 size | 渐近 4.7% / AR(1) 5.3% |
| φ=0.5 size | 渐近 50.0% / 旧 iid 49.0% / **AR(1) 5.3%** |
| φ=0.8 size | 渐近 93.3% / **AR(1) 8.7%** |
| φ=0.5 power (Δ=1σ) | **AR(1) 93.7%** / 渐近 100% |
| 实现口径复核 | φ=0.5 size 48.7% → 4.7%, power 96.0% |
| 真实 β_t (4 因子) | \|φ̂\| ≤ 0.21, sup-F 1.74-3.08 < 全部临界值 → 标签不变 |
| 版本统一 | 7 passed + 手工 5/5 |

### v3.5.2 多断点路径 NaN 间隙守卫 (2026.11, 已实施)

> **状态**: 已实施, 新增 9 passed (G1-G9); layer3 49 passed; 全量回归 1786 passed / 15 skipped / 0 failed
> **文档**: [ADR-048](DECISIONS.md) / [调研](docs/research/RESEARCH_V3.5.2_NAN_GAP_GUARD.md) / 设计 (private, 未提交) / [实施](docs/EXECUTION_V3.5.2_NAN_GAP_GUARD.md) / [审计](docs/audit/2026-11-17-v3.5.2-nan-gap-guard-audit.md)
> **版本 / 缓存**: 3.5.2 / `v2.3.0-cache` (缓存代际未变)

**治理动因**: `detect_multiple` 剔除 NaN 后在压缩序列上分段，长缺失区间被压缩为相邻两点；断点跨越间隙时时点不可观测，继续输出 `ES` 会把数据断档误读为已定位的结构突变（v3.5.0 H7 / v3.5.1 H5）。

**决策**: `diagnose(..., breakpoint_mode='multiple')` 新增连续性守卫 — 标签相关边界跨越 ≥ `multi_break_gap_min_run`（默认 2）期缺失时 `breakpoint_gap_risk=True`，`ES`/`ES+TD` 降级为 `suspect`；`detect_multiple` +5 个连续性描述键，`diagnose` +6 键；默认 `'single'` 标签与旧键逐位不变。

| 项 | 实测 |
|---|---|
| 纯噪声守卫触发率 | 0-1.3%（无间隙 / g10 / 5×g3 / 散点 5%） |
| 真断点远离间隙 | 误降级 ≤0.7%，ES 保留 91.3% |
| 真断点正落 g=5 间隙 | 降级 21.7%（ES 95.3% → 73.7%，时点不可观测的保守代价） |
| gmin 选择 | gmin=1 误降级 7.3% → gmin=2 降至 0.3% |
| 端到端 | single=ES / multiple=suspect（bp=63，gap=5） |
| 版本统一 | 7 passed + 手工 5/5 |

### v3.5.1 多断点接入 diagnose 标签路径 (2026.11, 已实施)

> **状态**: 已实施, 新增 9 passed (F1-F9); layer3 40 passed; 全量回归 1777 passed / 15 skipped / 0 failed
> **文档**: [ADR-047](DECISIONS.md) / [调研](docs/research/RESEARCH_V3.5.1_DIAGNOSE_MULTIBP.md) / 设计 (private, 未提交) / [实施](docs/EXECUTION_V3.5.1_DIAGNOSE_MULTIBP.md) / [审计](docs/audit/2026-11-17-v3.5.1-diagnose-multibp-audit.md)
> **版本 / 缓存**: 3.5.1 / `v2.3.0-cache` (缓存代际未变)

**治理动因**: v3.5.0 的 `detect_multiple` 仅只读; 直接以 BIC `n_breaks>0` 接入标签会把纯噪声假阳性 (39%/33%) 放大为 ES 误报。

**决策**: `diagnose(..., breakpoint_mode='single'|'multiple', m_max=5)` 为 opt-in; 存在性由单断点 sup-F 判定 (`breakpoint_confirmed`), BIC 只提供分段; 未确认但材料 (`max|Δ段均值|/sd_within >= 1.0`) → `suspect`, 不升级 ES; 输出 +10 键; 默认 `'single'` 标签与旧键逐位不变。

| 项 | 实测 |
|---|---|
| 默认路径等价 | 60/60 面板标签一致, 旧键逐位一致 |
| 双断点面板 | T=240 → `ES`, `n_breaks=2`, `[80,160]` |
| 纯噪声 ES 率 | 3-4% (= sup-F 名义 size); 材料性 `suspect` 4-24% (随 T) |
| 真实 β_t | turnover_1m (T=72) 无告警, 与 v3.5.0 一致 |
| 版本统一 | 7 passed + 手工 5/5 |

### v3.5.0 多断点支持 — Bai-Perron 全局最小 SSR (2026.11, 已实施)

> **状态**: 已实施, 新增 8 passed (E1-E8); layer3 31 passed; Stata 对拍 46/46 PASS; 全量回归 1768 passed / 15 skipped / 0 failed
> **文档**: [ADR-046](DECISIONS.md) / [调研](docs/research/RESEARCH_V3.5.0_MULTIPLE_BREAKPOINTS.md) / 设计 (private, 未提交) / [实施](docs/EXECUTION_V3.5.0_MULTIPLE_BREAKPOINTS.md) / [审计](docs/audit/2026-11-16-v3.5.0-multiple-breakpoints-audit.md)
> **版本 / 缓存**: 3.5.0 / `v2.3.0-cache` (缓存代际未变)

`BreakpointDetector.detect_multiple(lambda_hat, m_max=None)`: 动态规划全局最小 SSR (Bai-Perron 1998, O(m·T²)) + BIC (Yao 1988) 主 / LWZ (Liu-Wu-Zidek 1997) 对照选段数; 13 键输出 (`breakpoints` / `segment_means` / `segment_bounds` 等); 不硬编码 sup-F 临界值表; T<30 退化; `detect` / `diagnose` 零改动。断点结果经 Stata 18.0 MP 官方 `regress` 三级对拍 **46/46 PASS** (断点逐点相同, SSR rel ≤ 8.5e-9)。

### v3.4.5–v3.4.13 工程收口 (2026.11, 已实施)

- **v3.4.5–v3.4.6**: AblationRunner 市值转发断链修复 + L3/L4 市值口径对齐 (ADR-042 观察项收口)
- **v3.4.7–v3.4.9**: L3/L4 旋钮接线审计 (臂集合 25→7 / 20→9) + trivial 判定按实跑口径 (退化臂退出 BH 分母)
- **v3.4.10**: `ledoit_wolf_hac_test` 成对 complete-case (HAC 检验 NaN 过滤)
- **v3.4.11**: 技术债小包 (alpha 清理 / `mean_diff` complete-case / 静态去极值参数化)
- **v3.4.12**: `PremiumEstimator.estimate_with_errors` — 逐期 OLS SE + λ̂(t) HAC SE + 均值 HAC SE/CI (14 键), Stata 18 对拍逐位一致
- **v3.4.13**: DEFECT-1 短样本断点退化 (T<30 → 6 键无断点结果), `diagnose` 不再抛 AttributeError

### v3.4.4 AblationRunner decoupler 消融臂 (2026.11, 已实施)

> **状态**: 已实施, 新增 11 passed; 定向回归 121 passed; 全量回归 1705 passed / 15 skipped / 0 failed
> **文档**: [ADR-045 实现补充](DECISIONS.md) / [调研](docs/research/RESEARCH_ABLATION_DECOUPLER_ARM.md) / 设计 (private, 未提交) / [实施](docs/EXECUTION_V3.4.4_ABLATION_DECOUPLER_ARM.md)
> **版本 / 缓存**: 3.4.4 / `v2.3.0-cache` (缓存代际未变)

**治理动因**: v3.4.3 使 `decoupler` 可独立关闭, 但其仅在 `pipeline_mode='dynamic_ab'` 生效; `run_l1` 的全部臂走 unified Static 管道, `decoupler` 键不生效, AR 解耦贡献仍无法度量。

**新增**: `AblationRunner.run_l1_decoupler()` — `L1_dynamic_ref` (中性化 + AR 全开) vs `L1_decoupler_off` (`module_enabled={'decoupler': False}`), 两臂同为 `dynamic_ab`、仅 `enable_ar` 不同, 差异可归因于 AR; 支持参照结果复用。`rho_step` 在 Dynamic 中间数据 (`imputation → decoupling`) 存在时采集 `decoupler` 步骤, 报告按需追加列; 默认 `run_l1` 的 6 臂与 unified 5 键不变。顺带修复 `run_l1`/`run_single` 两处 `market_cap_data` 断链。

### v3.4.3 Dynamic 组件可分离性 (2026.11, 已实施)

> **状态**: 已实施, 新增 15 passed; 定向回归 190 passed; 版本统一 7 passed + 手工 5/5; 全量回归 1682 passed / 15 skipped / 0 failed
> **文档**: [ADR-045](DECISIONS.md) / 设计 (private, 未提交) / [调研](docs/research/RESEARCH_DYNAMIC_COMPONENT_SEPARABILITY.md) / [实施](docs/EXECUTION_V3.4.3_DYNAMIC_SEPARABILITY.md)
> **版本 / 缓存**: 3.4.3 / `v2.3.0-cache` (缓存代际未变)

**治理动因**: `module_enabled={'neutralizer': False}` 会同时关闭 AR 解耦, 使 L1 消融无法单独度量中性化贡献, Dynamic 退化为 `imputer + z-score` (v3.4.0 调研代码事实 A8 / 设计 §9 O2)。

**新增**: `CompositeDecoupler(enable_neutralization=True, enable_ar=True)` 两个独立开关; `module_enabled['decoupler']` 映射 AR 解耦。`{'neutralizer': False}` 现在仅关闭中性化并保留 AR; 需要旧语义时显式传 `{'neutralizer': False, 'decoupler': False}`。默认路径输出逐位不变, 两开关全关时解耦为 identity。

### v3.4.2 断点监控调度 (2026.11, 已实施)

> **状态**: 已实施, 调度器 22 passed; 调度器 + 断点监控 + 版本统一 + 统一路由 57 passed; 手工校验 5/5; 全量回归 1667 passed / 15 skipped / 0 failed
> **文档**: [ADR-044](DECISIONS.md) / [实施](docs/EXECUTION_V3.4.2_BREAK_SCHEDULER.md) v1.1
> **版本 / 缓存**: 3.4.2 / `v2.3.0-cache` (缓存代际未变)

**治理动因**: v3.4.0 的 `StructuralBreakMonitor` 仅能显式调用, 库内无周期触发路径; 若运行框架不显式调用, `break_alerts` 恒为空 (设计 §9 遗留 O6)。

**新增**: `BreakMonitorScheduler` — `daily` / `weekly` / `monthly` 三档节拍, 周期键 (日 / ISO 周 / 月) 幂等; `run_if_due` 回调成功后才推进状态, 异常不推进、同周期可重试; 数值型/tz-aware `as_of` 显式拒绝, `cadence` 只读; 不侵入 `fit`/`transform`, 监控统计逻辑零改动。

### v3.4.1 非生产路径解耦器弃用 (2026.11, 已实施)

> **状态**: 已实施, 弃用契约测试 4 passed; 定向回归 27 passed (版本统一 + AR 因果性) + 51 passed (解耦器 + AR 阶数)
> **文档**: [ADR-043](DECISIONS.md) / [架构](docs/ARCHITECTURE.md) / [v3.4.0 实证 A/B](docs/analysis/V3.4.0_UNIFIED_ROUTING_EMPIRICAL_AB.md)
> **版本 / 缓存**: 3.4.1 / `v2.3.0-cache` (缓存代际未变)

**治理动因**: `OptimizedARDecoupler` / `OptimizedCompositeDecoupler` / `TemporalDecoupler` / `decouple_ar` / `decouple_composite` 无生产调用、无测试覆盖, 且存在与 v3.3.1 生产路径同类的前视 (全样本拟合) 风险。

**决策**: 保留公开导入 (不破坏 API), 构造即触发 `DeprecationWarning` (`stacklevel=2`); docstring 标注 `.. deprecated:: v3.4.1`; **不修复**死代码内部数值路径。

**实测**:

| 项 | 结果 |
|---|---|
| 弃用契约测试 | **4 passed** (4 类入口逐一触发 DeprecationWarning) |
| 版本统一 | **7 passed**; 手工校验 **5/5** (6 处版本位置) |
| 定向回归 | `test_factor_decoupler` + `test_ar_order_holdback` **51 passed** |
| 子包版本 | `factor_decoupler.__version__` = **1.2.1** |

### v3.4.0 因子路由统一化治理 (2026.11, 已实施)

> **状态**: 已实施并审计 PASS (0 P0/P1); T1-T14 + B1-B6 全绿; 真实数据 A/B 秩相关 ρ≥0.999999、ΔIC 不显著
> **文档**: [实施](docs/EXECUTION_V3.4.0_UNIFIED_ROUTING.md) v1.3 / [设计](docs/analysis/FACTOR_ROUTING_OVERENGINEERING_DESIGN.md) v1.2 / [调研](docs/analysis/FACTOR_ROUTING_OVERENGINEERING_RESEARCH.md) v1.1 / [ADR-042](DECISIONS.md) / [审计](docs/audit/2026-11-10-code-quality-audit.md) / [实证 A/B](docs/analysis/V3.4.0_UNIFIED_ROUTING_EMPIRICAL_AB.md)
> **版本 / 缓存**: 3.4.0 / `v2.3.0-cache` (旧代缓存失效, 需重建)

**治理动因 (调研 v1.1)**: 软路由/五步多维树/线性混合器零生产调用; 默认 sigmoid 下 static/mixed 硬路由不可达; Static 与 Mixed 输出秩相关 0.999998; 指纹与 VR/DF 标签一致率仅 49.5%; 路由链无结构突变检测。

**核心变更**:
- `pipeline_mode='unified'` 默认: 所有因子走同一条横截面秩管道; 删除 3 个路由函数与 5 个路由配置字段
- 指纹降级只读诊断; 管道选择/采样频率写入 SpecificationLogger (opt-in); 新增 StructuralBreakMonitor (sup-F/CUSUM, 只告警)
- Dynamic 仅经 `pipeline_mode='dynamic_ab'` 整臂 A/B 保留; 消融 `run_l2` 5 配置 → 2 臂 + 可选参照
- 优化器默认搜索空间清空 (路由阈值退场), `optimize` 空空间抛 ValueError

### v3.3.7 AR 阶数选择 hold_back 可比性修复 (2026.11, 已实施)

> **状态**: 已实施, 新单测 22 passed; 靶向回归 72 passed / 1 env-fail (`duckdb`, 与基线同源)
> **文档**: [实施](docs/EXECUTION_V3.3.7_PL08_AR_ORDER_HOLDBACK.md) v1.2 / [设计](docs/analysis/PL08_AR_ORDER_AIC_COMPARABILITY_DESIGN.md) v1.2 / [调研](docs/analysis/PL08_AR_ORDER_AIC_COMPARABILITY_RESEARCH.md) v1.2 / [ADR-041](DECISIONS.md)
> **版本 / 缓存**: 3.3.7 / `v2.2.5-cache` (旧代缓存失效, 需重建)

**缺陷 (DEFECT-PL-08)**: `AROrderSelector._fit_ar` 对每个阶数使用 `y[order:]`, 使 `n_obs = n-order` 逐阶递减。AIC/BIC/HQIC 的似然项因此建立在不同样本上, 每多一阶样本因子约降 `ln(2πσ²)+1 ≈ 2.84` (> AIC 参数罚 2), 阶数被系统性推向 `max_order`。

**修复** (仅 `_fit_ar` 一个方法, +25/−11 行):

| 改动 | 内容 |
|------|------|
| 统一估计样本 | `hold_back = max_order`, 所有候选阶数共用 `y[H:]` 与 `x[H:]` (对齐 statsmodels `AutoReg(hold_back=maxlag)` 语义) |
| 有效样本守卫 | `n_obs <= order+5 → ValueError`, 排除 `n_obs = k` 的精确拟合 (`σ²=0` / `ln(0)`) |
| 索引对齐 | `residuals` / `fitted_values` 索引统一为 `series.index[H:]`, 长度 `n-H` |
| 不变 | `transform` 三段式 (`early = min_order+6`) / `_fit_best` / AIC 公式 / 公共签名 / 配置面 |

**实测** (合成面板, 步骤 9 落库复测):

| 指标 | 修复前 | 修复后 |
|------|--------|--------|
| `n_obs` (AR(1..5), n=100) | 99/98/97/96/95 | **95/95/95/95/95** |
| 选阶均值 AR(1) (T=100/N=30) | AIC 4.800 / BIC 2.200 / HQIC 3.867 | **1.233 / 1.000 / 1.000** |
| 选阶均值 AR(2) / AR(3) (T=120) | 4.87 / 4.97 | **2.533 / 3.233** |
| 输出变化 (T=100 / T=500) | — | **2790/3000 (93.0%) / 14410/15000 (96.1%)** |
| 尾部一步 MSE | 1.067782 | **1.048759** |
| 截断不变式 (11 点) | 0/0 | **0/0** |
| 性能 (2500×300) | 2.76s | **2.64s** |

**兼容性**: 公共 API / 签名 / 配置字段 / `ARModelResult` 字段不变; 数值输出不兼容 (93%–96% 格子变化, 历史 IC/Sharpe 需重算); 固定阶数 `fit` 逐值等价, `transform` warm-up 段变化 (99/96/93 格), 冻结段相同。**不做**: 不修 AIC 方法学不一致性、不新增 AICc、不切换默认准则、不修非生产路径 (`OptimizedARDecoupler` / `TemporalDecoupler`)。

### v3.1.0 Audit-Driven Code Quality Remediation (2026.07, 已实施)

> **状态**: 已实施, audit P0×8 + P1×8 + P2+×15 全部修复, 子集回归 754 passed + 1 skipped (零回归)
> **文档**: [docs/audit/2026-07-08-research-notes-v3.1.0-code-quality-audit.md](docs/audit/2026-07-08-research-notes-v3.1.0-code-quality-audit.md)
> **基线**: 974 passed + 6 skipped (v3.0.0 T1) → audit 后子集 754 passed + 1 skipped (E1-E10 + V3.1.0 E1-E6 范围)

**audit-driven-development 4 阶段流程**:
1. Phase 1: Spec Inventory (规格清单盘点)
2. Phase 2: Multi-Dimensional Audit (多维审计 — 严重度 P0/P1/P2 分级)
3. Phase 3: Fix Priority Matrix (修复优先级矩阵)
4. Phase 4: Fix Baseline + Tracking (修复基线 + 持续追踪)

**修复范围** (31 项):

| 类别 | 数量 | 说明 |
|------|------|------|
| **P0 阻断性问题** | 8 | 接口签名/字段缺失/逻辑错误 |
| **P1 高优先级** | 8 | 关键路径/数值正确性 |
| **P2+ 断言恒真式** | 5 | RN-E2/E3-T21/E6-T10/T17/T18 测试重写 (非平凡断言) |
| **P2+ 设计约束测试** | 10 | RN-E7/E10 Config 字段 + E3 配置生效 + E6 method_formal_name + 选择器逻辑 |
| **P2+ 跨文件端到端** | 2 | E3 check_endogeneity S1→S2→S4 全链路 |
| **P2+ E5 测试补强** | 5 | 已知关系识别/β 范围/零权重/BH 单调性/显著交互 |
| **P2+ spec 对齐** | 11 | 11 项"代码改进→更新 spec" (E1/E2/E4/E5/E9 16 处对齐标记) |

**5 项断言恒真式修复 (A1-A4)**:
- **RN-E2** Romano-Wolf 可复现性: 纯函数确定性 → 相同 random_state 重新生成 bootstrap 一致 + 不同 random_state 产生差异
- **E3-T21** S4→S3 critical_alert: 构造参数回传 → 20 seed 循环至少一组触发 critical_alert
- **E6-T10** IVX bias reduction: abs() ≥ 0 数学公理 → IVX β 比 OLS β 更接近真值 0.3
- **E6-T17/T18** SCAD/MCP 稀疏化: n_zeroed 字段存在 → λ=1.0/5.0 时 n_zeroed > 0 + λ 敏感性对照

**关键设计决策**:
1. r_max 是 OsterDeltaChecker 计算值 `min(1, multiplier × R̃)`,非配置的 multiplier
2. check_endogeneity 签名 `(raw_factor_with_missing, imputed_factor, neutralized_factor, decoupled_factor, returns, controls)` — returns 是第 5 参数,需用关键字参数调用
3. SCAD/MCP 近端算子阈值: SCAD `|x|≤λ`, MCP `|x|≤λ/γ` (γ=3),需足够大 λ 才有稀疏化效果
4. 选择器持久性检测: 单列 AR(1) ρ=0.95 截面均值序列 ρ 仅 0.70,需长序列(n=200) + 高 ρ(0.98) 才达 0.9 阈值
5. BH-FDR 单调性: `p_adj = p × K / rank ≥ p` (K/rank ≥ 1),累积 min 后仍 ≥ p

**11 项 spec 反向对齐 (代码优于 spec, 更新文档)**:
- E1 签名 `Optional[List[str]]=None` (避免可变默认参数反模式)
- E2 stepdown 单路径 + m==0 守卫 + kind="stable" + np.clip
- E4 log 签名加 pipeline_weights + compute_attribution 加 n_quantiles + fit 改独立方法 + SQL 参数化
- E5 Layer2 末尾归一化 (容错 sum_individual > 1)
- E9 _trend 用 detrended residual std + enable 守卫 + 边界处理

**测试补强策略** (非平凡断言):
- 已知关系: 构造 `ic_mean = 0.05 + 0.3 * gpd_shape + noise`,验证 Layer 1 识别 gpd_shape 在 top 3
- 标准化范围: |β_std| ≤ 1 (相关系数有界性)
- 零权重零贡献: weight=0 → 贡献 ≈ 0
- BH 单调性: p_adjusted ≥ p_value (校正只会使 p 增大)
- 显著交互: 构造 `ic_mean = 2.0 * gpd × w_static` (bull regime),验证 Layer 3 识别显著

### v3.0.0 T1 指纹维度扩展至 21 维 (2026.07, 已实施)

> **状态**: 已实施, 974 passed + 6 skipped + 11 subtests passed (零回归, 比 v3.0.0 T4 的 934 多 40 个新测试)
> **文档**: [docs/EXECUTION_V3.0.0_T1.md](docs/EXECUTION_V3.0.0_T1.md) | [docs/ANALYSIS_V3.0.0.md](docs/ANALYSIS_V3.0.0.md)
> **基线**: 934 passed + 6 skipped (v3.0.0 T4) → 974 passed + 6 skipped (v3.0.0 T1, 含 11 subtests)
> **关系**: v3.0.0 远期 4 项任务 (T1-T4) 中 T1 (P1) + T3 (P2) + T4 (P0) 已完成; T2 (流式) 待启动

**3 阶段执行方案 (E1-E3)**:

| 阶段 | 任务 | 测试数 | 关键变更 |
|------|------|--------|---------|
| **E1** | 指纹核心扩展 (Red→Green→Review) | 32 | `FactorFingerprint` NamedTuple 13→21 维 (8 新字段默认 NaN), `FingerprintConfig` 8→14 字段, 8 新计算方法 (tail_dependence/gpd_shape POT-MLE/hill_estimator/regime_*/tail_regime_score), ADR-014 技术债清理 (statsmodels 顶部导入) |
| **E2** | 路由层接入 + 测试更新 | 8 | `PipelineV2Config` 新增 `enable_multi_dim_routing` (默认 False), `_get_multi_dim_pipeline_weights` 接入 transform + Step 4 T1 修正 (tail_severity/regime_instability), `_make_fp` 重构为 **kwargs 模式 |
| **E3** | 文档同步 + 全量回归 | 0 | ADR-024 写入 DECISIONS.md, CHANGELOG/CODE_WIKI/README 同步, verify_v3_0_0_t1_manual.py 8/8 手工校验, 全量回归 974 passed |

**1 项新 ADR**:
- **ADR-024**: 指纹维度扩展至 21 维 (扩展 ADR-019 内化模块的指纹定义)

**8 项关键设计决策**:
1. 默认关闭尾部依赖与体制转换 (`enable_tail_dependence=False` / `enable_regime_switching=False`), 显式 opt-in
2. POT-MLE 替代 Pickands 估计量 (`scipy.stats.genpareto.fit`), 对轻尾分布更稳健
3. regime_ic_diff 方案 C (一阶差分均值差), 不破坏 `extract_fingerprint` 签名
4. 路由接入加 `enable_multi_dim_routing` 开关 (默认 False, 向后兼容)
5. 不扩展 `AdaptiveFactorClassifier.classify` (仍仅用 ar1), 新维度仅作用于路由修正层
6. `_derive_tail_regime_score` M2 双分量加权 (tail_severity + regime_instability)
7. statsmodels 顶部导入 (ADR-014 技术债清理)
8. `_make_fp` 测试辅助重构为 `**kwargs` 模式 (21 维字段覆盖, 既有 12 测试向后兼容)

**学术依据**:
- Nelsen, R. B. (2006). *An Introduction to Copulas* (2nd ed.). Springer.
- Pickands, J. (1975). Statistical inference using extreme order statistics. *Annals of Statistics*, 3(1), 119-131.
- Hill, B. M. (1975). A simple general approach to inference about the tail of a distribution. *The Annals of Statistics*, 3(5), 1163-1174.
- Hamilton, J. D. (1989). A new approach to the economic analysis of nonstationary time series and the business cycle. *Econometrica*, 57(2), 357-384.

### v3.0.0 T4 KS 迁移检测 BH-FDR 替代 Bonferroni (2026.07, 已实施)

> **状态**: 已实施, 934 passed + 6 skipped + 11 subtests passed (零回归, 比 v2.6.0 的 918 多 16 个新测试)
> **文档**: [docs/EXECUTION_V3.0.0_T4.md](docs/EXECUTION_V3.0.0_T4.md) | [docs/ANALYSIS_V3.0.0.md](docs/ANALYSIS_V3.0.0.md)
> **基线**: 918 passed + 6 skipped (v2.6.0) → 934 passed + 6 skipped (v3.0.0 T4, 含 11 subtests)
> **关系**: v3.0.0 远期 4 项任务 (T1-T4) 中 T1 (P1) + T3 (P2) + T4 (P0) 已完成; T2 (流式) 待启动

**3 阶段执行方案 (E1-E3)**:

| 阶段 | 任务 | 测试数 | 关键变更 |
|------|------|--------|---------|
| **E1** | BH 核心实现 (Red→Green→Review) | 13 | `_ks_migration_significance` 新增 `correction_method` 参数 (默认 'benjamini_hochberg'), 三路径分流 (BH/Bonferroni/none), 字段隔离, ADR-002a 写入 DECISIONS.md |
| **E2** | 测试更新 | 3 | verify_fix1_manual.py 校验 3 改为 BH-FDR 公式校验, test_factor_significance_manual.py 新增 TestKSMigrationBHCorrection 类 |
| **E3** | 文档同步 + 全量回归 | 0 | CHANGELOG/CODE_WIKI/README 同步, verify_v3_0_0_t4_manual.py 8/8 手工校验, 全量回归 934 passed |

**1 项新 ADR**:
- **ADR-002a**: Benjamini-Hochberg FDR 替代 Bonferroni (supersede ADR-002 的校正方法, ADR-002 历史保留)

**5 项关键设计决策**:
1. 默认改 BH, 保留 Bonferroni 向后兼容 (`correction_method='bonferroni'` 显式 opt-in 旧路径)
2. 三路径字段隔离 (BH: min_p_value_adjusted/correction_method; Bonferroni: alpha_corrected/bonferroni_correction)
3. None 路径供研究/调试 (`correction_method='none'` 无校正, 直接 `min_p < alpha`)
4. 黄金参考: p=[0.01, 0.04, 0.03, 0.20, 0.50], K=5 → p_adj=[0.05, 0.0667, 0.0667, 0.25, 0.50]
5. 行为变化: BH 比 Bonferroni 宽松, 之前不显著的迁移现在可能变显著 (`is_sig` 可能 False→True)

**学术依据**:
- Benjamini, Y., & Hochberg, Y. (1995). Controlling the false discovery rate: a practical and powerful approach to multiple testing. *JRSS-B*, 57(1), 289-300.
- 与 `factor_significance.py` 的 BH 默认一致 (E7 已用 BH)

### v2.6.0 优化器与漂移检测增强 (2026.07, 已实施)

> **状态**: 已实施, 918 passed + 6 skipped + 11 subtests passed (零回归, 比 v2.5.0 的 860 多 58 个新测试)
> **文档**: [docs/EXECUTION_V2.6.0.md](docs/EXECUTION_V2.6.0.md) | [docs/ANALYSIS_V2.6.0.md](docs/ANALYSIS_V2.6.0.md)
> **基线**: 860 passed + 5 skipped (v2.5.0) → 918 passed + 6 skipped (v2.6.0, 含 11 subtests)

**9 阶段执行方案 (E1-E9)**:

| 阶段 | 任务 | 优先级 | 关键变更 |
|------|------|--------|---------|
| **E1** | P3-11' 文档状态修正 | P0 | DECISIONS.md P3-11 `[ ]` → `[x]` |
| **E2** | P3-10' migration_threshold 字段位置 + ADR-005 | P0 | optimizer.py:150-158 (`config.monitor` → `config`) |
| **E3** | P3-1' IC 时间加权 EWMA | P1 | factor_metrics.py `compute_ic_series` 添加 `weighting`/`halflife` |
| **E4** | P3-9' 目标函数对齐 ADR-004 (ADR-021) | P1 | `_health_penalty_proxy` (IC decay/hit_rate/ic_vol 三档) + fidelity 符号修正 |
| **E5** | P3-13 正交化参数纳入搜索空间 (ADR-022) | P1 | `DEFAULT_SEARCH_SPACE_ORTH` (orth_method/align_mode/ridge_lambda) |
| **E6** | P3-14 几何诊断纳入目标函数 | P2 | `OrthogonalizerAdapter.get_diagnostics()` + `_redundancy_penalty` (compute_vrr) |
| **E7** | P3-15 Layer 3 显著性最终验证 | P2 | `_validate_significance` (FactorSignificanceTest, 仅最终验证) |
| **E8** | P3-12' 阈值漂移监测 (ADR-023) | P2 | `backtest/threshold_drift_monitor.py` (ThresholdDriftMonitor, EWMA 衰减检测) |
| **E9** | 文档验证 + 全量回归 | P1 | verify_v2_6_0_manual.py 8 项手工校验 |

**3 项新 ADR**:
- **ADR-021**: 目标函数对齐 ADR-004 — health_penalty 代理指标方案 (IC decay/hit_rate/ic_vol 三档近似 health_score, 解决 HealthMonitorAdapter 时序依赖)
- **ADR-022**: 搜索空间扩展 — 正交化参数纳入 (`search_orth=False` 默认关闭, 启用后搜索 method/align/lambda 三维度, 不搜索 orth_enabled)
- **ADR-023**: 阈值漂移监测 — ThresholdDriftMonitor (EWMA 衰减检测, halflife=63, decay > 20% 触发 `needs_research`)

**6 项核心约束**:
1. 基线保护: 默认行为不变, 不影响 860 测试基线
2. ADR 契约对齐: ADR-004 (health_penalty) 改代码, ADR-005 (static/dynamic) 改 ADR
3. TDD 开发: 每阶段严格 Red-Green-Refactor, 含手工数值校验
4. 数值精度: 与独立 numpy/statsmodels 实现对比, 精度 < 1e-10
5. 无 look-ahead bias: 正交化参数搜索时必须在 CV fold 内部 fit (用 train 数据)
6. 计算成本控制: FactorSignificanceTest 仅用于最终验证, 不用于每 trial 评估

**学术依据修正** (v1.0 误引 → v1.1 修正):
- P3-1 IC 时间加权: Cohen-Coval-Pastor (2005) → Ferson-Siegel (2001)
- P3-12 阈值漂移: Hsu (2010) 误称 Bayesian → Sullivan-TW (1999) + McLean-Pontiff (2016)
- P3-11 参数重要性: 拆分为 Bergstra (2011) TPE + Hutter (2014) fANOVA

### v2.5.0 多因子正交化三层架构 (2026.07)

> **状态**: 已实施, 860 测试零回归 (比 v2.4.0 的 632 多 228 个)
> **文档**: [docs/EXECUTION_V2.5.0.md](docs/EXECUTION_V2.5.0.md) | [docs/ANALYSIS_V2.5.0.md](docs/ANALYSIS_V2.5.0.md)

**三层架构分离** (ADR-020):

| Layer | 职责 | 模块位置 | 监督性 |
|-------|------|---------|--------|
| **Layer 1** | per-factor 处理 (已有) | `pipelines_v2.py` | 无监督 |
| **Layer 2** | cross-factor 横截面正交化 (新增) | `modules/factor_orthogonalizer/` | 无监督 |
| **Layer 3** | target-aware 显著性检验 (新增) | `backtest/factor_significance.py` | 有监督 (需 Y) |

**Layer 2 核心算法** (5 种):
- **Symmetric (Löwdin)**: 默认主方法, VRR=1, 无顺序依赖
- **Ridge**: 病态矩阵兜底, λ 自适应 (Ledoit-Wolf 2004)
- **PCA**: 降维场景, center 参数兼容 Layer 1 标准化
- **Gram-Schmidt**: 顺序依赖场景, κ>100 启用 Kahan (1966) 二次投影
- **Cholesky**: 半正定保证场景

**Layer 3 显著性检验**:
- **双重 Lasso**: treatment 轮询模式, 每个因子独立当 treatment, 轮次顺序不影响结果
- **Elastic Net**: α/λ 网格搜索, 处理多因子共线性

**执行方案 v1.1 深化内容** (40 个子章节):
- O1.12 算法核心 (7): threshold_mode 三模式 / eigh-svd 选择 / fit_from_gram / dtype 强制
- O2.8 适配器层 (6): align_mode / NaN 处理 / post_transform_hooks 零开销 / W 缓存
- O3a.6 几何诊断 (5): VRR ddof / VIF 多方法 / 条件数分级 (Belsley-Kuh-Welsch 1980)
- O4.9 双重 Lasso (7): treatment 轮询 / 稳健标准误 / 多重检验校正
- O4.11 RollingOrthogonalizer (5): 增量 Gram 重置 / is_orthogonalized 标记 / warm-start LOBPCG
- O5.6 协同设计 (5): 数据流协议 / Neutralizer 顺序 / Grouped 缺失因子 / 冲突解决
- O6.7-O6.11 文档验证 (5): TDD 分阶段回归 (6 Stage) / 手工校验矩阵 (21 项) / 性能基准

**性能预期**: K=20 时 Symmetric fit < 0.5ms; 增量 Gram + warm-start 实现 42x 加速 (vs 全量重算)

**约束**: 正交化默认关闭 (`enabled=False`), 不影响 632 基线测试

**实施成果** (O1-O6 全部完成):
- **O1 算法核心**: 5 种正交化器 (Symmetric/Ridge/PCA/Gram-Schmidt/Cholesky) + fit_from_gram 接口 + dtype 强制 — 44 单元测试 + 15 手工校验
- **O2 适配器层**: OrthogonalizerAdapter + CrossSectionalOrthogonalizer + post_transform_hooks 半侵入式接入 + align_mode 三模式 — 22 单元测试 + 12 手工校验
- **O3a 几何诊断**: VRR/κ/VIF/正交性误差 + VIF 多方法 (lstsq/qr/pinv) + 条件数分级 (Belsley-Kuh-Welsch 1980) — 18 单元测试 + 24 手工校验
- **O3b Layer 3 检验**: 双重 Lasso (Belloni 2014 PDS) + treatment 轮询 + HC3 稳健标准误 + BH FDR 校正 — 17 单元测试 + 14 手工校验
- **O4 回测扩展**: RollingOrthogonalizer + ICChangeMonitor + 增量 Gram + is_orthogonalized 标记 — 11 单元测试 + 19 手工校验
- **O5 协同验证**: Grouped + TripleChain (Fingerprint/Decoupler/Orthogonalizer 三件套串联) — 15 单元测试 + 17 手工校验
- **O6 文档验证**: 版本号 8 处同步 + ADR-020 状态更新 + 全量回归 860 passed + 5 skipped + 手工校验 5/5 通过
- **技术债修复**: tests/manual/test_adapter_manual.py:test_disabled_adapter_no_import 添加 try/finally 恢复 sys.modules, 消除 class identity (is 检查) 失败的隐蔽污染

### v2.4.0 外部模块内化 (2026.07)

> **状态**: 已实施, 632 测试零回归

**5 个处理模块内化** (ADR-019):

| 模块 | 原外部路径 | 内化路径 | 依赖裁剪 |
|------|-----------|---------|---------|
| **factor_fingerprint** | Factor_Fingerprint/ | `modules/factor_fingerprint/` | — |
| **factor_decoupler** | Factor_Decoupler/ | `modules/factor_decoupler/` | — |
| **factor_adaptive_winsor** | Factor_AdaptiveWinsor/ | `modules/factor_adaptive_winsor/` | 仅迁移 core/ (最小子包化) |
| **factor_imputer** | Factor_Imputer_v2.0/ | `modules/factor_imputer/` | — |
| **factor_neutralizer** | Factor_Neutralizer_v2.0/ | `modules/factor_neutralizer/` | 去除 matplotlib/joblib/psutil/numba |

**关键决策**:
- **命名统一**: 小写蛇形, 移除 v2.0/v3.0 版本后缀 (版本信息留在模块内 `__version__`)
- **内化优于子包化** (ADR-019): 单仓库场景下独立性是虚假收益, 内化消除 importlib hack 与 sys.path 污染
- **保留外部数据边界**: Factor_DB 和 Factor_Trading 仍作为外部模块 (数据源)
- **CI 简化**: monorepo 模拟从 7 个外部模块缩减为 2 个

**5 阶段全量回归**: I1 (Fingerprint+Decoupler) → I2 (AdaptiveWinsor) → I3 (Imputer) → I4 (Neutralizer) → I5 (CI/文档清理), 全程 632 passed 零回归

### v2.3.0 CI 矩阵与双轨 CI (2026.07)

> **状态**: 已实施

**GitHub Actions 矩阵** (ADR-017):
- Python 3.10 / 3.11 / 3.12 × ubuntu-latest
- `fail-fast: false`: 一个版本失败不阻塞其他版本
- Windows 因 spawn 方法进程启动开销暂不纳入 (ADR-016)

**tox 双轨 CI**:
- 远程 (GitHub Actions): 保障推送质量
- 本地 (tox): 快速验证跨版本兼容性, 每 env 独立安装外部模块保证隔离性
- CI 配置文件脚本校验: 37/37 通过

**CI monorepo 模拟**: 外部模块通过 `git clone` 到父目录模拟本地结构, 目录名重命名匹配 pyproject.toml package-dir 映射

### v2.2.2 漂移检测与优化器改进（2026.07）

| 改进项 | 优先级 | 说明 | 测试 | 手工校验 |
|--------|--------|------|------|----------|
| **P0-1: 滚动窗口 KS** | P0 | 替代二分分割,滚动窗口 + p值过滤降低假阳性 | 15/15 ✅ | — |
| **P0-2: Pipeline-in-the-loop** | P0 | 优化器真正调用 Pipeline fit+transform,完整 8 参数映射 | 5/5 ✅ | — |
| **P1: per-factor min_dates** | P1 | Barra 41天 vs 日频 1212天自适应阈值 + reindex 对齐 | 7/7 ✅ | 8/8 ✅ |
| **P2-1: 三模式信号融合** | P2 | and/or/max 替代单一 AND 逻辑,解决漏报 | 11/11 ✅ | 12/12 ✅ |
| **P2-2: 优化器 CV 改进** | P2 | _cv_evaluate 接口重写,每 fold train fit/test transform 消除 look-ahead | 9/9 ✅ | 12/12 ✅ |
| **P3-2: 分组并行 A/B 实验** | P3 | 20 因子对比,保留方案 A (ADR-009) | — | 实验验证 |

**核心改进**:
- 漂移检测: 滚动窗口 KS + p值过滤 + 三模式融合 (and/or/max)
- 优化器: Pipeline-in-the-loop + CV 消除 look-ahead bias
- 数据适配: per-factor min_dates + reindex 对齐处理混合频率因子

**关键决策 (ADR-009)**: P3-2 分组并行 A/B 对比实验证明方案 B (统一日期范围) 不可行 — 不同频率因子的 fwd_returns 语义不同,统一到日频会改变 IC 含义。保留方案 A (按日期分组)。

**测试**: 612/612 全部通过,32/32 手工校验通过,回归测试无新增失败。

### v2.2.1 L2 磁盘缓存层（2026.07）

| 模块 | 优先级 | 说明 | 测试 |
|------|--------|------|------|
| **`cache_manager.py`** | P0 | L2 磁盘缓存基础设施,支持 DataFrame (.parquet) + ndarray (.npy) + .meta.json 元数据 | 34/34 ✅ |
| **`price_cache.py`** | P1 | 价格矩阵缓存,包装 PriceQuery.get_price_matrix() | 12/12 ✅ |
| **`factor_cache.py`** | P1 | 因子矩阵缓存,包装 FactorPivotAdapter.get_pivoted(),支持部分命中 | 12/12 ✅ |
| **`cached_data_loader.py`** | P2 | 统一入口,业务代码一处替换即可启用缓存 | 13/13 ✅ |
| **`fwd_returns_cache.py`** | P2 | 前向收益 ndarray 缓存,接受 compute_fn 按需计算 | 10/10 ✅ |
| **端到端集成测试** | P3 | 真实 DB 跑完整 Pipeline,验证缓存命中和结果一致性 | 4/4 ✅ |

**核心设计** (ADR-008):
- 三原则: P0 可调试性 > P1 正确性 > P2 性能
- 三层透明度: 日志 (HIT/MISS) + .meta.json 元数据 + 环境变量逃生舱 (`FACTOR_PIPELINE_CACHE=disabled`)
- 数据指纹校验 + 损坏自愈 + 双轴 freq 保真
- 数据加载阶段加速 4.36x (1.466s → 0.336s)

**使用方式**:
```python
from factor_pipeline.backtest.cached_data_loader import CachedDataLoader

# 一处替换,即可启用缓存
loader = CachedDataLoader(
    db_path="factor_db.duckdb",
    cache_dir="./cache",
    enabled=True,
)
factor_data = loader.get_pivoted_factors(["PE", "PB"], start_date, end_date)
price_data = loader.get_price_matrix(field="close", start_date, end_date)

# 调试时一键禁用
# export FACTOR_PIPELINE_CACHE=disabled
```

**测试**: 85/85 全部通过,回归测试无新增失败。

### v2.2.0 Backtest 集成（2026.07）

| 模块 | 优先级 | 说明 | 测试 |
|------|--------|------|------|
| **`factor_metrics.py`** | P1 | 因子级指标单一真相源，IC/ICIR/Decay/Turnover/LS/Spread 唯一权威 | 30/30 ✅ |
| **`data_bridge.py`** | P2 | Pipeline → DataLoaderV3 格式适配器，转置 (n_stocks, n_dates) → (n_dates, n_stocks) | 10/10 ✅ |
| **`engine.py`** | P3 | 因子回测引擎，改编自 `engine_v3_vector.py`，使用单一真相源 | 20/20 ✅ |
| **`health_bridge.py`** | P4 | 回测 → FactorHealthMonitor 适配器，不修改外部模块 | 13/13 ✅ |
| **`unified_drift.py`** | P5 | 双轨融合漂移判定：结构漂移 (Fingerprint) + 性能漂移 (Backtest) + 换手率漂移 | 13/13 ✅ |
| **`pipeline_integration.py`** | P6 | 端到端 Pipeline 集成运行器 + BacktestConfig 配置扩展 | 9/9 ✅ |

**核心设计**:
- 单一真相源：`factor_metrics.py` 唯一权威，避免重复计算
- 适配器模式：两个适配器隔离依赖，不改动外部模块
- 双轨融合：结构漂移 + 性能漂移，提升漂移检测可靠性
- importlib 绕过重依赖：解决 `core` 命名空间冲突

**测试**: 95/95 全部通过，回归测试无新增失败。

### v2.1.0 架构修复（2026.07）

| 修复项 | 优先级 | 说明 | 影响 |
|--------|--------|------|------|
| **概率加权软路由** | P0 | 硬路由 → 多管道加权混合，消除因子类型切换时的断崖效应 | 过渡平滑，无跳跃 |
| **数据驱动阈值校准** | P0 | `ThresholdCalibrator` 分位数法 + 市场预设，替代硬编码阈值 | 自适应数据分布 |
| **统一 `fit()` 中间数据** | P1 | 三条管道统一 `_intermediate_data` + `get_intermediate_data()` | 全流程可追溯 |
| **适配器回退 Warning** | P1 | 外部模块不可用时 `warnings.warn(UserWarning)` 替代静默失败 | 透明度提升 |
| **迁移权重融合** | P1 | `_merge_transition_weights()` 融合分类权重 + 指数衰减迁移权重 | 过渡期平滑 |
| **KS 迁移显著性检验** | P2 | `scipy.stats.ks_2samp` + BH-FDR 校正 (T4 v3.0.0, 默认; Bonferroni 向后兼容)，过滤噪声迁移 | 假阳性可控, 检测力提升 |
| **`importlib` 上下文管理器** | P2 | `_temp_sys_path` 替代 `sys.path.insert`，异常安全恢复 | 全局状态隔离 |

**测试**: 229 测试，222 通过，3 既有失败，无新增回归。

### v2.0.0 智能自适应流水线（2026.05）

| 新增特性 | 说明 | 影响 |
|---------|------|------|
| **因子指纹诊断层** | 21 维统计指标自动诊断因子时序/截面特征 (v3.0.0 T1 扩展) | 替代人工判断，客观分类 |
| **自适应因子分类** | 静态 / 动态 / 混合 三类自动分流 (v3.4.0 起降级为只读诊断, 不选执行路径) | 不同类型走不同处理流程 |
| **语义-统计融合** | 自然语言构造规则 + 统计指纹的贝叶斯融合 | 先验知识降低数据依赖 |
| **三重中性化** | 原始值中性化 → AR建模 → 残差中性化 | 解决传统方法内生性缺陷 |
| **GARCH 白化（可选）** | 对高自相关静态因子消除波动率聚集 | 默认关闭，显式启用 |
| **处理顺序调整** | 静态/混合因子：先中性化后标准化 | 符合 Barra/MSCI 最佳实践 |
| **持续迁移监测** | 因子风格漂移自动告警 | 生命周期管理 |
| **GarchWhiteningAdapter** | 新增适配器，复用现有 PipelineStep 模式 | 最小侵入式扩展 |

### v1.0 → v2.0 → v2.1 → v2.2 → v2.4.0 → v2.5.0 架构演进

```
v1.0: 单一固定流程
原始因子 → 插补 → 去极值 → 变换 → 标准化 → 中性化

v2.0: 智能自适应流程
原始因子 → 指纹提取 → 分类(语义+统计) → 分流处理 → 迁移监测
                ↓
        ┌───────┼───────┐
        ↓       ↓       ↓
    静态管道  动态管道  混合管道
    (高AR1)  (低AR1)  (中AR1)

v2.1: 概率加权软路由 + KS 统计过滤
原始因子 → 指纹提取 → 概率加权 → 多管道混合 → KS 验证 → 输出
                ↓
        权重: 0.70 static + 0.20 mixed + 0.10 dynamic → 加权融合

v2.2: 回测引擎集成 + 全链路闭环
原始因子 → Pipeline → 处理因子
                ↓
         DataBridge → Engine → HealthMonitor → UnifiedDrift
                ↓
         IC/ICIR/Decay/Turnover + 5维健康度 + 融合漂移判定

v2.2.2: 漂移检测与优化器改进
滚动KS + p值过滤 → 三模式融合 (and/or/max)
优化器: Pipeline-in-the-loop + CV train-fit/test-transform (无 look-ahead)
数据适配: per-factor min_dates + reindex 对齐 (Barra 41天 vs 日频 1212天)

v2.3.0: CI 矩阵 + 双轨 CI
GitHub Actions (Python 3.10/3.11/3.12 × ubuntu) + tox 本地跨版本验证

v2.4.0: 外部模块内化 (ADR-019)
5 个处理模块内化到 modules/: Fingerprint / Decoupler / AdaptiveWinsor / Imputer / Neutralizer
保留外部数据边界: Factor_DB / Factor_Trading
632 测试零回归, CI monorepo 模拟从 7 个外部模块缩减为 2 个

v2.5.0: 多因子正交化三层架构 (已实施)
Layer 1 (per-factor) → Layer 2 (cross-factor 正交化) → Layer 3 (target-aware 检验)
  对称正交化 (Löwdin) / Ridge / PCA / GS / Cholesky
  双重 Lasso (treatment 轮询) + Elastic Net
  默认 enabled=False, 不影响 632 基线
  860 测试零回归 (O1-O6 全部完成, 127 单元测试 + 101 手工校验)

v2.6.0: 优化器与漂移检测增强 (已实施)
  E1-E9 9 阶段 TDD (~58 新测试, 918 passed + 6 skipped)
  ADR-021 目标函数对齐 ADR-004 (health_penalty 代理方案 B)
  ADR-022 搜索空间扩展 (正交化参数, search_orth=False 默认)
  ADR-023 阈值漂移监测 (ThresholdDriftMonitor, EWMA 衰减检测)
  目标函数 6 项: IC - λ_vol·vol - λ_cov·cov - λ_fid·ks_distortion
                - λ_health·health - λ_red·redundancy
  Layer 3 显著性验证 (Belloni 2014 PDS Lasso + HC3 + BH)

v3.0.0 T4: KS 迁移检测 BH-FDR 替代 Bonferroni (已实施)
  E1-E3 3 阶段 TDD (+16 新测试, 934 passed + 6 skipped)
  ADR-002a supersede ADR-002 校正方法 (Bonferroni → BH-FDR 默认)
  _ks_migration_significance 三路径分流 (BH/Bonferroni/none)
  字段隔离 + 向后兼容 + 黄金参考校验
  Benjamini-Hochberg (1995) FDR 控制, 检测力提升
  v3.0.0 远期 4 项任务 (T1-T4) 中 T4 (P0) 已完成

v3.0.0 T1: 指纹维度扩展至 21 维 (已实施)
  E1-E3 3 阶段 TDD (+40 新测试, 974 passed + 6 skipped + 11 subtests)
  ADR-024 扩展 ADR-019 内化模块的指纹定义 (13 维 → 21 维)
  FactorFingerprint NamedTuple + FingerprintConfig 8→14 字段
  8 新计算方法: tail_dependence/gpd_shape (POT-MLE)/hill_estimator/regime_*/tail_regime_score
  _get_multi_dim_pipeline_weights 接入 transform + enable_multi_dim_routing 开关 (默认 False)
  ADR-014 技术债清理 (statsmodels 顶部导入)
  Nelsen (2006) / Pickands (1975) / Hill (1975) / Hamilton (1989) 学术依据
  v3.0.0 远期 4 项任务 (T1-T4) 中 T1 (P1) + T4 (P0) 已完成
```

---

## 架构设计

```
┌─────────────────────────────────────────────────────────────────┐
│              FactorProcessingPipelineV2                          │
│                 (智能编排层 Orchestrator)                         │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │              前置智能层 (Intelligence Layer)              │   │
│  │  ┌─────────────┐  ┌─────────────┐  ┌─────────────────┐ │   │
│  │  │  Fingerprint│  │  Classifier │  │Semantic-Statistical│ │   │
│  │  │  Extractor  │  │  (AR1-based)│  │    Fusion         │ │   │
│  │  └──────┬──────┘  └──────┬──────┘  └─────────────────┘ │   │
│  │         └─────────────────┘                              │   │
│  └─────────────────────────────────────────────────────────┘   │
│                              ↓                                  │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │              类型路由层 (Type Router)                     │   │
│  │         STATIC    DYNAMIC    MIXED                       │   │
│  │            ↓         ↓         ↓                         │   │
│  └─────────────────────────────────────────────────────────┘   │
│                              ↓                                  │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │              差异化处理层 (Processing Layer)              │   │
│  │  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐    │   │
│  │  │StaticPipeline│  │DynamicPipeline│  │MixedPipeline│    │   │
│  │  │  非线性变换   │  │ 三重中性化   │  │ 条件性变换   │    │   │
│  │  │  可选GARCH   │  │ AR解耦       │  │ 温和缩尾     │    │   │
│  │  │  中性化→标准化│  │ 标准化       │  │ 中性化→标准化│    │   │
│  │  └─────────────┘  └─────────────┘  └─────────────┘    │   │
│  └─────────────────────────────────────────────────────────┘   │
│                              ↓                                  │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │              持续监测层 (Monitoring Layer)                │   │
│  │         FactorFingerprintMonitor                         │   │
│  │         - 类型迁移检测                                    │   │
│  │         - 风格漂移告警                                    │   │
│  └─────────────────────────────────────────────────────────┘   │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

### 四大核心组件

| 组件 | 职责 | 独特价值 |
|------|------|---------|
| **PipelineOrderValidator** | 校验处理步骤顺序 | 开源社区完全空白领域 |
| **Adapter Layer** | 统一模块接口 | sklearn-style 封装 |
| **FactorFingerprint** | 21维因子诊断 | 从经验判断到数据驱动 |
| **SemanticStatisticalFusion** | 语义+统计融合分类 | 先验引导，后验校准 |

---

## 模块组成

### 子模块 1: Factor Imputer v2.0

| 属性 | 详情 |
|------|------|
| **主题风格** | OpenClaw (蓝紫) |
| **核心类** | `HierarchicalImputer` |
| **插补策略** | 5种：截面均值/时序前向/面板分层/ML高级/因子专属 |
| **缺失检测** | MCAR/MAR/MNAR 类型识别 + 缺失模式分析 |
| **特色** | Lookahead-Free 设计，向量化执行 |

### 子模块 2: Factor AdaptiveWinsor v2.0

| 属性 | 详情 |
|------|------|
| **主题风格** | CLI Arcade (绿色) |
| **核心类** | `SmartOutlierDetector` / `AdaptiveTransformer` / `AdaptiveStandardizer` |
| **去极值方法** | 6种自动选择：分位数/Z-score/MAD/IQR/自适应/Sigmoid |
| **变换方法** | Box-Cox / Yeo-Johnson / 分位数变换，自适应选择 |
| **标准化** | Z-score / Rank / MinMax / Robust，统计量投票 |

### 子模块 3: Factor Neutralizer v2.0

| 属性 | 详情 |
|------|------|
| **主题风格** | Synthwave (粉橙日落) |
| **核心类** | `FactorNeutralizer` |
| **中性化类型** | 行业中性化 / 市值中性化 / 指数中性化 |
| **回归方法** | OLS / WLS / Ridge，截面回归残差提取 |

### 新增子模块 4: Factor_Fingerprint

| 属性 | 详情 |
|------|------|
| **核心类** | `FactorFingerprinter` / `AdaptiveFactorClassifier` / `SemanticStatisticalFusion` |
| **指纹维度** | 21 维 (v3.0.0 T1 扩展: 原 13 维 + 尾部依赖/体制转换 8 维) |
| **分类方法** | AR(1)阈值法 + 贝叶斯融合（支持语义先验） |
| **监测功能** | 类型迁移检测、风格漂移告警 |

### 新增子模块 5: Factor_Decoupler

| 属性 | 详情 |
|------|------|
| **核心类** | `CompositeDecoupler` / `AROrderSelector` / `DualNeutralizer` |
| **解耦方法** | AR模型 / 一阶差分 / HP滤波 / 自动选择 |
| **双重中性化** | 原始值中性化 → AR建模 → 残差中性化 |
| **学术依据** | Hausman (1978) 内生性理论 |

### 新增子模块 6: Factor_Health (Layer 3)

| 属性 | 详情 |
|------|------|
| **核心类** | `PremiumEstimator` / `BreakpointDetector` / `FactorHealthDiagnoser` |
| **溢价估计** | Fama-MacBeth 逐期截面 β_t + Epanechnikov 核平滑 λ̂(t); 可选 Newey-West HAC 标准误 |
| **断点检测** | 单断点 sup-F (Andrews 1993) 默认; 多断点 `detect_multiple` (Bai-Perron 1998 DP + BIC/LWZ) opt-in; NaN 间隙守卫 (ADR-048) |
| **诊断标签** | ES / TD / ES+TD / stable / suspect → pricing / recalibrate / monitor / review / suspect |
| **学术依据** | Fama-MacBeth (1973) / Andrews (1993) / Bai-Perron (1998, 2003) / Yao (1988) |

---

## 三条差异化管道

> **v3.4.0 起 (ADR-042)**: 三路指纹路由已退役, 统一横截面秩管道 (imputer → 1%/99% 缩尾 → 中性化 → rank→normal → z-score) 为默认执行路径; 指纹分类降级为只读诊断。以下管道形态为历史记录, 其中 Dynamic 仅作为 `dynamic_ab` 实验臂保留。

### 管道 1: StaticFactorPipeline（静态因子）

**适用条件**: `ar1_median > 0.80` 且 `rank_autocorr > 0.70`
**典型代表**: 市净率(PB)、市盈率(PE)、股息率

```
原始因子
    ↓
缺失值插补 (Imputation)
    ↓
去极值 (Outlier Detection)
    ↓
自适应非线性变换 (Transformation)
    ↓
[可选] GARCH白化 (GarchWhiteningAdapter)  ← 默认关闭
    ↓
中性化 (Neutralization)                      ← v2.0调整：先中性化
    ↓
标准化 (Standardization)                     ← v2.0调整：后标准化
    ↓
处理完成
```

**为何这样处理**:
- 静态因子的价值在截面排序，非线性变换可有效驯服厚尾和偏态
- 高自相关性意味着 GARCH 预白化可能有必要（消除波动率聚集）
- **v2.0 调整**: 先中性化后标准化，符合 Barra/MSCI 最佳实践

**GARCH 白化启用方式**:
```python
pipeline = StaticFactorPipeline(
    neutralizer_params={'industry_data': industry_series},
    enable_garch=True,  # 显式启用
    garch_params={'p': 1, 'q': 1, 'vol': 'Garch', 'min_obs': 50}
)
```

---

### 管道 2: DynamicFactorPipeline（动态因子）

**适用条件**: `ar1_median < 0.40`
**典型代表**: 短期反转、换手率变化、波动率变化

```
原始因子
    ↓
缺失值插补 (Imputation)
    ↓
原始值双重中性化 (Dual Neutralization Stage 1)
    ↓
AR建模 → 残差提取 (AR Decoupling)
    ↓
残差中性化 (Dual Neutralization Stage 2)
    ↓
标准化 (Standardization)
    ↓
处理完成
```

**为何这样处理**:
- 动态因子的价值在时序变化，**禁止非线性变换**以保护时序信号
- 中性化必须在原始值阶段进行以剥离内生性暴露（第一重中性化）
- AR 建模后再进行第二重中性化以剥离残差中的行业/市值暴露
- **绝对禁止 GARCH 白化**，因为已接近白噪声的序列再做波动率标准化会引入新噪声

---

### 管道 3: MixedFactorPipeline（混合因子）

**适用条件**: `0.40 <= ar1_median <= 0.80`
**典型代表**: 1个月动量、3个月动量

```
原始因子
    ↓
缺失值插补 (Imputation)
    ↓
温和去极值 (3σ缩尾)
    ↓
[条件性] 非线性变换 (Conditional Transformation)
    ↓
中性化 (Neutralization)                      ← v2.0调整：先中性化
    ↓
标准化 (Standardization)                     ← v2.0调整：后标准化
    ↓
处理完成
```

**为何这样处理**:
- 这类因子介于两者之间，最保守的策略是降级处理
- 只做温和缩尾和中性化，条件性做非线性变换（根据偏度/峰度阈值判断）
- 宁可保留一些原始噪声，也不冒险破坏其信号结构

---

## 处理顺序校验

### 校验规则（学术级）

```python
DEPENDENCIES = {
    OUTLIER_DETECTION: [IMPUTATION],
    TRANSFORMATION:    [IMPUTATION, OUTLIER_DETECTION],
    STANDARDIZATION:   [IMPUTATION, OUTLIER_DETECTION],
    NEUTRALIZATION:    [IMPUTATION],
}
```

| 规则 | 原因 |
|------|------|
| **IMPUTATION 必须在第一步** | 去极值的统计量（MAD/分位数）需要完整数据 |
| **OUTLIER 必须在 TRANSFORM 之前** | 极值会严重扭曲变换参数估计 |
| **OUTLIER 必须在 STANDARDIZE 之前** | 极值会显著影响标准化后的分布 |
| **NEUTRALIZATION 顺序因类型而异** | 静态/混合：先中性化后标准化；动态：中性化在 AR 之前 |

### v2.0 顺序调整说明

**v1.0 顺序**（所有因子统一）:
```
插补 → 去极值 → 变换 → 标准化 → 中性化
```

**v2.0 顺序**（因类型而异）:
```
静态/混合: 插补 → 去极值 → 变换 → 中性化 → 标准化
动态:      插补 → 中性化 → AR建模 → 残差中性化 → 标准化
```

**调整原因**:
- 静态因子的标准化应基于中性化后的残差，避免行业/市值暴露影响标准化基准
- 动态因子的中性化必须在 AR 建模之前，以控制内生性（Hausman, 1978）

---

## 与开源社区对比

### 主流量化框架分析

| 项目 | Stars | 数据处理覆盖 | 因子分类 | 顺序校验 | 语义融合 | 活跃度 |
|------|-------|-------------|---------|---------|---------|--------|
| **Microsoft Qlib** | 29.2k | ⭐⭐⭐⭐⭐ | ❌ 无 | ❌ 无 | ❌ 无 | 极高 |
| **Quantopian Alphalens** | 3.8k | ⭐⭐ | ❌ 无 | ❌ 无 | ❌ 无 | 停滞 |
| **Zipline** | 17k | ⭐⭐ | ❌ 无 | ❌ 无 | ❌ 无 | 停滞 |
| **本 Pipeline v2.0** | - | ⭐⭐⭐⭐⭐ | ✅ **独有** | ✅ **独有** | ✅ **独有** | 活跃 |

### 功能深度对比

| 功能 | 本 Pipeline v2.0 | Qlib | Alphalens |
|------|-----------------|------|-----------|
| 缺失值插补 | ✅ 5策略分层智能插补 | ⚠️ 简单填充/删除 | ❌ 无 |
| 自适应去极值 | ✅ 6方法智能选择 | ⚠️ 仅Tanh压缩 | ❌ 无 |
| 分布变换 | ✅ 自适应Box-Cox/YJ | ❌ 无 | ❌ 无 |
| 标准化 | ✅ 统计量投票选择 | ✅ Z-score/Rank | ❌ 无 |
| 中性化 | ✅ 行业/市值/指数 | ❌ 无 | ❌ 无 |
| **因子指纹分类** | ✅ **21维诊断+自适应分类** | ❌ 无 | ❌ 无 |
| **语义-统计融合** | ✅ **先验引导+后验校准** | ❌ 无 | ❌ 无 |
| **三重中性化** | ✅ **原始值→残差双重** | ❌ 无 | ❌ 无 |
| **GARCH白化** | ✅ **可选预白化** | ❌ 无 | ❌ 无 |
| **顺序校验** | ✅ **学术级校验器** | ❌ 无 | ❌ 无 |
| **迁移监测** | ✅ **风格漂移检测** | ❌ 无 | ❌ 无 |

### 核心边际贡献

1. **因子指纹诊断系统** — 开源社区完全空白，将因子分类从经验判断提升为数据驱动
2. **语义-统计融合** — 引入自然语言构造规则作为先验，降低数据依赖和过拟合风险
3. **三重中性化** — 解决传统单一中性化的内生性缺陷（Hausman, 1978）
4. **处理顺序自适应** — 不同类型因子走不同流程，而非一刀切
5. **GARCH 白化选项** — 为高自相关静态因子提供波动率聚集消除能力

---

## 快速开始

### 方式 1: v2.0 智能流水线（推荐）

```python
from factor_pipeline.pipelines_v2 import FactorProcessingPipelineV2, PipelineV2Config
from Factor_Fingerprint import FingerprintConfig, ClassificationConfig, MonitorConfig

# 配置
config = PipelineV2Config(
    fingerprint=FingerprintConfig(min_window=24),
    classification=ClassificationConfig(),
    monitor=MonitorConfig(),
    dynamic_decorrelation_strength=1.0,
    dynamic_max_ar_order=5,
    dynamic_ar_criterion='aic',
    static_enable_garch=False,  # 默认关闭，需要时启用
)

# 创建流水线
pipeline = FactorProcessingPipelineV2(config)

# 拟合（支持语义描述）
descriptions = {
    'pb_factor': '市净率因子，基于最新财报账面价值除以总市值',
    'reversal_factor': '过去1个月日收益率的相反数',
    'momentum_factor': '过去12个月扣除最近1个月后的累积收益率',
}

pipeline.fit(
    factor_data={'pb_factor': pb_df, 'reversal_factor': rev_df, 'momentum_factor': mom_df},
    industry_data=industry_series,
    descriptions=descriptions,  # 可选：启用语义-统计融合
)

# 变换
results = pipeline.transform(factor_data)

# 查看分类结果
print(pipeline.get_classification_summary())

# 检查迁移
alerts = pipeline.check_migrations(factor_data)
```

### 方式 2: 单独使用三条管道

```python
from factor_pipeline.pipelines_v2 import (
    StaticFactorPipeline, DynamicFactorPipeline, MixedFactorPipeline
)

# 静态因子管道（可选启用 GARCH）
static_pipe = StaticFactorPipeline(
    neutralizer_params={'industry_data': industry_series},
    enable_garch=True,  # 显式启用 GARCH 白化
    garch_params={'p': 1, 'q': 1, 'min_obs': 50}
)
result = static_pipe.fit_transform(pb_data)

# 动态因子管道（三重中性化）
dynamic_pipe = DynamicFactorPipeline(
    decorrelation_strength=1.0,
    max_ar_order=5,
    ar_criterion='aic',
    neutralizer_params={'industry_data': industry_series}
)
result = dynamic_pipe.fit_transform(reversal_data)

# 混合因子管道
mixed_pipe = MixedFactorPipeline(
    conditional_transform=True,
    skew_threshold=2.0,
    kurt_threshold=5.0,
    neutralizer_params={'industry_data': industry_series}
)
result = mixed_pipe.fit_transform(momentum_data)
```

### 方式 3: v1.0 兼容模式（固定五步法）

```python
from factor_pipeline import FactorProcessingPipeline

# 创建默认流水线
pipeline = FactorProcessingPipeline.default_pipeline()
result = pipeline.fit_transform(factor_data)
```

### 方式 4: Backtest 回测引擎 (v2.2.0 新增)

```python
from factor_pipeline.backtest import (
    FactorBacktestEngine, DataBridge, HealthMonitorAdapter,
    UnifiedDriftReporter, PipelineBacktestRunner
)
from factor_pipeline.config_v2 import PipelineV2ConfigUnified, BacktestConfig

# 配置
config = PipelineV2ConfigUnified(
    backtest=BacktestConfig(
        ic_method="rank",
        top_n=0.2,
        enable_drift_detection=True,
        enable_health_check=True,
    )
)

# 端到端运行
runner = PipelineBacktestRunner(config)
results = runner.run(factor_data, price_data, factor_names=["pb_factor", "reversal"])
print(runner.summary())

# 单独使用回测引擎
engine = FactorBacktestEngine(dataloader)
engine.run()
print(engine.summary())  # IC/ICIR/Decay/HitRate/Turnover/LS/Spread

# 健康度评估
adapter = HealthMonitorAdapter()
report = adapter.build_report_from_engine(engine, "pb_factor")
print(report.health_score)  # 0-100 综合健康分

# 漂移检测
drift = UnifiedDriftReporter()
result = drift.evaluate_from_engine(engine, "pb_factor", historical_data)
print(result.level)  # stable / warning / drift_detected / severe_drift
```

---

## 配置说明

### PipelineV2Config 完整配置

```python
@dataclass
class PipelineV2Config:
    fingerprint: FingerprintConfig = field(default_factory=FingerprintConfig)
    classification: ClassificationConfig = field(default_factory=ClassificationConfig)
    monitor: MonitorConfig = field(default_factory=MonitorConfig)
    
    # 动态因子解耦参数
    dynamic_decorrelation_strength: float = 1.0   # AR残差提取强度 [0, 1]
    dynamic_max_ar_order: int = 5                  # 最大AR阶数
    dynamic_ar_criterion: str = 'aic'              # 阶数选择准则: aic/bic/hqic
    
    # 混合因子参数
    mixed_conditional_transform: bool = True       # 是否条件性变换
    mixed_skew_threshold: float = 2.0              # 偏度阈值
    mixed_kurt_threshold: float = 5.0              # 峰度阈值
    
    # 静态因子 GARCH 参数（默认关闭）
    static_enable_garch: bool = False              # 是否启用 GARCH 白化
    static_garch_p: int = 1                        # GARCH p 阶
    static_garch_q: int = 1                        # GARCH q 阶
    static_garch_vol: str = 'Garch'                # 波动率模型
    static_garch_min_obs: int = 50                 # 最小观测数
```

---

## API 参考

### FactorProcessingPipelineV2

| 方法 | 说明 |
|------|------|
| `fit(factor_data, industry_data, descriptions)` | 拟合整个流水线（含指纹提取、分类、管道初始化） |
| `transform(factor_data)` | 应用流水线变换 |
| `fit_transform(factor_data, industry_data)` | 拟合并变换 |
| `get_classification_summary()` | 获取分类汇总表 |
| `get_fingerprint_summary()` | 获取指纹汇总表 |
| `check_migrations(factor_data)` | 检查因子类型迁移 |
| `get_execution_summary()` | 获取执行摘要 |

### StaticFactorPipeline

| 方法 | 说明 |
|------|------|
| `fit(X, **kwargs)` | 拟合管道（插补→去极值→变换→[GARCH]→中性化→标准化） |
| `transform(X)` | 应用管道变换 |
| `fit_transform(X)` | 拟合并变换 |

### DynamicFactorPipeline

| 方法 | 说明 |
|------|------|
| `fit(X, **kwargs)` | 拟合管道（插补→三重中性化→标准化） |
| `transform(X)` | 应用管道变换 |
| `fit_transform(X)` | 拟合并变换 |
| `get_decoupling_summary()` | 获取解耦摘要（含AR模型信息） |

### BreakpointDetector

| 方法 | 说明 |
|------|------|
| `detect(lambda_hat)` | 单断点网格 sup-F (Andrews 1993); 返回 `has_breakpoint` / `breakpoint_idx` / `chow_max_stat` / `critical` 等 |
| `detect_multiple(lambda_hat, m_max=5)` | Bai-Perron 多断点: DP 全局最小 SSR + BIC 主 / LWZ 对照选段数; 18 键输出 (`breakpoints` / `segment_means` / `segment_bounds` / `n_gaps` / `max_gap_run` / `breakpoints_gap_missing` 等); T<30 退化 |

### FactorHealthDiagnoser

| 参数 / 方法 | 说明 | 默认 |
|------|------|------|
| `diagnose(factor, forward_returns, return_type, breakpoint_mode, m_max)` | 完整诊断: 溢价估计 → 断点 → 衰减 → 综合标签 | `breakpoint_mode='single'`, `m_max=5` |
| `breakpoint_mode='multiple'` | opt-in 多断点分段; 存在性仍由 sup-F 确认 (`breakpoint_confirmed`), 未确认但材料 → `suspect`; 边界跨间隙 → `breakpoint_gap_risk` 并降级 | — |
| `multi_break_shift_threshold` | 未确认多断点的材料性阈值 (`max|Δ段均值| / sd_within`) | 1.0 |
| `multi_break_gap_min_run` | 边界跨越缺失期数达到该值才触发间隙守卫 | 2 |

### GarchWhiteningAdapter

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `p` | ARCH 阶数 | 1 |
| `q` | GARCH 阶数 | 1 |
| `vol` | 波动率模型 | 'Garch' |
| `min_obs` | 最小观测数 | 50 |

---

## 文件结构

```
factor_pipeline/
├── __init__.py                 # 包入口
├── config.py                   # v1.0 配置管理 (StepType, PipelineConfig)
├── config_v2.py                # v2.0 Pydantic 配置管理 (PipelineV2ConfigUnified)
├── adapters/                   # 统一适配器层 (base/imputer/processing/neutralizer/garch/orthogonalizer)
│   ├── PipelineStep            # 抽象基类
│   ├── ImputerAdapter          # 插补适配器 (REQUIRED)
│   ├── ProcessingAdapter       # 处理适配器 (去极值/变换/标准化, REQUIRED)
│   ├── NeutralizerAdapter      # 中性化适配器 (REQUIRED, ADR-018 fit/transform 语义一致)
│   └── GarchWhiteningAdapter   # GARCH 白化适配器 (OPTIONAL, arch 依赖)
├── pipeline.py                 # v1.0 核心流水线 + 顺序校验器
├── pipelines_v2.py             # v2.0 智能流水线 (v3.4.0 起: 统一横截面秩管道 + 指纹只读诊断)
├── optimizer.py                # v2.2.1 优化器 (Pipeline-in-the-loop + CV)
├── dag.py                      # 有向无环图依赖管理
├── cache.py                    # 中间结果缓存
├── reporting.py                # 执行报告生成
├── performance.py              # 性能优化工具
├── exceptions.py               # 自定义异常体系
├── domain_types.py             # 核心类型系统
├── pyproject.toml              # 项目配置 (flat-layout, where=[".."])
├── tox.ini                     # 双轨 CI 本地配置 (ADR-017)
├── .github/workflows/ci.yml    # GitHub Actions CI 矩阵
├── docs/                       # 文档目录
│   ├── EXECUTION_V2.5.0.md     # v2.5.0 执行方案 v1.1 (40 深化子章节)
│   ├── ANALYSIS_V2.5.0.md      # v2.5.0 方案分析报告
│   ├── EXECUTION_V2.4.0.md     # v2.4.0 执行记录
│   ├── KABC_paper_draft.md     # KABC 论文草稿
│   └── ...                     # 其他分析文档
├── backtest/                   # 回测引擎模块 (v2.2.0, ADR-007)
│   ├── factor_metrics.py       # 因子级指标单一真相源 (IC/ICIR/Decay/Turnover)
│   ├── data_bridge.py          # Pipeline → DataLoaderV3 适配器
│   ├── engine.py               # 因子回测引擎
│   ├── health_bridge.py        # 回测 → FactorHealthMonitor 适配器
│   ├── unified_drift.py        # 双轨融合漂移判定 (滚动 KS + EWMA)
│   ├── pipeline_integration.py # 端到端 Pipeline 集成
│   ├── cache_manager.py        # L2 磁盘缓存基础设施 (ADR-008)
│   ├── cached_data_loader.py   # 缓存统一入口
│   ├── factor_cache.py         # 因子矩阵缓存 (部分命中)
│   ├── price_cache.py          # 价格矩阵缓存
│   ├── fwd_returns_cache.py    # 前向收益缓存
│   ├── factor_pivot.py         # DuckDB PIVOT 因子宽表转换
│   ├── parallel_runner.py      # 多因子进程并行 (按日期分组)
│   └── __init__.py             # 26 个公开 API 导出
├── modules/                    # 内化处理模块 (v2.4.0, ADR-019)
│   ├── factor_fingerprint/     # 因子指纹 (21维统计指标)
│   ├── factor_decoupler/       # 时序解耦 (AR 建模 + 残差中性化)
│   ├── factor_adaptive_winsor/ # 自适应缩尾 (仅 core/ 最小子包化)
│   ├── factor_imputer/         # 因子插补 (无前瞻偏差)
│   └── factor_neutralizer/     # 因子中性化 (38 方法, 仅内化类不实例化)
├── scripts/                    # 辅助脚本
│   ├── check_trading_v3.py
│   ├── verify_p3_manual.py
│   └── verify_td1_manual.py
├── tests/                      # 测试目录 (632+ 测试)
│   ├── unit/                   # 单元测试
│   ├── test_backtest/          # 回测模块测试
│   ├── test_fix1-7_*.py        # v2.2.2 代码质量修复测试
│   ├── test_p0-p3_*.py         # v2.1/v2.2 改进测试
│   └── verify_*_manual.py      # 手工数值校验脚本
└── README.md                   # 本文档
```

---

## 技术特性

- **sklearn-style 接口**: 统一的 `fit/transform/fit_transform` 模式
- **配置化流程**: 支持 JSON/YAML/字典配置
- **严格顺序校验**: 基于学术规则的自动化校验
- **中间状态追踪**: 每步的输入/输出形状、缺失率、统计量
- **错误拦截**: 错误顺序在初始化阶段即被拦截
- **回退机制**: 子模块缺失时自动降级为简单实现
- **语义融合**: 支持自然语言描述作为分类先验
- **迁移监测**: 因子风格漂移自动检测与告警
- **GARCH 白化**: 可选的波动率聚集消除（默认关闭）

---

## 版本信息

- **Pipeline 版本**: v3.9.4 (批次 A 口径收口包 — 审计遗留修复 F-1~F-6 + 覆盖度交集口径 `|M∩U|/|U|` + `ratio_raw` 披露 + 强制放行留痕; alpha 衰减模型选择 — 非参累计乘子 + 单参数累计比 φ + 形成期 bootstrap + 默认路径零改动; 校准读数口径一致性修复 + 真实分钟面板编排接线 + 执行/容量证据层; v3.6.0 治理底座 P0 四件套 + 研究入口契约, ADR-050~054; 含 v3.5.3 sup-F AR(1) sieve bootstrap, ADR-049; v3.5.2 NaN 间隙守卫 ADR-048; v3.5.1 多断点接入诊断 + 两级门控, ADR-047; v3.5.0 多断点支持 Bai-Perron + Stata 46/46 对拍, ADR-046; v3.4.x: 统一横截面秩管道 / 非生产解耦器弃用 / 断点监控节拍器 / Dynamic 组件可分离 / 消融收口 / 短样本断点退化, ADR-042–045)
- **内化模块**: factor_fingerprint / factor_decoupler / factor_adaptive_winsor / factor_imputer / factor_neutralizer / factor_orthogonalizer / factor_health (v2.4.0 ADR-019 + v2.5.0 ADR-020 + v3.3.0 ADR-028)
- **外部数据边界**: Factor_DB / Factor_Trading (DataLoaderV3)
- **测试基线**: **全量回归 2065 passed / 15 skipped / 0 failed** (850.84s, 2026-11-20, v3.9.4；v3.9.3 基线 2057 + 本批新增 8 例 T394-1~8；运行期条目 2080，静态 `--collect-only` 显示 2073，差异 7 已登记为观察项；历史基线见 CHANGELOG); 外部数据测试默认跳过 — `tests/test_backtest/test_p0_duckdb_pivot.py` 需 `RUN_DUCKDB_INTEGRATION=1` 且 DB 非空, `tests/verify_integration_real_data.py` 为手动运行脚本; 版本统一 7 passed + 手工 6/6; 性能预算 3/8 达标（P2 性能债：White/SPA >300s、record 10k 4.44s 等，见 ADD 审计 Phase 7）
- **CI 矩阵**: Python 3.10/3.11/3.12 × ubuntu-latest (ADR-017)
- **构建日期**: 2026.11.20 (v3.9.4 批次 A 口径收口包)
- **状态**: STABLE (v3.9.4, 10 步 spec 工作流 T1 + `spec/` 四件套)

### 版本历史

| 版本 | 日期 | 主要更新 |
|------|------|---------|
| v1.0.0 | 2026.05.12 | 初始版本：统一编排层 + 顺序校验 |
| v2.0.0 | 2026.05.17 | 智能版本：指纹诊断 + 自适应分类 + 语义融合 + 三重中性化 + GARCH白化 |
| v2.1.0 | 2026.07.01 | 架构修复：软路由 + 阈值校准 + 统一 fit() + 适配器 Warning + KS 显著性 + importlib 重构 |
| v2.2.0 | 2026.07.01 | Backtest 集成：回测引擎 (95/95) + 双轨漂移融合 + HealthMonitor 适配器 + BacktestConfig |
| v2.2.1 | 2026.07.01 | 漂移检测改进 + L2 缓存层 (ADR-008, 4.36x 加速) + 优化器 Pipeline-in-the-loop + CV 消除 look-ahead |
| v2.2.2 | 2026.07.02 | 代码质量修复 7 项 (self.factors bug / 配置统一 / 版本号统一 / backtest 导出 / core 命名空间隔离 / 硬编码路径配置化) |
| v2.3.0 | 2026.07.02 | CI 矩阵 (Python 3.10/3.11/3.12 × ubuntu, ADR-017) + tox 双轨 CI + CI 配置脚本校验 (37/37) |
| v2.4.0 | 2026.07.03 | 外部模块内化 (5 模块 → modules/, ADR-019) + 命名统一小写蛇形 + 依赖裁剪 + 632 测试零回归 |
| v2.5.0 | 2026.07.03 | 多因子正交化三层架构 (ADR-020, O1-O6 全部完成): Layer 2 横截面正交化 (5 种算法) + Layer 3 双重 Lasso 检验 + 滚动/分组/三件套, 860 passed + 5 skipped |
| v2.6.0 | 2026.07.04 | 优化器与漂移检测增强 (ADR-021/022/023, E1-E9 全部完成): 目标函数对齐 ADR-004 (6 项 IC-vol-cov-ks-health-redundancy) + 正交化参数搜索空间 + Layer 3 显著性验证 (Belloni 2014 PDS) + ThresholdDriftMonitor (EWMA 衰减检测), 918 passed + 6 skipped + 11 subtests |
| v3.0.0 T4 | 2026.07.04 | KS 迁移检测 BH-FDR 替代 Bonferroni (ADR-002a, E1-E3 全部完成): `_ks_migration_significance` 三路径分流 (BH/Bonferroni/none, 默认 BH) + 字段隔离 + 向后兼容 + 黄金参考校验, Benjamini-Hochberg (1995) FDR 控制, 934 passed + 6 skipped + 11 subtests |
| v3.0.0 T1 | 2026.07.04 | 指纹维度扩展至 21 维 (ADR-024, E1-E3 全部完成): `FactorFingerprint` NamedTuple 13→21 维 (尾部依赖 4 + 体制转换 3 + 综合衍生 1) + `FingerprintConfig` 8→14 字段 + 8 新计算方法 (POT-MLE/Hill/Markov) + `_get_multi_dim_pipeline_weights` 接入 transform + `enable_multi_dim_routing` 开关 (默认 False) + ADR-014 技术债清理, Nelsen/Pickands/Hill/Hamilton 学术依据, 974 passed + 6 skipped + 11 subtests |
| v3.1.0 | 2026.07.09 | Audit-Driven Code Quality Remediation: P0×8 + P1×8 + P2+×15 (断言恒真式 5 + 设计约束 10 + 端到端 2 + E5 测试补强 5) + spec 反向对齐 11 项, 子集回归 754 passed + 1 skipped (零回归), 5 项断言恒真式重写为非平凡验证 (IVX β 真值对照 / SCAD-MCP λ 敏感性 / r_max 计算值断言 / BH 单调性 / 显著交互识别) |
| v3.3.1 | 2026.07.27 | 插补模块 P2: 向量化 + e2e 因果性 + ablation 对照, 803 passed / 10 skipped |
| v3.3.2 | 2026.10.21 | 管线级截断不变式测试 + PL-03 标准化 auto→z_score 修复 + ADR 编号治理 + 版本号统一 |
| v3.3.3 | 2026.10.22 | PL-01 去极值统一逐日横截面 percentile (ADR-037) + 缓存代际 v2.2.1-cache |
| v3.3.4 | 2026.10.22 | PL-02 变换统一逐日截面 rank→正态 (ADR-038) + 配置面收敛 + 缓存代际 v2.2.2-cache |
| v3.3.5 | 2026.11.04 | PL-06 Mixed 缩尾统一逐日截面 3σ (ADR-039), 257/1800 → 0/0 + 缓存代际 v2.2.3-cache |
| v3.3.6 | 2026.11.04 | PL-05 Dynamic AR 因果三段式一步预测 (ADR-040): 前缀冻结 + stride=10 重估 + 冷启动 identity; Dynamic/顶层截断 0/0/0 + 缓存代际 v2.2.4-cache |
| v3.3.7 | 2026.11.04 | PL-08 AR 阶数选择统一 hold_back 样本 (ADR-041): 信息准则跨阶可比 + 有效样本守卫; AR(1) 选阶均值 4.800→1.233 + 缓存代际 v2.2.5-cache |
| v3.4.0 | 2026.11.10 | 因子路由统一化治理 (ADR-042): 统一横截面秩管道替代三路指纹路由; 删 3 路由函数 + 5 配置字段; 指纹降级只读诊断; StructuralBreakMonitor + dynamic_ab 整臂 A/B; 缓存代际 v2.3.0-cache |
| v3.4.1 | 2026.11.11 | 非生产路径解耦器弃用 (ADR-043): `OptimizedARDecoupler` / `OptimizedCompositeDecoupler` / `TemporalDecoupler` / `decouple_*` 保留导入 + 构造 DeprecationWarning; 子包 1.2.1; 弃用契约 4 passed |
| v3.4.2 | 2026.11.12 | 断点监控调度 (ADR-044): `BreakMonitorScheduler` daily/weekly/monthly 节拍 + 周期键幂等 + 失败不推进 + 数值/tz-aware 输入拒绝; 监控统计零改动; 调度器 22 passed |
| v3.4.3 | 2026.11.12 | Dynamic 组件可分离性 (ADR-045, O2): `CompositeDecoupler` 新增 `enable_neutralization` / `enable_ar` 独立开关; `module_enabled['decoupler']`; `neutralizer=False` 不再连带关闭 AR; 默认路径逐位不变; 新增 15 例 |
| v3.4.4 | 2026.11.13 | AblationRunner `decoupler` 消融臂: `run_l1_decoupler` 在 `dynamic_ab` 内运行 AR 开/关两臂 (参照可复用); `rho_step` 条件采集 + 报告条件列; `run_l1`/`run_single` 修复 `market_cap_data` 转发; 新增 11 例 |
| v3.4.5–v3.4.6 | 2026.11.13 | 市值转发断链修复 (`run_l2` / `run_baselines`) + L3/L4 市值口径对齐 (L3 24 臂 / L4 18 臂; 口径随数据可用性切换) |
| v3.4.7–v3.4.9 | 2026.11.15–16 | L3/L4 旋钮接线审计 (臂集合 25→7 / 20→9) + trivial 判定按实跑口径 (退化臂退出 BH-FDR 分母) + L1/L2 trivial 口径清扫 |
| v3.4.10 | 2026.11.16 | HAC 检验 NaN 过滤: `ledoit_wolf_hac_test` 成对联合 `isfinite` (complete-case), 带宽/归一化用清洗后 n |
| v3.4.11 | 2026.11.16 | 技术债小包: `alpha` 清理 + `mean_diff` complete-case + 静态去极值参数化 (`static_outlier_adaptive_threshold` / `max_outlier_frac`) |
| v3.4.12 | 2026.11.16 | `PremiumEstimator.estimate_with_errors` (14 键: 逐期 OLS SE + λ̂(t) HAC SE + 均值 HAC SE/CI); 独立复审 + Stata 18 对拍逐位一致 |
| v3.4.13 | 2026.11.16 | DEFECT-1 短样本断点退化: `_no_breakpoint_result(T)` 补齐 (T<30 → 6 键无断点结果), `diagnose` 不再 AttributeError; 新增 5 例 |
| v3.5.0 | 2026.11.16 | 多断点支持 (ADR-046): `BreakpointDetector.detect_multiple()` — 动态规划全局最小 SSR (Bai-Perron 1998) + BIC/LWZ 选段数, 13 键输出; 不硬编码临界值表; T<30 退化; Stata 18.0 MP 官方 `regress` 对拍 46/46 PASS |
| v3.5.1 | 2026.11.17 | 多断点接入 `diagnose` (ADR-047): opt-in `breakpoint_mode='multiple'`; sup-F 确认存在性 + BIC 分段 + 材料性门控 (≥1.0 within-sd) → `suspect` (不升级 ES); 输出 +10 键; 默认 `'single'` 零变更; 新增 9 例 |
| v3.5.2 | 2026.11.17 | 多断点路径 NaN 间隙守卫 (ADR-048): `multi_break_gap_min_run=2`; 标签相关边界跨缺失 → `breakpoint_gap_risk=True`, ES/ES+TD 降级 suspect; `detect_multiple` +5 键 (18), `diagnose` +6 键 (28); 默认 single 零变更; 新增 9 例 |
| v3.5.3 | 2026.11.17 | sup-F 自相关稳健临界值 (ADR-049): `sup_f_method='bootstrap'` 重写为 AR(1) sieve 残差自助 (旧实现为 iid 高斯, 文档-实现不一致); `n_bootstrap=1000` / `random_state=42`; `detect` +`critical_method`; `FactorHealthDiagnoser` 透传 + `diagnose` +2 键 (30); φ=0.5 size 50%→5.3%, power 93.7%; 默认 asymptotic 逐位不变; 新增 11 例 |
| v3.6.0 | 2026.11.18 | 治理底座 P0 四件套 (ADR-050~054): `governance.py` (记录契约 + `AncestorEntry` + DuckDB/JSONL) / `data_contract.py` (freshness/PIT/qfq 锁定/known_gaps) / `golden_master.py` + 合成基线 / `multiple_testing_ledger.py` (family 预注册 + 三分母 + backfill 隔离); White/SPA `bootstrap_indices` 注入 (默认 None); 管线 hook + 研究入口 `--contract*` (默认关闭, FAIL exit 2); 默认路径逐位不变; 新增 55 例 |
| v3.7.0 | 2026.11.18 | P1 统计证据链 (ADR-055~058): PurgedKFold + CPCV + `HoldoutRegistry` / DSR + PBO / NW HAC + stationary bootstrap CI; 1929 passed |
| v3.8.0 | 2026.11.19 | P2 多日执行模型 + Regime 容量压力测试: `backtest/execution/` 14 模块 + `--calibrate` / `--evidence-level` 路径; 默认 SHA 逐位不变; 1986 passed |
| v3.9.0 | 2026.11.19 | 模拟数据验证骨架 + 步骤级追溯 (`backtest/trace.py`) + `tradability` 规则 + B2 NaN 排序修复; 2026 passed |
| v3.8.1 | 2026.11.20 | 真实分钟面板编排接线: `panels.py` (λ HAC + 填充 + 覆盖度 + `panel_hash` + 月缓存); 2047 passed |
| v3.9.2 | 2026.11.20 | 校准读数口径一致性修复: c 改日频 σ + R² 门槛回退 + rho 日频/非正守卫 + temporary 代理标注; 2055 passed |
| v3.9.3 | 2026.11.20 | alpha 衰减模型选择 (FO-1): 累计 alpha 曲线 + 非参乘子 m(h) + 单参数累计比 φ + 形成期 bootstrap + `--decay-curve-json`; 默认 SHA 不变; 2057 passed |
| v3.9.4 | 2026.11.20 | 批次 A 口径收口包: 覆盖度交集口径 `|M∩U|/|U|` + `ratio_raw` 披露 (P-004) + 强制放行留痕 (P-005) + 审计遗留 F-1~F-6 (bootstrap 回退 m 形式区间 / `net[h].sd` + `plateau` / 退化守卫 / `DecayCurve` 接线); 39 月 `universe_ratio` 39/39 ≤1、`panel_hash` 逐位不变; 默认 SHA 不变; 2065 passed |

---

## 学术依据

本流水线的处理顺序与分类逻辑基于以下学术与业界标准：

- Barra 多因子模型数据处理规范
- MSCI 因子标准化最佳实践
- Quantopian 因子研究框架
- Hausman (1978) 内生性检验与工具变量理论
- Engle (1982) ARCH/GARCH 波动率建模
- Box & Cox (1964) 变换理论
- 《Quantitative Equity Portfolio Management》(Qian et al.)
- 《Active Portfolio Management》(Grinold & Kahn)
- Löwdin (1950) 对称正交化 (v2.5.0 Layer 2 主方法)
- Ledoit & Wolf (2004) 协方差矩阵收缩估计 (v2.5.0 Ridge λ 自适应)
- Kahan (1966) Gram-Schmidt 二次投影数值稳定性 (v2.5.0 GS re-orth)
- Belsley, Kuh & Welsch (1980) 条件数诊断与共线性分析 (v2.5.0 几何诊断)
- Belloni & Chernozhukov (2013) 双重 Lasso 选择推断 (v2.5.0 Layer 3 显著性检验)
