# 调研文档：P-040 回测假设披露链

---
id: p040-backtest-assumption-disclosure-RESEARCH
type: design
version: 1.1
status: verified
date: 2026-12-04
depends: []
upstream: null
---

> **Feature**: 让回测关键假设（价格基准 / 换手口径 / 空头腿未建模 / 成本模型）成为回测结果的**强制披露区块**，并在报告出口渲染；缺失即抛错，而不是静默省略。
> **创建日期**: 2026-12-04
> **状态**: **verified**（Step 2 异构复核 PASS_WITH_FIXES：0×P1 / 0×P2 / 4×P3 就地修复，记录 §8）
> **Spec 步骤**: Step 1-2
> **来源**: [PROGRESS.md](../../docs/PROGRESS.md) P-040 行（2026-12-04）｜[REVIEW_ARCH_2026-12-04.md](../../docs/private/REVIEW_ARCH_2026-12-04.md) v1.4 §2.2 / §3.4 / §8 M-1

---

## 1. 调研目标

**核心问题**：

1. **披露链断在哪一环**：engine 已把 `price_basis` / `turnover_basis` / `short_leg_unmodeled` 写入内部结构，是「报告层没渲染」还是「回测结果根本没有报告层」？引擎是否在生产编排路径上？
2. **回测报告层应落在哪**：新建 `backtest/report.py`、扩展 `reporting.py` 的 `PipelineExecutionReport`，还是独立生成器？哪种落点能强制 `assumptions` 且不改变默认数值产物？
3. **成本口径如何标注**：`tradability.CostModel`（分项成本）与 `execution/shell/panels.py` 的 `FEE_BPS=10.0`（固定 bps 近似）两套口径，如何在不合并计算的前提下让输出可区分？

## 2. 调研方法

### 2.1 使用的工具

| 工具 | 用途 | 查询 / 对象 |
|------|------|-------------|
| Read | 仓内源码直读（T1） | `backtest/engine.py`、`reporting.py`、`pipelines_v2.py`、`backtest/pipeline_integration.py`、`backtest/execution/shell/panels.py`、`backtest/tradability.py`、`backtest/data_contract.py` |
| Grep | 符号/键名调用面（T1） | `short_leg_unmodeled`、`price_basis`、`turnover_basis`、`PipelineExecutionReport`、`FactorBacktestEngine`、`FactorProcessingPipelineV2` |
| Glob | 回测包模块清单（T1） | `backtest/*.py`（41 个模块，无 report 模块） |
| WebSearch | 外部标准/行业实践（T2） | `backtest assumptions disclosure reporting quantitative research limitations best practice` |

### 2.2 调研范围

- **时间范围**：外部资料 2014-2026；仓内以当前工作树（包版本 3.12.1）为准。
- **领域**：回测方法论披露规范、量化研究报告层、交易成本口径。
- **排除**：不做数值重跑与默认 SHA 对照（untrusted 只读；SHA 验证留 Step 9/10）；不审 `backtest/execution/` 冲击模型内部（P-046 范围）。

### 2.3 降级链（检索失败/不可直读的处置）

| 目标通道 | 实际通道 | 读到的事实 / 未取证 |
|---|---|---|
| SBAI 回测指南 PDF 原文 | WebSearch 摘要（PDF 未直读） | 摘要明确「§3 Assessing underlying assumptions」要求披露成交时点（同收盘 vs 延迟）、交易成本/费用/融资成本等假设；**发布日期未在摘要中出现**，故按访问日 2026-12-04 登记，Publication 标「未取证」 |
| CFA Institute 文章原文 | WebSearch 摘要 | 2014-08-11 博文原文可解析：要求「clear and prominent disclosure that the returns are theoretical, and describe all the assumptions made and their limits」 |
| Harvey & Liu 回测协议论文全文 | WebSearch 摘要（SSRN 3275654） | 论文提出投资策略回测协议；全文未直读，仅取「协议化披露」这一定性结论，标 T2 |
| 仓内结论 | 源码/文档直读 | 全部 F-1~F-9 均为 T1 直读（文件 + 行号）；无「未取证」项 |

## 3. 调研发现

### 3.1 披露链现状

#### F-1 假设写入点存在，但只挂在单因子结果的 `tradability` 子块（T1）

- **位置**：[engine.py](../../backtest/engine.py) L465-L473（整幅路径）与 L631-L639（流式路径）
- **读数**：两条路径均写入
  - `'price_basis': meta.get('price_basis', 'raw_adj_ref')`
  - `'leg_scope': 'long_only'`
  - `'short_leg_unmodeled': True`
  - `'turnover_basis': 'effective_long_only'`
  - 外加 `report` / `meta` / `diagnostics` 三块
- **关键限制**：该块仅在 `tradability_inputs` 非 None 且 `policy.mode != "off"` 时构造（[engine.py](../../backtest/engine.py) L435-L473）；**默认路径（无 tradability）不产生任何 assumptions 类字段**。
- **相关性**：证明「假设已在引擎内」，缺口在出口。

#### F-2 回测结果结构无顶层 `assumptions`（T1）

- **位置**：[engine.py](../../backtest/engine.py) L494-L518（单因子返回）与 L652-L672（流式返回）；`run()` L680-L708 返回 `{factor_name: metrics}`。
- **读数**：单因子结果键为 `rank_ic_series` / `rank_icir` / `pearson_ic_series` / `pearson_icir` / `ic_decay` / `hit_rate` / `turnover` / `long_short_returns` / `spread`，可选 `tradability` / `alignment` / `overnight_gap`。**无 `assumptions` / `limitations` / `cost_model`**。
- **上游桥**：[pipeline_integration.py](../../backtest/pipeline_integration.py) L204-L210 `run()` 返回 5 个键（`engine_results` / `factor_ranking` / `health_reports` / `drift_verdicts` / `drift_summary`），同样无披露块。

#### F-3 `reporting.py` 是「流水线执行报告」，与回测假设无关（T1）

- **位置**：[reporting.py](../../reporting.py) L17-L44（`PipelineExecutionReport` 字段）、L95-L150（Markdown 渲染）。
- **读数**：字段仅 `pipeline_name` / `pipeline_version`（L40 = `3.12.1`）/ `start_time` / `end_time` / `steps` / `classification_results`；渲染内容为步骤耗时、输入输出形状、缺失率变化、性能摘要。
- **0 命中**：`diagnostics` / `price_basis` / `turnover` / `assumption` / `limitations` 在该文件均无命中，与 REVIEW §2.2 一致。
- **相关性**：把回测假设塞进该类会造成「流水线执行报告」与「回测结果报告」双职责混用。

#### F-4 `reporting.py` 的唯一生产引用是版本号字符串（T1）

- **位置**：[pipelines_v2.py](../../pipelines_v2.py) L1157-L1163
- **读数**：`_pipeline_version()` 通过 `from .reporting import PipelineExecutionReport` 只读取 `pipeline_version`，异常时回退 `"unknown"`。
- **其余引用**：`tests/unit/test_reporting.py`、`tests/golden/govbase_v1_synth/make_baseline.py` L25/L61、`tests/test_fix3_version_unification.py` L60-L61（测试/基线工件）。
- **相关性**：确认 `PipelineExecutionReport` 在生产侧只承担版本锚点，不承担结果披露。

#### F-5 回测包内不存在报告层（T1）

- **位置**：`backtest/*.py` 共 41 个模块（Glob 读数），无 `report*.py`。
- **相邻机制**：[data_contract.py](../../backtest/data_contract.py) L826-L852 已有披露模式——字段缺失时生成 `KnownGap(code, field, start, end, impact, mitigation)`，其中 L837 `impact="字段不可用，相关研究须披露"`，并配 `CheckResult`（含 `severity` / `context`）。
- **相关性**：披露的「形态先例」已存在，但只服务数据契约，未接到回测结果/报告层。

#### F-6 引擎与回测桥不在生产编排路径（T1，复核 §8 M-1）

- **位置**：仓库级 Grep `FactorBacktestEngine|PipelineBacktestRunner`。
- **读数**：命中面为 `backtest/` 自身、`tests/`、`scripts/verify_*`、`README` / `CODE_WIKI` 文档；`pipelines_v2.py` **不在命中列表**。
- **管线侧事实**：[pipelines_v2.py](../../pipelines_v2.py) L1160 的 `reporting` 引入只用于版本号（F-4），与回测无关。
- **相关性**：真实缺口是「回测结果无报告层 + 引擎不在生产编排」，而不是「现有报告显得比实际更通用」。P-040 的交付物因此应是**回测侧可独立调用的报告层**，不依赖管线编排改造。
- **复核注记（§8 R-1）**：初次 Grep 带 head_limit=40（结果截断）；复核以 limit=100 重跑 → **47 files，`pipelines_v2.py` 不在列表**，结论不变。

### 3.2 成本口径

#### F-7 两套成本口径并存且输出不标注（T1）

| 口径 | 位置 | 读数 |
|---|---|---|
| 分项成本 | [tradability.py](../../backtest/tradability.py) L680-L708 `CostModel` | `commission_bps=2.5`、`min_commission=5.0`、`stamp_tax_bps=5.0`、`transfer_fee_bps=0.1`、`slippage_bps=0.0`；`cost()` 返回 `commission` / `stamp_tax` / `transfer_fee` / `slippage` / `total` 五键 |
| 固定 bps 近似 | [panels.py](../../backtest/execution/shell/panels.py) L33-L34 | `FEE_BPS = 10.0`（双边费率近似，bps/边）、`COST_HORIZONS = (5, 10, 20)`；L821-L826 `cost_by_h[h] = ... * (FEE_BPS + impact_bps) / 1e4` |

- **调用关系**：`backtest/execution/shell` 不被 `engine.py` import（REVIEW §3.4 / R-2 复核），由容量校准脚本消费；属工具分工。
- **缺口**：两边输出均无 `cost_model` 标识，跨工具比较时无法区分口径。

### 3.3 既有消费方与兼容面

#### F-8 三键的唯一消费方是测试与 golden 工件（T1）

- [tests/test_backtest/test_engine.py](../../tests/test_backtest/test_engine.py) L795-L797：断言 `short_leg_unmodeled is True`、`turnover_basis == "effective_long_only"`。
- [tests/test_tradability_p022.py](../../tests/test_tradability_p022.py) L72-L73：把三键抄入快照。
- [tests/test_tradability_pipeline.py](../../tests/test_tradability_pipeline.py) L89：断言 `turnover_basis`。
- [tests/golden/p022_baseline.json](../../tests/golden/p022_baseline.json) **4 组 × 2 键**（L72/156/239/287 与 L83/167/250/296）：`short_leg_unmodeled: true` + `turnover_basis: "effective_long_only"`。
- **含义**：改结构必须以「加法字段 + 既有键保留」方式做，否则会破坏 P-022 快照。

#### F-9 `price_basis` 存在同名不同义（T1）

| 层级 | 位置 | 取值语义 |
|---|---|---|
| `result["tradability"]["price_basis"]` | engine L469 / L635；来源 [tradability_inputs.py](../../backtest/tradability_inputs.py) L435 / L454 | 输入价格的**复权基准**：`raw_close` / `raw_adj_ref` / `high_low` |
| `result["alignment"]["price_basis"]` | [alignment.py](../../backtest/alignment.py) L37-L59、L252 | 指标收益的**成交价类型**：`close` / `open` |

- **风险**：若顶层 `assumptions` 直接复用键名 `price_basis`，会与 P-044 的 `alignment.price_basis` 语义冲突，产生新的解释歧义。

### 3.4 外部标准

#### S-1 SBAI《Guide to Backtesting and Risk Assessment》§3（T2，访问 2026-12-04）

- **要点**：回测必须使用现实交易假设，需回答「是否假设在同一收盘过程中成交、是否有延迟/滑点」「交易成本、费用、融资成本等假设是什么」。
- **相关性**：与「成交时点 + 成本模型」两项假设直接对应，支持把二者设为强制披露字段。

#### S-2 CFA Institute 2014-08-11（T2）

- **要点**：理论回测业绩必须「prominent disclosure」，并「describe all the assumptions made and their limits」。
- **相关性**：支持「缺失即抛错 / 不得静默省略」的门禁式披露，而非可选字段。

#### S-3 Arnott, Harvey & Markowitz, *A Backtesting Protocol in the Era of Machine Learning*（SSRN 3275654，T2）

- **要点**：以协议化清单约束回测流程与披露。
- **订正（Step 2 R-3）**：v1.0 误署「Harvey & Liu」。发表版为 *The Journal of Financial Data Science* Winter 2019, 1(1): 64-74，DOI 10.3905/jfds.2019.1.064，作者 Arnott / Harvey / Markowitz（WebSearch：pm-research 出版页 + Duke PDF 标题页双源命中）。
- **相关性**：支持「报告层模板化 + 字段固定」的工程取向。

## 4. 综合分析

### 4.1 关键发现总结

1. **披露链断在出口而非写入端**：三键已写入 `tradability` 子块，但无顶层 `assumptions`，`run()` / 桥返回值均不含披露块。[置信度: ★★★★★（F-1/F-2/F-4，T1 双源）]
2. **不存在回测报告层**：`reporting.py` 是流水线执行报告，回测包内无 report 模块。[置信度: ★★★★★（F-3/F-5）]
3. **引擎不在生产编排**：生产管线不 import engine；P-040 应交付独立可调用的回测报告层。[置信度: ★★★★☆（F-6，Grep + REVIEW §8 M-1）]
4. **默认路径完全没有假设产出**：无 tradability 时三键不存在，且换手口径与启用时不同（全多空 positions vs effective_long_only）。[置信度: ★★★★★（F-1 控制流直读）]
5. **成本口径可标注、不宜合并**：分项成本与固定 bps 服务不同工具；本批只加 `cost_model` 标识，明细口径留 P-046。[置信度: ★★★★★（F-7 + REVIEW §3.4）]

### 4.2 技术 landscape：三种落点

| 方案 | 做法 | 优点 | 代价 / 风险 |
|---|---|---|---|
| A 新建 `backtest/report.py` | 纯函数：`build_assumptions(...)` + `render(report)`；engine 结果 → 报告 dict/markdown | 职责单一；不碰 `reporting.py`；可被脚本/测试独立调用 | 需新增模块与测试；须定义「引擎不在编排」下的调用入口 |
| B 扩展 `PipelineExecutionReport` | 给该类加 `assumptions` 字段与渲染 | 复用现有类名 | 语义错位（流水线执行 vs 回测结果）；生产唯一引用是版本号（F-4），扩展后仍无生产调用方 |
| C 独立生成器 + 不碰 engine | 只写脚本读 engine 结果并渲染 | 改动最小 | 无法「缺失即抛错」，假设仍可被绕过；不满足验收②的强制语义 |

**倾向**：A（新建 `backtest/report.py`），并在 engine 结果构造处强制注入 `assumptions`；C 作为 A 的调用方示例，不作为主方案。

### 4.3 研究空白

- 仓内没有「回测假设」的字段词表与缺省值定义（尤其无 tradability 路径）。
- 没有区分「输入价格复权基准」与「成交价类型」的命名约定（F-9）。
- 没有报告层与默认 SHA 的兼容策略（新增字段是否进入 golden 快照、如何逐位不变）。

## 5. 幻觉抑制审查（Step 2 预检）

### 5.1 文献验证

| 引用 | ID / URL | 验证方式 | 状态 |
|---|---|---|---|
| SBAI Backtesting Guide | `sbai.org/.../ARP-Backtesting.pdf` | WebSearch 摘要命中 §3；PDF 原文未直读 | ⚠️ 未直读（发布日期未取证） |
| CFA Institute 2014-08-11 | `blogs.cfainstitute.org/investor/2014/08/11/...` | WebSearch 摘要与 URL 日期一致 | ✅ 可解析 |
| Arnott, Harvey & Markowitz Backtesting Protocol | SSRN `3275654`；JFDS 2019, 1(1):64-74, DOI 10.3905/jfds.2019.1.064 | WebSearch：Duke PDF 标题命中 + pm-research 出版页作者/卷期命中；全文未直读 | ✅ ID 可解析（署名订正见 S-3） |

### 5.2 技术声明验证

| 声明 | 来源 | 验证状态 |
|---|---|---|
| engine 写入三键（整幅 + 流式） | `engine.py` L465-L473 / L631-L639 | ✅ 源码直读 |
| `reporting.py` 5 个关键词 0 命中 | `reporting.py` 全文 229 行（当前工作树；REVIEW 记 222 行为旧计数） | ✅ 直读 |
| `PipelineExecutionReport` 生产侧只做版本锚点 | `pipelines_v2.py` L1157-L1163 + 全仓 Grep | ✅ 直读 |
| 回测包无 report 模块 | `backtest/*.py` Glob 41 项 | ✅ 直读 |
| 成本两套口径 | `tradability.py` L680-L708 + `panels.py` L33/L821-L826 | ✅ 直读 |
| `price_basis` 同名不同义 | `engine.py` L469 + `alignment.py` L37-L59 | ✅ 直读 |

### 5.3 待修正项

- [x] REVIEW §2.2 原表述「报告会显得比实际更通用」应替换为 §8 M-1 的框架修正（「回测结果无报告层 + 引擎不在生产编排」）——本文件已按修正版记录，Step 2 复核确认无残留旧措辞。
- [x] SBAI 指南发布日期——复核检索仅返回同一 PDF、无年份字段 → 维持「访问 2026-12-04 + 未取证」，禁止自行补年。
- [x] F-8 测试行号——Step 2 直读 test_engine.py L780-L806：断言块为 L791-L797（short_leg_unmodeled=L795 / price_basis=L796 / turnover_basis=L797），区间引用成立。

## 6. 对设计的输入

### 6.1 可用的技术方案

1. **显式假设构造器**：`build_assumptions(mode, tradability_block, execution_timing, cost_model) -> dict`，在 `_evaluate_factor` 返回前调用；无 tradability 时也返回完整四键（取默认值并标注）。
2. **报告渲染器**：`render_assumptions(report) -> dict / markdown`，缺失必需键即抛 `AssumptionDisclosureError`（新异常）。
3. **成本标识**：`cost_model ∈ {"tradability_detailed", "shell_flat_bps", "none"}`；本批只标注不改计算。
4. **复用披露形态**：参考 `data_contract.KnownGap` 的 `code/field/impact/mitigation` 结构，但回测假设是**固定四键**而非可选缺口表。

### 6.2 关键约束

- 默认路径（无 tradability、`same_close`）的**数值产物逐位不变**；新增字段只能加法。
- 既有三键（`price_basis` / `turnover_basis` / `short_leg_unmodeled`）必须保留，golden `p022_baseline.json` 不因改名而失效（F-8）。
- 顶层 `assumptions` 的键名必须与 `alignment.price_basis` 消歧（F-9）：建议 `input_price_basis` vs `return_price_basis`，或嵌套 `{"execution": ..., "returns": ...}`。
- 报告层不得依赖 `reporting.PipelineExecutionReport` 的语义（F-3/F-4）。
- 负例必须覆盖：删掉/缺一个必需键 → 渲染抛错（验收②）。

### 6.3 风险

| 风险 | 说明 | 缓解 |
|---|---|---|
| 默认路径 assumptions 取值无依据 | 无 tradability 时换手来自全多空 positions，不能照抄 `effective_long_only` | U-2 定案「off 路径」词表与取值 |
| 同名键冲突 | F-9 | 顶层用消歧命名；`alignment` 不动 |
| golden 快照膨胀 | 新键进入 p022 golden 会改变文件内容 | 只在新报告工件中断言；golden 保持原键集合 |
| 引擎不在生产编排 | 报告层可能再次成为「无调用方」 | 交付脚本入口 + 测试；生产接入作为独立议题（U-1） |

### 6.4 未决项登记（四元块）

- **U-1 回测报告层落点**
  - **判据**：Step 3 DESIGN 选定 A/B/C 之一，并给出被拒方案与代价；新增面过 ADR-0010 三问
  - **触发条件**：进入 Step 3 设计时
  - **当前倾向**：A——新建 `backtest/report.py`，`reporting.py` 保持流水线执行报告职责不变
  - **证据等级**：E2（源码直读 + 三种落点代价表）

- **U-2 默认（无 tradability）路径的 assumptions 取值**
  - **判据**：四键在 off 路径均有明确取值与词表，且有单测锁定；不得把 `effective_long_only` 误用于全多空路径
  - **触发条件**：Step 3 定义字段词表时
  - **当前倾向**：`turnover_basis="raw_positions"`、`short_leg_unmodeled=false`、`cost_model="none"`；`price_basis` 取 `"unspecified"`（**Step 3 自查修正**：`data_bridge.py` L104-L108 不携带复权元数据，`raw_close` 不可核实），并新增 `tradability_mode="off"` 说明字段
  - **证据等级**：E2（engine L435-L473 控制流）

- **U-3 成本口径标注范围**
  - **判据**：输出键词表定案（三值枚举），两工具各自标注；不改任何成本数值
  - **触发条件**：Step 3；若与 P-046 同批实施则以其口径为准
  - **当前倾向**：本批只加 `cost_model` 标识；分项/印花税/过户费的口径统一留 P-046
  - **证据等级**：E1（`CostModel` 与 `FEE_BPS` 源码 + REVIEW §3.4 复核）

- **U-4 报告工件与 golden 兼容**
  - **判据**：Step 3 定义报告出口（dict / markdown / 工件路径）与「默认 SHA 逐位不变」的验证方式
  - **触发条件**：Step 3 设计报告接口时
  - **当前倾向**：报告为独立工件（`out/p040_*`），不写入 p022 golden；默认数值产物零改动
  - **证据等级**：E3（待 Step 9 实测 SHA）

## 7. 参考文献

| # | 来源 | Layer | 日期 | 版本 / 定位 |
|---|---|---|---|---|
| 1 | [PROGRESS.md](../../docs/PROGRESS.md) P-040 行 | T1 | 2026-12-04 | 登记时点版本（工作树） |
| 2 | [REVIEW_ARCH_2026-12-04.md](../../docs/private/REVIEW_ARCH_2026-12-04.md) | T2 | 2026-12-04 | v1.4（§2.2 / §3.4 / §8 M-1） |
| 3 | [engine.py](../../backtest/engine.py) | T1 | 2026-12-04 | 包版本 3.12.1；L435-L518 / L631-L708 |
| 4 | [reporting.py](../../reporting.py) | T1 | 2026-12-04 | 包版本 3.12.1（L40）；全文 229 行 |
| 5 | [pipelines_v2.py](../../pipelines_v2.py) | T1 | 2026-12-04 | 包版本 3.12.1；L1157-L1163 |
| 6 | [pipeline_integration.py](../../backtest/pipeline_integration.py) | T1 | 2026-12-04 | 包版本 3.12.1；L123-L210 |
| 7 | [tradability.py](../../backtest/tradability.py) | T1 | 2026-12-04 | 包版本 3.12.1；L680-L708 |
| 8 | [panels.py](../../backtest/execution/shell/panels.py) | T1 | 2026-12-04 | 包版本 3.12.1；L31-L34 / L821-L826 |
| 9 | [data_contract.py](../../backtest/data_contract.py) | T1 | 2026-12-04 | 包版本 3.12.1；L818-L852 |
| 10 | [alignment.py](../../backtest/alignment.py) | T1 | 2026-12-04 | P-044 落地版；L37-L59 / L231-L260 |
| 11 | [test_engine.py](../../tests/test_backtest/test_engine.py) / [p022_baseline.json](../../tests/golden/p022_baseline.json) | T1 | 2026-12-04 | 工作树测试与 golden |
| 12 | SBAI, *Guide to Backtesting and Risk Assessment* | T2 | 访问 2026-12-04（发布日未取证） | PDF 摘要 §3 |
| 13 | CFA Institute, *Does Selling Theoretical Performance Put Investors First?* | T2 | 2014-08-11 | 博文 |
| 14 | Arnott, Harvey & Markowitz, *A Backtesting Protocol in the Era of Machine Learning* | T2 | 2019（JFDS 1(1):64-74，DOI 10.3905/jfds.2019.1.064；访问 2026-12-04） | SSRN 3275654；摘要 |

---

## 8. Step 2 异构复核记录（2026-12-04）

> **异构声明**：§1-§7 由 DeepSeek-V4.1-Flash 会话撰写；本复核由 GLM-5.3-Flash 会话执行 → 异构成立。
> **方式**：① 代码锚点逐个回读（engine.py 两路径 / reporting.py 全文 229 行 / pipelines_v2.py L1157-L1163 / pipeline_integration.py L123-L210 / tradability.py L680-L708 / panels.py L31-L34+L821-L826 / data_contract.py L818-L852 / alignment.py L37-L59 / golden / 三处测试）；② 调用面复核（Grep limit=100 重跑）；③ 外部引用标识符解析（WebSearch 三次）。

**结论：PASS_WITH_FIXES**——0×P1 / 0×P2 / 4×P3，全部就地修复：

| # | 级别 | 发现 | 处置 |
|---|---|---|---|
| R-1 | P3 | F-6 初次 Grep 带 head_limit=40（截断），不足以支撑「`pipelines_v2.py` 不在命中列表」 | 复核 limit=100 重跑 → 47 files，`pipelines_v2.py` 确不在列表；F-6 补复核注记 |
| R-2 | P3 | F-8 golden 写「L72/L83 等 4 处」有歧义 | 改为「4 组 × 2 键」并列出全部行号 |
| R-3 | P2→P3 | S-3 作者署名错误：「Harvey & Liu」实为 Arnott, Harvey & Markowitz（SSRN 3275654 = JFDS 2019, 1(1):64-74, DOI 10.3905/jfds.2019.1.064） | S-3 / §5.1 / §7 三处订正 |
| R-4 | P3 | reporting.py 行数 REVIEW 记 222、实测 229（v1.0 修订时已改） | 复核确认 229 行 |

**遗留（不阻塞 Step 3）**：SBAI 发布年份检索不可解析（无年份字段），维持「未取证」标注；SBAI/CFA/SSRN 原文均未直读，引用等级保持 T2 摘要级。

---

**Review 签字**: _________ 日期: _________
