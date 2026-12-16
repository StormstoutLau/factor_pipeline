# 实施：多日执行模型 exQ1 容量真实口径复算（P-056）

---
id: p056-multiday-capacity-recompute-IMPLEMENTATION
type: implementation
version: 1.1
status: verified
date: 2026-12-16
depends: [p056-multiday-capacity-recompute-DESIGN]
upstream: [p055-ablation-script-closure-CHECKLIST]
---

> **基于设计**：[DESIGN.md](./DESIGN.md) **v1.1**（D1-D6 / INV-1~7 / T056-1~11）
> **档位**：T1；**版本**：保持 **3.18.3**（不升版本）
> **落地文件**：新增 `scripts/p056_multiday_capacity.py`、`tests/test_p056_multiday_capacity.py`、`docs/analysis/PORTFOLIO_CAPACITY_MULTIDAY_RECOMPUTE.md`；更新旧报告指针、`docs/PROGRESS.md`、`docs/PROJECT_STATUS.md`；spec 四文档；本地 `out/p056_multiday_capacity.json`（不跟踪）

---

## 1. 落点

| # | 文件 | 位置 | 改动 |
|---|---|---|---|
| I-1 | `scripts/p056_multiday_capacity.py` | 新建 | 独立研究脚本：`jsonable`/`write_strict_json`、`execution_days_profile`、`delay_drag_from_marginals`/`delay_drag_from_curve`、`delay_stats`、`multiday_impact`、`participation_quantiles`/`capacity_table`、`old_vs_new_marginals`、`compute_horizon`、`build_payload`、`render_markdown`、`main`（CLI） |
| I-2 | `tests/test_p056_multiday_capacity.py` | 新建 | T056-1~11：合成单测（执行天数/延迟公式/统计/冲击缩放/容量缩放/严格 JSON）+ CLI/源码契约 + 报告/旧报告/roadmap/版本守护 |
| I-3 | `docs/analysis/PORTFOLIO_CAPACITY_MULTIDAY_RECOMPUTE.md` | 新建 | 独立报告（由脚本 `--report-md` 确定性生成；§1 核心结论~§8 复现） |
| I-4 | `docs/analysis/PORTFOLIO_CAPACITY_IMPACT_STRESS.md` | 文首元数据块后 | 仅加一行 P-056 后续复算指针，正文不改（历史快照保留） |
| I-5 | `docs/PROGRESS.md` / `docs/PROJECT_STATUS.md` | P-056 行 / roadmap #4 行 | P-056 done + 证据；roadmap #4 标 ✅ 完成（P-056，2026-12-16）；更新日期保持 2026-12-16 |
| I-6 | `spec/p056-multiday-capacity-recompute/` | 新建 | RESEARCH / DESIGN / IMPLEMENTATION / CHECKLIST 四文档 |
| I-7 | `out/p056_multiday_capacity.json` / `out/p056_capacity_calibration.json` | 本地工件（不跟踪） | 严格 JSON 证据（无 NaN/Inf、无时间戳）；分钟窗校准工件（若成功重跑则使用，否则回退既有 `out/capacity_calibration.json` 并披露） |
| I-8 | 生产/版本/锚点 | 零改动 | 不改 `backtest/execution/`、`scripts/verify_capacity_impact.py`、版本锚点、缓存键 `v2.4.0-cache`、`out/capacity_impact.json` 锚点、README/CHANGELOG 版本段 |

---

## 2. 代码与配置

### 2.1 `scripts/p056_multiday_capacity.py`（I-1）

关键实现要点（完整实现见脚本源码）：

```python
def jsonable(obj):
    ...  # NaN/Inf -> None；numpy/pandas 标量 -> Python 原生；dict/list 递归
def write_strict_json(path, payload):
    text = json.dumps(jsonable(payload), ensure_ascii=False, indent=2,
                      allow_nan=False)
    Path(path).write_text(text + '\n', encoding='utf-8')

def execution_days_profile(traded, adv, aum, p_cap=0.10, d_max=5):
    # mask = isfinite(traded) & traded>0 & isfinite(adv) & adv>0
    days = execution_days(traded[mask]*aum, adv[mask], p_cap, d_max)
    # n_finite / n_infeasible / share_gt1..4 / mean/median/max_days

def delay_drag_from_marginals(marginals, h):
    weights = [(h - j)/h for j in range(1, h)]
    out[valid] = marginals[valid][:, :h-1] @ weights  # 缺列 ValueError

def delay_drag_from_curve(A, h):
    # marginals[:, 0] = A[:, 0]; marginals[:, j-1] = A[:, j-1] - A[:, j-2]

def multiday_impact(traded, adv, sig, aum, h, c):
    _, imp = vci.impact_panel(traded, adv, sig, float(aum) / float(h))
    return imp['sqrt_c0.5'] * (float(c) / 0.5)  # h 日总冲击

def capacity_table(part_at_ref, traded, amt_rank, aum_ref=1e10):
    quantiles = participation_quantiles(part_at_ref, traded)
    capacities = {cap: {'p95': capacity_from_p95(p95, aum_ref, cap),
                        'p99': capacity_from_p95(p99, aum_ref, cap)}}
    tiers = vci.tier_capacity(traded, part_at_ref, amt_rank, aum_ref)
```

**数据流**：`build_payload(data_root, calibration_json, horizons)`
1. `P = vci.build_panels(data_root)` → `w = vci.make_weights(..., 'exbottom', {'frac':0.2}, True)` → `base = vci.evaluate(w,P,universe)`；权重行和/非负断言 `weights_row_sum_ok`。
2. `load_calibration` 读 `out/p056_capacity_calibration.json`（回退 `out/capacity_calibration.json`，再缺则 `c_effective=0.5`）；提取 `c_effective`、`c_calib_point`、`c_r2`、`c_identifiable`、`config_hash`、`evidence_level`、`rho`、`alpha0`、`minute_window`；c 不可识别/回退记 `evidence_warnings`。
3. `A = vci.formation_decay_curve(P, w, h_max=60)`；`old_vs_new_marginals(P, w, max_day)` 计算 `diff_j=(w_new−w_old)·(r−rb)`。
4. 每个 `h` 调 `compute_horizon`：延迟主/对照序列与统计；`part_ref`、`capacity_table`；`AUM_GRID` 逐点 `impact_panel`/`multiday_impact`/参与率分位/净超额/NW t；AUM=1e10 分段；`breakeven_aum`。
5. `execution_days.profiles`：AUM 网格 ∪ 各 h p95≤10% 容量；`delay_cost.formation_curve` 前 5 日均值/边际/期数；`checks`：权重、锚点对账、单调性、容量/分层缩放、h=1 延迟 0、执行分布自洽。
6. CLI：`--data-root` / `--calibration-json` / `--output-json`（默认 `out/p056_multiday_capacity.json`）/ `--report-md`（默认不写）/ `--horizons`；失败返回 2，checks 失败返回 1。

### 2.2 报告（I-3/I-4）

`render_markdown(payload)` 确定性生成（固定报告日期 2026-12-16，无运行时间戳、无 NaN 字面量）：
`§1 核心结论` / `§2 数据与口径` / `§3 基线对账与执行天数尾部诊断` / `§4 延迟成本（1-2 日 alpha 衰减）` / `§5 多日执行复算结果` / `§6 结论与建议` / `§7 限制与观察` / `§8 复现`。
旧报告文首元数据块后新增 P-056 指针行（不改正文）。

### 2.3 测试计划（I-2）

`tests/test_p056_multiday_capacity.py`（T056-1~11）：

- `test_execution_days_profile`：合成 traded/adv 验证 `n_finite/n_infeasible/share_gt1..4/mean/median/max`；缺失 ADV 与零交易过滤。
- `test_delay_drag_from_curve`：合成 A 矩阵验证 h=1/2/3 权重公式与 NaN 传播；`marginals` 缺列 ValueError。
- `test_delay_stats`：年化/NW t/空序列/零序列。
- `test_multiday_impact_scaling`：无截断时 `imp_h = imp_1/√h`、c 线性、截断 `min(p/h,1)` 逐票公式。
- `test_capacity_scaling_h`：合成面板验证 p95/p99 容量与分层 cap10 按 h 倍缩放。
- `test_cli_help_and_import_contract`：CLI `--help` exit 0 与函数导出。
- `test_report_md_contract`：报告章节/关键读数（184/368/552 亿等）/无 NaN/无 `generated_at`/旧报告链接。
- `test_old_report_pointer_and_roadmap`：旧报告文首指针、PROJECT_STATUS roadmap #4 含 P-056/✅/报告链接、PROGRESS P-056 done。
- `test_no_version_bump_guard`：`pyproject.toml`/`__init__.py` 3.18.3、`config_v2.py` `v2.4.0-cache`、`backtest/execution/config.py` P-046 默认不变。
- `test_source_contract`：复用 `verify_capacity_impact`/`execution_days`、默认输出独立、锚点只读、严格 JSON、`render_markdown`。
- `test_strict_json_sanitizer`：NaN/Inf → null，`json.loads` 严格解析。

---

## 3. 测试与命令

| 命令 | 预期 | 实测 |
|---|---|---|
| `python -m pytest tests/test_p056_multiday_capacity.py -q`（首次/红） | 文档/报告缺失红 | **3 failed / 8 passed**（5.40 s；T056-7 报告缺失、T056-8 旧报告指针/roadmap、T056-9 `__init__` 引号断言） |
| 同上（绿） | 11 passed | **11 passed**（3.94 s） |
| `python scripts/p056_multiday_capacity.py --calibration-json out/capacity_calibration.json --output-json out/p056_multiday_capacity.json --report-md docs/analysis/PORTFOLIO_CAPACITY_MULTIDAY_RECOMPUTE.md`（真实数据） | exit 0；严格 JSON；报告生成 | **exit 0 / 56.37 s**；JSON 6 键、严格解析无非有限值/无时间戳（33,842 B）；`checks` **8/8 通过**（含 `anchor_reconcile` max_abs_diff 全 0）；报告生成（11,553 B、8 章） |
| `python scripts/p056_multiday_capacity.py --help` | exit 0 | exit 0（T056-6 子进程覆盖） |
| `ruff check .` | 通过 | **All checks passed!** |
| `python -m pytest tests -q`（全量） | 0 新增失败 | **2700 passed / 36 skipped / 2 failed**（1705.84 s，100 warnings）；2 failed 均为环境 `MemoryError`（`test_minute_panels.py::test_T396_9_force_coverage_e2e` 子进程 import MemoryError、`test_p042a_types_config_cleanup.py::TestP042aTypesConfigCleanup::test_09_manual_cleanup_collection_unchanged` pytest 收集 MemoryError）；两例孤立复跑 **2 passed**（86.95 s）→ 等效 **2702 passed / 36 skipped / 0 failed**（基线 2691/36/0 +11） |
| 保护面 `git diff --stat -- backtest requirements.txt requirements.lock scripts/convert_legacy_pickles.py scripts/p030_ipca_bayes_research.py scripts/verify_capacity_impact.py` | 空 | **空**（零生产/默认脚本改动）；`git diff --check` 通过 |
| `out/capacity_impact.json` 锚点 | 保持不变（`597979DC…`） | **`597979DC7D6B4078145399C050EB2EE6D4847B1A95E335412D9EACC5F135E8E5`**（未变） |

---

## 4. 文档与台账

- `spec/p056-multiday-capacity-recompute/`：RESEARCH / DESIGN / IMPLEMENTATION / CHECKLIST 四文档。
- `docs/PROGRESS.md`：新增 P-056 行（最终 done + 四文档版本 + T056 计数 + 真实运行读数 + 全量 + 审计）。
- `docs/PROJECT_STATUS.md`：roadmap #4 标 ✅ 完成（P-056，2026-12-16）并链接新报告/CHECKLIST；不改版本路基 §1（不升版本）。
- 旧报告加指针，正文历史快照保留。
- 不新增 ADR；不改数据/依赖/README/CHANGELOG 版本段。

---

## 5. 回退

见 [DESIGN §6](./DESIGN.md)：删除新脚本/测试/新报告/spec；移除旧报告指针；还原 PROGRESS/PROJECT_STATUS；删除本地 `out/p056_*`（不跟踪）；无生产/版本/缓存键/依赖变更。

---

## 6. 未决/遗留

| # | 项 | 处置 |
|---|---|---|
| L-1 | 分钟数据止 2023-03-30，2023-04 后外推 | 报告 §2/§7 与 JSON 警告披露 |
| L-2 | 固定 h 日均匀拆分简化假设 | 报告 §7 限制 + `execution_days` 尾部诊断 |
| L-3 | 延迟拖累样本内负值但不显著 | 只报读数与 NW t，不宣称套利；old-vs-new 对照 |
| L-4 | 现有 `net(h)` 日 AR(1) rho 口径观察 | 报告披露，不改生产（U-2=A） |
| L-5 | roadmap #5 regime/极端月压力测试 | 本批不做（U-1=A），留后续 |
| L-6 | 分钟窗标定工件为既有 `out/capacity_calibration.json`（config_hash 1844c385…，v3.8.1 口径）；当前代码全量分钟缓存重建耗时未完成 | 复用并披露 `calibration_config_hash_vintage`；c_effective=0.5 一致；报告 §2/§7 留痕 |

---

## 7. 变更记录

| 版本 | 日期 | 变更 |
|---|---|---|
| 1.0 | 2026-12-16 | Step 5 初稿：I-1~I-9、代码骨架、测试计划、版本/文档台账、回退与遗留 |
| 1.1 | 2026-12-16 | Step 9/10 收口：实测回填（绿 11 passed / 3.94 s、真实运行 exit 0 / 56.37 s、checks 8/8、全量等效 2702/36/0、保护面空/锚点未变）；审计 PASS_WITH_FIXES（0×P1/0×P2/3×P3）；状态 verified |
