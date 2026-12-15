# -*- coding: utf-8 -*-
"""P-018 管线级内存与等价性证据脚本（opt-in）。

用法：
    python scripts/verify_pipeline_streaming.py --mode baseline --scale quick
    python scripts/verify_pipeline_streaming.py --mode streaming --scale quick
    python scripts/verify_pipeline_streaming.py --mode equivalence --scale quick

口径（DESIGN INV-9）：
    - tracemalloc 峰值为主判据，进程 RSS 为辅助（psutil 缺失记 null）；
    - 峰值窗口 = fit 开始 → transform 结束（含 fit 侧）；
    - 每档重复 --repeat 次，取中位数与最大值；
    - 相对门禁：streaming 的 tracemalloc 中位数 / baseline 的中位数 ≤ --max-ratio（默认 0.60）。
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import sys
import threading
import time
import tracemalloc
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

_ROOT = Path(__file__).resolve().parent.parent
for _p in (str(_ROOT), str(_ROOT.parent)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

try:  # 可选依赖：缺失时 RSS 记 null（P-047 口径）
    import psutil
except ImportError:  # pragma: no cover - 环境分支
    psutil = None

from factor_pipeline.pipelines_v2 import FactorProcessingPipelineV2, PipelineV2Config
from factor_pipeline.streaming import transform_pipeline_streaming


class _RSSSampler:
    """轻量 RSS 采样（0.1 s；psutil 缺失时 value 为 None）。"""

    def __init__(self, interval: float = 0.1):
        self.interval = interval
        self.peak_mb = None
        self._stop = threading.Event()
        self._thread = None

    def _current_mb(self):
        if psutil is None:
            return None
        try:
            return psutil.Process(os.getpid()).memory_info().rss / 1024 / 1024
        except Exception:  # pragma: no cover - 平台差异
            return None

    def _run(self):
        while not self._stop.is_set():
            cur = self._current_mb()
            if cur is not None:
                self.peak_mb = cur if self.peak_mb is None else max(self.peak_mb, cur)
            time.sleep(self.interval)

    def __enter__(self):
        if psutil is not None:
            self.peak_mb = self._current_mb()
            self._thread = threading.Thread(target=self._run, daemon=True)
            self._thread.start()
        return self

    def __exit__(self, *exc):
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=1.0)
        return False


def make_panel(n_dates: int, n_stocks: int, n_factors: int, seed: int = 42):
    """合成 dates × stocks 面板（含 5% 缺失与少量极值）。"""
    rng = np.random.RandomState(seed)
    dates = pd.date_range('2020-01-01', periods=n_dates, freq='B')
    stocks = [f'S{i:04d}' for i in range(n_stocks)]
    factors = {}
    for k in range(n_factors):
        data = rng.randn(n_dates, n_stocks)
        mask = rng.random_sample((n_dates, n_stocks)) < 0.05
        data[mask] = np.nan
        data[5, min(3, n_stocks - 1)] = 12.0
        factors[f'f{k}'] = pd.DataFrame(data, index=dates, columns=stocks)
    industry = pd.Series(
        np.array(['银行', '医药', '科技', '消费', '能源', '地产'])[np.arange(n_stocks) % 6],
        index=stocks,
    )
    market_cap = pd.DataFrame(
        rng.lognormal(20, 1.0, (n_dates, n_stocks)), index=dates, columns=stocks,
    )
    return factors, industry, market_cap


def _measure(fn, repeat: int):
    """执行 fn 并采集 (tracemalloc 峰值 MB, RSS 峰值 MB, 墙钟 s)。"""
    runs = []
    for _ in range(repeat):
        tracemalloc.start()
        with _RSSSampler() as sampler:
            start = time.perf_counter()
            fn()
            wall = time.perf_counter() - start
        _, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        runs.append({
            'tracemalloc_peak_mb': round(peak / 1024 / 1024, 4),
            'rss_peak_mb': (None if sampler.peak_mb is None
                            else round(float(sampler.peak_mb), 4)),
            'wall_s': round(float(wall), 4),
        })
    return runs


def _summary(runs):
    def _stat(key, reducer):
        vals = [r[key] for r in runs if r[key] is not None]
        return round(float(reducer(vals)), 4) if vals else None

    return {
        'tracemalloc_peak_mb_median': _stat('tracemalloc_peak_mb', np.median),
        'tracemalloc_peak_mb_max': _stat('tracemalloc_peak_mb', np.max),
        'rss_peak_mb_median': _stat('rss_peak_mb', np.median),
        'rss_peak_mb_max': _stat('rss_peak_mb', np.max),
        'wall_s_median': _stat('wall_s', np.median),
        'wall_s_max': _stat('wall_s', np.max),
    }


def _env():
    return {
        'python': platform.python_version(),
        'numpy': np.__version__,
        'pandas': pd.__version__,
        'psutil': psutil is not None,
        'os': platform.system(),
    }


def run_baseline(factors, industry, market_cap, repeat: int):
    """批量路径：fit(keep_intermediate=True) + transform 全段。"""
    def _once():
        pipe = FactorProcessingPipelineV2(PipelineV2Config())
        pipe.fit(factors, industry_data=industry, market_cap_data=market_cap)
        pipe.transform({k: v for k, v in factors.items()})

    return _measure(_once, repeat)


def run_streaming(factors, industry, market_cap, repeat: int, window: int):
    """流式路径：fit(keep_intermediate=False) + 逐期 transform。"""
    def _once():
        pipe = FactorProcessingPipelineV2(PipelineV2Config())
        pipe.fit(factors, industry_data=industry, market_cap_data=market_cap,
                 keep_intermediate=False)
        transform_pipeline_streaming(pipe, factors, window=window)

    return _measure(_once, repeat)


def run_equivalence(factors, industry, market_cap, windows):
    """逐位对照：批量 transform vs 流式（W≥2 逐位；W=1 记 ULP 差值）。"""
    pipe = FactorProcessingPipelineV2(PipelineV2Config())
    pipe.fit(factors, industry_data=industry, market_cap_data=market_cap)
    batch = pipe.transform(factors)

    rows = []
    ok = True
    for window in windows:
        stream = transform_pipeline_streaming(pipe, factors, window=window)
        for name in factors:
            got = stream[name]
            ref = batch[name]
            if window == 1:
                gap = float((got - ref).abs().max().max())
                exact = False
                passed = gap <= 1e-15
            else:
                gap = float((got - ref).abs().max().max())
                exact = bool(got.equals(ref))
                passed = exact
            ok = ok and passed
            rows.append({
                'factor': name, 'window': int(window),
                'exact': exact, 'max_abs_diff': gap, 'pass': passed,
            })
    return rows, ok


def main(argv=None):
    ap = argparse.ArgumentParser(description='P-018 流式通道证据脚本')
    ap.add_argument('--mode', choices=['baseline', 'streaming', 'equivalence'],
                    default='baseline')
    ap.add_argument('--out', default=None)
    ap.add_argument('--dates', type=int, default=1475)
    ap.add_argument('--stocks', type=int, default=5688)
    ap.add_argument('--factors', type=int, default=4)
    ap.add_argument('--scale', choices=['quick'], default=None)
    ap.add_argument('--seed', type=int, default=42)
    ap.add_argument('--window', type=int, default=60)
    ap.add_argument('--repeat', type=int, default=3)
    ap.add_argument('--max-peak-mb', type=float, default=None)
    ap.add_argument('--max-ratio', type=float, default=0.60)
    ap.add_argument('--baseline-json', default='out/p018_streaming_baseline.json')
    args = ap.parse_args(argv)

    n_dates, n_stocks, n_factors = args.dates, args.stocks, args.factors
    if args.scale == 'quick':
        n_dates, n_stocks, n_factors = 300, 1000, 4

    out_path = Path(args.out or f'out/p018_streaming_{args.mode}.json')
    out_path.parent.mkdir(parents=True, exist_ok=True)

    factors, industry, market_cap = make_panel(n_dates, n_stocks, n_factors, args.seed)
    artifact = {
        'mode': args.mode,
        'generated_at': datetime.now().isoformat(timespec='seconds'),
        'env': _env(),
        'panel': {'n_dates': n_dates, 'n_stocks': n_stocks,
                  'n_factors': n_factors, 'seed': args.seed, 'date_range': None},
        'config': {'window': args.window, 'repeat': args.repeat,
                   'keep_intermediate': args.mode != 'streaming',
                   'primary_metric': 'tracemalloc'},
    }

    exit_code = 0
    if args.mode == 'equivalence':
        rows, ok = run_equivalence(factors, industry, market_cap,
                                   [1, 20, 60, n_dates])
        artifact['equivalence'] = rows
        artifact['equivalence_pass'] = ok
        exit_code = 0 if ok else 1
    else:
        if args.mode == 'baseline':
            runs = run_baseline(factors, industry, market_cap, args.repeat)
        else:
            runs = run_streaming(factors, industry, market_cap, args.repeat, args.window)
        summary = _summary(runs)
        artifact['runs'] = runs
        artifact['summary'] = summary

        gate = {'max_peak_mb': args.max_peak_mb, 'pass': None, 'ratio_pass': None}
        if args.max_peak_mb is not None:
            gate['pass'] = bool(summary['tracemalloc_peak_mb_median'] <= args.max_peak_mb)
        if args.mode == 'streaming':
            compare = {'baseline_tracemalloc_median_mb': None,
                       'ratio': None, 'max_ratio': args.max_ratio,
                       'speed_ratio': None, 'speed_disclosed': False}
            base_path = Path(args.baseline_json)
            if base_path.exists():
                base = json.loads(base_path.read_text(encoding='utf-8'))
                base_med = (base.get('summary') or {}).get('tracemalloc_peak_mb_median')
                base_wall = (base.get('summary') or {}).get('wall_s_median')
                if base_med:
                    compare['baseline_tracemalloc_median_mb'] = base_med
                    ratio = summary['tracemalloc_peak_mb_median'] / base_med
                    compare['ratio'] = round(float(ratio), 4)
                    gate['ratio_pass'] = bool(ratio <= args.max_ratio)
                if base_wall:
                    speed = summary['wall_s_median'] / base_wall
                    compare['speed_ratio'] = round(float(speed), 4)
                    compare['speed_disclosed'] = bool(speed > 1.5)
            artifact['compare'] = compare
            if gate['ratio_pass'] is False:
                exit_code = 2
        artifact['gate'] = gate
        if gate['pass'] is False:
            exit_code = 2

    out_path.write_text(json.dumps(artifact, ensure_ascii=False, indent=2),
                        encoding='utf-8')
    print(json.dumps({k: artifact[k] for k in artifact
                      if k in ('mode', 'summary', 'compare', 'gate', 'equivalence_pass')},
                     ensure_ascii=False, indent=2))
    print(f'工件已写入 {out_path}')
    return exit_code


if __name__ == '__main__':
    raise SystemExit(main())
