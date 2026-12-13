# 设计文档：P-048 PIT 数据侧修复——Step 3-4 裁决

---

id: p048-pit-data-repair-DESIGN
type: design
version: 1.2
status: verified
date: 2026-12-09
depends: [p048-pit-data-repair-RESEARCH, p048-pit-data-repair-SESSION, p029-reverse-causality-diagnostics-CHECKLIST, p044-signal-return-alignment-DESIGN, p030-ipca-dml-bayesian-research-DESIGN]
upstream: null
---

> **Feature**：PIT 数据侧修复裁决——上市前记录掩码（opt-in）+ provenance 披露进入 Stage B；`as_of` 与契约激活**不进入**；不修源数据、不伪造公告日、默认路径零变更。
> **状态**：verified（v1.2，2026-12-13：用户批准 D10 = patch **3.17.2** 与 §6 ③ 偏离；v1.1，2026-12-09：Step 4 独立复核 PASS_WITH_FIXES——0×P1 / 10×P2 / 5×P3，F-1~F-15 已逐条回源核验并订正，记录 §8；v1.0 为 Step 3 裁决）
> **Spec 步骤**：Step 3-4（DESIGN 决策表 + 独立复核）
> **批次档位**：T3 裁决；Stage B 按 **T1** 实施（`backtest/` + `tests/`）
> **基线**：v3.17.1，全量 **2569 passed / 36 skipped / 0 failed**（工件 `out/p030_full_regression.log`，1080.81 s；本会话另做一次独立复跑，计数一致，**无独立日志工件**）
> **输入依据**：[RESEARCH v1.1 verified](RESEARCH.md)；[SESSION v1.2](SESSION.md)；[P-029 CHECKLIST §11 G-5](../p029-reverse-causality-diagnostics/CHECKLIST.md#L264-L272)；[P-044 DESIGN](../p044-signal-return-alignment/DESIGN.md)；[P-030 DESIGN D7](../p030-ipca-dml-bayesian-research/DESIGN.md#L112-L117)；[P-030 异构复审 AUDIT](../p030-ipca-dml-bayesian-research/AUDIT.md)（H-11 掩码口径登记）

---

## 1. 裁决摘要

| 方案 | 裁决 | Stage B | 关键约束 |
|---|---|---|---|
| A1 上市前记录掩码 | **有条件可行** | **进入** | post-load 纯函数；opt-in 默认关；口径固定 `date < list_date`；缺失策略**预注册唯一** |
| A2 因子 `as_of` 截断 | **本批不可行（含长表）** | **不进入** | `_converted` 面板无修订行；DuckDB 路径生产零调用；宽表 `FIRST(val)` 非确定性；长表仅「无消费者 + 换键成本」 |
| A3 provenance 披露 | **有条件可行** | **进入（缩小范围）** | adapter 补 `get_loaded_at_max`；状态集与 P-029 兼容；价格侧外部包只探测 |
| A4 契约激活 `pit_required` | **本批不可行** | **不进入** | 违例 severity=`block` 会阻断现有加载；因子字段不在 `default_fields()` |
| B 源数据清洗 | **否决** | 不进入 | 越权 + 不可回退 + 公告日需外部采购 |
| C 仅披露 | **默认基线** | 随 A1/A3 一并落地 | `pit_status` 三态 + **分态文案**；不宣称「PIT 已支持」 |
| D 外部采购 | **并行登记** | 不进入 | 公告日 / 修订日 / 历史成分 / 退市覆盖 → DA-2 / P-026 |

---

## 2. Step 3 新增事实（本会话独立核实，RESEARCH 未载）

| # | 事实 | 证据 | 对裁决的影响 |
|---|---|---|---|
| N-1 | `FactorPivotAdapter` **未实现** `get_loaded_at_max`；`FactorMatrixCache._get_loaded_at_max` 因此恒回退 `"unknown"`。仓内 `def get_loaded_at_max` **仅存在于测试 fake** | `backtest/factor_pivot.py` 全文无该方法；[factor_cache.py L221-L231](../../backtest/factor_cache.py#L221-L231)；`tests/test_backtest/test_factor_cache.py:67` / `test_cached_data_loader.py:76,93` / `test_price_cache.py:70` / `verify_factor_cache.py:66` | provenance `unknown` 的根因是 **adapter 缺方法**；宽表 schema **代码预期**含 `loaded_at`（`_detect_schema` skip 集，[factor_pivot.py L102](../../backtest/factor_pivot.py#L100-L108)），但**外部 DB 是否真有该列 / 是否多行修订未实测**（U-2）→ A3 仍可实质改善，但不得表述为「DB 已具备」 |
| N-2 | `_converted` 因子面板由 legacy pickle **原样转换**为单一快照宽表（index=dates, columns=stocks），转换脚本只做列去重 + str 化 | [convert_legacy_pickles.py L28-L35 / L61-L92](../../scripts/convert_legacy_pickles.py#L28-L92) | 承载 30.2% 上市前违例的面板**在转换链路上无修订语义** → `as_of` 在该路径不可实现。**限定**：6 个 parquet 的实际列名未逐列证实（工作区外），本条为「转换链路不引入修订语义」的代码级结论 |
| N-3 | `get_pivoted_factors` / `CachedDataLoader(` / `FactorPivotAdapter(` 在**生产编排中零调用**；生产因子路径为 `pipelines_v2 → backtest/data_bridge → DataLoaderV3`（外部包 `Factor_Trading_v3_0`），因子面板由**调用方传入** | 全仓 grep（93 命中）：消费者仅 `scripts/p029_reverse_causality.py:351-355`（`inspect.signature`）与 `tests/` + `tests/.../verify_*.py`；[cached_data_loader.py L52-L62](../../backtest/cached_data_loader.py#L52-L62)（默认工厂为实代码）；[data_bridge.py L25-L73](../../backtest/data_bridge.py#L25-L73)；`engine.py:79` / `pipeline_integration.py:152,227` / `parallel_runner.py:64,251` | DuckDB 侧修复**不影响生产构造输入**；A1 必须落为**调用方可复用的纯函数** |
| N-4 | 宽表路径 `PIVOT ... USING FIRST(val)` 且**不过滤 `loaded_at`**；多行修订下取哪一行**非确定性**。长表路径用 `MAX(loaded_at)`（确定性） | [factor_pivot.py L140-L160](../../backtest/factor_pivot.py#L140-L160)（宽表）；[L197-L212](../../backtest/factor_pivot.py#L197-L212)（长表） | 宽表 `as_of` 必须同时改确定性 tie-break，否则是**伪 PIT**；长表语义已确定性（见 D2 长表单独否决理由） |
| N-5 | `_pit_checks` 违例时 severity=**`block`**（通过时亦 `block`，`list_date` 缺失为 `warn`） | [data_contract.py L596-L624](../../backtest/data_contract.py#L596-L624) | 激活 `pit_required=True` 会**阻断现有加载**（30.2% 违例）→ A4 不进入 |
| N-6 | **缓存键不对称**：因子键 identifier = `{factor}_{start}_{end}_{stock_hash}`（namespace `factor_matrix`, version `v1`）**不含 `as_of`**；价格键 identifier = `{field}_{start}_{end}_{stock_hash}_{adjust}_{as_of_part}` **已含 `as_of`** | [factor_cache.py L200-L213](../../backtest/factor_cache.py#L200-L213)；[price_cache.py L184-L193](../../backtest/price_cache.py#L184-L193) | 未来若实施因子 `as_of` 必须换键 / 升 version（否则 stale 命中），且应与价格侧口径对齐 |
| N-7 | P-030 Stage B **不读** `out/p029_reverse_causality.json`（脚本仅读 `_converted` + `market_data`，披露 `pit_status`） | 本会话通读 `scripts/p030_ipca_bayes_research.py` 全文（异构复审）；`out/p029_reverse_causality.json` 全仓无代码消费者 | G-5 触发条件**仍不成立** → P-048 维持 P2（U-6） |
| N-8 | 价格查询器 `PriceQuery` 来自**外部包** `Factor_DB.query.price_query`（仓内无源码）；`class PriceQuery` 仓内 0 命中 | [cached_data_loader.py L58-L62](../../backtest/cached_data_loader.py#L58-L62) | 价格侧 provenance **不可在仓内修复**，本批只做探测 + 如实披露；不得声称可取得 |
| N-9 | **既有 loaded_at 处理实现**：`DataBridge._apply_loaded_at_lag`（按 `loaded_at` 排序、**始终覆盖取最新值** + `ffill`）**仅被测试调用**（8 处），生产零调用；且其输入需 `loaded_at` 面板（`_converted` 无该数据） | [data_bridge.py L206-L298](../../backtest/data_bridge.py#L206-L298)（L290「始终覆盖，取最新值」、L293-L294 `ffill`）；调用点 `tests/invariants/data_bridge.py:22,61,62` / `tests/test_synthetic_panel.py:67` / `tests/test_backtest/test_look_ahead_bias.py:53,103,135,160,184` | 该实现的「取最新修订 + ffill」语义与 **D2 禁止项同类**，**不得作为 PIT 证据**；登记为既有测试专用实现，本批不改 |
| N-10 | 仓内存在**两套上市资格口径**：`build_eligible`（`list_date + 365 天`）被 **8 个脚本**调用；P-030 / 本批 D1 用 `date < list_date` | `verify_layer3_hac_real.py:68-75,167`；`p032_label_snapshot.py:88` / `p033_label_snapshot.py:84` / `stata_breakpoint_crosscheck.py:87` / `verify_multifactor_multiyear.py:412` / `verify_portfolio_backtest.py:283` / `verify_long_side_research.py:394` / `verify_capacity_impact.py:95` | 掩码口径必须在披露中标明；两套口径**不得互相替代**（D7） |
| N-11 | `CacheManager.status()` 的 `entries` **不含 `source_signature`**（仅 namespace / identifier / version / created_at / size_bytes / shape / data_type） | [cache_manager.py L489-L524](../../backtest/cache_manager.py#L489-L524) | D3 的 provenance 透出必须**自行读 `*.meta.json`**（在 `cached_data_loader.py` 内），**不扩 `cache_manager.py`**（避免超出白名单） |

---

## 3. 决策表（D1-D11）

### D1 A1 上市前记录掩码 —— 进入 Stage B（post-load 纯函数）

- **落点**：新增可复用纯函数模块 `backtest/pit_mask.py`，签名固定为
  `apply_pre_listing_mask(frames: Mapping[str, pd.DataFrame], list_date: Optional[pd.Series], *, enabled: bool = False) -> tuple[dict, dict]`；
  **不改** `FactorPivotAdapter` / `FactorMatrixCache` / `CachedDataLoader` / `DataLoaderV3` 任何现有签名，**不改缓存键**（掩码在缓存读取之后应用，缓存仍存原始 pivoted 数据）。
- **输入方向约定（硬约束）**：函数只接受 **`index=dates, columns=stocks`**（与 `_converted` 面板 / `data_contract._pit_checks` / `engine.factor_data` 一致）；DuckDB `FactorPivotAdapter.get_pivoted` 输出为 `index=stock_code, columns=trade_date`（[factor_pivot.py L171-L176](../../backtest/factor_pivot.py#L171-L176)），**必须先转置**；方向不符必须**显式抛异常**，**禁止按「看起来像日期」猜测**（T048-11）。
- **口径（固定）**：`date < list_date` 的格子置 `NaN`；**不做**上市后成熟期（P-028 `build_eligible` 的 `list_date + 365 天` 口径**不同**，N-10；差异必须在披露中显式登记 —— 登记来源：P-030 异构复审 H-11）。
- **缺失策略（预注册唯一，禁止二选一）**：
  1. `list_date is None` 或为空 Series → **抛 `ValueError`**（调用方显式传参错误）；
  2. 目标股票**不在** `list_date.index` → **不掩码**，计入 `unmasked_missing_list_date` 计数并写入 `warnings`；
  3. `list_date` 取值为 `NaT` → **不掩码**，计入 `unmasked_nat_list_date` 计数并写入 `warnings`。
  三种情形均**不得静默通过**（INV-6）。索引比较前统一 `str()` 归一化（与 `data_contract.py:604` 的原始 `in` 比较不同，本批显式归一化）。
- **输出**：每因子 `before` / `after` / `masked_cells` + 上述两类缺失计数 + `mask_rule="date_lt_list_date"`；源数据只读（INV-1）。
- **默认**：`enabled=False` → 调用方不传即零变更（INV-2）。
- **不做**：不做收益极值清洗、停牌处理等其他清洗。

### D2 A2 因子 `as_of` —— 本批不进入（宽表与长表分别否决）

- **宽表否决依据**：N-4（`FIRST(val)` 非确定性 → 必须同时改 tie-break，否则伪 PIT）+ U-2 未实测（外部 DB 是否多行修订）。
- **长表否决依据**（Step 4 F-2 补）：长表 `MAX(loaded_at)` 语义已确定性（N-4），但 ① **无生产消费者**（N-3：生产因子面板由调用方传入，`_converted` 才是违例载体）；② 实施需**换缓存键 / 升 version**（N-6），属契约变更；③ 与 RESEARCH A2「长表先行」倾向的偏离理由即 ①②——**收益面为零而契约成本非零**，故本批不做。
- **禁止**：不得用「最新修订」冒充 PIT；不得在宽表上仅加 `WHERE loaded_at <= as_of` 而不改确定性 tie-break；**不得把 `DataBridge._apply_loaded_at_lag`（N-9，测试专用、取最新值 + ffill）当作 PIT 能力或证据**。
- **重访条件**（同时满足才重启）：① 外部 DB 实测确认 `(trade_date, stock_code)` 多行修订；② 确认生产因子加载落点（当前为调用方传入）；③ 宽表 tie-break 改为确定性实现（如 `arg_max(val, loaded_at)`）；④ 缓存键纳入 `as_of` 并与价格侧对齐（N-6）。

### D3 A3 provenance —— 进入 Stage B（缩小范围）

- **因子侧（仓内可改）**：为 `FactorPivotAdapter` **加法**实现 `get_loaded_at_max(self, factor_name: Optional[str] = None)`：分别探测 `factor_wide` / `factor_data` 的 `MAX(loaded_at)`，表/列缺失或查询异常回退 `"unknown"`（N-1）。
  - **参数保留理由**：`factor_cache._get_loaded_at_max(factor_name)` 以**位置参数**调用 adapter（[factor_cache.py L226-L228](../../backtest/factor_cache.py#L221-L231)），若 adapter 方法不接收该参数将抛 `TypeError` 并被吞成 `"unknown"`；当前仓内唯一调用点（L126）传 `None`，故 `factor_name` **暂无实际消费者**，仅作接口兼容（Step 4 F-7）。
- **价格侧（仓外，不改）**：`PriceQuery` 属外部包 `Factor_DB`（N-8）→ 本批**只做 `hasattr` 探测 + 如实披露**，**不得修改外部包**（INV-11）、不得声称可取得。
- **状态集（与 P-029 兼容，Step 4 F-6）**：对齐 `_audit_provenance` 既有取值（[p029_reverse_causality.py L366-L393](../../scripts/p029_reverse_causality.py#L366-L393)）：
  `value`（取到值）/ `unknown`（signature 缺字段或 adapter 不支持）/ `no_cache_meta`（无 meta 文件）/ `no_cache_dir`（缓存目录不存在）/ `unreadable`（meta 解析失败）/ `mixed`（多 meta 取值不一致）。
  **禁止把 `unknown` 呈现为已知**（INV-9）。
- **透出位置**：`CachedDataLoader.status()` **加法键** `provenance`（两侧状态 + 取值）；实现**在 `cached_data_loader.py` 内直接读 `*.meta.json`**（N-11：不扩 `cache_manager.py`）；**不改现有键**（`factor_cache` / `price_cache`）。
- **不做**：不改默认加载行为、不改缓存键、不写 E3/E5/Layer 3 键；`_converted` 路径无 provenance → 研究脚本必须显式 `unknown`。

### D4 A4 契约激活 `pit_required` —— 本批不进入

- **依据**：N-5（违例 `block` 会阻断现有加载）+ 因子字段不在 `default_fields()`（15 个 FieldSpec 无 `pit_required=True`，[data_contract.py L228-L258](../../backtest/data_contract.py#L228-L258)）+ 检查口径为「每股首个非空日」而非逐格。
- **重访条件**：掩码（A1）在生产路径启用并稳定后，另立批次评估「逐格 PIT 检查 + warn 级别」。

### D5 Stage B 形态（T1）

- **白名单**：`backtest/pit_mask.py`（新增）、`backtest/factor_pivot.py`（仅新增 `get_loaded_at_max` 方法）、`backtest/cached_data_loader.py`（仅 `status()` 加法键 `provenance`，含读 `*.meta.json`）、`tests/test_backtest/test_p048_pit_repair.py`（新增）。
- **明确不改**：`backtest/cache_manager.py`（N-11）、`backtest/data_bridge.py`（N-9）、`backtest/factor_cache.py` / `price_cache.py`、外部包 `Factor_DB`（INV-11）、`fit/transform` / `pipelines_v2` 默认开关 / 生产配置。
- **禁止**：新增 τ 消费者；新增运行时依赖（仅 numpy/pandas/duckdb 既有）。
- **真实数据**：Stage B 代码 + 单测用合成面板；`E:\Ashare_data` before/after 实测需受信环境（U-7），本批不承诺。

### D6 披露模板（强制，分态文案）

`pit_status ∈ {"not_supported", "masked_pre_listing", "unknown"}`；文案**按状态分列**（Step 4 F-3，禁止用单一文案覆盖三态）：

- `not_supported`（默认，未掩码）：「未做上市前记录掩码；provenance 已披露；无公告日 / 修订日 / 历史成分 / 退市覆盖，**PIT 为 not_supported**。」
- `masked_pre_listing`（掩码开启）：「上市前记录已按 `list_date` 掩码（opt-in，口径 `date < list_date`，**不含上市后成熟期**）；provenance 已披露；无公告日 / 修订日 / 历史成分 / 退市覆盖，**PIT 仍为 not_supported**。」
- `unknown`（provenance / list_date 不可得）：「provenance 或 `list_date` 不可得（见状态集），**PIT 为 unknown**；不得据此推断无前视。」

禁止表述「PIT 已支持」「已修复 PIT」「无前视」。

### D7 边界（与 P-030 / P-028 / P-044 / tradability）

- **P-030**：P-030 Stage B 已**自实现** `mask_pre_listing`（研究脚本内）；Stage B 交付后**评估复用** `pit_mask.apply_pre_listing_mask` 以消除双实现漂移，**不阻塞**本批；P-030 为研究脚本不接生产。
- **P-028 与仓内两套口径**：`build_eligible`（`list_date + 365 天`）在 **8 个脚本**中使用（N-10），与本批 `date < list_date` **不同**；两者均须在各自披露中标明，**不得互相替代**。
- **P-044**：执行层 PIT（`signal t → 成交 t+1 → 收益`）与构造输入 PIT **不重叠**；两者都完成也不构成因果识别。
- **tradability**：`tradability_loader` 的 `list_date` 用途为 **IPO 后前 5 个交易日 no_limit 豁免**（[tradability_loader.py L737-L757](../../backtest/tradability_loader.py#L737-L757)），与 E2 / 本批掩码**无耦合**，不修改。

### D8 测试与验收计划（T048-1~T048-11）

| # | 测试 | 断言 |
|---|---|---|
| T048-1 | 掩码正确性 | `date < list_date` 全置 NaN；`date >= list_date` 不变；源 frame 不被修改 |
| T048-2 | 计数一致性 | `before - after == masked_cells`；逐因子计数与逐格统计一致 |
| T048-3 | 默认关闭 | `enabled=False`（或不调用）→ 输出与输入逐位相同 |
| T048-4 | 缺失策略（预注册唯一） | `list_date=None`/空 → `ValueError`；股票不在 index → 不掩码 + `unmasked_missing_list_date` 计数 + warning；`NaT` → 不掩码 + `unmasked_nat_list_date` 计数 + warning；**无静默通过** |
| T048-5 | 口径标识 | 输出含 `mask_rule="date_lt_list_date"`，且不含 `+365` 语义 |
| T048-6 | provenance 状态集 | fake adapter / fake pq 有无 `get_loaded_at_max`、缓存目录缺失、meta 缺失/损坏、多 meta 不一致 → `value` / `unknown` / `no_cache_meta` / `no_cache_dir` / `unreadable` / `mixed` 六态可判 |
| T048-7 | `get_loaded_at_max` 健壮性 | 表/列缺失或查询异常 → `"unknown"`，不抛；位置参数 `factor_name` 兼容 `factor_cache` 调用约定 |
| T048-8 | 默认路径零变更 | 现有 `get_pivoted*` / `status()` 既有键与返回值逐位不变（回归护栏） |
| T048-9 | 零耦合守卫 | 无 `fit/transform`、无 τ 键、无 pipeline 默认开关改动；`cache_manager.py` / `data_bridge.py` 耦合锚点 + `git status` 验证白名单外文件（含外部包）未改 |
| T048-10 | 披露文案分态 | D6 三态文案齐全且互不混用；不含「PIT 已支持」 |
| T048-11 | 方向校验 | 传入 `index=stocks, columns=dates`（DuckDB pivoted 形态）→ 显式异常；不发生静默错位 |

### D9 优先级与升级条件（U-6）

- **当前**：**维持 P2**（N-7：E2 读数仍无生产 / 研究消费者）。
- **升级 P1 判据（任一成立）**：生产或 τ 路径消费 E2 读数；P-030 Stage B 结论对外发布；掩码在生产路径默认启用。

### D10 版本策略（U-9）

- **已批准（2026-12-13）**：按 **patch 升版本（3.17.2）**，并按仓库惯例同步**版本锚点**（`pyproject.toml` / `__init__.py` / `config_v2.py` / `reporting.py` / 测试 `EXPECTED_VERSION` / README / CHANGELOG / P-042a~d 版本守卫）。
- 若后续需要回退，按「不升版本」处理并在 CHANGELOG 记为研究性加法变更（沿 P-029 / P-030 口径）。

### D11 验收因子范围（U-8，Step 4 F-1 补）

- **范围**：`LT_debt_ratio`（P-029 E2 审计所用因子，违例与变更时滞读数来源）**先行** + 6 个构造因子全量（`current_ratio` / `debt_ratio` / `LT_debt_ratio` / `ocf_yoy_processed` / `UTR_turnover` / `UTR_turnover_new`，即 `_converted` 全部 TARGETS）。
- **口径**：单测用合成面板覆盖全部 6 因子；真实 before/after 读数按 U-7 留受信环境，本批不承诺实测。

---

## 4. 不变式（INV-1~INV-11）

1. **INV-1**：不修改 `E:\Ashare_data` 源数据；掩码仅在内存。
2. **INV-2**：默认路径零变更——新增参数默认关 / 不调用即逐位不变。
3. **INV-3**：零新增运行时依赖。
4. **INV-4**：不新增 τ 消费者；不写 E3/E5/Layer 3 键。
5. **INV-5**：缓存键不变（掩码为 post-load；`as_of` 不实施）。
6. **INV-6**：`list_date` 缺失按 D1 预注册唯一策略处理，禁止静默跳过。
7. **INV-7**：掩码口径固定 `date < list_date`；与 `build_eligible`（`+365 天`）的差异必须披露。
8. **INV-8**：不宣称「PIT 已支持」；`pit_status` 三态如实，文案分态。
9. **INV-9**：provenance 状态集如实，不得把 `unknown` 伪装为已知。
10. **INV-10**：不加 pipeline 默认开关；不改 `fit/transform`。
11. **INV-11**：**不得修改外部包 `Factor_DB`**（含 `PriceQuery`）；不得修改 `cache_manager.py` / `data_bridge.py`（N-9 / N-11）。

## 5. 被拒方案

| 方案 | 否决理由 |
|---|---|
| B 源数据清洗 / 回填公告日 | 越权 + 不可回退 + 公告日需外部采购（DA-2） |
| A2 `as_of`（本批，宽表） | N-4 `FIRST(val)` 非确定性 + U-2 未实测 |
| A2 `as_of`（本批，长表） | N-3 无生产消费者（违例载体是 `_converted`）+ N-6 换键契约成本；收益面为零 |
| A4 契约激活（本批） | N-5 `block` 级会阻断现有加载 |
| 用「最新修订」冒充 PIT | 伪 PIT；违反 D2 禁止项（含 `_apply_loaded_at_lag` 语义，N-9） |
| 在宽表仅加 `loaded_at <= as_of` | N-4 非确定性 → 伪 PIT |
| 掩码静默跳过缺 `list_date` 的股票 | 掩盖数据缺陷；违反 INV-6 |
| 把 `_apply_loaded_at_lag` 当作 PIT 能力 | N-9：测试专用 + 取最新值 + ffill |

## 6. 验收映射（PROGRESS P-048 ①~⑦）

| # | 验收标准 | 落点 | 状态 |
|---|---|---|---|
| ① | 独立 spec 批次：消费面 / 可修复面 / 外部依赖面调研 | RESEARCH §3-§5 | ✅ 已完成 |
| ② | 上市前记录规则 + before/after 计数 | D1 + T048-1/2/4/5/11；真实读数留 U-7 | Stage B |
| ③ | `as_of` / 公告日契约 | **D2 裁决为不进入**；`unknown` 策略由 D3/D6 承接 | ⚠️ **未达成（偏离 RESEARCH A2 倾向）——用户已批准该偏离（2026-12-13），记「偏离已批准」不阻塞** |
| ④ | provenance 可追溯 | D3 + T048-6/7 | Stage B |
| ⑤ | 下游消费面审计（0 消费） | RESEARCH §3.1 + 本文件 N-7 | ✅ 已完成 |
| ⑥ | 默认路径零变更 / 零新增依赖 / 不新增 τ 消费者 | INV-2/3/4/11 + T048-3/8/9 | Stage B |
| ⑦ | 结论 + 重访条件 + 与 P-026 / DA-2 / P-044 边界 | 本文件 §3 / §7 | ✅ 已完成 |

## 7. 风险与重访条件

| # | 风险 | 缓解 | 重访条件 |
|---|---|---|---|
| R-1 | 掩码改变历史样本 → 读数漂移 | opt-in + before/after 计数 + 默认关 | 生产路径需消费 → 另立批次 |
| R-2 | 无公告日 → 仍不能证明 PIT | `pit_status` 三态 + 分态文案 | DA-2 交付公告日 |
| R-3 | 退市覆盖 / 幸存者偏差不可内部修复 | 披露；归 DA-2 | 外部数据交付 |
| R-4 | 双实现漂移（P-030 自实现掩码；`_apply_loaded_at_lag` 既有实现） | D7 复用评估登记 + N-9 禁止当 PIT 证据 | P-048 Stage B 交付后 |
| R-5 | 范围蔓延到生产接线 | 白名单 + 默认关 + T048-8/9 护栏 | 用户明确要求接线 |
| R-6 | provenance 误读为「PIT 已支持」 | 状态集 + 分态文案 + T048-10 | — |
| R-7 | 两套上市资格口径混用（`+365` vs `<list_date`） | D7 登记 + `mask_rule` 输出 | 统一口径另立批次 |

## 8. Step 4 独立复核记录（2026-12-09）

**方式**：独立只读子代理（general-purpose，Agent ID `098c2917`，未参与撰写、未修改文件；全程 Read/Grep/Glob）。**同基座降级声明（RULE-5 / SPEC_COMPLIANCE D-001）**：子代理与本会话同为 MiniMax-M4 基座，仅上下文隔离；结论以回源证据重建，E5 推测不支撑任何判定。**判定 PASS_WITH_FIXES（0×P1 / 10×P2 / 5×P3）**，主代理逐条回源核验后全部采信并订正。

| 编号 | 等级 | 发现（证据） | 处置 |
|---|---|---|---|
| F-1 | **P2** | U-8（验收因子范围）未裁决（RESEARCH §6 U-8 / §8.2 D-4） | 新增 **D11**（`LT_debt_ratio` 先行 + 6 构造因子） |
| F-2 | **P2** | D2 一刀切否决，未区分长表（长表 `MAX(loaded_at)` 已确定性，N-4）与宽表；与 RESEARCH A2「长表先行」偏离无显式论证 | D2 拆为**宽表 / 长表分别否决**，长表理由＝N-3 无消费者 + N-6 换键成本 |
| F-3 | **P2** | D6 单一固定文案与 `pit_status` 三态冲突（未掩码时仍称「已掩码」） | D6 改**分态文案**；T048-10 断言互不混用 |
| F-4 | **P2** | D1/INV-6/T048-4「报错**或**计数披露」二选一未预注册 → 测试不可判定；缺 dtype 归一化口径 | D1 预注册**唯一**缺失策略（三情形）+ `str()` 归一化；T048-4 逐情形断言 |
| F-5 | **P2** | D1 方向校验硬约束无测试落点 | 新增 **T048-11**（DuckDB 形态 → 显式异常） |
| F-6 | **P2** | D3 三态与 P-029 状态集不兼容（`mixed` / `unreadable` / `no_cache_dir` 未映射）；`CacheManager.status()` 不返回 `source_signature`（N-11）且 `cache_manager.py` 不在白名单 | D3 状态集扩为**六态**（对齐 `_audit_provenance`）；透出改为在 `cached_data_loader.py` 内读 `*.meta.json`；INV-11 明确不改 `cache_manager.py` |
| F-7 | **P2** | `get_loaded_at_max(factor_name=None)` 参数无消费者（唯一调用点传 `None`） | D3 补**参数保留理由**（`factor_cache` 位置调用约定，删参会被吞成 `unknown`）；T048-7 断言兼容 |
| F-8 | **P2** | 遗漏既有 PIT 相关实现：`DataBridge._apply_loaded_at_lag`（取最新值 + ffill，仅测试调用）与 `modules/factor_imputer` 的 `list_date` 门控 | 新增 **N-9**；D2 禁止项与 §5 被拒方案显式纳入；R-4 扩展 |
| F-9 | **P2** | 基线「2569/36/0 @1173.50 s」无工件锚点，与仓内唯一 2569 日志（1080.81 s）不一致 | 基线改为工件 `out/p030_full_regression.log`（1080.81 s），独立复跑仅声明「计数一致、无独立日志工件」 |
| F-10 | **P2** | PROGRESS ③（`as_of` 内部 API）因 D2 不进入而未达成，DESIGN 未标注需批准 | §6 ③ 标 ⚠️ **未达成 + 需用户批准该偏离** |
| F-11 | P3 | N-1「非 DB 缺列」越界（依据为硬编码 skip 集，非 DB 实测） | N-1 改为「代码预期含 `loaded_at`，DB 实测未做（U-2）」 |
| F-12 | P3 | N-3 证据枚举遗漏 `cached_data_loader.py:55`（实代码默认工厂） | N-3 补该行 |
| F-13 | P3 | §8 写「N-1~N-7」，实为 N-1~N-8 | 本节编号修正（现 N-1~N-11） |
| F-14 | P3 | INV 未覆盖「不得修改外部包 `Factor_DB`」与 D2 禁止项；D10 未提版本锚点惯例 | 新增 **INV-11**；D10 补版本锚点同步 |
| F-15 | P3 | 未登记 `tradability_*` 的 `list_date` 用途与 `build_eligible(+365)` 的 8 处调用 | 新增 **N-10**；D7 补两套口径与 tradability 边界；新增 R-7 |

**复核员核验读数（主代理回源确认）**：N-1~N-8 断言全部成立（N-1 措辞、N-3 枚举已补）；锚点抽查 10/10 有效；frontmatter 5 个 `depends` id 均存在；D4 依据成立（`default_fields()` 15 个 FieldSpec 无 `pit_required=True`）；D9 依据成立（`out/p029_reverse_causality.json` 无代码消费者）；§6 覆盖 SESSION §6 / PROGRESS ①~⑦ 全部 7 项；全文无「PIT 已支持 / 已修复 PIT / 无前视」越界表述。

**复核员登记的不确定项（主代理确认并保留）**：① `_converted` 6 个 parquet 实际列名未逐列证实（工作区外）→ N-2 限定为「转换链路不引入修订语义」；② 外部 DuckDB `factor_wide` / `factor_data` 是否多行修订、`loaded_at` 是否真实存在（U-2）；③ 本会话独立复跑无日志工件（F-9 已处置）；④ 外部 `PriceQuery` 是否实现 `get_loaded_at_max`（仓内不可见，N-8）；⑤ `modules/factor_imputer` 的 `list_date` 门控是否存在仓外消费者（仓内仅模块自引用）；⑥ E2 读数（1682/5569、1.05%、81373）本次未逐值复算，沿用 P-029 工件。

## 9. 变更记录

| 版本 | 日期 | 变更 |
|---|---|---|
| 1.0 | 2026-12-09 | Step 3 裁决：D1 掩码进入（post-load 纯函数，口径 `date < list_date` + 方向约定）/ D2 `as_of` 不进入 / D3 provenance 进入（adapter 补 `get_loaded_at_max` + 三态）/ D4 契约激活不进入 / D5 T1 白名单 / D6 披露模板 / D7 边界 / D8 T048-1~10 / D9 维持 P2 / D10 版本策略待批准；新增事实 N-1~N-8；INV-1~10；被拒方案 |
| 1.1 | 2026-12-09 | Step 4 独立复核 PASS_WITH_FIXES（0×P1/10×P2/5×P3）后订正：F-1 新增 D11 验收因子范围 / F-2 D2 拆宽表与长表分别否决 / F-3 D6 分态文案 / F-4 D1 预注册唯一缺失策略 + dtype 归一化 / F-5 新增 T048-11 方向校验 / F-6 D3 状态集扩六态 + 透出改为读 `*.meta.json`（N-11）/ F-7 参数保留理由 / F-8 新增 N-9（`_apply_loaded_at_lag` 既有实现）/ F-9 基线改工件锚点 / F-10 §6 ③ 标未达成需批准 / F-11 N-1 措辞 / F-12 N-3 证据补 / F-13 编号修正 / F-14 新增 INV-11 + 版本锚点 / F-15 新增 N-10（两套上市资格口径）+ D7/R-7；状态 draft → verified |
| 1.2 | 2026-12-13 | 用户批准 **D10 = patch 3.17.2** 与 **§6 ③ 偏离（`as_of` 不实施）**；D10 改「已批准」、§6 ③ 记「偏离已批准」；T048-9 守卫措辞对齐（耦合锚点 + `git status`）；状态仍 verified |
