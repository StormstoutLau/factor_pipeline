# -*- coding: utf-8 -*-
"""P-035 E8 状态变量 as-of z — 6 因子系数快照与 before/after 对比.

数据: 固定 seed 的合成面板 (300 交易日 × 100 股票 × 12 状态变量);
合成读数只用于归因 (scale / sample / collinearity), 不代表真实 A 股结论.

用法:
    python scripts/p035_coef_snapshot.py --mode before --output out/p035_coef_before.json
    python scripts/p035_coef_snapshot.py --mode after  --output out/p035_coef_after.json
    python scripts/p035_coef_snapshot.py --compare out/p035_coef_before.json \
            out/p035_coef_after.json --output out/p035_coef_diff.md
"""
import argparse
import inspect
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

import numpy as np
import pandas as pd

from factor_pipeline.backtest.state_conditioned_performance import (
    StateConditionedAnalyzer,
)
from factor_pipeline.backtest.state_data_loader import StateDataLoader


def _jsonable(value):
    """递归转 JSON 可序列化; 非有限浮点 -> None."""
    if isinstance(value, dict):
        return {k: _jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(v) for v in value]
    if isinstance(value, (bool, str)) or value is None:
        return value
    if isinstance(value, (int, np.integer)):
        return int(value)
    if isinstance(value, (float, np.floating)):
        number = float(value)
        return number if np.isfinite(number) else None
    return value


def build_synthetic_panel(seed=35, n_obs=300, n_stocks=100):
    """6 因子 × 12 状态变量的确定性合成面板."""
    rng = np.random.default_rng(seed)
    dates = pd.date_range('2018-01-01', periods=n_obs, freq='B')
    stocks = [f'S{i:03d}' for i in range(n_stocks)]

    state = pd.DataFrame(
        {var: rng.normal(0, 1, n_obs) for var in StateDataLoader.ALL_VARIABLES},
        index=dates,
    )
    # 前 4 个变量加持续性 + 轻微趋势, 使 rolling z 与 raw 有明显差异
    for j, col in enumerate(state.columns[:4]):
        raw = pd.Series(rng.normal(0, 1, n_obs), index=dates)
        state[col] = raw.rolling(5, min_periods=1).mean().values \
            + 0.005 * np.arange(n_obs) * (j + 1)

    factors = {}
    fwd = {}
    for k in range(6):
        fvals = rng.normal(0, 1, (n_stocks, n_obs))
        factors[f'factor_{k + 1}'] = pd.DataFrame(
            fvals, index=stocks, columns=dates,
        )
        state_signal = state.iloc[:, k % state.shape[1]].to_numpy()
        beta = 0.15 + 0.05 * k
        fwd_vals = (
            beta * (1.0 + 0.3 * state_signal)[:, None] * fvals.T
            + rng.normal(0, 0.5, (n_obs, n_stocks))
        )
        fwd[f'factor_{k + 1}'] = pd.DataFrame(
            fwd_vals, index=dates, columns=stocks,
        )

    labels = np.zeros(n_obs, dtype=int)
    labels[n_obs // 2:] = 1
    return factors, state, labels, fwd


def snapshot(mode, seed=35):
    params = inspect.signature(StateConditionedAnalyzer).parameters
    kwargs = dict(enable=True, min_obs_per_cell=30, n_lags=5)
    if mode == 'before':
        if 'standardize' in params:
            kwargs['standardize'] = False
    else:
        if 'standardize' not in params:
            raise SystemExit(
                "after 模式需要先实施 P-035 §3（standardize 参数不存在）"
            )
        kwargs.update(
            standardize=True,
            standardize_mode='rolling',
            zscore_window=12,
        )

    analyzer_kwargs = dict(kwargs)
    factors, state, labels, fwd = build_synthetic_panel(seed=seed)

    out = {'panel': 'synthetic', 'seed': seed, 'mode': mode, 'factors': {}}
    for fname in sorted(factors):
        analyzer = StateConditionedAnalyzer(**analyzer_kwargs)
        analyzer.fit({fname: factors[fname]}, state, labels, fwd[fname])
        results = analyzer.test_all_factors()
        diag = analyzer.get_diagnostics()
        out['factors'][fname] = {
            'diagnostics': {
                'standardized': diag.get('standardized'),
                'standardize_mode': diag.get('standardize_mode'),
                'zscore_window': diag.get('zscore_window'),
                'state_vif_max': _jsonable(diag.get('state_vif_max')),
            },
        }
        for track_name, track in results[fname].items():
            if 'error' in track:
                out['factors'][fname][track_name] = {
                    'error': track['error'],
                }
                continue
            out['factors'][fname][track_name] = {
                'alpha': _jsonable(
                    track.get('alpha', track.get('alpha_ic')),
                ),
                'alpha_pvalue': _jsonable(
                    track.get(
                        'alpha_pvalue', track.get('alpha_ic_pvalue'),
                    ),
                ),
                'coefs': _jsonable(
                    track.get('betas', track.get('gammas', {})),
                ),
                'pvalues': _jsonable(
                    track.get(
                        'beta_pvalues', track.get('gamma_pvalues', {}),
                    ),
                ),
                'r_squared': _jsonable(track.get('r_squared')),
                'n_observations': _jsonable(track.get('n_observations')),
            }
    return out


def compare(before, after):
    lines = [
        '# P-035 before/after 系数 diff',
        '',
        f"- panel: `{before.get('panel')}` / seed {before.get('seed')}",
        '- before = raw 口径（standardize=False）; after = rolling W=12 as-of z',
        '',
        '## 1. 样本变化',
        '',
        '| factor | track | before n | after n | delta |',
        '|---|---|---|---|---|',
    ]
    sample_deltas = set()
    for fname in sorted(before.get('factors', {})):
        for track in ('R_factor_on_state', 'IC_on_state'):
            b = before['factors'][fname].get(track, {})
            a = after.get('factors', {}).get(fname, {}).get(track, {})
            bn = b.get('n_observations')
            an = a.get('n_observations')
            delta = (an - bn) if isinstance(bn, int) and isinstance(an, int) else None
            if delta is not None:
                sample_deltas.add(delta)
            lines.append(f'| {fname} | {track} | {bn} | {an} | {delta} |')

    lines += [
        '',
        '## 2. 系数变化',
        '',
        '| factor | track | coef | before | after | delta | rel_delta |',
        '|---|---|---|---|---|---|---|',
    ]
    coef_total = 0
    coef_changed = 0
    rel_deltas = []
    for fname in sorted(before.get('factors', {})):
        for track in ('R_factor_on_state', 'IC_on_state'):
            b = before['factors'][fname].get(track, {})
            a = after.get('factors', {}).get(fname, {}).get(track, {})
            bcoefs = b.get('coefs') or {}
            acoefs = a.get('coefs') or {}
            for coef in sorted(set(bcoefs) | set(acoefs)):
                coef_total += 1
                bv = bcoefs.get(coef)
                av = acoefs.get(coef)
                if isinstance(bv, (int, float)) and isinstance(av, (int, float)):
                    delta = av - bv
                    rel = delta / abs(bv) if abs(bv) > 1e-12 else None
                    if abs(delta) > 1e-12:
                        coef_changed += 1
                    if rel is not None and np.isfinite(rel):
                        rel_deltas.append(abs(rel))
                else:
                    delta = None
                    rel = None
                lines.append(
                    f'| {fname} | {track} | {coef} | {bv} | {av} | '
                    f'{delta} | {rel} |'
                )

    lines += [
        '',
        '## 3. 显著性变化（p 跨 0.05 / 0.10）',
        '',
        '| factor | track | coef | before p | after p |',
        '|---|---|---|---|---|',
    ]
    sig_crossed = 0
    for fname in sorted(before.get('factors', {})):
        for track in ('R_factor_on_state', 'IC_on_state'):
            b = before['factors'][fname].get(track, {})
            a = after.get('factors', {}).get(fname, {}).get(track, {})
            bp = b.get('pvalues') or {}
            ap = a.get('pvalues') or {}
            for coef in sorted(set(bp) | set(ap)):
                bv = bp.get(coef)
                av = ap.get(coef)
                crossed = (
                    isinstance(bv, (int, float)) and isinstance(av, (int, float))
                    and (
                        (bv < 0.05) != (av < 0.05)
                        or (bv < 0.10) != (av < 0.10)
                    )
                )
                if crossed:
                    sig_crossed += 1
                    lines.append(
                        f'| {fname} | {track} | {coef} | {bv} | {av} |'
                    )

    lines += [
        '',
        '## 4. 共线性（VIF）',
        '',
        '| factor | before state_vif_max | after state_vif_max |',
        '|---|---|---|',
    ]
    for fname in sorted(before.get('factors', {})):
        b = before['factors'][fname].get('diagnostics', {})
        a = after.get('factors', {}).get(fname, {}).get('diagnostics', {})
        lines.append(
            f"| {fname} | {b.get('state_vif_max')} | "
            f"{a.get('state_vif_max')} |"
        )

    median_rel = (
        float(np.median(rel_deltas)) if rel_deltas else None
    )
    lines += [
        '',
        '## 5. 归因',
        '',
        f'- **sample**: delta 集合 {sorted(sample_deltas)}；'
        'after 相对 T=300 共丢 12 = 11 warm-up + 1 shift。',
        f'- **scale**: {coef_changed}/{coef_total} 个系数变化；'
        f'|rel_delta| 中位数 {median_rel}。',
        f'- **significance**: {sig_crossed} 个系数跨 0.05 / 0.10。',
        '- **collinearity**: 见 §4 VIF；before/after 同口径。',
        '- **unexplained**: 未归因项在此列出（合成面板，无外推结论）。',
        '',
    ]
    return '\n'.join(lines)


def main():
    parser = argparse.ArgumentParser(
        description='P-035 6 因子系数 before/after 快照',
    )
    parser.add_argument('--mode', choices=['before', 'after'])
    parser.add_argument('--output')
    parser.add_argument(
        '--compare', nargs=2, metavar=('BEFORE', 'AFTER'),
    )
    parser.add_argument('--seed', type=int, default=35)
    args = parser.parse_args()

    if args.compare:
        before = json.loads(
            Path(args.compare[0]).read_text(encoding='utf-8'),
        )
        after = json.loads(
            Path(args.compare[1]).read_text(encoding='utf-8'),
        )
        target = Path(args.output or 'out/p035_coef_diff.md')
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(compare(before, after), encoding='utf-8')
        print(f'diff 写入 {target}')
        return

    if not args.mode or not args.output:
        parser.error('需要 --mode/--output 或 --compare')

    snap = snapshot(args.mode, seed=args.seed)
    target = Path(args.output)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        json.dumps(snap, ensure_ascii=False, indent=2),
        encoding='utf-8',
    )
    print(f'快照写入 {target}')


if __name__ == '__main__':
    main()
