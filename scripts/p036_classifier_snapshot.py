# -*- coding: utf-8 -*-
"""P-036 classifier before/after snapshot (v3.11.6 -> v3.11.7).

在 v3.11.6 代码上跑 --mode before，改码后跑 --mode after，再 --compare
生成 out/p036_classifier_diff.md。只读，不改生产工件。

用法:
  python scripts/p036_classifier_snapshot.py --mode before
  python scripts/p036_classifier_snapshot.py --mode after
  python scripts/p036_classifier_snapshot.py --compare
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT.parent))

from factor_pipeline.modules.statistical_classifier import StatisticalClassifier  # noqa: E402

ALPHA = 0.05
Q = 5
OUT_DIR = ROOT / 'out'


def _ar1(T, N, rho, rng):
    eps = rng.standard_normal((T, N))
    arr = np.empty((T, N))
    arr[0] = eps[0]
    for t in range(1, T):
        arr[t] = rho * arr[t - 1] + eps[t]
    return arr


def build_panels(T=231, N=60):
    rng = np.random.default_rng(2026)
    panels = {}
    panels['random_walk'] = np.cumsum(rng.standard_normal((T, N)), axis=0)
    panels['ar1_095'] = _ar1(T, N, 0.95, rng)
    panels['ar1_050'] = _ar1(T, N, 0.50, rng)
    panels['white_noise'] = rng.standard_normal((T, N))
    panels['ar1_neg030'] = _ar1(T, N, -0.30, rng)
    sigma = np.ones(T)
    sigma[:T // 2] = 0.5
    sigma[T // 2:] = 2.0
    panels['hetero_noise'] = rng.standard_normal((T, N)) * sigma[:, None]
    panels['constant'] = np.ones((T, N)) * 0.02
    return panels


def _vr_metrics(arr, q):
    """Return (vr, z1, z2_or_None); version-aware."""
    helper = getattr(StatisticalClassifier, '_panel_variance_ratio', None)
    if helper is not None:
        return helper(arr, q)

    # v3.11.6 legacy formulas (old code has no z2)
    T = arr.shape[0]
    var1 = np.nanvar(arr, axis=0)
    var1 = np.maximum(var1, 1e-12)
    rolled = pd.DataFrame(arr).rolling(q, min_periods=q).sum()
    var_q = np.nanvar(rolled.values[q - 1:], axis=0)
    var_q = np.nan_to_num(var_q, nan=0.0)
    vr = var_q / (q * var1)
    phi = 2 * (2 * q - 1) * (q - 1) / (3.0 * q * T)
    z1 = (vr - 1.0) / np.sqrt(phi)
    return vr, z1, None


def snapshot_panel(arr, clf):
    T = arr.shape[0]
    vr, z1, z2 = _vr_metrics(arr, clf.vr_q)
    z_used = z2 if z2 is not None else z1
    p_vr = 2 * norm.cdf(-np.abs(z_used))
    vr_rejects = p_vr < clf.alpha

    tau = StatisticalClassifier._compute_panel_df_tau(arr)
    crit = StatisticalClassifier._df_critical_value(T, clf.alpha)
    stationary = tau < crit

    n_static = int(np.sum(vr_rejects & stationary))
    n_dynamic = int(np.sum(~vr_rejects & stationary))
    n_mixed = int(np.sum(~stationary))

    p_z1 = 2 * norm.cdf(-np.abs(z1))
    z2_reject = None if z2 is None else int(np.sum(
        2 * norm.cdf(-np.abs(z2)) < clf.alpha))

    return {
        'label': clf.classify(pd.DataFrame(arr)),
        'n_static': n_static,
        'n_dynamic': n_dynamic,
        'n_mixed': n_mixed,
        'mean_vr': float(np.nanmean(vr)),
        'z1_reject_count': int(np.sum(p_z1 < clf.alpha)),
        'z2_reject_count': z2_reject,
        'df_tau_median': float(np.nanmedian(tau)),
        'df_crit': float(crit),
        'df_reject_rate': float(np.nanmean(tau < crit)),
    }


def run(mode):
    import factor_pipeline
    clf = StatisticalClassifier(alpha=ALPHA, vr_q=Q)
    result = {
        'mode': mode,
        'package_version': getattr(factor_pipeline, '__version__', 'unknown'),
        'alpha': ALPHA,
        'vr_q': Q,
        'panels': {name: snapshot_panel(arr, clf)
                   for name, arr in build_panels().items()},
    }
    OUT_DIR.mkdir(exist_ok=True)
    path = OUT_DIR / f'p036_classifier_{mode}.json'
    path.write_text(json.dumps(result, ensure_ascii=False, indent=2),
                    encoding='utf-8')
    print(f'[snapshot] {mode} -> {path} (version '
          f'{result["package_version"]})')


def compare():
    before = json.loads((OUT_DIR / 'p036_classifier_before.json').read_text(
        encoding='utf-8'))
    after = json.loads((OUT_DIR / 'p036_classifier_after.json').read_text(
        encoding='utf-8'))
    lines = [
        '# P-036 Classification Snapshot Diff',
        '',
        f"- before: v{before['package_version']}",
        f"- after: v{after['package_version']}",
        '',
        '| panel | label before -> after | n_static | n_dynamic | n_mixed '
        '| mean_vr | z1_rej -> z2_rej | df_crit | df_reject_rate |',
        '|---|---|---|---|---|---|---|---|---|',
    ]
    for name, b in before['panels'].items():
        a = after['panels'][name]
        z2_b = 'n/a' if b['z2_reject_count'] is None else b['z2_reject_count']
        z2_a = 'n/a' if a['z2_reject_count'] is None else a['z2_reject_count']
        lines.append(
            f"| {name} | {b['label']} -> {a['label']} "
            f"| {b['n_static']} -> {a['n_static']} "
            f"| {b['n_dynamic']} -> {a['n_dynamic']} "
            f"| {b['n_mixed']} -> {a['n_mixed']} "
            f"| {b['mean_vr']:.4f} -> {a['mean_vr']:.4f} "
            f"| {b['z1_reject_count']} -> {z2_b}/{z2_a} "
            f"| {b['df_crit']:.4f} -> {a['df_crit']:.4f} "
            f"| {b['df_reject_rate']:.3f} -> {a['df_reject_rate']:.3f} |"
        )
    lines += [
        '',
        '## 归因',
        '',
        '- DF: 统计量由「去均值 + 无截距」改为显式含截距 τ_μ；临界值由固定 −1.95 '
        '改为 MacKinnon (2010) 响应面（随 T 变化）。',
        '- VR: 点估计由 ddof=0 窗口方差改为 Lo-MacKinlay m 修正；判定由同方差 z1 '
        '改为异方差稳健 z2（before 无 z2，记 n/a）。',
        '- 标签变化由两处口径修正共同决定；不含真实因子标签，仅合成面板。',
        '',
    ]
    path = OUT_DIR / 'p036_classifier_diff.md'
    path.write_text('\n'.join(lines), encoding='utf-8')
    print(f'[compare] -> {path}')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--mode', choices=['before', 'after'])
    ap.add_argument('--compare', action='store_true')
    args = ap.parse_args()
    if args.compare:
        compare()
        return
    if not args.mode:
        ap.error('--mode or --compare required')
    run(args.mode)


if __name__ == '__main__':
    main()
