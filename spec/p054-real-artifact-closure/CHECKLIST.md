# 验收：真实工件闭环 + UTR 兼容收口（P-054）

---
id: p054-real-artifact-closure-CHECKLIST
type: checklist
version: 1.4
status: accepted
date: 2026-12-15
depends: [p054-real-artifact-closure-IMPLEMENTATION]
---

> **基于实施**：[IMPLEMENTATION.md](./IMPLEMENTATION.md) v1.4；**基于设计**：[DESIGN.md](./DESIGN.md) v1.5
> **档位**：T1（`scripts/` + `tests/` + 工件/文档）；**版本**：不升（3.18.2）
> **复核**：Step 8 独立复核 **PASS_WITH_FIXES**（0×P1 / 4×P2 / 7×P3，已处置，见 §8）；Step 10 独立只读审计 **PASS_WITH_FIXES**（0×P1 / 0×P2 / 4×P3，已处置，见 §7）
> **结论**：Step 9 完成（红 12F/3P → 绿 **15 passed**；P-053 复跑 **10 passed**；定向 **234 passed**；真实脚本 exit 0 / 50.83 s；工件严格 JSON 且无 `NaN` 字面量；`verify_layer3_real` 冒烟 exit 0 / 4.23 s；`ruff check .` 通过；全量 **2679 passed / 36 skipped / 0 failed**（1033.05 s））；Step 10 独立只读审计 **PASS_WITH_FIXES**（0×P1 / 0×P2 / 4×P3 已处置，见 §7）。

---

## 1. 用例验收（T054-1~15）

| ID | 用例 | 落点 | 结果 |
|---|---|---|---|
| T054-1 | `run_ablation_real` parquet 优先 | `TestRealTurnoverSource::test_parquet_preferred` | ✅ |
| T054-2 | `run_ablation_real` pkl 回退 | `TestRealTurnoverSource::test_pickle_fallback` | ✅ |
| T054-3 | `run_ablation_real` parquet 不可读 exit 2 | `TestRealTurnoverSource::test_corrupt_parquet_exits_2` | ✅ |
| T054-4 | parquet 往返 + 缺失分支 exit 2 | `TestRealTurnoverSource::test_parquet_roundtrip_and_missing` | ✅ |
| T054-5 | 源码契约（字面量/docstring/打印） | `TestRealTurnoverSource::test_source_contracts` | ✅ |
| T054-6 | `verify_layer3_real` import 不执行主流程 + 源码接线 + 优先/回退 | `TestLayer3Turnover::test_import_prefers_parquet_and_fallback` | ✅ |
| T054-7 | `verify_layer3_real` 错误分支（损坏 parquet/双缺失/pkl 不可读） | `TestLayer3Turnover::test_error_branches` | ✅ |
| T054-8 | `test_more_factors` 优先/回退 + 源码接线 | `TestMoreFactorsTurnover::test_prefers_parquet_and_fallback` | ✅ |
| T054-9 | `test_more_factors` 错误分支（损坏 parquet/双缺失/pkl 不可读） | `TestMoreFactorsTurnover::test_error_branches` | ✅ |
| T054-10 | `run_ablation_real` 双缺失 exit 2 | `TestRealTurnoverSource::test_both_missing_exits_2` | ✅ |
| T054-11 | 真实工件 JSON 契约（严格解析/精确键集/`rho_step_by_config`/非空断言） | `test_real_artifact_contract` | ✅ |
| T054-12 | 报告 md 不跟踪（守护） | `test_report_md_not_tracked` | ✅ |
| T054-13 | 遗留关闭状态（含 PROGRESS/PROJECT_STATUS/P-053 注记） | `test_legacy_leftovers_closed` | ✅ |
| T054-14 | 版本/缓存零变更（守护） | `test_version_and_cache_untouched` | ✅ |
| T054-15 | `p030` 守卫（守护） | `test_p030_already_uses_converted` | ✅ |

**计数**：`tests/test_p054_real_artifact_closure.py` **15 passed**（绿阶段与 P-053 合并运行 `25 passed in 61.98 s`；红阶段 `12 failed / 3 passed in 19.36 s`）。

---

## 2. 不变式核验（INV-1~7）

| # | 判据 | 证据 | 结果 |
|---|---|---|---|
| INV-1 | `run_ablation_real` parquet 优先 / pkl 回退 / parquet 异常 exit 2 不静默回退 / 双缺失 exit 2 | T054-1/2/3/10（均绿） | ✅ |
| INV-2 | 两脚本 `load_turnover` 同口径 + 缺失/不可读 exit 2；`verify_layer3_real` import 不执行主流程 | T054-6/7/8/9（均绿；T054-6 断言 `Loading A-share data` 不输出且源码含 `load_turnover().pipe(` 与 `__main__` 守卫） | ✅ |
| INV-3 | P-053 T053-1~8/10 保持绿；T053-5 字面量与 T053-7 `out_dir = _OUT_DIR` 仍在；T053-9 断言 L-6 已关闭且无 blocked/todo | `test_p053_ablation_artifact_repro.py` 10 passed；T054-5 源码断言 | ✅ |
| INV-4 | `notebooks/ablation_real_results.json` 满足 DESIGN §3.5 契约；报告 md 不被 git 跟踪 | T054-11/12；实测严格解析通过、顶层精确 6 键、无 `NaN` 字面量、`rho_step_by_config` 9 配置；md 不存在且未跟踪 | ✅ |
| INV-5 | 生产代码零改动、版本 3.18.2、缓存键 `v2.4.0-cache`、零新增依赖 | T054-14；`git diff --stat -- backtest factor_pipeline` 为空；依赖/数据/`scripts/convert_legacy_pickles.py`/`scripts/p030_ipca_bayes_research.py` diff 为空；`ruff check .` 通过 | ✅ |
| INV-6 | P-052 L-6 / P-053 L-1/L-2/L-3/L-5 已关闭；`p030` 零改动默认 `_converted` | T054-13/15（均绿；P-053 L-4 保留未关闭） | ✅ |
| INV-7 | docstring 参数与常量一致（252/Top100）、数据源说明含 `_converted`/parquet/回退、收尾打印绑定 `out_dir` | T054-5（AST docstring + `Saved:` 行正向断言；实际运行 `Saved:` 打印绝对路径绑定 `out_dir`） | ✅ |

---

## 3. 回归矩阵

| 命令 | 结果 |
|---|---|
| `python -m pytest tests/test_p054_real_artifact_closure.py -q` | **15 passed**（40.65 s；退出码 0） |
| `python -m pytest tests/test_p053_ablation_artifact_repro.py -q` | **10 passed**（19.81 s；退出码 0） |
| `python -m pytest tests/test_p054_real_artifact_closure.py tests/test_p053_ablation_artifact_repro.py tests/test_p052_rho_step_multifactor.py tests/test_p051_rho_step_integrity.py tests/test_backtest/test_ablation_runner.py tests/test_backtest/test_ablation_decoupler_arm.py tests/test_p042a_types_config_cleanup.py tests/test_p042b_ci_adapters.py tests/test_p042c_static_gate_tightening.py tests/test_p042d_ruff_wide_rules.py tests/test_fix3_version_unification.py -q`（定向组合） | **234 passed**（79.26 s；预期 P-053 组合 219 + P-054 15 = 234，实测吻合） |
| `python scripts/run_ablation_real.py`（重跑真实工件） | **exit 0**（50.83 s）；`Selected: 252 periods × 100 stocks`；最终 `231×94×3`；L2 skipped（`SVD did not converge in Linear Least Squares`）；报告生成 skipped（既有 `generate_report` 签名问题）；artifact 已刷新；`notebooks/ablation_real_report.md` 未生成 |
| `python scripts/verify_layer3_real.py`（冒烟） | **exit 0**（4.23 s）；3 因子诊断正常打印（`momentum_1m` suspect / `turnover` suspect / `volatility_1m` pricing） |
| `ruff check .` | **All checks passed!**（本机可用，非缺失） |
| `python -m pytest tests -q`（全量） | **2679 passed / 36 skipped / 0 failed**（1033.05 s = 17:13；100 warnings；预期 2664 + 15 吻合） |
| `git diff --stat -- backtest factor_pipeline requirements.txt requirements.lock pyproject.toml scripts/convert_legacy_pickles.py scripts/p030_ipca_bayes_research.py`（保护面核对） | **空输出**（`PROTECTED_DIFF_EMPTY`，Step 10 审计后复核仍为空）；`git diff --stat` 仅 9 个 tracked 文件：PROGRESS / PROJECT_STATUS / artifact / 3 脚本 / 2 CHECKLIST / P-053 测试 |

### 3.1 红阶段记录

- **改动前（仅新增测试 + 更新 T053-9）**：
  - `python -m pytest tests/test_p054_real_artifact_closure.py -q` → **12 failed / 3 passed**（19.36 s）：T054-1/2/3/10 红（`_load_turnover_source` 缺失）；T054-4 红（`_load_parquet_checked` 缺失）；T054-5 红（源码接线缺失）；T054-6/7 红（`verify_layer3_real.py` 干净环境 `ModuleNotFoundError: factor_pipeline`）；T054-8/9 红（`test_more_factors.py` 干净环境 `ModuleNotFoundError: factor_pipeline`）；T054-11 红（旧工件含 6 处 `NaN` 字面量）；T054-13 红（P-052 L-6 仍为 blocked）；T054-12/14/15 守护绿。
  - `python -m pytest tests/test_p053_ablation_artifact_repro.py -q` → **1 failed / 9 passed**（23.14 s）：T053-9 红（L-6 尚未改为已关闭），T053-1~8/10 绿。
- **绿阶段**：`tests/test_p054_real_artifact_closure.py tests/test_p053_ablation_artifact_repro.py` → **25 passed**（61.98 s）；定向 **234 passed**（79.26 s）；真实脚本 exit 0（50.83 s）；冒烟 exit 0（4.23 s）；`ruff check .` 通过。

### 3.2 真实工件重跑实测（Step 9 回填）

| 项 | 旧工件（v3.1.0，`1f03fa5`） | 新工件（v3.18.2，P-054） |
|---|---|---|
| 顶层键 | 5 键：`data_info` / `b3_baseline` / `l1_contributions` / `l1_n_significant` / `l2_n_comparisons`（无 `rho_step_by_config`） | **6 键**：上述 5 键 + `rho_step_by_config` |
| `data_info` | 231×94×3；`factor_names=['momentum_1m','volatility_1m','turnover']`，`has_industry=true` | **相同**：`n_periods=231`、`n_stocks=94`、`n_factors=3`；`factor_names=['momentum_1m','volatility_1m','turnover']`；`has_industry=true` |
| `l1_contributions` 条目 | 6 条（`B3_baseline` + `imputer`/`winsorizer`/`scaler`/`neutralizer`/`orthogonalizer`） | **5 条**：`B3_baseline` + `imputer`/`winsorizer`/`scaler`/`neutralizer`（`orthogonalizer` 为 trivial 被 `if c._is_trivial: continue` 过滤） |
| `p_value_hac` 空值 | **6 处 `NaN` 字面量** | **空值 0 处**（5 条均为数值；原 6 处 `NaN` 已不再出现，严格 JSON 合法） |
| `rho_step_by_config` | 无 | **9 配置**：`B0_baseline`、`B1_baseline`、`B2_baseline`、`B3_baseline`、`L1_imputer_off`、`L1_winsorizer_off`、`L1_scaler_off`、`L1_neutralizer_off`、`L1_orthogonalizer_off`；每项键集精确 `{rho_step, rho_step_by_factor}`，`rho_step_by_factor` 覆盖 `momentum_1m`/`volatility_1m`/`turnover`；`neutralizer` 值约 0.675~0.679（B0/B1/B2 及 `L1_neutralizer_off` 为 1.0），其余为 1.0 |
| 严格解析 | 失败（含 6 处 `NaN` 字面量） | **通过**：`json.loads(..., parse_constant=reject)` 通过；`json.dumps(..., allow_nan=False)` 通过；原文无 `NaN` 字面量 |
| `b3_baseline` | `ic_mean=-0.007363012930264975`；`ic_std=0.0752067865648141`；`icir=-0.09790357049651953`；`sharpe_ls=0.0007091347459815179`；`max_drawdown=-5.839459259259259`；`hit_rate=0.4847161572052402` | `ic_mean=-0.00032939065675895727`；`ic_std=0.08277466659490865`；`icir=-0.003979365551189277`；`sharpe_ls=0.11057484530370897`；`max_drawdown=-6.218368518518519`；`hit_rate=0.5021834061135371`（均较旧值变化；属 v3.1.0→v3.18.2 代码演进与 trivial/HAC/口径差异，不要求逐键一致） |
| `l1_n_significant` / `l2_n_comparisons` | 0 / 0 | 0 / 0 |

### 3.3 真实脚本运行记录

- `scripts/run_ablation_real.py`：`python scripts/run_ablation_real.py`（cwd=`f:\Coding\factor_pipeline`）→ **exit 0 / 50.83 s**；关键输出：`stock_return: (1475, 5688) (2020-01-02 → 2026-01-30)`、`Selected: 252 periods × 100 stocks (Top 100 by market cap)`、`Factors: ['momentum_1m', 'volatility_1m', 'turnover']`、最终 `factor_data: momentum_1m=(231, 94), volatility_1m=(231, 94), turnover=(231, 94)`、`B3: IC_mean=-0.0003, ICIR=nan, Sharpe=0.11 (12s)`、`6 configs, 6 comparisons (0 significant)`、`L2 skipped: SVD did not converge in Linear Least Squares`、`Report generation skipped (formatting issue): AblationRunner.generate_report() missing 1 required positional argument: 'comparisons'`、`Saved: F:\Coding\factor_pipeline\notebooks\ablation_real_results.json + F:\Coding\factor_pipeline\notebooks\ablation_real_report.md`（打印绑定 `out_dir`）。
- `scripts/verify_layer3_real.py`：`python scripts/verify_layer3_real.py`（cwd 同上）→ **exit 0 / 4.23 s**；输出 `Loading A-share data...`、三因子诊断块（`momentum_1m: suspect / Premium mean 0.021744`、`turnover: suspect / Premium mean 0.000016`、`volatility_1m: pricing / Premium mean 0.009029 / Half-life 3727.0 months`）、`Verification complete.`；顶层逻辑仅缩进移入 `main()`，冒烟行为等价。
- `scripts/test_more_factors.py`：本批不运行真实主流程（依赖的 `financial_factors/*.pkl` 未探针，见 §6 L-2）；由 T054-8/9 覆盖 `load_turnover` 与 import/接线。
- `notebooks/ablation_real_report.md`：**未生成**（报告生成因既有 `AblationRunner.generate_report()` 签名不匹配被跳过，属既有行为、不在 P-054 范围）；本地不存在且 `git ls-files` 未跟踪；T054-12 守护通过。

---

## 4. 版本/缓存

| 项 | 结果 |
|---|---|
| 包版本 | 3.18.2 不变（U-3=A；T054-14 守护通过） |
| 缓存键 | `v2.4.0-cache` 不变（T054-14 守护通过） |
| 生产代码 | `backtest/`、`factor_pipeline/` 零改动（`git diff --stat -- backtest factor_pipeline` 为空） |
| 依赖/数据 | 零新增依赖；不修源数据、不改 `convert_legacy_pickles.py`（保护面 diff 为空）；`ruff check .` 通过 |

---

## 5. 回退

见 DESIGN §6：3 个脚本 + `notebooks/ablation_real_results.json` + `tests/test_p053_ablation_artifact_repro.py` + P-052/P-053 CHECKLIST + PROGRESS + PROJECT_STATUS + 新增测试 + spec 目录；删除本地 `notebooks/ablation_real_report.md`（本次重跑未生成）；无版本/缓存/数据变更。

---

## 6. 遗留与偏离

编号对齐 DESIGN §7（R 为风险，L 为遗留，偏离-1 为决策）：

| # | 项 | 处置 |
|---|---|---|
| R-1 | 重跑真实工件指标与旧 v3.1.0 工件可能不同（代码演进 + trivial 过滤/HAC 口径）；空值数量不预设 | §3.2 实测披露（`l1_contributions` 6→5、`p_value_hac` 空值 6→0、`b3_baseline` 读数变化），不要求逐键相同；T054-11 只断言 schema / 无 `NaN` 字面量 / 空值合法 |
| R-2 | `verify_layer3_real.py` 顶层代码收进 `main()` 属结构重构 | 行为逐行等价（仅缩进 + `if __name__`），§3.3 冒烟 exit 0（4.23 s）验证 |
| R-3 | `notebooks/ablation_real_report.md` 本地生成但不跟踪 | 实测因既有 `generate_report()` 签名不匹配未生成（不在范围，不改）；文件不存在且 T054-12 断言未被 git 跟踪 |
| L-1 | P-053 L-4（`scripts/` 非包、`python -m` 否决） | 保留既定决定，不处理 |
| L-2 | `test_more_factors.py` 的 `financial_factors/*.pkl` 未探针/不改（超出 UTR 范围） | 维持原状，不改动、不扩展测试范围 |
| 偏离-1 | 不升版本（T1 但脚本 + 工件/文档-only） | 依据 U-3=A 与 P-053 / P-049 先例 |

---

## 7. Step 10 独立审计

| 项 | 结果 |
|---|---|
| 审计方式 | 独立只读子代理（general-purpose）：仅 Read / Grep / Glob + 只读 git（`status` / `diff` / `ls-files` / `show`）；不修改文件、不运行 pytest/python |
| 发现 | **0×P1 / 0×P2 / 4×P3**：P3-1 台账版本引用残留与 P-053 §3 负例时点；P3-2 测试/文档残留 DESIGN v1.3 与 CHECKLIST L14 表述；P3-3 DESIGN/IMPLEMENTATION 行号漂移；P3-4 CHECKLIST 保护面命令缺 `scripts/` 前缀并漏 `requirements.lock` / `p030` |
| 总评 | **PASS_WITH_FIXES**（4 项 P3 全部处置，核心实现/测试/工件/保护面实证通过；无 P1/P2） |
| 复核要点 | D1-D7、INV-1~7、T054-1~15、T053-1~10 回归、生产零变更、工件契约、台账与遗留 |
| 处置 | P3-1：PROGRESS P-052→CHECKLIST v1.2、P-053→v1.5 且动作③改历史+关闭指针；PROJECT_STATUS P-053→v1.5；P-053 CHECKLIST v1.5 §3 负例行加「P-053 时点」与 P-054 行为说明。P3-2：`tests/test_p054_real_artifact_closure.py` 与 IMPLEMENTATION 测试骨架规格引用改 DESIGN v1.5；CHECKLIST 复核行改历史表述。P3-3：DESIGN §3.1/§3.2 与 IMPLEMENTATION I-1~I-8 改「当前行号 + 改动前位置」。P3-4：保护面命令改为 `scripts/convert_legacy_pickles.py` 并补 `requirements.lock`、`scripts/p030_ipca_bayes_research.py`；重跑输出为空 |

---

## 8. 变更记录

| 版本 | 日期 | 变更 |
|---|---|---|
| 1.0 | 2026-12-15 | Step 7 初稿：T054-1~15、INV-1~7、回归矩阵、遗留、审计位 |
| 1.1 | 2026-12-15 | **Step 8 独立复核 PASS_WITH_FIXES（0×P1 / 4×P2 / 7×P3）处置同步**：§1 补 T054-6/8/11/13 加强描述；§3 明确定向/全量命令与预期计数（15/10/234/2679-36-0）并补保护面 `git diff --stat` 核对、`test_more_factors.py` 不运行说明；§3.2 预填旧 `b3_baseline` 精确读数与旧 `p_value_hac`/严格解析读数、新增 `factor_names` 与严格解析行；§3.3 分脚本记录项；§6 编号对齐 DESIGN §7（R-1~R-3 / L-1~L-2 / 偏离-1），明确 L-2 口径；INV-4 引用 `DESIGN §3.5` |
| 1.2 | 2026-12-15 | **Step 9 TDD 回填**：红阶段 12F/3P（P-054）+ 1F/9P（P-053 T053-9）；绿阶段 25 passed；定向 234 passed（79.26 s）；真实脚本 exit 0（50.83 s）与工件实测（6 键、`l1_contributions` 5、`p_value_hac` 空值 0、`rho_step_by_config` 9 配置）；冒烟 exit 0（4.23 s）；`ruff check .` 通过；保护面零变更；§1~§4/§6 回填 |
| 1.3 | 2026-12-15 | **Step 9 自检/实测同步**：引用 DESIGN v1.4 / IMPLEMENTATION v1.3；设计侧 D7 变更记录节订正为 P-052 §9、报告 md 实测未生成口径与 §3.5/R-3 对齐（CHECKLIST 已披露） |
| 1.4 | 2026-12-15 | **Step 9 最终计数 + Step 10 独立只读审计 PASS_WITH_FIXES（0×P1 / 0×P2 / 4×P3）处置**：§7 审计表填实；P3-1 台账与 P-053 v1.5 注记、P3-2 规格引用、P3-3 行号、P3-4 保护面命令订正并复核空输出；补单文件 15 passed（40.65 s）/ 10 passed（19.81 s）与全量 2679/36/0（1033.05 s）；引用 DESIGN v1.5 / IMPLEMENTATION v1.4；status → accepted |
