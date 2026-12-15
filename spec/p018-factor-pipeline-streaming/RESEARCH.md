# 调研文档：因子处理管线流式化（P-018）

---
id: p018-factor-pipeline-streaming-RESEARCH
type: design
version: 1.3
status: verified
date: 2026-12-15
depends: [p018-factor-pipeline-streaming-SESSION, v398-p011-dev-backlog-triage-RESEARCH]
upstream: null
---

> **Feature**：P-018 因子处理管线流式化——评估 `iter_periods` / `partial_fit` / `transform_streaming` / CUSUM 协同的可行性、等价性、内存收益与最小可行子集。
> **状态**：**verified（v1.3 = v1.2 + 定向复验）**——F-1~F-13 已回源；RQ-1~RQ-6 与 A-D 已按两轮复核修订。v1.0 复核 **FAIL（1×P1 / 10×P2 / 13×P3）**、v1.1 复核 **PASS_WITH_FIXES（0×P1 / 4×P2 / 13×P3）**，记录见 §11.1~§11.7；**定向复验（§11.8）0×P1 / 0×P2 / 2×P3（已修）→ D-5 达成，Step 3 阻断解除**。
> **Spec 步骤**：Step 1-2（Step 1 事实核对；Step 2 独立复核）
> **批次档位**：Stage A **T3**（零代码）；若裁决进入实施 → **T2**
> **基线**：v3.17.2，全量 **2595 passed / 36 skipped / 0 failed**
> **输入依据**：[SESSION.md](SESSION.md)；[v398 P-011 裁决](../v398-p011-dev-backlog-triage/RESEARCH.md) §3.2/§6.5；[ANALYSIS_V3.0.0.md](../../docs/ANALYSIS_V3.0.0.md) T2（§2.2 任务拆解）；[ARCHITECTURE.md](../../docs/ARCHITECTURE.md) 流式条目

---

## 1. 调研目标

**核心问题**

1. **RQ-1 可行性**：当前全链路有哪些批量假设？哪些组件已具备增量能力，哪些必须重写？
2. **RQ-2 等价性**：流式与批量在什么口径下可判定等价（逐位 / 容差 / 统计）？状态、NaN、缓存如何处理？
3. **RQ-3 收益**：流式能带来多少内存峰值下降？是否足以覆盖全链路复杂度？
4. **RQ-4 边界**：最小可行子集是什么（A 全链路 / B 局部 / C 仅测量 / D 不实施）？
5. **RQ-5 兼容**：默认批量路径 SHA、缓存键、版本与生产开关如何保持不变？
6. **RQ-6 协同**：CUSUM 是否已可流式接入？是否应后置？

### 1.1 答案（v1.1，证据见 §9.4；已按 v1.0 Step 2 复核修订）

| RQ | 答案 | 关键证据 | 置信度 |
|---|---|---|---|
| **RQ-1 可行性** | 全链路共 **5 处批量假设**（统一口径见 §10.1）：① 指纹 `batch_extract` 全样本；② `_intermediate_data` 每步全量副本（fit 5 份 + transform 二次复制）；③ `fit/transform` 整表入参；④ 正交化 hook 恒 `(N·T, K)` 全样本堆叠（`window_mode='rolling'` 未接线）；⑤ CUSUM 入口按全量面板回放。其余 5 步（插补/去极值/rank/中性化/z-score）为**逐日截面**。结论：可行为「逐期驱动 + 5 处改造」，**不是重写全链路**。 | `pipelines_v2.py#L1229`、`#L775`、`#L1381-L1385`；`adapters/orthogonalizer.py#L158-L164`；`pipelines_v2.py#L1670` | 高 |
| **RQ-2 等价性** | **已证上限 = 容差**：截断不变式判据为 `ATOL = 1e-12`，且测的是「截断面板 fit+transform」而非逐期驱动；6 项中仅 imputer 带 NaN（`nan_frac=0.03`）→ **逐位等价未证**。附加前提：`ffill_ts` 必须携带**原始**末值（先 `ffill` 后中位数/0 填充）；分段冷启动（CV `fit(train)/transform(test)`）与整段批量不等价；中性化 `common` 股票集来自 fit 面板，fit≠transform 面板时两条路径不等价；各步 `ddof` 不一致（pandas `std` ddof=1 / `nanstd` ddof=0），重实现须逐步对齐；正交化增量 Gram 归约顺序不同 → 只能容差；warm-up（`min_obs=60`）须复现同一标记。 | `tests/integration/test_pipeline_truncation_invariance.py#L94`、`#L169`、`#L220-L288`；`adapters/imputer.py#L143-L151`；`adapters/neutralizer.py#L148-L172` vs `#L199-L240`；`adapters/processing.py#L317`、`#L396`、`#L445`；`optimizer.py#L605-L609`；`rolling.py#L114-L134` | 中（容差已证）/ 低（逐位） |
| **RQ-3 收益** | 方向确认、**幅度 unknown**。结构上界（口径对齐 F-7 的 `1475×5688`，单因子面板 67.1 MB）：static 管道 fit 5 份 + transform 提升 5 份 = **10 份副本 ≈ 0.67 GB**（示意，不含原表与对象开销；6 因子全量面板本身 402.7 MB）；真实规模基线均为**回测臂/加载臂**：串行峰值 RSS 244.0 MB、4-worker 1172.6 MB；分钟加载 296.6 MB。 | `spec/p047-runtime-memory-smoke-baseline/CHECKLIST.md#L313-L317`；`docs/audit/CHECKLIST_V3.8.1_MINUTE_PANEL_WIRING.md#L210`；`pipelines_v2.py#L775`、`#L1381-L1385` | 中（方向）/ 低（幅度） |
| **RQ-4 边界** | 最小可行子集 = **B（局部流式）**：逐期驱动 + 去全量副本 + `ffill_ts` 状态化，正交化/CUSUM 暂留批量；前置 **C（管线级内存测量）**。**B 增加硬前置**：`ρ_step` 诊断兼容方案——去副本会使 `_collect_rho_steps` 缺键时静默回落 `1.0`（见 U-13）。A 需同时解决正交化归约顺序与全部等价性切面，不建议首期。 | §12.1；`backtest/ablation_runner.py#L724-L790`；Python 代码 `partial_fit\|transform_streaming\|iter_periods` **0 命中** | 中 |
| **RQ-5 兼容** | 可零默认变更：`pipeline_mode='unified'`、CUSUM 默认 False、`orthogonalization` 默认 None。缓存键 = `{factor}_{start}_{end}_{stock_hash}` + `version='v1'`，**不含面板内容** → 固定区间 + 内部迭代可保键不变；**禁止逐日取数**。前提：仍须过 `code_version` 代际门与内容指纹门（失配即删 data+meta），即流式必须以**同一整段载荷**读写同一键。 | `pipelines_v2.py#L499-L522`；`backtest/factor_cache.py#L192-L213`；`backtest/cache_manager.py#L344-L384` | 高 |
| **RQ-6 协同** | `update()` **不是 O(1)**：CUSUM 每次用列表推导重建全历史（单次 O(T)、累计 O(T²)），历史无界；`ThresholdDriftMonitor.update()` 同类（`_compute_ewma` 每次全历史重算）。入口为全量回放 + 每次 `reset` + 前 50% 估 baseline（全样本前视），`drift_alerts` 仅记最后一次 → **后置，但需另立口径**，不得判为「无依赖已关闭」（见 U-7）。 | `backtest/cusum_drift_monitor.py#L173`；`pipelines_v2.py#L1670-L1767`；`backtest/threshold_drift_monitor.py#L81`、`#L126-L139` | 高 |

**Step 1 出口**：上述 6 问全部有证据或显式「unknown」，并给出 A-D 方案的证据化对比，供 Step 3-4 裁决；Step 2 门禁 (a)-(d) 记录见 §11.6。

---

## 2. 什么是流式处理

### 2.1 定义

流式处理（stream processing）不是「用 for 循环读数据」，而是同时满足以下约束的计算范式：

1. **有界内存**：工作集不随总样本量 T 线性增长；通常为 `O(N)`（当日截面）、`O(W×N)`（窗口）或 `O(1/ε)`（草图）。
2. **单遍或有限遍**：数据按时间/分片顺序到达，算法不要求回看全部历史。
3. **增量状态**：只维护充分统计量（均值、方差、协方差、Gram 矩阵、分位草图等），每期更新。
4. **逐期输出**：每期得到该期结果，可被下游消费或落盘。

与「批量（batch）」的核心差别不在数据大小，而在**计算是否依赖全样本物化**。

### 2.2 三种形态

| 形态 | 工作集 | 典型操作 | 精确性 | 本项目相关性 |
|---|---|---|---|---|
| **逐期批处理**（period-wise batch） | `O(N)` / 期 | 当日截面 rank、winsor、中性化 | 精确 | 高：最现实的起点 |
| **增量统计**（incremental statistics） | `O(N)` 或 `O(W×N)` | Welford 均值/方差、滚动 Gram、增量 SVD | 精确或可控误差 | 高：正交化/标准化 |
| **事件级真流式**（event-at-a-time） | `O(1)` | 逐笔/tick 更新、在线学习 | 依算法 | 低：本项目按日频即可 |

> 本项目目标不是 tick 级低延迟，而是**按交易日/窗口的有界内存管道**；把「流式」等同于「事件级」会高估改造范围。

### 2.3 本项目目标形态

- 以**交易日**为最小调度单位：每次取一个 `N×K` 截面（或一个窗口 `W×N×K`）。
- 逐日截面变换（rank / winsor / 中性化）**可精确流式**，只要当日股票池完整。
- 跨期统计（滚动均值/方差/协方差/正交化基）用**增量充分统计量**，窗口外数据不保留。
- 全期统计（全样本分位、全期协方差、全期 rank）**不能精确流式**；只能批量或近似。

### 2.4 常见误区

| 误区 | 事实 |
|---|---|
| 「按日期 for 循环就是流式」 | 若每期仍加载全量面板，内存仍是 `O(T×N)`，不是流式 |
| 「流式一定更快」 | Python 逐日循环可能比向量化批量更慢；收益主要在内存与增量延迟 |
| 「流式一定更省内存」 | 若窗口 W 接近 T，或保留全量中间副本，收益消失 |
| 「近似结果可以冒充精确」 | 分位/协方差等近似必须标注 ε/δ 与用途，不得进入需逐位复现的结论 |
| 「流式可以处理未来数据」 | 流式天然因果；依赖未来期的变换（全期中心化、全期 rank）不可流式 |

---

## 3. 为什么需要流式处理

### 3.1 规模与内存

当前因子面板的量级（**口径对齐 F-7 的 P-047 基线 `1475×5688`**；旧文档 `1464×6231` 已弃用，见 §11.4 P3「规模口径」条）。以 float64 估算：

- 单因子面板：`1475 × 5688 × 8 B ≈ 67.1 MB`
- 6 因子：`≈ 402.7 MB`
- 加上 winsor/中性化/正交化的中间副本与 3D `(T,N,K)` 结构，峰值可达 **GB 级**
- 并行 worker 数 × 单进程峰值，进一步放大内存压力

> 以上为**示意估算，非实测**；管线级实测仍缺（U-12）。

### 3.2 增量更新与延迟

- 生产/研究常按日增量更新；批量路径每天重算全历史，计算量 `O(T×N)`。
- 流式路径每天只处理新增截面，计算量 `O(N)`（或 `O(W×N)`），理论上有 `T/W` 级别的摊薄收益。
- 对回测研究，批量可接受；对每日生产/监控，流式可降低延迟与重复计算。

### 3.3 工程约束

- CI / worker 内存上限；容器 OOM 风险。
- 多因子、多年份、多参数扫描时，内存是主要瓶颈之一。
- 有界内存使并行度更可控，便于水平扩展。

### 3.4 何时**不需要**流式

| 场景 | 原因 |
|---|---|
| 面板可轻松放入内存（如小样本研究、单元测试） | 批量更简单、更快、更易复现 |
| 变换依赖全期统计（全样本分位、全期协方差、全期 rank） | 精确流式不可行；近似会改变结论 |
| 结论要求逐位复现且浮点顺序敏感 | 批量顺序固定，流式归约顺序不同 |
| 一次性研究、无增量更新需求 | 流式改造成本无法回收 |
| 组件本身无状态且已按日截面计算 | 批量循环即可，无需状态框架 |

---

## 4. 哪些情况需要流式处理

### 4.1 决策树

```mermaid
flowchart TD
  Q1{"全量面板是否超出内存预算？"} -->|是| S1["必须分块/流式"]
  Q1 -->|否| Q2{"是否需要每日增量更新？"}
  Q2 -->|否| B1["批量即可"]
  Q2 -->|是| Q3{"变换是否只依赖当日截面？"}
  Q3 -->|是| S2["逐日流式（可精确）"]
  Q3 -->|否| Q4{"是否依赖全期统计？"}
  Q4 -->|是| Q5{"允许 ε-近似？"}
  Q5 -->|是| S3["草图/重采样近似"]
  Q5 -->|否| B2["保留批量"]
  Q4 -->|否| S4["滚动窗口流式"]
```

### 4.2 判定表

| 条件 | 结论 | 本项目对应 |
|---|---|---|
| 数据 > 内存预算，且变换可按日/窗口分解 | 流式收益明确 | 候选 A/B |
| 数据可入内存，但需要每日增量输出 | 增量流式有价值 | 候选 B |
| 变换只依赖当日截面 | 可精确逐日流式 | winsor / rank / 中性化 |
| 依赖滚动窗口统计 | 可用增量 Gram/Welford | 正交化、标准化 |
| 依赖全期统计且要求精确 | 不可流式，保留批量 | 全期分位、全期协方差 |
| 允许 ε-近似 | 草图/重采样 | 仅研究用途，需标注误差 |
| 要求逐位复现 | 批量优先；流式需固定归约顺序 | 默认路径守护 |

### 4.3 本项目的候选边界

| 管线层 | 是否可精确流式 | 理由 |
|---|---|---|
| 数据加载（按日期范围） | 是（SQL 层） | 日期条件下推已存在（F-4），但 API 一次性 `fetchdf()` 物化全段宽表；需新增迭代器 |
| 当日截面 winsor / rank | 是 | 只依赖当日 N 个值（F-2 已证逐行无状态） |
| 中性化（横截面回归） | 是 | 当日 `N×K` 回归，无跨期状态；OOS 日期可现算（F-2） |
| 滚动正交化 | 是（窗口） | 增量 Gram 已实现，但无 `update` 接口且 adapter 未接线（F-3） |
| 全期标准化 / 全期分位 | 否（精确） | 依赖全期分布；生产未使用（F-2） |
| 全期协方差 / 全期 PCA | 否（精确） | 需全期充分统计量或近似 |
| CUSUM / Threshold 漂移监测 | 接口可复用 / 入口不可用 | `update()` 非 O(1)（每次全历史重算，历史无界）；入口按全量面板回放、每次 `reset`、前 50% 估 baseline（F-5 / F-13） |

---

## 5. 收益与代价

### 5.1 收益

| 收益 | 说明 | 可验证指标 |
|---|---|---|
| 内存峰值下降 | 工作集从 `O(T×N)` 降到 `O(N)`/`O(W×N)` | `tracemalloc` 峰值、RSS |
| 增量延迟下降 | 每日只处理新增截面 | 单日耗时、摊销耗时 |
| 重复计算减少 | 不重算全历史 | CPU 时间、缓存命中 |
| 可扩展性 | 支持更多因子/年份/worker | 峰值 × worker 数 |
| 在线监控 | 与 CUSUM/ADWIN 天然协同 | 监测延迟、状态一致性 |

### 5.2 示意内存对比（非实测）

| 配置 | 工作集估算 | 相对批量 |
|---|---|---|
| 批量 6 因子全量 | `1475×5688×8×6 ≈ 402.7 MB`（不含副本） | 1.0× |
| 流式窗口 W=60，6 因子 | `60×5688×8×6 ≈ 16.4 MB` | ≈ 4% |
| 流式当日截面，6 因子 | `5688×8×6 ≈ 0.27 MB` | < 0.1% |

> 真实峰值还包含中间副本、索引、对象开销与 Python 堆；必须以 F-7 实测为准。**收益上界不等于实际收益**。

### 5.3 代价

| 代价 | 说明 | 缓解 |
|---|---|---|
| 状态管理复杂度 | warm-up、重置、断点续跑、跨段一致性 | 显式状态对象 + 契约测试 |
| 等价性风险 | 归约顺序、浮点结合律、NaN 语义 | 固定顺序 / Kahan / 容差预注册 |
| 测试矩阵膨胀 | 组件 × 窗口 × 缺失 × dtype × 批量/流式 | 分层测试 + 属性测试 |
| 运行时开销 | Python 逐日循环、状态更新 | 向量化批内、基准门槛 |
| 缓存/指纹影响 | 产物若不一致需换键/升 version | 先证明逐位一致 |
| 可调试性下降 | 难以检查全量中间面板 | 落盘检查点 + trace |
| 前视风险 | 状态更新顺序错误会引入未来信息 | 因果性测试 + 时间戳审计 |

### 5.4 权衡结论

流式不是「默认更优」，而是**用复杂度换内存/延迟**。只有当实测内存收益、增量收益或工程约束足够强时，才值得承担全链路改造；否则应选 C（仅测量）或 D（不实施）。

---

## 6. 架构解释

### 6.1 批量 vs 流式数据流

```mermaid
flowchart LR
  subgraph B["批量路径（当前）"]
    B1["全量面板 T×N×K"] --> B2["全样本 fit<br/>均值/方差/分位/协方差"]
    B2 --> B3["全量 transform"]
    B3 --> B4["输出 T×N×K"]
  end
  subgraph S["流式路径（目标）"]
    S1["日期/窗口迭代器"] --> S2["当日截面 N×K"]
    S2 --> S3["状态更新<br/>O(N) 或 O(W×N)"]
    S3 --> S4["当日输出"]
    S4 --> S1
  end
```

### 6.2 当前管线分层与就绪度（v1.1，F 项回源后）

```mermaid
flowchart TB
  DL["cached_data_loader<br/>日期下推 + 一次性物化"] --> P["FactorProcessingPipelineV2<br/>逐因子/逐步串行 + 全量副本"]
  P --> I["Imputer<br/>ffill_ts（需状态）"]
  P --> W["Winsor<br/>逐行 percentile"]
  P --> N["Neutralizer<br/>逐日 OLS"]
  P --> T["Rank / z-score<br/>逐行无状态"]
  P --> O["Orthogonalizer<br/>全样本堆叠"]
  P --> C["CUSUM / Threshold<br/>递推可复用 · 非 O(1)"]
  classDef ready fill:#c8e6c9,stroke:#2e7d32;
  classDef partial fill:#fff9c4,stroke:#f9a825;
  classDef batch fill:#ffcdd2,stroke:#c62828;
  class W ready;
  class T ready;
  class N ready;
  class I partial;
  class O partial;
  class C partial;
  class DL partial;
  class P batch;
```

> 颜色含义：绿=已有逐日/增量能力；黄=部分就绪（需补状态或接口）；红=纯批量。与 v0.2 的差异来自 F-1~F-5 回源：Winsor/Rank/z-score 由「红」更正为「绿」（`adapters/processing.py#L229-L242`、`#L314-L328`），Winsor 与 Imputer 拆分为两个节点（前者无状态、后者需携带末值），CUSUM 由「绿」下调为「黄」（入口全量回放）。

### 6.3 状态生命周期

```mermaid
sequenceDiagram
  participant L as 数据迭代器
  participant S as 状态容器
  participant T as 变换器
  participant O as 输出
  L->>S: t 期截面 X_t
  S->>S: warm-up / 更新充分统计量
  S->>T: 状态 + X_t
  T->>O: Y_t
  O-->>L: 下一期
```

关键契约：warm-up 期输出如何标记、窗口如何滑出、状态如何重置、断点如何恢复。这些必须在 DESIGN 中显式定义。

### 6.4 模块映射

| 层 | 当前入口 | 流式候选接口 | 风险 |
|---|---|---|---|
| 数据 | `cached_data_loader.get_pivoted_factors` | `iter_periods(...)` | 物化点/缓存 |
| 变换 | `StaticFactorPipeline.transform` | `partial_fit` / `transform_streaming` | 状态语义 |
| 正交化 | `RollingOrthogonalizer` | `update(X_t)` | 窗口/数值稳定 |
| 监测 | `CUSUMDriftMonitor.update` / `ThresholdDriftMonitor.update` | 递推语义可复用（**非 O(1)**：单次 O(T)、累计 O(T²)） | 历史无界 / baseline-reset 口径 / 阈值与 ARL |
| 编排 | `FactorProcessingPipelineV2` | 新入口 | 默认路径隔离 |

---

## 7. 回退方案

### 7.1 回退阶梯

```mermaid
flowchart LR
  A["A 全链路流式"] -->|等价性/状态失败| B["B 局部流式"]
  B -->|内存收益不足| C["C 仅测量"]
  C -->|仍不足| D["D 关闭 P-018"]
  A -->|P1 缺陷| D
```

### 7.2 触发条件（建议值，待 DESIGN 裁决）

| 触发 | 判据 | 回退动作 |
|---|---|---|
| 数值不等价 | 逐位不一致，或 `max_abs_diff > 1e-10` / `max_rel_diff > 1e-8`（待定） | A → B，保留批量组件 |
| 状态不一致 | 跨段/断点重放结果不一致 | 停止增量，改逐期批处理 |
| 内存收益不足 | 峰值下降 < 20%（建议） | B → C |
| 运行时回退 | 单日耗时增加 > 20%（建议） | 关闭流式默认，保留 opt-in |
| 组件不可流式 | 依赖全期统计且不可近似 | 该组件保留批量 |
| P1 缺陷/前视 | 因果性测试失败 | 立即回退默认批量 |

> 阈值必须在 DESIGN 预注册；不得在结果出来后调整。所有阈值需有测量方案与置信区间。

### 7.3 默认路径与开关

- `enable_streaming=False` 默认；仅显式开启。
- 不改变缓存键；若产物不能逐位一致，先升 cache version 并另立裁决。
- 不改变生产默认开关；版本仅在 API 变更时升 minor。
- 流式代码路径与批量路径隔离，可独立删除/禁用。

### 7.4 回退操作

1. 关闭 `enable_streaming`，恢复批量路径。
2. 删除/停用流式入口与状态对象；保留测试作为回归。
3. 若缓存产物受影响，清理对应 namespace 并重建。
4. 记录回退原因、读数与后续触发条件。

---

## 8. 判据与统计/学术支撑

### 8.1 三类判据

| 类别 | 用途 | 方法 | 备注 |
|---|---|---|---|
| **数值判据** | 流式 vs 批量是否一致 | 逐位、`allclose`、NaN 掩码、排序一致性 | 优先逐位；不可行才容差 |
| **工程判据** | 内存/耗时/扩展性 | `tracemalloc`、RSS、墙钟、双跑中位数 | 描述统计 + 置信区间 |
| **统计判据** | 结果分布/经济含义是否等价 | 配对检验、TOST、KS、bootstrap CI | 非显著 ≠ 等价 |

### 8.2 等价性检验矩阵（建议，待 DESIGN 定稿）

| 层级 | 检验 | 通过条件（建议） |
|---|---|---|
| L1 数值 | 逐位相等 | 所有非 NaN 格子 bitwise 相等 |
| L2 数值 | 容差 | `max_abs ≤ 1e-10` 且 `max_rel ≤ 1e-8`，NaN 掩码一致 |
| L3 截面 | Rank 相关 | 每期 Spearman = 1（允许 NaN 并列规则一致） |
| L4 经济 | IC 差异 | 配对 bootstrap 95% CI 落在预注册等价界内（如 ±0.001） |
| L5 统计 | TOST | 两个单侧检验均拒绝，等价界预注册 |
| L6 分布 | KS | 差异不显著仅作辅助，不能单独证明等价 |

> **关键**：p 值不显著不能证明等价（Lakens 2017）；必须用 TOST/CI + 预注册界。逐位/容差仍是第一道门。

### 8.3 工程判据

- 内存：`tracemalloc` 峰值 + 进程 RSS；至少 3 次，报告中位数与最大值。
- 耗时：单日/全期墙钟；至少 3 次；报告相对回归。
- 扩展性：worker 数 × 峰值；检查是否线性放大。
- 稳定性：长序列重放、断点恢复、窗口边界。

### 8.4 学术支撑（Crossref 已复验）

| # | 文献 | 支撑点 | DOI / 验证 |
|---|---|---|---|
| A-1 | Alon, Matias, Szegedy (1996/1999) | 流式空间下界；精确统计与近似的权衡 | `10.1145/237814.237823` / `10.1006/jcss.1997.1545` ✅ |
| A-2 | Babcock, Babu, Datar, Motwani, Widom (2002) | 数据流模型：有界内存、单遍、近似答案、滑动窗口 | `10.1145/543613.543615` ✅ |
| A-3 | Welford (1962) | 增量均值/方差/协方差的数值稳定更新 | `10.1080/00401706.1962.10490022` ✅ |
| A-4 | Chan, Golub, LeVeque (1983) | 方差更新公式与浮点稳定性；归约顺序影响 | `10.1080/00031305.1983.10483115` ✅ |
| A-5 | Greenwald, Khanna (2001) | ε-近似分位摘要；精确分位需更多空间 | `10.1145/376284.375670` ✅ |
| A-6 | Brand (2002) | 增量 SVD / 在线 PCA，可用于滚动正交化 | `10.1007/3-540-47969-4_47` ✅ |
| A-7 | Page (1954) | CUSUM 连续检验 | `10.1093/biomet/41.1-2.100` ✅ |
| A-8 | Bifet, Gavaldà (2007) | ADWIN 自适应窗口；漂移检测 | `10.1137/1.9781611972771.42` ✅ |
| A-9 | Gama, Žliobaitė, Bifet, Pechenizkiy, Bouchachia (2014) | 概念漂移综述与评估方法 | `10.1145/2523813` ✅ |
| A-10 | Lakens (2017) | TOST 等价检验；非显著 ≠ 等价 | `10.1177/1948550617697177` ✅ |

### 8.5 理论边界

- **精确 vs 近似**：Alon et al. 的流式空间下界说明，一般频率矩/统计量的精确计算在单遍、亚线性空间下不可行；需要近似（ε/δ）或批量。
- **分位数**：Greenwald-Khanna 提供 `O(1/ε log(εN))` 空间的 ε-近似；精确分位必须保留足够样本。
- **浮点**：Welford/Chan 说明增量更新可数值稳定，但归约顺序仍会影响低位；逐位复现需固定顺序或使用补偿求和。
- **漂移**：Page/Bifet/Gama 提供在线检测与评估框架；CUSUM/ADWIN 可作为流式管道的监控层。

### 8.6 结论

「判据是否有统计」——**有，但要分清层次**：

1. 数值等价优先用逐位/容差，不用统计检验替代。
2. 经济含义等价用 TOST/配对 bootstrap，并预注册等价界。
3. 内存/耗时用描述统计与置信区间，不做显著性表演。
4. 近似算法必须报告 ε/δ 与适用边界，不得进入需逐位复现的结论。

---

## 9. 调研方法与计划核查事实（F-1~F-13，v1.1 已回源）

### 9.1 通道

| 通道 | 用途 | 查询 / 读取 |
|---|---|---|
| Grep / Read | 批量假设、增量 API、状态语义 | `iter_periods` / `partial_fit` / `transform_streaming` / `rolling` / `CUSUM` / `fit_transform` |
| 既有工件 | 工作量、就绪度、历史风险 | `docs/ANALYSIS_V3.0.0.md` T2；`spec/v398-p011-dev-backlog-triage/RESEARCH.md` |
| 基线与测试 | 等价性可复用面 | `tests/golden/`、`tests/invariants/`、全量回归、SHA 工件 |
| 实测（**未执行**） | 内存峰值 / 耗时 | 受控小样本 probe；本批降级为既有工件读数 + U-12 跟踪 |

### 9.2 范围与降级声明

- **范围**：`pipelines_v2.py` + `adapters/`（imputer/processing/neutralizer/orthogonalizer）+ `modules/factor_neutralizer` + `modules/factor_orthogonalizer` + `backtest/cached_data_loader.py` / `factor_pivot.py` / `factor_cache.py` / `cache_manager.py` + CUSUM 监测器 + `backtest/data_bridge.py`。
- **排除**：外部包 `Factor_DB` / `Factor_Trading_v3_0` 内部实现（只探测接口）；P-026 数据缺口；P-048 PIT 掩码。
- **降级声明（v1.1）**：代码事实**已执行只读回源**（Windows 工作区、无写操作）；**内存/耗时未做本机 probe**，F-7 仅引用既有工件读数并标注口径差异，由 **U-12** 跟踪。v1.0 的 Step 2 复核已执行（§11），v1.1 **待复跑**。

### 9.3 事实清单（v1.1 状态）

| # | 事实 | 状态 | 关键读数（`file:line`） |
|---|---|---|---|
| F-1 | Pipeline 主流程批量入口与内部状态 | **已核** | `pipelines_v2.py#L460-L630` 配置；`#L1193-L1319` fit；`#L1321-L1396` transform；`#L775` 每步 `X.copy()` |
| F-2 | `partial_fit` 是否存在 | **已核（不存在）** | **Python 代码** `partial_fit\|transform_streaming\|iter_periods` **0 命中**（md 另有 ≥80 行 / 7 文件，均为文档提及；v1.1 复核实测 83 行）；`adapters/processing.py#L229-L242` |
| F-3 | `RollingOrthogonalizer` 增量 Gram 与窗口语义 | **已核（未接线）** | `rolling.py#L64-L137`；`adapters/orthogonalizer.py#L158-L164` 恒全样本 |
| F-4 | 数据加载日期范围与物化点 | **已核** | `factor_pivot.py#L181-L184` 下推；`#L203` 物化；`cached_data_loader.py#L130-L153` |
| F-5 | CUSUM 流式接口与接线 | **已核（非 O(1)）** | `cusum_drift_monitor.py#L119-L211`；复杂度 `#L173`；`pipelines_v2.py#L1670-L1767` |
| F-6 | 缓存键/指纹是否依赖全量面板 | **已核（键不依赖；读时两道门）** | `factor_cache.py#L192-L213`；`cache_manager.py#L63`、`#L344-L384` |
| F-7 | 全量路径内存峰值与耗时基线 | **部分闭合** | 无管线级读数；`spec/p047-.../CHECKLIST.md#L313-L317` |
| F-8 | 有界内存先例 | **已核** | `backtest/execution/shell/loaders.py#L95-L157`；`rolling.py#L86-L111` |
| F-9 | 生产编排调用面 | **已核（含轴向歧义）** | `optimizer.py#L605/L675/L900`；`backtest/ablation_runner.py#L625`；`data_bridge.py#L77-L94` |
| F-10 | 可复用等价性/golden 基线 | **已核** | `backtest/golden_master.py#L190-L373`；`tests/invariants/registry.py#L16-L68` |
| F-11 | 版本/缓存策略约束 | **已核** | `pyproject.toml#L7`；`__init__.py#L59`；`cache_manager.py#L63`；`factor_cache.py#L212` |
| F-12 | 外部依赖边界 | **已核** | `factor_pivot.py#L130` DuckDB；`data_bridge.py#L63` `DataLoaderV3` |
| **F-13** | `ThresholdDriftMonitor.update()` 流式性质（上游点名） | **已核（v1.1 新增）** | `backtest/threshold_drift_monitor.py#L19`、`#L58`、`#L65-L124`、`#L126-L139` |

> 每条事实须给出 `file:line` 或工件路径 + 读数；无法核实的写「unknown」并登记 U 项。**F-13 为 v1.0 Step 2 复核发现的漏项**（上游 v398 L320 点名要求 P-018 Step 1 复核，F-5 未覆盖）。

### 9.4 逐项证据（v1.1）

**F-1 Pipeline 批量入口与内部状态（已核）**

- 配置：`PipelineV2Config` **L460-L630**（`return` 止于 L630；L633-L635 为分隔注释；`FingerprintMeta` 起于 **L638**；v1.0 误写 L460-L529、v1.1 误写 L460-L635）；`pipeline_mode` 默认 `'unified'` L502；`orthogonalization` 默认 `None` L499；`enable_cusum_drift_monitor` 默认 `False` L520；`cusum_k=0.5` / `cusum_h=5.5` L521-L522。
- 基类：`_BaseFactorPipeline.fit` L667（抽象）、`transform` L670、`fit_transform` L675-L676；状态仅 `is_fitted` + `_intermediate_data` L664-L665。
- 静态管道步骤：imputer(`ffill_ts`) → outlier(`percentile` 1/99) → neutralize → transform(`rank`) →（可选 garch）→ standardize(`z_score`) L743-L767。
- 批量实质：`StaticFactorPipeline.fit` L769-L777 对每步 `step.fit(X)` + `step.transform(X)`，并 `self._intermediate_data[name] = X.copy()` L775 → **5 份全量面板副本常驻**；`MixedFactorPipeline.fit` 同样在 L949/959/967/984 各存一份。
- 顶层：`FactorProcessingPipelineV2.fit` L1193-L1319 先 `fingerprinter.batch_extract(factor_data)` L1229（全样本统计），再逐因子建管道并 fit L1263-L1268；`transform` L1321-L1396 逐因子 `pipe.transform(data)` L1373，并把子管线中间副本提升到顶层 L1381-L1385；`post_transform_hooks` 在 L1390-L1394 执行。
- 路由：`_create_pipeline` L1414-L1464，`unified→static` L1423、`dynamic_ab→dynamic` L1444；`mixed` 分支 L1452-L1462 保留但生产不选。
- 判读：执行骨架已是「逐因子、逐步」串行；**批量化来自每步的整表入参与副本留存**，而不是循环结构。

**F-2 增量 API 与逐日可行性（已核，不存在 `partial_fit`）**

- **Python 代码** Grep `partial_fit|transform_streaming|iter_periods`：**0 命中** → 候选 API 全部为新增，不存在可复用实现。**口径更正**：v1.0 写「全仓 0 命中」越界，含 md 则有 **≥80 行 / 7 文件**（`docs/ANALYSIS_V3.0.0.md`、`spec/v398-.../RESEARCH.md`、本文件等；按匹配行计，v1.1 复核实测 83 行，本文件自指会随修订增长），均为文档提及，不影响「无可复用实现」的结论。
- 去极值：`ProcessingAdapter` 构造期固定方法 L94-L107；`fit` 明确 no-op L229-L242；`transform` 走 `_transform_outlier_cross_sectional` L359-L409；`percentile` 用逐行 `X.quantile(..., axis=1)` L382-L388 → **纯逐日、无跨期状态**。
- rank：`fit` no-op L245-L262；`transform` L327-L328 → `_transform_rank_cross_sectional` L411-L467（逐行 `rank_transform_1d` L451）→ **逐日无状态**。
- z-score：`fit` 置空 L270-L272；`transform` L314-L320 用 `mean(axis=1)/std(axis=1)` → **逐日**。
- 例外：`standardization` 的 `robust/min_max/quantile` 走 per-column 全样本拟合 L273-L281 → 不可流式；三条生产管线均未使用（`static_transformation_method='rank'` L472、`mixed_transformation_method='rank'` L481、Mixed 显式 `z_score` L988）。
- 插补：`ImputerAdapter.fit` 对 `ffill_ts` 直接跳过 L92-L96；`_transform_ffill_ts` L136-L153 为「`X.ffill(axis=0)`（沿时间逐股前填）L143 → 当期截面中位数 L147-L148 → 0 填充 L151」→ 语义逐日，但需携带上一期每股票末值。
- 中性化：`NeutralizerAdapter.fit` 预计算每日 dummies L148-L177、log_mv L180-L191（缓存规模 O(T)，但每条按日）；`transform` 逐日 OLS L270-L347；**OOS 日期已可现算** `_build_dummies_for_date` L199-L240 → 无需全样本 fit 即可逐日中性化。

**F-3 正交化（已核，增量能力存在但未接线）**

- `RollingOrthogonalizer.__init__` L40-L62：`window_size=252`、`min_obs=60`、`reset_interval=500`、`window_` 为 `deque(maxlen=window_size)`。
- `fit_transform` L64-L137 内部按 T 循环 L84：滑出最旧 `G_ -= F_old.T @ F_old` L86-L89；用 `F_panel[t-1]` 加入 L92-L101（防前视）；每 `reset_interval` 重堆叠 L105-L111；`len(window_) >= min_obs` 才 `fit_from_gram` 并 `transform(F_panel[t])` L114-L122；否则原值返回 L131-L134。
- 缺口 1：**无公开 `update(X_t)` / `step()`**，增量状态只存在于一次 `fit_transform` 调用内部。
- 缺口 2：`OrthogonalizerAdapter.fit` L158-L199 恒 `stack_factors_cross_section` 为 `(N·T, K)` L162 并 `self._orthogonalizer.fit(F_stacked)` L199；`window_mode` 仅保存 L46 与上报 L266，**从未分派到 `RollingOrthogonalizer`**；**生产代码无 `RollingOrthogonalizer` 调用**——仅模块导出（`modules/factor_orthogonalizer/__init__.py` L23/L34）、tests（含 `tests/test_p042c_static_gate_tightening.py` L164）与文档引用。
- 判读：正交化是「**算法就绪、接口未就绪**」；若纳入流式，需同时补 `update` 与 adapter 的 rolling 分支，且接受 Gram 归约顺序差异。

**F-4 数据加载（已核）**

- `CachedDataLoader.get_pivoted_factors` L130-L153 纯委托给 `FactorMatrixCache`；入参已含 `start_date/end_date` L134-L135。
- `FactorMatrixCache.get_pivoted` L73-L151：逐因子查缓存 L110-L116，未命中才查库 L119-L123，写缓存 L139-L148；`source_signature` 含日期与 `db_loaded_at_max` L140-L147。
- SQL 层有日期下推：宽表 `trade_date >= / <=` L181-L184；长表 L227-L230，并用 `(trade_date, stock_code, factor_name, loaded_at) IN (... MAX(loaded_at) ...)` 做 PIT 去重 L242-L247。
- **物化点**：`self.conn.execute(sql).fetchdf()` L203（宽表）/ L255（长表）→ 一次性返回 `stock_code × trade_date` 全段宽表，无分块/迭代器。
- `get_loaded_at_max` L78-L116 同时探测 `factor_wide`（无过滤，L93-L95）与 `factor_data`（带 `factor_name` 过滤，L97-L101），取两者 `MAX(loaded_at)` 的较大者；**两条查询均无日期过滤**，且每次缓存未命中调用一次（`factor_cache.py` L126）。
- 判读：**逐段取数在 SQL 层可行，API 层不可行**；逐日取数会同时触发 T 个缓存键与 T 次全表 MAX。

**F-5 CUSUM（已核，半就绪）**

- `CUSUMDriftMonitor.update(x)` L119-L211：NaN 跳过不更新 L136-L148；递推 `S_pos=max(0,S+(x-μ0-kσ))` L159、`S_neg` L162-L163；`min_observations` 门槛 L173-L175；双侧触发 L177-L185；**触发后自动清零** L206-L209。
- **复杂度更正（v1.0 断言被证伪）**：`update` 内 `n_obs = len([s for s in self.score_history if not np.isnan(s)])` L173 每次重建全历史 → 单次 O(T)、累计 **O(T²)**；`score_history` 等四条历史逐期 append 且无上限 L108-L111、L150、L188-L190，`get_history` 返回全量副本 L223-L239。**「`update()` 是 O(1)」不成立**（S2-3）。
- 接线：构造于 `pipelines_v2.py` L1118-L1137（`mean` 基线 0/1、`std` 基线 1/0.5）；入口 `monitor_cusum_drift(factor_data)` **L1670**（v1.0 误引 L1672，该行为形参），禁用返回 `{}` L1696-L1697；函数内先算全期横截面均值/标准差 L1709-L1719、**每次调用先 reset** L1722-L1723、再用前 50% 估 baseline L1725 起（全样本前视），`drift_alerts` 仅记录最后一次 update 结果。
- 判读：`update()` 的**递推语义**可复用，但①每次全历史重算、②入口 reset/baseline 语义，使「逐期被动观察者」与现有读数不可比 → 需另立口径（U-7），**不得判为「无依赖已关闭」**。

**F-6 缓存键（已核，不依赖面板内容）**

- `_make_key` L192-L213：namespace `factor_matrix` L210；identifier `{factor}_{start}_{end}_{stock_hash}` L208；`version="v1"` L212；`stock_hash` 由排序后代码 SHA256 前 8 位 L215-L219。
- `CacheManager` 默认 `CODE_VERSION = "v2.4.0-cache"` L63；payload 记录 `source_signature` L123/L299。
- **读时两道门（v1.1 补充）**：`code_version` 代际校验 L344-L352（失配即删 data+meta）与内容指纹校验 L375-L384（`_compute_dataframe_fingerprint` 失配即删）；`verify`（L440-L487）只校这两项，**不校 `source_signature`**。
- 判读：键只含 **因子名 + 日期区间 + 股票集合**，不含面板内容 → 固定区间流式不换键，**但必须以同一整段载荷读写同一键**；按期写分片会被指纹门判失配并自愈删除。逐日请求还会生成 T 个键，属负优化。

**F-7 内存与耗时（部分闭合）**

- **无** `FactorProcessingPipelineV2.fit/transform` 的专用峰值工件。
- 最近基线（口径均为回测臂/加载臂，不可直接等同管线）：
  - P-047：载荷 6.8753 MB/任务；1475×5688 外推 192.2746 MB/任务；串行峰值 RSS **244.0 MB**、tracemalloc 21.5 MB、0.528 s；4-worker 峰值 RSS（父+子）**1172.6 MB**、tracemalloc 17.0 MB、6.98 s — `spec/p047-runtime-memory-smoke-baseline/CHECKLIST.md#L313-L315`。
  - P-047 环境披露：未设 `NUMBA_DISABLE_JIT/OMP_NUM_THREADS/OPENBLAS_NUM_THREADS` 时 4-worker spawn 失败（WinError 1455），降级串行峰值 894.7 MB — 同文件 `#L317`。
  - P-023：1475×5688、chunk 60 → tracemalloc **171.5 MB**、spawn RSS **618.6 MB** — `spec/p047-runtime-memory-smoke-baseline/RESEARCH.md#L89`。
  - 分钟加载：单月 tracemalloc 峰值 **183.9 MB**（V3.8.0）/ **296.6 MB**（V3.8.1，RSS 增量 478.4 MB）— `docs/audit/CHECKLIST_V3.8.0_EXECUTION_CAPACITY.md#L239`、`docs/audit/CHECKLIST_V3.8.1_MINUTE_PANEL_WIRING.md#L210`。
- 判读：真实规模内存压力可证，但**管线级收益幅度仍为 unknown** → U-12。

**F-8 有界内存先例（已核）**

- `MinuteLoader.load_month` L95-L157：逐文件循环 L107，注释明示「逐日流式聚合，避免整月 concat 导致峰值内存超预算」L105；`acc` 字典按股票累加 L106、L141-L154 → 工作集 = 当日股票数，而非整月行数。
- `available_months` L84-L93 按目录枚举月份，天然分片调度。
- `RollingOrthogonalizer` L86-L111 用 `deque(maxlen=W)` + 增量 Gram，工作集 `O(W×N + K²)`。
- 判读：两类模式（**按月/日分片 + 增量累加**、**滑窗 deque + 增量 Gram**）已在仓内验证，可作为流式状态对象的实现范式。

**F-9 生产调用面（已核，含新发现）**

- `FactorProcessingPipelineV2(` 生产调用：`optimizer.py` L605（CV fold 内 fit(train)/transform(test)）、L675、L900；`backtest/ablation_runner.py` L625-L629（`fit` + `transform` 全量）。其余为 demos/notebooks/tests。
- `CachedDataLoader` **无生产编排调用点**：仅 tests、模块 docstring 与 `scripts/p029_reverse_causality.py` L353 引用 → 数据入管线由 scripts/外部编排完成，P-018 不改变加载契约。
- `DataBridge.create_dataloader` 消费点：`backtest/pipeline_integration.py` L152/L227、`backtest/parallel_runner.py` L64/L251、`backtest/engine.py` L79。
- **新发现（轴向歧义）**：`DataBridge._transpose_factor_data` L77-L94 假定管线输出为 `(n_stocks, n_dates)` 并 `.values.T` L93；`PipelineBacktestRunner.run` 文档同样声明 `index=stocks, columns=dates`（**`backtest/pipeline_integration.py` L132-L133**，v1.0 误挂到 `data_bridge.py`）。但管线契约实为 **dates × stocks**：`FactorProcessingPipelineV2.fit` 用 `infer_sampling_frequency(df.index)` 与 `df.index.min()` 作日期 L1284-L1288；截断不变式测试构造 `pd.DataFrame(arr, index=dates, columns=stocks)`（`tests/integration/test_pipeline_truncation_invariance.py#L127`）；golden 基线脚本同构（`tests/golden/govbase_v1_synth/make_baseline.py#L37-L44`）；`ImputerAdapter` 的 `ffill(axis=0)` L143 与 `median(axis=1)` L147 也只在 dates×stocks 下语义正确。**加载层本身返回 `stock_code × trade_date`**（`factor_cache.py` L92、`cached_data_loader.py` L148、`factor_pivot.py` L211），且 `optimizer.py` L628-L629 再次 `.T` → 转置责任在 **loader→pipeline 边界**。→ 登记 **U-11**（口径层仲裁见 §11.6；代码修正不在 P-018 范围）。

**F-10 等价性基线（已核，工具齐备）**

- `GoldenMaster`：`capture` L196、`load` L259、`compare` L276、`verify` L373；长表落盘 `_to_long` L124；环境指纹 `_env_fingerprint` L98、`_env_match` L107；文件 SHA `_sha256_file` L116。基线样例 `tests/golden/govbase_v1_synth/make_baseline.py`（v1.1 已逐行核对：L20 导入 `GoldenMaster`；L50-L52 `FactorProcessingPipelineV2(PipelineV2Config())` 的 `fit`+`transform`；L56-L64 `master.capture` 携带 `pipeline_version`/`generator`；面板为 36×20 合成、`index=dates, columns=stocks`）。
- 截断不变式：`tests/integration/test_pipeline_truncation_invariance.py` 三层结构 L19-L24；已修复缺陷登记 L36-L60；**「已确认满足不变式（6 项）」L63-L69**（ffill_ts / percentile / rank / 中性化 / z_score / auto）；非生产 `robust/min_max/quantile` 明确未覆盖 L71-L73。
- 不变量注册表：`tests/invariants/registry.py` `Invariant` L16-L22、`_KINDS` 含 `equivalence` L11、`run_all` L53-L68。
- 判读：等价性**无需新建框架**；流式只需新增「流式 vs 批量」对照臂，复用 golden + 截断不变式 + invariants。**限制**：现有不变式判据是 `ATOL = 1e-12` 容差且为「截断面板」口径，**不能作为逐位等价的证据**（见 §10.4 / U-5）；golden 基线规模为 36×20，可复用但不替代真实规模测量。

**F-11 版本与缓存策略（已核）**

- 包版本：`pyproject.toml` L7 `3.17.2`；`__init__.py` L59 `__version__ = "3.17.2"`。
- 缓存：`CODE_VERSION = "v2.4.0-cache"`（`cache_manager.py` L63）；键级 `version="v1"`（`factor_cache.py` L212）→ **三者独立**：换键只需动 key version，不必动包版本或 `CODE_VERSION`。
- 判读：流式若保逐位一致则三处全不动；若需新键，属「另立裁决 + 升 key version」，与 P-042/P-048 的版本 11 pin 不冲突。

**F-12 不可流式组件与外部边界（已核）**

- 外部 1：DuckDB 只读连接 `duckdb.connect(self.db_path, read_only=True)`（`factor_pivot.py` L130）；PIVOT 在引擎内完成，Python 侧只接 `fetchdf()`。
- 外部 2：`Factor_Trading_v3_0.core.data_v3.DataLoaderV3` 懒加载（`data_bridge.py` L63），失败抛 `AdapterImportError` L64-L71 → 仅回测消费端依赖，**不在管线内**。
- 内部模块均已内化：`factor_pipeline.modules.factor_imputer`（`adapters/imputer.py` L73）、`factor_neutralizer`（`adapters/neutralizer.py` L103）、`factor_orthogonalizer`（`adapters/orthogonalizer.py` L85）、`factor_adaptive_winsor`（`adapters/processing.py` L203）。
- 判读：流式改造面**完全在仓内**；两个外部依赖只需保持接口，不需改内部实现。

**F-13 `ThresholdDriftMonitor` 流式性质（v1.1 新增；上游点名但 v1.0 漏核）**

- 上游 [v398 RESEARCH](../v398-p011-dev-backlog-triage/RESEARCH.md#L320) §6.5.5 明确写「`ThresholdDriftMonitor.update()` 既有流式接口（据 ANALYSIS L184 转引，**P-018 Step 1 需独立复核行号**）」；v1.0 的 F-5 只覆盖 `CUSUMDriftMonitor`，属漏项（S2-7）。
- 类与状态：`backtest/threshold_drift_monitor.py` L19 `class ThresholdDriftMonitor`；构造 L36-L57（`halflife=63`、`decay_threshold=0.2`、`min_observations=5`）；状态 `score_history` L58 **无上限**。
- `update(current_score)` L65-L124：append L81；观测不足直接返回 L83-L92；否则调用 `_compute_ewma()` L95；返回 `needs_research` / `decay_ratio` / `ewma_score` L106-L113。
- **复杂度与 CUSUM 同类**：`_compute_ewma` L126-L139 每次对**全历史**重算 EWMA → 单次 O(T)、累计 **O(T²)**；`get_history` 返回全量副本 L141-L143；`reset(best_score, best_params)` L145。
- 判读：两个监测器同属「递推语义可复用，但每次全历史重算 + 历史无界」，**都不是 O(1) 流式组件**；F-5 的复杂度更正同样适用于 F-13。

---

## 10. 事实章节（v1.1）

### 10.1 Pipeline 的批量假设（F-1；v1.1 统一口径 = 5 处）

> v1.0 存在三套不一致枚举（§1.1 四处 / 本节五行 / SESSION 含「hooks 全样本」），此处统一为下列 5 处，其余章节与 SESSION 同步引用本表。

| # | 假设 | 位置 | 是否必须全量 | 说明 |
|---|---|---|---|---|
| ① | 指纹提取 | `pipelines_v2.py#L1229` | 是 | `batch_extract` 需全样本分布特征；输出只用于诊断标签与路由记录，**不参与 transform** |
| ② | 每步中间副本 | `#L775`；Mixed `#L949/#L959/#L967/#L984`；transform `#L1381-L1385` | 否 | 为 `get_intermediate_data()` 保留；**但 `_collect_rho_steps` 依赖它**（缺键静默回落 1.0，见 U-13），去副本须先给兼容方案。**现存即部分回落**：static 实际键为 `imputer/outlier/neutralize/transform/standardize`（`pipelines_v2.py#L744-L767`），而 `_collect_rho_steps` 查 `imputation/outlier/standardization/neutralization`（`ablation_runner.py#L757-L766`）。**副本份数**：static = fit 5 份（`#L775` × 5 步）+ transform 提升再复制 5 份（`#L1381-L1385`）= **10 份**；Mixed = 4 份 |
| ③ | 整表入参 | `#L1267`、`#L1373` | 是（当前） | `fit/transform` 接收整表 DataFrame；逐日驱动需新入口，不改 `fit/transform` 语义。注：5 步中 4 步 fit 为 no-op（F-2），真正的 fit 仅中性化 dummies 与（可选）GARCH |
| ④ | 正交化 hook 全样本 | `adapters/orthogonalizer.py#L158-L164` | 是（当前） | 恒 `(N·T,K)` 堆叠；rolling 未接线（F-3） |
| ⑤ | CUSUM 入口全量回放 | `pipelines_v2.py#L1670-L1767` | 是（当前） | 全期统计 + 每次 reset + 前 50% baseline；`update()` 亦非 O(1)（F-5 / F-13） |

### 10.2 组件增量能力（F-2/F-3/F-5）

| 组件 | 现有形态 | 状态 | 最小改造 |
|---|---|---|---|
| 插补 `ffill_ts` | 全表向量化，`ffill(axis=0)` | 语义逐日，需携带状态 | 每股票 last-valid 向量 + 当期截面中位数 |
| 去极值 `percentile` | 逐行 quantile | **已就绪** | 无需改造，按日切片即可 |
| 变换 `rank` | 逐行 `rank_transform_1d` | **已就绪** | 无需改造 |
| 标准化 `z_score` | 逐行 mean/std | **已就绪** | 无需改造 |
| 中性化 | fit 预计算逐日 dummies；transform 逐日 OLS；OOS 可现算 | **基本就绪** | 去掉 `_industry_dummies_cache` 的 O(T) 常驻，改为按日算或 LRU；**注意 fit 面板与 transform 面板的 `common` 股票集不同 → 两条路径不等价**（RQ-2） |
| 正交化 | 算法有增量 Gram，接口无 `update`；adapter 恒全样本 | 算法就绪/接口未就绪 | 暴露 `update(F_t) -> W_t`；接线 `window_mode='rolling'` |
| CUSUM / Threshold | `update()` 每次全历史重算（单次 O(T)、累计 O(T²)），历史无界，入口全量回放 + 每次 reset | 递推可复用 / 复杂度与入口均未就绪 | 历史改 `deque(maxlen)` 或落盘；EWMA/CUSUM 改增量维护；入口 baseline/reset 口径另立（U-7） |

### 10.3 数据加载与缓存（F-4/F-6）

- SQL 已支持日期下推（`factor_pivot.py#L181-L184`），但 API 一次性 `fetchdf()`（`#L203`）返回全段宽表 → **流式取数需新增迭代器，不动现有 `get_pivoted`**。
- 缓存键含日期区间不含内容（`factor_cache.py#L208`）→ **必须固定区间**；逐日 `start=end` 会生成 T 个键与 T 次 `MAX(loaded_at)` 全表扫描（`factor_pivot.py#L93-L95`）。
- 结论：流式入口只接受「一次请求的固定区间 + 内部分片」，缓存层零改动。

### 10.4 等价性口径（F-10；v1.1 修订）

- **已证上限**：截断不变式在 `ATOL = 1e-12` 容差下 6 项通过，但口径是「截断面板 fit+transform」，**不是逐期驱动**；6 项中仅 imputer 带 NaN（`nan_frac=0.03`）。因此 **L0 逐位未证**（S2-2）。
- **L0 逐位（待证）**：五步理论上可逐位，但须先满足下列前提，缺一不可：
  - `ffill_ts` 携带**原始**末值（先 `ffill` 后中位数/0 填充，`imputer.py#L143-L151`）；
  - 分段连续：CV 式 `fit(train)/transform(test)` 冷启动与整段批量不等价（`optimizer.py#L605-L609`）；
  - 中性化 `common` 股票集来源一致：fit 缓存（`neutralizer.py#L148-L172`）vs OOS 现算（`#L199-L240`）；
  - 各步 `ddof` 对齐：pandas `std` ddof=1（`processing.py#L317`）、`nanstd` ddof=0（`#L396`）、rank 回落 `nanstd(ddof=1)`（`#L445`）；
  - dtype / 列序一致（rank 走 `to_numpy(dtype=float)` `#L433`）。
- **L1 容差**：正交化增量 Gram 与全量堆叠归约顺序不同 → `max_abs ≤ 1e-10`、`max_rel ≤ 1e-8`、NaN 掩码一致。
- **L2 截面**：每期 Spearman = 1（并列规则与 `rank_transform_1d` 一致）。
- **L3 统计**：配对 bootstrap IC 差异 + 预注册界 + TOST（§8.2）。
- **warm-up**：正交化 `min_obs=60` 之前输出原值（`rolling.py#L114-L134`），流式必须复现同一 `is_orthogonalized` 标记。
- **切面定义（替代 v1.0 无来源的「15 处」）**：切面 =「步」×「场景」；步 = imputer / outlier / rank / neutralize / z-score /（可选）正交化；场景 = ①整段批量对照 ②逐期驱动同区间 ③分段冷启动 ④断点续跑。**规模与裁剪口径由 DESIGN 定稿**（U-5），本文件不给总数。
- 工具：`GoldenMaster.compare/verify`（`golden_master.py#L276/L373`）+ 截断不变式（`test_pipeline_truncation_invariance.py#L19-L24`）+ `invariants.run_all`（`registry.py#L53-L68`）。
- **[单源-待二核]**：「五步在满足上述前提后可逐位」目前仅有代码结构推理支撑，**无实测**；进入 DESIGN 前需一次受控 probe 或维持待证。

### 10.5 内存与性能（F-7/F-8）

- 口径：`tracemalloc` 峰值 + 进程 RSS（`psutil` 可选，缺失记 `null`）+ 墙钟；≥3 次取中位数与最大值（沿用 P-047 口径，`spec/p047-.../DESIGN.md#L216`）。
- 样本：先在 1475×5688 的缩放面板（如 `--scale quick`）验证 harness，再上真实面板；每步单独测量，避免副本叠加掩盖单步峰值。
- 先例：分钟加载用「按月分片 + 逐日累加」（`loaders.py#L95-L157`），峰值 296.6 MB；本管线可复用同一模式。
- **缺口**：管线级基线待核（U-12）。

### 10.6 CUSUM / Threshold 协同（F-5 / F-13；v1.1 修订）

- `update()` 的**递推语义**可复用；触发后自动清零（`cusum_drift_monitor.py#L206-L209`）语义不变。
- **不是 O(1)**：CUSUM L173 与 Threshold `_compute_ewma` L126-L139 每次全历史重算（单次 O(T)、累计 O(T²)），历史无界。
- **入口语义冲突**：`monitor_cusum_drift` 每次 reset + 前 50% baseline（全样本前视）+ `drift_alerts` 仅记最后一次 → 改逐期后与既有读数不可比（`ablation_runner.py` L1296 依赖现有诊断语义）。
- 结论：后置，但**不得判为「无依赖已关闭」**；需另立 baseline/reset 口径（U-7），不进入最小子集。

### 10.7 方案对比（证据化）

见 §12.1；核心结论：**B 为最小可行子集（受 U-13 硬前置约束），C 为 B 的前置，A 需先解决正交化与 5 处改造（§10.1），D 为回退位**。

---

## 11. Step 2 证据与复核计划

- **E1（回源）**：每条 F 项给出代码行号或工件读数；禁止仅引用旧文档。
- **E2（重放）**：内存/耗时 probe 至少双跑；若不可执行，披露降级。
- **独立复核**：Step 2 由独立只读子代理执行，输出 PASS / PASS_WITH_FIXES / FAIL；同基座需声明降级。
- **幻觉抑制**：旧文档（ANALYSIS_V3.0.0）中的工作量/就绪度只能作「待复核线索」，不得直接作结论。
- **学术复核**：参考文献 DOI 已用 Crossref 复验；若后续新增文献，必须补验证状态。

### 11.1 复核方式与降级声明（2026-12-15）

- **执行者**：两个独立只读子代理，视角 A = 锚点对抗（逐条打开 `file:line` 核对）、视角 B = 逻辑与口径对抗（论证闭合、反事实、治理合规、跨文档一致性）。均无写权限，未执行仓库脚本与测试。
- **同基座降级**：本机无异构基座，子代理与实施会话同模型家族。依 `docs/SPEC_COMPLIANCE.md` §3 D-001 与 §6.2，本记录**不构成 RULE-5 异构独立审计**，仅为「独立上下文 + 证据复核」。
- **二次核验**：实施会话对 P1 与关键 P2 重新打开原文件确认（下表「二次核验」列标 ✅ 者）。审计只取证不修复（D-002），本轮**未修改任何被复核断言**。

### 11.2 文献验证

- §8.4 文献表与 §14 参考文献列表的作者 / 年份 / DOI **逐条一致**。
- 视角 B 抽验 4 条（`10.1145/237814.237823`、`10.1080/00401706.1962.10490022`、`10.1177/1948550617697177`、`10.1145/2523813`）Crossref 均可解析，作者/卷期/页码与 §14 一致；其余 6 条本轮未抽验（沿用 v0.2 已复验状态）。

### 11.3 技术声明验证（摘要）

| # | 被复核断言 | 复核结论 | 证据 | 严重度 | 二次核验 |
|---|---|---|---|---|---|
| S2-1 | §12.3 的 U-4/U-5/U-6 为 P-018 自有未决项 | **❌ 与上游冲突**：上游 [v398 RESEARCH](../v398-p011-dev-backlog-triage/RESEARCH.md) §6.5.6 L323-L341 定义 U-4 范围 / U-5 等价性判据 / U-6 编号口径，均 `[待定]` 且「交 P-018 Step 1」；`docs/PROGRESS.md` L31 记「含 U-4~U-6」。本文件同号异义，且 U-5 关闭依据「不依赖 T2.4」取决于尚未仲裁的编号口径 | v398 L323-L341 | **P1** | ✅ |
| S2-2 | 「五步可逐位等价 / 截断不变式覆盖为 0 差异」（§1.1、§9.4 F-10、§12.1） | **❌ 越界**：截断测试判据为容差 `ATOL = 1e-12`（L94、L169），且测的是「截断面板 fit+transform」而非逐期驱动；6 项中仅 imputer 用 `nan_frac=0.03`（L236），L220/249/262/270/288 均为 `0.0`（无 NaN 可比） | `tests/integration/test_pipeline_truncation_invariance.py` L94/L169/L220-L288 | P2 | ✅ |
| S2-3 | 「CUSUM `update()` 是 O(1) 递推」（§1.1、§10.2、§10.6） | **❌ FALSIFIED**：每次 `update` 用列表推导重建全历史（L173），单次 O(T)、累计 O(T²) | `backtest/cusum_drift_monitor.py` L173 | P2 | ✅ |
| S2-4 | B 方案「去 `_intermediate_data` 全量副本」只需改副本留存 | **❌ 未披露破坏**：`_collect_rho_steps` 依赖 `pipe.get_intermediate_data()`，缺键时静默回落 `ρ=1.0`（L786、L788）；且其键名 `imputation/outlier/standardization/neutralization` 与 static 实际键 `imputer/neutralize/standardize` 不匹配（unified 臂现存即部分回落）；另有多个测试硬断言中间数据 | `backtest/ablation_runner.py` L724-L790；`pipelines_v2.py` L775 | P2 | ✅ |
| S2-5 | 「缓存键不含内容 → 固定区间流式保键不变」（§1.1、§9.4 F-6、§12.1） | **⚠️ 结论成立但缺前提**：`cache_manager` 读时有 `code_version` 代际门（L344-L352）与内容指纹门（L375-L384），失配即删除 data+meta；分片写入会被指纹门判失配并自愈删除 | `backtest/cache_manager.py` L344-L384 | P2 | ✅ |
| S2-6 | CUSUM 可后置为被动观察者（U-5 关闭依据） | **⚠️ 有冲突**：`monitor_cusum_drift` 每次调用先 `reset`（L1722-L1723）并用前 50% 估 baseline（L1725 起，全样本前视），`drift_alerts` 仅记录最后一次结果；改逐期后 baseline/reset 语义改变，与既有读数不可比 | `pipelines_v2.py` L1670-L1767 | P2 | ✅ |
| S2-7 | 上游设计输入已覆盖 | **❌ 漏项**：v398 §6.5.5 L320 明确要求「`ThresholdDriftMonitor.update()` 既有流式接口……**P-018 Step 1 需独立复核行号**」，本轮 F-5 仅覆盖 `CUSUMDriftMonitor`。实际存在 `ThresholdDriftMonitor`（EWMA，`score_history` L58 无界，`update` L65） | `backtest/threshold_drift_monitor.py` L19-L79；v398 L320 | P2 | ✅ |
| S2-8 | 「4 处批量假设」 | **❌ 三套枚举互不一致**：§1.1 = 指纹/副本/正交化/CUSUM；§10.1 列 5 行（含「全样本 fit」「全量入参」）；SESSION §1.2 含「hooks 全样本」 | RESEARCH §1.1/§10.1；SESSION §1.2 | P2 | — |
| S2-9 | 「15 处等价性切面」 | **❌ 无清单无来源**：两文档全文无该枚举 | RESEARCH §1.1/§12.1 | P2 | — |
| S2-10 | Step 2 门禁 (a)-(d) | **❌ 未满足**：(a) S2-3 为 FALSIFIED 断言但未改写、未入修订记录；(b) U-9 自述「未裁决」，实为 CONFLICT；(c) 「五步可逐位」为单源阻断性断言，未标 `[单源-待二核]`；(d) 上游 `[待定]` 三条未携带（见 S2-1） | `spec/SPEC_PROCESS.md` L296-L301 | P2 | — |
| S2-11 | 「全仓 `partial_fit\|transform_streaming\|iter_periods` 0 命中」 | **❌ 越界**：Python 代码 0 命中属实；含 md 则 80 处 / 7 文件（`docs/ANALYSIS_V3.0.0.md`、`spec/v398-.../RESEARCH.md`、本文件等）。结论「无可复用实现」不受影响 | 视角 A 独立检索 | P2 | — |
| S2-12 | 「无管线级内存峰值工件」 | **✅ 成立**：`out/` 含 `tracemalloc\|peak_rss\|peak_mb` 的 10 个工件均不含 `FactorProcessingPipelineV2`（回测臂/加载臂）；`docs/`、`spec/` 亦无 | 视角 A 独立检索 | — | — |
| S2-13 | F-1~F-12 锚点 | **✅ 51/58 一致**，6 处不一致（见 §11.4 P3 清单），1 处未核（`tests/golden/govbase_v1_synth/make_baseline.py` L20/L56） | 视角 A 逐条核对 | 汇总（不重复计数） | — |

### 11.4 待修正项（分级，均未修）

**P1（阻断）**

- S2-1：恢复上游 v398 的 U-4 范围 / U-5 等价性判据 / U-6 编号口径三条 `[待定]`，本文件 U 项重编号；U-5「已关闭」结论在编号仲裁前**暂停生效**。

**P2（需修，10 条）**

- S2-2 等价性口径降级为「≤1e-12 容差已证、逐位待验证」，并入 U-1。
- S2-3 改写 `update()` 复杂度声明（O(T)/次、O(T²) 累计），记入修订记录（门禁 (a)）。
- S2-4 B 方案补「`ρ_step` 诊断与中间数据测试的兼容方案」，否则 B 不可实施。
- S2-5 F-6 补 `code_version` 代际门与内容指纹门前提。
- S2-6 U-5 关闭依据改为「接口可复用但语义不等价，需另立口径」，不得直接判关闭。
- S2-7 新增 **F-13**：`ThresholdDriftMonitor.update()` 行号与流式性质（EWMA / `score_history` 无界）。
- S2-8 统一「批量假设」枚举为一套并逐条给 `file:line`。
- S2-9 补「等价性切面」清单或删除该数字。
- S2-10 逐条补门禁 (a)(b)(c)(d)。
- S2-11 「全仓 0 命中」改为「全仓 Python 代码 0 命中」。

**P3（披露，13 条）**

- 锚点精度：`PipelineV2Config` 字段延续到 L534 之后；CUSUM 入口 `def` 在 L1670（L1672 为形参）；`RollingOrthogonalizer` 除 tests 外另有模块导出（`modules/factor_orthogonalizer/__init__.py` L23/L34）；`CachedDataLoader` 另有 `scripts/p029_reverse_causality.py` L353 引用；`PipelineBacktestRunner.run` 的轴向声明在 `pipeline_integration.py` L132-L133（非 `data_bridge.py`）；F-4 未写明 `get_loaded_at_max` 同时查 `factor_wide` 与 `factor_data`。
- U-9 证据面补齐：加载层返回 `stock_code × trade_date`（`factor_cache.py` L92、`cached_data_loader.py` L148、`factor_pivot.py` L211），`optimizer.py` L628-L629 再次 `.T`，故转置责任在 loader→pipeline 边界。
- U-5/U-6 四元块仅「结论 + 证据等级」，缺判据与触发条件；U-10 证据等级用词 `unknown` 超 E1~E5 /「待核」词表。
- SESSION L107 交叉引用「RESEARCH §6」应为 §12.3。
- 规模口径不一：§3.1/§10.5 用 `1464×6231`，F-7 基线为 `1475×5688`（且 P-047 quick 实为缩放面板，1475×5688 属外推）。
- SESSION §1.2 的 0-5 就绪度无标尺；「hooks 全样本」在 §9.4 无对应证据。
- `make_baseline.py` L20/L56 未逐行核对。

### 11.5 结论与门禁

| 视角 | 结论 | 分布 |
|---|---|---|
| A 锚点对抗 | PASS_WITH_FIXES | 0×P1 / 1×P2 / 5×P3 |
| B 逻辑口径对抗 | **FAIL** | 1×P1 / 8×P2 / 9×P3 |
| **综合（去重）** | **FAIL** | **1×P1 / 10×P2 / 13×P3 + 1 未核** |

> 计数口径（RULE-2 统计溯源）：综合行以 §11.3 归并表与 §11.4 清单为准，而非两视角原始计数相加。差异来源：① 视角 A 的 1×P2（S2-11）与视角 B 的 8×P2 中 S2-2 合并了 A-1 与 B-4 两条同源发现；② 实施会话二次核验新增 **S2-7**（漏核 `ThresholdDriftMonitor`），不计入任一子代理计数；③ S2-3 与 S2-6 为 B-7 的两个侧面（复杂度声明 / 后置语义），分别立项。

- **D-5 未达成**（要求 PASS 或 PASS_WITH_FIXES 且 P1/P2 清零）→ **禁止进入 Step 3**。
- U-5 / U-6 的「已关闭」状态暂停生效；本轮净收敛仍成立（关闭项改为「待仲裁」，新开 U-9/U-10 带触发条件）。
- 下一步：按 §11.4 修订 → RESEARCH **v1.1**（含 F-13 与门禁 (a)-(d) 记录）→ 复跑 Step 2 独立复核。

### 11.6 门禁记录与 v1.1 修订处置（2026-12-15）

> §11.1~§11.5 为 v1.0 复核原文、§11.6 为 v1.1 处置记录；其中出现的 **U-5 / U-6 / U-9 / U-10 等为 v1.0 旧编号**（映射见 §12.3），除非显式标注为 v1.1 新编号。

**门禁 (a)-(d)（`spec/SPEC_PROCESS.md` L296-L301）**

| 门禁 | v1.0 状态 | v1.1 处置 |
|---|---|---|
| (a) FALSIFIED 断言已改写并记入修订记录 | 未满足（S2-3） | ✅ 改写：§1.1 RQ-6、§9.3 F-5、§9.4 F-5、§10.2、§10.6 统一改为「非 O(1)：单次 O(T)、累计 O(T²)」；修订记录见 §15 v1.1 行 |
| (b) CONFLICT / STEP_GAP_OPEN 已仲裁 | 未满足（S2-1；轴向自述「未裁决」） | ✅ 仲裁：① U 编号冲突 → 恢复上游 v398 U-4/U-5/U-6 并整体重编号（映射表 §12.3）；② 轴向歧义 → 口径层裁决为「管线契约 dates×stocks，转置责任在 loader→pipeline 边界」，代码修正另立批次（U-11）；③ S2-6（CUSUM 语义冲突）**登记为 OPEN（U-7），非仲裁关闭** |
| (c) 阻断性断言双源或标 `[单源-待二核]` | 未满足（S2-2） | ✅ 「五步可逐位」降级为待证并标 `[单源-待二核]`（§10.4 末行）；已证上限改为 `ATOL=1e-12` 容差 |
| (d) 假设区条目已转 A/B 或以 `[待定]` 携带 | 未满足（S2-1） | ✅ 上游三条 `[待定]` 已携带进 §12.3（U-4/U-5/U-6）；**语义保留，证据指针按本轮口径本地化、U-5 触发条件顺延至 DESIGN（均已在 §12.3 内逐条披露）**——v1.1 曾写「原样携带」，该措辞已更正 |

**S2-1~S2-13 处置对照**

| # | 严重度 | 处置 | 落点 |
|---|---|---|---|
| S2-1 | P1 | 已修：恢复上游三条 + 全表重编号 + 映射表；**v1.0 的 U-5 / U-6（= v1.1 的 U-7 / U-8）**「已关闭」撤销 | §12.3 |
| S2-2 | P2 | 已修：等价性口径降级 + 前提清单 + `[单源-待二核]` | §1.1 RQ-2、§10.4、§12.1 |
| S2-3 | P2 | 已修：复杂度改写 | §1.1 RQ-6、§9.3/§9.4 F-5、§10.2、§10.6 |
| S2-4 | P2 | 已修：B 方案加 `ρ_step` 硬前置 + 新开 U-13 | §10.1 ②、§12.1、§12.3 U-13 |
| S2-5 | P2 | 已修：补两道读时门 | §1.1 RQ-5、§9.3/§9.4 F-6 |
| S2-6 | P2 | 已修：U-7 重开并写明语义冲突 | §10.6、§12.3 U-7 |
| S2-7 | P2 | 已修：新增 F-13 | §9.3、§9.4 F-13 |
| S2-8 | P2 | 已修：统一为 5 处枚举 | §1.1 RQ-1、§10.1、SESSION §1.2 |
| S2-9 | P2 | 已修：删除「15 处」，改为切面定义（步 × 场景） | §10.4、§12.1 |
| S2-10 | P2 | 已修：门禁 (a)-(d) 逐条记录 | 本节 |
| S2-11 | P2 | 已修：改为「Python 代码 0 命中」并披露 md 命中 | §9.3 F-2、§9.4 F-2 |
| S2-12 | — | 成立，无需修 | §9.4 F-7 |
| S2-13 | P3 | 已修：6 处锚点不一致全部订正 + `make_baseline.py` 补核 | §9.3 / §9.4 |

**P3 处置（13 条）**：锚点精度 6 条已订正（`PipelineV2Config` L460-L635〔v1.2 进一步订正为 L460-L630〕、CUSUM 入口 L1670、`RollingOrthogonalizer` 引用范围、`scripts/p029_reverse_causality.py` L353、`pipeline_integration.py` L132-L133、`get_loaded_at_max` 双表）；U-11 证据面扩至 loader 边界；U-7/U-8 补齐判据与触发条件；U-12 证据等级由 `unknown` 改为「待核」；SESSION 交叉引用 §6 → §12.3；规模口径统一为 `1475×5688`；SESSION §1.2 补就绪度标尺。

**净收敛**：本轮**新开 U-13**（带触发条件），关闭「上游 `[待定]` 未携带」缺口；U-7/U-8 由「已关闭」撤销为开放。

### 11.7 第二轮 Step 2 复核记录（v1.1 → v1.2，2026-12-15）

- **执行方式**：另派两个**新的**独立只读子代理（视角 A 修订核验 + 锚点复核 / 视角 B 逻辑门禁与一致性），实施会话对关键读数二次核验。**同基座降级**（本机无异构基座）。
- **结论**：

| 视角 | 结论 | 分布 |
|---|---|---|
| A 修订核验（31 条） | PASS_WITH_FIXES | 0×P1 / 3×P2 / 6×P3 |
| B 逻辑门禁（14 条） | PASS_WITH_FIXES | 0×P1 / 3×P2 / 11×P3 |
| **综合（去重）** | **PASS_WITH_FIXES** | **0×P1 / 4×P2 / 13×P3** |

- **v1.0 的 P1 已实质落地**：U-4/U-5/U-6 号位恢复为上游三条 `[待定]`，映射表完整、无错位。
- **本轮 P2（4 条，v1.2 已修，待复验）**：
  1. U-5 触发条件被静默改写（上游「P-018 Step 1 定接口时」→ v1.1「DESIGN 定接口时」）→ 已恢复上游原文并标注顺延；证据指针同步恢复上游锚点；§11.6 (d)「原样携带」措辞已更正。
  2. SESSION 旧编号残留（§0 第 2 步、§5 验收③「U-10」应为 U-12）→ 已同步。
  3. §11.6 内部新旧编号混用（S2-1 行）→ 已标注「v1.0 的 U-5/U-6 = v1.1 的 U-7/U-8」，免责声明范围扩至 §11.6。
  4. §10.7「4 处改造」残留 → 已改为 5 处并补 B 的 U-13 约束。
- **本轮 P3（13 条）**：锚点精度（`PipelineV2Config` 类体止于 L630、`FingerprintMeta` 起于 L638）、md 命中数口径（≥80 行 / 7 文件，自指会漂移）、`_collect_rho_steps` 另两处静默 1.0（L779 / L784）、§12.3 重复标题、§11.4 悬空引用「C-5」、§6.2/§6.4 CUSUM 语义残留、副本份数口径（static = fit 5 + transform 提升 5 = 10；Mixed 4）、SESSION §4 缺四元块两列、版本标签残留、键名不匹配未写入活文本、门禁 (b) 未声明 S2-6 状态词、SESSION §1.1 旧文档线索未标注、RQ-4 置信度用词孤例 —— **均已在 v1.2 处置**。
- **算术复核**：1475×5688 口径下 67.1 MB / 402.7 MB / 16.4 MB / 0.27 MB / ≈4% 全部复算无误。
- **未核项**：F-7 引用的 P-047 / 分钟 CHECKLIST 读数本轮未逐行复核（文件存在）；v1.0 既有锚点中 `factor_pivot` / `golden_master` / `registry` / `loaders` 等未再抽验。
- **状态**：P2/P3 修订的落地情况已由 **§11.8 定向复验**核验（0×P1 / 0×P2 / 2×P3 残留已修），**Step 3 阻断已解除**。

### 11.8 定向复验记录（v1.2 → v1.3，2026-12-15）

**范围**：仅核验 §11.7 列出的 **4×P2 + 13×P3** 是否真正落地，并补核 §11.7 标记「未核」的 **F-7** 读数；不扩大审查面、不重新评估方案。

**方式与降级声明**：实施会话逐项回源（Read/Grep + 代码行号核对）；另派独立只读子代理两次，但两次均只返回锚点清单、未产出逐项判定表 → **逐项判定由实施会话完成**，子代理仅提供锚点旁证（`pipelines_v2.py` L630/L638、`ablation_runner.py` L779/L784/L786/L788、SESSION §2 副本口径残留）。依 `docs/SPEC_COMPLIANCE.md` §3 D-001 / §6.2，本记录**不构成异构独立审计**。

**F-7 补核（原「未核」项，5 项读数全部一致）**

| 引用 | 实测读数 | 结论 |
|---|---|---|
| `spec/p047-runtime-memory-smoke-baseline/CHECKLIST.md#L312-L315` | quick `300×1000×4` / seed 42 / `loader="injected"`；载荷 6.8753 MB/任务、4 任务 27.5012 MB、外推 192.2746 MB/任务；串行峰值 RSS 244.0 MB / tracemalloc 21.5 MB / 0.528 s；4-worker 峰值 RSS 1172.6 MB / tracemalloc 17.0 MB / 6.98 s / `mode="spawn"` | 一致 |
| 同文件 `#L317` | 未设线程环境变量时 4-worker spawn 失败（WinError 1455），降级串行峰值 894.7 MB | 一致 |
| `spec/p047-.../RESEARCH.md#L89` | P-023 工件 1475×5688 / chunk 60：tracemalloc 171.5 MB、spawn RSS 618.6 MB、结束 RSS 287.2 MB、plan 5.98 s / build 10.82 s（仅单进程） | 一致 |
| `spec/p047-.../DESIGN.md#L216` | 口径 = 父进程 `psutil` RSS 0.1 s 采样 + `children(recursive=False)` 求和；无 psutil → `null` + `pass=None` | 一致 |
| `docs/audit/CHECKLIST_V3.8.0_EXECUTION_CAPACITY.md#L239`、`...V3.8.1_MINUTE_PANEL_WIRING.md#L210` | 单月 tracemalloc 183.9 MB / 296.6 MB（RSS 增量 478.4 MB） | 一致 |

**P2 复验（4/4 PASS）**

| # | 项 | 判定 | 证据 |
|---|---|---|---|
| P2-1 | U-5 触发条件 | PASS | §12.3 U-5 同时含上游原文「P-018 Step 1 定接口时」与顺延披露；证据等级恢复上游锚点（ANALYSIS L158 / S22 L424-L536）；§11.6 (d) 已改为「语义保留 + 本地化披露」 |
| P2-2 | SESSION 旧编号 | PASS | SESSION §0 第 2 步标注旧编号映射；§5 验收③ 指向 **U-12** |
| P2-3 | §11.6 编号混用 | PASS | S2-1 行标注「v1.0 的 U-5/U-6 = v1.1 的 U-7/U-8」；§11.6 开头免责声明覆盖本节 |
| P2-4 | §10.7 处数 | PASS | 已为「5 处改造」并写明 B 受 U-13 约束 |

**P3 复验（11/13 PASS；2 项 PARTIAL 已就地修复）**

- **PASS（11）**：`PipelineV2Config` L460-L630 / `FingerprintMeta` L638（与代码一致：`class` L460、类体末 `return` L630、`class FingerprintMeta` L638）；md 命中口径「≥80 行 / 7 文件」（本轮实测 **83 行 / 7 文件**）；`_collect_rho_steps` 四点 L779/L784/L786/L788（与代码一致）；§12.3 单一标题；§11.4 无「C-5」悬空引用；§6.2/§6.4「非 O(1)」；§12.3 U-13 键名不匹配；§11.6 门禁 (b) 记 S2-6「登记为 OPEN（U-7）」；SESSION §4 四元块说明；SESSION §1.1 旧线索标注；RQ-4 置信度「中」。
- **PARTIAL-1（副本口径）**：RESEARCH §1.1/§10.1/§12.1 已统一为 static **10 份** / Mixed **4 份**，但 SESSION §2 的 B 行仍写「5~11 份」→ **已改为 10 份（Mixed 4 份）**。
- **PARTIAL-2（版本标签）**：front-matter 已为最新版、章节来源标注可保留，但 §13 表头「状态（v1.1）」与 D-5/D-6 行仍停留在 v1.1 口径 → **已刷新为 v1.3 复验结论**。

**结论**：**PASS_WITH_FIXES（0×P1 / 0×P2 / 2×P3 已修）** → **D-5 达成**（P1/P2 清零），**Step 3 阻断解除**。

**遗留（不阻断）**：v1.0 既有锚点中 `factor_pivot` L181-L184/L203/L227-L255、`factor_cache` L110-L148/L126、`golden_master` L98-L373、`registry` L11-L68、`loaders` L95-L157、`processing` L94-L107/L229-L281/L314-L467、`optimizer` L675/L900、`rolling` L40-L62 与 `data_bridge`/`parallel_runner`/`engine` 消费点尚未逐条抽验 —— 列入 **Step 3 DESIGN 起草前的抽验清单**，不新开 U 编号。

---

## 12. 对设计的输入（Step 1 后填充）

### 12.1 候选方案（v1.1 证据化）

| 方案 | 改动面（证据） | 预期收益 | 主要风险 | 评分 |
|---|---|---|---|---|
| **A 全链路流式** | 5 处批量假设全改（§10.1）+ 新增 `iter_periods`/`update`/状态对象（Python 代码 0 命中）+ 接线 rolling 正交化（F-3）+ 监测器改增量维护（F-5/F-13） | 最大（工作集降至 `O(N)`/`O(W×N)`） | 正交化 Gram 归约顺序不可逐位；等价性切面 = 步 × 场景（规模待 DESIGN）；状态/warm-up 契约复杂 | **暂不推荐**（二期） |
| **B 局部流式** | 逐期驱动 + 去 `_intermediate_data` 全量副本（`#L775` / `#L1381-L1385`）+ `ffill_ts` 状态化（`imputer.py#L136-L153`）；正交化 / CUSUM 保持批量 | 副本从 **10 份**（static：fit 5 + transform 提升 5）降到 1 份；五步逐日无状态 | **`ρ_step` 诊断兼容为硬前置**（U-13）；DataFrame 逐日循环开销；入参仍需一次全区间取数；逐位等价待证 | **推荐（最小可行子集，受 U-13 约束）** |
| **C 仅测量** | 新增管线级 `tracemalloc`/RSS probe + `GoldenMaster` 对照；零生产代码 | 补齐 U-12，给 B/A 提供收益分母；可同时验证 §10.4 的逐位待证项 | 不解决内存 | **推荐（B 的前置）** |
| **D 不实施** | 无 | 零成本、零风险 | 放弃路线图；内存压力仍由 worker 数控制 | **回退位** |

**依赖图**：C（测得基线 + 验证逐位待证项）→ B（局部流式，须先过 U-13）→ A（全链路，含正交化）→（失败则回 D）。

### 12.2 关键约束

- 默认批量路径 SHA `82728CE1…` 逐位不变；
- 零新增运行时依赖；不新增 τ 消费者；
- 不改生产默认开关与缓存键（除非等价性无法保证且另立裁决）；
- 不修改外部包。

### 12.3 未决项（四元块；v1.1 重编号）

> **编号映射（v1.0 → v1.1）**：U-1 等价性口径 → 并入 **U-5**；U-2 内存收益阈值 → **U-1**；U-3 最小可行子集 → **U-2**；U-4 有状态组件语义 → **U-3**；**U-4 / U-5 / U-6 = 上游 v398 §6.5.6 原样恢复**；U-5 CUSUM → **U-7**；U-6 缓存键 → **U-8**；U-7 版本策略 → **U-9**；U-8 默认路径守护 → **U-10**；U-9 轴向 → **U-11**；U-10 内存实测 → **U-12**；**U-13 为本轮新开**。§11.1~§11.5 内的 U 编号为 v1.0 旧编号。

- **U-1 内存收益阈值**（v1.0 U-2）
  - **判据**：实测峰值下降幅度与改动面比值达到预注册阈值
  - **触发条件**：管线级 probe 完成（U-12）
  - **当前倾向**：无显著收益则选 C/D；阈值在 DESIGN 预注册
  - **证据等级**：E2（仅回测臂/加载臂基线）
- **U-2 最小可行子集**（v1.0 U-3）
  - **判据**：依赖图 + 收益排序选出子集，且硬前置（U-13）有可行方案
  - **触发条件**：U-13 关闭，或 DESIGN 给出替代诊断口径
  - **当前倾向**：B + C 前置；A 后置
  - **证据等级**：E1
- **U-3 有状态组件语义**（v1.0 U-4）
  - **判据**：warm-up / 重置 / 跨段一致性有显式契约与测试
  - **触发条件**：DESIGN 起草状态对象时
  - **当前倾向**：状态对象只包 **ffill 末值** 与 **rolling Gram**；其余五步无状态
  - **证据等级**：E1（`imputer.py#L136-L153`、`rolling.py#L114-L134`）
- **U-4 范围**（上游 v398 §6.5.6 恢复）—— **`[待定]`**
  - **判据**：是否存在单月 / 全量内存超预算的实际场景
  - **触发条件**：由 U-12 的管线级实测回答（上游原触发条件「P-018 立项」已满足）
  - **当前倾向**：未定；上游记录「仅正交化层」为最小可行版，本轮证据指向 B（逐期驱动 + 去副本）更贴近收益来源
  - **证据等级**：E1（上游：ANALYSIS L356 / v398 §6.5.1 + O6/O8/A8；本轮：§10.1）
- **U-5 等价性判据**（上游 v398 §6.5.6 恢复，吸收 v1.0 U-1）—— **`[待定]`**
  - **判据**：按变换层是否改变浮点归约顺序分层（`panel_hash` 逐位 vs `1e-10` 容差）——上游原文
  - **触发条件**：**P-018 Step 1 定接口时**（上游原文）；本轮 Step 1 已完成但未定接口，判定**顺延至 DESIGN 定稿时执行**（本地化披露，非静默改写）
  - **当前倾向**：分层（上游 §6.5.3）；本轮细化——五步在满足 §10.4 前提后仍**待证**逐位；正交化用容差 `1e-10/1e-8`；统计层仅辅助
  - **证据等级**：E1（上游：ANALYSIS L158 / S22 L424-L536；本轮：截断不变式 `ATOL=1e-12` 已证、逐位无实测）
- **U-6 编号口径**（上游 v398 §6.5.6 恢复）—— **`[待定]`**
  - **判据**：DESIGN 只允许一套 T2 编号，另一套标 `superseded`
  - **触发条件**：P-018 DESIGN 撰写
  - **当前倾向**：以 v398 §2.2 五阶段为准，把 §9.1.4 的「适配器修正」并入 T2.3/T2.4
  - **证据等级**：E1（上游：ANALYSIS L130-L151 vs L781-L786）
- **U-7 CUSUM / Threshold 协同范围**（v1.0 U-5；**「已关闭」已撤销**）
  - **判据**：确认是否依赖 T2 编号中的监测器任务，以及逐期口径是否与既有诊断读数可比
  - **触发条件**：DESIGN 决定是否纳入监测器；或任何改动 `monitor_cusum_drift` 的批次
  - **当前倾向**：后置；但须另立 baseline/reset 口径（现状：每次 reset + 前 50% 前视 baseline + 仅记最后一次）
  - **证据等级**：E1
- **U-8 缓存键策略**（v1.0 U-6；**「已关闭」已撤销**）
  - **判据**：流式产物以同一整段载荷读写同一键，且不触发 `code_version` 代际门 / 内容指纹门失配
  - **触发条件**：等价性测试完成；或任何改动缓存写入粒度的批次
  - **当前倾向**：固定区间 + 内部迭代保键不变；禁止逐日取数与分片写入
  - **证据等级**：E1
- **U-9 版本策略**（v1.0 U-7）
  - **判据**：T2 实施是否 minor
  - **触发条件**：Step 3-4 裁决
  - **当前倾向**：实施则 minor；T3 不升版本；换键只动 key version（`factor_cache.py#L212`），不动 `CODE_VERSION`（`cache_manager.py#L63`）
  - **证据等级**：E1
- **U-10 默认路径守护**（v1.0 U-8）
  - **判据**：SHA + golden + 全量回归三重守护
  - **触发条件**：进入 Stage B
  - **当前倾向**：沿用 P-042 / P-048 守护模式；`GoldenMaster.verify` 已具备
  - **证据等级**：E1
- **U-11 数据轴向与转置责任**（v1.0 U-9；口径层已仲裁）
  - **判据**：管线轴向与 loader→pipeline 转置点有测试锁定，且 `data_bridge` / `pipeline_integration` / `optimizer` 的轴向假设与之一致
  - **触发条件**：任何修改 `data_bridge.py` / `pipeline_integration.py` / `optimizer.py` 轴向的批次
  - **当前倾向**：管线契约 = **dates × stocks**；加载层返回 stocks×dates，转置责任在 loader→pipeline 边界；`DataBridge` 的 stocks×dates 假设与 `optimizer` 二次 `.T` 属独立缺陷，**另立批次修正，不在 P-018**
  - **证据等级**：E1
- **U-12 管线级内存实测缺失**（v1.0 U-10）
  - **判据**：在 1475×5688 或缩放面板上给出 `fit`/`transform` 的 `tracemalloc` 峰值 + RSS（≥3 次）
  - **触发条件**：Stage B 首个任务；或 U-1 需要定量输入时
  - **当前倾向**：先做 C（仅测量），再决定 B/A
  - **证据等级**：待核
- **U-13 `ρ_step` 诊断兼容方案**（v1.1 新开）
  - **判据**：去掉 `_intermediate_data` 常驻副本后，`_collect_rho_steps` 仍给出非退化 ρ 读数（或有显式替代口径 + 测试）；须覆盖全部静默 1.0 回落点（`ablation_runner.py` L779 / L784 / L786 / L788）
  - **触发条件**：B 方案进入 DESIGN 之前；或任何改动 `_intermediate_data` / `get_intermediate_data()` 的批次
  - **当前倾向**：按需落盘 / 检查点开关，或为 ρ 提供独立探针；**不接受「静默回落 1.0」**。注：unified 臂**现存即部分回落**——static 实际键 `imputer/outlier/neutralize/transform/standardize`（`pipelines_v2.py#L744-L767`）与查询键 `imputation/outlier/standardization/neutralization` 不匹配
  - **证据等级**：E1（`ablation_runner.py#L724-L790`）

---

## 13. Step 1 交付物与出口

| # | 交付物 | 通过条件 | 状态（v1.3） |
|---|---|---|---|
| D-1 | RESEARCH（当前 **v1.3 verified**） | F-1~F-13 全部闭合或显式 unknown | ✅ F-1~F-12 中 11 闭合 + F-7 部分（U-12）；**F-13 新增已核** |
| D-2 | RQ-1~RQ-6 答案 | 每题有证据或 unknown，无悬空 | ✅ §1.1（v1.1 已按复核修订） |
| D-3 | A-D 方案对比表 | 改动面 / 收益 / 风险 / 依赖齐全 | ✅ §12.1（B 受 U-13 约束） |
| D-4 | 内存测量方案 | 口径、样本、双跑、降级声明 | ◐ 方案已写（§10.5），未实测 |
| D-5 | Step 2 复核 | PASS 或 PASS_WITH_FIXES 且 P1/P2 清零 | ✅ v1.0 复核 **FAIL**（1×P1 / 10×P2 / 13×P3）→ v1.1 修订 → 第二轮 **PASS_WITH_FIXES**（0×P1 / 4×P2 / 13×P3）→ v1.2 修订 → 定向复验 **PASS_WITH_FIXES**（0×P1 / 0×P2 / 2×P3 已修），见 §11.8；**P1/P2 清零，Step 3 阻断解除** |
| D-6 | 档位建议 | Stage B 为 T2 或关闭 P-018 | ◐ **B + C**（B 受 U-13 硬前置约束；C 为 B 的前置）；Stage B 档位与实施顺序待 Step 3-4 DESIGN 裁决 |

**出口**：D-1~D-6 完成 → 进入 Step 3-4 DESIGN 裁决；未完成不得写实施代码。

---

## 14. 参考文献

1. Alon, N., Matias, Y., & Szegedy, M. (1996). The space complexity of approximating the frequency moments. *STOC '96*, 20-29. DOI: 10.1145/237814.237823. （期刊版：*JCSS* 58(1), 137-147, 1999. DOI: 10.1006/jcss.1997.1545）
2. Babcock, B., Babu, S., Datar, M., Motwani, R., & Widom, J. (2002). Models and issues in data stream systems. *PODS '02*, 1-16. DOI: 10.1145/543613.543615.
3. Welford, B. P. (1962). Note on a method for calculating corrected sums of squares and products. *Technometrics*, 4(3), 419-420. DOI: 10.1080/00401706.1962.10490022.
4. Chan, T. F., Golub, G. H., & LeVeque, R. J. (1983). Algorithms for computing the sample variance: Analysis and recommendations. *The American Statistician*, 37(3), 242-247. DOI: 10.1080/00031305.1983.10483115.
5. Greenwald, M., & Khanna, S. (2001). Space-efficient online computation of quantile summaries. *PODS '01*. DOI: 10.1145/376284.375670.
6. Brand, M. (2002). Incremental singular value decomposition of uncertain data with missing values. *ECCV 2002*, LNCS 2350, 707-720. DOI: 10.1007/3-540-47969-4_47.
7. Page, E. S. (1954). Continuous inspection schemes. *Biometrika*, 41(1/2), 100-115. DOI: 10.1093/biomet/41.1-2.100.
8. Bifet, A., & Gavaldà, R. (2007). Learning from time-changing data with adaptive windowing. *SIAM SDM 2007*, 443-448. DOI: 10.1137/1.9781611972771.42.
9. Gama, J., Žliobaitė, I., Bifet, A., Pechenizkiy, M., & Bouchachia, A. (2014). A survey on concept drift adaptation. *ACM Computing Surveys*, 46(4), 1-37. DOI: 10.1145/2523813.
10. Lakens, D. (2017). Equivalence tests: A practical primer for t tests, correlations, and meta-analyses. *Social Psychological and Personality Science*, 8(4), 355-362. DOI: 10.1177/1948550617697177.

---

## 15. 变更记录

| 版本 | 日期 | 变更 |
|---|---|---|
| 0.1 | 2026-12-14 | Step 1 调研大纲：RQ-1~RQ-6 / 通道 / F-1~F-12 / 章节 / Step 2 计划 / A-D 方案 / U-1~U-8 / 交付物 D-1~D-6；无已核结论 |
| 0.2 | 2026-12-14 | 补充：什么是流式处理（定义/三形态/误区）、为什么需要、何时需要（决策树/判定表/边界）、收益与代价（含示意内存估算）、架构图（批量 vs 流式/分层就绪度/状态生命周期）、回退阶梯与阈值、三类判据与等价性检验矩阵、10 篇 Crossref 复验文献、理论边界；F-1~F-12 仍全部待核 |
| 1.0 | 2026-12-14 | Step 1 事实核对完成：F-1~F-12 逐项回源（11 闭合、F-7 部分），新增 §9.4 逐项证据（`file:line`）；§1.1 给出 RQ-1~RQ-6 答案；§10 由计划章节改为事实章节；§12.1 A-D 按证据评分（B+C 推荐、A 暂缓）；U-5/U-6 关闭，新开 U-9（数据轴向歧义）/U-10（管线级内存缺失）；D-1~D-3 完成，D-4 部分，D-5 未执行 |
| 1.0（Step 2 记录） | 2026-12-15 | Step 2 独立只读复核完成，新增 §11.1~§11.5：两个独立子代理（锚点对抗 / 逻辑口径对抗，同基座降级）+ 实施会话二次核验；**综合 FAIL（1×P1 / 10×P2 / 13×P3）**。P1 = U 编号与上游 v398 §6.5.6 冲突；P2 含「五步可逐位」越界（截断测试为 `ATOL=1e-12`）、`update()` O(1) 被证伪、B 方案去副本破坏 `ρ_step` 诊断、缓存指纹门前提缺失、CUSUM 后置语义冲突、漏核上游点名的 `ThresholdDriftMonitor`（新增 F-13）、门禁 (a)-(d) 未满足。审计只取证不修复，修订清单见 §11.4 → 待升 v1.1 |
| 1.1 | 2026-12-15 | 按 §11.4 修订（S2-1~S2-13 + 13 条 P3），处置对照与门禁 (a)-(d) 记录见 §11.6：① **P1** 恢复上游 v398 U-4/U-5/U-6 并整体重编号（映射表 §12.3），U-5/U-6「已关闭」撤销；② 等价性口径降级为「`ATOL=1e-12` 容差已证、逐位待证」+ 五项前提 + `[单源-待二核]`；③ 改写 CUSUM/Threshold 复杂度（非 O(1)，单次 O(T)、累计 O(T²)）；④ **新增 F-13** `ThresholdDriftMonitor`；⑤ B 方案加 `ρ_step` 硬前置并新开 **U-13**；⑥ F-6 补 `code_version` 代际门与内容指纹门；⑦ 「4 处批量假设」统一为 5 处；⑧ 删除无来源的「15 处等价性切面」，改为「步 × 场景」定义；⑨ 「全仓 0 命中」改为「Python 代码 0 命中」；⑩ 规模口径统一为 `1475×5688`（§3.1/§5.2 重算）；⑪ 6 处锚点精度订正 + `make_baseline.py` 补核。**待复跑 Step 2** |
| 1.2 | 2026-12-15 | 第二轮 Step 2 复核（两个新独立只读子代理，同基座降级）结论 **PASS_WITH_FIXES（0×P1 / 4×P2 / 13×P3）**，记录见 §11.7；本版修订：① **P2** U-5 触发条件恢复上游原文并标注顺延、证据指针恢复上游锚点、§11.6(d)「原样携带」措辞更正；② **P2** §11.6 S2-1 行新旧编号混用已标注、免责声明扩至 §11.6；③ **P2** §10.7「4 处改造」→ 5 处并补 U-13 约束；④ **P3** 锚点订正（`PipelineV2Config` L460-L630 / `FingerprintMeta` L638）、md 命中口径（≥80 行 / 7 文件）、`_collect_rho_steps` 另两处回落点（L779 / L784）、§12.3 重复标题删除、§11.4 悬空引用「C-5」修正、§6.2/§6.4 CUSUM 语义残留、副本份数统一为 static 10 份 / Mixed 4 份、版本标签刷新、RQ-4 置信度用词统一。**P2/P3 修订未经独立复验** |
| 1.3 | 2026-12-15 | **定向复验**（§11.8）：仅核 §11.7 的 4×P2 + 13×P3 是否落地 + 补核 F-7 读数（5 项全一致）。结论 **PASS_WITH_FIXES（0×P1 / 0×P2 / 2×P3）**，P2 4/4 PASS；P3 11/13 PASS，2 项残留就地修复（SESSION §2 副本口径「5~11 份」→ 10 份（Mixed 4 份）、§13 表头与 D-5/D-6 行刷新为 v1.3）。**D-5 达成、Step 3 阻断解除**；状态 draft → verified。降级声明：独立子代理两次仅产出锚点旁证、未产出判定表，逐项判定由实施会话完成，**不构成异构独立审计** |
