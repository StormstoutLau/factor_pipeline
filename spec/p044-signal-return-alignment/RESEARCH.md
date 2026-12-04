# P-044 调研 — 回测信号-收益对齐与成交政策一致性

---
id: p044-signal-return-alignment-RESEARCH
type: design
version: 1.1
status: verified
date: 2026-12-04
depends: []
upstream: docs/PROGRESS.md P-044；docs/private/REVIEW_ARCH_2026-12-04.md §7 / §8；docs/private/REVIEW_ARCH_2026-12-04_INDEPENDENT.md §1 / §6
---

> **Feature**: `backtest/factor_metrics.py` 指标族的 t 索引 + `backtest/engine.py` 的 padding 传导 + `backtest/tradability*.py` 的成交政策默认值，三者的口径一致性。
> **创建日期**: 2026-12-04
> **批次档位**: **T1**（预计命中 `backtest/` + `tests/`；判档依据 `SPEC_PROCESS.md`「批次档位与裁剪理由」）
> **对应待办**: [PROGRESS.md P-044](../../docs/PROGRESS.md)（子项① P1 / 子项② P2）
> **上游遗留**: [REVIEW_ARCH_2026-12-04.md](../../docs/private/REVIEW_ARCH_2026-12-04.md) §7 R-1 / §8 C-1~C-3、M-1~M-4；[INDEPENDENT](../../docs/private/REVIEW_ARCH_2026-12-04_INDEPENDENT.md) §1 R-1 / §6
> **范围**: 只回答「现码事实、候选口径、PIT 契约、外部锚点、冻结判据、测试缺口」；**本步不改生产代码、不进入 Step 3 DESIGN、不据真实标签选口径**
> **执行限制**: 工作区为 **untrusted**；本步只做**静态读码 + 公开文献 / 官方规则检索**。未执行任何仓库脚本、测试或探针，**E1 证据空缺**（见 §5.3）

---

## 1. 调研目标

| # | 问题 | 结论落点 |
|---|------|---------|
| RQ1 | IC / IC Decay / 多空收益 / 换手 / Hit Rate / Spread 各自的 t 索引与收益区间是什么？ | §3.1.1 / F-1~F-4 |
| RQ2 | `engine.py` 的 padding 如何把 `fwd_ret` 映射进 `returns[:,t+1]`？默认路径是否真的隐含「t 日收盘成交」？ | §3.1.2 / F-1 / F-4 |
| RQ3 | `TradabilityPolicy`、`TradabilitySpec`、`build_tradability_inputs`、skeleton 四处默认是否冲突？静默分叉在哪？ | §3.1.3 / F-5~F-7 |
| RQ4 | 启用 tradability 时，turnover 与 IC/LS 的口径差在哪里？隔夜缺口有多大、是否可捕获？ | §3.1.4 / F-8~F-10 |
| RQ5 | A 股收盘价形成机制与 T+1 对「收盘成交」「开盘买收盘卖」两类假设的硬约束是什么？ | §3.3 / F-11~F-12 |
| RQ6 | 候选口径 A / B1 / B2 / C 的定义、可实现性、影响面与 PIT 契约应如何写？ | §3.2 / §3.4 / D1~D7 |
| RQ7 | 需要哪些测试缺口、冻结判据（J1-J6）与未决项？ | §3.6 / §3.7 / §6.4 |

**验收对齐（PROGRESS P-044 行）**：① 裁决对齐口径 + PIT 契约写入 DESIGN 并以测试锁定；② 消除文档/代码默认冲突与静默分叉（三处口径统一）；③ 反转类因子 before/after 对照读数；④ 子项②：turnover 与 IC/LS 同口径或逐键标注 `execution_timing` + 隔夜缺口可捕获性读数；⑤ 若维持现口径，文档化「因子 t 日收盘前可得」前提并披露；⑥ 全量回归 0 新增失败。

> **本步只完成调研**：给出事实、外部锚点、候选与预注册判据；裁决与实施由 Step 3-10 完成。

---

## 2. 调研方法

### 2.1 工具、查询与结果

| 工具 | 用途 | 查询 / 对象 | 结果 |
|------|------|-------------|------|
| Read / Grep | 仓内代码事实（E3） | `factor_metrics.py` L88-400；`engine.py` L55-440；`tradability.py` L190-520；`tradability_loader.py` L210-360；`tradability_inputs.py` L95-135；`pipeline_integration.py` L40-180；`health_bridge.py` L75-155；`unified_drift.py` L250-290；`EXECUTION_V3.9.0_VALIDATION_SKELETON.md` L398-427 | 全部命中，见 §3.1 |
| Grep（调用面） | 生产/测试调用面 | `PipelineBacktestRunner` / `FactorBacktestEngine` / `tradability_spec` | 仅 `backtest/__init__.py` 导出 + tests + scripts；`pipelines_v2.py` 0 命中 |
| WebSearch | 上交所规则 | `上海证券交易所交易规则 收盘集合竞价 14:57 15:00`；`3.1.4 买入 当日 不得卖出 T+1` | 命中官网 2026 年修订版：2.4.2（收盘集合竞价 14:57-15:00）、3.1.4（交收前不得卖出） |
| WebSearch | 深交所规则 | `深圳证券交易所交易规则 收盘集合竞价 收盘价 产生` | 命中官网 2026 年修订版 4.2.3（收盘价由集合竞价产生） |
| `mcp_paper-search`（Crossref） | DOI 元数据解析 | Jegadeesh-Titman 1993；Arnott-Harvey-Markowitz 2019；Qian-Sorensen-Hua 2007 JPM；Grinold 1989；Perold 1988 | **5/5 解析成功**（期刊 / 卷期 / 页码逐字段一致），见 §5.1 |
| `mcp_paper-search`（Crossref 检索） | 书目章节 | `Information Horizon, Portfolio Turnover, and Optimal Alpha Models` | 命中 JPM 34(1):27-40 + 书章 `10.1201/9781420010794-15` |
| WebSearch | 书目录 | Qian/Hua/Sorensen *Quantitative Equity Portfolio Management* 目录 | 命中「INFORMATION HORIZON AND LAGGED FORECASTS」p.70 |
| WebFetch | 回测协议全文 | `faculty.fuqua.duke.edu/.../P138_A_backtesting_protocol.pdf` | 取得前 114 行；协议节被截断 → **只作旁证**，不承载执行时点断言 |

> **降级链声明**：
> 1. 交易所规则**全文 PDF 未逐页下载**（仅检索片段 + 官网页面）→ 断言只到「条文号 + 原文片段」层级，不外推附件/细则。
> 2. CSMAR / Wind 等商业库的规则原文不可公开访问 → 降级为交易所官网规则（T1 官方）。
> 3. Arnott et al. (2019) 全文截断 → 降级为 Crossref 元数据 + 前 114 行旁证；**不使用其具体协议条目**。
> 4. 本步**未执行 E1 探针**（工作区 untrusted）→ 所有量级估计均标 E4 推断，留 Step 9 实测。

### 2.2 证据分层

| 级别 | 含义 | 本档使用 |
|------|------|---------|
| E1 | 本仓实测 / 只读探针 | **无**（untrusted，未执行） |
| E3 | 本仓代码事实（文件 + 行号） | §3.1 全部 |
| E4 | 方法判断 / 由 E3+T1 推导 | §3.2 候选可行性、§3.4 PIT 契约、§3.5 影响面 |
| T1 | 一手学术（DOI 已解析） | Jegadeesh-Titman 1993；Grinold 1989；Perold 1988；Qian et al. 2007；Arnott et al. 2019 |
| T1-official | 交易所官方规则（检索命中原文片段） | 上交所 2026 规则 2.4.2 / 3.1.4；深交所 2026 规则 4.2.3 |
| T3 | 教科书 / 书章 / 元数据级 | Qian/Hua/Sorensen 书章（DOI 已解析，目录级） |

> **引用纪律**（沿用 P-036 §2.2）：只有「ID 已解析 + 摘要/原文片段已读」的来源可承载阻断性断言；仅元数据命中的来源只作方法线索。

### 2.3 调研范围

- **时间范围**: 1988-2026（implementation shortfall / 动量 skip → A 股 2026 交易规则）。
- **领域**: 日频截面因子回测的信号时点、成交价基准、收益区间、PIT 契约与交易制度约束。
- **排除**: 盘中高频 / 逐笔执行；港股/美股规则；VWAP/TWAP 执行算法（无 VWAP 面板，且超出本批范围）。

---

## 3. 调研发现

### 3.0 发现总表

| # | 发现 | 主要来源 | 置信度 |
|---|------|---------|--------|
| F-1 | `compute_ic_series` 对每期 t 计算 `IC(factor[:,t], returns[:,t+1])`；`engine` 在 `fwd_ret_t` 前插一列 NaN，使 `returns[:,t+1] = fwd_ret[:,t] = close[t]→close[t+1]` → 指标族隐含 **t 日收盘成交** | [factor_metrics.py L158-159](../../backtest/factor_metrics.py#L158-L159) / [engine.py L311-318](../../backtest/engine.py#L311-L318) | ★★★★★ |
| F-2 | `compute_ic_decay` 取 `offset = lag + 1`，`decay[lag]` 配对 `factor[:,t]` 与 `returns[:,t+lag+1]`；在 padding 下即 `close[t+lag]→close[t+lag+1]`，与 F-1 同口径但整体后移 lag。注意：这是**单日收益**（第 lag+1 天），不是累计 lag+1 日收益；本批只裁决对齐，不改变衰减定义 | [factor_metrics.py L250-251](../../backtest/factor_metrics.py#L250-L251) | ★★★★★ |
| F-3 | `compute_long_short_returns` 同样 `factor[:,t]` × `returns[:,t+1]`；Spread 由 LS 派生 → 与 IC 同口径 | [factor_metrics.py L334-336](../../backtest/factor_metrics.py#L334-L336) / [engine.py L380-385](../../backtest/engine.py#L380-L385) | ★★★★★ |
| F-4 | 默认路径 turnover 由 `positions[t]`（由 `factor[t]` 生成）计算，`turnover[t-1]=0.5·Σ\|w[t]-w[t-1]\|` → 与 F-1 的「t 日收盘成交」自洽 | [factor_metrics.py L294-297](../../backtest/factor_metrics.py#L294-L297) / [engine.py L336-342](../../backtest/engine.py#L336-L342) | ★★★★★ |
| F-5 | **三处默认冲突**：`TradabilityPolicy.execute_at` 默认 `same_close`（注释「后者为库默认」）；`TradabilitySpec.policy` 默认 `next_open` 且构建时强制 `replace(..., execute_at="next_open")`；skeleton L412 写「same_close 仅测试对照」 | [tradability.py L204-211](../../backtest/tradability.py#L204-L211) / [tradability_loader.py L226-231](../../backtest/tradability_loader.py#L226-L231) / [L340](../../backtest/tradability_loader.py#L340) / [SKELETON L412](../../docs/EXECUTION_V3.9.0_VALIDATION_SKELETON.md#L412) | ★★★★★ |
| F-6 | **`same_close` 名不符实**：该分支 `exec_buy = high`、`exec_sell = low`、target 不后移；docstring 亦写「high/low 判定」。即「same_close」是**同日最差价成交**，不是收盘价成交 | [tradability.py L381-383](../../backtest/tradability.py#L381-L383) / [L513-517](../../backtest/tradability.py#L513-L517) | ★★★★★ |
| F-7 | `build_tradability_inputs` 在 `policy=None` 时静默落 `TradabilityPolicy()`（即 same_close），无告警、无显式报错 | [tradability_inputs.py L110-112](../../backtest/tradability_inputs.py#L110-L112) | ★★★★★ |
| F-8 | `next_open` 分支把 target 整体后移 1 日（`target_all[1:] = target_w[:-1]`）、以 `open` 成交；turnover 基于 `effective` → 与 IC/LS **相差一日且价格基准不同** | [tradability.py L504-511](../../backtest/tradability.py#L504-L511) / [engine.py L343-361](../../backtest/engine.py#L343-L361) | ★★★★★ |
| F-9 | **任何 tradability 启用都会产生混合口径**：same_close 时 turnover 用 high/low 而 IC/LS 用 close→close；next_open 时 turnover 用 open 且后移一日。`result` 仅 `tradability` 子块有 `execution_timing`，IC/LS/turnover 键本身无标注 | [tradability.py L474-476](../../backtest/tradability.py#L474-L476) / [engine.py L387-400](../../backtest/engine.py#L387-L400) | ★★★★★ |
| F-10 | 消费面：`health_bridge` 消费 `rank_icir` / `hit_rate` / `rank_ic_series` / `turnover` / `long_short_returns`（衰减比，L141-150）；`unified_drift` 消费 `rank_ic_series` / `turnover` / `rank_icir` → 对齐变更会改变健康度与漂移标签 | [health_bridge.py L86-155](../../backtest/health_bridge.py#L86-L155) / [unified_drift.py L265-267](../../backtest/unified_drift.py#L265-L267) | ★★★★★ |
| F-11 | 上交所 2026 规则 2.4.2：9:15-9:25 开盘集合竞价、9:30-11:30 / 13:00-14:57 连续竞价、**14:57-15:00 收盘集合竞价**；深交所 2026 规则 4.2.3：收盘价由集合竞价产生 → 收盘价在 15:00 后才确定 | 上交所 / 深交所官网（§5.1） | ★★★★★（T1-official） |
| F-12 | 上交所 2026 规则 3.1.4 与深交所 2026 规则 3.1.4 均规定：投资者买入的证券，在交收前不得卖出（T+1）→ **「开盘买、同日收盘卖」的增量仓位不可行**；日频调仓的 next_open 变体只能持有至下一交易日 | 上交所 / 深交所官网（§5.1） | ★★★★★（T1-official） |
| F-13 | 学术纪律：Jegadeesh-Titman (1993) 在形成期与持有期之间 skip a week，明确为避免 bid-ask spread、price pressure、lagged reaction；Grinold (1989) 把 IC 定义为预测与**后续**收益的相关；Qian/Sorensen/Hua (2007) 讨论 information horizon 与 lagged forecasts | §5.1 | ★★★★★（T1） |
| F-14 | 仓内无 PIT 字段：IC/LS 结果无 `availability_time` / `execution_timing` / `return_window`；tradability 侧只有 `execute_at` 与 diagnostics 的 `execution_timing` | [tradability.py L474-476](../../backtest/tradability.py#L474-L476) / [engine.py L387-400](../../backtest/engine.py#L387-L400) | ★★★★★ |

### 3.1 代码事实

#### 3.1.1 指标族的 t 索引

- `compute_ic_series`（[L109-L180](../../backtest/factor_metrics.py#L109-L180)）：docstring 明写「对每期 t，计算 `factor[:,t]` 与 `return[:,t+1]` 的 IC」；循环 [L158-L159](../../backtest/factor_metrics.py#L158-L159) 逐字实现。返回长度 `n_periods - 1`。
- `compute_ic_decay`（[L221-L262](../../backtest/factor_metrics.py#L221-L262)）：`offset = lag + 1`（[L251](../../backtest/factor_metrics.py#L251)），`ic = compute_rank_ic(factor[:,t], returns[:,t+offset])`。`decay[lag]` 是第 `lag+1` 天的**单日**收益，不是累计收益；若 DESIGN 要累计口径，须另立决策（本批不改定义）。
- `compute_long_short_returns`（函数定义 [L306](../../backtest/factor_metrics.py#L306)，配对逻辑 [L331-L336](../../backtest/factor_metrics.py#L331-L336)）：`f = factor[:,t]`、`r = returns[:,t+1]`（[L334-L336](../../backtest/factor_metrics.py#L334-L336)）。
- `compute_turnover`（[L269-L299](../../backtest/factor_metrics.py#L269-L299)）：`turnover[t-1] = 0.5·Σ|w[t]-w[t-1]|`。
- Hit Rate 由 `rank_ic_series` 的符号派生（[engine.py L333](../../backtest/engine.py#L333)）；Spread 由 `ls_returns` 派生（[engine.py L385](../../backtest/engine.py#L385)）。因此对齐变更会同时改变 IC / ICIR / Hit Rate / IC Decay / LS / Spread。

#### 3.1.2 engine padding 的传导链

`_compute_fwd_returns`（[L218-L240](../../backtest/engine.py#L218-L240)）：

```
fwd_ret[t] = close[t+1] / close[t] - 1,   shape (n_dates-1, n_stocks)
```

`_evaluate_factor`（[L296-L400](../../backtest/engine.py#L296-L400)）：

```
factor_t   = factor.T                      # (n_stocks, n_dates)
fwd_ret_t  = fwd_ret.T                     # (n_stocks, n_dates-1)
padding    = full((n_stocks, 1), NaN)
fwd_ret_t  = hstack([padding, fwd_ret_t])  # (n_stocks, n_dates)
```

于是对 `t = 0..n_dates-2`：

```
returns[:, t+1] = fwd_ret[:, t] = close[t] → close[t+1]
IC[t] = corr(factor[:, t], return over close[t] → close[t+1])
```

即：**因子取 t 日值，收益从 t 日收盘起算**。这等价于「t 日收盘成交、持有到 t+1 收盘」——只要因子在 t 日收盘前已可得。若因子本身使用了 t 日收盘价或 t 日盘中数据，则该假设不成立（前视）。流式路径 `_evaluate_factor_streaming` 复制了同一 padding（[L407-L410](../../backtest/engine.py#L407-L410)）。

#### 3.1.3 成交政策的四处默认与一处静默

| 位置 | 默认 / 行为 | 含义 |
|------|------------|------|
| `TradabilityPolicy`（[L204-211](../../backtest/tradability.py#L204-L211)） | `execute_at="same_close"`，注释「后者为库默认」 | 库层默认「同日」 |
| `TradabilitySpec.policy`（[L226-231](../../backtest/tradability_loader.py#L226-L231)） | `execute_at="next_open"`、`unknown_policy="fallback_raw"`、`mode="full"` | 数据加载层默认「次日开盘」 |
| `TradabilitySpec.build`（[L340](../../backtest/tradability_loader.py#L340)） | `replace(self.policy, mode=resolved, execute_at="next_open")` | **无条件强制** next_open，覆盖调用方传入值 |
| `build_tradability_inputs`（[L110-112](../../backtest/tradability_inputs.py#L110-L112)） | `policy = policy or TradabilityPolicy()` | `None` 时**静默**落 same_close |
| skeleton（[L412](../../docs/EXECUTION_V3.9.0_VALIDATION_SKELETON.md#L412)） | 「same_close（后者仅测试对照）」 | 文档声称 same_close 仅测试用 |

**结论**：四份「默认」互不一致，且 `TradabilitySpec.build` 会静默改写 policy；`build_tradability_inputs` 会静默落库默认。两者都不报错、不告警。

另需区分**名称与执行价**（F-6）：
- `same_close` → `exec_buy = high`、`exec_sell = low`（同日最差价），target 不后移；
- `next_open` → `exec_buy = exec_sell = open`，target 后移 1 日。

因此「same_close」既不是 close 成交，也不与 engine 的 close→close 收益同价基；它只是「同日成交的最差价格代理」。

#### 3.1.4 启用 tradability 后的混合口径

`engine._evaluate_factor`（[L343-L378](../../backtest/engine.py#L343-L378)）在 `inputs.policy.mode != "off"` 时：

1. 用 `apply_tradability_with_diagnostics(...)` 推进多头腿，得到 `effective`；
2. 空头腿原样透传（`effective[t] += min(positions[t], 0)`）；
3. `turnover = compute_turnover(effective)`；
4. 组装 `tradability_block`，含 `price_basis` / `turnover_basis` / `short_leg_unmodeled` 与 `diagnostics.execution_timing`。

而同一 `result` 中的 `rank_ic_series` / `long_short_returns` / `spread` 仍由 F-1/F-3 的 close→close 计算。于是：

- **same_close 路径**：turnover 的成交价是 high/low，IC/LS 的收益价基是 close→close；
- **next_open 路径**：turnover 的成交价是 open 且比信号晚 1 日，IC/LS 仍是 close→close、且从信号当日收盘起算；
- 两条路径的 LS 都**无法捕获** `close[t]→open[t+1]` 的隔夜缺口；next_open 下真实可捕获的是 `open[t+1]→open[t+2]`（或 `open[t+1]→close[t+1]`，但后者受 T+1 约束，见 §3.2）。

`result` 顶层没有逐键 `execution_timing`；只有 `tradability` 子块的 diagnostics 有（[L474-476](../../backtest/tradability.py#L474-L476)）。健康度/漂移只读顶层键（F-10），因此**消费方看不到口径标注**。

#### 3.1.5 生产调用面

- `FactorBacktestEngine` / `PipelineBacktestRunner` / `ParallelFactorRunner` 的仓内 import 面：`backtest/__init__.py` 导出、`backtest/parallel_runner.py`（worker 内构造 engine 并消费 `tradability_spec`/`tradability_plan`，[L69-L81](../../backtest/parallel_runner.py#L69-L81)；便捷入口 `run_parallel` [L297-L317](../../backtest/parallel_runner.py#L297-L317)）、`tests/`、`scripts/verify_tradability_memory.py`；`pipelines_v2.py` 对以上名称 **0 命中**（仅 `cache_manager.CODE_VERSION`）。
- `PipelineBacktestRunner.__init__` 的 `tradability_spec` 默认 `None`（[pipeline_integration.py L47](../../backtest/pipeline_integration.py#L47)），仅当非 None 才构建 `TradabilityInputs` 并传给 engine（[L143-152](../../backtest/pipeline_integration.py#L143-L152)）。
- 因此：**默认路径（不传 spec）全链路为 close→close 的 A 口径，内部自洽；tradability 只在显式 opt-in（含 parallel_runner 的 spec/plan 路径）或测试中出现**；生产编排（pipelines_v2）不直接调用 engine / runner。这与 P-044 子项②「潜在」的定级一致。

### 3.2 候选口径

记 `F_t` 为 t 日决策时点可得的因子值，`τ_t` 为决策时点，`P_exec` 为成交价，持有期收益 `R = P_end / P_exec - 1`。

| 口径 | 决策时点 | 成交时点 / 价格 | 收益区间 | A 股可实现性 | 主要代价 |
|------|---------|----------------|---------|-------------|---------|
| **A（现状）** | t 日收盘前 | t 日收盘（实现上 close→close） | `close[t] → close[t+1]` | 仅当因子不使用 t 日收盘及盘中数据；对多数日频因子**不可实现** | 前视/乐观；无 PIT 披露 |
| **B1（next_open, open→open）** | t 日收盘后 | t+1 开盘 | `open[t+1] → open[t+2]` | ✅ 可实现（次日开盘买入，持有至次日开盘） | 全部读数变化；开盘集合竞价流动性/冲击；需 open 面板 |
| **B2（next_open, open→close）** | t 日收盘后 | t+1 开盘 | `open[t+1] → close[t+1]` | ❌ 增量仓位同日卖出违反 T+1（F-12） | 不可行，排除 |
| **C（next_close）** | t 日收盘后 | t+1 收盘 | `close[t+1] → close[t+2]` | ✅ 可实现（次日收盘成交，持有到再次日收盘） | 延迟一日，alpha 衰减；仍假设收盘集合竞价可成交 |

**B1 与 B2 的裁决依据**：B2 需要「开盘买入、同日收盘卖出」。上交所与深交所 3.1.4 均规定「投资者买入的证券，在交收前不得卖出，但实行回转交易的除外」；两所 3.1.5 列举的当日回转品种仅含债券类 ETF / 货币基金 / 黄金 ETF / 跨境基金等（深交所同条另注 B 股实行次交易日回转），**股票不在当日回转之列**。对日频调仓的增量多头仓位，B2 不可执行。若组合已持有底仓，卖出旧仓在制度上可行，但「新增仓位当日卖出」不可行，B2 的收益无法用增量仓位复现。故 **B2 排除**，保留 B1 / C。

**A 口径的可实现性条件**：只有当因子在 t 日收盘前已完全可得（例如仅用 t-1 及更早数据、或盘中已知信息）时，A 才成立。仓内多数因子（动量、波动、反转、流动性）使用 t 日收盘价，故 A 对它们是前视。该条件必须在 DESIGN 中写成可检查的 PIT 契约（§3.4），不能只写「假设」。

### 3.3 外部锚点

1. **收盘价形成机制（T1-official）**：上交所 2026 规则 2.4.2 规定 14:57-15:00 为收盘集合竞价；深交所 2026 规则 4.2.3 规定收盘价通过集合竞价产生。收盘价在 15:00 后才确定，因此「用 t 日收盘价算出的信号，以 t 日收盘价成交」在时间上不可能。
2. **T+1（T1-official）**：上交所 2026 规则 3.1.4 与深交所 2026 规则 3.1.4 均为「投资者买入的证券，在交收前不得卖出，但实行回转交易的除外」。这排除了 B2（open 买、同日 close 卖）的增量仓位实现。
3. **动量研究的 skip 纪律（T1）**：Jegadeesh & Titman (1993) 构造 16 组策略，并额外检验 16 组「形成期与持有期之间跳过一周」的策略；原文明确 skip 是为了避免 bid-ask spread、price pressure 与 lagged reaction。这说明学术上早已把「信号与收益区间之间留出间隔」作为默认纪律。
4. **IC 的定义（T1）**：Grinold (1989) 的基本法则把 IC 定义为预测与**后续**收益的相关；CFA Institute 对 Grinold-Kahn 的综述复述为「correlation between actual returns and the manager's forecasts of returns」。IC 的收益必须是预测之后的收益，不能与预测同刻起算。
5. **信息期限与滞后预测（T1 / T3）**：Qian, Sorensen & Hua (2007, JPM 34(1):27-40) 讨论 information horizon 与 lagged forecasts；同作者书 *Quantitative Equity Portfolio Management* 目录含「INFORMATION HORIZON AND LAGGED FORECASTS」（p.70）。这为「alpha 模型需显式声明预测期限与滞后」提供方法锚点。
6. **实现缺口（T1，元数据级）**：Perold (1988) 提出 implementation shortfall 框架，用于区分纸面组合收益与实际执行差距（本步仅核验 DOI 元数据，未读全文）；其方法要求披露成交价假设。PIT 契约与执行价披露是该框架的最小要求。
7. **回测协议（T1，旁证）**：Arnott, Harvey & Markowitz (2019) 强调回测需警惕数据挖掘与前视；本步只把它作为「协议化披露」的旁证，**不引用其具体条目**（全文未读完）。

### 3.4 PIT 契约草案（供 DESIGN 采纳/改写）

PIT（point-in-time）契约的最小要素：

| # | 契约 | 可检验形态 |
|---|------|-----------|
| P1 | `availability_time(F_t) ≤ decision_time ≤ execution_time = return_start`（收益自成交价起算，起点即成交时点） | 结果记录四元组；对每个 t 断言单调 |
| P2 | 因子构造只使用时间戳 ≤ `availability_time` 的数据 | 构造函数签名带 `as_of`；测试用「未来数据注入」应不改变 `F_t` |
| P3 | 财报/公告类因子允许 `availability_lag > 0`，但必须显式记录 | 因子元数据含 `lag_days` 或 `as_of_rule` |
| P4 | 收益区间必须从 `execution_price` 起算，到下一次 `execution_price` 结束 | `return_window` 字段 + 重平衡一致性测试 |
| P5 | 成本/换手必须使用与收益相同的成交价与成交时点 | turnover 与 LS 的 `execution_timing` 一致或逐键标注 |
| P6 | 每个结果键携带 `execution_timing` / `price_basis` / `return_window` | 缺失即视为契约违规（负例测试） |

### 3.5 影响面与量化设计（留 Step 9 实测）

对齐变更会改变**几乎所有读数**，因此必须预注册 before/after 对照，而不是事后解释：

| 对象 | A → B1 预期方向 | 备注 |
|------|----------------|------|
| 1 日反转因子 IC | **显著下降**（A 把 t 日收益的延续/反转直接配到 t 日收盘起算的收益；B1 把收益起点推到 t+1 开盘，吃不到隔夜段） | 最敏感的鉴别因子；建议作为 J2 主探针 |
| 动量因子 IC | 下降（同上，隔夜/次日开盘缺口被剔除） | 方向依赖因子定义 |
| IC Decay 曲线 | 整体后移 1 日 + 幅值变化 | 需同时校准 lag 语义 |
| LS / Spread | 幅值与换手同时变化 | next_open 下换手上升（多一次开盘交易） |
| Turnover | next_open 下与 IC/LS 错位 1 日 | 子项②核心 |
| 健康度 / 漂移标签 | 可能翻转（F-10） | 需 before/after 标签 diff |

隔夜缺口读数（子项②）：定义 `gap_t = open[t+1]/close[t] - 1`，在启用 next_open 时 LS 的「不可捕获收益」约为 `Σ w_t · gap_t`。Step 9 应给出该序列的均值/标准差/与因子暴露的相关性，作为「LS 高估/低估」的量化披露。

### 3.6 测试缺口

1. **无对齐契约测试**：`tests/` 中无「因子仅用 t 日数据 → 收益必须从 t+1 起算」的断言。
2. **无反转因子 before/after**：无 A vs B1 的 IC 差值快照。
3. **无混合口径测试**：启用 tradability 时，无「turnover 与 IC/LS 的 `execution_timing` 一致」断言。
4. **无隔夜缺口测试**：无 `gap_t` 聚合读数。
5. **无默认冲突测试**：`TradabilityPolicy()` 默认 same_close、`TradabilitySpec` 强制 next_open、`build_tradability_inputs(None)` 静默 same_close，三者无一致性测试。
6. **无 skeleton 文档同步测试**：skeleton L412 与代码默认冲突，无机械校验。

### 3.7 冻结判据（J1-J6，预注册）

| # | 判据 | 通过条件 |
|---|------|---------|
| J1 | 口径三元组可机械判定 | 每个结果键可读出 `(signal_time, execution_time, return_window)`；三者关系满足 P1 |
| J2 | 反转因子鉴别 | A vs B1 的 1 日反转 IC 差值**方向**符合预注册（预期 B1 更低）；若差值不显著或方向相反，不构成 J2 失败，而是触发 U-1 回退裁决（对齐 §6.4） |
| J3 | 默认路径自洽 | 默认（不启用 tradability）下 IC/LS/turnover 的 `execution_timing` 一致；启用后逐键标注完整 |
| J4 | 读数变更可归因 | 每个变化的指标有 before/after 快照 + 逐项归因（对齐 / 价格基 / 换手位移） |
| J5 | 回归零新增失败 | 全量回归 0 新增失败；旧测试若依赖 A 口径须迁移并标注 |
| J6 | 文档/代码一致 | `TradabilityPolicy` 默认、`TradabilitySpec` 强制、`build_tradability_inputs` 静默、skeleton L412 四处口径一致，且有机械校验 |

### 3.8 决策锚点（D1-D7）

| # | 决策 | 候选 | 当前倾向（E4，待 Step 3 裁决） |
|---|------|------|------------------------------|
| D1 | 默认对齐口径 | A / B1 / C | **B1**（与交易所制度、学术纪律、库内 `TradabilitySpec` 默认一致）；但需 J2 差值支撑 |
| D2 | B1 的收益窗口 | open→open / open→close | **open→open**（B2 被 T+1 排除） |
| D3 | 因子可得时点契约 | 统一 close / 逐因子 `availability_lag` | 逐因子元数据 + 默认 close；财报类显式 lag |
| D4 | 默认冲突处置 | 统一为 next_open / 统一为 same_close / 显式报错 | 统一为可执行口径（B1），删除「same_close 为库默认」的措辞 |
| D5 | 静默分叉处置 | 保留默认 / 告警 / 抛错 | `policy=None` 改为**显式必填**或告警；禁止静默 same_close |
| D6 | 混合口径处置（子项②） | 强制同口径 / 逐键标注 / 双读数 | 逐键 `execution_timing` + 隔夜缺口披露；若成本高则双读数 |
| D7 | 版本与兼容策略 | 默认变更 + legacy 开关 / opt-in 新口径 / 双读数 | 默认变更 + legacy `same_close` 开关（保留历史复现）；CHANGELOG 明示读数变化 |

---

## 4. 综合分析

### 4.1 关键发现总结

1. **默认路径是 A 口径且内部自洽**：IC / IC Decay / LS / Spread / 默认 turnover 全部以 `close[t]→close[t+1]` 配对 `factor[t]`，engine 的 padding 是这一口径的实现核心。[★★★★★]
2. **A 口径在制度上不可实现**：收盘价由 14:57-15:00 集合竞价产生（上交所 2.4.2 / 深交所 4.2.3），用收盘价构造的信号不可能以同一收盘价成交。A 只在「因子收盘前已可得」时成立。[★★★★★]
3. **`same_close` 不是 close 成交**：tradability 的 same_close 分支以 high/low 成交（同日最差价），与 engine 的 close→close 收益价基不同；名称具有误导性。[★★★★★]
4. **任何 tradability 启用都会混合口径**：same_close 混 high/low，next_open 混 open + 后移 1 日；result 顶层无 `execution_timing`，消费方（health/drift）看不到。[★★★★★]
5. **B2 被 T+1 排除**：开盘买、同日收盘卖违反上交所 3.1.4；next_open 只能 open→open（B1）或延迟到 next_close（C）。[★★★★★]
6. **学术纪律支持显式滞后**：JT 1993 的 skip a week、Grinold 1989 的 IC 定义、Qian et al. 2007 的信息期限，均要求信号与收益区间之间留出间隔。[★★★★★]

### 4.2 技术 landscape

行业/学术常见三种日频对齐：
- **close-to-close with same-close assumption**（现状 A）：实现简单、读数通常更乐观，但依赖「收盘前可得」的强假设；
- **next-open, open-to-open**（B1）：与交易制度一致，是日频多因子回测中常见的可执行口径之一；
- **next-close**（C）：更保守，牺牲一日 alpha，适合收盘集合竞价流动性更好的场景。

仓内 `tradability` 模块已经实现了 `next_open` 的权重推进与成交价，但**指标族没有对应的收益对齐**；两套时间轴并存，是本批的核心矛盾。

### 4.3 研究空白

- 仓内没有 PIT 契约的字段与测试，无法机械回答「这个 IC 用的是哪个时点」。
- 没有「任何 tradability 启用即混合口径」的披露机制，也没有隔夜缺口的量化读数。
- 没有 A/B1 的 before/after 对照基线，无法评估对齐变更对健康度/漂移标签的传导。

---

## 5. 幻觉抑制审查

### 5.1 文献 / 来源验证表（F4）

| # | 引用 | ID / URL | 验证方式 | 状态 |
|---|------|----------|---------|------|
| 1 | 上交所《交易规则（2026 年修订）》2.4.2 / 3.1.4 | 规则页 `sse.com.cn/lawandrules/sselawsrules2025/stocks/exchange/c/c_20260424_10816482.shtml`；投教页 `edu.sse.com.cn/attention/c/4747950.shtml` | 规则页片段含 2.4.2（第四节 交易时间）与 3.1.4（第一节 一般规定）；投教页明确「收盘价通过集合竞价方式产生，收盘集合竞价阶段为 14:57 至 15:00」 | ✅（片段级） |
| 2 | 深交所《交易规则（2026 年修订）》3.1.4 / 4.2.3 | `docs.static.szse.cn/www/lawrules/rule/stock/W020260424690713155663.pdf` | WebSearch 命中官网 PDF，原文片段含 3.1.4（T+1）与 4.2.3（收盘价） | ✅（片段级） |
| 3 | Jegadeesh & Titman (1993), *Returns to Buying Winners and Selling Losers*, JF 48(1):65-91 | `10.1111/j.1540-6261.1993.tb04702.x` | Crossref DOI 解析：标题/作者/卷期/页码逐字段一致；摘要含 3-12 月持有期 | ✅ |
| 4 | Grinold (1989), *The Fundamental Law of Active Management*, JPM 15(3)（Crossref 记录 pp.30-37） | `10.3905/jpm.1989.409211` | Crossref DOI 解析（期刊/卷期/页码一致）；IC 定义由 CFA Institute 综述复述交叉验证 | ✅ |
| 5 | Perold (1988), *The Implementation Shortfall*, JPM 14(3):4-9 | `10.3905/jpm.1988.409150` | Crossref DOI 解析：卷期/页码一致 | ✅ |
| 6 | Qian, Sorensen & Hua (2007), *Information Horizon, Portfolio Turnover, and Optimal Alpha Models*, JPM 34(1):27-40 | `10.3905/jpm.2007.698030` | Crossref 检索解析：标题/作者/卷期/页码一致 | ✅ |
| 7 | Qian, Hua & Sorensen (2007), *Quantitative Equity Portfolio Management* 书章 *Portfolio Turnover and Optimal Alpha Model* | `10.1201/9781420010794-15` | Crossref 检索解析（Chapman & Hall/CRC，pp.249-296）；目录含 Information Horizon and Lagged Forecasts p.70 | ✅ |
| 8 | Arnott, Harvey & Markowitz (2019), *A Backtesting Protocol in the Era of Machine Learning*, JFDS 1(1):64-74 | `10.3905/jfds.2019.1.064` | Crossref DOI 解析 + PDF 前 114 行（协议节截断） | ⚠️（仅旁证，不承载执行时点断言） |
| 9 | CFA Institute FAJ 书评（Grinold & Kahn 的 IC 定义复述） | `rpc.cfainstitute.org/research/financial-analysts-journal/2008/quantitative-equity-portfolio-management` | WebSearch 命中；原文片段含「correlation between actual returns and the manager's forecasts」 | ✅（T3 交叉验证） |

> **F4 说明**：外部引用 9 条 ≥3，已建表；第 8 条状态为 ⚠️，按纪律不用于阻断性结论。
> **Layer / 日期**：检索日均为 2026-12-04；Layer 见 §2.2；期刊卷期与规则版本已随引用行标注。

### 5.2 技术声明验证

| 声明 | 依据 | 状态 |
|------|------|------|
| `returns[:,t+1] = fwd_ret[:,t] = close[t]→close[t+1]` | engine padding 代码 + 代数推导 | ✅ E3 |
| A 口径隐含 t 日收盘成交 | F-1 + F-4 的配对关系 | ✅ E3/E4 |
| 收盘价在 15:00 后才确定 | 上交所 2.4.2 + 深交所 4.2.3 | ✅ T1-official |
| B2 被 T+1 排除 | 上交所 3.1.4 + 深交所 3.1.4 + 增量仓位推理 | ✅ T1-official + E4 |
| `same_close` 以 high/low 成交 | `tradability.py` 分支 + docstring | ✅ E3 |
| 任何 tradability 启用都混合口径 | F-6 + F-8 + F-9 的组合推导 | ✅ E3/E4 |
| 隔夜缺口不可捕获 | F-3 + F-8 的收益区间比较 | ✅ E4（量级待 E1） |

### 5.3 待修正项 / 未取证

- [ ] **E1 空缺**：未运行任何探针，反转因子 A vs B1 的差值、隔夜缺口量级均未实测；留 Step 9。
- [ ] SSE / SZSE 规则仅检索片段，未逐页下载全文；条文号与原文片段已核对，但生效日期/附件未核。
- [ ] Arnott et al. 协议条目未逐条读，只作旁证。
- [ ] `stock_open` 面板的真实覆盖率/复权口径未验证（P-047 协议补正范围）。
- [ ] `same_close` 的 high/low 成交与 engine close→close 收益的差异量级未实测。

---

## 6. 对设计的输入

### 6.1 可用的技术方案

1. **对齐层改造**：在 `engine` 的 `fwd_ret` 计算处引入 `execution_timing` 参数（`same_close` / `next_open` / `next_close`），按口径生成对应收益矩阵与 turnover 时间轴。
2. **PIT 元数据**：在因子输入侧增加 `availability_time` / `lag_days`，在结果侧增加 `execution_timing` / `price_basis` / `return_window`。
3. **双读数**：保留 legacy A 读数（用于历史复现），新增 B1 读数作为默认；两套结果并列披露。
4. **tradability 统一**：把 `TradabilitySpec` 的 next_open 强制、`TradabilityPolicy` 的 same_close 默认、`build_tradability_inputs` 的静默回退收敛为单一显式入口。
5. **隔夜缺口披露**：计算 `gap_t = open[t+1]/close[t]-1` 的加权序列，作为 LS 的可捕获性读数。

### 6.2 关键约束

- 默认工件 SHA 与历史读数：若默认口径改为 B1，全部读数变化，必须走版本升级 + CHANGELOG 明示（J4/J5）。
- A 股 T+1 与收盘集合竞价：B2 不可行；C 可行但保守。
- 数据可得性：B1 需要 `open` 面板；C 只需 `close`。`open` 的真实覆盖率待 P-047 验证。
- 消费面：health_bridge / unified_drift 只读顶层键，口径标注必须放在它们能读到的位置，或显式改造消费方。
- 零新增运行时依赖；不改变 `factor_metrics` 的公开签名语义（除非版本升级）。

### 6.3 风险

| 风险 | 说明 | 缓解 |
|------|------|------|
| 读数全面变化 | 对齐变更影响 IC/ICIR/Hit/Decay/LS/Spread/健康度/漂移 | 双读数 + 版本升级 + before/after 快照 |
| 旧测试大面积迁移 | 现有测试以 A 口径断言 | 保留 legacy 开关；逐项标注迁移 |
| `open` 面板质量 | 停牌/一字板/复权口径可能使 B1 不可用 | P-047 协议补正 + 覆盖率门禁 |
| 混合口径遗漏 | 只改 IC 未改 turnover | J3 机械断言 + 逐键 `execution_timing` |
| 文档再次漂移 | skeleton / docstring / 代码三处默认 | J6 机械校验 + CHANGELOG |

### 6.4 未决项登记（四元块）

- **U-1 默认对齐口径裁决（A / B1 / C）**
  - **判据**：J2 反转因子差值方向与量级通过；J4 全部读数可归因；无不可解释的标签翻转
  - **触发条件**：Step 3 DESIGN 起始；若 J2 差值不显著则回退重新评估
  - **当前倾向**：B1（open→open）；A 作为 legacy 保留；C 作为敏感性对照
  - **证据等级**：E4（方法判断）+ T1-official（制度约束）

- **U-2 因子可得时点的粒度**
  - **判据**：每个因子能声明 `availability_time`；构造函数可通过 `as_of` 参数复现
  - **触发条件**：DESIGN 定义因子元数据 schema 时；接入财报类因子时
  - **当前倾向**：日频默认 `close`，财报/公告类显式 `lag_days`；暂不引入分钟级
  - **证据等级**：E4

- **U-3 B1 的收益窗口（open→open vs open→close）**
  - **判据**：与 T+1 约束一致；换手/成本可同口径计算
  - **触发条件**：DESIGN D2 裁决；若引入 `execution_days` 多日执行则重审
  - **当前倾向**：open→open；open→close 仅作诊断对照
  - **证据等级**：T1-official + E4

- **U-4 混合口径处置（子项②）**
  - **判据**：result 每个键可读出 `execution_timing`；turnover 与 IC/LS 一致或逐键标注；隔夜缺口有读数
  - **触发条件**：启用 tradability 的任何路径；health/drift 消费前
  - **当前倾向**：逐键标注 + 隔夜缺口披露；不强制单一读数
  - **证据等级**：E3/E4

- **U-5 默认行为变更的版本策略**
  - **判据**：旧读数可用 legacy 开关复现；CHANGELOG 明示；全量回归 0 新增失败
  - **触发条件**：Step 3 决定默认口径时
  - **当前倾向**：默认 B1 + `execution_timing="same_close"` legacy 开关；版本 minor/major 待定
  - **证据等级**：E4

- **U-6 `open` 面板可得性与质量**
  - **判据**：`stock_open` 覆盖率、停牌/一字板处理、复权口径与 close 一致
  - **触发条件**：Step 9 真实数据探针；P-047 协议补正完成
  - **当前倾向**：先做只读覆盖率探针，再决定 B1 是否可作为默认
  - **证据等级**：E3（文件存在）+ 待 E1

---

## 7. 参考文献

1. Arnott, R., Harvey, C. R., & Markowitz, H. (2019). A Backtesting Protocol in the Era of Machine Learning. *The Journal of Financial Data Science*, 1(1), 64-74. DOI: 10.3905/jfds.2019.1.064.
2. Grinold, R. C. (1989). The Fundamental Law of Active Management. *The Journal of Portfolio Management*, 15(3). DOI: 10.3905/jpm.1989.409211.
3. Jegadeesh, N., & Titman, S. (1993). Returns to Buying Winners and Selling Losers: Implications for Stock Market Efficiency. *The Journal of Finance*, 48(1), 65-91. DOI: 10.1111/j.1540-6261.1993.tb04702.x.
4. Perold, A. F. (1988). The Implementation Shortfall: Paper versus Reality. *The Journal of Portfolio Management*, 14(3), 4-9. DOI: 10.3905/jpm.1988.409150.
5. Qian, E., Hua, R., & Sorensen, E. H. (2007). *Quantitative Equity Portfolio Management: Modern Techniques and Applications*. Chapman & Hall/CRC. 书章 DOI: 10.1201/9781420010794-15.
6. Qian, E., Sorensen, E. H., & Hua, R. (2007). Information Horizon, Portfolio Turnover, and Optimal Alpha Models. *The Journal of Portfolio Management*, 34(1), 27-40. DOI: 10.3905/jpm.2007.698030.
7. 上海证券交易所. (2026). 《上海证券交易所交易规则（2026 年修订）》2.4.2 / 3.1.4. https://www.sse.com.cn/lawandrules/sselawsrules2025/stocks/exchange/c/c_20260424_10816482.shtml
8. 深圳证券交易所. (2026). 《深圳证券交易所交易规则（2026 年修订）》3.1.4 / 4.2.3. http://docs.static.szse.cn/www/lawrules/rule/stock/W020260424690713155663.pdf
9. CFA Institute. (2008). *Quantitative Equity Portfolio Management: An Active Approach to Portfolio Construction and Management*（书评）. https://rpc.cfainstitute.org/research/financial-analysts-journal/2008/quantitative-equity-portfolio-management

---

## 8. Step 2 异构复核记录（2026-12-04）

> **复核者**：异构模型 pass（与 Step 1 产出不同基座），未参与 Step 1 写作。
> **复核范围**：全部 E3 锚点逐条重抓比对；6 条 DOI 经 Crossref 独立重解（其中 Perold 直连查询返回空，走 `search_crossref` 降级链重试命中——降级链纪律留痕）；交易所规则页 WebSearch 重检；调用面 Grep 重扫；机械校验（表格列数 / front-matter / F4 计数 / U 四元块完整性）。

### 8.1 核验矩阵

| 项 | 方式 | 结果 |
|----|------|------|
| E3 锚点（factor_metrics / engine / tradability×3 / pipeline_integration / health_bridge / unified_drift / SKELETON） | 逐条重读源码比对行号与内容 | 全部命中，0 漂移；§3.1.1 LS 函数引用区间修正（R-2） |
| DOI（6 条） | Crossref 独立重解 | 6/6 字段一致（JT 48(1):65-91 / Grinold 15(3) pp.30-37 / Perold 14(3):4-9 / Qian 34(1):27-40 / 书章 pp.249-296 / Arnott 1(1):64-74） |
| 交易所规则 | WebSearch 重检官网页 | 2.4.2 / 3.1.4（沪）与 3.1.4 / 4.2.3（深）片段命中 |
| 调用面 | Grep 重扫 | `parallel_runner.py` 构造 engine（R-3 补录）；`run_parallel` / `ParallelFactorRunner` 在生产编排 0 命中，「无生产调用方」结论不变 |
| 机械校验 | 表格列数扫描 / front-matter / F4 ≥3 / U 四元块 | 0 不一致；F4 9 条 ≥3；U-1~U-6 齐备 |

### 8.2 发现与处置（0×P1 / 0×P2 / 7×P3，全部就地修复）

| # | 级别 | 发现 | 处置 |
|---|------|------|------|
| R-1 | P3 | F4 行 1 验证列未写明规则页同时含 2.4.2（第四节）与 3.1.4 | 已补（§5.1 行 1） |
| R-2 | P3 | §3.1.1 `compute_long_short_returns` 引用区间误作 L331-L360（应为函数定义 L306 + 配对 L334-336） | 已修（§3.1.1） |
| R-3 | P3 | §3.1.5 调用面枚举漏 `parallel_runner.py`（worker 构造 engine、消费 spec/plan、`run_parallel` 导出） | 已补（§3.1.5）；「无生产调用方」结论不变（pipelines_v2 0 命中） |
| R-4 | P3 | P1 契约 `execution_time < return_start` 与「收益自成交价起算」矛盾（起点即成交时点，应为相等） | 已改为 `execution_time = return_start`（§3.4） |
| R-5 | P3 | J2 将「差值显著」设为硬门，与 U-1「不显著触发回退」存在张力 | J2 改为方向预注册 + 不显著触发 U-1（§3.7） |
| R-6 | P3 | F-10 漏 `long_short_returns` 的衰减消费（health_bridge L141-150） | 已补（F-10） |
| R-7 | P3 | B2 排除论证可加强：两所 3.1.5 当日回转品种清单（不含股票；深交所另注 B 股次交易日回转） | 已补（§3.2） |

### 8.3 结论

**PASS_WITH_FIXES**：0×P1 / 0×P2 / 7×P3，全部就地修复 → v1.0 → **v1.1 verified**。E1 仍空缺（untrusted 约束不变），维持 §5.3 披露；进入 Step 3 DESIGN 时须先闭合 U-1 / U-3 / U-6 的 E1 探针。

---

**Review 签字**: _________ 日期: _________
