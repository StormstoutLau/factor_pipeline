# 实施：exQ1 覆盖层工程化（P-058）

---
id: p058-exq1-overlay-engineering-IMPLEMENTATION
type: implementation
version: 1.2
status: verified
date: 2026-12-16
depends: [p058-exq1-overlay-engineering-DESIGN]
upstream: [p057-regime-capacity-stress-CHECKLIST]
---

> **基于设计**：[DESIGN.md](./DESIGN.md) **v1.1**（D1-D6 / INV-1~8 / T058-1~12）
> **档位**：T1；**版本**：**3.19.0**（minor，新能力；U-2=A）
> **落地文件**：新增 `backtest/overlay.py`、`scripts/p058_exq1_overlay.py`、`tests/test_p058_exq1_overlay.py`、`docs/analysis/EXQ1_OVERLAY_ENGINEERING.md`；更新 `backtest/__init__.py` 导出、6 个版本 pin + 13 个测试文件版本 pin/守卫、`docs/PROGRESS.md`、`docs/PROJECT_STATUS.md`、`README.md`、`CHANGELOG.md`；spec 四文档；本地 `out/p058_exq1_overlay.json`（不跟踪）

---

## 1. 落点

| # | 文件 | 位置 | 改动 |
|---|---|---|---|
| I-1 | `backtest/overlay.py` | 新建（生产模块） | `build_exq1_overlay_weights`、`exq1_overlay_universe`；`__all__` 仅两项；纯 numpy/pandas、无 I/O、不依赖 `scripts/`；**不新增多头选股 API** |
| I-2 | `backtest/__init__.py` | 导入 + `__all__` | 新增两项覆盖层 API 导出（`# 组合覆盖层（P-058）`） |
| I-3 | `scripts/p058_exq1_overlay.py` | 新建 | 对账脚本：`build_overlay_panels`、`summarize_metrics`、`published_rounding_check`、`reconcile_research_artifact`、`reconcile_capacity_anchor`、`build_payload`、`render_markdown`、`main`（CLI） |
| I-4 | `tests/test_p058_exq1_overlay.py` | 新建 | T058-1~12：合成单测（默认公式/tradable/分位下限/双下限/参数校验/无选股 API/模块独立性）+ CLI/源码契约 + 报告/台账/版本守护 |
| I-5 | `docs/analysis/EXQ1_OVERLAY_ENGINEERING.md` | 新建 | 独立报告（脚本 `--report-md` 确定性生成；7 章；无运行时间戳/无 `NaN`） |
| I-6 | 版本 pin（6 文件） | 修改 | `pyproject.toml` / `__init__.py` / `config_v2.py` / `reporting.py` → `3.19.0`；`README.md` 新增 `### v3.19.0` 段；`CHANGELOG.md` 新增 `## v3.19.0` 段（位于 v3.18.3 之前） |
| I-7 | 测试 pin/守卫（13 文件） | 修改 | `tests/test_backtest/verify_fix3_manual.py`、`tests/test_fix3_version_unification.py`、`tests/test_p042a_types_config_cleanup.py`、`tests/test_p042b_ci_adapters.py`、`tests/test_p042c_static_gate_tightening.py`、`tests/test_p042d_ruff_wide_rules.py`、`tests/test_p051_rho_step_integrity.py`、`tests/test_p052_rho_step_multifactor.py`、`tests/test_p053_ablation_artifact_repro.py`、`tests/test_p054_real_artifact_closure.py`、`tests/test_p055_ablation_script_closure.py`、`tests/test_p056_multiday_capacity.py`、`tests/test_p057_regime_capacity.py`（plain + 转义 regex 同步；P-056/P-057 历史 token `3.18.3` 保留） |
| I-8 | `docs/PROGRESS.md` / `docs/PROJECT_STATUS.md` | P-058 行 / §1 版本路基 + roadmap #6 + §2 优先级视图 | P-058 done + 证据；§1 新增 `v3.19.0` 行并更新当前标记；roadmap #6 ✅ 完成（P-058，2026-12-16）；§2 标题/待办范围/P3 摘要同步 |
| I-9 | `spec/p058-exq1-overlay-engineering/` | 新建 | RESEARCH / DESIGN / IMPLEMENTATION / CHECKLIST 四文档 |
| I-10 | `out/p058_exq1_overlay.json` | 本地工件（不跟踪） | 严格 JSON 证据（无 NaN/Inf、无时间戳） |
| I-11 | 保护面 | 零改动 | 不改 `backtest/execution/`、`scripts/verify_capacity_impact.py`、`scripts/verify_long_side_research.py` 默认行为、`out/capacity_impact.json` 锚点、缓存键 `v2.4.0-cache`；零新增依赖 |

---

## 2. 代码与配置

### 2.1 `backtest/overlay.py`（I-1）

**模块约束**：仅 `import numpy as np` / `import pandas as pd`；`__all__ = ['build_exq1_overlay_weights', 'exq1_overlay_universe']`；无 I/O、无 `scripts/`/研究脚本 import。

**校验助手**

```python
def _require_frame(name, frame, index, columns):  # DataFrame + index/columns 严格相等，否则 ValueError
def _validate_unit_interval(value, name):         # float 可转、有限、∈ [0,1)，否则 ValueError
def _bool_frame(name, frame, index, columns):     # 校验后返回 frame.eq(True)（布尔掩码 NaN→False）
```

**`exq1_overlay_universe(universe, *, tradable=None, min_mv_rank=None, min_amt_rank=None, market_value=None, amount=None)`**

- `base = universe.eq(True)`；`eff = base`；`tradable` 提供则 `eff &= tradable.eq(True)`。
- `min_mv_rank` / `min_amt_rank` 非 None 时：校验 ∈ [0,1)；要求对应面板 `market_value` / `amount` 已提供且与 `universe` 对齐；秩在**输入 universe（未叠加 tradable/下限前）**内计算：`rank = panel.where(base).rank(axis=1, pct=True)`；`eff &= (rank > threshold)`；双下限各自独立在原 `base` 上计算后取交集。
- 返回与 `universe` 同索引/列的 bool DataFrame。

**`build_exq1_overlay_weights(factor, ret, universe, *, exclude_frac=0.2, tradable=None, min_mv_rank=None, min_amt_rank=None, market_value=None, amount=None)`**

- 校验 `factor`/`ret`/`universe` 为 DataFrame 且 index/columns 严格对齐；`exclude_frac` 校验 ∈ [0,1)。
- `eff = exq1_overlay_universe(...)`；`valid = factor.notna() & ret.notna() & eff`；`ranks = factor.where(valid).rank(axis=1, pct=True)`；`sel = ranks > exclude_frac`。
- `w = sel.astype(float)`；`den = w.sum(axis=1).replace(0.0, np.nan)`；返回 `w.div(den, axis=0).fillna(0.0)`（行和 ∈ {0,1}，非负，空行全 0）。
- 默认参数（`exclude_frac=0.2`、无下限）与 `verify_long_side_research.weights_exclude_bottom` 语义逐位一致；`tradable` 掩码叠加方式与 `exQ1_EW_tradable`（`u = mask & tradable`）等价，因 `valid` 同时要求 `factor`/`ret` 非缺失且 `ranks` 以 `valid` 为域，`tradable=False` 标的不持仓且不进入因子秩域。

### 2.2 `scripts/p058_exq1_overlay.py`（I-3）

**路径与导入**：注入 `REPO_ROOT.parent` / `REPO_ROOT` / `scripts/`；导入 `verify_long_side_research as vls`、`verify_layer3_hac_real as vh`、`verify_multifactor_multiyear as vmm`、`verify_portfolio_backtest as vpb`、`p056_multiday_capacity as p056`、`from backtest.overlay import build_exq1_overlay_weights, exq1_overlay_universe`。

**常量**：`REPORT_DATE='2026-12-16'`、`EXCLUDE_FRAC=0.2`、`FEE_BPS=[0,10,20,30]`、`FEE_REF=10`、`DEFAULT_OUTPUT=REPO_ROOT/'out'/'p058_exq1_overlay.json'`、`RESEARCH_JSON=REPO_ROOT/'out'/'long_side_research.json'`、`ANCHOR_PATH=REPO_ROOT/'out'/'capacity_impact.json'`、`FLOOR_VARIANTS`（`min_mv_rank_0.3`、`min_amt_rank_0.3`、`min_mv_amt_rank_0.3`、`min_mv_rank_0.5`、`min_amt_rank_0.5`）、`FORBIDDEN_SELECTION_API`。

**核心函数**

```python
def build_overlay_panels(data_root): ...
    # 复刻 vls.main L392-427：load_market/build_eligible/build_price_factors/
    # month_end/cross_section_prep/composite_panel/load_implementability/
    # formation_facts；mv_m=month_end(mv)；amt_m=month_end(amount>0 的 21 日滚动均值)
def summarize_metrics(result): ...          # 从 vls.eval_portfolio 抽取 14 项对账字段 + long_10
def published_rounding_check(metrics): ...  # 11 项公开读数四舍五入核对（带展示容差）
def reconcile_research_artifact(metrics, research_json): ...
    # results['exQ1_EW_tradable|all|full'] 14 项≤1e-9；缺失/缺行 → skipped + warning
def reconcile_capacity_anchor(metrics, anchor_path=ANCHOR_PATH): ...
    # results.exQ1_EW_tradable.base 的 base_net/base_net_t/turnover_ann ≤1e-9
def build_payload(data_root, research_json=None): ...
def render_markdown(payload): ...           # 7 章确定性报告
```

**`build_payload` 数据流**

1. `panels = build_overlay_panels(data_root)`；`u_base = mask & tradable`。
2. `w_ref = vls.weights_exclude_bottom(factor, ret, u_base, frac=0.2)`；`w_prod = build_exq1_overlay_weights(factor, ret, mask, exclude_frac=0.2, tradable=tradable)`；`weights_max_abs_diff = (w_prod - w_ref).abs().max().max()`；`bench = vls.bench_ew(u_base, ret)`；`res_base = vls.eval_portfolio(w_prod, ret, bench, FEE_BPS, 'exQ1_EW_tradable')`。
3. `baseline`：`label/params/metrics/weights_max_abs_diff/weights_shape/published_rounding`。
4. `reconciliation`：`research_artifact`（14 项 diff）+ `capacity_anchor`（3 项 diff）。
5. `floor_sensitivity`：baseline + 5 个下限变体；每个用生产 `exq1_overlay_universe` + `build_exq1_overlay_weights` 生成有效域与权重，基准 `bench_ew(eff, ret)`，`eval_portfolio`；核对行和/非负/持仓⊆有效域/不持仓 `rank<=threshold` 标的（`_weights_invariants`、`_floor_violations`）。
6. `checks` **7 项**：`weights_row_sum_ok`、`overlay_matches_research`、`research_artifact_reconcile`、`published_rounding_ok`、`capacity_anchor_reconcile`、`floor_exclusions_ok`、`no_top_selection_api`。
7. `meta`：`p058/report_date/package_version/sample_start/sample_end/n_months/n_cols/fee_bps/fee_ref_bps/exclude_frac/floor_defaults/floor_variants/data_root/research_json/warnings`。
8. `p056.write_strict_json`（`allow_nan=False`、无时间戳）+ `render_markdown`（7 章）。

**CLI**：`--data-root`（默认 `vls.DATA_ROOT`）/ `--research-json`（默认 `out/long_side_research.json`）/ `--output-json`（默认 `out/p058_exq1_overlay.json`）/ `--report-md`（默认 None）；`--help` exit 0；异常返回 2；checks 失败返回 1。

**真实运行**（2026-12-16）：`python scripts/p058_exq1_overlay.py --research-json out/long_side_research.json --output-json out/p058_exq1_overlay.json --report-md docs/analysis/EXQ1_OVERLAY_ENGINEERING.md` → **exit 0**；首次（3.18.3 版）87.97 s；升版 3.19.0 + FutureWarning 修复后刷新 exit 0（无 warning）；`checks` **7/7 通过**；JSON 5 顶层键（`meta/baseline/reconciliation/floor_sensitivity/checks`；20,255 B；严格解析无非有限值/无时间戳）；报告 7 章（8,909 B）。

**关键真实读数**

- 默认口径：`weights_max_abs_diff=0.0`；`exQ1_EW_tradable|all|full`：n_months 72、持仓 3458.89、多头年化 17.98%、基准 15.07%、毛超额 +3.15%（NW t 4.23）、TE 2.41%、10bp 净超额 +2.78%（t 3.71）、换手 1.944、MDD 22.50%、SR(净10) 0.842。
- 对账：`out/long_side_research.json` 14 项 `max_abs_diff` 全 0.0；`out/capacity_impact.json` base 3 项（base_net/base_net_t/turnover_ann）全 0.0；公开读数 11 项通过（`nonexact=['te']`：报告 2.40% vs 精确值 2.4051% 展示尾数差，容差 0.01pp 内，报告 §3.2 脚注披露）。
- 下限敏感性（10bp，10bp 净超额/净 t/换手/MDD）：baseline 3459 / 17.98% / +3.15% / 4.23 / +2.78% / 3.71 / 2.41% / 1.94 / 22.50%；`min_mv_rank_0.3` 2466 / 14.17% / +3.61% / 5.01 / +3.22% / 4.45 / 2.49% / 2.00 / 23.95%；`min_amt_rank_0.3` 2451 / 13.96% / +3.70% / 5.27 / +3.13% / 4.45 / 2.37% / 2.89 / 26.53%；`min_mv_amt_rank_0.3` 2073 / 13.00% / +3.86% / 5.45 / +3.34% / 4.70 / 2.48% / 2.64 / 28.31%；`min_mv_rank_0.5` 1767 / 12.31% / +3.08% / 3.46 / +2.69% / 3.01 / 2.78% / 2.01 / 27.24%；`min_amt_rank_0.5` 1756 / 11.64% / +4.33% / 5.69 / +3.69% / 4.85 / 2.47% / 3.26 / 33.14%。仅描述、不构成参数推荐。

### 2.3 测试（I-4）

`tests/test_p058_exq1_overlay.py`（T058-1~12，合成夹具不依赖 `E:\`）：

- T058-1 `test_default_matches_research_formula`：10 列合成面板剔除最低 20%（2 只）→ 8 只等权 1/8；全 False universe 行全 0；与 `verify_long_side_research.weights_exclude_bottom` `atol=0` 逐位一致；NaN 过滤单只有效股票权重 1.0。
- T058-2 `test_tradable_mask_excludes_holdings`：`tradable=False` 不持仓且在秩域外（有效 8 只剔除 a，7 只等权 1/7；eff 计数 8）。
- T058-3 `test_min_mv_rank_floor`：mv 1..10、`min_mv_rank=0.3` 保留 rank>0.3（7 列）再负剔 20% → 持仓 6 列 1/6；`None` 与无下限逐位相同；秩在原始 universe（含 `tradable=False` 列）计算边界（threshold 0.2 时 b 的 rank=0.2 不保留）。
- T058-4 `test_min_amt_rank_and_combined_floors`：amt 降序 `min_amt_rank=0.3` 保留 a..g；双下限独立交集（mv>0.3 → d..j；amt>0.3 → a..g；交集 d,e,f,g）再负剔 → 持仓 d..g 等权 0.25。
- T058-5 `test_parameter_validation`：`exclude_frac∈{-0.01,1.0,1.5,'x',None}`、下限缺面板、下限 1.0/-0.1、非 DataFrame、ret/universe/tradable/market_value 对齐不一致、`exq1_overlay_universe` 非 DataFrame → `ValueError`。
- T058-6 `test_no_top_selection_api`：`__all__` 仅两项；无 `weights_top_quantile`/`weights_top_n`/`build_top_quantile_weights`/`select_top_quantile`；`backtest.build_exq1_overlay_weights`/`exq1_overlay_universe` 可调用。
- T058-7 `test_module_independence`：AST 扫描 `backtest/overlay.py` 仅 import `numpy`/`pandas`（无相对/越级 import）；无 `import verify_`/`from verify_`/`p056`。
- T058-8 `test_cli_help_and_import_contract`：7 个脚本函数导出；`--help` exit 0 与 4 参数（`--output-json`/`--report-md`/`--research-json`/`--data-root`）。
- T058-9 `test_report_md_contract`：标题/§1~§7/关键 token（`3459`、`17.98%`、`15.07%`、`3.15%`、`4.23`、`2.78%`、`3.71`、`2.40%`、`22.50%`、`1.94`、`0.842`、`3.19.0`、`min_mv_rank`、`min_amt_rank`、`backtest/overlay.py`、`不新增多头选股 API`、`LONG_SIDE_PORTFOLIO_RESEARCH.md`、`0.000000`、`max_abs_diff`）/无 `NaN`/无 `generated_at`。
- T058-10 `test_roadmap_and_progress`：PROJECT_STATUS roadmap #6 行含 `P-058`+`✅`+`EXQ1_OVERLAY_ENGINEERING`；PROGRESS P-058 行含 `done`+报告名。
- T058-11 `test_version_3190_and_guards`：6 文件 pin（`pyproject.toml`/`__init__.py`/`config_v2.py`/`reporting.py`/`README.md` `### v3.19.0`/`CHANGELOG.md` `## v3.19.0` 位于 v3.18.3 前）；缓存键 `v2.4.0-cache`；`out/capacity_impact.json` 锚点未被写入（源码契约）；P-046 默认（`cost_quantile='p95'`/`execution_days=1`/`p_cap=0.10`/`d_max=5`）；`factor_pipeline.__version__=='3.19.0'`。
- T058-12 `test_source_contract`：脚本复用 `vls`/`p056`/`backtest.overlay`、`p056.write_strict_json`、默认输出独立、`ANCHOR_PATH`/`RESEARCH_JSON` 只读、`published_rounding_check`/`FLOOR_VARIANTS`/`render_markdown`/CLI 4 参数；`backtest/overlay.py` 含两项 API、无 `def weights_top`。

### 2.4 报告（I-5）

`render_markdown(payload)` 确定性输出 7 章（无运行时间戳、无 `NaN` 字面量）：§1 核心结论 / §2 模块与 API 契约 / §3 默认口径逐位对账（3.1 表格 + 3.2 公开读数 + 3.3 容量锚点）/ §4 规模/流动性下限敏感性 / §5 合规边界（不新增多头选股 API）/ §6 限制与观察 / §7 复现。

---

## 3. 测试与命令

| 命令 | 预期 | 实测 |
|---|---|---|
| `python -m pytest tests/test_p058_exq1_overlay.py -q`（首次/红） | 报告/台账/版本未同步红 | **3 failed / 9 passed**（5.02 s；T058-9 报告缺失、T058-10 roadmap/PROGRESS、T058-11 版本 3.19.0 未升） |
| 同上（报告刷新/版本升版/台账同步后） | 12 passed | **12 passed**（3.25 s；版本同步/ruff 清理后复跑 3.36 s） |
| `python scripts/p058_exq1_overlay.py --research-json out/long_side_research.json --output-json out/p058_exq1_overlay.json --report-md docs/analysis/EXQ1_OVERLAY_ENGINEERING.md` | exit 0；严格 JSON；7 checks 通过；报告生成 | **exit 0**（首次 87.97 s @3.18.3；升版 3.19.0 后刷新 exit 0 无 warning）；JSON 5 顶层键、严格解析无非有限值/无时间戳（20,255 B）；`checks` **7/7**；报告 7 章（8,909 B） |
| `python -m pytest tests/test_p042a_types_config_cleanup.py tests/test_p042b_ci_adapters.py tests/test_p042c_static_gate_tightening.py tests/test_p051_rho_step_integrity.py tests/test_p052_rho_step_multifactor.py tests/test_p053_ablation_artifact_repro.py tests/test_p054_real_artifact_closure.py tests/test_p055_ablation_script_closure.py tests/test_p056_multiday_capacity.py tests/test_p057_regime_capacity.py tests/test_fix3_version_unification.py -q` | 全绿 | **153 passed**（112.58 s） |
| `python tests/test_backtest/verify_fix3_manual.py` | 5/5 通过 | **5/5 通过**（6/6 预期位置 3.19.0，缓存独立） |
| `ruff check .` | 通过 | **All checks passed!** |
| `python -m pytest tests -q`（全量，分段覆盖） | 0 新增失败 | **2725 passed / 36 skipped / 0 failed**（2761 nodes = 基线 2749 + 12；11 段文件集合覆盖全部 2755 测试：2725 passed / 30 skipped + 6 个采集阶段 skip 模块；0 failed） |
| 保护面 `git diff --stat -- backtest/execution requirements.txt requirements.lock scripts/verify_capacity_impact.py scripts/verify_long_side_research.py scripts/convert_legacy_pickles.py scripts/p030_ipca_bayes_research.py` | 空 | **空**（新增 `backtest/overlay.py` + 导出为设计内改动） |
| `out/capacity_impact.json` 锚点 SHA256 | 保持不变（`597979DC…`） | **`597979DC7D6B4078145399C050EB2EE6D4847B1A95E335412D9EACC5F135E8E5`**（未变） |

**全量回归执行说明**（2026-12-16）：首次后台 `pytest tests -q` 运行至 ~84% 时执行会话中断（进程未保留汇总行），日志仅暴露 1 处失败 `test_p054_real_artifact_closure.py::test_legacy_leftovers_closed`——根因为 PROJECT_STATUS §2 待办范围被同步为 `P-001 ~ P-058`，而该 T054-13 历史守卫断言 `P-001 ~ P-055`；按「不改历史测试」原则还原为 `P-001 ~ P-055`（P-058 已在 §1 版本路基/roadmap #6/§2 P3 摘要登记），P-054+P-058 复跑 **27 passed**（59.71 s）。随后按收集顺序分 11 段（文件集合覆盖全部 2755 条收集测试）执行，合计 **2725 passed / 30 skipped / 0 failed**，另 6 个采集阶段 skip 模块（`test_data_bridge` / `test_e2e_cached_pipeline` / `test_p0_duckdb_pivot` / `test_p0_parallel` / `test_p1_adaptive_min_dates` / `test_pipeline_integration`）**6 skipped**，合计 **2725 passed / 36 skipped / 0 failed**（2761 nodes = P-057 基线 2749 + T058 12）。`tests/test_p3_phase4_integration.py` 的 optuna 用例单段耗时约 10 分钟（超时转后台后正常完成），无失败。

---

## 4. 文档与台账

- `spec/p058-exq1-overlay-engineering/`：RESEARCH / DESIGN / IMPLEMENTATION / CHECKLIST 四文档。
- `docs/PROGRESS.md`：P-058 行 done + 四文档版本 + T058 计数 + 真实运行读数 + 全量/审计。
- `docs/PROJECT_STATUS.md`：§1 版本路基新增 `v3.19.0` 行并更新「当前在 v3.19.0」标记；roadmap #6 标 ✅ 完成（P-058，2026-12-16）并链接新报告/CHECKLIST；§2 标题/待办范围/P3 摘要同步。
- `README.md` / `CHANGELOG.md`：新增 v3.19.0 段落（位于 v3.18.3 前）。
- 不新增 ADR；不改数据/依赖。
- Step 10 独立只读审计：**PASS_WITH_FIXES**（0×P1 / 0×P2 / 3×P3 收口中事项，均已回填；无代码/口径/一致性实质缺陷）。

---

## 5. 回退

见 [DESIGN §5](./DESIGN.md)：删除 `backtest/overlay.py`、`scripts/p058_exq1_overlay.py`、`tests/test_p058_exq1_overlay.py`、`docs/analysis/EXQ1_OVERLAY_ENGINEERING.md`、`spec/p058-exq1-overlay-engineering/`；还原 `backtest/__init__.py` 导出；版本回退 `3.19.0 → 3.18.3`（6 pin + 13 测试文件 pin/守卫 + README/CHANGELOG 新段落）；还原 PROGRESS/PROJECT_STATUS；删除本地 `out/p058_exq1_overlay.json`（不跟踪）；无数据/依赖/缓存键变更。

---

## 6. 未决/遗留

| # | 项 | 处置 |
|---|---|---|
| L-1 | 下限敏感性为单一样本（2020-2026）描述性读数 | 报告 §4/§6 与 JSON `meta.warnings` 标注仅描述、不构成参数推荐 |
| L-2 | 下限秩随输入 universe 变化 | API 文档 + T058-3 边界测试 + 报告 §2/§6 披露 |
| L-3 | 生产模块不含评价器/基准 | 设计边界；对账脚本复用 `eval_portfolio`/`bench_ew` |
| L-4 | 3.19.0 升版测试 pin 同步面大（13 测试文件） | 机械替换 + 153 passed 版本/守卫组合 + 全量回归验证；历史 P-056/P-057 报告内 3.18.3 保留 |
| L-5 | TE 公开读数 2.40% 与工件精确值 2.4051% 展示尾数差 0.01pp | `published_rounding_check` 容差 0.01 展示单位 + 报告 §3.2 脚注披露；以工件精确值为准 |
| L-6 | 绝对值下限（金额/市值）未纳入（U-3=A） | 留后续；本批按分位口径 |
| L-7 | 真实对账耗时 ~88 s（数据加载为主） | 合成测试不依赖 `E:\`；记录耗时 |

---

## 7. 变更记录

| 版本 | 日期 | 变更 |
|---|---|---|
| 1.0 | 2026-12-16 | Step 5/9 初稿/实测回填：I-1~I-11、核心函数、真实运行读数（exit 0、checks 7/7）、T058 红→绿、版本 3.19.0、ruff/保护面/锚点；全量与审计待回填 |
| 1.1 | 2026-12-16 | Step 10 收口：全量回归 2725 passed / 36 skipped / 0 failed（分段覆盖，2761 nodes = 基线 +12；首轮暴露 T054-13 台账断言失败已还原并复跑通过）回填；Step 10 审计 PASS_WITH_FIXES（0×P1/0×P2/3×P3 收口中事项）回填；DESIGN 对齐 v1.1 |
| 1.2 | 2026-12-16 | 异构复审（RULE-5）2×P3 处置：`published_rounding_check` docstring「展示単位」→「展示单位」；`build_payload` 下限循环 `use_tradable` 冗余三元简化为 `tradable`；独立探针 88 项对账全通过；修复后重生成工件逐位不变（JSON `28A42909…` / 报告 `E601C9C8…`）、T058 12 passed（3.11 s）、ruff 通过、锚点未变 |
