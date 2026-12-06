# 设计文档：P-047 运行时/内存/真实数据冒烟基线

---
id: p047-runtime-memory-smoke-baseline-DESIGN
type: design
version: 1.1
status: verified
date: 2026-12-06
depends: [p047-runtime-memory-smoke-baseline-RESEARCH]
upstream: null
---

> **Feature**: 收口架构评审 §9.1/§9.4 残余的 ③ 空 IC 静默 NaN、④ 并行内存复制/无 chunk、⑤ `n_dates<2` 无护栏、⑥ 真实数据 E2E 未跑；在 P-046 关闭 ① ② 后，按重定范围设计**最小生产改动 + 可复现证据工件**。
> **创建日期**: 2026-12-06
> **状态**: **verified**（Step 3 自查 PASS_WITH_NOTES 7×P3；Step 4 异构复核 **PASS_WITH_FIXES**：0×P1/3×P2/3×P3 就地修复，记录 §9.5）
> **Spec 步骤**: Step 3-4
> **基于调研**: [RESEARCH.md](./RESEARCH.md)（v1.1 verified）

---

## 1. 设计目标

1. **③ 可诊断、不告警**：空/全 NaN IC 的 `summary()` 不产生 `RuntimeWarning`；`mean_rank_ic` 为 `None`（JSON 安全）并新增 `ic_status`；正常路径数值逐位不变（INV-1/INV-2/INV-3）。
2. **⑤ 早失败**：`n_dates<2` 在 `FactorBacktestEngine.__init__` 显式 `ValueError`（含实际值与最小要求），不再落入 `negative dimensions` 或静默 NaN；空因子合法语义保留（INV-4/INV-5）。
3. **④ 可度量**：修复 `worker_args` 与 `_run_worker` 的元组不匹配（**Step 3 新发现 R-6，阻塞性**），建立单进程 + `n_workers=4` 内存基准工件与 opt-in 预算门禁；**不实施** chunk/共享内存优化（U-3）。
4. **⑥ 可复现**：轻量 loader 真实数据 E2E（2023 日频、ADV Top300），产出 `same_close` / `next_open` 双记录、输入 SHA、耗时与峰值内存工件（INV-10）。
5. **零发散**：零新依赖；版本 patch **3.14.1**（U-8）；不改 `data_bridge` 契约。

## 2. 设计依据

### 2.1 调研结论 → 设计决策

| 调研发现 | 设计决策 | 引用 |
|---|---|---|
| R-3：`summary()` 空/全 NaN IC → `np.nanmean` 告警 + NaN，无状态位 | **D1**：抽 `_summarize_ic()`；0 有效值 → `(None, "insufficient")`，**禁止对空切片调用 `nanmean`**；正常路径仍用 `np.nanmean` 保证逐位一致 | RESEARCH §3.1 / §4.1 |
| R-3 消费面：两处 `None` 消费点（verify_integration L243 在 try/except 内 → 因子级 crash 记入 crash_log；experiment L244 无包裹 → 真 TypeError）+ 一处键集白名单断言（test_tradability_pipeline L178-179，S6-1） | **D2**：三处同步（`None` 判空 + 白名单补 `ic_status`） | RESEARCH §8（R-5）；S4-6；S6-1 |
| R-5：`n_dates<2` 无护栏；T=0 负维度、T=1 静默 NaN | **D3**：`__init__` 读取 `n_dates` 后立即 `ValueError`；空因子（`factor_data={}`）且 `n_dates>=2` 仍返回 `{}` | RESEARCH §3.3 / §4.3 |
| R-4：worker 每任务携带完整 price/fwd；非 tradability 路径无 chunk | **D4**：仅建立基准工件（串行 + `n_workers=4`）+ opt-in 门禁；**不做** chunk/共享内存 | RESEARCH §3.2 / §4.2 / U-3 |
| R-4 环境约束：`_run_worker` 硬编码 `DataBridge`，默认解释器未装外部包 | **D5**：基准执行环境主/兜底二选一并写入工件（`loader` + `python_executable`）；环境准备命令固定 | RESEARCH §3.2（R-2）/ §3.5 / U-7 |
| **R-6（Step 3 新发现）**：`_run_group` 构造 **9 元** `worker_args`，`_run_worker` 解包 **10 元** → 并行路径必抛 `ValueError` | **D6**：`worker_args` 首元素补 `chunk`（因子名列表），恢复 P-044 的 10 元契约；仅此一行结构性修复 | §2.4 |
| §9.4：真实数据 E2E 未跑；需 loader/复权/单位/对齐协议 | **D7**：轻量 loader + `verify_runtime_real_probe.py`；`close×adj`、`amount` 千元→元、ADV Top300、`same_close`/`next_open` 双记录 | RESEARCH §3.5 / §3.6 / U-4 / U-5 |
| §3.5：桥路径经环境准备可行 | **D8**：⑥ **不**引入桥路径（避免双基线维护）；环境准备只服务 ④ 的 `data_bridge` 基准；一致性风险由 loader 披露承接 | RESEARCH §3.5（R-1 订正）/ U-4 |
| U-8：版本位 | **D9**：**3.14.1（patch）**；正常路径数值不变，`ic_status` 为加法键 | RESEARCH §5（U-8） |
| U-6：门禁强度 | **D4**：默认 `threshold=None`（仅工件）；显式 `--max-peak-mb` 才断言 | RESEARCH §5（U-6） |

### 2.2 相关契约与先例

| 来源 | 契约/先例 | 对本设计的影响 |
|---|---|---|
| P-044（v3.12.0） | `_run_worker` **10 元组**（`factor_names, factor_data, price_data, fwd_returns, config, spec, open_prices, execution_timing, factor_availability, factor_lag_days`）；测试直接以 10 元调用 | D6 以「补 `chunk`」对齐既有 10 元契约，**不**改 `_run_worker` 签名 |
| P-023（tradability 内存） | `scripts/verify_tradability_memory.py`：`tracemalloc` + `psutil` 可选 + 工件 schema；1475×5688 单进程峰值 618.6 MB | ④ 沿用测量口径与「缺失 psutil → null」惯例 |
| P-046 V-57 | 轻量 loader + 自建 harness 跑通真实数据链路（54–62 s/次） | ⑥ 复用 harness 结构，不复用其口径结论 |
| TD-1.2 / ADR-016 | 外仓 `Factor_Trading_v3_0` 子包化并声明 packages | ④ 的环境准备命令用本地 editable 安装；不改本仓依赖声明 |

### 2.3 职责边界

- **职责内**：`backtest/engine.py`（`_summarize_ic` + `n_dates` 护栏 + `summary()`）；`backtest/parallel_runner.py`（`worker_args` 元组修复一行）；新增两个证据脚本；新增一个测试文件；两处测试脚本 `None` 同步；版本八锚点 + CHANGELOG/README。
- **职责外**：并行内存优化（chunk / memmap / 共享内存 / initializer，**单列后续批次**）；`data_bridge` / `DataLoaderV3` 契约；真实数据 loader 产品化（仅脚本内 `_RealDL`）；`DEFAULT_MIN_DATES` 语义调整；P-046 S10-1~S10-4 披露项（后续批次承接）。

### 2.4 Step 3 新发现：`worker_args` 9 元 vs `_run_worker` 10 元（R-6，阻塞性）

- **代码事实**：
  - [`_run_group`](../../backtest/parallel_runner.py#L278-L283) 构造 `worker_args = ({本 chunk 因子}, price_data, fwd, config, spec, open_prices, timing, availability, lag)` → **9 元**。
  - [`_run_worker`](../../backtest/parallel_runner.py#L45-L47) 解包 `(factor_names, factor_data, price_data, fwd_returns, config, spec, open_prices, execution_timing, factor_availability, factor_lag_days)` → **10 元**。
  - 既有直接调用方共 **9 处语句 / 4 个测试文件**（S4-1）：[test_tradability_pipeline.py L174/L181/L200](../../tests/test_tradability_pipeline.py#L174)、[test_tradability_p022.py L473/L475/L486](../../tests/test_tradability_p022.py#L473)、[test_p044_alignment.py L579/L584](../../tests/test_p044_alignment.py#L579)、[test_tradability_p023.py L595](../../tests/test_tradability_p023.py#L595)——均按 **10 元**调用；仅 `_run_group` 未同步。
- **影响**：`ParallelFactorRunner.run()` → `_run_group` → `_run_with_processes`/`_run_serial` 的每次 `_run_worker(args)` 都会 `ValueError: not enough values to unpack (expected 10, got 9)`；`except Exception` 降级串行后再次失败 → **并行入口完全不可用**。既有 `test_p0_parallel.py` / `test_p022_parallel_serial_equal` 因 `pytest.importorskip("Factor_Trading_v3_0")` 整文件/整例跳过，缺陷长期未被发现。
- **裁定**：属 ④ 的**前置阻塞缺陷**，非内存优化。D6 在 `worker_args` 首元素补 `chunk`，并新增 T047-6（红）锁定 10 元契约。**不**改 `_run_worker` 签名（否则 P-044 五处测试与外部调用同步返工，收益更低）。

## 3. 架构设计

### 3.1 落点总览

```
backtest/engine.py
  ├─ _summarize_ic()                    ← D1（纯函数，空/全 NaN 无告警）
  ├─ FactorBacktestEngine.__init__      ← D3（n_dates<2 护栏，fwd 分配之前）
  └─ summary()                          ← D1（mean_rank_ic: float|None + ic_status）

backtest/parallel_runner.py
  └─ _run_group: worker_args 首元素补 chunk   ← D6（10 元契约）

scripts/verify_runtime_memory.py        ← D4/D5（④ 基准 + opt-in 门禁）
scripts/verify_runtime_real_probe.py    ← D7（⑥ 真实 E2E + 工件）

tests/test_p047_runtime_memory.py       ← T047-1~11
tests/verify_integration_real_data.py   ← D2（None 消费点）
tests/test_backtest/experiment_p3_2_ab_comparison.py ← D2
```

### 3.2 模块划分

| 模块 | 职责 | 输入 | 输出 | 依赖 |
|---|---|---|---|---|
| `engine.py` | 空 IC 摘要、`n_dates` 护栏 | `rank_ic_series` / loader | `mean_rank_ic=None`、`ic_status`、`ValueError` | `factor_metrics.MIN_VALID_PAIRS` |
| `parallel_runner.py` | worker 载荷契约修复 | 因子 chunks + 面板 | 10 元 `worker_args` | 无新增 |
| `scripts/verify_runtime_memory.py` | 载荷体积、串行/4-worker 内存、门禁 | 合成面板（scale/seed） | `out/p047_memory_bench.json` | `parallel_runner`、可选 `psutil`、可选 `DataBridge` |
| `scripts/verify_runtime_real_probe.py` | 真实日频 E2E 双口径 | `E:\Ashare_data` 日频面板 | `out/p047_real_probe.{json,md}` | numpy/pandas、engine、可选 `psutil` |
| `tests/test_p047_runtime_memory.py` | T047-1~11 红→绿 | 合成夹具/纯函数 | pytest | 无外部包 |

### 3.3 数据流

1. **③ 摘要**：`engine.run()` → `_evaluate_factor()` → `rank_ic_series` → `summary()` → `_summarize_ic()` → `(mean_rank_ic, ic_status)`。
2. **④ 基准**：
   - `make_synthetic(scale)` → `factors/price`（DataFrame，股票×日期）；
   - `build_worker_args()`（复用 `_split_factors`，10 元）→ `payload_stats()`（`pickle.dumps` 体积）；
   - `run_case(n_workers=1|4)` → `run_parallel()` → 采样父/子进程 RSS + `tracemalloc`（串行）；
   - `gate_decision()` → 工件 + 可选退出码 2。
3. **⑥ 真实 probe**：
   - `load_panels(root, window)`：`stock_close/stock_adj/stock_amount` 必需，`stock_open` 可选（缺失 → `next_open` 臂 skipped，S6-2）；
   - `build_panel()`：复权、单位、ADV Top300、20 日动量因子、`(dates, codes)` 对齐；
   - `_RealDL` → `FactorBacktestEngine`（`same_close` / `next_open` 两臂）→ `summary()`；
   - `compute_input_sha()` + 工件写入。

### 3.4 控制流

- ③⑤：构造引擎即护栏；`run()` 空因子早退逻辑不变。
- ④：`--payload-only` 只测体积（零外部依赖）；`--workers 1,4` 需 `loader=data_bridge|injected`；`--require-parallel` 在 loader 不可用时退出 3。
- ⑥：`--arm both|same_close|next_open`；缺 `stock_open.pkl` 时 `next_open` 记 `status="skipped"`，不中止主臂。

## 4. 接口定义

### 4.1 ③ `_summarize_ic` 与 `summary()`（D1）

```python
from .factor_metrics import MIN_VALID_PAIRS   # 3（单一真相源）


def _summarize_ic(ic: np.ndarray) -> Tuple[Optional[float], str]:
    """空/全 NaN IC 的安全摘要（不触发 RuntimeWarning）。

    Returns:
        (mean_rank_ic, ic_status)
        - 有效值 0 个 → (None, "insufficient")
        - 有效值 1~2 个 → (nanmean, "insufficient")
        - 有效值 >= MIN_VALID_PAIRS → (nanmean, "ok")
    """
    n_valid = int(np.count_nonzero(~np.isnan(ic))) if ic.size else 0
    if n_valid == 0:
        return None, "insufficient"
    mean_ic = float(np.nanmean(ic))          # 非空切片：与旧实现逐位一致
    return mean_ic, ("ok" if n_valid >= MIN_VALID_PAIRS else "insufficient")
```

`summary()` 内：

```python
ic = np.asarray(metrics['rank_ic_series'], dtype=float)
mean_ic, ic_status = _summarize_ic(ic)
summary[name]['mean_rank_ic'] = mean_ic
summary[name]['ic_status'] = ic_status
```

- 返回类型注解由 `Dict[str, Dict[str, float]]` 改为 `Dict[str, Dict[str, Any]]`（值是 `float | None | str`）。
- `rank_by_icir()` **不改**：仍只读 `rank_icir`（`compute_icir` 的 NaN 守卫由 `np.isnan` 处理）。

### 4.2 ⑤ `n_dates<2` 护栏（D3）

```python
self.dl = data_loader
self.n_dates = data_loader.n_dates
self.n_stocks = data_loader.n_stocks

if self.n_dates < 2:
    raise ValueError(
        f"FactorBacktestEngine 至少需要 2 个交易日"
        f"（前向收益需 n_dates-1>=1），实际 n_dates={self.n_dates}；"
        f"请检查数据加载器日期范围（data_bridge 的 DEFAULT_MIN_DATES "
        f"仅过滤因子，不过滤价格面板）"
    )
```

- **插入点**：`__init__` 读取 `n_dates` 之后、`factor_names` / `_close` / fwd 分配之前。
- **空因子不误伤**：条件只看 `n_dates`；`factor_data={}` 且 `n_dates>=2` 仍由 `run()` 返回 `{}`（T047-11 锁定）。
- **并行路径交互（对 RESEARCH R-7 的订正）**：`run()` 在 `_run_group` 之前先调 `_compute_fwd_for_group()`，后者构造引擎 → **护栏在父进程预计算阶段即触发，不发生 spawn**；仅「直接调用 `_run_worker`」或未来跳过预计算时，才会经 `except Exception` 降级串行再抛同错。本批不为并行路径增设第二处校验，保持单一真相源。

### 4.3 ④ `scripts/verify_runtime_memory.py`（D4/D5）

CLI：

| 参数 | 默认 | 语义 |
|---|---|---|
| `--out` | `out/p047_memory_bench.json` | 工件路径 |
| `--dates/--stocks/--factors` | `1475/5688/4` | 合成面板规模 |
| `--scale quick` | — | 覆盖为 `300/1000/4`（烟测）；工件记录实际规模 |
| `--seed` | 42 | 数据生成种子 |
| `--workers` | `1,4` | 对照臂 |
| `--loader` | `auto` | `auto`：`DataBridge` 可导入则 `data_bridge`，否则 `injected`；可强制 `data_bridge` / `injected` |
| `--require-parallel` | off | loader 不可用时退出 3（否则 `parallel.status="skipped"`） |
| `--max-peak-mb` | `None` | opt-in 门禁阈值（U-6）；给定则 `gate.pass = measured_mb <= threshold` |
| `--payload-only` | off | 只测 pickle 体积（零外部依赖，最快） |

纯函数（T047-10 直接测试）：

```python
def make_synthetic(n_dates, n_stocks, n_factors, seed=42) -> tuple[dict[str, pd.DataFrame], pd.DataFrame]
def build_worker_args(factors, price, fwd, n_workers, *, spec=None,
                      open_prices=None, timing="auto",
                      availability=None, lag=0) -> list[tuple]   # 10 元，复用 _split_factors
def payload_stats(worker_args) -> dict        # per_task_mb / total_mb / n_tasks / protocol=5
def extrapolate_mb(per_task_mb, base_shape, target_shape) -> float   # 按面板面积线性
def gate_decision(measured_mb, threshold_mb) -> dict   # threshold=None → pass=None
def run_case(factors, price, n_workers, out) -> dict   # run_parallel + RSS 采样
```

**执行环境（D5）**：

1. **主路径**：解释器可 `import Factor_Trading_v3_0`。环境准备命令（一次性、可逆）：
   ```powershell
   python -m pip install -e F:/Coding/Factor_Trading_v3.0 --no-deps
   # 回退：python -m pip uninstall -y factor-trading-v3
   ```
   或在 `F:/Coding/Factor_Trading_v3.0/.venv` 解释器下运行（需 `PYTHONPATH` 含本仓根；脚本自检依赖并在工件记录 `python_executable`）。
2. **兜底**：`--loader injected` — 脚本**模块顶层**在 `P047_INJECT_BRIDGE=1` 时注入最小 `Factor_Trading_v3_0.core.data_v3`（`DataLoaderV3.from_pandas_dataframes` → `_FakeDL` 同形对象）；spawn 子进程重导入主模块时同样生效。工件 `loader="injected"`，**不声称**生产等价，门禁读数仍有效（载荷结构一致）。
3. 自动检测：`importlib.util.find_spec("Factor_Trading_v3_0")`；结果、`python_executable`、`sys.version`、`platform` 全量写入工件。

测量口径：父进程 `psutil` RSS 采样（0.1 s）+ `Process.children(recursive=False)` 求和；串行臂另记 `tracemalloc` 峰值。无 `psutil` → RSS 字段 `null`，门禁 `pass=None` + `reason="psutil unavailable"`。

### 4.4 ⑥ `scripts/verify_runtime_real_probe.py`（D7）

CLI：

| 参数 | 默认 | 语义 |
|---|---|---|
| `--data-root` | `E:\Ashare_data` | 日频根（`market_data/` 下四面板） |
| `--start/--end` | `2023-01-01` / `2023-12-31` | 窗口 |
| `--top-n` | 300 | 每日 ADV 截面排名保留数 |
| `--factor` | `momentum_20` | `adj_close/adj_close.shift(20)-1` |
| `--arm` | `both` | `same_close` / `next_open` / `both` |
| `--out/--md` | `out/p047_real_probe.json` / `.md` | 工件 |

**协议（REVIEW §9.4.3 的简化子集，见第 8 条披露）**：

1. 价格：`adj_close = stock_close × stock_adj`；`adj_open = stock_open × stock_adj`。
2. 金额：`stock_amount` 为千元 → `×1e3` 得元；20 日滚动均值 ADV。
3. universe：每交易日按 ADV 截面降序取 Top300；窗外（非 universe）因子置 NaN。
4. 因子：`momentum_20 = adj_close / adj_close.shift(20) - 1`（真实价格推导，非外部因子文件）。
5. 对齐：因子/收益/价格共用同一 `(dates, codes)`（窗口内交集，升序）。
6. loader：`_RealDL`（`n_dates/n_stocks/factor_data/price_data['close']`，ndarray `(T,N)`）；工件 `loader="lightweight"`。
7. 两臂：`same_close`（不传 open）与 `next_open`（`open_prices=adj_open`）；后者要求 `stock_open.pkl`。

> **§9.4.3 简化披露（S4-4）**：原协议为 **2 因子**（20 日反转 `−ret` 与 20 日动量）+ 截面 zscore + 停牌/ST mask + 经 `TradabilitySpec(execute_at='next_open')` 跑 next_open；本设计收窄为**单因子** `momentum_20`、窗外 NaN、engine `execution_timing` 参数（不经 TradabilitySpec）。反转因子 next_open 衰减对照留后续批次；复权/单位/对齐/SHA/预算四要素不变。

纯函数（T047-8 直接测试）：

```python
def build_panel(close, open_, adj, amount, start, end, top_n=300) -> dict
def compute_input_sha(panel) -> str     # close/open/adj/amount 窗口 float64 tobytes + dates ISO + codes
def run_arm(panel, timing) -> dict      # engine + summary + elapsed + tracemalloc/RSS
def build_artifact(meta, panel, arms) -> dict
def render_md(artifact) -> str
```

**工件 schema**：

```json
{
  "meta": {"input_sha256": "...", "data_root": "...", "window": ["2023-01-01", "2023-12-31"],
           "universe": "adv_top300", "factor": "momentum_20", "loader": "lightweight",
           "python": "...", "platform": "...", "generated_at": "..."},
  "panel": {"n_dates": 242, "n_stocks": 5688, "factor_coverage": 0.05,
            "protocol": {"adj": "close*adj", "amount_scale": 1000.0,
                         "alignment": "dates_codes_intersection"}},
  "arms": {
    "same_close": {"status": "ok", "elapsed_s": 0.0, "tracemalloc_peak_mb": 0.0,
                   "rss_after_mb": 0.0, "summary": {"<factor>": {"mean_rank_ic": 0.0,
                   "ic_status": "ok", "rank_icir": 0.0, "hit_rate": 0.0, "spread": 0.0}},
                   "rank": ["<factor>"]},
    "next_open": {"status": "ok|skipped", "reason": null, "...": "同 same_close"}
  },
  "checks": {"summary_json_safe": true, "guard_triggered": false}
}
```

### 4.5 worker 载荷契约（D6）

`worker_args` 恢复 **10 元组**，顺序与 `_run_worker` 解包严格一致：

| 位置 | 元素 | 说明 |
|---|---|---|
| 0 | `chunk` | 本任务因子名列表（`_split_factors` 产出） |
| 1 | `{fn: factor_data[fn] for fn in chunk}` | 因子子集 |
| 2 | `price_data` | 完整价格面板（每任务复制，本批不改） |
| 3 | `fwd` | 完整 fwd 面板（每任务复制，本批不改） |
| 4 | `config` | 回测配置 |
| 5 | `spec` / `None` | tradability spec |
| 6 | `open_prices` / `None` | open 面板 |
| 7 | `execution_timing` | P-044 |
| 8 | `factor_availability` | PIT |
| 9 | `factor_lag_days` | 本批固定 0 |

## 5. 替代方案

### 5.1 ③ 摘要形态

| 方案 | 内容 | 裁决 |
|---|---|---|
| **A（选择）** | 0 有效值 → `None` + `ic_status="insufficient"`；正常路径 `nanmean` 逐位不变 | JSON 安全、可区分「无数据」；消费面仅两处测试脚本需同步（D2） |
| B | `NaN` + 状态键 | 与现状歧义相同；`json.dumps` 依赖 allow_nan，否决 |
| C | 省略 `mean_rank_ic` 键 | 破坏键存在性断言与下游 `.get` 习惯，否决 |
| D | 抛 `ValueError` | 破坏 `run()` 空因子语义（RESEARCH §4.1 B），否决 |

### 5.2 ④ 范围

| 方案 | 内容 | 裁决 |
|---|---|---|
| **A（选择）** | 基准工件 + opt-in 门禁；仅修 R-6 元组缺陷 | 先量化、后优化；风险最低 |
| B | 实施 chunk / memmap / 共享内存 | 跨进程契约复杂、回归风险高，单列后续批次，否决 |
| C | A + B | 超出本批体量，否决 |

### 5.3 ⑤ 护栏形态

| 方案 | 内容 | 裁决 |
|---|---|---|
| **A（选择）** | `ValueError`（含实际值与最小要求） | 早失败、可诊断（U-2） |
| B | warning + NaN 降级 | 静默 NaN 继续传播，否决 |
| C | 仅文档 | 未收口，否决 |

### 5.4 ⑥ 路径

| 方案 | 内容 | 裁决 |
|---|---|---|
| **A（选择）** | 轻量 loader + 双口径工件 | 零外部依赖、可复现；与生产桥的差异显式披露 |
| B | `data_bridge` 桥路径为默认 | 需环境准备且引入双基线维护，本批仅作为 ④ 的执行环境，否决为 ⑥ 默认 |
| C | A + B 双跑 | 基线维护成本 > 收益（U-4），本批不做 |

### 5.5 D6 修复方向

| 方案 | 内容 | 裁决 |
|---|---|---|
| **A（选择）** | `worker_args` 首元素补 `chunk` | 与 `_run_worker` 10 元及 P-044 既有 9 处调用一致（S4-1）；一行改动 |
| B | `_run_worker` 改回 9 元（删 `factor_names`，用 `list(factor_data)`） | 破坏 P-044 契约与 4 个测试文件 9 处调用（S4-1），返工面更大，否决 |

### 5.6 ④ 执行环境

| 方案 | 内容 | 裁决 |
|---|---|---|
| **A（选择）** | `data_bridge` 主路径（装包/外仓 venv）+ `injected` 兜底，工件记录 | 读数最贴近生产；失败仍可交付记忆证据 |
| B | 仅 `injected` | 零环境准备，但生产等价性弱，仅作兜底 |
| C | 仅 `data_bridge` | 环境不可用则 ④ 无法交付，否决 |

## 6. 数据结构

- **summary 因子块**（③ 后）：
  ```python
  {"rank_icir": float, "pearson_icir": float, "hit_rate": float, "spread": float,
   "mean_rank_ic": float | None, "ic_status": "ok" | "insufficient"}
  ```
- **内存基准工件**（④）：见 §4.3；关键字段 `meta.loader`、`payload.per_task_mb`、`cases[str(workers)].peak_rss_mb/_children_sum_mb`、`gate.pass`。
- **真实 probe 工件**（⑥）：见 §4.4；`meta.input_sha256` 为可复现锚点。

## 7. 错误处理

| 场景 | 处理 | 用户可见 |
|---|---|---|
| 空/全 NaN IC | `mean_rank_ic=None`、`ic_status="insufficient"` | 无告警；键可判 |
| 有效 IC 1~2 个 | `mean_rank_ic=float`、`ic_status="insufficient"` | `rank_icir` 仍 NaN（既有守卫） |
| `n_dates=0/1` | `ValueError`（实际值 + 最小 2） | 异常信息含 `n_dates=` |
| 空因子 + `n_dates>=2` | 不抛；`run()` 返回 `{}` | 既有 warning |
| `worker_args` 元组 | 10 元契约；T047-6 锁定 | 修复后并行可用 |
| ④ 无 `Factor_Trading_v3_0` 且未 `--require-parallel` | `parallel.status="skipped"` + 原因 | 工件可读 |
| ④ `--require-parallel` 且无 loader | 退出码 3 | stderr 提示环境准备命令 |
| ④ `psutil` 缺失 | RSS 字段 `null`；门禁 `pass=None` | `gate.reason` |
| ④ 门禁超阈值 | `gate.pass=False`，退出码 2 | stderr 打印 measured/threshold |
| ⑥ 缺 `stock_open.pkl` | `next_open.status="skipped"` | 工件 `reason`；主臂继续 |
| ⑥ 窗口/字段不足 | 显式 `SystemExit`（消息含缺失路径与最小要求） | 不产出伪造工件 |
| ⑥ 因子全 NaN（universe 过窄） | 照常运行；`ic_status` 暴露 | 工件可诊断 |

## 8. 不变式（Invariants）

1. **INV-1 正常路径逐位不变**：T=20 正常因子下 `summary()['mean_rank_ic'] == float(np.nanmean(rank_ic_series))`（逐位），既有标量键不变。
2. **INV-2 无空切片告警**：空/全 NaN IC 下 `summary()` 不产生 `RuntimeWarning`。
3. **INV-3 状态完备**：`ic_status ∈ {"ok","insufficient"}`；`insufficient` ⇔ 有效 IC 数 `< MIN_VALID_PAIRS`；有效数 0 ⇒ `mean_rank_ic is None`。
4. **INV-4 空因子语义保留**：`factor_data={}` 且 `n_dates>=2` ⇒ `run()=={}`，不抛。
5. **INV-5 护栏早失败**：`n_dates<2` ⇒ `ValueError`（含实际值与最小 2），且发生在 fwd 分配/IC 计算前。
6. **INV-6 worker 契约**：`worker_args` 长度 10；`[0]` 为 chunk 因子名列表，`[1]` 键集与之一致；每任务仍含完整 `price_data`/`fwd`（本批不改内存实现）。
7. **INV-7 串并行一致（条件性）**：`run_parallel` 与逐因子 `_run_worker` 的 summary 逐位一致；仅 `data_bridge` 可用环境可验证（落点：复跑 `test_p022_parallel_serial_equal`，非 T047 默认集）。
8. **INV-8 基准可复现（工件级）**：固定 seed/scale/protocol 下 `payload.per_task_mb` 稳定（复跑比对工件，非 pytest 断言）；工件记录 `python/platform/loader`。
9. **INV-9 门禁 opt-in**：`threshold=None ⇒ gate.pass is None`；给定阈值 ⇒ `pass = measured_mb <= threshold`。
10. **INV-10 真实工件可复现**：同输入 ⇒ 同 `input_sha256`；`same_close`/`next_open` 双键齐全（缺 open 时该臂 `skipped`）。
11. **INV-11 零新依赖 + 版本一致**：无新增运行时依赖（`psutil` 可选）；版本 3.14.1 八锚点一致。

## 9. 幻觉抑制审查（Step 3 自查）

### 9.1 设计基于已验证的调研结论

- [x] D1-D9 逐条可追溯至 RESEARCH §3/§4/§5（§2.1 映射表）
- [x] D6 为 Step 3 代码回读新增事实，附 6 处锚点与既有测试调用证据（§2.4）
- [x] 未采信未验证读数：④ 仅引用 E1 载荷体积与 P-023 单进程基线；不先验承诺 4-worker 峰值

### 9.2 替代方案审查

- [x] ③④⑤⑥ 各列否决方案与代价；D6 两方向均评（§5.5）
- [x] ④ 环境三选一（data_bridge / injected / 仅 data_bridge）均给理由（§5.6）

### 9.3 职责边界审查

- [x] 内存优化明确划出（§2.3）；`data_bridge` 契约不动；P-046 披露项不承接

### 9.4 Step 3 自查记录（PASS_WITH_NOTES，7×P3）

| # | 备注 | 处置 |
|---|---|---|
| SN-1 | RESEARCH T047-2「`summary()` T=1」与 D3 护栏冲突（T=1 构造即抛） | T047-2 改为直接测 `_summarize_ic(np.array([]))`；T=1 归 T047-4 |
| SN-2 | RESEARCH T047-9 标「红态可达」，但 `DEFAULT_MIN_DATES` 过滤逻辑已存在（应为守护） | §12 改「守护」并注明红态不可达 |
| SN-3 | R-6 为 RESEARCH 未覆盖的阻塞缺陷；U-3「不改实现」需限定 | §1/§2.4 明示「仅修元组，不做内存优化」；PROGRESS 同步 |
| SN-4 | ⑥ `next_open` 依赖 `stock_open.pkl`，缺文件时不能伪造 | §4.4/§7 定义 `status="skipped"` |
| SN-5 | `mean_rank_ic` 由 `float` 变为 `float|None`，两处测试消费点会崩 | D2 + T047-1 的 JSON 断言；IMPLEMENTATION 逐一核对 |
| SN-6 | ④ 全量 1475×5688 默认较重 | 提供 `--scale quick`；工件记录实际规模与外推口径 |
| SN-7 | 版本八锚点含测试文件中的预期字符串 | Step 9 按 §10.1 白名单更新（8/8，S4-5）；历史 `v3.14.0` 注释一律不改 |

### 9.5 Step 4 异构复核记录（2026-12-06，独立只读子代理）

- **异构声明**：Step 3 设计 DeepSeek-V4.1-Flash → 本步复核为独立只读子代理（GLM-5.3-Flash 主会话上下文承接，RULE-5 成立）。
- **复核方法**：① R-6 九元/十元逐元素数 + 既有调用面全仓 grep；② D1-D9 逐项回读代码锚点（engine / parallel_runner / data_bridge / factor_metrics / pyproject / verify_tradability_memory / verify_multifactor_multiyear / verify_capacity_impact）；③ 全仓 grep `mean_rank_ic` 消费面完备性；④ T047-1~11 红态逐例推演；⑤ U/T 映射与 PROGRESS 一致性；⑥ INV-1~11 可证伪排查。

#### 9.5.1 复核发现与处置（0×P1 / 3×P2 / 3×P3，全部就地修复）

| # | 级别 | 发现 | 处置 |
|---|---|---|---|
| S4-1 | P2 | §5.5 方案 B「5 处测试调用」数字错误；§2.4 锚点漏列文件 | 实为 **9 处语句 / 4 个测试文件**（test_tradability_pipeline L174/181/200、test_tradability_p022 L473/475/486、test_p044_alignment L579/584、test_tradability_p023 L595）；§2.4/§5.5 已订正（方向不变：A 优于 B） |
| S4-2 | P2 | T047-5 标「守护」与断言矛盾：断言含 `ic_status=="ok"`，旧实现 summary 无该键（engine L751-755）→ 整例必红 | 采「断言保留」方案：T047-5 改判**红**（保 INV-1 逐位断言 + 补 `ic_status=="ok"` 覆盖）；§12 红清单改 **9 红 / 2 守护** |
| S4-3 | P2 | INV-3 中间分支（有效 IC 1~2 个 → `(float, "insufficient")`）无测试落点 | T047-2 扩展：空序列 + 恰 2 个非 NaN 双断言（INV-3 全分支落点） |
| S4-4 | P3 | §4.4「沿用 §9.4.3」实为简化子集（原协议 2 因子反转+动量 / 截面 zscore / 停牌 ST mask / 经 TradabilitySpec） | §4.4 增简化披露（第 8 条）：单因子、窗外 NaN、engine timing；反转衰减对照留后续批次，四要素不变 |
| S4-5 | P3 | 版本八锚点未列明细；全仓 grep `3.14.0` 命中约 10 处历史注释不可盲改 | §10.1 列白名单（8 锚点含 verify_fix3_manual L21）；注明历史注释一律不改；SN-7 同步 |
| S4-6 | P3 | INV-7/8 无显式落点；D2 崩溃形态未区分 | INV-7/8 标注条件性/工件级；D2 注明 verify_integration 在 try/except 内（因子级 crash 入 crash_log）、experiment 无包裹（真 TypeError），同步结论不变 |

#### 9.5.2 锚点核验与红态推演结论

- **锚点核验通过**：R-6 属实（`_run_group` L278-283 逐元素 9、`_run_worker` L45-47 解包 10）；D2 两处消费点行号逐字命中；D3 并行交互订正成立（`run()` L185→L198→L201 顺序，`_compute_fwd_for_group` L250-252 父进程构造引擎，异常不进 L287-291 try）；data_bridge 过滤语义（L133-148 只过滤因子）、§9.4.3 四要素、P-023 惯例（psutil 可选 / tracemalloc / `_FakeDL`）均证实，**无幻觉**。
- **红态推演**：T047-1/2/3/4/6/7/8/10 红 + T047-5 红（S4-2）= **9 红**；T047-9/11 守护（`DEFAULT_MIN_DATES` 过滤与空因子语义均已存在，红态不可达）。
- **结论**：**PASS_WITH_FIXES** → **DESIGN v1.1 verified**，可进 Step 5（IMPLEMENTATION）。

## 10. 对实施的输入

### 10.1 关键工程约束

- **最小生产改动**：`engine.py` 3 处、`parallel_runner.py` 1 行；其余为脚本/测试/版本。
- **测试可离线**：T047-1~7/9/11 不依赖 `Factor_Trading_v3_0`；T047-6/7 直接调 `_run_group`（monkeypatch `_run_with_processes` 捕获 args），T047-9 monkeypatch `DataBridge._ensure_dataloader`。
- **纯函数优先**：`_summarize_ic`、`build_worker_args`、`payload_stats`、`extrapolate_mb`、`gate_decision`、`build_panel`、`compute_input_sha` 均可无 IO 单测。
- **真实运行 opt-in**：④ 4-worker 与 ⑥ 真实数据不在 pytest 默认集内；Step 9 手工执行并落 `out/` 工件（`out/` 不入库）。
- **`types.py` 遮蔽**：测试经 `out/p046_run_tests.py` 运行时注入运行，探针/脚本自行 `sys.path.insert(ROOT)`（+ `root.parent`）。（U-9 已废弃：更名后统一经 `python -m pytest`）
- **版本**：3.14.1 八锚点 + CHANGELOG 条目（patch：新增 `ic_status`、护栏、脚本；无默认数值变化）。**锚点白名单（S4-5）**：`pyproject.toml` L7 / `__init__.py` L58 / `config_v2.py` L371 / `reporting.py` L40 / `tests/test_fix3_version_unification.py` L35 / `tests/test_backtest/verify_fix3_manual.py` L21 / README v3.14.0 区块 / CHANGELOG v3.14.0 条目；全仓 grep `3.14.0` 另命中约 10 处历史注释（panels.py L34/L36/L723、spread.py L40、execution/config.py L7/L39-40、5 个测试文件节注释），**一律不改**。

### 10.2 风险与缓解

| 风险 | 缓解 |
|---|---|
| R-1 `None` 消费点遗漏 | 全仓 grep `mean_rank_ic`；D2 三处已知点同步（含 test_tradability_pipeline 键集白名单，S6-1）；T047-1 序列化断言 |
| R-2 D6 之后仍有其它 10 元契约漂移 | T047-6 锁结构；环境允许时跑 `test_p022_parallel_serial_equal` |
| R-3 ④ 全量峰值超本机内存 | `--scale quick` 先烟测；工件记录实测/外推，不伪称全量 |
| R-4 ⑥ 数据字段缺失/窗口不足 | U-10：记录实际窗口与缺失原因；缺 open 跳过该臂 |
| R-5 ⑤ 误伤空因子 | T047-11 显式锁定 `run()=={}` |
| R-6 版本锚点漏改 | Step 9 grep `3.14.0` 全仓 → 8/8；版本一致性测试兜底 |
| R-7 `psutil` 缺失致门禁不可判 | 工件 `null` + `gate.reason`；不阻塞交付 |

## 11. 未决项登记（四元块）

- **U-9 ④ 4-worker 执行环境（执行期裁决）**
  - **判据**：`import Factor_Trading_v3_0` 成功或 `--loader injected` 成功，且 `n_workers=4` 产出读数
  - **触发条件**：Step 9 首次运行基准
  - **当前倾向**：优先 `pip install -e ... --no-deps`；失败则 `injected` 并在工件披露
  - **证据等级**：待执行（包声明与 venv 导入已在 Step 2 证实）
- **U-10 真实数据实际窗口/字段**
  - **判据**：`market_data/stock_close|open|adj|amount` 可读且窗口 ≥200 交易日
  - **触发条件**：Step 9 真实 probe
  - **当前倾向**：按实际窗口记录；字段缺失即 `SystemExit`，不回填
  - **证据等级**：待执行（`E:\Ashare_data` 已在位）
- **U-11 门禁阈值**
  - **判据**：§9.4.3 预算 <2 GB
  - **触发条件**：Step 9 实测后
  - **当前倾向**：默认 `None`（仅工件）；建议以 `--max-peak-mb 2048` 复跑一次
  - **证据等级**：待实测

## 12. 测试矩阵（Step 9 红→绿）

> 「红」= 旧实现下必失败（缺函数/缺键/抛错类型不符/结构不符）；「守护」= 旧实现已通过，用于防回归。

| # | 用例 | 类型 | 达标断言 | 落点 |
|---|---|---|---|---|
| T047-1 | `summary()` 全 NaN IC（T=20） | 红 | 无 `RuntimeWarning`；`mean_rank_ic is None`；`ic_status=="insufficient"`；`json.dumps(summary)` 成功 | `tests/test_p047_runtime_memory.py` |
| T047-2 | `_summarize_ic` 空序列 + 部分有效（恰 2 个非 NaN，S4-3） | 红 | 空序列 → `(None, "insufficient")`；2 有效 → `(nanmean 值, "insufficient")` 且与 `np.nanmean` 逐位一致；均无告警（INV-3 全分支落点） | 同上 |
| T047-3 | `n_dates=0` | 红 | `ValueError`，消息含 `n_dates=0` 与「至少需要 2 个交易日」 | 同上 |
| T047-4 | `n_dates=1` | 红 | `ValueError`（同上） | 同上 |
| T047-5 | T=20 正常因子 | 红（S4-2：旧实现 summary 无 `ic_status` 键） | `mean_rank_ic == float(np.nanmean(rank_ic_series))`（逐位，INV-1）；`ic_status=="ok"`；无告警 | 同上 |
| T047-6 | `worker_args` 10 元契约 | 红（当前 9 元） | `len(args)==10`；`args[0]==chunk`；`args[1]` 键集 == chunk；`args[2] is price_data`；`args[3] is fwd` | 同上（monkeypatch `_run_with_processes`） |
| T047-7 | 非 tradability 路径 | 红（随 T047-6） | `args[5] is None`；chunk 数 == `min(n_workers, n_factors)`；因子子集无越界 | 同上 |
| T047-8 | ⑥ 纯函数/工件 schema | 红（脚本不存在） | `build_panel` 复权/单位/对齐正确；`compute_input_sha` 同输入同值；工件键齐全 | 同上（导入 `scripts/verify_runtime_real_probe.py`） |
| T047-9 | `DEFAULT_MIN_DATES=20` 兜底 | 守护 | 19 日因子被跳过、20 日保留；覆盖 `min_dates` 自定义；monkeypatch `_ensure_dataloader` | 同上 |
| T047-10 | ④ 纯函数/工件 schema | 红（脚本不存在） | `build_worker_args` 10 元；`payload_stats` 键齐全；`extrapolate_mb` 单调；`gate_decision(None)` → `pass is None` | 同上 |
| T047-11 | 空因子合法语义 | 守护 | `factor_data={}`、`n_dates=20` ⇒ `run()=={}`；`summary()=={}`；不抛 | 同上 |

**红/绿预期（S4-2 订正）**：必红 **9** 例——T047-1/2/3/4（`_summarize_ic` 不存在 / 无护栏）、T047-5（旧实现 summary 无 `ic_status` 键）、T047-6/7（9 元解包失败）、T047-8/10（脚本不存在）；守护 **2** 例——T047-9（`DEFAULT_MIN_DATES` 过滤已存在）、T047-11（空因子语义已存在）。T047-6/7 不依赖外部包（直接调 `_run_group`）。真实数据与 4-worker 读数作为 Step 9 手工工件，不进 pytest 默认集。

---

**Review 签字**: GLM-5.3-Flash（Step 4 异构复核 PASS_WITH_FIXES，0×P1/3×P2/3×P3） 日期: 2026-12-06
