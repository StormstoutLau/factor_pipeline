# P-044 设计 — 回测信号-收益对齐与成交政策一致性（DESIGN）

---
id: p044-signal-return-alignment-DESIGN
type: design
version: 1.2
status: verified
date: 2026-12-04
depends: [p044-signal-return-alignment-RESEARCH]
upstream: docs/PROGRESS.md P-044
---

> **Feature**: `backtest/factor_metrics.py` 指标族 + `backtest/engine.py` 收益矩阵 + `backtest/tradability*.py` 成交政策，统一为可声明、可检验、可披露的「信号时点 → 成交时点 → 收益区间」契约。
> **创建日期**: 2026-12-04
> **状态**: verified（Step 3 自查 PASS_WITH_NOTES（5×P3 已处置）+ Step 4 异构复核 PASS_WITH_FIXES（0×P1 / 1×P2 / 7×P3 全部就地修复，见 §14））
> **v1.2 勘误（2026-12-04）**: §4.2 / §10.1 中 `parallel_runner` 方法名 `_precompute_fwd_returns` 更正为 `_compute_fwd_for_group`（L180-208，调用点 L153）——Step 6 异构复核发现，见 IMPLEMENTATION §13 F6-8。
> **Spec 步骤**: Step 3-4
> **基于调研**: [RESEARCH.md](./RESEARCH.md)（v1.1 verified；F-1~F-14 + 口径 A/B1/B2/C + PIT 契约 P1-P6 + J1-J6 + D1-D7 + U-1~U-6）
> **批次档位**: **T1**（`backtest/` 运行时 + `tests/`）
> **包版本**: 3.11.7 → **3.12.0**（minor：新增对齐 API / 结果键；默认无 tradability 路径读数不变，opt-in 路径行为变更）

---

## 1. 设计目标

把 P-044 的调研裁决写死为可实施、可审计的设计：

1. **目标口径 B1**：信号 t → t+1 开盘成交 → 收益 `open[t+1]→open[t+2]`（open→open）。B2（open→close）被 T+1 排除；C（next_close）保留为显式选项。
2. **兼容默认 A**：默认 `DataBridge` 只提供 close（E3：`engine.py` L105 / `data_bridge.py` L95-108），无 open 面板。因此 `execution_timing="auto"` 在**无 tradability / 无 `open_prices`** 时解析为 A（close→close），但必须显式披露 `pit_status="assumed_before_close"`；一旦有 tradability（按 policy，默认 next_open）或 `open_prices`，自动切到 B1；显式 `same_close` policy 保持 A。
3. **PIT 契约落地**：结果携带 `alignment` 块（`signal_time` / `execution_time` / `return_start` / `price_basis` / `turnover_timing` / `pit_status`）；声明 `factor_availability="close"` 且 `execution_timing="same_close"` 时抛 `PITViolationError`。
4. **成交政策统一**：`TradabilityPolicy` 默认改为 `next_open`；`TradabilitySpec.build` 删除强制 `replace(execute_at="next_open")`；`build_tradability_inputs(policy=None)` 默认 next_open 并在 meta 披露 `policy_defaulted=True`；skeleton L412 同步为「same_close 仅 legacy 对照（high/low 成交）」。
5. **混合口径可披露**：任一口径组合下，`result["alignment"]["consistent"]` 明确 true/false；`same_close` 的 `tradability_price_basis="high_low"`、`next_open` 的 metrics/tradability `price_basis="open"`；LS 隔夜缺口给出聚合读数。
6. **零新增运行时依赖**；`compute_ic_series` / `compute_ic_decay` / `compute_long_short_returns` 的公开签名不变（对齐在 engine 层完成）。

**职责外（不回答）**：盘中/逐笔执行；VWAP/TWAP；B2 实现；`DataBridge` / `DataLoaderV3` 的外部包改造；真实 open 面板覆盖率（P-047）；因子构造本身的前视审计（P-041/P-029）；默认口径是否在下一版切换（U-1）。

---

## 2. 设计依据

### 2.1 调研结论映射

| 调研发现 | 设计决策 | 引用 |
|---------|---------|------|
| F-1/F-3/F-4：IC/LS/默认 turnover 统一 close→close，隐含 t 日收盘成交 | D1/D2 显式化口径；A 保留为兼容默认并披露 | RESEARCH §3.1.1 / §3.1.2 |
| F-2：IC Decay 的 `offset=lag+1` 是单日收益，不是累计 | D2 只迁移时点，不改衰减定义；在 docstring 与 alignment 中写明 | RESEARCH F-2 |
| F-5：三处默认冲突（policy / spec / skeleton） | D4 统一为 next_open；skeleton 同步 | RESEARCH §3.1.3 |
| F-6：`same_close` 实为 high/low 成交 | D6 正名 + `price_basis` 诊断；保留枚举值兼容 | RESEARCH §3.1.3 |
| F-7：`build_tradability_inputs(None)` 静默 same_close | D4 默认 next_open + `policy_defaulted` 披露 | RESEARCH §3.1.3 |
| F-8/F-9：next_open 下 turnover 与 IC/LS 差一日且价基不同 | D5 turnover 重新索引 + D7 alignment 逐键标注 | RESEARCH §3.1.4 |
| F-10：health/drift 消费 IC/LS/turnover | D7 alignment 放在顶层；消费方可见 | RESEARCH F-10 |
| F-11/F-12：收盘集合竞价 14:57-15:00；两所 T+1 | D1 B1 为目标口径；B2 排除 | RESEARCH §3.3 |
| F-13：JT skip / Grinold IC / Qian lag | D1 显式滞后；PIT 契约 | RESEARCH §3.3 |
| F-14：无 PIT 字段 | D3/D7 新增 alignment 块与 `factor_availability` | RESEARCH F-14 |
| 默认 DataBridge 仅 close（Step 3 补证） | D1/D9 兼容默认 A + `open_prices` 入口 | `engine.py` L105 / `data_bridge.py` L95-108 |

### 2.2 ADR-0010 三问

| 问 | 回答 |
|----|------|
| 新增抽象是否必要？ | 是。`alignment` 块是 PIT 契约的唯一可机械读取出口；`open_prices` 是 B1 的最小数据入口；不新增则无法区分 A/B1/C。 |
| 是否与现有职责重叠？ | 不完全重叠。`TradabilityPolicy.execute_at` 只管执行层；指标层原本无时点概念。设计把「执行层时点」与「指标层时点」统一到一个 `alignment` 块，避免双写。 |
| 是否可逆？ | 是。`execution_timing="same_close"` 可逐位复现旧读数；`open_prices=None` 时自动回落 A；无需数据迁移。 |

### 2.3 职责边界

- **职责内**：engine 的收益矩阵构造、`execution_timing` 解析、alignment 元数据、turnover 重新索引、tradability 三处默认统一、skeleton/CHANGELOG、测试。
- **职责外**：`DataBridge`/`DataLoaderV3` 改造；open 面板数据质量；因子构造前视；B2；盘中执行；P-047 的真实数据 probe。
- **不越界**：不改 `compute_ic_*` 的公式与签名；不改 `compute_turnover` 的公式（只改 engine 的索引映射）；不新增运行时依赖；不按真实标签选口径。

---

## 3. 设计决策

### D1｜口径解析：`auto` + 显式枚举

`FactorBacktestEngine` 新增参数 `execution_timing: str = "auto"`，取值：

| 值 | 解析 | 数据要求 |
|----|------|---------|
| `"auto"`（默认） | 有 `tradability_inputs` → 取其 `policy.execute_at`（默认 next_open）；否则有 `open_prices` → `next_open`；否则 → `same_close` | close 必需；open 可选 |
| `"same_close"` | A：close→close | close |
| `"next_open"` | B1：open→open | open 必需；缺失抛 `AlignmentUnavailableError` |
| `"next_close"` | C：close[t+1]→close[t+2] | close |

- **理由**：B1 是制度与学术一致的目标口径（RESEARCH §3.3），但默认数据桥只有 close。`auto` 让生产 opt-in 路径（tradability 已带 `open_`）按其 policy（默认 next_open）获得 B1；`open_prices` 无 tradability 时进入 B1；两者都没有时回落 A，同时不破坏默认调用。
- **解析优先级**：显式**非 auto** 的 `execution_timing` 值 > `tradability_inputs.policy.execute_at` > （`open_prices` 存在 ? `next_open` : `same_close`）；`"auto"` 本身进入该解析链。显式 `next_open` 但无 open → `AlignmentUnavailableError`，不回退。
- **默认披露**：`auto` 解析为 `same_close` 时，`alignment.pit_status="assumed_before_close"`，并在 `alignment.notes` 写明「因子须在 t 日收盘前可得；否则为前视」。
- **拒绝**：立即把 B1 设为无条件默认（需改 `DataBridge`/`DataLoaderV3`，且 open 覆盖率未验证，风险不可控）；只改文档不改代码（PIT 不可检验）。
- **证据**：RESEARCH F-11/F-12/F-13；`engine.py` L105；`data_bridge.py` L95-108。

### D2｜收益矩阵：按口径构造，不再用单列 padding 推导

新增纯函数（建议放 `backtest/alignment.py`）：

```python
def build_aligned_returns(close, open_, timing):
    """返回 (returns, meta)，returns shape (T, N)，供 compute_ic_series 使用。"""
```

列映射（`returns[:,j]` 对应 `compute_ic_series` 的 `returns[:,t+1]`）：

| timing | `returns[:,0]` | `returns[:,j]`（1 ≤ j ≤ T-2） | `returns[:,T-1]` | 配对含义 |
|--------|---------------|------------------------------|------------------|---------|
| `same_close` | NaN | `close[j]/close[j-1]-1` | `close[T-1]/close[T-2]-1` | factor[t] → close[t]→close[t+1] |
| `next_open` | NaN | `open[j+1]/open[j]-1` | NaN | factor[t] → open[t+1]→open[t+2] |
| `next_close` | NaN | `close[j+1]/close[j]-1` | NaN | factor[t] → close[t+1]→close[t+2] |

- `same_close` 与现行 `padding + fwd_ret` 逐位等价（守卫旧读数）。
- `next_open` / `next_close` 的两端 NaN 是**有意**的：信号 t=T-2 无完整持有期，t=T-1 无下一期。
- **拒绝**：继续用「fwd_ret 前插一列」的统一 padding（无法表达 B1/C 的两端 NaN 与 open 起点）；在 `compute_ic_series` 内部改索引（会改变公开函数语义与所有调用方）。
- **证据**：RESEARCH §3.1.2 / §3.2。

### D3｜PIT 契约：声明 + 机械校验

新增 `FactorAvailability` 声明（engine 参数或 config）：

```python
factor_availability: Optional[str] = None   # None | "before_close" | "close"
factor_lag_days: int = 0                    # 本批仅允许 0；>0 抛 ValueError（延后至 P-041）
```

校验规则：

| `factor_availability` | `execution_timing` | 结果 |
|----------------------|-------------------|------|
| `None`（未声明） | `same_close` | 允许；`pit_status="assumed_before_close"` |
| `"before_close"` | `same_close` | 允许；`pit_status="declared_before_close"` |
| `"close"` | `same_close` | **抛 `PITViolationError`**（信号在收盘时才可得，不能以同一收盘成交） |
| `"close"` / `"before_close"` | `next_open` / `next_close` | 允许；`pit_status="declared_ok"` |

- `factor_lag_days > 0` 本批一律 `ValueError`：滞后声明需要与因子注册表/财报日历联动，归 P-041（U-2），本批不实现半套语义。

- P1 等式：`decision_time = close_t`；`execution_time = return_start`（D2 已保证）。
- P2/P3（因子构造只用到 `availability_time` 之前的数据）**不在 engine 内强制**——因子构造在外部；设计提供声明与披露，真实审计归 P-041/P-029。
- **拒绝**：默认 `factor_availability="close"`（会让默认 A 路径全部抛错）；运行时静默把 A 改成 B1（无 open 数据，必失败）。
- **证据**：RESEARCH §3.4 P1-P6；F-14。

### D4｜成交政策三处默认统一为 `next_open`

| 位置 | 现状 | 设计 |
|------|------|------|
| `TradabilityPolicy.execute_at` | 默认 `same_close` | 默认 **`next_open`**；`same_close` 保留为 legacy |
| `TradabilitySpec.build` | `replace(..., execute_at="next_open")` 强制覆盖 | 删除该参数，使用 `self.policy.execute_at`；仅校验 `mode=="execution_only_open"` 时必须是 next_open |
| `build_tradability_inputs` | `policy=None` 静默 same_close | `policy=None` → `TradabilityPolicy()`（next_open），meta 写 `policy_defaulted=True` |
| skeleton L412 | 「same_close 仅测试对照」 | 「same_close 为 legacy 同日最差价（high/low），生产默认 next_open」 |

- **理由**：三处默认必须一致；`same_close` 的名称与 high/low 实现不符（F-6），不能作为生产默认。
- **兼容**：显式传 `TradabilityPolicy(execute_at="same_close")` 仍可用；测试旧断言迁移到显式参数。
- **与 RESEARCH D5 的关系**：RESEARCH D5 倾向「显式必填或告警」；本设计细化为「默认 next_open + `policy_defaulted` 披露」——显式必填会破坏 P-020/P-021 的既有调用面，且默认变更后已无静默 same_close，等价满足 RESEARCH 的目标（禁止静默分叉）。
- **拒绝**：保留 same_close 默认 + 只改文档（静默分叉仍在）；把 `same_close` 改名为 `same_day_high_low`（破坏公开枚举/测试，收益不足）。
- **证据**：RESEARCH F-5/F-6/F-7。

### D5｜Turnover：next_open/next_close 重新索引；same_close 保留 legacy

`compute_turnover(positions)` 返回 `to[k]=0.5·Σ|w[k+1]−w[k]|`（成交发生在 k+1）。engine 映射：

| timing | `turnover_aligned` | 含义 |
|--------|--------------------|------|
| `same_close` | **保持 `to` 原样**（成交日索引） | legacy：元素 k 对应成交 k+1；与信号 t 差一日，为保证 3.11.7 逐位不变 |
| `next_open` | `to[t]`（t≤T-2）；t=T-1 为 NaN | 信号 t → 开盘 t+1 成交（信号日索引） |
| `next_close` | `to[t]`（t≤T-2）；t=T-1 为 NaN | 信号 t → 收盘 t+1 成交（信号日索引） |

- 启用 tradability 时，`effective` 已是执行时间轴；`next_open` 用 `to[t]`，`same_close` 保持 `to` 原样。
- **输出长度**：`same_close` legacy 长度 `T-1`（保持 `to` 原样）；`next_open` / `next_close` 长度 `T`（末位 NaN）。消费方须用 NaN 安全聚合（`nanmean`）；长度差异由 `turnover_index` 区分并在 docstring 写明。
- `alignment.turnover_index` 区分 `"trade_date"`（same_close legacy）与 `"signal_date"`（next_open/next_close）；`turnover_timing` 记录时点；`same_close` 的 notes 明写「元素 k 对应成交 k+1，与信号 t 差一日」。
- **拒绝**：对 same_close 也重排（破坏默认读数与默认工件 SHA，违反 D8/INV-10）；对所有模式保留成交日索引（next_open 的错位未修）。
- **证据**：RESEARCH F-4/F-8/F-9；`engine.py` L336-361。

### D6｜`same_close` 正名与价基披露

- `apply_tradability_with_diagnostics` 的 diagnostics 新增 `price_basis`：
  - `same_close` → `"high_low"`（买入 high、卖出 low）
  - `next_open` → `"open"`
- `TradabilityPolicy` docstring 与 skeleton 同步：`same_close` 是 legacy 同日最差价，不是 close 成交。
- `alignment.tradability_price_basis` 直接读取该 diagnostics：启用 tradability 时为 `"high_low"` / `"open"`，未启用为 `None`；metrics 自身的 `alignment.price_basis` 仍按收益矩阵（`"close"` / `"open"`）。
- **不改枚举值**（避免破坏 P-006/P-020/P-021 的测试与调用）；用 `price_basis` 让真实价基可见。
- **拒绝**：直接把 `same_close` 改名为 `same_day_worst_case`（破坏 API；且 P-044 的目标不是重命名）。

### D7｜结果 `alignment` 块（逐键）

`_evaluate_factor` 与 `_evaluate_factor_streaming` 的 `result` 增加：

```python
result["alignment"] = {
    "execution_timing": "next_open",        # 解析后的值
    "signal_time": "close_t",
    "execution_time": "open_t+1",
    "return_start": "open_t+1",
    "return_window": "open_t+1->open_t+2",
    "price_basis": "open",                  # metrics 价基：close | open
    "tradability_price_basis": "open",      # high_low | open | None（未启用）
    "turnover_timing": "open_t+1",
    "turnover_index": "signal_date",         # same_close legacy 为 "trade_date"
    "factor_availability": "before_close",   # None 时写 "unknown"
    "pit_status": "declared_ok",
    "consistent": True,                      # metrics 与 tradability 是否同口径
    "notes": "",
}
```

- `consistent` 判定：
  - 未启用 tradability：`tradability_price_basis=None`，metrics 与 turnover 同 timing → true；
  - 启用 tradability 且 `policy.execute_at == execution_timing` 且 `tradability_price_basis == price_basis` → true；
  - `same_close` 政策（high/low）与 close→close metrics → false（`price_basis="close"` vs `tradability_price_basis="high_low"`）；
  - `next_close` metrics + next_open tradability → **不允许**（见 §7）。
- `turnover_index` 独立披露：`same_close` 即使 `consistent=true` 也标 `"trade_date"`，提醒消费者元素 k 与信号 t 差一日。
- **拒绝**：把 alignment 放进 `tradability` 子块（未启用时不存在，消费方读不到）；只加一个标量字段（无法表达逐键/混合）。
- **证据**：RESEARCH F-9/F-10/F-14；P-044 验收 ④。

### D8｜版本与兼容

- 包版本 **3.11.7 → 3.12.0**（minor：新增 API、新增结果键、opt-in 路径行为变更）。
- 默认无 tradability 路径：`auto → same_close`，读数逐位不变；默认工件 SHA 不变。
- `same_close` 显式模式：可复现旧读数；用于历史对照。
- CHANGELOG 必须写明：① 默认路径的隐含假设与 `pit_status`；② 启用 tradability 后 metrics 自动切 next_open；③ `TradabilityPolicy` 默认变更；④ 旧测试迁移清单。

### D9｜数据入口：`open_prices`

- `FactorBacktestEngine.__init__(..., open_prices=None)`：shape `(n_dates, n_stocks)`；与 `close` 同轴同列。
- 优先级：`open_prices` > `tradability_inputs.open_` > 无。
- `PipelineBacktestRunner.__init__(..., open_prices=None)` 与 `run_parallel(..., open_prices=None)` 透传；worker 内构造 engine 时传入。
- `DataBridge` / `DataLoaderV3` **本批不改**；真实 open 面板由调用方或 P-047 的轻量 loader 提供。
- **拒绝**：本批改造 `DataBridge` 为多字段价格容器（触及外部包契约，超出 P-044 范围）。

### D10｜文档同步

- `EXECUTION_V3.9.0_VALIDATION_SKELETON.md` L412 改写。
- `TradabilityPolicy` / `TradabilitySpec` / `build_tradability_inputs` / `apply_tradability_with_diagnostics` docstring。
- `engine._compute_fwd_returns` / `_evaluate_factor` / `_evaluate_factor_streaming` docstring。
- CHANGELOG 3.12.0。

---

## 4. 接口定义

### 4.1 对齐收益构造

```python
def build_aligned_returns(
    close: np.ndarray,
    open_: Optional[np.ndarray],
    timing: str,
) -> Tuple[np.ndarray, Dict[str, Any]]:
    """构造 engine 指标族使用的 (T, N) 收益矩阵。

    Args:
        close: (T, N) 收盘价；next_open/next_close 下仅用于形状校验与 NaN
            对齐诊断，不参与收益计算。
        open_: (T, N) 开盘价；timing="next_open" 时必需。
        timing: "same_close" | "next_open" | "next_close"。

    Returns:
        (returns, meta)；meta 含 signal_time / execution_time / return_start /
        return_window / price_basis。

    Raises:
        ValueError: timing 非法。
        AlignmentUnavailableError: next_open 且 open_ 缺失或形状不符。
    """
```

### 4.2 Engine 签名（增量）

```python
class FactorBacktestEngine:
    def __init__(
        self,
        data_loader,
        config: Optional[Dict[str, Any]] = None,
        fwd_returns: Optional[np.ndarray] = None,
        tradability_inputs=None,
        tradability_plan=None,
        *,
        execution_timing: str = "auto",
        open_prices: Optional[np.ndarray] = None,
        factor_availability: Optional[str] = None,
        factor_lag_days: int = 0,
    ):
        ...
```

- `execution_timing` 与 `config["execution_timing"]` 二选一；显式参数优先，冲突抛 `ValueError`。
- `fwd_returns` 与**解析后** `execution_timing != "same_close"` 互斥（预计算收益无法表达 B1/C 的两端 NaN）；冲突抛 `ValueError`。
- `compute_fwd_returns()` 公开方法（现被 `fwd_returns_cache.py` L21 与 `parallel_runner._compute_fwd_for_group` L180-208 消费）仅在解析后 timing 为 `same_close` 时可用；非 A 口径下抛 `AlignmentUnavailableError`（A 口径预计算对 B1/C 无意义，静默返回会误导）。

### 4.3 结果 alignment（见 D7）

```python
@dataclass(frozen=True)
class AlignmentInfo:
    execution_timing: str
    signal_time: str
    execution_time: str
    return_start: str
    return_window: str
    price_basis: str
    tradability_price_basis: Optional[str]
    turnover_timing: str
    turnover_index: str          # "signal_date" | "trade_date"
    factor_availability: str
    pit_status: str
    consistent: bool
    notes: str = ""
```

### 4.4 Tradability 默认（增量）

```python
@dataclass(frozen=True)
class TradabilityPolicy:
    execute_at: str = "next_open"   # 变更；same_close 为 legacy
    t_plus_1: bool = True
    renormalize: bool = False
    eps: float = _EPS
    unknown_policy: str = "pass"
    mode: str = "full"
```

- `TradabilitySpec.build`：
  ```python
  policy = replace(self.policy, mode=resolved)   # 不再强制 execute_at
  if policy.mode == "execution_only_open" and policy.execute_at != "next_open":
      raise ValueError("execution_only_open 需要 execute_at='next_open'")
  ```

---

## 5. 替代方案

### 5.1 方案 A：立即把 B1 设为无条件默认（否决）

- 描述：所有 engine 调用默认 `next_open`，无 open 直接报错。
- 优点：口径最干净，PIT 最强。
- 缺点：默认 `DataBridge` 无 open；所有现有调用/测试会失败；open 覆盖率未验证（P-047）。
- 否决理由：E3 数据约束 + 未验证数据质量；会把 P1 交付变成数据迁移项目。

### 5.2 方案 B：维持 A + 只改文档（否决）

- 描述：默认不变，只在文档写「因子收盘前可得」。
- 优点：零风险、零改动。
- 缺点：PIT 不可检验；close-based 因子仍前视；P-044 验收 ① 未满足。
- 否决理由：评审 R-1 的核心就是「未披露 + 无契约」，只改文档不构成修复。

### 5.3 方案 C：B1 作为 `auto` 的生产路径 + A 兼容默认（选择）

- 描述：D1-D10。
- 优点：生产 opt-in 路径立即获得 B1；默认路径零破坏；PIT 可声明/可检验；可逆。
- 缺点：两套口径并存，需要 `alignment` 披露与测试。
- 选择理由：在数据约束下同时满足「可执行口径」与「兼容性」；把 B1 的默认切换留给 open 面板契约（U-1）。

### 5.4 方案 D：B2 open→close（否决）

- 描述：t+1 开盘买、同日收盘卖。
- 否决理由：违反两所 T+1（RESEARCH F-12）；增量仓位不可实现。

### 5.5 方案 E：C next_close 作为默认（否决）

- 描述：t+1 收盘成交，收益 t+1→t+2。
- 优点：只需 close，不依赖 open。
- 缺点：牺牲一日 alpha；比 B1 更保守；与库内 tradability 的 next_open 默认不一致。
- 否决理由：B1 更贴近可执行现实；C 保留为显式选项/敏感性。

---

## 6. 数据结构

### 6.1 AlignmentInfo

见 §4.3。序列化到 `result["alignment"]` 用 plain dict（JSON 友好）。

### 6.2 Timing 枚举常量

```python
EXECUTION_TIMINGS = ("same_close", "next_open", "next_close")
LEGACY_TIMING = "same_close"
DEFAULT_TIMING = "auto"
```

### 6.3 异常

```python
class AlignmentUnavailableError(ValueError):
    """请求 next_open 但缺少可用 open 面板。"""

class PITViolationError(ValueError):
    """factor_availability 与 execution_timing 违反 P1 契约。"""
```

---

## 7. 错误处理

| 场景 | 处理 | 用户可见信息 |
|------|------|------------|
| `timing` 非法 | `ValueError` | 列出合法枚举 |
| `next_open` 且无 open | `AlignmentUnavailableError` | 提示提供 `open_prices` 或启用 tradability |
| `factor_availability="close"` + `same_close` | `PITViolationError` | 说明「收盘信号不能以同一收盘成交」 |
| `fwd_returns` 参数 + 解析后 timing ≠ `same_close` | `ValueError` | 预计算收益仅支持 A |
| `compute_fwd_returns()` 在解析后 timing ≠ `same_close` 下调用 | `AlignmentUnavailableError` | 该方法的预计算仅适用 A 口径 |
| `next_close` + 启用 tradability | `ValueError` | tradability 不支持 next_close |
| `open_prices` 形状不符 | `ValueError` | 期望 `(n_dates, n_stocks)` |
| `same_close` + tradability 价基不一致 | 不抛错；`alignment.consistent=False` + warning log | 明确写出 high_low vs close |
| `factor_lag_days > 0` | `ValueError` | 本批不支持滞后声明；延后至 P-041 |

---

## 8. 不变式（Invariants）

1. **INV-1**：`execution_timing` 只能是 `same_close` / `next_open` / `next_close`；`auto` 解析后必须落到三者之一。
2. **INV-2**：P1 等式恒成立：`signal_time ≤ execution_time = return_start`。
3. **INV-3**：`same_close` 的收益矩阵与现行 `padding + fwd_ret` 逐位一致（旧读数可复现）。
4. **INV-4**：`next_open` 的收益矩阵不得使用任何 `close→close` 区间；配对必须是 `open[t+1]→open[t+2]`。
5. **INV-5**：`next_open` / `next_close` 的 `turnover` 时点与 `alignment.turnover_timing` 一致（信号日索引）；`same_close` 保留 legacy 成交日索引并在 `turnover_index="trade_date"` 披露；不得出现未标注的错位。
6. **INV-6**：`TradabilityPolicy` / `TradabilitySpec` / `build_tradability_inputs` 的默认 `execute_at` 均为 `next_open`；无静默覆盖。
7. **INV-7**：`same_close` 的 diagnostics `price_basis` 恒为 `high_low`；`next_open` 恒为 `open`。
8. **INV-8**：每个 `result` 必须含 `alignment` 块，且 13 个字段（含 `notes`）齐全；缺失即契约违规。
9. **INV-9**：零新增运行时依赖；`compute_ic_series` / `compute_ic_decay` / `compute_long_short_returns` 签名不变。
10. **INV-10**：默认无 tradability 路径的默认工件 SHA 与 3.11.7 逐位一致（含 `same_close` 的 returns 与 turnover）；opt-in 路径的读数变化必须有 before/after 快照。

---

## 9. 幻觉抑制审查（Step 4 Review）

### 9.1 设计基于已验证的调研结论

- [ ] 所有设计决策可追溯到 RESEARCH.md（D1→F-1/F-11/F-12/F-13；D4→F-5/F-6/F-7；D5→F-8/F-9；D7→F-14）
- [ ] 无未经验证的假设（open 覆盖率、真实数据差值已标 E1 待测）
- [ ] 无论证驱动的归因扭曲（未用真实标签选口径）

### 9.2 替代方案审查

- [ ] 至少列 2 个替代方案（§5 列 5 个）
- [ ] 每个替代方案有明确否决理由

### 9.3 职责边界审查

- [ ] 职责边界清晰（§2.3）
- [ ] 不越界吞并其他研究范式（DataBridge/P-047/P-041 均划出）

---

## 10. 对实施的输入

### 10.1 关键工程约束

- 新增 `backtest/alignment.py`（纯函数 + 异常 + 枚举），不依赖 pandas；输入 numpy。
- `engine.py` 只改 `__init__`、`_compute_fwd_returns`、`_evaluate_factor`、`_evaluate_factor_streaming`；不改 `_build_positions`。
- `tradability.py` 只改默认值、diagnostics、docstring；不改限价/停牌算法。
- `tradability_loader.py` 只改 L340 的 `replace` 与校验；不改面板读取。
- `tradability_inputs.py` 只改 L112 默认 + meta 键；不改构建算法。
- `pipeline_integration.py` / `parallel_runner.py` 只加 `open_prices` / `execution_timing` 透传；`parallel_runner` 的共享 fwd_returns 路径（`_compute_fwd_for_group` L180-208 → worker `fwd_returns=shared_fwd`）仅在解析后 timing=`same_close` 时启用，否则 worker 传 `fwd_returns=None` 由 engine 自算对齐收益；`fwd_returns_cache` 消费点（L21）同样受限。
- 测试优先用合成小面板（4×3 / 6×2）断言逐格值；真实数据 before/after 作为可选的 E2 工件。
- 版本 3.12.0 六锚点（pyproject / `__init__` / README / CHANGELOG / PROJECT_STATUS / 测试）按既有流程。

### 10.2 风险与缓解

| 风险 | 缓解 |
|------|------|
| 默认 A 路径读数被无意改变 | INV-3 + T044-1 + 旧 fixture 逐位对照 |
| open 面板缺失导致 B1 失败 | `auto` 回落 A；显式 next_open 抛清晰错误 |
| turnover 重新索引改变健康度/漂移 | before/after 均值/分段对照；`alignment.turnover_timing` 披露 |
| tradability 默认变更破坏旧测试 | 显式 `execute_at="same_close"` 迁移；CHANGELOG 列清单 |
| 结果新增键破坏严格断言 | 先加测试再改实现；`result.keys()` 断言更新 |
| `next_close` 与 tradability 混用 | 显式 `ValueError`，不静默 |
| 共享 fwd_returns 与 next_open 冲突 | worker 按 timing 条件传 `fwd_returns=None`；T044-14 守卫 |
| turnover 输出长度跨口径不一致（T-1 vs T） | D5 长度披露 + `turnover_index`；T044-5 长度断言 |

---

## 11. 未决项登记与决策矩阵

### 11.1 未决项登记

- **U-1 B1 何时成为无条件默认**
  - **判据**：`DataBridge`/轻量 loader 能稳定提供 open；P-047 真实 open 覆盖率 ≥ 门槛（建议 ≥0.99，与 tradability `min_coverage` 对齐）；默认切换后全量回归通过
  - **触发条件**：P-047 完成真实 probe 且 open 覆盖率达标；或 `DataBridge` 增加多字段价格入口
  - **当前倾向**：下一 minor（3.13.0）切换默认 B1；本批先落 `auto` 生产路径
  - **证据等级**：E3（无 open 入口）+ 待 E1（覆盖率）

- **U-2 因子可得时点的生产声明**
  - **判据**：每个生产因子能声明 `factor_availability`；`close` 类因子在 A 下被拒绝
  - **触发条件**：P-041 接入生产分类证据时；因子注册表建立时
  - **当前倾向**：本批只做 engine 校验与披露；因子侧声明由 P-041 落地
  - **证据等级**：E4

- **U-3 turnover 重新索引对健康度/漂移的影响**
  - **判据**：`turnover` 均值/分段在 A 下与旧实现差异可解释；health/drift 标签无意外翻转
  - **触发条件**：Step 9 真实/合成 before/after
  - **当前倾向**：同一 timing 下重新索引只改对齐、不改总换手；若标签翻转，登记并归因
  - **证据等级**：待 E1/E2

- **U-4 隔夜缺口读数的呈现**
  - **判据**：`gap_t` 聚合（均值/标准差/与因子暴露相关）可复现；在 next_open 下给出「LS 不可捕获」量化
  - **触发条件**：Step 9 首次实现
  - **当前倾向**：作为 `alignment` 同级键 `overnight_gap` 披露，不进入默认 ranking
  - **证据等级**：待 E1

- **U-5 `same_close` legacy 的保留期限**
  - **判据**：至少一个大版本内可复现旧读数；有下游依赖清单
  - **触发条件**：3.13 默认切 B1 时重审
  - **当前倾向**：保留至 4.0；文档标 legacy
  - **证据等级**：E4

- **U-6 `open_prices` 的来源与质量**
  - **判据**：来源（`E:\Ashare_data\market_data\stock_open` / Factor_Trading loader）确定；复权与 close 同口径
  - **触发条件**：Step 9 真实 probe；P-047 协议补正
  - **当前倾向**：优先复用 `TradabilityInputs.open_`；独立 loader 次之
  - **证据等级**：E3（文件存在）+ 待 E1

### 11.2 决策矩阵

不启动。D1/D4/D5 均为 Type-2（可逆：legacy 开关 + 配置），按 SPEC_PROCESS §11.2 不启用决策矩阵。

---

## 12. 测试计划（T044-1~T044-14）

| ID | 用例 | 预期 |
|----|------|------|
| T044-1 | `build_aligned_returns` 三种 timing 在 6×2 已知面板上的逐格值 | 与 §D2 表一致；两端 NaN 正确 |
| T044-2 | `auto` 解析：无输入→same_close；有 tradability→按 policy（默认 next_open；显式 same_close policy→same_close）；有 open_prices→next_open | `alignment.execution_timing` 正确 |
| T044-3 | 完美预测因子 `factor[t]=open[t+2]/open[t+1]−1` 在 next_open 下 IC≈1 | 证明配对正确；same_close 下不同 |
| T044-4 | `factor_availability="close"` + same_close | 抛 `PITViolationError`；next_open 通过 |
| T044-5 | turnover 映射：已知 positions 的 `to` 序列 | `same_close` 保持 `to` 原样（legacy 逐位，长度 T-1）；`next_open` 为 `to[t]`（信号日索引，长度 T、末位 NaN） |
| T044-6 | `TradabilityPolicy()` / `TradabilitySpec()` / `build_tradability_inputs(None)` | 三者 `execute_at=="next_open"`；`policy_defaulted=True` |
| T044-7 | `TradabilitySpec.build` 传 `same_close` | 不再被强制改写；`execution_only_open` 仍要求 next_open |
| T044-8 | diagnostics `price_basis` | same_close→high_low；next_open→open |
| T044-9 | `result` 每个因子含 `alignment` 13 字段 | 缺失即失败；混合口径 `consistent=False` |
| T044-10 | 1 日反转因子 A vs B1（合成 + 真实可选） | before/after IC 差值方向符合 J2 |
| T044-11 | 隔夜缺口 `gap_t` 聚合 | 最小聚合（mean / std / 与因子暴露的秩相关）可复现；结构按 U-4 在 Step 5 定形 |
| T044-12 | 旧读数复现 | `same_close` 模式与 3.11.7 fixture 逐位一致；全量回归 0 新增失败 |
| T044-13 | 文档同步机械校验：skeleton L412 与 `TradabilityPolicy` docstring | 均写明默认 `next_open`、`same_close` 为 legacy high/low（RESEARCH J6） |
| T044-14 | `compute_fwd_returns()` / 共享 fwd_returns 与 timing | timing=`same_close` 可用；非 A 口径抛 `AlignmentUnavailableError`；worker 条件传参（`fwd_returns=None`） |

## 13. Step 3 自查记录（2026-12-04）

> 自查范围：D1-D10 与 RESEARCH F-1~F-14 / U-1~U-6 的映射、接口可实现性、不变式自洽、与现有代码事实的一致性。

| # | 发现 | 处置 |
|---|------|------|
| S-1 | D1 `auto` 原写「有 tradability → next_open」，会忽略显式 `same_close` policy | 改为优先级：显式参数 > `policy.execute_at` > `open_prices` > `same_close` |
| S-2 | D5 原计划对 `same_close` 也重排 turnover，会破坏「默认读数逐位不变」 | 改为 `same_close` 保留 legacy 成交日索引 + `turnover_index="trade_date"`；仅 next_open/next_close 重排 |
| S-3 | `price_basis` 同时指 metrics 与 tradability，语义混淆 | 拆为 `price_basis`（metrics：close/open）与 `tradability_price_basis`（high_low/open/None） |
| S-4 | `factor_availability="lag"` 缺少与执行时点的可判定关系 | 本批移除 lag 语义；`lag_days>0` 抛 `ValueError`，延后 P-041（U-2） |
| S-5 | alignment 字段计数前后不一致（10 vs 实际 13） | 统一为 13 字段（含 `notes`），INV-8 / T044-9 同步 |

**结论**：**PASS_WITH_NOTES**（0×P1 / 0×P2 / 5×P3，全部就地修复）。设计基于 v1.1 verified RESEARCH；E1 仍空缺（U-1/U-4/U-6 待 Step 9）。版本保持 v1.0 draft，待 Step 4 异构复核。

---

## 14. Step 4 异构复核记录（2026-12-04）

> **复核者**：异构模型 pass（与 Step 3 产出不同基座），未参与 Step 3 写作。
> **复核范围**：全部 E3 锚点重抓（engine / tradability×3 / parallel_runner / factor_metrics / data_bridge）；RESEARCH（v1.1 verified）→ DESIGN 决策逐条追溯；INV / D / T 三层一致性；接口可实现性（对既有签名与调用面）；两个既有生产消费点专项核查（`fwd_returns_cache` L21 / `parallel_runner` L186-208）。

### 14.1 核验矩阵

| 项 | 方式 | 结果 |
|----|------|------|
| E3 锚点 | 重读源码 | engine L105 / L210-216 / L336-361、tradability L204-211 / L381-383 / L398-400 / L504-517、loader L226-231 / L340、inputs L110-112、factor_metrics turnover L294-297、data_bridge L95-108 全部命中，0 漂移 |
| 消费面 | Grep | `compute_fwd_returns` 消费点：`fwd_returns_cache.py` L21、`parallel_runner.py` L208、`experiment_p3_2_ab_comparison.py` L169、tests（F4-1 依据）；`_data_hash` 仅 cache.py 内部 + test_cache.py（不涉 P-044） |
| D2 数学 | 代数复核 | 三种 timing 的列映射与 `compute_ic_series` 的 `returns[:,t+1]` 约定一致；same_close 与现行 padding 逐位等价（INV-3 成立）；next_open/next_close 末两位信号无完整持有期，NaN 有意 |
| D5 turnover | 代数复核 | `to[k]` 成交在 k+1；next_open 映射 `to[t]` 对齐信号 t 成立；发现输出长度跨口径不一致（F4-2） |
| 一致性 | 通读 | alignment 13 字段（dict 与 dataclass 一致）；INV-1~10 与 D1-D10 自洽；§5 五个替代方案均有否决理由；U-1~U-6 四元块齐备 |

### 14.2 发现与处置（0×P1 / 1×P2 / 7×P3，全部就地修复）

| # | 级别 | 发现 | 处置 |
|---|------|------|------|
| F4-1 | **P2** | 共享 fwd_returns 集成缺口：`compute_fwd_returns()` 被 `fwd_returns_cache` L21 与 `parallel_runner._precompute_fwd_returns`（L186-208 → worker `fwd_returns=shared_fwd`）消费；timing≠same_close 时 A 口径预计算无效，`run_parallel(tradability_spec=...)` 既有路径会破 | §4.2 增 `compute_fwd_returns` 契约（非 A 抛 `AlignmentUnavailableError`）；§7 增错误行；§10.1 增 parallel_runner 条件传参约束；§10.2 增风险；新增 T044-14 |
| F4-2 | P3 | turnover 输出长度跨口径不一致（same_close T-1 legacy vs next_open/next_close T 末位 NaN）未显式说明 | D5 补长度披露；§10.2 增风险；T044-5 补长度断言 |
| F4-3 | P3 | §7 fwd_returns 行缺「解析后」限定，与 §4.2 不一致 | 已同步 |
| F4-4 | P3 | §4.1 docstring「校验/回退」的「回退」语义未定义 | 明确 close 在 next_open/next_close 下仅做形状校验与 NaN 诊断，不参与收益计算 |
| F4-5 | P3 | D1 优先级措辞「显式参数」可能被读成含 auto 自身 | 改为「显式非 auto 值」；T044-2 补显式 same_close policy 分支 |
| F4-6 | P3 | RESEARCH J6 要求四处口径一致「有机械校验」，测试计划缺文档同步用例 | 新增 T044-13（skeleton L412 + docstring 机械 grep） |
| F4-7 | P3 | T044-11 引用未定形的 `overnight_gap` | 注明最小聚合（mean/std/秩相关）与 U-4 / Step 5 定形路径 |
| F4-8 | P3 | D4 与 RESEARCH D5 倾向（必填/告警）的演化未留痕 | D4 补演化理由（显式必填破坏 P-020/P-021 调用面；默认变更后无静默 same_close，等价满足目标） |

### 14.3 结论

**PASS_WITH_FIXES**：0×P1 / 1×P2 / 7×P3，全部就地修复 → v1.0 → **v1.1 verified**。设计可进入 Step 5 IMPLEMENTATION；E1 空缺项（U-1 / U-4 / U-6 与 F4-1 的真实路径对照）留 Step 9。

> **勘误（v1.2，2026-12-04）**: 本节 §14.1 消费面行与 F4-1 行中引用的 `parallel_runner._precompute_fwd_returns` 已更正为 `_compute_fwd_for_group`（L180-208，调用点 L153）；历史记录按原文保留，勘误见 header。

---

**Review 签字**: _________ 日期: _________
