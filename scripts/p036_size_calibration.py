# -*- coding: utf-8 -*-
"""P-036 size calibration (J2 evidence): DF / VR / Little.

改码后运行，输出 out/p036_size_calibration.json + .md。
只读；不写生产工件。
"""
import json
import math
import sys
import time
from pathlib import Path

import numpy as np
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT.parent))

from factor_pipeline.modules.statistical_classifier import StatisticalClassifier  # noqa: E402
from factor_pipeline.modules.factor_imputer.core.missing_diagnoser import (  # noqa: E402
    MissingTypeDiagnoser,
)

OUT_DIR = ROOT / 'out'
ALPHA = 0.05


def _ci(p, n):
    se = math.sqrt(max(p * (1.0 - p), 0.0) / n)
    return [round(max(0.0, p - 1.96 * se), 4), round(min(1.0, p + 1.96 * se), 4)]


def _ar1(T, N, rho, rng):
    eps = rng.standard_normal((T, N))
    arr = np.empty((T, N))
    arr[0] = eps[0]
    for t in range(1, T):
        arr[t] = rho * arr[t - 1] + eps[t]
    return arr


def calibrate_df(T_list=(120, 231, 500), N=200, reps=500):
    rows = []
    for T in T_list:
        crit = StatisticalClassifier._df_critical_value(T, ALPHA)
        rej = 0
        start = time.perf_counter()
        for r in range(reps):
            rng = np.random.default_rng(50000 + T * 1000 + r)
            arr = np.cumsum(rng.standard_normal((T, N)), axis=0)
            tau = StatisticalClassifier._compute_panel_df_tau(arr)
            rej += float(np.mean(tau < crit))
        p = rej / reps
        rows.append({
            'T': T, 'N': N, 'reps': reps, 'rho': 1.0,
            'reject_rate': round(p, 4), 'ci95': _ci(p, reps),
            'df_crit': round(crit, 4),
            'seconds': round(time.perf_counter() - start, 2),
        })
    power = []
    for rho in (0.98, 0.95):
        T = 231
        crit = StatisticalClassifier._df_critical_value(T, ALPHA)
        rej = 0
        start = time.perf_counter()
        for r in range(reps):
            rng = np.random.default_rng(60000 + int(rho * 1000) + r)
            arr = _ar1(T, N, rho, rng)
            tau = StatisticalClassifier._compute_panel_df_tau(arr)
            rej += float(np.mean(tau < crit))
        p = rej / reps
        power.append({
            'T': T, 'N': N, 'reps': reps, 'rho': rho,
            'reject_rate': round(p, 4), 'ci95': _ci(p, reps),
            'seconds': round(time.perf_counter() - start, 2),
        })
    return {'size': rows, 'power': power}


def _vr_dgp(kind, T, N, rng):
    eps = rng.standard_normal((T, N))
    if kind == 'iid':
        return eps
    if kind == 'two_segment':
        sigma = np.ones(T)
        sigma[:T // 2] = 0.5
        sigma[T // 2:] = 2.0
        return eps * sigma[:, None]
    # sinusoidal variance
    sigma = 1.0 + 0.8 * np.sin(np.linspace(0, 6 * np.pi, T))
    return eps * sigma[:, None]


def calibrate_vr(T_list=(120, 231, 500), N=200, reps=500, q=5):
    rows = []
    for T in T_list:
        for kind in ('iid', 'two_segment', 'sinusoid'):
            vr_mean = 0.0
            z1_rej = 0
            z2_rej = 0
            start = time.perf_counter()
            for r in range(reps):
                rng = np.random.default_rng(70000 + T * 100 + r)
                arr = _vr_dgp(kind, T, N, rng)
                vr, z1, z2 = StatisticalClassifier._panel_variance_ratio(arr, q)
                vr_mean += float(np.nanmean(vr))
                z1_rej += float(np.mean(2 * stats.norm.cdf(-np.abs(z1)) < ALPHA))
                z2_rej += float(np.mean(2 * stats.norm.cdf(-np.abs(z2)) < ALPHA))
            p1, p2 = z1_rej / reps, z2_rej / reps
            rows.append({
                'T': T, 'N': N, 'reps': reps, 'dgp': kind,
                'mean_vr': round(vr_mean / reps, 4),
                'z1_size': round(p1, 4), 'z1_ci95': _ci(p1, reps),
                'z2_size': round(p2, 4), 'z2_ci95': _ci(p2, reps),
                'seconds': round(time.perf_counter() - start, 2),
            })
    return rows


def _make_mcar(T, N, mr, seed):
    rng = np.random.default_rng(seed)
    cov = np.eye(N) * 0.5 + 0.5
    data = rng.multivariate_normal(np.zeros(N), cov, size=T)
    data[rng.random((T, N)) < mr] = np.nan
    return data


def _make_mar(T, N, seed):
    rng = np.random.default_rng(seed)
    cov = np.eye(N) * 0.5 + 0.5
    data = rng.multivariate_normal(np.zeros(N), cov, size=T)
    prob = 1.0 / (1.0 + np.exp(-data[:, 0]))
    data[rng.random(T) < prob, 1] = np.nan
    return data


def calibrate_little(T=200, N=10, reps=200):
    rows = []
    for mr in (0.10, 0.25):
        rej = 0
        nan_count = 0
        df_sum = 0
        diag_sum = 0.0
        start = time.perf_counter()
        for r in range(reps):
            data = _make_mcar(T, N, mr, seed=80000 + r)
            res = MissingTypeDiagnoser()._little_mcar_test(data)
            if np.isfinite(res['p_value']) and res['p_value'] < ALPHA:
                rej += 1
            if not np.isfinite(res['p_value']):
                nan_count += 1
            df_sum += res['df']
            _, sigma = MissingTypeDiagnoser()._em_estimate(data)
            diag_sum += float(np.mean(np.diag(sigma)))
        p = rej / reps
        rows.append({
            'T': T, 'N': N, 'reps': reps, 'missing_rate': mr, 'dgp': 'MCAR',
            'size': round(p, 4), 'ci95': _ci(p, reps),
            'nan_count': nan_count,
            'mean_df': round(df_sum / reps, 2),
            'mean_diag_sigma': round(diag_sum / reps, 4),
            'seconds': round(time.perf_counter() - start, 2),
        })
    start = time.perf_counter()
    rej = 0
    for r in range(reps):
        data = _make_mar(T, N, seed=90000 + r)
        res = MissingTypeDiagnoser()._little_mcar_test(data)
        if np.isfinite(res['p_value']) and res['p_value'] < ALPHA:
            rej += 1
    p = rej / reps
    rows.append({
        'T': T, 'N': N, 'reps': reps, 'missing_rate': None, 'dgp': 'MAR',
        'power': round(p, 4), 'ci95': _ci(p, reps),
        'seconds': round(time.perf_counter() - start, 2),
    })
    return rows


def _judge(size, threshold=0.07):
    return 'PASS' if size <= threshold else 'FAIL'


def main():
    started = time.perf_counter()
    df = calibrate_df()
    vr = calibrate_vr()
    little = calibrate_little()
    result = {
        'alpha': ALPHA,
        'j2_threshold': 0.07,
        'df': df,
        'vr': vr,
        'little': little,
        'judgement': {
            'df_size_max': max(r['reject_rate'] for r in df['size']),
            'vr_z2_size_max_by_dgp': {
                k: max(r['z2_size'] for r in vr if r['dgp'] == k)
                for k in ('iid', 'two_segment', 'sinusoid')
            },
            'little_mcar_size_max': max(
                r['size'] for r in little if r.get('dgp') == 'MCAR'),
            'seconds': round(time.perf_counter() - started, 2),
        },
    }
    result['judgement']['df_pass'] = _judge(
        result['judgement']['df_size_max'])
    result['judgement']['vr_z2_pass'] = all(
        _judge(v) for v in result['judgement']['vr_z2_size_max_by_dgp'].values())
    result['judgement']['little_pass'] = _judge(
        result['judgement']['little_mcar_size_max'])

    OUT_DIR.mkdir(exist_ok=True)
    (OUT_DIR / 'p036_size_calibration.json').write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')

    lines = [
        '# P-036 Size Calibration (J2)',
        '',
        f"- alpha = {ALPHA}; J2 threshold = 0.07; total {result['judgement']['seconds']} s",
        '',
        '## DF size (rho=1)',
        '',
        '| T | N | reps | reject_rate | 95% CI | df_crit | seconds | J2 |',
        '|---|---|---|---|---|---|---|---|',
    ]
    for r in df['size']:
        lines.append(
            f"| {r['T']} | {r['N']} | {r['reps']} | {r['reject_rate']} "
            f"| [{r['ci95'][0]}, {r['ci95'][1]}] | {r['df_crit']} "
            f"| {r['seconds']} | {_judge(r['reject_rate'])} |")
    lines += ['', '## DF power', '',
              '| T | rho | reps | reject_rate | 95% CI |',
              '|---|---|---|---|---|']
    for r in df['power']:
        lines.append(f"| {r['T']} | {r['rho']} | {r['reps']} "
                     f"| {r['reject_rate']} | [{r['ci95'][0]}, {r['ci95'][1]}] |")
    lines += ['', '## VR size / mean VR', '',
              '| T | dgp | reps | mean_vr | z1_size | z2_size | z2 95% CI | J2 (z2) |',
              '|---|---|---|---|---|---|---|---|']
    for r in vr:
        lines.append(
            f"| {r['T']} | {r['dgp']} | {r['reps']} | {r['mean_vr']} "
            f"| {r['z1_size']} | {r['z2_size']} "
            f"| [{r['z2_ci95'][0]}, {r['z2_ci95'][1]}] "
            f"| {_judge(r['z2_size'])} |")
    lines += ['', '## Little', '',
              '| T | N | dgp | missing_rate | reps | size/power | 95% CI '
              '| NaN | mean_df | mean_diag_sigma | J2 |',
              '|---|---|---|---|---|---|---|---|---|---|---|']
    for r in little:
        stat = r.get('size', r.get('power'))
        mr = 'MAR' if r.get('missing_rate') is None else r['missing_rate']
        lines.append(
            f"| {r['T']} | {r['N']} | {r['dgp']} | {mr} | {r['reps']} "
            f"| {stat} | [{r['ci95'][0]}, {r['ci95'][1]}] "
            f"| {r.get('nan_count', 'n/a')} | {r.get('mean_df', 'n/a')} "
            f"| {r.get('mean_diag_sigma', 'n/a')} | "
            f"{_judge(stat) if r['dgp'] == 'MCAR' else 'n/a'} |")
    lines += ['', '## J2 判定', '',
              f"- DF size max: {result['judgement']['df_size_max']} -> "
              f"{result['judgement']['df_pass']}",
              f"- VR z2 size max by DGP: "
              f"{result['judgement']['vr_z2_size_max_by_dgp']} -> "
              f"{result['judgement']['vr_z2_pass']}",
              f"- Little MCAR size max: "
              f"{result['judgement']['little_mcar_size_max']} -> "
              f"{result['judgement']['little_pass']}",
              '']
    (OUT_DIR / 'p036_size_calibration.md').write_text(
        '\n'.join(lines), encoding='utf-8')
    print('[calibration] -> out/p036_size_calibration.{json,md}')
    print(json.dumps(result['judgement'], ensure_ascii=False))


if __name__ == '__main__':
    main()
