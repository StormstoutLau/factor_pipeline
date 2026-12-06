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
import json
import os
import pickle
import platform
import sys
import threading
import time
import tracemalloc
import types          # 保留先于 sys.path 注入导入（P-042a 后仓根已无 types.py）
from pathlib import Path

import numpy as np
import pandas as pd

_ROOT = Path(__file__).resolve().parent.parent
for _p in (str(_ROOT), str(_ROOT.parent)):
    if _p not in sys.path:
        sys.path.insert(0, _p)


def _install_fake_bridge() -> None:
    """注入最小 Factor_Trading_v3_0.core.data_v3（仅基准脚本，标注 injected）。"""
    class DataLoaderV3:
        @staticmethod
        def from_pandas_dataframes(close, factor_dict):
            shares = {name: df.to_numpy(dtype=float)
                      for name, df in factor_dict.items()}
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
    try:
        from Factor_Trading_v3_0.core.data_v3 import DataLoaderV3  # noqa: F401
        return True
    except Exception:
        return False


def make_synthetic(n_dates, n_stocks, n_factors, seed=42):
    """合成面板：因子/价格为 DataFrame(stocks × dates)。"""
    rng = np.random.default_rng(seed)
    dates = pd.date_range("2018-01-01", periods=int(n_dates), freq="B")
    codes = [f"S{i:05d}" for i in range(int(n_stocks))]
    ret = rng.normal(0.0005, 0.02, (int(n_stocks), int(n_dates)))
    price = pd.DataFrame(100.0 * np.exp(np.cumsum(ret, axis=1)),
                         index=codes, columns=dates)
    factors = {
        f"f{i}": pd.DataFrame(rng.normal(0.0, 1.0,
                                         (int(n_stocks), int(n_dates))),
                              index=codes, columns=dates)
        for i in range(int(n_factors))
    }
    return factors, price


def build_worker_args(factors, price, fwd, n_workers, *, config=None,
                      spec=None, open_prices=None, timing="auto",
                      availability=None, lag=0):
    """构造与 _run_group 相同的 10 元载荷（D6）。"""
    from backtest.parallel_runner import ParallelFactorRunner

    names = list(factors)
    chunks = ParallelFactorRunner._split_factors(
        names, min(int(n_workers), len(names)))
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
        return {"threshold_mb": None, "measured_mb": measured_mb,
                "pass": None, "reason": "opt-in gate disabled"}
    if measured_mb is None:
        return {"threshold_mb": float(threshold_mb), "measured_mb": None,
                "pass": None, "reason": "psutil unavailable"}
    return {"threshold_mb": float(threshold_mb), "measured_mb": measured_mb,
            "pass": bool(measured_mb <= float(threshold_mb)),
            "reason": None}


class _RSSSampler:
    """父进程 + 直接子进程 RSS 峰值采样（psutil 可选）。"""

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
        proc = psutil.Process()
        total = proc.memory_info().rss
        for child in proc.children(recursive=False):
            try:
                total += child.memory_info().rss
            except Exception:
                pass
        return total / (1024.0 * 1024.0)

    def _run(self):
        while not self._stop.wait(self.interval):
            try:
                value = self._current()
            except Exception:
                continue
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
    import logging

    from backtest.parallel_runner import _run_worker, run_parallel

    messages = []

    class _Capture(logging.Handler):
        def emit(self, record):
            messages.append(record.getMessage())

    handler = _Capture()
    root_logger = logging.getLogger()
    old_level = root_logger.level
    root_logger.addHandler(handler)
    root_logger.setLevel(logging.WARNING)

    t0 = time.perf_counter()
    tracemalloc.start()
    try:
        with _RSSSampler() as sampler:
            if int(n_workers) <= 1:
                fwd = np.full((price.shape[1] - 1, price.shape[0]), np.nan)
                results = {}
                for args in build_worker_args(factors, price, fwd, 1,
                                              config=config):
                    results.update(_run_worker(args))
                mode = "serial"
            else:
                results = run_parallel(factors, price, n_workers=int(n_workers),
                                       config=config)
                degraded = any("降级为串行" in m for m in messages)
                mode = "spawn_fallback_serial" if degraded else "spawn"
            traced = tracemalloc.get_traced_memory()[1] / (1024.0 * 1024.0)
            tracemalloc.stop()
    finally:
        root_logger.removeHandler(handler)
        root_logger.setLevel(old_level)

    return {"status": "ok", "mode": mode, "n_workers": int(n_workers),
            "degraded": mode == "spawn_fallback_serial",
            "n_factors": len(results),
            "elapsed_s": round(time.perf_counter() - t0, 3),
            "tracemalloc_peak_mb": round(traced, 1),
            "peak_rss_mb": (round(sampler.peak, 1) if sampler.available else None)}


def _parse_workers(text):
    return [int(x) for x in str(text).split(",") if str(x).strip()]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out/p047_memory_bench.json")
    ap.add_argument("--dates", type=int, default=1475)
    ap.add_argument("--stocks", type=int, default=5688)
    ap.add_argument("--factors", type=int, default=4)
    ap.add_argument("--scale", choices=["quick"], default=None)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--workers", default="1,4")
    ap.add_argument("--loader", choices=["auto", "data_bridge", "injected"],
                    default="auto")
    ap.add_argument("--require-parallel", action="store_true")
    ap.add_argument("--max-peak-mb", type=float, default=None)
    ap.add_argument("--payload-only", action="store_true")
    args = ap.parse_args(argv)

    if args.scale == "quick":
        args.dates, args.stocks, args.factors = 300, 1000, 4

    loader = args.loader
    if loader == "auto":
        loader = "data_bridge" if _loader_available() else "injected"
    if loader == "injected":
        os.environ["P047_INJECT_BRIDGE"] = "1"
        _install_fake_bridge()
    available = _loader_available()

    if loader == "data_bridge" and not available and args.require_parallel:
        print("[P-047] Factor_Trading_v3_0 不可用且指定 --require-parallel",
              file=sys.stderr)
        print("       环境准备: python -m pip install -e "
              "F:/Coding/Factor_Trading_v3.0 --no-deps", file=sys.stderr)
        return 3

    factors, price = make_synthetic(args.dates, args.stocks,
                                    args.factors, args.seed)
    fwd = np.zeros((args.dates - 1, args.stocks))
    workers = _parse_workers(args.workers)
    max_workers = max(workers)

    payload = payload_stats(build_worker_args(factors, price, fwd, max_workers))
    payload["extrapolated_1475x5688_mb"] = round(
        extrapolate_mb(max(payload["per_task_mb"]),
                       (args.dates, args.stocks), (1475, 5688)), 4)

    cases = {}
    if not args.payload_only:
        for w in workers:
            if loader == "data_bridge" and not available:
                cases[str(w)] = {"status": "skipped",
                                 "reason": "Factor_Trading_v3_0 未安装"}
                continue
            try:
                cases[str(w)] = run_case(factors, price, w)
            except Exception as exc:                       # pragma: no cover
                cases[str(w)] = {"status": "error",
                                 "error": f"{type(exc).__name__}: {exc}"}

    measured = None
    for key in ("4", str(max_workers)):
        if cases.get(key, {}).get("status") == "ok":
            measured = cases[key].get("peak_rss_mb")
            break
    gate = gate_decision(measured, args.max_peak_mb)

    version = None
    try:
        from importlib.metadata import version as _pkg_version
        version = _pkg_version("factor-trading-v3")
    except Exception:
        pass

    artifact = {
        "meta": {
            "p047": True,
            "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "python_executable": sys.executable,
            "sys_version": sys.version.split()[0],
            "platform": platform.platform(),
            "loader": loader,
            "factor_trading_v3_version": version,
            "shape": {"n_dates": args.dates, "n_stocks": args.stocks,
                      "n_factors": args.factors},
            "seed": args.seed,
            "workers": workers,
            "scale": args.scale or "custom",
            "env": {k: os.environ[k] for k in (
                "NUMBA_DISABLE_JIT", "OMP_NUM_THREADS",
                "OPENBLAS_NUM_THREADS") if os.environ.get(k)},
        },
        "payload": payload,
        "cases": cases,
        "gate": gate,
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(artifact, indent=2, ensure_ascii=False),
                   encoding="utf-8")
    print(json.dumps({"loader": loader, "payload": payload, "cases": cases,
                      "gate": gate}, indent=2, ensure_ascii=False))

    max_case = cases.get(str(max_workers), {})
    if args.require_parallel and (
            loader == "data_bridge" and not available
            or max_case.get("status") != "ok"
            or max_case.get("degraded")):
        return 3
    if gate.get("pass") is False:
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
