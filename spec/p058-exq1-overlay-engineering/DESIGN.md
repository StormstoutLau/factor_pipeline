# 设计：exQ1 覆盖层工程化（P-058）

---
id: p058-exq1-overlay-engineering-DESIGN
type: design
version: 1.1
status: verified
date: 2026-12-16
depends: [p058-exq1-overlay-engineering-RESEARCH]
upstream: [p057-regime-capacity-stress-CHECKLIST]
---

> **基于调研**：[RESEARCH.md](./RESEARCH.md) **v1.0**（RQ-1~RQ-4 / F-1~F-10 / U-1~U-4=A）
> **档位**：T1（新增生产模块 `backtest/overlay.py` + 单测 + 对账脚本/JSON/报告 + 版本 3.19.0 + 台账）；**版本**：**3.19.0**（minor，U-2=A）
> **约束**：不新增多头选股 API；不改 `backtest/execution/`、`scripts/verify_capacity_impact.py`、`scripts/verify_long_side_research.py` 默认行为、`out/capacity_impact.json` 锚点、缓存键 `v2.4.0-cache`；零新增依赖

---

## 1. 目标与非目标

**目标**

1. 新增生产模块 `backtest/overlay.py`（纯函数、numpy/pandas、无 I/O、不依赖 `scripts/`），实现 exQ1 负面剔除覆盖层：`build_exq1_overlay_weights` 与 `exq1_overlay_universe`；**不提供任何 top-Q/多头选股 API**。
2. 默认参数（`exclude_frac=0.2`、`tradable` 掩码、`min_mv_rank=None`、`min_amt_rank=None`）下与研究报告 `exQ1_EW_tradable` **逐位对账**：权重与 `verify_long_side_research.weights_exclude_bottom` max_abs_diff=0；`out/long_side_research.json` 指标 diff=0（≤1e-9）；报告公开读数四舍五入一致；`out/capacity_impact.json` base 亦一致。
3. 提供规模/流动性下限参数（`min_mv_rank` / `min_amt_rank`，横截面分位、秩在输入 `universe` 内计算、默认 None 关闭），并在对账脚本中输出 0.3 / 0.5 单下限与双下限敏感性（仅描述）。
4. 新增对账脚本 `scripts/p058_exq1_overlay.py` + 严格 JSON `out/p058_exq1_overlay.json` + 独立报告 `docs/analysis/EXQ1_OVERLAY_ENGINEERING.md` + 合成单测 `tests/test_p058_exq1_overlay.py`；版本升 **3.19.0**（minor）并同步全部版本锚点、README/CHANGELOG、PROJECT_STATUS roadmap #6、PROGRESS。

**非目标**

- 不新增任何多头选股/top-Q API、不把 Q5 包装为可产品化策略（研究 §10-6；U-1=A）。
- 不改研究脚本 `scripts/verify_long_side_research.py` 默认行为或 `out/long_side_research.json` 工件（U-4=A）。
- 不实现绝对值阈值下限（金额/市值）或双口径（U-3=A，留后续）。
- 不改 `backtest/execution/`、容量锚点 `out/capacity_impact.json`、缓存键或数据文件。
- 不对下限敏感性读数做参数推荐/显著性宣称（仅描述性）。

---

## 2. 关键决策

| # | 决策 | 依据 |
|---|---|---|
| **D1** | 新增 `backtest/overlay.py`，公开 API 仅两项：`build_exq1_overlay_weights(factor, ret, universe, *, exclude_frac=0.2, tradable=None, min_mv_rank=None, min_amt_rank=None, market_value=None, amount=None)` 与 `exq1_overlay_universe(universe, *, tradable=None, min_mv_rank=None, min_amt_rank=None, market_value=None, amount=None)`；`__all__` 只含这两项；不定义任何 top-Q/多头选股函数；在 `backtest/__init__.py` 导出同两项 | RESEARCH F-2/F-3/F-10；U-1=A |
| **D2** | 权重语义逐位对齐研究：`eff = universe & tradable? & floor_masks?`；`valid = factor.notna() & ret.notna() & eff`；`ranks = factor.where(valid).rank(axis=1, pct=True)`；`sel = ranks > exclude_frac`；行归一（空行全 0，`div(sum).fillna(0)`）。所有 DataFrame 输入要求 index/columns 与 `factor` 严格相等，否则 `ValueError` | RESEARCH F-3/F-7；`verify_long_side_research.py:165-193` |
| **D3** | 下限语义：`min_mv_rank` / `min_amt_rank` ∈ [0,1) 或 None；秩在**输入 universe（未叠加 tradable/下限前）**内计算：`market_value.where(base_universe).rank(axis=1, pct=True) > threshold`；双下限各自独立在原 universe 上计算后取交集；`tradable` 与下限掩码取交集；`exclude_frac` ∈ [0,1)；阈值缺面板或越界 → `ValueError` | RESEARCH F-4/F-7；U-3=A；`verify_long_side_research.py:421-427` |
| **D4** | 对账脚本 `scripts/p058_exq1_overlay.py`：复用 `verify_long_side_research` 主流程的 `load_market/build_eligible/build_price_factors/cross_section_prep/composite_panel/load_implementability/formation_facts/bench_ew/eval_portfolio` 构建面板与评价；生产覆盖层与研究 `weights_exclude_bottom` 双轨生成权重并逐位比较；基准为有效域 EW（`bench_ew(eff_universe, ret)`）；读取 `--research-json`（默认 `out/long_side_research.json`，缺失时 skip 并 warning）与 `out/capacity_impact.json` 只读对账；输出备份 5 个下限敏感性变体（`min_mv_rank=0.3/0.5`、`min_amt_rank=0.3/0.5`、双 0.3） | RESEARCH F-5/F-6/F-7/F-8；U-4=A |
| **D5** | 产出契约：`out/p058_exq1_overlay.json` 顶层键 `meta, baseline, reconciliation, floor_sensitivity, checks`；复用 `p056.write_strict_json`（`allow_nan=False`、无时间戳）；`render_markdown(payload)` 确定性输出 7 章报告 `docs/analysis/EXQ1_OVERLAY_ENGINEERING.md`（无 `NaN` 字面量/无运行时间戳）；CLI `--data-root` / `--research-json` / `--output-json` 默认 `out/p058_exq1_overlay.json` / `--report-md` 默认 None | U-4=A；P-056/P-057 严格 JSON 纪律 |
| **D6** | 版本 **3.18.3 → 3.19.0**（minor，新能力）：同步 6 个源码/配置 pin（`pyproject.toml`、`__init__.py`、`config_v2.py`、`reporting.py`、`README.md` 新 `### v3.19.0` 段落、`CHANGELOG.md` 新 `## v3.19.0` 段落）+ 全部测试 pin/守卫（含 P-056/P-057 版本守护，历史报告内 `3.18.3` 文本不改）；P-056/P-057 报告/JSON 锚点与 `out/capacity_impact.json` 不变；`test_p058_exq1_overlay.py` 覆盖 T058-1~12 | RESEARCH F-9/F-10；U-2=A |

**已否决**

| 方案 | 否决理由 |
|---|---|
| 根模块 `factor_pipeline.overlay`（方案 B） | U-1=A：根包为因子处理流水线；覆盖层属 `backtest` 子包 |
| 仅独立脚本不进入生产包（方案 C） | U-1=A：不满足工程化与生产 import 契约 |
| 修改 `verify_long_side_research.py` 增加覆盖层路径（方案 D） | U-4=A：改变研究脚本默认行为/输出，且生产模块不应依赖研究脚本 |
| 绝对阈值下限/双口径（方案 E） | U-3=A：研究只用秩口径，默认 None 保对账；留后续 |
| 默认开启 `min_mv_rank=0.3` | 会破坏与研究报告 `exQ1_EW_tradable` 逐位对账（U-3=A 明确默认 None） |
| 新增任何 top-Q/多头选股函数 | 违反研究 §10-6 与 roadmap #6 约束 |

---

## 3. 接口与行为契约

### 3.1 模块 `backtest/overlay.py`

```python
__all__ = ['build_exq1_overlay_weights', 'exq1_overlay_universe']

def exq1_overlay_universe(universe, *, tradable=None, min_mv_rank=None,
                          min_amt_rank=None, market_value=None,
                          amount=None) -> pd.DataFrame: ...

def build_exq1_overlay_weights(factor, ret, universe, *, exclude_frac=0.2,
                               tradable=None, min_mv_rank=None,
                               min_amt_rank=None, market_value=None,
                               amount=None) -> pd.DataFrame: ...
```

- 校验：`factor`/`ret`/`universe` 必须为 DataFrame 且 `ret`/`universe` 的 `index` 与 `columns` 与 `factor` 严格相等，否则 `ValueError`；`tradable`/`market_value`/`amount` 可选，若提供须与 `factor` 对齐，否则 `ValueError`；布尔掩码中的 NaN 视为 False。
- `exq1_overlay_universe`：`base = universe.eq(True)`（布尔掩码 NaN→False，避免 `fillna(False).astype(bool)` 的 pandas 降级 FutureWarning）；`eff = base`；若 `tradable is not None`: `eff &= tradable.eq(True)`；若 `min_mv_rank is not None`: 要求 `market_value is not None`，计算 `rank = market_value.where(base).rank(axis=1, pct=True)`，`eff &= (rank > threshold)`；`min_amt_rank` 同理（基于 `amount.where(base)`）；返回 bool DataFrame（与 `universe` 同索引/列）。
- `build_exq1_overlay_weights`：`eff = exq1_overlay_universe(...)`；`valid = factor.notna() & ret.notna() & eff`；`ranks = factor.where(valid).rank(axis=1, pct=True)`；`sel = ranks > float(exclude_frac)`；`w = sel.astype(float)`；`den = w.sum(axis=1).replace(0.0, np.nan)`；返回 `w.div(den, axis=0).fillna(0.0)`（行和 ∈ {0,1}，非负，空行全 0）。
- 参数校验：`exclude_frac` / `min_mv_rank` / `min_amt_rank` 必须可转 float、有限、∈ [0,1)，否则 `ValueError`；下限非 None 而面板缺失 → `ValueError`。
- 模块只 import `numpy`、`pandas`；不 import `scripts/`、不 import 研究脚本、不做 I/O。
- `backtest/__init__.py` 导出 `build_exq1_overlay_weights` 与 `exq1_overlay_universe`（加入 `__all__`）。

### 3.2 对账脚本 `scripts/p058_exq1_overlay.py`

**导入/路径**：注入 `REPO_ROOT.parent` / `REPO_ROOT` / `scripts/`；导入 `verify_long_side_research as vls`、`verify_layer3_hac_real as vh`、`verify_multifactor_multiyear as vmm`、`verify_portfolio_backtest as vpb`、`p056_multiday_capacity as p056`、`from backtest.overlay import build_exq1_overlay_weights, exq1_overlay_universe`。

**常量**：`REPORT_DATE='2026-12-16'`、`DEFAULT_OUTPUT=REPO_ROOT/'out'/'p058_exq1_overlay.json'`、`RESEARCH_JSON=REPO_ROOT/'out'/'long_side_research.json'`、`ANCHOR_PATH=REPO_ROOT/'out'/'capacity_impact.json'`、`EXCLUDE_FRAC=0.2`、`FLOOR_VARIANTS`（`min_mv_rank_0.3`、`min_amt_rank_0.3`、`min_mv_amt_rank_0.3`、`min_mv_rank_0.5`、`min_amt_rank_0.5`）。

**纯函数/数据流**

```python
def build_overlay_panels(data_root) -> dict: ...
    # 按 vls.main L392-427 构建 factor/ret/mask/tradable/mv_m/amt_m/fidx/fcols；
    # 复用 vls/vmm/vh 函数，不复制研究算法

def summarize_metrics(result: dict) -> dict: ...
    # 从 vls.eval_portfolio 结果抽取对账/报告字段

def published_rounding_check(metrics: dict) -> dict: ...
    # 研究报告公开读数四舍五入核对（n_hold=3459, 17.98%, 15.07%, 3.15%, 4.23,
    # 2.78%, 3.71, TE 2.40%, MDD 22.5%, TO 1.94, SR 0.842）

def build_payload(data_root, research_json=None) -> dict: ...
```

`build_payload`：
1. `panels = build_overlay_panels(data_root)`；`factor/ret/mask/tradable/mv_m/amt_m`。
2. `u_base = mask & tradable`；研究参考权重 `w_ref = vls.weights_exclude_bottom(factor, ret, u_base, frac=0.2)`；生产权重 `w_prod = build_exq1_overlay_weights(factor, ret, mask, exclude_frac=0.2, tradable=tradable)`；`weights_max_abs_diff = (w_prod - w_ref).abs().max().max()`；`eff_prod = exq1_overlay_universe(mask, tradable=tradable)`；`bench = vls.bench_ew(u_base, ret)`；`res_base = vls.eval_portfolio(w_prod, ret, bench, [0,10,20,30], 'exQ1_EW_tradable')`。
3. `baseline`：`summary = summarize_metrics(res_base)`（`n_months`、`n_hold_mean`、`ann_ret_gross`、`bench_ann`、`excess_ann_gross`、`excess_vol`(TE)、`excess_nw_t`、`ir_gross`、`excess_ann_net`、`excess_nw_t_net`、`long_10`：`ann_ret_net/turnover_ann/maxdd_net/sharpe_net/nw_t_net`）、`weights_max_abs_diff`、`n_weights_rows/cols`。
4. `reconciliation`：`research_artifact` 存在则读 `results['exQ1_EW_tradable|all|full']`，逐键 diff（`n_hold_mean, ann_ret_gross, bench_ann, excess_ann_gross, excess_vol, excess_nw_t, ir_gross, excess_ann_net.10, excess_nw_t_net.10, long.10.turnover_ann, long.10.maxdd_net, long.10.sharpe_net, long.10.ann_ret_net, n_months`）≤1e-9；缺失则 `skipped=True` + warning。`published_rounding`：逐项格式化字符串比对（硬编码研究报告公开读数）。`capacity_anchor`：若 `out/capacity_impact.json` 存在，核对 base_net / base_net_t / turnover_ann（≤1e-9）。
5. `floor_sensitivity`：基线 + 5 个下限变体；每个用生产 `build_exq1_overlay_weights` 与 `exq1_overlay_universe`，bench=`vls.bench_ew(eff_universe, ret)`，`eval_portfolio`；输出 `params`、`summary`、`n_hold_mean`；并对每个变体核对：`w>=0`、行和 ∈{0,1}、持仓 ⊆ eff_universe、下限变体持仓不含 `rank<=threshold` 标的（floor_exclusions_ok）。
6. `checks`：`weights_row_sum_ok`（基线+全部变体）、`overlay_matches_research`（max_abs_diff==0）、`research_artifact_reconcile`（skip 视为 ok+skipped）、`published_rounding_ok`、`capacity_anchor_reconcile`、`floor_exclusions_ok`、`no_top_selection_api`（`backtest.overlay.__all__` 仅允许两项且无 top-Q 名称）。真实运行预期 7/7 通过。
7. `meta`：`p058, report_date, package_version('3.19.0'), sample_start/end, n_months, n_cols, fee_bps, exclude_frac, floor_defaults(None), floor_variants, data_root(路径文本), research_json(相对路径或 None), warnings`；warnings 含下限敏感性仅描述、研究工件缺失/使用提示、无多头选股 API 声明。
8. `render_markdown(payload)` 输出 7 章：`§1 核心结论`、`§2 模块与 API 契约`、`§3 默认口径逐位对账`、`§4 规模/流动性下限敏感性`、`§5 合规边界（不新增多头选股 API）`、`§6 限制与观察`、`§7 复现`。报告明确下限敏感性非参数推荐、TE=excess_vol、MDD/turnover 为 10bp 长腿指标、数据窗口 2020-01-31~2026-01-31。

**CLI**：`--data-root`（默认 `vls.DATA_ROOT`）/ `--research-json`（默认 `out/long_side_research.json`）/ `--output-json`（默认 `out/p058_exq1_overlay.json`）/ `--report-md`（默认 None）；`--help` exit 0；异常返回 2；checks 失败返回 1。

### 3.3 测试 `tests/test_p058_exq1_overlay.py`（T058-1~12）

合成夹具（不依赖 `E:\`）：
- T058-1 默认口径：10 列合成面板（factor=1..10，ret 常数），`exclude_frac=0.2` 剔除最低 2 列、持仓 8 列等权 1/8；与 `verify_long_side_research.weights_exclude_bottom` 逐位一致；行和∈{0,1}、非负；全 False universe 行全 0。
- T058-2 `tradable` 掩码：高 factor 但 tradable=False 的股票不持仓且在因子秩域外；持仓只含 tradable。
- T058-3 `min_mv_rank`：`exq1_overlay_universe` 与权重只保留 `mv_rank > threshold`；rank 在输入 universe 内计算（含 tradable=False 股票参与 rank）；`None` 与无下限逐位相同。
- T058-4 `min_amt_rank` 与双下限：独立交集（构造 mv 升/amt 降，双 0.3 应保留 4..7 列），验证非顺序重排。
- T058-5 参数校验：越界/缺面板/非 DataFrame/对齐不一致 → ValueError。
- T058-6 无多头选股 API：`__all__` 仅 2 项；模块不含 `weights_top_quantile`/`weights_top_n`/`build_top_quantile_weights` 等；`backtest.build_exq1_overlay_weights` 可导入。
- T058-7 模块独立性：源码仅 import numpy/pandas，不含 `verify_`/`scripts`/`p056`。
- T058-8 脚本 CLI `--help` exit 0 + 函数导出契约。
- T058-9 报告契约（真实生成后）：标题/§1~§7/关键 token（`3459`、`17.98%`、`15.07%`、`3.15%`、`4.23`、`2.78%`、`3.71`、`2.40%`、`22.50%`、`1.94`、`0.842`、`3.19.0`、`min_mv_rank`、`min_amt_rank`、`backtest/overlay.py`、`不新增多头选股 API`、`LONG_SIDE_PORTFOLIO_RESEARCH.md`、`0.000000`、`max_abs_diff`）/无 `NaN`/无 `generated_at`。
- T058-10 roadmap #6 ✅ + PROGRESS P-058 done + 报告文件名。
- T058-11 版本 3.19.0：6 文件 pin + README/CHANGELOG 段落顺序 + `__version__`；缓存键 `v2.4.0-cache`；P-046 默认不变；`out/capacity_impact.json` 锚点未被写入（源码契约）。
- T058-12 源码契约：脚本默认输出 `out/p058_exq1_overlay.json`、只读研究工件/锚点（无 write）、复用 `verify_long_side_research`、`from backtest.overlay import build_exq1_overlay_weights`、`p056.write_strict_json`、`render_markdown`、`--report-md/--output-json`、`FLOOR_VARIANTS`。

---

## 4. 不变式（INV-1~8）

| # | 判据 | 验证 |
|---|---|---|
| INV-1 | 默认口径权重与研究 `weights_exclude_bottom` 逐位一致（max_abs_diff=0）；行和 ∈{0,1}、非负、空行全 0 | T058-1、真实运行 `checks.overlay_matches_research` |
| INV-2 | `tradable=False` 标的不持仓且不进入因子秩计算域 | T058-2 |
| INV-3 | 下限秩在输入 `universe` 内计算；`rank > threshold` 才保留；双下限独立交集；默认 None 关闭 | T058-3/4 |
| INV-4 | 非法参数（越界/缺面板/对齐不一致/非 DataFrame）全部 ValueError | T058-5 |
| INV-5 | 不新增多头选股 API：`__all__` 仅覆盖层两项，无 top-Q 函数；模块纯 numpy/pandas 不依赖 scripts | T058-6/7 |
| INV-6 | 与 `out/long_side_research.json` 14 项指标 diff ≤1e-9、报告公开读数四舍五入一致、`out/capacity_impact.json` base 3 项一致 | 真实运行 `reconciliation`/`checks` |
| INV-7 | 严格 JSON 无 NaN/Inf/时间戳；报告 7 章确定性；下限敏感性全部行和/排除/持仓域自洽 | `checks.floor_exclusions_ok`、T058-9 |
| INV-8 | 版本 3.19.0 全部 pin/守卫同步；缓存键/P-046 默认/容量锚点未变；保护面零改动（除设计内文件） | T058-11/12；`git diff` 复核 |

---

## 5. 回退

删除 `backtest/overlay.py`、`tests/test_p058_exq1_overlay.py`、`scripts/p058_exq1_overlay.py`、`docs/analysis/EXQ1_OVERLAY_ENGINEERING.md`、`spec/p058-exq1-overlay-engineering/`；还原 `backtest/__init__.py` 导出；版本 3.19.0 回退为 3.18.3（6 pin + 测试 pin/守卫 + README/CHANGELOG 新段落）；还原 `docs/PROGRESS.md` P-058 行与 `docs/PROJECT_STATUS.md` roadmap #6/§1/§2 摘要；删除本地 `out/p058_exq1_overlay.json`（不跟踪）；无数据/依赖/缓存键变更。

---

## 6. 风险与遗留

| # | 项 | 处置 |
|---|---|---|
| R-1 | 下限敏感性为单一样本（2020-2026）描述性读数 | 报告/JSON 标注「仅敏感性、不构成参数推荐」 |
| R-2 | 下限秩随输入 universe 变化 | API 文档+测试明确；研究口径 `mask` 下秩 |
| R-3 | 生产模块不含评价器/基准 | 设计边界；对账脚本复用研究 `eval_portfolio` |
| R-4 | 3.19.0 升版测试 pin 同步面大（74 处含转义 regex） | 分文件同步 + 全量回归；历史报告/JSON 内 3.18.3 不改 |
| L-1 | 绝对阈值下限未纳入（U-3=A） | 留后续 |
| L-2 | `out/long_side_research.json` 缺失时对账仅锚点/公开读数 | 脚本 skip+warning |
| L-3 | 真实对账耗时 ~60 s | 合成测试不依赖 `E:\`；记录耗时 |

---

## 7. 变更记录

| 版本 | 日期 | 变更 |
|---|---|---|
| 1.0 | 2026-12-16 | Step 3 初稿：D1-D6、§3 接口契约、INV-1~8、T058-1~12、回退、风险遗留 |
| 1.1 | 2026-12-16 | Step 9 实施对齐订正：§3.1 布尔掩码口径 `.eq(True)`（避免 pandas 降级 FutureWarning）；§3.2 `FLOOR_VARIANTS` 标签 `both_0.3`→`min_mv_amt_rank_0.3`；§3.3 T058-9 token 与测试实际一致（`3459`/`22.50%`/`0.000000`/`max_abs_diff` 等） |
