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
    """必需：close/adj/amount（缺一 SystemExit）；open 可选（缺失 → None）。"""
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
    mask = ((close.index >= pd.Timestamp(start))
            & (close.index <= pd.Timestamp(end)))
    close = close.loc[mask]
    if open_ is not None:
        open_ = open_.reindex(index=close.index, columns=close.columns)
    adj = adj.reindex(index=close.index, columns=close.columns)
    amount = amount.reindex(index=close.index, columns=close.columns)

    close_adj = close * adj
    open_adj = (open_ * adj) if open_ is not None else None
    amt = amount.where(amount > 0) * 1000.0            # 千元 → 元（AMT_SCALE）
    adv = amt.rolling(20, min_periods=10).mean()
    in_universe = adv.rank(axis=1, ascending=False, method="min") <= int(top_n)

    factor = close_adj / close_adj.shift(int(factor_window)) - 1.0
    factor = factor.where(in_universe)
    factor_values = factor.to_numpy(dtype=float)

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
        "factor": factor_values,
        "n_dates": int(close.shape[0]),
        "n_stocks": int(close.shape[1]),
        "factor_coverage": float(np.isfinite(factor_values).mean()),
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


def _rss_mb():
    try:
        import psutil
        return round(psutil.Process().memory_info().rss / (1024.0 * 1024.0), 1)
    except ImportError:
        return None


def run_arm(panel, timing):
    from backtest.engine import FactorBacktestEngine

    open_prices = panel["open_adj"] if timing == "next_open" else None
    if timing == "next_open" and open_prices is None:
        return {"status": "skipped", "reason": "stock_open.pkl 缺失"}
    dl = _RealDL(panel["factor"], panel["close_adj"])
    engine = FactorBacktestEngine(dl, execution_timing=timing,
                                  open_prices=open_prices)
    tracemalloc.start()
    t0 = time.perf_counter()
    engine.run()
    summary = engine.summary()
    rank = engine.rank_by_icir()
    elapsed = time.perf_counter() - t0
    peak = tracemalloc.get_traced_memory()[1] / (1024.0 * 1024.0)
    tracemalloc.stop()
    return {"status": "ok", "elapsed_s": round(elapsed, 3),
            "tracemalloc_peak_mb": round(peak, 1),
            "rss_after_mb": _rss_mb(),
            "summary": summary, "rank": rank}


def build_artifact(meta, panel, arms):
    artifact = {
        "meta": meta,
        "panel": {"n_dates": panel["n_dates"],
                  "n_stocks": panel["n_stocks"],
                  "factor_coverage": panel["factor_coverage"],
                  "protocol": panel["protocol"]},
        "arms": arms,
        "checks": {},
    }
    try:
        json.dumps(artifact, allow_nan=False)
        safe = True
    except ValueError:
        safe = False
    artifact["checks"] = {"summary_json_safe": safe}
    return artifact


def _fmt(value, digits=4):
    if value is None:
        return "N/A"
    try:
        return f"{float(value):.{digits}f}"
    except (TypeError, ValueError):
        return str(value)


def render_md(artifact):
    meta = artifact["meta"]
    panel = artifact["panel"]
    lines = [
        "# P-047 真实数据 probe",
        "",
        f"- 输入 SHA256: `{meta.get('input_sha256')}`",
        f"- 窗口: {meta.get('window')}",
        f"- Universe: {meta.get('universe')}；因子: {meta.get('factor')}",
        f"- loader: {meta.get('loader')}；面板: {panel.get('n_dates')} 天 × "
        f"{panel.get('n_stocks')} 只；覆盖: {_fmt(panel.get('factor_coverage'))}",
        "",
        "| 臂 | 状态 | mean_rank_ic | ic_status | rank_icir | hit_rate | "
        "spread | elapsed_s | tracemalloc_mb | rss_mb |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for arm, rec in artifact["arms"].items():
        if rec.get("status") != "ok":
            lines.append(f"| {arm} | {rec.get('status')} | - | - | - | - | - | "
                         f"- | - | - |")
            continue
        summary = rec.get("summary") or {}
        block = next(iter(summary.values()), {}) if summary else {}
        lines.append(
            f"| {arm} | ok | {_fmt(block.get('mean_rank_ic'), 6)} | "
            f"{block.get('ic_status', 'N/A')} | {_fmt(block.get('rank_icir'))} | "
            f"{_fmt(block.get('hit_rate'))} | {_fmt(block.get('spread'))} | "
            f"{rec.get('elapsed_s')} | {rec.get('tracemalloc_peak_mb')} | "
            f"{rec.get('rss_after_mb')} |")
    return "\n".join(lines) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-root", default=r"E:\Ashare_data")
    ap.add_argument("--start", default="2023-01-01")
    ap.add_argument("--end", default="2023-12-31")
    ap.add_argument("--top-n", type=int, default=300)
    ap.add_argument("--factor", default=FACTOR_NAME)
    ap.add_argument("--arm", choices=["both", "same_close", "next_open"],
                    default="both")
    ap.add_argument("--out", default="out/p047_real_probe.json")
    ap.add_argument("--md", default="out/p047_real_probe.md")
    args = ap.parse_args(argv)

    close, open_, adj, amount = load_panels(args.data_root)
    panel = build_panel(close, open_, adj, amount, args.start, args.end,
                        top_n=args.top_n)
    sha = compute_input_sha(panel)
    arms = {}
    if args.arm in ("both", "same_close"):
        arms["same_close"] = run_arm(panel, "same_close")
    if args.arm in ("both", "next_open"):
        arms["next_open"] = run_arm(panel, "next_open")

    artifact = build_artifact({
        "input_sha256": sha,
        "data_root": args.data_root,
        "window": [args.start, args.end],
        "universe": f"adv_top{args.top_n}",
        "factor": FACTOR_NAME,
        "loader": "lightweight",
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
    }, panel, arms)

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(artifact, indent=2, ensure_ascii=False),
                   encoding="utf-8")
    Path(args.md).write_text(render_md(artifact), encoding="utf-8")
    print(render_md(artifact))
    return 0


if __name__ == "__main__":
    sys.exit(main())
