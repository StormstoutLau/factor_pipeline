# 设计：流动性 regime / 极端月 exQ1 容量压力测试（P-057）

---
id: p057-regime-capacity-stress-DESIGN
type: design
version: 1.2
status: verified
date: 2026-12-16
depends: [p057-regime-capacity-stress-RESEARCH]
upstream: [p056-multiday-capacity-recompute-CHECKLIST]
---

> **基于调研**：[RESEARCH.md](./RESEARCH.md) **v1.0**（RQ-1~RQ-4 / F-1~F-14 / U-1~U-4=A）
> **档位**：T1（`scripts/p057_regime_capacity.py` + `tests/test_p057_regime_capacity.py` + 报告/spec/台账）；**版本**：保持 **3.18.3**（不升版本）
> **约束**：不改 `backtest/execution/`、不改 `scripts/verify_capacity_impact.py` 默认路径、不改 `out/capacity_impact.json` 锚点、零新增依赖、不改数据文件

---

## 1. 目标与非目标

**目标**

1. 复用 `verify_capacity_impact.build_panels` 日频面板与 `p056_multiday_capacity` 工具（严格 JSON、标定加载、参与率/容量/多日冲击/执行天数），对 `exQ1_EW_tradable` 按月末全市场 21 日 ADV 合计五分位（Q1 最差→Q5）与两个极端月（2024-02、2024-08）复算 p50/p95/p99 参与率、cap 5/10/20% 容量、流动性分层 cap10 与 h=1 锚点（AUM=100 亿）描述性冲击/净超额。
2. 直接复用 `backtest.execution.shell.runner` 的既有机制函数：`regime_capacity`（min_regime/median）、`apply_kappa`（κ∈{1.0,1.5,2.0} co-impact 情景作用于最差 regime p95）、`average_capacity`（AveW 4 窗等权均值 + spread>0.30 降级规则，按容量口径折算后聚合）。
3. 给出 h=2/3 固定均匀拆分的容量缩放对照（复用 P-056 的 `cap_h = h × cap_1` 缩放律，不重算延迟成本与净超额）。
4. 输出确定性严格 JSON（`out/p057_regime_capacity.json`）与新建独立报告 `docs/analysis/PORTFOLIO_CAPACITY_REGIME_STRESS.md`；P-056 报告与旧容量报告文首加指针（正文保留）；roadmap #5 收口；不改生产/不升版本。

**非目标**

- 不做 roadmap #6/#7（U-1=A）。
- 不改任何生产代码/默认口径/版本/缓存键（U-2=A），也不修 F-6 的生产 shell 口径观察（仅披露）。
- 不修改 P-056 报告与旧容量报告正文数值（U-4=A）。
- 不将 regime 子样本（n≈15 月）或单月切片的分位/t 值当作统计推断，不将容量读数表述为承诺。
- 不把 `out/` 工件纳入 git。

---

## 2. 关键决策

| # | 决策 | 依据 |
|---|---|---|
| **D1** | 数据层与基线：日频 `E:\Ashare_data` 2020-01-31~2026-01-31 通过 `vci.build_panels` 装配；`exQ1_EW_tradable` 用 `vci.make_weights(..., 'exbottom', {'frac': 0.2}, True)`；`traded=month_trades(w)`、`adv=P['amt_m']`、`sig=P['sig_m']`、`amt_rank=P['amt_rank']`；基线 `base=vci.evaluate(w,P,universe)`、`part_ref`/`impact_panel(traded,adv,sig,1e10)`、`tier_capacity`、`capacity_from_p95`、`nw_t` 全复用 | RESEARCH F-2/F-3/F-7/F-14 |
| **D2** | 标定分层：直接调用 `p056.load_calibration(calibration_json)`（默认 `out/p056_capacity_calibration.json` → 回退 `out/capacity_calibration.json` → 缺失 `c_effective=0.5`）；主冲击系数 `c_main=c_effective`；记录 `config_hash/evidence_level/c_calib_point/c_r2/c_identifiable/minute_window` 与 `calibration_config_hash_vintage` warning；2024-02/2024-08 属分钟窗外（止 2023-03-30）日频外推并显著披露 | RESEARCH F-12；U-3=A |
| **D3** | Regime 定义：`amt_total = adv.sum(axis=1).dropna()`（月末全市场 21 日 ADV 合计）；`assign_regimes` 用 `pd.qcut(amt_total.rank(method='first'), 5, labels=['Q1'..'Q5'])`（Q1 最差流动性 → Q5 最好），与 `build_portfolio_panels` 现有口径逐位一致；分桶月份数预期 15/14/15/14/15 | RESEARCH F-5/F-8；U-3=A |
| **D4** | 容量/压力口径：每个 regime/极端月调用 `regime_capacity_table(part_at_ref, traded, rows, aum_ref=1e10, cap_levels=(0.05,0.10,0.20), amt_rank)` → `p50/p95/p99/breach_1x`、`capacity[cap][p95|p99]`、`tiers`（`vci.tier_capacity` 切片）；`min_regime/median` 用 `runner.regime_capacity` 作用于 cap10 p95 容量映射；κ 用 `runner.apply_kappa(worst_p95, aum_ref, cap, κ, vci.capacity_from_p95)`，`worst_p95=max(regime p95)`（Q1）；AveW 用 `window_capacity_profile`（每窗滚动 p95 中位数 → `capacity_from_p95` 折算容量 → `runner.average_capacity`）；h=2/3 用 `capacity_by_horizon`（对 `impact_panel(traded, adv, sig, aum_ref/h)` 的分位直接算容量，验证 `cap_h=h×cap_1`） | RESEARCH F-4/F-8/F-9/F-11/F-13；U-1=A；U-3=A |
| **D5** | 极端月：`EXTREME_MONTHS=(('2024-02','legacy_extreme'),('2024-08','worst_liquidity_month'))`；由 `amt_total` 索引精确匹配 `YYYY-MM` 月末；输出单月 `p50/p95/p99`、cap 表、`capacity_h`、`month_stress`（AUM=100 亿月度 ex/fee/impact/net）、`execution_days_profile`（p_cap=0.10, d_max=5, AUM=100 亿）；并记录 `amt_total`/`amt_total_rank_pct`/`bucket` 与样本最差月核对 | RESEARCH F-9/F-10；U-3=A |
| **D6** | 产出与落点：新增 `scripts/p057_regime_capacity.py`（CLI `--data-root` / `--calibration-json` / `--output-json` 默认 `out/p057_regime_capacity.json` / `--report-md` 默认 None / `--horizons` 默认 `1,2,3`）；复用 `p056.write_strict_json`（严格 JSON、无时间戳）；`render_markdown(payload)` 确定性输出 9 章报告；P-056 报告与旧容量报告文首加 P-057 指针；`docs/PROJECT_STATUS.md` roadmap #5 标 ✅ + §2 优先级视图；`docs/PROGRESS.md` P-057 done；测试 `tests/test_p057_regime_capacity.py`（T057-1~11，合成夹具不依赖 `E:\`） | RESEARCH U-2=A/U-4=A；DESIGN §5 |

**已否决**

| 方案 | 否决理由 |
|---|---|
| 修改 `backtest/execution/shell/runner.py` 或生产 shell 输出吸收 regime 结果 | U-2=A 独立研究批不改生产不升版本；F-6 口径观察仅披露 |
| 修改 `scripts/verify_capacity_impact.py` 默认输出 / 重跑 `out/capacity_impact.json` | 会改现行锚点与默认脚本行为；独立脚本已可复用其函数 |
| 仅做 2024-02 单月（方案 D） | 无法回答 regime 分层主问题；2024-02 非总量最差月（F-10） |
| 把 `window_capacity` 的 p95 参与率直接传入 `average_capacity`（照搬生产 shell） | 与机制 docstring/测试的容量语义不一致（F-6）；本批按容量口径折算后聚合并在报告披露 |
| 把 regime 子样本 t 值或单月读数宣称为统计显著/容量承诺 | 样本量小（n≈15 月/单月），仅作压力情景描述 |

---

## 3. 接口与行为契约

### 3.1 脚本 `scripts/p057_regime_capacity.py`

**路径/导入**：显式将仓库父目录、仓库根、`scripts/` 加入 `sys.path`（与 P-053/P-054/P-056 一致）；导入 `verify_capacity_impact as vci`、`p056_multiday_capacity as p056`、`from backtest.execution.config import CalibrationConfig`、`from backtest.execution.shell.runner import apply_kappa, average_capacity, regime_capacity`；不执行/不修改 `vci.main`，不写 `ANCHOR_PATH`。

**常量**

```python
REPORT_DATE = '2026-12-16'
VARIANT = 'exQ1_EW_tradable'
CAP_LEVELS = (0.05, 0.10, 0.20)
DEFAULT_HORIZONS = (1, 2, 3)
N_REGIMES = 5
REGIME_LABELS = ('Q1', 'Q2', 'Q3', 'Q4', 'Q5')
EXTREME_MONTHS = (('2024-02', 'legacy_extreme'), ('2024-08', 'worst_liquidity_month'))
KAPPA_SCENARIOS = (1.0, 1.5, 2.0)
AUM_REF = 1e10
DEFAULT_CALIBRATION = REPO_ROOT / 'out' / 'p056_capacity_calibration.json'
FALLBACK_CALIBRATION = REPO_ROOT / 'out' / 'capacity_calibration.json'
DEFAULT_OUTPUT = REPO_ROOT / 'out' / 'p057_regime_capacity.json'
ANCHOR_PATH = REPO_ROOT / 'out' / 'capacity_impact.json'
```

**纯函数（测试入口）**

```python
def assign_regimes(amt_total, n_bins=N_REGIMES, labels=REGIME_LABELS) -> pd.Series: ...
def regime_capacity_table(part_at_ref, traded, rows, aum_ref=AUM_REF,
                          cap_levels=CAP_LEVELS, amt_rank=None) -> dict: ...
def kappa_scenarios(worst_p95, aum_ref=AUM_REF, cap_levels=CAP_LEVELS,
                    kappas=KAPPA_SCENARIOS) -> dict: ...
def window_capacity_profile(part_at_ref, windows=(24, 36, 48, 60),
                            aum_ref=AUM_REF, cap=0.10) -> dict: ...
def month_stress(excess, turnover, impact_series, month_ts,
                 fee_bps=vci.FEE_BPS) -> dict: ...
def extreme_month_block(part_at_ref, traded, adv, month_ts, aum_ref=AUM_REF,
                        cap_levels=CAP_LEVELS, p_cap=0.10, d_max=5) -> dict: ...
def capacity_by_horizon(traded, adv, sig, rows, horizons=DEFAULT_HORIZONS,
                        aum_ref=AUM_REF, cap_levels=CAP_LEVELS) -> dict: ...
def build_payload(data_root, calibration_json=None,
                  horizons=DEFAULT_HORIZONS) -> dict: ...
def render_markdown(payload) -> str: ...
```

- `assign_regimes`：输入 `amt_total`（Series/array，索引为月末时间）；空、含非有限值、长度 < n_bins、`labels` 长度不符 → `ValueError`；返回 `pd.qcut(s.rank(method='first'), n_bins, labels=list(labels))`（保留索引；并列按出现顺序确定性打破）。
- `regime_capacity_table`：`rows_idx=pd.Index(rows)`；对 `part_at_ref.reindex(rows_idx)` 与 `traded.reindex(rows_idx)` 调 `p056.participation_quantiles` 得 `p50/p95/p99/breach_1x`；`n_months=len(rows_idx)`、`n_cells=((traded_s>0)&isfinite(part_s)).sum()`；`capacity['%.2f'%cap]={'p95':vci.capacity_from_p95(quantiles['p95'],aum_ref,cap),'p99':...}`（所有 `cap_levels`）；若传 `amt_rank` 追加 `tiers=vci.tier_capacity(traded_s, part_s, amt_rank.reindex(rows_idx), aum_ref)`。
- `kappa_scenarios`：返回 `{cap_key: {kappa_key: capacity}}`，`cap_key='%.2f'%cap`、`kappa_key='%.1f'%kappa`（去重升序）；`capacity=apply_kappa(worst_p95, aum_ref, cap, kappa, vci.capacity_from_p95)`。
- `window_capacity_profile`：对每个 `width`（int），滚动 `part_at_ref.iloc[i:i+width]`（i 从 0 到 `len-width`，不足则空）取 `vals=isfinite & >0` 的 `p95` 分位，`median_p95=median(points)`，`capacity=capacity_from_p95(median_p95,aum_ref,cap)`；返回 `{'cap':float(cap),'windows':{str(width):{'width','n_points','median_p95','capacity'}},'avew':{'avew','weights','spread','degraded','primary','evidence_warnings'}}`，其中 `avew` 由 `average_capacity(list(window_capacity.values()))` 生成；无有效点时该窗 `median_p95=None`、`capacity=None` 且不进入 avew 列表。
- `month_stress`：按 `pd.Timestamp(month_ts)` 从 `excess/turnover/impact_series` 取该月值；`fee=2*turn*fee_bps/1e4`；`net=ex-fee-impact`；非有限/缺失 → 对应输出 `None`；返回 `{'month','excess_gross_monthly','fee_monthly','impact_monthly','net_monthly'}`。
- `extreme_month_block`：`rows=[pd.Timestamp(month_ts)]`；返回 `regime_capacity_table(part_at_ref, traded, rows, aum_ref, cap_levels)` 并追加 `execution_days=p056.execution_days_profile(traded.reindex(rows), adv.reindex(rows), aum_ref, p_cap=p_cap, d_max=d_max)`。
- `capacity_by_horizon`：对每个 `h`（正整数）调用 `vci.impact_panel(traded.reindex(rows_idx), adv.reindex(rows_idx), sig.reindex(rows_idx), aum_ref/float(h))` 得 `part_h`（避免对全样本重复计算）；以 `regime_capacity_table(part_h, traded, rows_idx, aum_ref, cap_levels)` 产出 `{'h%d'%h: {'capacity':..., 'p95':..., 'p99':...}}`。
- `build_payload`：输出顶层键 `meta, baseline, regimes, regime_summary, kappa, window_capacity, extreme_months, checks`：
  - `baseline`：`{'base': base 去 series, 'n_months': len(w.index), 'n_cells', 'p50','p95','p99','breach_1x','capacity','tiers'}`（来自 `regime_capacity_table(part_ref, traded, w.index, ...)`）＋全样本 100 亿 `impact_annual`/`net_annual`/`t_net`/`n`（`c_main` 下 h=1，供锚点对账）＋`stress_excluded_months`（stress 有效绩效月排除的月末日期列表，v1.2 异构复审新增）。
  - `regimes`：`Q1..Q5` 每项含 `label, months(YYYY-MM-DD 列表), amt_total_mean, p50,p95,p99,breach_1x,n_months,n_cells,capacity,tiers,capacity_h,stress_at_ref`（`stress_at_ref`：AUM=100 亿月度序列在 regime 月份子集上的 `excess_gross_annual/impact_annual/net_annual/t_net/n_months`，仅描述性）。
  - `regime_summary`：`{'worst_p95': ..., 'cap10_p95': {Q1..Q5}, 'regime_capacity': runner.regime_capacity 输出（regimes/min_regime/median）}`。
  - `kappa`：`kappa_scenarios(worst_p95, AUM_REF, CAP_LEVELS, kappas)`（`kappas=sorted(set((1.0, cfg.kappa, 2.0)))`）＋ `worst_p95` 与 `cap` 说明。
  - `window_capacity`：`{'cap': cfg.p_cap, 'windows': cfg.windows, ...window_capacity_profile}`（以 cfg.windows / cfg.p_cap 调用）。
  - `extreme_months`：键 `'2024-02'`、`'2024-08'`；每项含 `month, ym, role, regime, amt_total, amt_total_rank_pct, p50,p95,p99,breach_1x,n_months,n_cells,capacity,capacity_h,execution_days,stress_at_ref`；缺失月份记 `None` + warning。
  - `checks`：11 项不变式（见 §4）。
  - `meta`：`p057, report_date, variant, package_version, sample_start, sample_end, n_months, n_valid_months, aum_ref, fee_bps, horizons, n_regimes, regime_labels, extreme_months, kappa_scenarios, windows, main_c, p_cap, d_max, calibration, evidence_warnings`；`evidence_warnings` 含标定 warnings + 分钟窗外推 + regime 子样本描述性 + 单月切片 + h 缩放继承 P-056。
- CLI：`--help` 退出 0；`--horizons` 非法 → 返回 2；`build_payload` 异常 → 返回 2；写严格 JSON 到 `--output-json`；`--report-md` 给定则写报告；存在 `checks.ok=False`（且未 skipped）→ 返回 1。

### 3.2 新建报告 `docs/analysis/PORTFOLIO_CAPACITY_REGIME_STRESS.md`

`render_markdown(payload)` 确定性渲染（固定报告日期 2026-12-16，无运行时间戳，无非有限值字面量）：

- `# 流动性 regime / 极端月 exQ1 容量压力测试（P-057）`
- 文首元数据：日期/上游（P-056 报告 + 旧容量报告）/脚本/数据/版本 3.18.3/口径
- `## §1 核心结论`：全样本基线、regime 分层（Q1 最差、min_regime、median、Q5）、极端月（2024-02 与 2024-08）、κ 三情景、AveW、h=2/3 缩放对照，全部带条件披露
- `## §2 数据与口径`
- `## §3 基线对账与 regime 五分位容量`（3.1 基线表；3.2 regime 表 + 描述性 stress）
- `## §4 极端月压力`（2024-02 与 2024-08 对比表：分位/容量/h 容量/月度压力/执行天数）
- `## §5 κ co-impact 情景与 AveW 多窗`
- `## §6 h=2/3 容量缩放对照`
- `## §7 结论与建议`
- `## §8 限制与观察`
- `## §9 复现`

### 3.3 台账与文档

| 文件 | 改动 |
|---|---|
| `docs/analysis/PORTFOLIO_CAPACITY_MULTIDAY_RECOMPUTE.md` | 文首元数据块后新增一行 P-057 指针（指向新报告）；正文不改 |
| `docs/analysis/PORTFOLIO_CAPACITY_IMPACT_STRESS.md` | 文首元数据块后新增一行 P-057 指针；正文历史快照不改 |
| `docs/PROJECT_STATUS.md` | roadmap #5 行标 ✅ 完成（P-057，2026-12-16）并链接新报告/CHECKLIST；§2 优先级视图 P3 加入 P-057 摘要；更新日期 2026-12-16 |
| `docs/PROGRESS.md` | P-057 行最终 done（四文档版本、T057 计数、真实运行读数、全量、审计） |

---

## 4. 不变式（INV）与 `checks`

| # | 判据 | 对应 check | 验证 |
|---|---|---|---|
| INV-1 | 全样本 h=1 基线与现行锚点 `out/capacity_impact.json` 逐位一致（误差 ≤1e-9）：base_net/turnover_ann/p95/p99/cap10 p95/cap10 p99/tier low cap10（及 c=0.5 时 impact@1e10/net@1e10） | `anchor_reconcile` | 真实运行 `checks` + T057-2 |
| INV-2 | regime 分桶完备：73 个月末全部且唯一落入 Q1..Q5；分桶计数与 `bucket` 一致；各 regime `n_months` 之和 = 全样本月数；p95/p99 沿 Q1→Q5 单调不增，容量单调不减 | `regime_partition_complete`、`regime_monotone` | 真实运行；T057-1 |
| INV-3 | `min_regime` 等于最差 regime（Q1）cap10 p95 容量且等于全样本 5 个 regime 容量最小值；`median` 为 5 个容量中位数 | `min_regime_worst` | 真实运行；`runner.regime_capacity` 单测复用（外部） |
| INV-4 | κ 情景：同一 cap 下容量随 κ 严格递减（1.0 > 1.5 > 2.0）；κ=1.0 容量与 Q1 cap p95 容量逐位一致 | `kappa_monotone` | 真实运行；T057-3 |
| INV-5 | AveW：`avew=mean(window capacities)`、`spread=(max-min)/abs(median)`、`degraded=(spread>0.30)`、`primary=min if degraded else avew`；4 窗均有有限容量 | `avew_consistent` | 真实运行；T057-4 |
| INV-6 | 极端月 2024-02 与 2024-08 均存在；样本 `amt_total` 最小月 = 2024-08-31；两极端月 p99 ≥ 全样本 p99，2024-08 p95 ≥ 全样本 p95；执行天数 profile 自洽（计数/占比/均值边界） | `extreme_months_present`、`extreme_tail_elevated`、`execution_profile_consistent` | 真实运行；T057-5 |
| INV-7 | 容量 h 倍缩放：所有 regime 与极端月、所有 cap/p95/p99、h∈{2,3} 满足 `cap_h = h × cap_1`（相对误差 ≤1e-9） | `capacity_scaling_h` | 真实运行；T057-6 |
| INV-8 | 严格 JSON 无 NaN/Inf/时间戳；报告确定性（9 章、关键读数可追溯、无 `NaN`/`generated_at`）；不升版本 3.18.3、缓存键 `v2.4.0-cache`、P-046 默认不变；保护面零改动、锚点 `597979DC…` 不变 | 全部 checks + T057-8~11 | Step 9/10 |

> 注：INV-1~8 在 `checks` 中的 id 固定为：`weights_row_sum_ok, anchor_reconcile, regime_partition_complete, regime_monotone, min_regime_worst, kappa_monotone, avew_consistent, extreme_months_present, extreme_tail_elevated, capacity_scaling_h, execution_profile_consistent`（共 11 项）。

---

## 5. 用例（T057-1~11）

| ID | 用例 | 断言要点 |
|---|---|---|
| T057-1 | `test_assign_regimes` | 10 个合成月 → Q1..Q5 各 2；最小 2 个为 Q1、最大 2 个为 Q5；索引保持；输入乱序仍按值排序分桶；空/NaN/不足 5 月/labels 不符 → ValueError |
| T057-2 | `test_regime_capacity_table` | 合成 part/traded/amt_rank/rows 子集：p50/p95/p99 与人工分位一致；cap 5/10/20% p95/p99 容量 = `cap*aum_ref/p`；`n_months/n_cells` 正确；传 `amt_rank` 产出 tiers 且切片只含 rows；非法 p95→容量 `inf` 经严格 JSON 可序列化 |
| T057-3 | `test_kappa_scenarios` | 最差 p95=0.08、aum_ref=1e10：κ=1.0/1.5/2.0 的 cap0.10 容量=125/83.33/62.5 亿（`0.10*1e10/(0.08*κ)`）；同 cap 严格递减；κ=1.0 等于 `capacity_from_p95(0.08,...)`；输出键为 `cap_key/kappa_key` |
| T057-4 | `test_window_capacity_profile` | 合成长度 5 常数 part + windows (2,4)：每窗 median_p95=0.05、容量=2e10、avew=2e10、spread≈0、degraded False、primary=avew；差异大的 part + windows (1,3)：degraded True、primary=min、spread>0.30；`n_points` 计数正确 |
| T057-5 | `test_extreme_month_block_and_stress` | 合成单月切片：`extreme_month_block` 输出单月分位/容量/`execution_days`；`month_stress` 验证 `fee=2*turn*10/4` 与 `net=ex-fee-impact`（例 ex=0.01, turn=0.2, impact=0.002 → net=0.0076）；缺失月/NaN → None 字段 |
| T057-6 | `test_regime_capacity_scaling_h` | 合成 traded/adv/sig/rows：`capacity_by_horizon` 对 h=1/2/3 的 capacity 满足 `cap_h=h×cap_1`（rel 1e-12）；p95/p99 分位随 h 按 1/h 缩放；所有 cap 与 p95/p99 覆盖 |
| T057-7 | `test_cli_help_and_import_contract` | 核心函数全部 callable；CLI `--help` 退出 0 且含 `--output-json`/`--report-md`/`--calibration-json`/`--horizons` |
| T057-8 | `test_report_md_contract` | 报告存在，含标题/§1~§9 章节/关键读数 token（114 亿、202 亿、52 亿、116 亿、32 亿、AveW、κ、3.18.3、2023-03-30、2024-02、2024-08 等，最终按真实生成文本核定）；无 `NaN`、无 `generated_at`；含 P-056 报告/旧容量报告链接 |
| T057-9 | `test_pointers_and_roadmap` | P-056 报告与旧容量报告文首 12 行含 `PORTFOLIO_CAPACITY_REGIME_STRESS.md` 与 `P-057`；`PROJECT_STATUS.md` roadmap #5 行含 P-057/✅/报告文件名；`PROGRESS.md` P-057 行 done 且含报告文件名 |
| T057-10 | `test_no_version_bump_guard` | `pyproject.toml`/`__init__.py` 3.18.3（非 3.18.4）；`backtest/cache_manager.py` `CODE_VERSION = "v2.4.0-cache"`；`backtest/execution/config.py` P-046 默认与 κ/windows 不变 |
| T057-11 | `test_source_contract` | 源码含 `import verify_capacity_impact as vci`、`import p056_multiday_capacity as p056`、`apply_kappa`、`average_capacity`、`regime_capacity`、`capacity_from_p95`、`tier_capacity`、`tier_capacity`/`render_markdown`、`--report-md`、`--output-json`；默认输出 `out/p057_regime_capacity.json`；`ANCHOR_PATH` 只读（无 `ANCHOR_PATH.write`/`write_strict_json(ANCHOR_PATH`）；含 `2024-02`/`2024-08` |

---

## 6. 回退

删除 `scripts/p057_regime_capacity.py`、`tests/test_p057_regime_capacity.py`、`docs/analysis/PORTFOLIO_CAPACITY_REGIME_STRESS.md`、`spec/p057-regime-capacity-stress/`；移除两处报告文首指针；还原 `docs/PROGRESS.md` P-057 行与 `docs/PROJECT_STATUS.md` roadmap #5/§2 摘要；删除本地 `out/p057_regime_capacity.json`（不跟踪）；无生产/版本/缓存键/依赖变更。

---

## 7. 风险与遗留

| # | 项 | 处置 |
|---|---|---|
| R-1 | 分钟数据止 2023-03-30；2024-02/2024-08 属于外推区 | 报告 §2/§8 与 JSON `evidence_warnings` 披露；c 沿用 `c_effective=0.5` |
| R-2 | regime 子样本 14-15 月，`stress_at_ref` 的 t 值不具推断力 | 标注「仅描述」+ n；不做显著性结论 |
| R-3 | 极端月单月约 4.4-4.6 千 cells，分位尾部受单月影响 | 作为压力情景读数，与全样本/regime 并列；不外推概率 |
| R-4 | h=2/3 仅容量缩放，不重算延迟成本；固定均匀拆分假设继承 P-056 | 报告 §6/§8 说明；不宣称净超额改善 |
| R-5 | 2024-02 总量排名 Q3 而非最差月，压力在 p99 尾部；最差总量月为 2024-08 | 明确并列解释，不混称 |
| L-1 | 生产 shell `average_capacity` 直接接收 `window_capacity` p95 参与率值（F-6） | 按容量口径折算聚合 + 报告披露观察；不改生产（U-2=A） |
| L-2 | roadmap #6/#7 未立项 | 留后续（U-1=A） |
| L-3 | 标定工件 vintage（`1844c385…` vs 当前 `e9f3d667…`） | 复用 P-056 `load_calibration` 并披露 |
| L-4 | 真实运行耗时（数据加载约 20-30 s + 5 regime×3 h + 2 极端月） | 测试不依赖 `E:\`；真实运行记录耗时 |

---

## 8. 变更记录

| 版本 | 日期 | 变更 |
|---|---|---|
| 1.0 | 2026-12-16 | Step 3 初稿：D1-D6、§3 接口契约、INV-1~8/checks 11 项、T057-1~11、回退、风险遗留 |
| 1.1 | 2026-12-16 | Step 9/10 收口：D1-D6 与 INV/checks 实测验证（checks 11/11、锚点 max_abs_diff 全 0）；全量 **2713/36/0**（1600.70 s）；审计 PASS_WITH_FIXES（0×P1/0×P2/0×P3）；状态 verified |
| 1.2 | 2026-12-16 | 异构复审（RULE-5）处置：§3.1 baseline 契约补 `stress_excluded_months`（payload/报告动态脚注），其余契约与 INV 不变 |
