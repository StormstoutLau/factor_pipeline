# 调研文档：PIT 数据侧修复（P-048）

---
id: p048-pit-data-repair-RESEARCH
type: design
version: 1.1
status: verified
date: 2026-12-08
depends: [p048-pit-data-repair-SESSION, p029-reverse-causality-diagnostics-RESEARCH, p044-signal-return-alignment-DESIGN, p026-external-data-refresh-SESSION]
upstream: null
---

> **Feature**：P-029 G-5 升格——PIT 数据侧修复。评估「上市前记录掩码 / `as_of` 契约 / provenance 落库 / 下游消费面」四类问题的内部可修复面与外部依赖面；T3 调研，零代码。
> **状态**：verified（v1.1，2026-12-08：Step 2 独立复核 PASS_WITH_FIXES——0×P1 / 2×P2 / 2×P3，F-1~F-4 已订正，记录 §10；v1.0 为 Step 1 调研）
> **Spec 步骤**：Step 1-2
> **批次档位**：**T3**（Layer-0 研究 / 文档，零代码）；Stage B 若裁决通过，按 **T1** 扩档
> **基线**：v3.17.1，全量 **2554 passed / 36 skipped / 0 failed**（`out/p029_step9_full.log`）
> **输入依据**：[P-048 SESSION](SESSION.md)；[P-029 CHECKLIST §11 G-5](../p029-reverse-causality-diagnostics/CHECKLIST.md#L264-L272)；[P-030 RESEARCH F-9](../p030-ipca-dml-bayesian-research/RESEARCH.md#L73)；[PROJECT_STATUS DA-2](../../docs/PROJECT_STATUS.md#L261)

---

## 1. 调研目标

1. **消费面**：P-029 E2 读数（`list_date_violation` / `factor_as_of_missing` / `provenance_unknown` / `early_share_above_threshold`）当前是否被任何生产或研究路径消费？G-5 触发条件是否成立？
2. **可修复面**：哪些 PIT 缺陷能在本仓加载 / 契约层修复（掩码、`as_of`、provenance），哪些只能披露，哪些必须外部采购？
3. **边界**：修复如何做到默认路径零变更、不改源数据、不伪造公告日？与 P-044 执行层 PIT、P-026 / DA-2 外部数据的职责如何切分？

**范围**：静态读码 + 既有工件读数 + 消费面 Grep；不执行仓内脚本（工作区 untrusted），不写实现。

**排除**：源数据清洗、真实公告日补全（DA-2）、barra / 行业刷新（P-026）、执行层成交 PIT（P-044）。

---

## 2. 调研方法

| 通道 | 用途 | 查询 / 读取 |
|---|---|---|
| Grep / Read | 消费面、加载器、契约、缓存 | `list_date_violation` / `factor_as_of` / `provenance_unknown` / `change_lag` / `as_of` / `loaded_at` / `pit_required` / `validate_pit` |
| 既有工件 | E2 读数、原始财务扫描、面板规模 | `out/p029_reverse_causality.json`、`out/p029_raw_scan.json`、`E:\Ashare_data\_converted\manifest.json` |
| 上游文档 | 问题来源与边界 | P-029 RESEARCH/DESIGN/CHECKLIST；P-044 DESIGN；PROJECT_STATUS DA-2；P-026 SESSION |

**降级声明（F3/F5）**：探针未执行——工作区 untrusted，禁止执行仓内脚本；数据面用既有工件替代。before/after 计数需 Stage B 在受信环境补跑（U-7）。

---

## 3. 调研发现

### 3.1 消费面（C-1~C-5）

| # | 事实 | 证据 |
|---|---|---|
| C-1 | E2 四项阻断键在 `*.py` 中**仅出现在 P-029 脚本与测试**：`list_date_violation` / `factor_as_of_missing` / `provenance_unknown` / `early_share_above_threshold` 的生产代码命中为 0 | [p029_reverse_causality.py L47-L48 / L504-L518](../../scripts/p029_reverse_causality.py#L47-L518)；Grep（2026-12-08） |
| C-2 | E3 / E5 / E6 全部 opt-in（`enable_endogeneity_check` / `enable_endogeneity_estimators` 默认 False），且不读 E2 键 | [pipelines_v2.py L583](../../pipelines_v2.py#L583)；Grep |
| C-3 | Layer 3 `FactorHealthDiagnoser` 未接入 `pipelines_v2` 生产编排；`PremiumEstimator` 不读 E2 键 | P-028 F-8；[factor_health/__init__.py L77-L110](../../modules/factor_health/__init__.py#L77-L110) |
| C-4 | P-027 Stage 0b 披露字段（`weights_version` / `effective_weights` / `s4_input_stage`）不消费 E2 读数 | P-027 Stage 0b 文档；Grep |
| C-5 | P-030 仅在 RESEARCH F-9 / SESSION 中**引用** E2 结论，不读取 `out/p029_reverse_causality.json`；P-030 当前零代码 | [P-030 RESEARCH F-9](../p030-ipca-dml-bayesian-research/RESEARCH.md#L73)；P-030 SESSION |

> **消费面结论**：G-5 原触发条件「E2 读数被下游消费」**当前不成立**。P-048 维持台账 P2；若 P-030 Stage B 或任何生产 / τ 路径开始消费 E2 读数，升级 P1（U-6）。

### 3.2 加载 / 契约面（L-1~L-6）

| # | 事实 | 证据 |
|---|---|---|
| L-1 | 因子 pivoted API **无 `as_of`** 参数：`FactorPivotAdapter.get_pivoted(factor_names, stock_codes, start_date, end_date)`；`CachedDataLoader.get_pivoted_factors(...)` 同样无 `as_of` | [factor_pivot.py L50-L76](../../backtest/factor_pivot.py#L50-L76)；[cached_data_loader.py L128-L151](../../backtest/cached_data_loader.py#L128-L151) |
| L-2 | 因子宽表路径（`factor_wide`）**无 PIT 过滤**：按 `trade_date` 直接 PIVOT，`loaded_at` 不参与取值；`_detect_schema` 的 skip 集含 `loaded_at`（[L102](../../backtest/factor_pivot.py#L100-L108)）说明修订列已存在于宽表 schema，但**是否多行修订未实测**（写入侧在仓外） | [factor_pivot.py L100-L108 / L128-L176](../../backtest/factor_pivot.py#L100-L176) |
| L-3 | 因子长表路径按 **`MAX(loaded_at)`** 取最新修订，不是按决策时点截断 | [factor_pivot.py L178-L225](../../backtest/factor_pivot.py#L178-L225) |
| L-4 | 因子缓存 `get_pivoted` 无 `as_of`；缓存键不含 `as_of`；`source_signature` 含 `db_loaded_at_max`，adapter 不支持时回退 `"unknown"` | [factor_cache.py L73-L104 / L140-L148 / L221-L230](../../backtest/factor_cache.py#L73-L230) |
| L-5 | 价格加载**已有 `as_of`**：`get_price_matrix(..., as_of=None)`；价格缓存支持按截止时间截断 | [cached_data_loader.py L153-L181](../../backtest/cached_data_loader.py#L153-L181) |
| L-6 | 数据契约 `_pit_checks` 存在但**默认不生效**：`default_fields()` 15 个 `FieldSpec` 均未设 `pit_required=True`；且检查口径是「每股首个非空日 ≥ list_date」，不是逐格检查 | [data_contract.py L591-L624](../../backtest/data_contract.py#L591-L624)、[L228-L258](../../backtest/data_contract.py#L228-L258) |

### 3.3 执行层 PIT 边界（X-1~X-2）

| # | 事实 | 证据 |
|---|---|---|
| X-1 | P-044 的 PIT 契约只到**执行 / 对齐层**：`validate_pit` 校验 `factor_availability` 声明（None / before_close / close）与 `execution_timing` 的组合；`factor_lag_days>0` 直接拒绝 | [alignment.py L197-L222](../../backtest/alignment.py#L197-L222) |
| X-2 | 引擎默认 `factor_availability=None` → `pit_status` 为 `assumed_before_close` / `unknown`；引擎不校验构造输入 `as_of`，也不做上市前掩码 | [engine.py L95-L119 / L210-L212 / L537-L538](../../backtest/engine.py#L95-L538) |

> **边界结论**：P-044 解决「信号 t → 成交 t+1 → 收益」的时点声明；P-048 解决「构造输入本身是否含未来信息」。两者不重叠，不得互相替代。

### 3.4 数据面（D-1~D-6）

| # | 事实 | 读数 / 证据 |
|---|---|---|
| D-1 | P-029 E2 四项阻断：`list_date_violation` / `factor_as_of_missing` / `provenance_unknown` / `early_share_above_threshold` | [p029_reverse_causality.json L296-L381](../../out/p029_reverse_causality.json#L296-L381) |
| D-2 | 上市前记录：**1682 / 5569** 只股票的首个有效因子日早于 `list_date`（30.2%）；口径为「每股 `first_valid_index` < list_date」 | 同上 `pit.list_date`；[p029 脚本 L396-L424](../../scripts/p029_reverse_causality.py#L396-L424) |
| D-3 | 变更时滞：`LT_debt_ratio` 中位 **31 d**、`share_le_5d=1.05%`（>1% 阈值）、n_events **81373**、n_stocks **5689**；原始输入 `share_le_5d=1.04%` | 同上 `pit.change_lag` / `pit.raw_input` |
| D-4 | provenance：`factor_db_loaded_at_max="unknown"`、`price_db_loaded_at_max="unknown"` | 同上 L377-L381 |
| D-5 | 原始财务 **120/120 可读、0 个公告类列**（`n_with_announce_columns=0`，42 个文件为股票宽表）；无法从现有文件恢复真实公告日 | [p029_raw_scan.json L1-L5](../../out/p029_raw_scan.json#L1-L5) |
| D-6 | 面板规模：构造因子 1464×6231（`LT_debt_ratio` 等）、价格 1475×5688、`list_date` 5797×1；对齐后 1464×5684 | `E:\Ashare_data\_converted\manifest.json`；[P-029 RESEARCH D-2/D-3](../p029-reverse-causality-diagnostics/RESEARCH.md) |

### 3.5 可修复面分级（M-1~M-4）

| 级别 | 内容 | 说明 |
|---|---|---|
| **M-1 内部可修（低风险）** | ① 加载层 `list_date` 掩码（opt-in，默认关）；② provenance 透出（`source_signature.db_loaded_at_max` → 结果 meta，缺失标 `unknown`） | 不改源数据、不改默认路径；可单测 |
| **M-2 内部可修（需结构决策 + 实测）** | 因子加载 `as_of` 参数：长表可按 `loaded_at <= as_of` 截断；宽表的可实现性**未定**——`loaded_at` 列已在 schema（L-2），若 DB 对 (trade_date, stock_code) 保留多行修订，可按长表同构实现；若单行则需写侧改造。Step 3 前需对外部 DB 实测（DESCRIBE + 按 (trade_date, stock_code) 计数）；缓存键需纳入 `as_of` | 涉及 loader 契约与缓存版本，需 DESIGN |
| **M-3 仅披露** | `early_share`（1.05%）无公告日不可定罪；退市覆盖 / 幸存者偏差不可内部修复 | 输出可疑清单 + `PIT not_supported` |
| **M-4 外部采购** | 真实公告日 / 修订日 / 历史成分 / 退市覆盖 | 归 DA-2 / P-026；不在本批伪造 |

---

## 4. 修复方案评估（验收①）

| 方案 | 内容 | 可行性 | 风险 | 倾向 |
|---|---|---|---|---|
| **A1 list_date 掩码** | `get_pivoted*` 增加 `mask_pre_listing: bool = False`；开启时把 `date < list_date` 的值置 NaN；输出 before/after 计数 | 高（内部） | 改变历史样本 → premium 漂移；需 opt-in + 对照 | **推荐** |
| **A2 `as_of` 参数** | 因子加载增加 `as_of`；长表 `loaded_at <= as_of`；宽表按 DB 实测结果裁决（多行修订 → 同构实现；单行 → 标 `as_of_unavailable`）；缓存键纳入 | 中（宽表可实现性未定，U-2） | 缓存失效 / 契约变更；与现有 SHA 兼容性 | 有条件推荐（先长表；宽表待实测） |
| **A3 provenance 透出** | 结果 meta 增加 `provenance_status` / `factor_db_loaded_at_max` / `price_db_loaded_at_max`；缺失 `unknown` | 高（已有字段） | 无（加法键） | **推荐** |
| **A4 契约激活** | 给因子字段设 `pit_required=True`，复用 `_pit_checks` | 中（因子不在 default_fields；检查只覆盖首日） | 误报 / 覆盖面不足 | 可选（随 A1） |
| **B 源数据清洗** | 直接删除上市前记录、回填公告日 | 低（越权） | 不可回退；公告日需采购 | 否决 |
| **C 仅披露** | 保持数据不变，报告 `PIT not_supported` + 可疑清单 | 高 | 不解决 30.2% 违例 | **默认基线** |
| **D 外部采购** | 公告日 / 历史成分 / 退市覆盖 | 外部依赖 | 周期不可控 | 并行登记（DA-2） |

> **裁决权在 Step 2-4**：本节是调研倾向，不是最终裁决。

---

## 5. 结论与边界

1. **G-5 触发条件未成立**：E2 读数当前无生产 / 研究消费者（C-1~C-5），P-048 维持 P2。
2. **内部可修的是「掩码 + provenance + 长表 as_of」**；真实公告日与退市覆盖只能外部采购（M-1~M-4）。
3. **不修源数据、不伪造公告日**：所有修复在加载 / 契约层 opt-in，默认路径零变更（U-5）。
4. **不能宣称「PIT 已支持」**：即使 A1+A3 完成，`early_share` 与退市覆盖仍不可证；结论必须写「上市前记录已掩码 + provenance 已披露，PIT 仍为 not_supported」。
5. **与 P-044 分工**：P-044 管执行时点；P-048 管构造输入时点；两者都完成也不构成因果识别。

---

## 6. 未决项登记（四元块）

| # | 未决项 | 判据 | 触发条件 | 当前倾向 | 证据等级 |
|---|---|---|---|---|---|
| U-1 | 上市前记录：掩码 / 剔除 / 仅披露 | before/after 计数 + premium 漂移；默认路径是否零变更 | Step 3 | **掩码 + 披露**（不改源数据） | D-2 |
| U-2 | `as_of` 在宽表路径是否可实现 | 宽表是否对 (trade_date, stock_code) 保留多行修订——`loaded_at` 列已在 schema（L-2），需对外部 DB 实测 | Step 3 前实测 | 长表先行；宽表待实测后裁决 | L-2（Step 2 F-2 订正） |
| U-3 | provenance 粒度 | 文件级 `loaded_at` 是否足够 | Step 3 | 文件级 + `unknown` 回退 | L-4 / D-4 |
| U-4 | 是否激活 `pit_required` | 因子字段能否进入契约 | Step 3 | 随 A1 可选；不单独扩契约 | L-6 |
| U-5 | 默认路径 / 缓存键策略 | 现有 SHA / 缓存是否可保持 | Step 3 | 默认关；`as_of` 开启才换键 | L-4 |
| U-6 | 优先级升级条件 | P-030 Stage B / 生产消费 E2 | 任一发生 | 立即升 P1 | C-1~C-5 |
| U-7 | before/after 读数 | 受信环境补跑探针 | Stage B 启动前 | `LT_debt_ratio` 先行 + 6 因子复算 | 探针未执行 |
| U-8 | 验收因子范围 | 单因子 or 6 因子 | Step 3 | `LT_debt_ratio` + P-032 六因子 | D-6 |
| U-9 | 版本策略 | T1 代码实施是否 patch | Stage B | 代码实施则 patch；T3 不升版本 | 判断 |

---

## 7. 幻觉抑制与引用验证

### 7.1 F1/F2 来源版本

- 本仓文件以「路径 + 行号」为来源版本；外部数据以文件路径 + manifest 字段为来源版本。读取日 **2026-12-08**。
- 本步无外部文献引用（E 类文献在 P-029 / P-030，不重复）。

### 7.2 F3 降级链

- 探针未执行：工作区 untrusted，`out/p048_probe.py` 未创建；E2 读数直接复用 `out/p029_reverse_causality.json`（P-029 Step 9 实测）。
- Grep 通道完整，无工具失败静默跳过。

### 7.3 F4 引用验证表

| 声明 | 来源 | 状态 |
|---|---|---|
| E2 四项阻断读数 | `out/p029_reverse_causality.json` L296-L381 | ✅ 既有工件（P-029 实测） |
| 120 文件 0 公告列 | `out/p029_raw_scan.json` L1-L5 | ✅ 既有工件 |
| 因子加载无 `as_of` | `factor_pivot.py` L50-L76；`cached_data_loader.py` L128-L151 | ✅ 已读码 |
| 宽表无 PIT / 长表 MAX(loaded_at) | `factor_pivot.py` L128-L225 | ✅ 已读码 |
| 价格加载有 `as_of` | `cached_data_loader.py` L153-L181 | ✅ 已读码 |
| `_pit_checks` 默认不生效 | `data_contract.py` L591-L624 + L228-L258（无 `pit_required=True`） | ✅ 已读码 |
| P-044 只管执行层 | `alignment.py` L197-L222；`engine.py` L95-L119 | ✅ 已读码 |
| E2 键 0 生产消费 | Grep 全仓 `*.py` | ✅ 已检索 |

### 7.4 F5 先失败记录

- **N/A（零代码）**：本步不写实现、不跑测试。
- before/after 计数依赖真实面板，需 Stage B 补跑（U-7）。

### 7.5 技术声明验证

| 声明 | 来源 | 状态 |
|---|---|---|
| E2 键仅脚本 / 测试命中 | Grep | ✅ |
| `pit_required=True` 在 `default_fields()` 内 0 处（全仓仅 tests/test_backtest/test_data_contract.py L118 测试用例存在） | Grep `data_contract.py` L228-L258 + 全仓 Grep | ✅（Step 2 F-4 范围限定） |
| 缓存 source_signature 含 `db_loaded_at_max` | `factor_cache.py` L140-L148 | ✅ |
| `list_date` 另被 tradability 使用（IPO 豁免 / 无涨跌停源） | `tradability_loader.py` L563-L571 / L737-L757 | ✅（与 E2 无耦合） |

---

## 8. 对 Step 2-4 的输入

### 8.1 Step 2（独立复核）重点

1. 消费面结论 C-1~C-5 是否可复现：E2 键生产命中是否为 0；E3/E5/E6 / Layer3 / P-027 / P-030 是否确实不读。
2. 加载器事实 L-1~L-6 的行号与语义：`as_of` 缺失、宽表无 PIT、长表 MAX(loaded_at)、`pit_required` 0 处。
3. D-2 的「1682/5569」口径是否为 `first_valid_index`（而非逐格），避免修复范围误判。
4. U-2（宽表 as_of 可实现性）是否成立——**Step 2 已改判**：`loaded_at` 列已在宽表 schema，可实现性取决于 DB 是否多行修订，需实测（F-2）。
5. 是否遗漏其他 PIT 相关消费面（如 `health_bridge` / `unified_drift` / `parallel_runner`）。

### 8.2 Step 3-4（裁决）需拍板

- D-1：A1（掩码）+ A3（provenance）是否进入 Stage B。
- D-2：A2（`as_of`）只做长表，还是不做。
- D-3：A4（契约激活）是否随 A1。
- D-4：Stage B 是否单独立 T1、验收因子范围（U-8）。
- D-5：披露模板与 `PIT not_supported` 文案（U-1/U-7）。

---

## 9. Step 1 调研记录（2026-12-08）

- **消费面检索**：Grep 全仓 `*.py`（E2 四键 / `p029_reverse` / `reverse_causality.json`）；pipelines_v2 开关行；FactorHealthDiagnoser 调用面；§8.1.5 点名的 health_bridge / unified_drift / parallel_runner / factor_metrics。
- **代码读取**：`backtest/factor_pivot.py`（get_pivoted / _detect_schema / wide / long 三段）；`backtest/cached_data_loader.py`（get_pivoted_factors / get_price_matrix）；`backtest/factor_cache.py`（get_pivoted / source_signature / _get_loaded_at_max）；`backtest/data_contract.py`（_pit_checks / default_fields）；`backtest/alignment.py`（validate_pit）；`backtest/engine.py`（默认值 / validate 调用 / meta 透出）；`scripts/p029_reverse_causality.py`（_audit_list_date / _audit_provenance / pit_audit）。
- **数据读取**：`out/p029_reverse_causality.json`（meta + pit 全段）；`out/p029_raw_scan.json`（头部统计）；`E:\Ashare_data\_converted\manifest.json`。
- **降级链**：探针未执行（工作区 untrusted）；before/after 计数留 Stage B（U-7）。
- **FALSIFIED**：无（Step 1 未发现既有结论被证伪；Step 2 改判 U-2，见 §10 F-2）。

## 10. Step 2 独立复核记录（2026-12-08）

**方式**：独立只读子代理（general-purpose，未参与撰写、未改写文件）执行消费面独立复现（A）、加载/契约锚点回源（B，12/12 命中）、数据工件逐值复核（C）、U-2 宽表判据独立判断与 A1/A3 可行性核验（D）、一致性与互链抽查 16 条（E）。**判定 PASS_WITH_FIXES（0×P1 / 2×P2 / 2×P3）**，主代理逐条回源核验后全部采信并订正。

| 编号 | 等级 | 发现（证据） | 处置 |
|---|---|---|---|
| F-1 | **P2** | SESSION §5 停留在 U-1~U-8 且编号语义与 RESEARCH U-1~U-9 错位（SESSION U-2=as_of 语义 vs RESEARCH U-2=宽表可实现性；U-4/U-7/U-8 同样错位），缺 U-9 | SESSION §5 同步为 RESEARCH 版本（U-1~U-9，随 v1.2）；跨文档 U-x 引用消除歧义 |
| F-2 | **P2** | M-2「宽表结构上只有单行/(stock,date)」无仓内证据：`_detect_schema` skip 集含 `loaded_at`（factor_pivot.py L102，主代理回源证实）说明修订列已在 schema；写入侧在仓外，多行与否未实测；且「需新增修订列」与该列已存在矛盾 | 订正 L-2 / M-2 / U-2 / A2：宽表可实现性改为「未定，需对外部 DB 实测（DESCRIBE + (trade_date, stock_code) 计数）」；「长表先行」保守倾向维持 |
| F-3 | P3 | 文档同步残留：SESSION 引言仍写「Step 1 待启动」；PROGRESS 优先级视图（L70）内嵌 P-048 摘要仍 pending / Step 1 待启动；PROGRESS P-048 行 SESSION 版本仍标 v1.0 | 全部订正（随本批账本同步） |
| F-4 | P3 | §7.5「pit_required=True 0 处」仅 data_contract.py 内成立；tests/test_backtest/test_data_contract.py L118 存在测试用例（主代理回源证实） | §7.5 加范围限定「default_fields() 内 0 处；仅测试用例存在」 |

**复核员核验读数**：消费面复现成立——E2 四键全仓 `*.py` 仅 2 文件（P-029 脚本 + 测试），无 import / 无代码读 out/ 工件，测试 L361-381 另有 static guard 守护；E3/E5/E6 开关默认 False、FactorHealthDiagnoser 生产 0 引用、点名四文件（health_bridge / unified_drift / parallel_runner / factor_metrics）无 E2/list_date 耦合、tradability_loader 仅 IPO 豁免用途。锚点 12/12（±5 行内）；数据读数逐值命中（1682/5569、0.010507、81373、5689、31.0、raw 0.010399/82411/5723、120/120/0/42、双 unknown）；`_audit_list_date` 确为每股 `first_valid_index` 口径（D-2 声明属实）；A1（list_date 现成）/ A3（source_signature 已有字段，纯加法）可行；互链 16/16；三方状态一致；无「推演冒充实测」、无「PIT 已支持」越界。

**不确定项（复核员登记）**：① Grep glob 语义异常一次（glob="backtest/*.py" 对 `as_of` 返回 0，path=目录复验命中 price_cache.py L95/L123/L187 证实价格缓存键含 as_of）——不影响 RESEARCH 事实（全部经 Read 直核）；② factor_wide 是否多行修订、外部文件 1475×5688/5797×1 全量读取，留 Step 3 受信环境实测（与 U-2/U-7 一致）。

---

## 11. 变更记录

| 版本 | 日期 | 变更 |
|---|---|---|
| 1.0 | 2026-12-08 | Step 1 调研：C-1~C-5 消费面 + L-1~L-6 加载/契约面 + X-1~X-2 执行层边界 + D-1~D-6 数据面 + M-1~M-4 可修复面分级 + A1~A4/B/C/D 方案评估 + U-1~U-9；探针未执行（untrusted）已披露 |
| 1.1 | 2026-12-08 | Step 2 独立复核 PASS_WITH_FIXES（0×P1/2×P2/2×P3）：F-1 SESSION U 编号同步（P2）/ F-2 宽表 as-of 可实现性改判「未定需实测」（P2，L-2/M-2/U-2/A2 四处订正）/ F-3 文档同步残留 / F-4 pit_required 范围限定；状态 draft → verified |
