# 设计：多日执行模型 exQ1 容量真实口径复算（P-056）

---
id: p056-multiday-capacity-recompute-DESIGN
type: design
version: 1.1
status: verified
date: 2026-12-16
depends: [p056-multiday-capacity-recompute-RESEARCH]
upstream: [p055-ablation-script-closure-CHECKLIST]
---

> **基于调研**：[RESEARCH.md](./RESEARCH.md) **v1.1**（RQ-1~RQ-4 / F-1~F-14 / U-1~U-4=A）
> **档位**：T1（`scripts/p056_multiday_capacity.py` + `tests/test_p056_multiday_capacity.py` + 报告/spec/台账）；**版本**：保持 **3.18.3**（不升版本）
> **约束**：不改 `backtest/execution/`、不改 `scripts/verify_capacity_impact.py` 默认路径、不改 `out/capacity_impact.json` 锚点、零新增依赖、不改数据文件

---

## 1. 目标与非目标

**目标**

1. 复用既有日频装配/冲击/容量函数与 `execution_days`，新增独立研究脚本 `scripts/p056_multiday_capacity.py`，对 `exQ1_EW_tradable` 计算 h=1/2/3 日均匀拆分执行下的参与率、`execution_days` 尾部、冲击成本、延迟成本、净超额、容量（p95/p99）、流动性分层容量、盈亏平衡与分段稳健性。
2. 延迟成本主口径采用 `formation_decay_curve` 形成的形成期冻结权重经验曲线（日边际 alpha 加权），并用 old-vs-new 权重法作为稳健性对照；对现有 `net(h)` 的日 AR(1) `rho` 口径只披露不修改。
3. 输出确定性严格 JSON（`out/p056_multiday_capacity.json`）与新建独立报告 `docs/analysis/PORTFOLIO_CAPACITY_MULTIDAY_RECOMPUTE.md`；旧容量报告文首加指针、正文保留历史；roadmap #4 收口。

**非目标**

- 不做 roadmap #5 流动性 regime/极端月压力测试（U-1=A）。
- 不改任何生产代码/默认口径/版本/缓存键（U-2=A）。
- 不修改旧容量报告正文数值（U-4=A）。
- 不把 `out/` 工件纳入 git；不将样本内负延迟拖累解释为延迟套利。

---

## 2. 关键决策

| # | 决策 | 依据 |
|---|---|---|
| **D1** | 数据层：全样本日频 `E:\Ashare_data` 2020-01-31~2026-01-31 通过 `verify_capacity_impact.build_panels` 构建；组合 `exQ1_EW_tradable` 用 `make_weights(..., 'exbottom', {'frac':0.2}, tradable=True)`；交易/ADV/σ 复用 `month_trades`/`P['amt_m']`/`P['sig_m']`；冲击与容量复用 `impact_panel`/`tier_capacity`/`capacity_from_p95`/`evaluate`/`formation_decay_curve`/`nw_t` | RESEARCH F-2/F-3/F-4/F-14；避免第二套算法 |
| **D2** | 分钟窗标定分层：读取 `--calibration-json`（默认 `out/p056_capacity_calibration.json`，不存在时回退 `out/capacity_calibration.json`，再缺失则 `c_effective=0.5` 并记 warning）；主冲击系数 `c` 取 `c.c_effective`（预期 0.5；c 不可识别回退），同时保留报告网格 c=0.1/0.5/1.0 的敏感性；记录 `config_hash`/`evidence_level`/`minute_window`（2020-01~2023-03）并在报告与 JSON 显著披露 2023-04 后为日频外推；若标定工件 `config_hash` 与当前 `CalibrationConfig` 不一致，记 `calibration_config_hash_vintage` warning 并披露（实际复用既有 `out/capacity_calibration.json`，见 RESEARCH F-7/L-4） | RESEARCH F-5/F-6/F-7/U-3=A |
| **D3** | 多日执行模型：固定 h 日均匀拆分（h∈{1,2,3}），每日交易 `traded/h`、每日参与率 `p/h`；h 日总冲击序列由 `impact_panel(traded, adv, sig, aum/h)` 的 `sqrt_c0.5` 按 `c/0.5` 线性缩放得到（等价于每日 `impact_panel(traded/h,...,aum)` 乘以 h；复用 `impact_panel` 的 100% 截断/缺失 ADV 保守口径）；手续费不变；容量按 `impact_panel(traded, adv, sig, aum_ref/h)` 的 p95/p99 直接计算（`cap_h = h × cap_1` 由实现验证而非假设）；`tiers` 用 `tier_capacity(traded, part_h, amt_rank, aum_ref)` 直接计算 | RESEARCH F-8/F-9/F-14；复用既有算法 |
| **D4** | 延迟成本主口径：`A = formation_decay_curve(P, w, h_max=60)`；`delay_drag_from_curve(A,h) = Σ_{j=1}^{h-1}((h-j)/h)·(A(j)-A(j-1))`（`A(0)=0`；h=1 为 0；需 `A(1..h-1)` 有限否则 NaN）；对有效月份求年化均值与 NW t。稳健性对照 old-vs-new：`diff_j=(w_new−w_old)·(r−rb)` 于形成后第 j 日，`delay_drag_from_marginals(diff,h)=Σ((h-j)/h)·diff_j`。报告明确负号=延迟减损（不显著，不宣称套利） | RESEARCH F-11/F-12/F-13 |
| **D5** | 产出与落点：`scripts/p056_multiday_capacity.py` CLI（`--data-root` / `--calibration-json` / `--output-json` 默认 `out/p056_multiday_capacity.json` / `--report-md` 默认 None / `--horizons` 默认 `1,2,3`）；`write_strict_json` 把 NaN/Inf 转 null 且 `allow_nan=False`、无时间戳；`render_markdown(payload)` 确定性输出报告并可 `--report-md docs/analysis/PORTFOLIO_CAPACITY_MULTIDAY_RECOMPUTE.md` 写出；旧报告文首加指针；`docs/PROJECT_STATUS.md` roadmap #4 更新；`docs/PROGRESS.md` P-056 done；不升版本、不改 README/CHANGELOG 版本段 | RESEARCH U-2=A/U-4=A；沿用 P-054 严格 JSON 纪律 |
| **D6** | 测试：新增 `tests/test_p056_multiday_capacity.py`（T056-1~11），合成数据单测覆盖执行天数分布、延迟公式、统计、冲击缩放、容量缩放、CLI/源码契约、报告/旧报告/roadmap/版本守护、严格 JSON；不依赖 `E:\` 数据运行 | RESEARCH §6；可复现 CI 友好 |

**已否决**

| 方案 | 否决理由 |
|---|---|
| 修改 `scripts/verify_capacity_impact.py` 默认输出或新增默认路径分支 | 会改变现行锚点/行为；U-2=A 明确不改生产不升版本 |
| 修改 `backtest/execution` 的 `net(h)`/`rho` 口径 | 超出研究批复算范围；只在报告披露观察 L-1 |
| 使用现有 `net(h)`（日 AR(1) rho）作为延迟成本 | 量纲不匹配、1 日保留率 0.114 与实测矛盾（RESEARCH F-13） |
| 仅分钟窗 39 月复算 | U-3=A 选择全样本日频 + 分钟窗标定分层披露 |
| 直接把 h=2/3 净超额提升宣称为可落地容量 | 需披露固定均匀拆分假设、尾部不可完成与分钟窗外推，结论只给证据级表述 |

---

## 3. 接口与行为契约

### 3.1 脚本 `scripts/p056_multiday_capacity.py`

**路径/导入**：显式把仓库父目录、仓库根、`scripts/` 加入 `sys.path`（与 P-053/P-054 一致）；导入 `verify_capacity_impact as vci`、`from backtest.execution.core.decay import execution_days`、`from backtest.execution.config import CalibrationConfig`；不执行/不修改 `vci.main`。

**纯函数（测试入口）**

```python
def jsonable(obj): ...                      # 递归 numpy/pandas 标量；NaN/Inf -> None
def execution_days_profile(traded, adv, aum, p_cap=0.10, d_max=5) -> dict: ...
def delay_drag_from_marginals(marginals, h) -> np.ndarray: ...
def delay_drag_from_curve(A, h) -> np.ndarray: ...
def delay_stats(values) -> dict: ...        # n / mean_monthly / annualized / nw_t
def multiday_impact(traded, adv, sig, aum, h, c) -> pd.Series: ...
def participation_quantiles(part, traded) -> dict: ...  # p50/p95/p99/breach_1x
def capacity_table(part_at_ref, traded, amt_rank, aum_ref=1e10) -> dict: ...
```

- `execution_days_profile`：mask=`isfinite(traded)&traded>0&isfinite(adv)&adv>0`；`days=execution_days(traded[mask]*aum, adv[mask], p_cap, d_max)`；返回 `n_total_cells / n_trade_cells / n_missing_adv / n_finite / n_infeasible / infeasible_rate / share_gt1..share_gt4 / mean_days / median_days / max_days / p_cap / d_max`；share 在 `n_finite` 内计算；`n_infeasible=days 为 NaN`（含 required days > d_max）。
- `delay_drag_from_marginals(M,h)`：`h<=1` 返回全 0；否则取前 `h-1` 列，全部有限的行才计算 `Σ_{j=1}^{h-1}((h-j)/h)*M[:,j-1]`，其余 NaN；`delay_drag_from_curve(A,h)` 先由累计曲线 `A` 求边际 `M[:,0]=A[:,0]`、`M[:,j-1]=A[:,j-1]-A[:,j-2]`（j≥2）再调用上式。
- `delay_stats(values)`：有限值 `x`；`n=x.size`；`mean_monthly=mean(x)`；`annualized=mean*12`；`nw_t=vci.nw_t(x*12)`（空/常数/不足返回 `None`）。负值表示延迟减损（成本为负）。
- `multiday_impact`：`_, imp = vci.impact_panel(traded, adv, sig, float(aum) / float(h))`；返回 `imp['sqrt_c0.5'] * (float(c)/0.5)`（h 日总冲击 = 单日冲击 / √h，无截断时）；h 必须 ≥1，c>0；保持与 `impact_panel` 相同日期索引。
- `participation_quantiles`：同 `verify_capacity_impact.main` 口径 `pm = part.values[traded.values > 0]`；`pctl(pm,50/95/99)` 与 `breach_1x`（有限值 >1 的占比）。
- `capacity_table`：在 `aum_ref` 处的 `part` 计算 `capacity[cap]={'p95': ..., 'p99': ...}`（`cap∈{0.05,0.10,0.20}`）与 `tiers = vci.tier_capacity(traded, part_at_ref, amt_rank, aum_ref)`；供 h=1/2/3 直接调用。

**主流程 `build_payload(data_root, calibration_json, horizons)`**

1. `P = vci.build_panels(data_root)`；`w = vci.make_weights(...)`；`base = vci.evaluate(w,P,universe)`；`traded=month_trades(w)`、`adv=P['amt_m'].reindex_like(w)`、`sig=P['sig_m'].reindex_like(w)`、`amt_rank=P['amt_rank'].reindex_like(w)`。
2. 读取标定 JSON（失败/缺失降级并记 `evidence_warnings`）；确定 `c_main`、标定摘要（`calibration_json` 相对路径、`config_hash`、`evidence_level`、`c_calib_point`、`c_r2`、`c_identifiable`、`c_effective`、`rho`、`alpha0`、`minute_window`）。
3. `A = np.asarray(vci.formation_decay_curve(P, w, h_max=60), dtype=float)`；计算 old-vs-new 的 `diff_day1..diff_dayK`（`K=max(horizons)-1`）边际矩阵（71 期，首期跳过；日期按 `w.index` 对齐，缺失为 NaN）。
4. 对每个 `h∈horizons`：
   - 延迟序列：主 `delay_drag_from_curve(A,h)`、对照 `delay_drag_from_marginals(diff_matrix,h)`，按 `w.index` 建 Series；统计 `delay_stats`。
   - 容量/分层：`part_h_ref = vci.impact_panel(traded, adv, sig, aum_ref / float(h))[0]`；`capacity_table(part_h_ref, traded, amt_rank, aum_ref)`。
   - AUM 网格 `AUM_GRID` 逐点：`part_h, _ = vci.impact_panel(traded, adv, sig, aum / float(h))`；`imp_h = multiday_impact(traded, adv, sig, aum, h, c_main)`；`p50/p95/p99/breach_1x` 用 `part_h` 同样本；`okm = base.series.ok & isfinite(delay_primary)`；`net = ex[okm] - 2*t[okm]*fee_bps/1e4 - imp_main[okm] - delay_primary[okm]`；记录 `impact_annual / net_annual / t_net / n`（全样本），并对 AUM=`1e10` 额外算 S1/S2 分段（`SEGMENTS`，同 `okm`）。
   - `breakeven`：`vci.breakeven_aum(base['base_net'] - delay_ann_primary, ref['impact_annual'], aum_ref, 'sqrt')`。
5. `baseline`（h=1）与 `multiday`（h=2,3 或全部 horizons）结构同构；h=1 的 `rows/capacity/tiers/segments` 应与现行锚点 `out/capacity_impact.json` 逐位一致（误差 ≤1e-9）。
6. `execution_days`：AUM 集合 = `AUM_GRID` ∪ 各 h 的 p95≤10% 容量（去重排序）；逐点调用 `execution_days_profile`。
7. `checks`：① `weights_row_sum_ok`（行和 0/1、非负）；② `anchor_reconcile`（若 `out/capacity_impact.json` 存在：`base_net`、`turnover_ann`、1e10 行 `p95/impact_sqrt_c0.5/net_sqrt_c0.5`、`capacity['0.10']['p95']`、`tiers.low.cap10_aum` 差值 ≤1e-9；否则 `skipped=True`）；③ 每个 h `p95` 与 `impact_annual` 随 AUM 单调不减；④ `capacity_h` p95/p99 与 `h × capacity_1` 相对误差 ≤1e-9；⑤ `tier cap10_h` 与 `h × tier_cap10_1` 相对误差 ≤1e-9；⑥ `delay_h1_zero=True`；⑦ `execution_profile_consistent`（`n_finite+n_infeasible==n_trade_cells`；share∈[0,1]；均值∈[1,d_max]）。

**JSON 顶层键（严格无 NaN/Inf、无时间戳）**

```
meta, baseline, multiday, delay_cost, execution_days, checks
```

- `meta`: `p056`, `report_date='2026-12-16'`, `variant='exQ1_EW_tradable'`, `package_version='3.18.3'`, `sample_start/end`, `n_months`, `n_valid_months`, `aum_grid`, `fee_bps`, `horizons`, `main_c`, `calibration{...}`, `evidence_warnings[]`。
- `baseline`: `base`, `rows`, `capacity`, `tiers`, `breakeven`, `segments`。
- `multiday`: `{'h1': {...同构...}, 'h2': {...}, 'h3': {...}}`（每块含 `rows/capacity/tiers/breakeven/segments/delay_cost{h1:0,primary,old_vs_new}`）。
- `delay_cost`: `formation_curve{mean_A, mean_marginal, n_periods}`, `primary`, `old_vs_new`。
- `execution_days`: `p_cap`, `d_max`, `profiles{'<aum>': {...}}`。
- `checks`: 列表 `[{'id','ok','detail'}]`（`skipped` 允许）。

**CLI**：`python scripts/p056_multiday_capacity.py --data-root ... --calibration-json ... --output-json out/p056_multiday_capacity.json [--report-md docs/analysis/PORTFOLIO_CAPACITY_MULTIDAY_RECOMPUTE.md] [--horizons 1,2,3]`；退出码 0 成功 / 2 参数/输入错误；标准输出打印摘要与写出路径。

### 3.2 新建报告 `docs/analysis/PORTFOLIO_CAPACITY_MULTIDAY_RECOMPUTE.md`

由 `render_markdown(payload)` 确定性生成（无运行时间戳；固定报告日期 2026-12-16），章节：

1. `## §1 核心结论`（h=1 基线现行锚点读数；h=2/3 容量与净超额、延迟拖累；修订后的容量表述与限制）
2. `## §2 数据与口径`（全样本日频 + 分钟窗标定分层；c_effective/证据等级/外推披露；不变式：不改生产/不升版本）
3. `## §3 基线对账与执行天数尾部诊断`（h=1 表、锚点对账、`execution_days` 表）
4. `## §4 延迟成本（1-2 日 alpha 衰减）`（A(h)/边际/主口径与 old-vs-new 对照）
5. `## §5 多日执行复算结果`（模型公式、h=1/2/3 净超额/冲击/容量/分层/分段/盈亏平衡表）
6. `## §6 结论与建议`（现行锚点 vs 复算口径；使用边界建议）
7. `## §7 限制与观察`（分钟窗外推、固定拆分、尾部不可完成、c 不可识别、延迟不显著、`net(h)` rho 观察、旧报告快照差异）
8. `## §8 复现`（命令、JSON/报告路径、校准命令）

旧报告 `docs/analysis/PORTFOLIO_CAPACITY_IMPACT_STRESS.md` 文首元数据块后仅新增一行指针（指向新报告，注明原文为 2026-11-17 历史快照），正文其余不改。

### 3.3 台账与文档

- `docs/PROGRESS.md` 新增 P-056 行（最终 `done`，证据链接/读数/测试/全量/审计）。
- `docs/PROJECT_STATUS.md` §2 roadmap #4 行更新为已完成（P-056，明确不改生产/不升版本），更新日期 2026-12-16；§1 无需新增版本行。
- 不修改 `README.md` / `CHANGELOG.md` 版本段（无版本变更）；如 CHANGELOG 有未发版记录惯例再核对后决定（默认不改）。

---

## 4. 不变式（INV）

| # | 判据 | 承载 |
|---|---|---|
| INV-1 | h=1 基线与现行锚点 `out/capacity_impact.json` 逐位一致（误差 ≤1e-9）；探针 F-2/F-3 可复现 | T056-5 / 真实运行 `checks.anchor_reconcile` |
| INV-2 | 多日均匀拆分冲击与容量满足公式：无截断时 `impact_h = impact_1/√h`；`cap_h = h×cap_1`（p95/p99 与分层）；随 AUM 单调不减、无新增 NaN | T056-4/5 |
| INV-3 | 延迟拖累按精确权重 `(h-j)/h` 计算，h=1 恒 0，缺失 A 行记 NaN；统计只对有限样本，|t|<1.96 不宣称显著 | T056-2/3 |
| INV-4 | `execution_days_profile` 分类完备（`n_finite+n_infeasible==n_trade_cells`）、占比∈[0,1]、均值∈[1,d_max]、随 AUM 单调 | T056-1 |
| INV-5 | 输出严格 JSON（`allow_nan=False`，NaN/Inf→null）无时间戳可复跑；报告确定性、所有数值可由 payload 追溯 | T056-11 / 真实复跑比对 |
| INV-6 | 版本保持 3.18.3、缓存键 `v2.4.0-cache` 不变；不改生产模块/默认路径/`out/capacity_impact.json` 锚点内容；不新增依赖 | T056-9/10；`git diff` 复核 |
| INV-7 | 新测试在无 `E:\` 数据的合成夹具下全绿；报告/旧指针/roadmap 契约可验证；全量回归 0 新增失败 | T056-1~11；Step 9/10 |

---

## 5. 用例（T056-1~11）

| ID | 用例 | 落点 |
|---|---|---|
| T056-1 | `execution_days_profile` 合成输入 | `tests/test_p056_multiday_capacity.py::test_execution_days_profile` |
| T056-2 | `delay_drag_from_curve` / marginals 公式与 NaN | 同上 `test_delay_drag_from_curve` |
| T056-3 | `delay_stats` 年化/NW t/符号 | 同上 `test_delay_stats` |
| T056-4 | 多日均匀拆分冲击恒等式/截断 | 同上 `test_multiday_impact_scaling` |
| T056-5 | 容量与分层 h 倍缩放 | 同上 `test_capacity_scaling_h` |
| T056-6 | CLI `--help` + 导入/复用契约 | 同上 `test_cli_help_and_import_contract` |
| T056-7 | 新报告章节/结论/确定性 | 同上 `test_report_md_contract` |
| T056-8 | 旧报告指针 + roadmap #4 + 文档状态 | 同上 `test_old_report_pointer_and_roadmap` |
| T056-9 | 不升版本/缓存键/保护面 | 同上 `test_no_version_bump_guard` |
| T056-10 | 源码契约（复用、默认输出、不写锚点） | 同上 `test_source_contract` |
| T056-11 | 严格 JSON NaN/Inf→null | 同上 `test_strict_json_sanitizer` |

---

## 6. 回退

1. 删除 `scripts/p056_multiday_capacity.py`、`tests/test_p056_multiday_capacity.py`、`spec/p056-multiday-capacity-recompute/`；
2. 删除新报告 `docs/analysis/PORTFOLIO_CAPACITY_MULTIDAY_RECOMPUTE.md`，移除旧报告文首指针；
3. 还原 `docs/PROGRESS.md` / `docs/PROJECT_STATUS.md` 对应行；删除本地 `out/p056_*` 工件（不跟踪）；
4. 无生产代码/版本/缓存键/依赖/锚点变更，回退仅文档与新增研究文件。

---

## 7. 风险与遗留

| # | 项 | 处置 |
|---|---|---|
| R-1 | 分钟窗止于 2023-03-30，2023-04 后为日频外推 | 报告 §2/§7 与 JSON `evidence_warnings` 披露；c_effective 0.5 回退披露 |
| R-2 | 固定 h 日均匀拆分未建模日内执行/跨日成交分布/冲击反馈 | 报告 §7 限制；`execution_days` 尾部诊断提供可行边界 |
| R-3 | 延迟拖累样本内为负但不显著 | 只报读数与 NW t，不宣称套利；old-vs-new 对照；保守解读 |
| R-4 | 旧报告（2026-11-17）与现行锚点（2026-12-15）数据快照差异 | 新报告以现行锚点为准并说明差异；旧报告保留原文 |
| L-1 | 现有 `net(h)` 日 AR(1) rho 与月度 alpha 量纲不一致 | 报告披露观察，不改生产；未来独立评估 |
| L-2 | roadmap #5 流动性 regime/极端月压力测试 | 留后续批次（U-1=A） |
| L-3 | 真实运行耗时 ~56 s（数据加载 + 3 h/8 AUM 复算 + old-vs-new 曲线） | 测试不依赖真实数据；真实运行记录耗时 |
| L-4 | 分钟窗标定工件为既有 `out/capacity_calibration.json`（config_hash 1844c385…，v3.8.1 口径）；当前代码重跑 39 月分钟缓存耗时未完成 | 复用并披露 `calibration_config_hash_vintage`；c_effective=0.5 一致；报告 §2/§7 留痕 |

---

## 8. 变更记录

| 版本 | 日期 | 变更 |
|---|---|---|
| 1.0 | 2026-12-16 | Step 3 初稿：D1-D6、§3 契约、INV-1~7、T056-1~11、回退、风险遗留 |
| 1.1 | 2026-12-16 | Step 9/10 收口：D3 明确 `multiday_impact` 用 `impact_panel(traded, adv, sig, aum/h)`（h 日总冲击=单日/√h）；D2/D7 补标定 vintage 披露；审计 PASS_WITH_FIXES（0×P1/0×P2/3×P3）；状态 verified |
