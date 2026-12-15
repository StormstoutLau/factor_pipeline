# 验收：ρ_step 多因子口径与落盘（P-052）

---
id: p052-rho-step-multifactor-CHECKLIST
type: checklist
version: 1.2
status: done
date: 2026-12-15
depends: [p052-rho-step-multifactor-IMPLEMENTATION]
---

> **基于实施**：[IMPLEMENTATION.md](./IMPLEMENTATION.md) v1.0；**基于设计**：[DESIGN.md](./DESIGN.md) v1.2
> **档位**：T1（Layer-1：`backtest/ablation_runner.py` + `scripts/run_ablation*.py` + `tests/`）；**版本**：3.18.1 → **3.18.2**（patch）
> **结论**：T052-1~14 全绿（新增文件 **19 passed**）；定向回归 **212 passed**；版本守卫 59 passed；全量回归 **2654 passed / 36 skipped / 0 failed**（978.11 s）；Step 10 独立只读审计 **PASS_WITH_FIXES**（0×P1 / 1×P2 / 5×P3，全部处置）。

---

## 1. 用例验收（T052-1~14 + 端到端读数）

| ID | 用例 | 落点 | 结果 |
|---|---|---|---|
| T052-1 | 多因子等权均值（ρ=−1 与 ρ=1 → 0） | `test_p052_rho_step_multifactor.py::TestAggregation::test_equal_weight_mean_across_factors` | ✅ |
| T052-2 | NaN 感知（B 缺键 → 聚合 = A 值） | 同上 `test_nan_aware_skips_unmeasurable_factor` | ✅ |
| T052-3 | 全无效 → NaN | 同上 `test_all_unmeasurable_becomes_nan` | ✅ |
| T052-4 | 异构管型（static+dynamic → 6 键，各步仅可测因子贡献） | `TestHeterogeneous::test_static_plus_dynamic_union_keys` | ✅ |
| T052-5 | 未知 `pipe_type` → 明细 `{}` 且不参与聚合 | 同上 `test_unknown_pipe_type_excluded` | ✅ |
| T052-6 | B0：聚合 5×1.0；明细全因子×5×1.0 | `TestB0AndSingleFactor::test_b0_detail_all_identity` | ✅ |
| T052-7 | 单因子聚合 = 该因子明细（逐键） | 同上 `test_single_factor_equals_detail` | ✅ |
| T052-8 | 报告：多因子注记存在且列不变；单因子无注记 | `TestReport::test_multi_factor_note_and_columns` / `test_single_factor_no_note` | ✅ |
| T052-9 | `to_json_safe`：NaN/±Inf/np 标量 → None；嵌套/键 str 化；`allow_nan=False` 可 dump 且回读 None | `TestJsonHelpers::test_to_json_safe_recursive` | ✅ |
| T052-10 | `build_rho_step_payload`：配置名 → rho + 明细；无明细 → None | 同上 `test_build_rho_step_payload` | ✅ |
| T052-11 | 版本守卫 3.18.2（6 pin + CHANGELOG 顺序 + 运行时） | `TestVersionAnchor`（3 例）+ `test_p051_rho_step_integrity.py::TestVersionAnchor`（3 例） | ✅ |
| T052-12 | 返回值契约与旧调用点迁移 | `TestContract::test_collect_returns_pair`；`test_ablation_runner.py`（stub 4 元组 + 2 处解包）、`test_ablation_decoupler_arm.py`（2 处）、`test_p051_rho_step_integrity.py`（helper + 1 处） | ✅ |
| T052-13 | 多因子正交化（一因子秩反转、一因子恒等 → 0；无 hook → 1.0） | `TestOrthogonalizer::test_multi_factor_mean` | ✅ |
| T052-14 | `transform` 跳过因子：static 各步仍可测；dynamic `scaler`（`__final__`）NaN、其余可测 | `TestTransformSkipped::test_skipped_factor_partial_measurable` / `test_skipped_factor_final_step_nan` | ✅ |
| 读数 | 真实 B3 管线：聚合逐键 = 明细有限值均值；明细覆盖全部因子 | `TestEndToEnd::test_b3_aggregate_equals_mean_of_detail` | ✅ |

**计数**：`tests/test_p052_rho_step_multifactor.py` **19 passed**（16 业务 + 3 版本）。

---

## 2. 不变式核验（INV-1~8）

| # | 判据 | 证据 | 结果 |
|---|---|---|---|
| INV-1 | 同质键集合不变（unified/B0 = 5；dynamic = 6）；异构 = 并集 | T052-4（并集 6 键）、T052-5（未知类型不扩键）、P-051 T051-14（空中间数据仍 5 键 NaN） | ✅ |
| INV-2 | B0 聚合 5×1.0；明细覆盖全部输入因子且每步 1.0 | T052-6 | ✅ |
| INV-3 | 每 step 聚合 = 明细有限值 `np.mean`；无有限值 → NaN；不伪 1.0/0.0 | T052-1/2/3/13 + `TestEndToEnd`（真实 B3 逐键 `approx(abs=1e-12)`） | ✅ |
| INV-4 | 明细键集合 = 中间数据可采集的因子；未知类型 `{}`；`transform` 跳过因子仍收录 | T052-2/5/14 | ✅ |
| INV-5 | 表头/列集合不变；单因子无注记；多因子仅加一行注记 | T052-8（表头逐字断言 + 注记存在/缺失两支） | ✅ |
| INV-6 | JSON 无 NaN/Infinity 字面量；`allow_nan=False` 落盘；NaN → null | T052-9/10；两脚本 `json.dump(to_json_safe(...), allow_nan=False)`；合成工件重跑后无 NaN/Infinity 且含 `rho_step_by_config`；真实工件 6 处既有 NaN 曾未重跑（历史误标 L-5，实为 L-6；已关闭（P-054）：由 `_converted/price_volume_factors/UTR_turnover.parquet` 重跑刷新，现无 NaN 字面量） | ✅（脚本输出 + 可重跑工件） |
| INV-7 | 生产 `fit/transform` 数值路径与缓存键零影响；`rho_step` 不进生产 | 改动仅 `backtest/ablation_runner.py` + 两脚本 + 测试；`pipelines_v2.py` / 缓存键 / `CODE_VERSION` 未改 | ✅ |
| INV-8 | 版本 3.18.2：11 pin + 4 守卫 + P-051 `TestVersionAnchor` 一致 | `TestVersionAnchor`（P-052 3 例 + P-051 3 例）+ `test_p042a~d` + `test_fix3_version_unification` + `verify_fix3_manual` | ✅ |

---

## 3. 回归矩阵

| 命令 | 结果 |
|---|---|
| `python -m pytest tests/test_p052_rho_step_multifactor.py -q` | **19 passed**（0.80 s） |
| `python -m pytest tests/test_p051_rho_step_integrity.py -q` | **26 passed**（0.88 s） |
| `python -m pytest tests/test_backtest/test_ablation_runner.py tests/test_backtest/test_ablation_decoupler_arm.py tests/unit/test_task1_l2_routing_fix.py -q` | **108 passed**（9.78 s） |
| 定向组合（P-052 + P-051 + 上述 + 版本守卫 5 文件） | **212 passed**（21.26 s；见 §3.1） |
| `python scripts/run_ablation.py`（重跑合成工件） | exit 0；`ablation_results.json` 新增 `rho_step_by_config`（+308/−18） |
| `python scripts/run_ablation_real.py`（重跑真实工件） | **失败**：`UTR_turnover.pkl` 的 `StringDtype` pickle 与当前 pandas 不兼容 → 历史登记 L-6（已关闭（P-054）：转换 parquet 重跑真实工件完成） |
| `python -m pytest tests -q`（全量） | **2654 passed / 36 skipped / 0 failed**（978.11 s） |

### 3.1 定向回归口径

- 版本守卫 5 文件：`tests/test_p042a_types_config_cleanup.py` / `test_p042b_ci_adapters.py` / `test_p042c_static_gate_tightening.py` / `test_p042d_ruff_wide_rules.py` / `test_fix3_version_unification.py`（**59 passed**）。
- 版本 3.18.1 → 3.18.2 的机械同步由一次性脚本完成，替换计数：`p042a: single=6/plain=3`、`p042b: double=1/plain=8`、`p042c: double=1/single=1/plain=9`、`p042d: double=1/single=2/plain=13`、`fix3: plain=1`、`verify_fix3_manual: plain=1`；替换后定向组合 **212 passed**。

---

## 4. 版本锚点（11 pin + 4 守卫）

| 类别 | 文件 | 值 |
|---|---|---|
| pin | `pyproject.toml` / `__init__.py` / `config_v2.py` / `reporting.py` | 3.18.2 |
| pin | `README.md`（`### v3.18.2` 段）/ `CHANGELOG.md`（`## v3.18.2` 段） | 3.18.2 |
| pin | `tests/test_fix3_version_unification.py` / `tests/test_backtest/verify_fix3_manual.py`（`EXPECTED_VERSION`） | 3.18.2 |
| 守卫 | `tests/test_p042a/b/c/d_*.py`（含转义字面量 `3\.18\.2` / `3\\.18\.2` 链式 pin） | 3.18.2 |
| 守卫 | `tests/test_p052_rho_step_multifactor.py::TestVersionAnchor`（3 例）/ `tests/test_p051_rho_step_integrity.py::TestVersionAnchor`（3 例） | 3.18.2 |

**未改**：`CODE_VERSION="v2.4.0-cache"`、缓存 key version `v1`（无缓存失效）；CHANGELOG/README 的 v3.18.1 / v3.18.0 历史段逐字保留。

---

## 5. 读数对照

本批**不新增独立测量**，读数由既有逐因子测量派生：

| 场景 | v3.18.1 | v3.18.2 | 说明 |
|---|---|---|---|
| 单因子 B3 | P-051 §5 读数（`neutralizer ≈ 0.9212` 等） | **逐位不变** | 单因子均值 = 该因子本身（T052-7） |
| 单因子 B0 | 5×1.0 | **5×1.0** | T052-6 同一分支 |
| 多因子 B3 | 仅首因子（其余因子丢弃） | 各因子有限值的等权均值 + 逐因子明细 | T052-1/3/13/读数；`IC/Sharpe` 早已是因子 `nanmean`，口径对齐 |
| JSON 工件 | 无 ρ_step 键 | `rho_step_by_config`（含明细） | T052-9/10；NaN → `null` |
| 合成工件 | 2026-07 v3.1.0 旧产物（`ic_mean` −0.00760，无 ρ_step） | `ic_mean` −0.00424 + `rho_step_by_config` | 重跑刷新旧指标，非本批代码引起（L-7） |
| 真实工件 | 6 处 `p_value_hac: NaN`，无 ρ_step | **已重跑刷新**（P-054）：无 `NaN` 字面量，`p_value_hac` 5 处均为数值（空值 0 处），含 `rho_step_by_config`（9 配置） | 历史误标 L-5，实为 L-6；**已关闭（P-054）**（`_converted` parquet 优先读取）；详见 P-054 CHECKLIST §3.2 |

**结论**：唯一可见变化为「多因子聚合由首因子 → 等权均值」，以及消融 JSON 新增键；任何对外结论不得声称单因子读数发生变化。合成工件的指标刷新属旧工件过期，不得归因于本批代码。

**合成工件实测**（`python scripts/run_ablation.py`，3 因子 × 120 期 × 50 股，B3）：`imputer/winsorizer/scaler ≈ 1.0`、`neutralizer 0.9537`、`orthogonalizer 1.0`；`rho_step_by_factor` 覆盖 static / dynamic / mixed 三因子；`json.loads(..., parse_constant=raise)` 严格解析通过（无 `NaN`/`Infinity`）。

---

## 6. 回退

1. `git checkout -- backtest/ablation_runner.py scripts/run_ablation.py scripts/run_ablation_real.py tests/test_backtest/test_ablation_runner.py tests/test_backtest/test_ablation_decoupler_arm.py tests/test_p051_rho_step_integrity.py notebooks/ablation_results.json notebooks/ablation_real_results.json`；删除 `tests/test_p052_rho_step_multifactor.py`。
2. 版本锚点 3.18.2 → 3.18.1（11 pin + 4 守卫 + P-051 `TestVersionAnchor`）；删除 `README.md` / `CHANGELOG.md` 的 v3.18.2 段。
3. `docs/PROGRESS.md` / `docs/PROJECT_STATUS.md` 登记回退（P-052 → reverted；指针回 v3.18.1）。
4. 无数据迁移、无缓存失效、无 SHA 工件变更。

---

## 7. 遗留与偏离

| # | 项 | 处置 |
|---|---|---|
| L-1 | 异构管型（static+dynamic）生产不可达（`fit` 单管型） | 规则保留（防御性并集），T052-4 手工验证 |
| L-2 | `intermediate` 为空时无法判 `pipe_type`（空中间数据 → 5 键 NaN、明细 `{}`） | 维持 P-051 T051-14 语义，本批不修 |
| L-3 | 既有 JSON 键的 NaN 由 `NaN` 字面量变 `null`，潜在消费方（`notebooks/demo_v3_1_0.py`） | **已关闭**（P-053）：demo Cell 11 未读取 `p_value_hac`（唯一 NaN→null 键），只消费 `b3_baseline` / `l1_contributions`；全量回归覆盖（P-052 2654 / P-053 2664） |
| L-4 | mixed 管型仅手工可达 | 映射保留（P-051 L-2） |
| L-5 | `build_rho_step_payload` 以 `config.name` 为键，同名后者覆盖 | 同批配置名唯一（B0~B3 / L1_* / L2_*），已知识别边界 |
| L-6 | 真实工件 `ablation_real_results.json` 未重跑：`UTR_turnover.pkl` 的 `StringDtype` pickle 与当前 pandas 不兼容 | **已关闭**（P-054）：`_converted/price_volume_factors/UTR_turnover.parquet` 重跑完成（exit 0，50.83 s）；artifact 严格 JSON、无 `NaN` 字面量，`p_value_hac` 空值 0 处（5 处均为数值），`rho_step_by_config` 9 配置；`l1_contributions` 5 条（`B3_baseline` + `imputer`/`winsorizer`/`scaler`/`neutralizer`，`orthogonalizer` 为 trivial 被过滤）；`data_info` 231×94×3；与旧 v3.1.0 工件指标差异属代码演进，详见 P-054 CHECKLIST §3.2 |
| L-7 | 合成工件重跑刷新旧指标（旧产物为 2026-07 v3.1.0） | 非 P-052 引起；CHANGELOG 与 §5 已披露 |
| 偏离-1 | IMPLEMENTATION §3 的「读数登记」原计划独立类，实际并入 `TestEndToEnd`（1 例） | 断言为 INV-3 逐键 `approx`，覆盖目标不变 |

---

## 8. Step 10 独立审计

| 项 | 结果 |
|---|---|
| 审计方式 | 独立只读子代理（不修改文件、不运行测试），核对 DESIGN v1.2 §2/§3/§4/§5、IMPLEMENTATION §1 落点、代码与两脚本、测试 4 文件、版本锚点 11+4 |
| 发现 | **P1 0 / P2 1 / P3 5** |
| 总评 | **PASS_WITH_FIXES**（6 项全部处置） |
| P2-1 | 两个 tracked 工件未重跑 → 合成工件已重跑并落 `rho_step_by_config`；真实工件因数据 pickle 不兼容登记 **L-6**，INV-6 口径限定 |
| P3-1 | 「两份工件无 NaN」表述与仓库不符 → CHANGELOG / DESIGN R-3 改为「合成工件无 NaN；真实工件 6 处 `p_value_hac=NaN`，待重跑转 `null`」 |
| P3-2 | `to_json_safe` 兜底缺 debug 日志 → 末行加 `logger.debug` |
| P3-3 | DESIGN §3.2 / T052-14 误称 static `imputer` 为 NaN → 订正为「static 走原始面板/中间数据仍可测；dynamic/mixed 的 `__final__` 步为 NaN」，并新增 `test_skipped_factor_final_step_nan` 固化 dynamic 分支 |
| P3-4 | `PROJECT_STATUS.md` 未回填 → §1 增 v3.18.2 行并移动当前指针，§2 更新 P3 视图 |
| P3-5 | IMPLEMENTATION 落点行号漂移 → I-1~I-6 改为「符号名 + 当前行号」 |
| 复核要点 | D1 逐因子取数；D2 有限值均值；D3 键集合并集；D4 明细两种不可测；D5 注记条件；D6 全 payload 清洗 + `allow_nan=False`；INV-1~8；生产路径与缓存键零触碰；历史 3.18.1 / 3.18.0 段未改写 |

---

## 9. 变更记录

| 版本 | 日期 | 变更 |
|---|---|---|
| 1.0 | 2026-12-15 | 初稿：T052-1~14 + 端到端读数验收、INV-1~8 核验、回归矩阵、版本锚点、读数对照、回退、遗留、Step 10 审计位 |
| 1.1 | 2026-12-15 | **Step 10 审计 PASS_WITH_FIXES（0×P1/1×P2/5×P3）处置回填**：补 dynamic `__final__` 分支用例（19 passed）、合成工件重跑读数、真实工件 L-6、合成刷新 L-7、回归计数（定向 212 / 全量 2654-36-0，978.11 s）、审计发现与处置表 |
| 1.2 | 2026-12-15 | **P-054 关闭 L-6**：L-6 整格替换为已关闭（P-054，无 blocked/todo 残留）；L51/L66/L101 历史误标「L-5」订正为 L-6 并注明已关闭；L100「L-6」订正为 L-7（合成工件重跑）；补真实工件重跑实测读数（`p_value_hac` 空值 0 处、`rho_step_by_config` 9 配置、`l1_contributions` 5 条） |
