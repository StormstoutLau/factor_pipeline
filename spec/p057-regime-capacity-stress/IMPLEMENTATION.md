# 实施：流动性 regime / 极端月 exQ1 容量压力测试（P-057）

---
id: p057-regime-capacity-stress-IMPLEMENTATION
type: implementation
version: 1.2
status: verified
date: 2026-12-16
depends: [p057-regime-capacity-stress-DESIGN]
upstream: [p056-multiday-capacity-recompute-CHECKLIST]
---

> **基于设计**：[DESIGN.md](./DESIGN.md) **v1.0**（D1-D6 / INV-1~8 / T057-1~11）
> **档位**：T1；**版本**：保持 **3.18.3**（不升版本）
> **落地文件**：新增 `scripts/p057_regime_capacity.py`、`tests/test_p057_regime_capacity.py`、`docs/analysis/PORTFOLIO_CAPACITY_REGIME_STRESS.md`；更新 P-056 报告/旧容量报告指针、`docs/PROGRESS.md`、`docs/PROJECT_STATUS.md`；spec 四文档；本地 `out/p057_regime_capacity.json`（不跟踪）

---

## 1. 落点

| # | 文件 | 位置 | 改动 |
|---|---|---|---|
| I-1 | `scripts/p057_regime_capacity.py` | 新建 | 独立研究脚本：`assign_regimes`、`regime_capacity_table`、`kappa_scenarios`、`window_capacity_profile`、`month_stress`、`extreme_month_block`、`capacity_by_horizon`、`build_payload`、`render_markdown`、`main`（CLI） |
| I-2 | `tests/test_p057_regime_capacity.py` | 新建 | T057-1~11：合成单测（分桶/容量表/κ/窗长/极端月/压力/h 缩放）+ CLI/源码契约 + 报告/指针/roadmap/版本守护 |
| I-3 | `docs/analysis/PORTFOLIO_CAPACITY_REGIME_STRESS.md` | 新建 | 独立报告（由脚本 `--report-md` 确定性生成；§1 核心结论~§9 复现） |
| I-4 | `docs/analysis/PORTFOLIO_CAPACITY_MULTIDAY_RECOMPUTE.md` | 文首元数据块后 | 仅加一行 P-057 指针（正文不改） |
| I-5 | `docs/analysis/PORTFOLIO_CAPACITY_IMPACT_STRESS.md` | 文首元数据块后（P-056 指针后） | 仅加一行 P-057 指针（正文历史快照不改） |
| I-6 | `docs/PROGRESS.md` / `docs/PROJECT_STATUS.md` | P-057 行 / roadmap #5 行 + §2 优先级视图 | P-057 done + 证据；roadmap #5 标 ✅ 完成（P-057，2026-12-16）；§2 P3 摘要加入 P-057 |
| I-7 | `spec/p057-regime-capacity-stress/` | 新建 | RESEARCH / DESIGN / IMPLEMENTATION / CHECKLIST 四文档 |
| I-8 | `out/p057_regime_capacity.json` | 本地工件（不跟踪） | 严格 JSON 证据（无 NaN/Inf、无时间戳） |
| I-9 | 生产/版本/锚点 | 零改动 | 不改 `backtest/execution/`、`scripts/verify_capacity_impact.py`、版本锚点、缓存键 `v2.4.0-cache`、`out/capacity_impact.json` 锚点、README/CHANGELOG 版本段 |

---

## 2. 代码与配置

### 2.1 `scripts/p057_regime_capacity.py`（I-1）

**复用与导入**

- 路径注入 `REPO_ROOT.parent` / `REPO_ROOT` / `scripts/`；`import verify_capacity_impact as vci`、`import p056_multiday_capacity as p056`、`from backtest.execution.config import CalibrationConfig`、`from backtest.execution.shell.runner import apply_kappa, average_capacity, regime_capacity`。
- 复用 `p056.write_strict_json/jsonable/load_calibration/participation_quantiles/execution_days_profile/multiday_impact` 与格式化助手；复用 `vci.build_panels/make_weights/month_trades/impact_panel/evaluate/tier_capacity/capacity_from_p95/nw_t/FEE_BPS`。

**核心函数**

```python
def assign_regimes(amt_total, n_bins=5, labels=('Q1'..'Q5')):
    # 非空/全有限/len>=n_bins/labels 校验；pd.qcut(s.rank(method='first'), n_bins, labels)

def regime_capacity_table(part_at_ref, traded, rows, aum_ref=1e10,
                          cap_levels=(0.05,0.10,0.20), amt_rank=None):
    # reindex(rows) -> p056.participation_quantiles -> capacity_from_p95(cap)
    # + n_months/n_cells + 可选 vci.tier_capacity(traded_s, part_s, amt_rank_s)

def kappa_scenarios(worst_p95, aum_ref=1e10, cap_levels=(...),
                    kappas=(1.0,1.5,2.0)):
    # apply_kappa(worst_p95, aum_ref, cap, kappa, vci.capacity_from_p95)

def window_capacity_profile(part_at_ref, windows=(24,36,48,60), aum_ref=1e10, cap=0.10):
    # 每窗滚动 p95 中位数 -> capacity_from_p95 -> runner.average_capacity

def month_stress(excess, turnover, impact_series, month_ts, fee_bps=vci.FEE_BPS):
    # fee=2*turn*fee/1e4; net=ex-fee-impact; 缺失/非有限 -> None

def extreme_month_block(part_at_ref, traded, adv, month_ts, ...):
    # 单月 regime_capacity_table + p056.execution_days_profile(rows=[ts])

def capacity_by_horizon(traded, adv, sig, rows, horizons=(1,2,3), ...):
    # 对 rows 子集: impact_panel(traded_s, adv_s, sig_s, aum_ref/h) -> 容量表
```

**`build_payload(data_root, calibration_json=None, horizons=(1,2,3))` 数据流**

1. `P = vci.build_panels(data_root)`；`w = vci.make_weights(..., 'exbottom', {'frac':0.2}, True)`；`base = vci.evaluate(w,P,universe)`；`weights_row_sum_ok`。
2. `traded/month_trades(w)`、`adv=P['amt_m']`、`sig=P['sig_m']`、`amt_rank=P['amt_rank']`；`amt_total = adv.sum(axis=1).dropna()`；`bucket = assign_regimes(amt_total)`。
3. `calib, warnings = p056.load_calibration(calibration_json)`；`c_main=c_effective`（回退 0.5），保留 `calibration_config_hash_vintage` / `minute_window_c_unidentifiable`。
4. `part_ref, _ = impact_panel(traded, adv, sig, 1e10)`；`imp_series = p056.multiday_impact(traded, adv, sig, 1e10, 1, c_main)`；`baseline`（全样本表 + `stress_at_ref` 锚点对账读数）。
5. 5 个 regime：`regime_capacity_table`（含 `tiers`）+ `capacity_h` + `stress_at_ref`（100 亿月度子集描述性毛超额/冲击/净超额/NW t/n）+ `months/amt_total_mean`。
6. `regime_summary`：`runner.regime_capacity(cap10_p95_map)`（`min_regime/median/regimes`）+ `worst_p95`；`kappa`：`kappas=sorted(set((1.0, cfg.kappa, 2.0)))` 的 `kappa_scenarios`。
7. `window_capacity = window_capacity_profile(part_ref, cfg.windows, 1e10, cfg.p_cap)`。
8. 极端月：`EXTREME_MONTHS=(('2024-02','legacy_extreme'),('2024-08','worst_liquidity_month'))` 精确匹配月末；`extreme_month_block` + `capacity_h` + `month_stress` + `regime/amt_total/amt_total_rank_pct`。
9. `checks` 11 项：`weights_row_sum_ok, anchor_reconcile, regime_partition_complete, regime_monotone, min_regime_worst, kappa_monotone, avew_consistent, extreme_months_present, extreme_tail_elevated, capacity_scaling_h, execution_profile_consistent`。
10. `meta`：`p057/report_date/variant/package_version/sample_start/sample_end/n_months/n_valid_months/aum_ref/fee_bps/horizons/n_regimes/regime_labels/extreme_months/kappa_scenarios/windows/main_c/p_cap/d_max/calibration/evidence_warnings`。
11. `write_strict_json`（复用 `p056.write_strict_json`，`allow_nan=False`、无时间戳）与 `render_markdown`（9 章）。

**CLI**：`--data-root` / `--calibration-json` / `--output-json`（默认 `out/p057_regime_capacity.json`）/ `--report-md`（默认 None）/ `--horizons`（默认 `1,2,3`）；失败返回 2，checks 失败返回 1。

**真实运行**（2026-12-16，异构复审处置后重生成 exit 0 / 52 s）：`python scripts/p057_regime_capacity.py --calibration-json out/capacity_calibration.json --output-json out/p057_regime_capacity.json --report-md docs/analysis/PORTFOLIO_CAPACITY_REGIME_STRESS.md` → **exit 0**；`checks` **11/11 通过**；JSON 8 顶层键（33,117 B，严格解析无非有限值/无时间戳；`baseline.stress_excluded_months=["2026-01-31"]`）；报告 9 章（13,409 B）。

**关键真实读数**

- 全样本 h=1：`base_net=0.027769`（t 3.7093）、`turnover_ann=1.9437`、p95=0.054361、p99=0.145556、cap10 p95 183.96 亿 / p99 68.70 亿、tiers cap10 89.34/201.00/607.96 亿；100 亿冲击 0.9379%、净 1.8390%（t 2.4194）；`anchor_reconcile` 9 项 `max_abs_diff` 全 0。
- regime 五分位（月份数 15/14/15/14/15）：p95 8.753/6.766/5.081/4.516/2.937%，cap10 p95 114.24/147.79/196.81/221.45/340.51 亿，cap10 p99 46.92/57.36/76.66/84.88/159.10 亿，低层 cap10 58.63/74.50/100.48/114.74/228.65 亿；`min_regime=114.24 亿`（全样本 62.1%）、`median=196.81 亿`。
- regime 描述性 stress（100 亿，h=1；Q1~Q5）：毛超额年化 +0.29/+1.87/+4.66/+3.87/+5.18%，冲击年化 1.06/1.06/0.94/0.90/0.72%，净超额年化 -1.17/+0.40/+3.38/+2.60/+4.09%，NW t -0.77/0.21/2.17/0.92/3.93（有效月 15/14/15/14/14；仅描述）。
- κ co-impact（最差 p95=8.753%）：cap10 κ=1.0/1.5/2.0 = 114.24/76.16/57.12 亿；cap5 = 57.12/38.08/28.56 亿；cap20 = 228.49/152.33/114.24 亿。
- AveW 4 窗（cap10）：24 窗 median p95 5.561%（50 点）→179.83 亿；36 窗 5.537%（38 点）→180.60 亿；48 窗 5.542%（26 点）→180.43 亿；60 窗 5.301%（14 点）→188.63 亿；avew=182.37 亿、spread=0.048778（4.88%）<0.30、degraded=False、primary=182.37 亿。
- 极端月 2024-02（`2024-02-29`，Q3，总量 912.4 十亿，排名 43.8%，4,413 cells）：p50 0.0550%、p95 4.9488%、p99 19.3490%、cap10 p95 202.07 亿 / p99 51.68 亿；h=2 cap10 p95/p99 404.14/103.36 亿、h=3 606.21/155.05 亿；月度毛超额 -0.69%、冲击 0.14%、净 -0.86%；execution >1 日 2.15%、不可完成 0.02%、均值 1.035。
- 极端月 2024-08（`2024-08-31`，Q1，样本最差总量月 589.6 十亿，排名 1.4%，4,621 cells）：p50 0.0809%、p95 8.6324%、p99 31.3663%、cap10 p95 115.84 亿 / p99 31.88 亿；h=2 231.69/63.76 亿、h=3 347.53/95.64 亿；月度毛超额 -0.40%、冲击 0.09%、净 -0.52%；execution >1 日 3.53%、不可完成 0.65%、均值 1.051。
- h=2/3 缩放（cap10 p95，亿）：Q1 228.49/342.73、Q2 295.58/443.37、Q3 393.63/590.44、Q4 442.90/664.35、Q5 681.02/1021.53；缩放恒等式 `cap_h=h×cap_1` 全组合 rel≤1e-9（`checks.capacity_scaling_h`）。

### 2.2 报告与指针（I-3/I-4/I-5）

- `render_markdown(payload)` 确定性生成 9 章（无运行时间戳、无 `NaN` 字面量）：§1 核心结论 / §2 数据与口径 / §3 基线对账与 regime 五分位容量 / §4 极端月压力（2024-02 与 2024-08） / §5 κ co-impact 情景与 AveW 多窗 / §6 h=2/3 容量缩放对照 / §7 结论与建议 / §8 限制与观察 / §9 复现。
- `PORTFOLIO_CAPACITY_MULTIDAY_RECOMPUTE.md` 文首新增 P-057 指针行（原 8 章正文不变）。
- `PORTFOLIO_CAPACITY_IMPACT_STRESS.md` 文首在 P-056 指针后新增 P-057 指针行（正文历史快照不变）。

### 2.3 测试（I-2）

`tests/test_p057_regime_capacity.py`（T057-1~11，合成夹具不依赖 `E:\`）：

- T057-1 `test_assign_regimes`：10 月五分位计数 2/2/2/2/2、最小 2 月→Q1、最大 2 月→Q5、索引保持；空/NaN/不足/标签不符 → ValueError。
- T057-2 `test_regime_capacity_table`：合成切片 p50/p95/p99、cap5/10/20% 容量公式、`n_months/n_cells`、tiers 仅含 `low/high` 与切片范围。
- T057-3 `test_kappa_scenarios`：`cap*1e10/(0.08*κ)` 精确、键集、严格递减、κ=1.0 等于 `capacity_from_p95`。
- T057-4 `test_window_capacity_profile`：常数 part 窗长容量/AveW/spread=0/degraded False；高离散 part 触发 spread>0.30、degraded True、primary=min 且含降级 warning。
- T057-5 `test_extreme_month_block_and_stress`：单月块分位/容量/`execution_days`（不可完成）；`month_stress` 费用与净额公式；缺失月全 None。
- T057-6 `test_regime_capacity_scaling_h`：`capacity_by_horizon` h=2/3 对所有 cap 与 p95/p99 满足 `cap_h=h×cap_1`（rel 1e-12）。
- T057-7 `test_cli_help_and_import_contract`：函数导出 + `--help` exit 0 与 4 参数。
- T057-8 `test_report_md_contract`：标题/§1~§9/关键读数 token（114/202/52/116/32/341/76/57/182 亿等）/无 `NaN`/无 `generated_at`/含两报告链接。
- T057-9 `test_pointers_and_roadmap`：两报告文首 12 行含新报告与 P-057（旧报告仍保留 P-056 指针）；PROJECT_STATUS roadmap #5 行含 P-057/✅/新报告；PROGRESS P-057 行 done + 报告名。
- T057-10 `test_no_version_bump_guard`：3.18.3/缓存键 `v2.4.0-cache`/P-046 默认 + κ=1.5/windows=(24,36,48,60) 不变。
- T057-11 `test_source_contract`：复用 `vci`/`p056`/`runner` 函数、默认输出 `out/p057_regime_capacity.json`、锚点只读、`--report-md/--output-json`、2024-02/2024-08。

---

## 3. 测试与命令

| 命令 | 预期 | 实测 |
|---|---|---|
| `python -m pytest tests/test_p057_regime_capacity.py -q`（首次/红） | 报告与指针缺失红 | **2 failed / 9 passed**（4.14 s；T057-8 报告缺失、T057-9 指针/roadmap 缺） |
| 同上（实现/真实生成/指针/PROGRESS 后） | 11 passed | **11 passed**（3.64 s） |
| `python scripts/p057_regime_capacity.py --calibration-json out/capacity_calibration.json --output-json out/p057_regime_capacity.json --report-md docs/analysis/PORTFOLIO_CAPACITY_REGIME_STRESS.md` | exit 0；严格 JSON；11 checks 通过；报告生成 | **exit 0 / 59 s**（复审处置后重生成 52 s）；JSON 8 顶层键、严格解析无非有限值/无时间戳（33,117 B）；`checks` **11/11**；报告 9 章（13,409 B） |
| `python -m pytest tests/test_p056_multiday_capacity.py tests/test_p057_regime_capacity.py -q` | 22 passed | **22 passed**（7.08 s） |
| `ruff check .` | 通过 | **All checks passed!** |
| `python -m pytest tests -q`（全量） | 0 新增失败 | **2713 passed / 36 skipped / 0 failed**（1600.70 s，100 warnings；基线 2702/36/0 + 11） |
| 保护面 `git diff --stat -- backtest requirements.txt requirements.lock scripts/convert_legacy_pickles.py scripts/p030_ipca_bayes_research.py scripts/verify_capacity_impact.py` | 空 | **空**（零生产/默认脚本改动） |
| `out/capacity_impact.json` 锚点 SHA256 | 保持不变（`597979DC…`） | **`597979DC7D6B4078145399C050EB2EE6D4847B1A95E335412D9EACC5F135E8E5`**（未变） |

---

## 4. 文档与台账

- `spec/p057-regime-capacity-stress/`：RESEARCH / DESIGN / IMPLEMENTATION / CHECKLIST 四文档。
- `docs/PROGRESS.md`：新增 P-057 行（done + 四文档版本 + T057 计数 + 真实运行读数 + 全量/审计）。
- `docs/PROJECT_STATUS.md`：roadmap #5 标 ✅ 完成（P-057，2026-12-16）并链接新报告/CHECKLIST；§2 优先级视图加入 P-057 摘要；不改版本路基 §1（不升版本）。
- P-056 报告与旧容量报告文首加 P-057 指针，正文保留。
- 不新增 ADR；不改数据/依赖/README/CHANGELOG 版本段。
- Step 10 独立只读审计：**PASS_WITH_FIXES**（0×P1 / 0×P2 / 0×P3；数学口径、报告-工件-台账一致性、T057 测试质量与保护面均确认，收口中事项已回填）。

---

## 5. 回退

见 [DESIGN §6](./DESIGN.md)：删除新脚本/测试/新报告/spec；移除两处报告文首 P-057 指针；还原 PROGRESS/PROJECT_STATUS；删除本地 `out/p057_regime_capacity.json`（不跟踪）；无生产/版本/缓存键/依赖变更。

---

## 6. 未决/遗留

| # | 项 | 处置 |
|---|---|---|
| L-1 | 分钟数据止 2023-03-30；2024-02/2024-08 与 2023-04 后为日频外推 | 报告 §2/§8 与 JSON `evidence_warnings` 披露 |
| L-2 | 每个 regime 14-15 个月，`stress_at_ref` 仅描述不推断 | 报告 §3.3/§7 标注「仅描述」+ n；不宣称显著 |
| L-3 | 极端月单月切片（4.4-4.6 千 cells）尾部样本影响 | 报告 §4/§8 披露；与全样本/regime 并列 |
| L-4 | h=2/3 仅容量缩放，不重算延迟/净超额；固定均匀拆分继承 P-056 | 报告 §6/§8 说明 |
| L-5 | 2024-02 总量非最差月（Q3），压力在 p99 尾部；最差总量月 2024-08 | 报告 §4/§8 并列解释，不混称 |
| L-6 | 生产 shell `window_capacity`（p95 参与率）与 `average_capacity`（容量语义）口径观察（F-6） | 按容量口径折算聚合 + 报告 §8 披露；不改生产（U-2=A） |
| L-7 | 标定工件 vintage（`1844c385…` vs 当前 `e9f3d667…`）与 c 回退 0.5 | 复用 P-056 `load_calibration` 并披露 |

---

## 7. 变更记录

| 版本 | 日期 | 变更 |
|---|---|---|
| 1.0 | 2026-12-16 | Step 5/9 初稿/实测回填：I-1~I-9、核心函数、真实运行读数（exit 0/59 s、checks 11/11）、T057 红→绿、保护面/锚点；全量与审计待回填 |
| 1.1 | 2026-12-16 | Step 10 收口：组合测试 22 passed（7.08 s）、全量 2713/36/0（1600.70 s）、审计 PASS_WITH_FIXES（0×P1/0×P2/0×P3）回填；状态 verified |
| 1.2 | 2026-12-16 | 异构复审（RULE-5）2×P3 处置：报告「显著」→「明显」×4（§1/§4.2/§8）；`_full_sample_stress` 返回并落盘 `stress_excluded_months`、§3.3 动态脚注（2026-01-31 末月 market_value 停更不进入绩效，链接数据缺口诊断）；重生成 JSON 33,117 B / 报告 13,409 B；T056+T057 组合 22 passed（7.88 s）、ruff 通过、锚点未变 |
