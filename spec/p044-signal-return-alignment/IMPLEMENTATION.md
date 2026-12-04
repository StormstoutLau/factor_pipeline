# P-044 实施 — 回测信号-收益对齐与成交政策一致性（IMPLEMENTATION）

---
id: p044-signal-return-alignment-IMPLEMENTATION
type: design
version: 1.1
status: verified
date: 2026-12-04
depends: [p044-signal-return-alignment-DESIGN, p044-signal-return-alignment-RESEARCH]
upstream: docs/PROGRESS.md P-044
---

> **Feature**: 以 `execution_timing` 为单一开关，落地 A（same_close）/ B1（next_open）/ C（next_close）三种信号-收益对齐；统一 tradability 三处默认；输出 13 字段 `alignment` 块。
> **创建日期**: 2026-12-04
> **状态**: verified（Step 5 自查 PASS_WITH_NOTES（5×P3 已处置）+ Step 6 异构复核 PASS_WITH_FIXES（0×P1 / 2×P2 / 6×P3 全部就地修复，见 §13））
> **Spec 步骤**: Step 5-6
> **基于设计**: [DESIGN.md](./DESIGN.md)（v1.2 verified；D1-D10 + INV-1~10 + T044-1~14；v1.2 为 Step 6 方法名勘误，见 §13 F6-8）
> **基于调研**: [RESEARCH.md](./RESEARCH.md)（v1.1 verified；F-1~F-14 + PIT P1-P6 + J1-J6）
> **批次档位**: **T1**（`backtest/` 运行时 + `tests/`）
> **包版本**: 3.11.7 → **3.12.0**（minor）

---

## 1. 实施概述

本批分三层落地：

1. **纯函数层**（新增 `backtest/alignment.py`）：`resolve_timing` / `build_aligned_returns` / `align_turnover` / `validate_pit` / `build_alignment_info`，不依赖 pandas，输入 numpy。
2. **引擎层**（`engine.py`）：`__init__` 解析 timing 与 open 数据入口；`_get_returns()` 按 timing 构造一次收益矩阵并缓存；`_evaluate_factor` / `_evaluate_factor_streaming` 消费该矩阵；turnover 按 timing 映射；结果追加 `alignment`。
3. **执行层**（`tradability*.py` / `pipeline_integration.py` / `parallel_runner.py`）：统一 `execute_at` 默认 `next_open`、删除强制覆盖、补 `price_basis` 诊断、透传 `open_prices` / `execution_timing`；`compute_fwd_returns` 与共享 fwd_returns 限定 A 口径。

**核心兼容承诺**：默认无 tradability 路径（`auto → same_close`）的 returns 与 turnover 逐位不变；所有新行为通过显式 `execution_timing` 或 tradability opt-in 触发。

---

## 2. 工程细节

### 2.1 技术栈

| 组件 | 技术 | 版本 | 验证状态 |
|------|------|------|---------|
| 语言 | Python | 3.9 声明 / CI 3.10-3.12 | ✅ E3 |
| 数组 | numpy | `>=1.22.0`（既有） | ✅ 零新增 |
| 面板 | pandas | `>=2.0.0`（既有） | ✅ 零新增 |
| 测试 | pytest | `>=7.0.0`（既有 dev） | ✅ |

### 2.2 依赖版本验证

本批**零新增运行时依赖**；不引入新库。新增模块只使用 numpy 的 `np.isfinite` / `np.full` / `np.errstate`，均为既有版本 API。因此无 PyPI 版本查询项，无待验证依赖。

### 2.3 文件结构

```
backtest/
├── alignment.py                 # 新增：纯函数 + 异常 + 枚举
├── engine.py                    # 改：__init__ / _compute_fwd_returns / _evaluate_factor / _evaluate_factor_streaming
├── tradability.py               # 改：默认值 / docstring / diagnostics price_basis
├── tradability_loader.py        # 改：删除强制 replace / 校验
├── tradability_inputs.py        # 改：policy 默认 + meta 键
├── pipeline_integration.py      # 改：__init__ / engine 构造透传
├── parallel_runner.py           # 改：worker args / 预计算条件 / run_parallel 签名
└── fwd_returns_cache.py         # 改：docstring 限定 A 口径（无逻辑变更）

tests/
└── test_p044_alignment.py       # 新增：T044-1~T044-14
```

---

## 3. 模块实施

### 3.1 `backtest/alignment.py`（新增）

#### 职责

把 DESIGN §3 D1-D7 的纯逻辑从 engine 中剥离，保证可单测、无 I/O、无 pandas。

#### 接口签名

```python
EXECUTION_TIMINGS = ("same_close", "next_open", "next_close")
LEGACY_TIMING = "same_close"
DEFAULT_TIMING = "auto"

class AlignmentUnavailableError(ValueError): ...
class PITViolationError(ValueError): ...

def resolve_timing(
    timing: str,
    *,
    tradability_policy=None,
    has_open: bool = False,
) -> str: ...

def build_aligned_returns(
    close: np.ndarray,
    open_: Optional[np.ndarray],
    timing: str,
) -> Tuple[np.ndarray, Dict[str, Any]]: ...

def align_turnover(
    turnover: np.ndarray,
    timing: str,
) -> Tuple[np.ndarray, str, str]: ...

def validate_pit(
    timing: str,
    factor_availability: Optional[str],
    factor_lag_days: int,
) -> str: ...

def build_alignment_info(
    timing: str,
    *,
    factor_availability: Optional[str],
    pit_status: str,
    tradability_timing: Optional[str] = None,
    tradability_price_basis: Optional[str] = None,
    turnover_index: str,
) -> Dict[str, Any]: ...
```

#### 实施要点

- `resolve_timing`：
  ```
  if timing != "auto": return timing（先校验枚举）
  if tradability_policy is not None: return tradability_policy.execute_at
  return "next_open" if has_open else "same_close"
  ```
- `build_aligned_returns`：按 DESIGN §D2 表构造；使用 `_safe_ratio(numer, denom)`：
  ```
  out = np.full(denom.shape, np.nan, dtype=float)
  valid = np.isfinite(numer) & np.isfinite(denom) & (np.abs(denom) > 1e-12)
  out[valid] = numer[valid] / denom[valid] - 1.0
  ```
  - same_close：`out[1:] = _safe_ratio(close[1:], close[:-1])`
  - next_open：`out[1:T-1] = _safe_ratio(open_[2:], open_[1:-1])`；`open_` 缺失/形状不符 → `AlignmentUnavailableError`
  - next_close：`out[1:T-1] = _safe_ratio(close[2:], close[1:-1])`
- `align_turnover`（返回三元组 `(aligned, turnover_index, turnover_timing)`）：
  - same_close → `(turnover.copy(), "trade_date", "close_t")`
  - next_open / next_close → `out = np.full(len(turnover)+1, np.nan); out[:-1] = turnover`；返回 `(out, "signal_date", "open_t+1" | "close_t+1")`
- `validate_pit`：按 DESIGN §D3 表；`factor_lag_days > 0` → `ValueError`；`(availability="close", timing="same_close")` → `PITViolationError`；返回 `pit_status`。
- `build_alignment_info`：返回 DESIGN §D7 的 13 字段 dict；`price_basis` 由 timing 决定（same_close/next_close→`"close"`，next_open→`"open"`）；`tradability_price_basis` 由调用方传入；`consistent`：
  ```
  consistent = (
      tradability_timing is None
      or (tradability_timing == timing and tradability_price_basis == price_basis)
  )
  ```
- `execution_time` / `return_start`：same_close→`close_t`；next_open→`open_t+1`；next_close→`close_t+1`；`return_window` 对应 `close_t->close_t+1` / `open_t+1->open_t+2` / `close_t+1->close_t+2`。

#### 低效操作排除

| 潜在低效 | 排除措施 |
|---------|---------|
| 逐 cell Python 循环构造收益 | 全向量化 `_safe_ratio` + 切片赋值 |
| 重复分配全尺寸 NaN 矩阵 | 每次 engine 只构造一次并缓存（§3.2） |
| 对 `open_` 为 None 仍做数组转换 | 先判空再 `np.asarray` |
| 每次 `build_alignment_info` 重复拼字符串 | 常量表 + 一次 dict 构造 |

### 3.2 `engine.py`（改）

#### 职责

解析 timing、持有 open 数据入口、构造并缓存对齐收益、按 timing 映射 turnover、输出 alignment。

#### 接口签名（增量）

```python
def __init__(
    self, data_loader, config=None, fwd_returns=None,
    tradability_inputs=None, tradability_plan=None, *,
    execution_timing: str = "auto",
    open_prices: Optional[np.ndarray] = None,
    factor_availability: Optional[str] = None,
    factor_lag_days: int = 0,
): ...
```

#### 实施要点

1. `__init__`（现 L64-138）：
   - `self._open = open_prices if open_prices is not None else getattr(tradability_inputs, "open_", None)`
   - `self._execution_timing = resolve_timing(execution_timing, tradability_policy=getattr(tradability_inputs, "policy", None), has_open=self._open is not None)`
   - `validate_pit(self._execution_timing, factor_availability, factor_lag_days)`
   - `open_prices` 形状校验 `(n_dates, n_stocks)`；`next_open` 且 `self._open is None` → `AlignmentUnavailableError`
   - `fwd_returns is not None and self._execution_timing != "same_close"` → `ValueError`
   - `self._returns_cache = None`
   - `self._alignment_static = {...}`（factor_availability / pit_status / tradability timing/price basis）
2. `_compute_fwd_returns`（现 L218-240）：
   - 保持 A 口径实现不变；
   - 开头加守卫：`if self._execution_timing != "same_close": raise AlignmentUnavailableError(...)`（公开方法 `compute_fwd_returns` L210-216 自动继承）。
3. 新增 `_get_returns()`：
   ```
   if self._returns_cache is None:
       if self._execution_timing == "same_close":
           fwd = self._compute_fwd_returns()          # (T-1, N)
           out = np.full((T, N), np.nan); out[1:] = fwd
       else:
           out, _ = build_aligned_returns(self._close, self._open, self._execution_timing)
       self._returns_cache = out
   return self._returns_cache
   ```
4. `_evaluate_factor`（L296-400）：
   - 删除 L308-318 的 `_compute_fwd_returns` + padding 段；
   - `returns = self._get_returns()`；`returns_t = returns.T`；
   - IC / decay / LS 全部改用 `returns_t`；
   - turnover：off 分支 `raw_to = compute_turnover(positions)`；tradability 分支 `raw_to = compute_turnover(effective)`（effective 已是执行时间轴）；两分支都过 `turnover, turnover_index, turnover_timing = align_turnover(raw_to, self._execution_timing)`；
   - `result["alignment"] = build_alignment_info(...)`（tradability 启用时传 `inputs.policy.execute_at` 与 `diagnostics["price_basis"]`）。
5. `_evaluate_factor_streaming`（L402 起）：同样改用 `_get_returns()`；分块 apply / state 推进逻辑不变，但**各 chunk 拼接后的 turnover 同样要过 `align_turnover`**（chunk 内 effective 已是执行时间轴；F6-1，Step 9 不得遗漏，否则流式路径违反 INV-5）。
6. `summary()` / `run()` 不改。
7. **overnight_gap（F6-2 定形）**：`timing == "next_open"` 且 open 可用时，`gap = _safe_ratio(open_[1:], close[:-1])`（形状 (T-1, N)，NaN 安全），输出**聚合标量** `result["overnight_gap"] = {"mean": float, "std": float, "rank_corr_ls": float}`；`rank_corr_ls` 为 gap 逐日截面均值序列与 `long_short_returns` 的 Spearman 秩相关（`scipy.stats.rankdata` 或等价 numpy 秩实现；任一序列有效值 < 3 → NaN）。same_close / next_close 不输出该键（无隔夜缺口前提）。

#### 低效操作排除

| 潜在低效 | 排除措施 |
|---------|---------|
| 每个因子重复构造 (T,N) 收益 | `self._returns_cache` 一次构造、全因子共享 |
| 同一 engine 内重复 `np.full` | 复用 cache；仅在 `None` 时分配 |
| streaming 路径重复整幅收益 | 与 `_evaluate_factor` 共享同一 cache |
| A 口径下多一次转置拷贝 | `returns.T` 是视图（C 顺序转置仍为视图），IC 内部按列切片 |

### 3.3 `tradability.py` / `tradability_loader.py` / `tradability_inputs.py`（改）

#### 实施要点

- `tradability.py` L204-211：`execute_at: str = "next_open"`；docstring L381-383 改写为「same_close=legacy high/low；next_open=open」。
- `tradability.py` L470-484：`diagnostics` 增 `"price_basis": "high_low" if policy.execute_at == "same_close" else "open"`。
- `tradability_loader.py` L340：`replace(self.policy, mode=resolved)`（删除 `execute_at="next_open"`）；随后校验 `mode=="execution_only_open" and policy.execute_at!="next_open"` → `ValueError`。
- `tradability_inputs.py` L110-112：
  ```
  policy_defaulted = policy is None
  policy = policy or TradabilityPolicy()
  ```
  meta（L420-435）增 `"policy_defaulted": policy_defaulted`、`"policy_execute_at": policy.execute_at`。

#### 低效操作排除

| 潜在低效 | 排除措施 |
|---------|---------|
| 每次 build 重新解析 policy | 只在入口一次 `replace` + 校验 |
| diagnostics 重复分支判断 | 一次 `price_basis` 变量复用 |

### 3.4 `pipeline_integration.py` / `parallel_runner.py` / `fwd_returns_cache.py`（改）

#### 实施要点

- `pipeline_integration.py` L46-55：`__init__` 增 `open_prices=None, execution_timing="auto", factor_availability=None, factor_lag_days=0`；入口把 DataFrame/ndarray 归一为 engine 需要的 `(n_dates, n_stocks)` ndarray；L147-152 engine 构造透传。
- `parallel_runner.py`：
  - `ParallelFactorRunner.__init__`（L104-113）增同名参数；
  - `run_parallel`（L297-317）增同名参数；
  - `_run_worker`（L34-83）args 增 `open_prices` / `execution_timing` / `factor_availability` / `factor_lag_days`；**公开口径统一**：runner 层 `open_prices` 为 `pd.DataFrame(index=dates, columns=stocks)` 或同向 ndarray `(n_dates, n_stocks)`；worker 用 `open_prices.loc[cd, cs].to_numpy()`（DataFrame）或 `np.ix_` 位置切片（ndarray），得到 engine 需要的 `(n_dates, n_stocks)`；
  - **args 契约变更（F6-5）**：`_run_worker` 元组由 6 元扩为 10 元；`tests/test_tradability_pipeline.py` L13 导入并在 L166/L172/L190 以 6 元组直接调用 `_run_worker`，需同步迁移；
  - `_compute_fwd_for_group`（L180-208）：保持 runner 级预计算不变；
  - **共享判定移到 worker 侧（F6-3）**：worker 构建 tradability 后先 `resolved = resolve_timing(execution_timing, tradability_policy=getattr(inputs, "policy", None), has_open=open_slice is not None)`，仅当 `resolved == "same_close"` 且形状匹配时传 `fwd_returns=shared_fwd`，否则传 `None`（engine 自算对齐收益）。禁止以 runner 级未解析参数（如 raw `"auto"`）判定——否则默认并行路径（auto + 无 spec）会丢失共享；
- `fwd_returns_cache.py` L21：docstring 明写「compute_fn 必须是 A 口径；B1/C 不走此缓存」；无逻辑变更（`compute_fwd_returns` 自身守卫）。

#### 低效操作排除

| 潜在低效 | 排除措施 |
|---------|---------|
| worker 内重复构造 open 全幅 | 仅在 worker 切片后转置，不复制全局 |
| B1 下仍预计算 A 口径 fwd | runner 级 `_compute_fwd_for_group` 为每组一次性成本；worker 判定非 A 后不使用共享 fwd（F6-3），不进入 per-factor 路径 |
| 每 worker 重复 build tradability | 沿用现有 spec/plan 分块逻辑，不改 |

### 3.5 文档（改）

- `EXECUTION_V3.9.0_VALIDATION_SKELETON.md` L412：改写为「same_close 为 legacy 同日最差价（high/low），生产默认 next_open」。
- `tradability.py` / `tradability_loader.py` / `tradability_inputs.py` docstring。
- `engine.py` 四个方法 docstring。
- `CHANGELOG.md` v3.12.0。

---

## 4. 接口实施

### 4.1 `resolve_timing`

```python
def resolve_timing(timing, *, tradability_policy=None, has_open=False) -> str:
    if timing not in (DEFAULT_TIMING,) + EXECUTION_TIMINGS:
        raise ValueError(...)
    if timing != DEFAULT_TIMING:
        return timing
    if tradability_policy is not None:
        return tradability_policy.execute_at
    return "next_open" if has_open else "same_close"
```

**回退点**：无 open 且无 tradability → `same_close`（A），由 `alignment.pit_status` 披露。

### 4.2 `build_aligned_returns`

签名见 §3.1。**回退点**：`next_open` 缺 open → `AlignmentUnavailableError`，不静默改 A；调用方若需 A 必须显式 `execution_timing="same_close"`。

### 4.3 `align_turnover`

签名见 §3.1。**回退点**：same_close 原样返回，保证 3.11.7 逐位；next_open/next_close 输出长度 T、末位 NaN。

### 4.4 `compute_fwd_returns`

```python
def compute_fwd_returns(self) -> np.ndarray:
    if self._execution_timing != "same_close":
        raise AlignmentUnavailableError("compute_fwd_returns 仅支持 same_close")
    return self._compute_fwd_returns()
```

**回退点**：需要 B1/C 时不要使用预计算/缓存路径，改用 engine 自算。

### 4.5 `TradabilityPolicy`

默认 `execute_at="next_open"`；`same_close` 保留。**回退点**：旧调用显式传 `TradabilityPolicy(execute_at="same_close")`。

### 4.6 `overnight_gap`

```python
def compute_overnight_gap(close: np.ndarray, open_: np.ndarray) -> np.ndarray:
    """gap = open[t+1]/close[t] - 1，形状 (T-1, N)，NaN 安全。"""

def summarize_overnight_gap(gap: np.ndarray, ls_returns: np.ndarray) -> Dict[str, float]:
    """返回 {"mean", "std", "rank_corr_ls"}；有效值不足 → NaN。"""
```

**回退点**：open 缺失或 timing ≠ next_open → 不输出该键（非错误）。

---

## 5. 兼容性

### 5.1 Python 版本

| 版本 | 支持 | 说明 |
|------|------|------|
| 3.10 / 3.11 / 3.12 | ✅ | CI 矩阵 |
| 3.9 | ⚠️ | `requires-python` 声明；未在 CI 测试 |

### 5.2 依赖兼容

零新增依赖；numpy/pandas 版本范围不变。`np.errstate` / `np.isfinite` / 切片赋值在 numpy>=1.22 均可用。

### 5.3 向后兼容

- 默认无 tradability：A 口径 returns/turnover 逐位不变；新增 `alignment` 键为加性变更。
- `TradabilityPolicy` 默认由 `same_close` 改 `next_open`：**行为变更**；旧测试/调用需显式 `same_close`。
- `TradabilitySpec.build` 不再强制 next_open：显式 `same_close` policy 现在生效（行为变更）。
- `compute_fwd_returns` 在非 A 下抛错：新增守卫，不影响默认 A 路径。
- `parallel_runner` / `pipeline_integration` 新增 keyword 参数，默认值保持旧行为。
- `tradability_inputs` meta 新增 `policy_defaulted` / `policy_execute_at` 两键（加性变更）：严格断言 meta 键集合的测试需同步。

---

## 6. 错误处理实施

| 场景（DESIGN §7） | 异常 | 代码位置 | 测试 |
|---|---|---|---|
| timing 非法 | `ValueError` | `alignment.resolve_timing` | T044-1/T044-2 |
| next_open 无 open | `AlignmentUnavailableError` | `alignment.build_aligned_returns` / `engine.__init__` | T044-2/T044-14 |
| `availability="close"` + same_close | `PITViolationError` | `alignment.validate_pit` / `engine.__init__` | T044-4 |
| `fwd_returns` + 解析后非 A | `ValueError` | `engine.__init__` | T044-14 |
| `compute_fwd_returns` 非 A | `AlignmentUnavailableError` | `engine.compute_fwd_returns` | T044-14 |
| next_close + tradability | `ValueError` | `engine.__init__` | T044-2/T044-9 |
| open 形状不符 | `ValueError` | `engine.__init__` | T044-14 |
| same_close + tradability 价基不一致 | 不抛错；`consistent=False` + warning | `engine._evaluate_factor` | T044-9 |
| `factor_lag_days > 0` | `ValueError` | `alignment.validate_pit` | T044-4 |

---

## 7. 不变式实施

| 不变式（DESIGN §8） | 实施位置 | 验证 |
|---|---|---|
| INV-1 timing 枚举 | `resolve_timing` + `engine.__init__` | T044-1/T044-2 |
| INV-2 P1 等式 | `build_alignment_info` | T044-9 |
| INV-3 same_close 逐位 | `build_aligned_returns` same_close 分支 | T044-1/T044-12 |
| INV-4 next_open 不用 close→close | `build_aligned_returns` next_open 分支 | T044-3 |
| INV-5 turnover 时点/索引 | `align_turnover` + alignment | T044-5 |
| INV-6 三处默认一致 | `tradability*.py` 三处 | T044-6 |
| INV-7 price_basis | `tradability.py` diagnostics + alignment | T044-8 |
| INV-8 alignment 13 字段 | `build_alignment_info` + engine result | T044-9 |
| INV-9 零新增依赖 / 签名不变 | 全批 | 依赖 diff / 签名测试 |
| INV-10 默认 SHA 不变 | A 路径 + legacy turnover | T044-12 |

---

## 8. 测试策略

### 8.1 单元测试（`tests/test_p044_alignment.py`）

| ID | 测试函数 | 断言 |
|----|---------|------|
| T044-1 | `test_build_aligned_returns_three_timings` | 6×2 面板逐格值 + 两端 NaN |
| T044-2 | `test_resolve_timing_matrix` | auto 三分支 + 显式 same_close policy |
| T044-3 | `test_next_open_ic_perfect_predictor` | IC≈1；same_close 下不同 |
| T044-4 | `test_pit_violation_and_lag` | close+same_close 抛错；lag>0 抛错 |
| T044-5 | `test_turnover_alignment_and_length` | same_close T-1 原样；next_open T 末位 NaN |
| T044-6 | `test_tradability_defaults_unified` | 三处 `next_open`；`policy_defaulted` |
| T044-7 | `test_spec_build_no_force_override` | 显式 same_close 保留；execution_only_open 校验 |
| T044-8 | `test_diagnostics_price_basis` | high_low / open |
| T044-9 | `test_alignment_block_13_fields` | 字段齐全；混合口径 consistent=False |
| T044-10 | `test_reversal_before_after` | 合成 1 日反转 A vs B1 差值方向 |
| T044-11 | `test_overnight_gap_aggregate` | `overnight_gap` 三聚合键有限/NaN 安全；same_close / next_close 不输出该键 |
| T044-12 | `test_legacy_same_close_repro` | fixture 逐位一致 |
| T044-13 | `test_docs_sync_next_open` | skeleton L412 + docstring 含 next_open / legacy |
| T044-14 | `test_shared_fwd_returns_guard` | compute_fwd_returns 非 A 抛错；worker 条件传参 |

### 8.2 集成测试

- `tests/test_tradability_pipeline.py`：默认 spec 路径 `next_open`；`run_parallel(tradability_spec=...)` 不因共享 fwd 报错；worker 结果含 alignment。
- `tests/test_tradability_p023.py`：流式路径与整幅路径在 same_close 下逐位一致；next_open 下 consistent=True。
- `tests/test_backtest/test_engine.py`：既有 A 口径断言全部保留；新增 alignment 键的加性断言。

### 8.3 红→绿计划（Step 9）

| 阶段 | 预期 |
|------|------|
| 红 | 新模块不存在 → `test_p044_alignment.py` ImportError；T044-6 默认断言失败（现值 same_close）；T044-14 `compute_fwd_returns` 未守卫 |
| 绿 | T044-1~14 全过；定向 tradability 测试 + engine 测试全过 |
| 回归 | 全量 0 新增失败（基线 P-036：2353 passed / 36 skipped / 0 failed） |

---

## 9. 幻觉抑制审查（Step 6 Review）

### 9.1 依赖版本验证

- [ ] 零新增依赖，无虚构库/函数
- [ ] numpy/pandas API 在声明版本内可用

### 9.2 接口签名验证

- [ ] §4 签名与 DESIGN §4 一致
- [ ] `build_aligned_returns` 的索引/形状可实现（T-2 切片）
- [ ] `parallel_runner` 的 open 切片方向可实现

### 9.3 实施与设计对齐

- [ ] 每个模块对应 DESIGN §3 的一个决策
- [ ] T044-1~14 覆盖 INV-1~10
- [ ] 无设计未覆盖的实施

### 9.4 低效操作排除

- [ ] 收益矩阵每 engine 只构造一次
- [ ] 无 per-factor 重复全幅计算
- [ ] 无多余 I/O

---

## 10. 实施步骤

### Step 1: 新建 `backtest/alignment.py`

- 内容：常量、异常、`resolve_timing` / `build_aligned_returns` / `align_turnover` / `validate_pit` / `build_alignment_info`。
- 测试：T044-1 / T044-3 / T044-5（纯函数先行）。

### Step 2: `engine.py` 接入

- 内容：`__init__` 新参数与解析；`_get_returns()`；`_compute_fwd_returns` 守卫；`_evaluate_factor` / streaming 改用 `_get_returns()`；turnover 映射；alignment 输出。
- 测试：T044-2 / T044-4 / T044-9 / T044-12 / T044-14。

### Step 3: tradability 三处默认统一

- 内容：`tradability.py` 默认 + price_basis；`tradability_loader.py` 删除强制 replace；`tradability_inputs.py` policy_defaulted。
- 测试：T044-6 / T044-7 / T044-8。

### Step 4: runner / pipeline 透传

- 内容：`pipeline_integration.py` / `parallel_runner.py` 新参数与条件 fwd；`fwd_returns_cache.py` docstring。
- 测试：集成测试 + T044-14。

### Step 5: 文档与版本

- 内容：skeleton L412、docstring、CHANGELOG 3.12.0、六锚点。
- 测试：T044-13。

### Step 6: 红→绿与全量回归

- 内容：先跑 T044 红；再实现；定向 tradability/engine；全量。
- 产物：`out/p044_before_after.md`（A vs B1 反转 + `overnight_gap` 聚合）+ 回归日志。

---

## 11. 版本锚点

| 锚点 | 位置 | 目标值 |
|------|------|--------|
| 包元数据 | `pyproject.toml` L7 | 3.12.0 |
| 包 `__version__` | `__init__.py` L58 | 3.12.0 |
| README | 版本徽章/标题 | 3.12.0 |
| CHANGELOG | 新增 v3.12.0 节 | 行为变更 4 条 |
| PROJECT_STATUS | §1/§2 | 3.12.0 |
| 测试 | 版本断言 | 3.12.0 |

---

## 12. Step 5 自查记录（2026-12-04）

> 自查范围：DESIGN v1.1 的 D1-D10 / INV-1~10 / T044-1~14 是否逐项落到文件与行号；接口签名是否可实现；低效排除是否非空；Step 4 P2（共享 fwd_returns）是否闭环。

| # | 发现 | 处置 |
|---|------|------|
| S-1 | `compute_fwd_returns` 守卫应放在 `_compute_fwd_returns`，否则公开方法绕过 | 已在 §3.2 / §4.4 明确守卫位置 |
| S-2 | Step 4 P2（共享 fwd_returns）在实施步骤中一度只写「透传」 | §3.4 / §10 Step 4 补 `_precompute_fwd_returns` 条件返回 None + worker 条件传参 + T044-14 |
| S-3 | `open_prices` 在 engine（dates×stocks）与 runner（price_data stocks×dates）方向不一致 | §3.4 统一公开口径，worker 用 `.loc[cd, cs]` / `np.ix_` 归一 |
| S-4 | `_evaluate_factor` 每因子重建 (T,N) 收益 | §3.2 增 `self._returns_cache`；§3.1 低效表列入 |
| S-5 | next_open/next_close 的 turnover 长度变为 T，旧消费方可能按 T-1 断言 | §3.2 / §4.3 显式长度说明；T044-5 加长度断言 |

**结论**：**PASS_WITH_NOTES**（0×P1 / 0×P2 / 5×P3，全部就地修复）。实施文档与 DESIGN v1.1 对齐；无新增依赖；待 Step 6 异构复核。

> 勘误（2026-12-04）：S-2 中的 `_precompute_fwd_returns` 应为 `_compute_fwd_for_group`（L180-208）；见 §13 F6-8。

---

## 13. Step 6 异构复核记录（2026-12-04）

> **复核者**：异构模型 pass（与 Step 5 产出不同基座），未参与 Step 5 写作。
> **复核范围**：全部实施锚点重抓（alignment 新增层 / engine 七点 / tradability 三处 / runner-pipeline / 兼容与消费面）；DESIGN v1.1 → IMPLEMENTATION 逐条追溯；INV / T044 / §10 步骤三层一致性；`_run_worker` 6 元 args 契约与既有测试调用面；两项历史承诺闭环核查（F4-1 共享 fwd_returns、T044-11 overnight_gap 定形）。

### 13.1 核验矩阵

| 项 | 方式 | 结果 |
|----|------|------|
| 行号锚点 | 重读源码 | parallel_runner L153 调用点 / L180-208 方法体、test_tradability_pipeline L13 导入 + L166/L172/L190 三处 6 元组调用、engine L210-216 / L296-400 / L431-475、tradability_inputs L420-498 全部命中；发现 §3.4 方法名漂移（F6-8） |
| D2 收益矩阵 | 代数复核 | 三口径列映射与 §3.1 alignment.py 函数签名一致；next_open/next_close 两端 NaN 与「共享 fwd_returns 仅 same_close」约束自洽（INV-3/INV-4 成立） |
| D5 turnover | 代数复核 | same_close legacy（T-1，trade_date）与 next_open/next_close（T，signal_date 末位 NaN）双轨在 §3.2-5 / §3.4 均落地；发现流式路径漏 `align_turnover`（F6-1）与双分支缺失（F6-4） |
| 消费面 | Grep | `compute_turnover` / `align_turnover` / `policy_defaulted` / `_run_worker` 调用点全数覆盖；test_cache_manager L196-198 head/tail 断言不受本批影响 |
| 承诺闭环 | 对照 | F4-1（共享 fwd_returns 条件传参）已闭环于 §3.4 + T044-14；T044-11 引用的 `overnight_gap` 在 Step 5 未定形（F6-2），本批复核定形 |

### 13.2 发现与处置（0×P1 / 2×P2 / 6×P3，全部就地修复）

| # | 级别 | 发现 | 处置 |
|---|------|------|------|
| F6-1 | **P2** | §3.2-5 原写「其余分块逻辑不变」，漏流式路径（engine L443+ enabled 分块）next_open 下拼接段 turnover 的 `align_turnover` 调用，违反 INV-5 | §3.2-5 补显式步骤：streaming 两模式 turnover 组装均过 `align_turnover` |
| F6-2 | **P2** | Step 4 复核承诺「overnight_gap 按 U-4 在 Step 5 定形」，Step 5 未定义 | 本批复核定形：新增 §3.2-7 + §4.6（`gap=_safe_ratio(open_[1:], close[:-1])`；聚合标量 mean/std/rank_corr_ls；`scipy.stats.rankdata`；有效值<3→NaN；仅 next_open 输出）；§8.1 T044-11 同步 |
| F6-3 | P3 | 共享 fwd_returns 判定原写 runner 级 `self._execution_timing == "same_close"`；raw `"auto"`（默认并行路径无 policy）会判为非 same_close 而丢失共享 | 改为 worker 侧 `resolve_timing` 解析后判定 |
| F6-4 | P3 | turnover 组装原只写 `compute_turnover(positions)`，漏 tradability 分支 `compute_turnover(effective)` | §3.2-5 补两分支 |
| F6-5 | P3 | `_run_worker` args 6→10 元契约变更未披露既有测试影响：test_tradability_pipeline L166/L172/L190 三处以 6 元组直接调用 | §3.4 补测试迁移注记 |
| F6-6 | P3 | tradability meta 新增 `policy_defaulted` / `policy_execute_at` 两键，下游若严格断言键集合会破 | §5.3 补加性变更披露 |
| F6-7 | P3 | `align_turnover` 返回元组顺序在 §3.1 与 §4.3 表述不一致 | 统一为 `(aligned, turnover_index, turnover_timing)` |
| F6-8 | P3 | §3.4 方法名漂移：实为 `_compute_fwd_for_group`（L180-208，调用点 L153），非 `_precompute_fwd_returns` | §3.4 更名；DESIGN §4.2 / §10.1 同步勘误（v1.2），其 §14 历史记录以勘误注记处理 |

**结论**：**PASS_WITH_FIXES**（0×P1 / 2×P2 / 6×P3，全部就地修复）。实施文档升级 **v1.1 verified**；兼容承诺（默认无 tradability 路径 returns/turnover 逐位不变）经 F6-3 / F6-5 复核后仍成立；待 Step 7 CHECKLIST。

---

**Review 签字**: _________ 日期: _________
