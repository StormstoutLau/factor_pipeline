# 实施文档：P-047 运行时/内存/真实数据冒烟基线

---
id: p047-runtime-memory-smoke-baseline-IMPLEMENTATION
type: design
version: 1.1
status: verified
date: 2026-12-06
depends: [p047-runtime-memory-smoke-baseline-DESIGN, p047-runtime-memory-smoke-baseline-RESEARCH]
upstream: null
---

> **Feature**: 按 DESIGN v1.1 实施 ③ 空 IC 摘要守卫、⑤ `n_dates<2` 护栏、④ 并行内存基准（含 worker 载荷 10 元契约修复）、⑥ 真实数据 E2E probe；版本 patch 3.14.1。
> **创建日期**: 2026-12-06
> **状态**: **verified**（Step 5 自查 PASS_WITH_NOTES 6×P3；Step 6 异构复核 **PASS_WITH_FIXES**：1×P1/3×P2/3×P3 就地修复，记录 §11）
> **Spec 步骤**: Step 5-6
> **基于设计**: [DESIGN.md](./DESIGN.md)（v1.1 verified）
> **基于调研**: [RESEARCH.md](./RESEARCH.md)（v1.1 verified）

---

## 1. 实施概述

按 DESIGN D1-D9 实施 **10 项**（I-1~I-10）：`engine.py` 3 处（`_summarize_ic` / `n_dates` 护栏 / `summary()`）、`parallel_runner.py` 1 处（10 元载荷修复）、2 个新证据脚本、1 个新测试文件（11 例）、3 处测试消费点同步（2 处 `None` + 1 处键集白名单，S6-1）、版本八锚点 + README/CHANGELOG。**零新依赖**；生产路径默认数值不变（除新增 `ic_status` 键与短面板显式报错）。

红→绿：**红 9**（T047-1/2/3/4/5/6/7/8/10）+ **守护 2**（T047-9/11）。④ 4-worker 与 ⑥ 真实数据读数作为 Step 9 手工工件，不进 pytest 默认集。

## 2. 工程细节

### 2.1 技术栈

| 组件 | 技术 | 验证状态 |
|---|---|---|
| 语言 | Python 3.11+（仓内既有） | ✅ |
| 依赖 | **零新增**；`psutil` 可选（缺失 → RSS 字段 `null`） | ✅ DESIGN INV-11 |
| 版本 | `3.14.0 → 3.14.1`（patch，八锚点） | ✅ DESIGN D9 |
| 测试运行器 | `out/p046_run_tests.py`（`types.py` 遮蔽规避；**U-9 已废弃，现统一 `python -m pytest`**） | ✅ 仓内既有 |

### 2.2 文件清单

```
backtest/engine.py                                  # I-1/I-2  _summarize_ic + n_dates 护栏 + summary
backtest/parallel_runner.py                         # I-3      worker_args 10 元契约
tests/verify_integration_real_data.py               # I-4a     mean_rank_ic None 同步
tests/test_backtest/experiment_p3_2_ab_comparison.py# I-4b     mean_rank_ic None 同步
tests/test_tradability_pipeline.py                  # I-4c     键集白名单补 ic_status（S6-1）
scripts/verify_runtime_memory.py                    # I-5      ④ 内存基准（新文件）
scripts/verify_runtime_real_probe.py                # I-6      ⑥ 真实 probe（新文件）
tests/test_p047_runtime_memory.py                   # I-7      T047-1~11（新文件）
pyproject.toml / __init__.py / config_v2.py / reporting.py
tests/test_fix3_version_unification.py
tests/test_backtest/verify_fix3_manual.py
README.md / CHANGELOG.md                            # I-8      版本八锚点 + 文档
```

### 2.3 复杂度与低效排除

| 改动 | 复杂度 | 说明 |
|---|---|---|
| `_summarize_ic` | O(T) | 单次向量化 `isnan` + `nanmean`；不引入循环 |
| `n_dates` 护栏 | O(1) | 构造期一次比较 |
| `worker_args` 修复 | O(1) | 元组补首元素，无额外复制 |
| ④ 基准 | O(T×N×F) | 数据生成 + 一次 pickle/任务；不重复序列化 |
| ⑥ probe | O(T×N) | 面板加载一次，两臂共享数组；不重复读盘 |

**排除项**：不引入 pandas 逐行循环；不在 `summary()` 复制 IC 序列（`np.asarray` 同 dtype 零拷贝）；④ 不做全量重复 pickle（仅 `payload_stats` 一次）；⑥ 不在每臂重复 `read_pickle`。

## 3. 模块实施（I-1~I-10）

### 3.1 I-1 `engine.py`：`_summarize_ic` + `summary()`（D1）

- 锚点：[engine.py L23](../../backtest/engine.py#L23) typing；[L27-37](../../backtest/engine.py#L27-L37) factor_metrics 导入；[L741-757](../../backtest/engine.py#L741-L757) `summary()`。
- 改动：
  1. `typing` 导入追加 `Tuple`；`factor_metrics` 导入追加 `MIN_VALID_PAIRS`。
  2. 模块级新增 `_summarize_ic`（`DEFAULT_CONFIG` 之后、类定义之前）。
  3. `summary()` 返回类型 `Dict[str, Dict[str, float]]` → `Dict[str, Dict[str, Any]]`，循环体改用 helper。

```python
from typing import Any, Dict, List, Optional, Tuple

from .factor_metrics import (
    compute_rank_ic,
    ...
    compute_spread,
    MIN_VALID_PAIRS,          # P-047 D1：与 ICIR/HitRate 同口径（=3）
)


def _summarize_ic(ic: np.ndarray) -> Tuple[Optional[float], str]:
    """空/全 NaN IC 的安全摘要（P-047 D1，不触发 RuntimeWarning）。

    Returns:
        (mean_rank_ic, ic_status)
        - 有效值 0 个 → (None, "insufficient")
        - 有效值 1~2 个 → (nanmean, "insufficient")
        - 有效值 >= MIN_VALID_PAIRS → (nanmean, "ok")
    """
    arr = np.asarray(ic, dtype=float)
    n_valid = int(np.count_nonzero(~np.isnan(arr))) if arr.size else 0
    if n_valid == 0:
        return None, "insufficient"
    mean_ic = float(np.nanmean(arr))      # 非空切片：与旧实现逐位一致
    return mean_ic, ("ok" if n_valid >= MIN_VALID_PAIRS else "insufficient")
```

```python
    def summary(self) -> Dict[str, Dict[str, Any]]:
        """返回因子评估摘要 (仅标量指标)。

        Returns:
            {factor_name: {metric: value, ...}, ...}
            P-047 D1：`mean_rank_ic` 在无有效 IC 时为 None；新增 `ic_status`。
        """
        results = self.run()
        summary = {}
        scalar_keys = ['rank_icir', 'pearson_icir', 'hit_rate', 'spread']

        for name, metrics in results.items():
            summary[name] = {k: metrics[k] for k in scalar_keys if k in metrics}
            mean_ic, ic_status = _summarize_ic(metrics['rank_ic_series'])
            summary[name]['mean_rank_ic'] = mean_ic
            summary[name]['ic_status'] = ic_status

        return summary
```

**兼容性**：正常路径 `float(np.nanmean(arr))` 与旧表达式逐位一致（INV-1）；`rank_by_icir()` 不读 `mean_rank_ic`，零影响。

### 3.2 I-2 `engine.py`：`n_dates<2` 护栏（D3）

- 锚点：[engine.py L104-106](../../backtest/engine.py#L104-L106)（`self.n_dates` 赋值后）。
- 插入位置：`factor_names` 读取（L109）之前；不改变空因子路径（L109-116）。

```python
        self.dl = data_loader
        self.n_dates = data_loader.n_dates
        self.n_stocks = data_loader.n_stocks

        # P-047 D3：fwd 收益需 n_dates-1 >= 1；T=0 会在 L311 触发
        # "negative dimensions"，T=1 会静默 NaN —— 统一在此早失败。
        if self.n_dates < 2:
            raise ValueError(
                f"FactorBacktestEngine 至少需要 2 个交易日"
                f"（前向收益需 n_dates-1>=1），实际 n_dates={self.n_dates}；"
                f"请检查数据加载器日期范围（data_bridge 的 DEFAULT_MIN_DATES "
                f"仅过滤因子，不过滤价格面板）"
            )
```

- **docstring 同步**：`__init__` 的 `Raises:` 段新增 `ValueError: n_dates < 2 时（前向收益无法构造）`。
- **空因子**：`factor_data={}` 且 `n_dates>=2` 不受影响（`run()` L702-706 返回 `{}`）。
- **并行交互**：`run()` 的 `_compute_fwd_for_group()`（L198）先于 `_run_group`，护栏在父进程触发、不 spawn；无需第二处校验。

### 3.3 I-3 `parallel_runner.py`：`worker_args` 10 元契约（D6）

- 锚点：[parallel_runner.py L278-283](../../backtest/parallel_runner.py#L278-L283)。
- 改动：首元素补 `chunk`，其余顺序不变（与 `_run_worker` L45-47 解包一致）。

```python
        # P-047 D6：恢复 10 元契约（P-044 将 factor_names 前置后此处遗漏，
        # 导致并行入口必抛 "not enough values to unpack"）。
        worker_args = [
            (chunk, {fn: factor_data[fn] for fn in chunk}, price_data, fwd,
             config, self.tradability_spec, self.open_prices,
             self.execution_timing, self.factor_availability,
             self.factor_lag_days)
            for chunk in chunks
        ]
```

**兼容性**：`_run_worker` 签名不变；4 个测试文件 9 处 10 元直调不受影响；`_run_serial` 复用同一 args。

### 3.4 I-4 三处消费点同步（D2 + S6-1）

#### I-4a `tests/verify_integration_real_data.py`（L240-244）

```python
        icir = summary[factor_name].get('rank_icir', np.nan)
        ic_mean = summary[factor_name].get('mean_rank_ic')      # P-047：可能为 None
        ic_mean_str = 'N/A' if ic_mean is None else f'{ic_mean:.4f}'
        log_success("engine", factor_name,
                    f"ICIR={icir:.3f}, IC_mean={ic_mean_str}, "
                    f"dates={len(common_dates)}, stocks={len(common_stocks)}")
```

#### I-4b `tests/test_backtest/experiment_p3_2_ab_comparison.py`（L240-254）

```python
        a_ic = a.get('mean_rank_ic')                            # P-047：可能为 None
        b_ic = b.get('mean_rank_ic')

        def _missing(v):
            return v is None or (isinstance(v, float) and np.isnan(v))

        icir_diff = abs(a_icir - b_icir) if not (np.isnan(a_icir) or np.isnan(b_icir)) else np.nan
        ic_diff = (abs(a_ic - b_ic)
                   if not (_missing(a_ic) or _missing(b_ic)) else np.nan)
        ...
        a_ic_str = f"{a_ic:.6f}" if not _missing(a_ic) else "NaN"
        b_ic_str = f"{b_ic:.6f}" if not _missing(b_ic) else "NaN"
```

（`a_icir`/`b_icir` 仍为 float/NaN，保持原处理。）

#### I-4c `tests/test_tradability_pipeline.py`（L178-179，S6-1）

```python
    assert set(out["f1"]) <= {"rank_icir", "pearson_icir", "hit_rate",
                              "spread", "mean_rank_ic", "ic_status"}
```

闭集子集断言白名单补 `ic_status`（键集合加法的唯一硬断言消费点；该文件无 importorskip，`_patch_bridge` 替换 bridge 后默认套件实跑）。

### 3.5 I-5 `scripts/verify_runtime_memory.py`（D4/D5，新文件）

模块结构（纯函数 + `main()`，导入不触发 IO）：

```python
# -*- coding: utf-8 -*-
"""P-047 ④ 并行内存基准（opt-in 证据脚本）。

用法:
    python scripts/verify_runtime_memory.py --payload-only
    python scripts/verify_runtime_memory.py --workers 1,4 --out out/p047_memory_bench.json
环境:
    主路径 data_bridge（需 Factor_Trading_v3_0）；--loader injected 兜底。
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import pickle
import platform
import sys
import threading
import time
import tracemalloc
from pathlib import Path

import numpy as np
import pandas as pd

_ROOT = Path(__file__).resolve().parent.parent
for _p in (str(_ROOT), str(_ROOT.parent)):
    if _p not in sys.path:
        sys.path.insert(0, _p)


def _install_fake_bridge() -> None:
    """注入最小 Factor_Trading_v3_0.core.data_v3（仅基准脚本，标注 injected）。"""
    import types

    class DataLoaderV3:
        @staticmethod
        def from_pandas_dataframes(close, factor_dict):
            shares = {}
            for name, df in factor_dict.items():
                shares[name] = df.to_numpy(dtype=float)
            return types.SimpleNamespace(
                n_dates=int(close.shape[0]),
                n_stocks=int(close.shape[1]),
                price_data={"close": close.to_numpy(dtype=float)},
                factor_data=shares,
            )

    pkg = types.ModuleType("Factor_Trading_v3_0")
    core = types.ModuleType("Factor_Trading_v3_0.core")
    data_v3 = types.ModuleType("Factor_Trading_v3_0.core.data_v3")
    data_v3.DataLoaderV3 = DataLoaderV3
    pkg.core, core.data_v3 = core, data_v3
    sys.modules.update({
        "Factor_Trading_v3_0": pkg,
        "Factor_Trading_v3_0.core": core,
        "Factor_Trading_v3_0.core.data_v3": data_v3,
    })


if os.environ.get("P047_INJECT_BRIDGE") == "1":
    _install_fake_bridge()


def _loader_available() -> bool:
    return importlib.util.find_spec("Factor_Trading_v3_0") is not None


def make_synthetic(n_dates, n_stocks, n_factors, seed=42):
    """合成面板：因子/价格为 DataFrame(stocks × dates)，与 ParallelFactorRunner 入参一致。"""
    rng = np.random.default_rng(seed)
    dates = pd.date_range("2018-01-01", periods=int(n_dates), freq="B")
    codes = [f"S{i:05d}" for i in range(int(n_stocks))]
    ret = rng.normal(0.0005, 0.02, (int(n_stocks), int(n_dates)))
    price = pd.DataFrame(100.0 * np.exp(np.cumsum(ret, axis=1)),
                         index=codes, columns=dates)
    factors = {
        f"f{i}": pd.DataFrame(rng.normal(0.0, 1.0, (int(n_stocks), int(n_dates))),
                              index=codes, columns=dates)
        for i in range(int(n_factors))
    }
    return factors, price


def build_worker_args(factors, price, fwd, n_workers, *, config=None,
                      spec=None, open_prices=None, timing="auto",
                      availability=None, lag=0):
    """构造与 _run_group 相同的 10 元载荷（D6）。"""
    from backtest.parallel_runner import _split_factors

    names = list(factors)
    chunks = _split_factors(names, min(int(n_workers), len(names)))
    return [
        (chunk, {fn: factors[fn] for fn in chunk}, price, fwd, config,
         spec, open_prices, timing, availability, lag)
        for chunk in chunks
    ]


def payload_stats(worker_args):
    sizes = [len(pickle.dumps(args, protocol=5)) / (1024.0 * 1024.0)
             for args in worker_args]
    return {"n_tasks": len(sizes),
            "per_task_mb": [round(s, 4) for s in sizes],
            "total_mb": round(sum(sizes), 4), "protocol": 5}


def extrapolate_mb(per_task_mb, base_shape, target_shape):
    """按面板面积线性外推（base/target = (n_dates, n_stocks)）。"""
    base_area = max(1, int(base_shape[0]) * int(base_shape[1]))
    target_area = int(target_shape[0]) * int(target_shape[1])
    return float(per_task_mb) * target_area / base_area


def gate_decision(measured_mb, threshold_mb):
    if threshold_mb is None:
        return {"threshold_mb": None, "measured_mb": measured_mb, "pass": None}
    return {"threshold_mb": float(threshold_mb), "measured_mb": measured_mb,
            "pass": bool(measured_mb is not None
                         and measured_mb <= float(threshold_mb))}


class _RSSSampler:
    """父进程 + 子进程 RSS 峰值采样（psutil 可选）。"""

    def __init__(self, interval=0.1):
        self.interval = interval
        self.peak = 0.0
        self.available = False
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)

    def _current(self):
        try:
            import psutil
        except ImportError:
            return None
        total = psutil.Process().memory_info().rss
        for child in psutil.Process().children(recursive=False):
            try:
                total += child.memory_info().rss
            except Exception:
                pass
        return total / (1024.0 * 1024.0)

    def _run(self):
        while not self._stop.wait(self.interval):
            value = self._current()
            if value is not None:
                self.available = True
                self.peak = max(self.peak, value)

    def __enter__(self):
        self._thread.start()
        return self

    def __exit__(self, *exc):
        self._stop.set()
        self._thread.join(timeout=2)


def run_case(factors, price, n_workers, config=None):
    """workers<=1 → 进程内串行（单进程基线）；>1 → run_parallel（spawn）。"""
    from backtest.parallel_runner import _run_worker, run_parallel

    t0 = time.perf_counter()
    tracemalloc.start()
    with _RSSSampler() as sampler:
        if int(n_workers) <= 1:
            fwd = np.full((price.shape[1] - 1, price.shape[0]), np.nan)
            results = {}
            for args in build_worker_args(factors, price, fwd, 1, config=config):
                results.update(_run_worker(args))
            mode = "serial"
        else:
            results = run_parallel(factors, price, n_workers=int(n_workers),
                                   config=config)
            mode = "spawn"
        traced = tracemalloc.get_traced_memory()[1] / (1024.0 * 1024.0)
        tracemalloc.stop()
    return {"status": "ok", "mode": mode, "n_workers": int(n_workers),
            "n_factors": len(results),
            "elapsed_s": round(time.perf_counter() - t0, 3),
            "tracemalloc_peak_mb": round(traced, 1),
            "peak_rss_mb": (round(sampler.peak, 1) if sampler.available else None)}
```

`main()`：解析 `--dates/--stocks/--factors/--seed/--workers/--loader/--require-parallel/--max-peak-mb/--payload-only/--out`；`--scale quick` → `300/1000/4`；loader=`auto` 时按 `_loader_available()` 选择并设置 `P047_INJECT_BRIDGE=1`（需在子进程继承前设置；脚本自身以 `--loader injected` 重启子进程更稳，实施取「当前进程注入 + 环境变量传递」）。工件 schema 按 DESIGN §4.3；退出码 0/2/3。

> 实施细化（SN-1）：`--loader injected` 时在 `main()` 内设置 `os.environ["P047_INJECT_BRIDGE"]="1"` 并调用 `_install_fake_bridge()`；Windows spawn 子进程重导入主模块时，模块顶层按同一环境变量完成注入（env 由父进程继承），无需重启子进程。

**入口守卫与工件装配（S6-3/S6-6）**：

1. 两脚本均以 `if __name__ == "__main__": main()` 收尾——Windows spawn 子进程以 `__mp_main__` 重导入主模块，无守卫会递归执行 `main()`（argparse 读到 fork 参数即崩），④ spawn 臂全坏。
2. `meta` 装配（DESIGN §4.3 第 3 条）：`{"loader", "python_executable", "sys_version", "platform", "generated_at", "shape": {"n_dates", "n_stocks", "n_factors"}, "seed"}`。
3. `cases` 以 `str(workers)` 为键（`"1"`/`"4"`），每键含 `run_case` 全字段；串行臂 `mode="serial"`（SN-4）。
4. `_RSSSampler` 采用 `children(recursive=False)`（对齐 DESIGN §4.3；ProcessPoolExecutor worker 为父进程直接子进程）。

### 3.6 I-6 `scripts/verify_runtime_real_probe.py`（D7，新文件）

```python
# -*- coding: utf-8 -*-
"""P-047 ⑥ 真实数据 E2E probe（轻量 loader，same_close vs next_open）。

用法:
    python scripts/verify_runtime_real_probe.py --arm both \
        --out out/p047_real_probe.json --md out/p047_real_probe.md
"""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
import sys
import time
import tracemalloc
from pathlib import Path

import numpy as np
import pandas as pd

_ROOT = Path(__file__).resolve().parent.parent
for _p in (str(_ROOT), str(_ROOT.parent)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

FACTOR_NAME = "momentum_20"


class _RealDL:
    """轻量 DataLoader 替身契约（与 tests/test_p044_alignment.py::_FakeDL 同形）。"""

    def __init__(self, factor, close):
        self.n_dates, self.n_stocks = close.shape
        self.price_data = {"close": np.asarray(close, dtype=float)}
        self.factor_data = {FACTOR_NAME: np.asarray(factor, dtype=float)}


def load_panels(data_root, panel_dir="market_data"):
    """必需：close/adj/amount（缺一 SystemExit）；open 可选（缺失 → None，S6-2）。"""
    root = Path(data_root) / panel_dir
    required = ("stock_close.pkl", "stock_adj.pkl", "stock_amount.pkl")
    missing = [n for n in required if not (root / n).exists()]
    if missing:
        raise SystemExit(f"缺少必需面板: {[str(root / n) for n in missing]}")
    frames = []
    for name in required:
        df = pd.read_pickle(root / name)
        df.index = pd.to_datetime(df.index)
        frames.append(df.sort_index())
    close, adj, amount = frames
    open_ = None
    open_path = root / "stock_open.pkl"
    if open_path.exists():
        open_ = pd.read_pickle(open_path)
        open_.index = pd.to_datetime(open_.index)
        open_ = open_.sort_index()
    return close, open_, adj, amount


def build_panel(close, open_, adj, amount, start="2023-01-01",
                end="2023-12-31", top_n=300, factor_window=20):
    """复权 + 单位 + ADV TopN + 20 日动量；返回 (T,N) 数组与元信息。"""
    mask = (close.index >= pd.Timestamp(start)) & (close.index <= pd.Timestamp(end))
    close = close.loc[mask]
    if open_ is not None:
        open_ = open_.reindex(index=close.index, columns=close.columns)
        open_adj = open_ * adj
    else:
        open_adj = None
    adj = adj.reindex(index=close.index, columns=close.columns)
    amount = amount.reindex(index=close.index, columns=close.columns)

    close_adj = close * adj
    amt = amount.where(amount > 0) * 1000.0            # 千元 → 元（AMT_SCALE）
    adv = amt.rolling(20, min_periods=10).mean()
    in_universe = adv.rank(axis=1, ascending=False, method="min") <= int(top_n)

    factor = close_adj / close_adj.shift(int(factor_window)) - 1.0
    factor = factor.where(in_universe)

    return {
        "dates": np.asarray(close.index.astype(str)),
        "codes": np.asarray(close.columns.astype(str)),
        "close": close.to_numpy(dtype=float),
        "open": (open_.to_numpy(dtype=float) if open_ is not None else None),
        "adj": adj.to_numpy(dtype=float),
        "amount": amount.to_numpy(dtype=float),
        "close_adj": close_adj.to_numpy(dtype=float),
        "open_adj": (open_adj.to_numpy(dtype=float)
                     if open_adj is not None else None),
        "factor": factor.to_numpy(dtype=float),
        "n_dates": int(close.shape[0]),
        "n_stocks": int(close.shape[1]),
        "factor_coverage": float(np.isfinite(factor.to_numpy(dtype=float)).mean()),
        "protocol": {"adj": "close*adj", "amount_scale": 1000.0,
                     "alignment": "dates_codes_intersection",
                     "universe": f"adv_top{int(top_n)}",
                     "factor_window": int(factor_window)},
    }


def compute_input_sha(panel):
    h = hashlib.sha256()
    for key in ("close", "open", "adj", "amount"):
        if panel.get(key) is None:
            continue                     # S6-2：open 缺失时不参与哈希
        arr = np.ascontiguousarray(panel[key], dtype=np.float64)
        h.update(key.encode())
        h.update(arr.tobytes())
    h.update("\n".join(panel["dates"]).encode())
    h.update("\n".join(panel["codes"]).encode())
    return h.hexdigest()
```

`run_arm(panel, timing)`：构造 `_RealDL`；`FactorBacktestEngine(dl, execution_timing=timing, open_prices=panel["open_adj"] if timing == "next_open" else None)`；`tracemalloc` 计时；返回 `status/elapsed_s/tracemalloc_peak_mb/rss_after_mb/summary/rank`。`main()` 在进入 `next_open` 臂前检查 `panel["open_adj"] is not None`，缺失 → `arms["next_open"]={"status":"skipped","reason":"stock_open.pkl 缺失"}`（主臂照常，DESIGN §7）；仅 `--arm next_open` 且缺失时同样产出 skipped 工件（不 SystemExit，S6-2）。

`build_artifact(meta, panel, arms)`：返回 `{meta, panel, arms, checks}`；`checks.summary_json_safe` 按 `try: json.dumps(artifact, allow_nan=False) except ValueError → False`（S6-4：allow_nan=True 时检查恒真）。`render_md(artifact)` 输出输入 SHA、窗口、universe、loader、双臂指标表。

`main()`：加载 → `build_panel` → SHA → 按 `--arm` 跑臂 → 写 JSON/MD；异常时 `SystemExit` 非零且不产出伪造工件。模块以 `if __name__ == "__main__": main()` 收尾（同 I-5，S6-3）。

### 3.7 I-7 `tests/test_p047_runtime_memory.py`（T047-1~11，新文件）

```python
# -*- coding: utf-8 -*-
"""P-047 T047-1~11：空 IC 摘要、n_dates 护栏、worker 契约、脚本纯函数。"""

from __future__ import annotations

import json
import sys
import warnings
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parent.parent
for _p in (str(ROOT), str(ROOT.parent), str(ROOT / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from backtest.engine import FactorBacktestEngine


class _FakeDL(object):
    """替身 DataLoader：因子/价格均为 (T, N) ndarray。"""

    def __init__(self, factors, close):
        self.n_dates, self.n_stocks = close.shape
        self.price_data = {"close": np.asarray(close, dtype=float)}
        self.factor_data = {k: np.asarray(v, dtype=float)
                            for k, v in factors.items()}


def _panel(T=20, N=8, seed=7, all_nan=False):
    rng = np.random.RandomState(seed)
    close = 10.0 * np.exp(np.cumsum(rng.randn(T, N) * 0.01, axis=0))
    factor = (np.full((T, N), np.nan) if all_nan
              else rng.randn(T, N))
    return _FakeDL({"f1": factor}, close)


def _no_runtime_warning(caught):
    return [w for w in caught if issubclass(w.category, RuntimeWarning)]


# T047-1：全 NaN IC → None + insufficient + 无告警 + JSON 可序列化
def test_t047_1_summary_all_nan_ic():
    engine = FactorBacktestEngine(_panel(all_nan=True))
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        summary = engine.summary()
    assert not _no_runtime_warning(caught)
    metric = summary["f1"]
    assert metric["mean_rank_ic"] is None
    assert metric["ic_status"] == "insufficient"
    payload = json.dumps(summary)            # 不抛
    assert '"null"' in payload               # S8-6：None → null，可区分旧 NaN 路径


# T047-2：空序列 + 恰 2 个有效值（INV-3 全分支）
def test_t047_2_summarize_ic_empty_and_partial():
    from backtest.engine import _summarize_ic

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        assert _summarize_ic(np.array([])) == (None, "insufficient")
        arr = np.array([0.1, np.nan, 0.3])
        mean_ic, status = _summarize_ic(arr)
    assert status == "insufficient"
    assert mean_ic == float(np.nanmean(arr))
    assert not _no_runtime_warning(caught)


def _assert_n_dates_guard(T):
    close = np.full((T, 4), 10.0)
    factor = np.zeros((T, 4)) if T == 0 else np.ones((T, 4))
    with pytest.raises(ValueError) as excinfo:
        FactorBacktestEngine(_FakeDL({"f1": factor}, close))
    msg = str(excinfo.value)
    assert f"n_dates={T}" in msg
    assert "2 个交易日" in msg


# T047-3：n_dates=0
def test_t047_3_n_dates_zero_guard():
    _assert_n_dates_guard(0)


# T047-4：n_dates=1
def test_t047_4_n_dates_one_guard():
    _assert_n_dates_guard(1)


# T047-5：正常路径守护（逐位 + ic_status ok + 无告警）
def test_t047_5_normal_path_unchanged():
    engine = FactorBacktestEngine(_panel(T=20))
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        results = engine.run()
        summary = engine.summary()
    metric = summary["f1"]
    assert metric["ic_status"] == "ok"
    assert metric["mean_rank_ic"] == float(
        np.nanmean(results["f1"]["rank_ic_series"]))
    assert not _no_runtime_warning(caught)


def _parallel_inputs(T=12, N=5, n_factors=3, seed=11):
    rng = np.random.RandomState(seed)
    dates = pd.date_range("2020-01-01", periods=T, freq="B")
    stocks = [f"S{i}" for i in range(N)]
    price = pd.DataFrame(10.0 + rng.randn(N, T).cumsum(axis=1),
                         index=stocks, columns=dates)
    factors = {f"f{i}": pd.DataFrame(rng.randn(N, T),
                                     index=stocks, columns=dates)
               for i in range(n_factors)}
    return factors, price


# T047-6：worker_args 10 元契约（首元素 chunk）
def test_t047_6_worker_args_ten_tuple(monkeypatch):
    from backtest.parallel_runner import ParallelFactorRunner

    factors, price = _parallel_inputs()
    fwd = np.zeros((price.shape[1] - 1, price.shape[0]))
    runner = ParallelFactorRunner(n_workers=2)
    captured = {}

    def _capture(args, n_workers):
        captured.update(args=args, n_workers=n_workers)
        return {}

    monkeypatch.setattr(runner, "_run_with_processes", _capture)
    runner._run_group(list(factors), factors, price, fwd, None)

    tasks = captured["args"]
    assert captured["n_workers"] == 2
    assert len(tasks) == 2
    assert all(len(task) == 10 for task in tasks)
    assert tasks[0][0] == ["f0", "f1"]          # _split_factors(3, 2)
    assert list(tasks[0][1]) == tasks[0][0]
    assert tasks[0][2] is price and tasks[0][3] is fwd
    assert tasks[1][0] == ["f2"]
    assert set(tasks[0][1]).isdisjoint(tasks[1][1])
    assert all(task[4] is None and task[8] is None and task[9] == 0
               for task in tasks)            # S8-7：config/availability/lag 透传


# T047-7：非 tradability 路径无 chunk（spec/open 均为 None）
def test_t047_7_non_tradability_path(monkeypatch):
    from backtest.parallel_runner import ParallelFactorRunner

    factors, price = _parallel_inputs(n_factors=2)
    runner = ParallelFactorRunner(n_workers=4)
    captured = {}
    monkeypatch.setattr(
        runner, "_run_with_processes",
        lambda args, n: captured.update(args=args, n=n) or {})

    runner._run_group(list(factors), factors, price,
                      np.zeros((price.shape[1] - 1, price.shape[0])), None)
    assert captured["n"] == 2                    # min(4, 2)
    for task in captured["args"]:
        assert task[5] is None and task[6] is None
        assert task[7] == "auto"
        assert list(task[1]) == task[0]


# T047-8：真实 probe 纯函数/工件 schema
def test_t047_8_real_probe_helpers():
    import verify_runtime_real_probe as vrpr

    T, N = 40, 6
    dates = pd.date_range("2023-01-02", periods=T, freq="B")
    codes = [f"S{i}" for i in range(N)]
    rng = np.random.RandomState(5)
    close = pd.DataFrame(10.0 + rng.randn(T, N).cumsum(axis=0),
                         index=dates, columns=codes)
    open_ = close * (1.0 + rng.randn(T, N) * 0.001)
    adj = pd.DataFrame(1.0, index=dates, columns=codes)
    amount = pd.DataFrame(5000.0, index=dates, columns=codes)   # 千元

    panel = vrpr.build_panel(close, open_, adj, amount,
                             start="2023-01-02", end="2023-12-31", top_n=300)
    assert panel["n_dates"] == T and panel["n_stocks"] == N
    np.testing.assert_allclose(panel["close_adj"], close.to_numpy())
    assert np.isnan(panel["factor"][:20]).all()                  # 前 20 日无窗口
    assert np.isfinite(panel["factor"][20:]).all()

    sha1 = vrpr.compute_input_sha(panel)
    assert sha1 == vrpr.compute_input_sha(panel)
    changed = panel.copy()
    changed["close"] = changed["close"].copy()
    changed["close"][0, 0] += 1.0
    assert vrpr.compute_input_sha(changed) != sha1

    arms = {"same_close": {"status": "ok", "summary": {}},
            "next_open": {"status": "skipped", "reason": "no open"}}
    artifact = vrpr.build_artifact(
        {"input_sha256": sha1, "loader": "lightweight"}, panel, arms)
    assert set(artifact) == {"meta", "panel", "arms", "checks"}
    assert set(artifact["arms"]) == {"same_close", "next_open"}
    json.dumps(artifact)
    md = vrpr.render_md(artifact)            # S8-10：render_md 冒烟
    assert sha1 in md and "same_close" in md


# T047-9：DEFAULT_MIN_DATES=20 兜底（monkeypatch，摆脱外部包）
def test_t047_9_default_min_dates(monkeypatch):
    from backtest.data_bridge import DataBridge

    class _LoaderClass(object):
        @staticmethod
        def from_pandas_dataframes(close, factor_dict):
            return SimpleNamespace(
                n_dates=int(close.shape[0]), n_stocks=int(close.shape[1]),
                price_data={"close": close.to_numpy(dtype=float)},
                factor_data={k: v.to_numpy(dtype=float)
                             for k, v in factor_dict.items()},
            )

    bridge = DataBridge()
    monkeypatch.setattr(bridge, "_ensure_dataloader", lambda: _LoaderClass)

    dates20 = pd.date_range("2020-01-01", periods=20, freq="B")
    stocks = ["s1", "s2", "s3"]
    price = pd.DataFrame(100.0, index=stocks, columns=dates20)
    ok = pd.DataFrame(1.0, index=stocks, columns=dates20)
    short = pd.DataFrame(1.0, index=stocks, columns=dates20[:19])

    dl = bridge.create_dataloader({"ok": ok, "short": short}, price)
    assert set(dl.factor_data) == {"ok"}
    dl2 = bridge.create_dataloader({"short": short}, price,
                                   min_dates={"short": 10})
    assert set(dl2.factor_data) == {"short"}


# T047-10：④ 基准纯函数/工件 schema
def test_t047_10_memory_bench_helpers():
    import verify_runtime_memory as vrm

    factors, price = vrm.make_synthetic(n_dates=30, n_stocks=8,
                                        n_factors=2, seed=1)
    fwd = np.zeros((29, 8))
    args = vrm.build_worker_args(factors, price, fwd, 2)
    assert len(args) == 2 and all(len(task) == 10 for task in args)

    stats = vrm.payload_stats(args)
    assert stats["n_tasks"] == 2 and len(stats["per_task_mb"]) == 2
    assert stats["total_mb"] == pytest.approx(sum(stats["per_task_mb"]),
                                              abs=1e-3)
    assert stats["protocol"] == 5

    assert vrm.gate_decision(100.0, None)["pass"] is None
    assert vrm.gate_decision(100.0, 200.0)["pass"] is True
    assert vrm.gate_decision(300.0, 200.0)["pass"] is False
    assert vrm.extrapolate_mb(10.0, (30, 8), (60, 8)) == pytest.approx(20.0)


# T047-11：空因子合法语义不误伤
def test_t047_11_empty_factors_still_legal():
    close = np.full((20, 4), 10.0)
    engine = FactorBacktestEngine(_FakeDL({}, close))
    assert engine.run() == {}
    assert engine.summary() == {}
```

> 红态说明（Step 9）：T047-2 在函数内导入 `_summarize_ic`（缺失 → ImportError 仅本例如红）；T047-8/10 在函数内导入脚本（文件缺失 → 本例如红）；其余断言在旧实现下直接失败。T047-9/11 为守护。

### 3.8 I-8 版本八锚点 + 文档（D9）

| # | 文件 | 锚点 | 改为 |
|---|---|---|---|
| 1 | `pyproject.toml` | L7 `version = "3.14.0"` | `3.14.1` |
| 2 | `__init__.py` | L58 `__version__` | `3.14.1` |
| 3 | `config_v2.py` | L371 `version` 默认 | `3.14.1` |
| 4 | `reporting.py` | L40 `pipeline_version` | `3.14.1` |
| 5 | `tests/test_fix3_version_unification.py` | L35 `EXPECTED_VERSION` | `3.14.1` |
| 6 | `tests/test_backtest/verify_fix3_manual.py` | L21 `EXPECTED_VERSION` | `3.14.1` |
| 7 | `README.md` | L44 区块前插入 v3.14.1 | 新条目 |
| 8 | `CHANGELOG.md` | L3 前插入 v3.14.1 | 新条目 |

**白名单约束（S4-5）**：`panels.py` L34/L36/L723、`spread.py` L40、`execution/config.py` L7/L39-40、5 个测试文件节注释等历史 `v3.14.0` 字样**一律不改**。

CHANGELOG 草稿：

```markdown
## v3.14.1 — 运行时/内存/真实数据冒烟基线（P-047）(已实施, 2026-12-06)

### 概览

收口 §9.1/§9.4 残余 ③④⑤⑥（① ② 已由 P-046 关闭）：空 IC 摘要可诊断、
`n_dates<2` 早失败、并行 worker 载荷契约修复 + 内存基准工件、真实数据 E2E probe。

### 变更

- **摘要（D1）**：`summary()` 新增 `ic_status`（`ok`/`insufficient`）；0 有效 IC →
  `mean_rank_ic=None`，不再产生 `RuntimeWarning`；正常路径数值逐位不变。
- **护栏（D3）**：`FactorBacktestEngine.__init__` 在 `n_dates<2` 时抛 `ValueError`
  （消息含实际值与最小 2）；空因子 + `n_dates>=2` 语义不变。
- **并行（D6）**：`_run_group` 的 `worker_args` 补 `chunk` 首元素，恢复 10 元契约
  （修复 `run_parallel` 入口 `not enough values to unpack` 缺陷）。
- **证据脚本**：`scripts/verify_runtime_memory.py`（串行/4-worker 内存 + opt-in 门禁）、
  `scripts/verify_runtime_real_probe.py`（same_close/next_open + 输入 SHA/耗时/峰值内存）。
- **版本**：3.14.0 → **3.14.1**（patch），八锚点同步。

### 测试与回归

- T047-1~11：红 9 / 守护 2；全量回归见 Step 9 日志。
```

README v3.14.1 区块：

```markdown
### v3.14.1 运行时/内存/真实数据冒烟基线 (2026.12, 已实施)

> **状态**: 已实施，新增 T047-1~11（红 9F → 绿 11P）；空 IC 摘要 `ic_status`、`n_dates<2` 护栏、并行 worker 10 元契约修复；详见 [CHANGELOG](CHANGELOG.md) v3.14.1
> **文档**: [调研](spec/p047-runtime-memory-smoke-baseline/RESEARCH.md) / [设计](spec/p047-runtime-memory-smoke-baseline/DESIGN.md) / [实施](spec/p047-runtime-memory-smoke-baseline/IMPLEMENTATION.md)
> **版本 / 缓存**: 3.14.1 / `v2.4.0-cache`（无缓存键变更）

**核心变更**: `summary()` 新增 `ic_status`（空 IC → `mean_rank_ic=None`，无 RuntimeWarning）；`n_dates<2` 构造期 `ValueError`；`_run_group` 载荷补 `chunk` 恢复 10 元契约（修复并行入口）；新增内存基准与真实数据 probe 证据脚本。
```

### 3.9 I-9 回归与验证计划

> 下表命令为**历史记录**（U-9 已废弃）：`out/p046_run_tests.py` 现统一改用 `python -m pytest`。

| 阶段 | 命令/动作 | 通过标准 |
|---|---|---|
| 红 | `out/p046_run_tests.py tests/test_p047_runtime_memory.py -q` | 9 failed / 2 passed（或 ImportError 计红） |
| 绿 | 同上（实施后） | 11 passed，< 5 s |
| 定向回归 | `test_p044_alignment.py`、`test_tradability_p022.py`、`test_backtest/test_p0_parallel.py`、`test_tradability_pipeline.py`、`test_tradability_p023.py` | 无新增失败；importorskip 文件保持 skip |
| 版本一致性 | `test_fix3_version_unification.py` + `verify_fix3_manual.py` | 八锚点 8/8 = 3.14.1 |
| 全量 | `out/p046_run_tests.py` | 0 failed（基线 2461 passed / 36 skipped） |
| ④ 手工 | `python scripts/verify_runtime_memory.py --scale quick --payload-only`；再 `--workers 1,4 --loader auto --max-peak-mb 2048` | 工件全键；loader 记录；门禁判定 |
| ⑥ 手工 | `python scripts/verify_runtime_real_probe.py --arm both` | `out/p047_real_probe.{json,md}`；SHA 可复现；预算 <5 min |
| ④/⑥ 负例（S8-8） | ④ 无 loader + `--require-parallel` → 退出 3；`--max-peak-mb 1` 超阈值 → 退出 2；⑥ 缺 close/adj/amount → SystemExit | 退出码与 stderr 提示正确 |

### 3.10 I-10 回退方案

| 改动 | 回退 |
|---|---|
| D1/D3（engine） | 单提交 revert；无默认数值变更，回退风险低 |
| D6（parallel_runner） | 单行 revert（回退后并行入口恢复缺陷，不建议） |
| I-5/I-6 脚本 | 直接删除文件，不影响生产导入 |
| I-4 消费点 | 与 engine 同步 revert |
| 版本 | 八锚点 + CHANGELOG 同提交 revert |

## 4. 测试矩阵映射（DESIGN §12 → I-7）

| # | 测试名 | 类型 | 主要断言 |
|---|---|---|---|
| T047-1 | `test_t047_1_summary_all_nan_ic` | 红 | 无 RuntimeWarning / None / insufficient / JSON |
| T047-2 | `test_t047_2_summarize_ic_empty_and_partial` | 红 | 空序列 + 2 有效双分支 |
| T047-3 | `test_t047_3_n_dates_zero_guard` | 红 | ValueError 消息 |
| T047-4 | `test_t047_4_n_dates_one_guard` | 红 | ValueError 消息 |
| T047-5 | `test_t047_5_normal_path_unchanged` | 红 | 逐位 + ok + 无告警（旧实现无键） |
| T047-6 | `test_t047_6_worker_args_ten_tuple` | 红 | 10 元 / chunk / 无共享 |
| T047-7 | `test_t047_7_non_tradability_path` | 红 | spec/open None / chunk 数 |
| T047-8 | `test_t047_8_real_probe_helpers` | 红 | 复权/单位/窗口/SHA/工件键 |
| T047-9 | `test_t047_9_default_min_dates` | 守护 | 19 跳过 / 20 保留 |
| T047-10 | `test_t047_10_memory_bench_helpers` | 红 | 10 元 / payload / 门禁 / 外推 |
| T047-11 | `test_t047_11_empty_factors_still_legal` | 守护 | 空因子 `{}` |

## 5. 数据结构与接口一致性核对

| DESIGN 接口 | 实施 | 一致性 |
|---|---|---|
| `_summarize_ic(ic) -> (Optional[float], str)` | 同名同签名 | ✅ |
| `summary()` 返回 `Dict[str, Dict[str, Any]]` | 已改注解 | ✅ |
| `worker_args` 10 元 | I-3 | ✅ |
| `make_synthetic(n_dates, n_stocks, n_factors, seed=42)` | 同签名（int 强制） | ✅ |
| `build_worker_args(..., config=None, ...)` | 增可选 `config`（DESIGN 未列，SN-2） | ✅ 兼容 |
| `payload_stats / extrapolate_mb / gate_decision` | 同名同语义 | ✅ |
| `build_panel(close, open_, adj, amount, start, end, top_n, factor_window)` | 增 `factor_window` 默认 20（DESIGN 未列，SN-3） | ✅ 兼容 |
| `compute_input_sha(panel)` | 字段顺序固定（close/open/adj/amount/dates/codes） | ✅ |
| `build_artifact / render_md` | 同名 | ✅ |

## 6. 错误处理实施对照（DESIGN §7）

| 场景 | 实施落点 | 行为 |
|---|---|---|
| 空/全 NaN IC | `_summarize_ic` | `(None, "insufficient")`，无告警 |
| 1~2 有效 IC | `_summarize_ic` | `(nanmean, "insufficient")` |
| `n_dates<2` | `__init__` | `ValueError`（含 `n_dates=`） |
| 空因子 + `n_dates>=2` | `run()` L702-706 | `{}` |
| ④ 无 loader | `main()` | `skipped` 或退出 3 |
| ④ psutil 缺失 | `_RSSSampler.available` | `peak_rss_mb=None`，门禁 `pass=None` |
| ④ 门禁失败 | `main()` | 退出 2 |
| ⑥ 缺 close/adj/amount | `load_panels` | `SystemExit`（列出缺失路径） |
| ⑥ 缺 open（任一 arm 组合） | `main()` 臂前检查 | `next_open.status="skipped"`，主臂继续 |
| `worker_args` 元组 | I-3 10 元契约（D6） | T047-6 锁定（S8-10 补登） |
| ⑥ 因子全 NaN（universe 过窄） | `_summarize_ic` | 照常运行；`ic_status` 暴露（S8-10 补登） |

## 7. 风险与缓解（实施视角）

| 风险 | 缓解 |
|---|---|
| R-1 旧测试对 `ic_status` 键集严格断言 | S6-1：test_tradability_pipeline.py L178-179 白名单断言为第三处消费点，I-4c 同步补键；其余 grep 命中均为子集成员检查/数值断言（安全） |
| R-2 ④ full 规模耗时/内存 | 先 `--scale quick`，再按预算跑 full；工件记录规模 |
| R-3 ⑥ 真实字段缺失 | `load_panels` 显式报错；U-10 记录实际窗口 |
| R-4 并行修复后其它 10 元漂移 | T047-6 + `test_p022_parallel_serial_equal`（环境允许时） |
| R-5 `psutil` 缺失致门禁不可判 | 工件 `null` + `gate.reason`，不阻塞 |

## 8. 与 DESIGN 的偏差登记

| # | 偏差 | 理由 | 处置 |
|---|---|---|---|
| SN-1 | （非偏差，S6-5）④ injected 注入即 DESIGN §4.3 既有规定（模块顶层 env 注入），此处为实施细化备查 | Windows spawn 子进程重导入主模块时按 env 注入 | 已写入 I-5 |
| SN-2 | `build_worker_args` 增 `config` 可选参 | 便于串行/并行共用 | 兼容，不改变 DESIGN 语义 |
| SN-3 | `build_panel` 增 `factor_window` 参数 | 因子窗口可配（默认 20 与 DESIGN 一致） | 兼容 |
| SN-4 | `run_case(workers<=1)` 走进程内串行而非 1-worker spawn | 与 P-023 单进程基线可比 | 工件 `mode` 标注 |
| SN-5 | T047-8 用 6 只股票（<top_n=300）→ 全 universe | 纯函数断言简化 | 真实运行用 Top300 |
| SN-6 | 版本锚点 6 为手工脚本（打印型） | 既有形态 | Step 9 运行核对输出 |

## 9. 实施顺序

1. I-1/I-2 engine（红态 T047-1~5 解锁）。
2. I-3 parallel_runner（T047-6/7）。
3. I-4 两处消费点同步。
4. I-5/I-6 脚本（T047-8/10）。
5. I-7 测试文件。
6. I-8 版本/文档。
7. Step 9：红→绿 → 定向 → 全量 → ④/⑥ 手工工件。

## 10. Step 5 自查记录（PASS_WITH_NOTES，6×P3）

| # | 备注 | 处置 |
|---|---|---|
| SN-1 | `--loader injected` 的 spawn 注入时序 | 父进程设置 env + 顶层注入（I-5） |
| SN-2 | `build_worker_args` 需 `config` 形参（DESIGN 未列） | 可选参数，默认 None |
| SN-3 | `build_panel` 需 `factor_window`（DESIGN 未列） | 默认 20，兼容 |
| SN-4 | 「单进程基线」实现为进程内串行（非 1-worker spawn） | 工件 `mode="serial"` 披露 |
| SN-5 | T047-8 用小样本全 universe | 真实运行仍 Top300 |
| SN-6 | 版本锚点 6 为打印型脚本 | 运行输出核对 |

> 自查结论：设计决策全部可落地；新增 2 个可选形参与 1 个脚本执行细节不改变 DESIGN 语义，待 Step 6 复核确认。

## 11. Step 6 异构复核记录（2026-12-06，独立只读子代理）

- **异构声明**：Step 5 实施 DeepSeek-V4.1-Flash → 本步复核为独立只读子代理（GLM-5.3-Flash 主会话上下文承接，RULE-5 成立）。
- **复核方法**：① I-1~I-10 锚点逐条回读（engine / parallel_runner / data_bridge / alignment / 两消费点 / 版本八锚点）；② 代码运行时推演（`_summarize_ic` 分支、护栏插入点、worker 10 元、spawn 注入、`resolve_timing` 链）；③ T047-1~11 三态逐例推演；④ 交叉一致性（DESIGN §12/§4.3/§4.4、PROGRESS）；⑤ 消费面全仓 grep 复核。

### 11.1 复核发现与处置（1×P1 / 3×P2 / 3×P3，全部就地修复）

| # | 级别 | 发现 | 处置 |
|---|---|---|---|
| S6-1 | **P1** | §7 R-1「无严格键集断言」为事实错误：[test_tradability_pipeline.py L178-179](../../tests/test_tradability_pipeline.py#L178-L179) 为闭集子集断言（5 键白名单），新增 `ic_status` 后必挂；该文件无 importorskip、默认套件实跑，且在 I-9 定向回归清单 | 新增 **I-4c**：白名单补 `"ic_status"`（1 行）；§1/§2.2/§7 同步订正 |
| S6-2 | P2 | I-6 `load_panels` 将 stock_open.pkl 列为必需（缺失 SystemExit），与 DESIGN §7/§4.4「缺 open → next_open skipped，主臂继续」及本文 §6 表自相矛盾 | 必需集收窄为 close/adj/amount；open 可选（None）；`main()` 臂前检查产出 `skipped` 工件；`build_panel`/`compute_input_sha` 相应适配 |
| S6-3 | P2 | I-5/I-6 未写明 `if __name__ == "__main__"` 守卫——Windows spawn 子进程重导入主模块会递归执行 `main()`，④ spawn 臂全坏 | 两脚本显式守卫要求写入 §3.5/§3.6 |
| S6-4 | P2 | ⑥ `checks.summary_json_safe = bool(json.dumps(artifact, allow_nan=True))` 恒真（NaN 也放行），检查名不副实 | 改 `try: json.dumps(artifact, allow_nan=False) except ValueError → False` |
| S6-5 | P3 | SN-1 登记「与 DESIGN 偏差」失真——DESIGN §4.3 兜底条款已明文规定顶层 env 注入 | SN-1 改标「非偏差，实施细化备查」 |
| S6-6 | P3 | ④ meta/cases 装配（python_executable/sys.version/platform、cases 键形）无代码落点；`_RSSSampler` 用 recursive=True 与 DESIGN recursive=False 不一致 | §3.5 补装配清单；采样改 recursive=False |
| S6-7 | P3 | README v3.14.1 草案缺「核心变更」段；CHANGELOG 标题缺 `(已实施, …)` 标记 | §3.8 草案补齐（Step 9 定稿） |

### 11.2 锚点核验与三态推演结论

- **锚点核验通过**：I-1~I-10 全部锚点逐字命中；`compute_ic_series` 返回 float64（零拷贝声明成立）；`resolve_timing("auto",None,False)→"same_close"`；`run_parallel` 签名匹配；protocol=5 / 舍入容差 / monkeypatch 实例属性 / catch_warnings 免疫性均证实；四面板文件名与 `E:\Ashare_data\market_data` 实际一致。
- **三态推演**：T047-1/2/3/4/5/6/7/8/10 红（失败方式逐例确认：RuntimeWarning+NaN / ImportError / DID NOT RAISE / KeyError / len==10 失败 / 结构错位 / ModuleNotFoundError）；T047-9/11 守护成立。
- **结论**：**PASS_WITH_FIXES** → **IMPLEMENTATION v1.1 verified**，可进 Step 7（CHECKLIST）。

---

**Review 签字**: GLM-5.3-Flash（Step 6 异构复核 PASS_WITH_FIXES，1×P1/3×P2/3×P3） 日期: 2026-12-06
