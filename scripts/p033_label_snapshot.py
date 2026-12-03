# -*- coding: utf-8 -*-
"""P-033 符号门噪声稳健化 — 真实 6 因子标签快照与 before/after 对比.

before: v3.11.5 raw 门; after: v3.11.6 平滑 λ̂ 门.
legacy 保真基线: out/p032_label_snapshot_before.json —— 其 has_decay / half_life
为 3.11.4 旧生产口径（对 λ̂ 的 abs 拟合）, 即 `mode='legacy_abs'` 的复现目标
(IMPL §3.5 P2-1: 不得用 p033 自身 before 的 has_decay 作基线, 那是 raw 门口径).

用法:
    python scripts/p033_label_snapshot.py --mode before --output out/p033_label_before.json
    python scripts/p033_label_snapshot.py --mode after  --output out/p033_label_after.json
    python scripts/p033_label_snapshot.py --compare out/p033_label_before.json \
            out/p033_label_after.json --output out/p033_label_diff.md
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np

from factor_pipeline.modules.factor_health import (  # noqa: E402
    FactorHealthDiagnoser,
    _premium_sign_stats,
)
from verify_layer3_hac_real import (  # noqa: E402
    DATA_ROOT, load_market, build_eligible, month_end, cross_section_prep,
)
from p032_label_snapshot import build_factors, _jsonable  # noqa: E402

LEGACY_BASELINE = ROOT / 'out' / 'p032_label_snapshot_before.json'


def _row(name, diag, res):
    lam = res['lambda_hat']
    beta = diag.estimator._beta_raw
    raw_stats = _premium_sign_stats(beta)
    lam_stats = _premium_sign_stats(lam)
    td_raw = diag._detect_decay(beta)                     # 生产口径 (before=raw / after=λ̂)
    legacy = diag._detect_decay(lam, mode='legacy_abs')   # 旧口径复现
    return {
        'factor': name,
        'premium_health': res['premium_health'],
        'diagnosis': res['diagnosis'],
        'premium_sign_flip_rate': _jsonable(res['premium_sign_flip_rate']),
        'premium_nonpositive_share': _jsonable(
            res['premium_nonpositive_share']),
        'premium_sign_unstable': bool(res['premium_sign_unstable']),
        'raw_sign_flip_rate': _jsonable(raw_stats['sign_flip_rate']),
        'raw_nonpositive_share': _jsonable(raw_stats['nonpositive_share']),
        'raw_sign_unstable': bool(raw_stats['sign_unstable']),
        'lambda_sign_flip_rate': _jsonable(lam_stats['sign_flip_rate']),
        'lambda_nonpositive_share': _jsonable(lam_stats['nonpositive_share']),
        'lambda_sign_unstable': bool(lam_stats['sign_unstable']),
        'decay_sign_anchor': _jsonable(td_raw['decay_sign_anchor']),
        'decay_sign_flip_rate': _jsonable(td_raw['decay_sign_flip_rate']),
        'decay_nonpositive_share': _jsonable(
            td_raw['decay_nonpositive_share']),
        'decay_sign_unstable': bool(td_raw['decay_sign_unstable']),
        'has_decay': bool(td_raw['has_decay']),
        'half_life': _jsonable(res['half_life']),
        'decay_p_value': _jsonable(td_raw['decay_p_value']),
        'decay_n_used': int(td_raw['decay_n_used']),
        'fm_t_stat': _jsonable(res['fm_t_stat']),
        'premium_mean': _jsonable(res['premium_mean']),
        'premium_std': _jsonable(res['premium_std']),
        'n_valid': int(np.isfinite(beta).sum()),
        'has_decay_legacy': bool(legacy['has_decay']),
        'half_life_legacy': _jsonable(legacy['half_life']),
    }


def snapshot(args):
    root = Path(args.data_root)
    if not root.exists():
        raise SystemExit('数据根不存在: %s' % root)

    close, adj, amount, list_date = load_market(str(root))
    adj_price = close * adj
    eligible = month_end(build_eligible(close, list_date).astype(float)) > 0
    factors = build_factors(adj_price, amount)
    price_m = month_end(adj_price)
    ret_m = price_m.shift(-1) / price_m - 1.0

    rows = []
    print('=' * 100)
    print('P-033 label snapshot [%s] — %s, bandwidth=%d'
          % (args.mode, root.name, args.bandwidth))
    print('=' * 100)
    for name, fac in factors.items():
        f_p, r_p = cross_section_prep(month_end(fac), ret_m, eligible)
        diag = FactorHealthDiagnoser(bandwidth=args.bandwidth,
                                     alpha=args.alpha)
        res = diag.diagnose(f_p, r_p, return_type='static')
        row = _row(name, diag, res)
        rows.append(row)
        print('%-15s health=%-13s gate_unstable=%-5s raw=%-5s lam=%-5s '
              'has_decay=%-5s hl=%s'
              % (name, row['premium_health'], row['decay_sign_unstable'],
                 row['raw_sign_unstable'], row['lambda_sign_unstable'],
                 row['has_decay'], row['half_life']))

    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(rows, ensure_ascii=False, indent=2),
                   encoding='utf-8')
    print('\nJSON -> %s' % out)


def _load_rows(path):
    return {r['factor']: r for r in
            json.loads(Path(path).read_text(encoding='utf-8'))}


def _attribution(b, a):
    tags = []
    if b['premium_health'] == a['premium_health']:
        tags.append('unchanged')
    elif a['premium_health'] == 'stable' and b['premium_health'] == 'suspect':
        if b['raw_sign_unstable'] and not a['lambda_sign_unstable']:
            tags.append('gate_basis')
    if not b['has_decay'] and a['has_decay']:
        tags.append('td_recovered')
    if b['has_decay'] and not a['has_decay']:
        tags.append('td_lost')
    if b['fm_t_stat'] == a['fm_t_stat']:
        tags.append('fm_t_unchanged')
    if not tags:
        tags.append('unexplained')
    return '+'.join(tags)


def compare(before_path, after_path, output_path):
    before = _load_rows(before_path)
    after = _load_rows(after_path)
    assert set(before) == set(after), '因子集不一致'

    baseline = _load_rows(LEGACY_BASELINE)
    failures = []
    for name in before:
        a, base = after[name], baseline[name]
        if bool(a['has_decay_legacy']) != bool(base['has_decay']):
            failures.append('%s: legacy has_decay %s != p032 before %s'
                            % (name, a['has_decay_legacy'],
                               base['has_decay']))
        if base['half_life'] is None:
            if a['half_life_legacy'] is not None:
                failures.append('%s: legacy half_life %s != p032 before None'
                                % (name, a['half_life_legacy']))
        else:
            rel = abs(a['half_life_legacy'] - base['half_life']) / max(
                1.0, abs(base['half_life']))
            if rel > 1e-9:
                failures.append('%s: legacy half_life rel=%.3e > 1e-9'
                                % (name, rel))
    if failures:
        raise SystemExit('legacy 保真断言失败:\n' + '\n'.join(failures))

    pairs = {}
    for name in before:
        key = '%s → %s' % (before[name]['premium_health'],
                           after[name]['premium_health'])
        pairs[key] = pairs.get(key, 0) + 1

    lines = [
        '# P-033 标签口径 diff（before → after）',
        '',
        '- before: v3.11.5 raw β_t 符号门',
        '- after: v3.11.6 平滑 λ̂ 符号门（阈值继承 0.25 / 0.30）',
        '- legacy 保真基线: `out/p032_label_snapshot_before.json`（3.11.4 旧口径）',
        '',
        '## 标签转移',
        '',
        '| 转移 | 因子数 |',
        '|---|---|',
    ]
    for k, v in pairs.items():
        lines.append('| %s | %d |' % (k, v))

    lines += [
        '',
        '## 逐因子读数',
        '',
        '| factor | health b→a | raw flip / nonpos | λ̂ flip / nonpos | '
        'gate unstable b→a | has_decay b→a | half_life b→a | 归因 |',
        '|---|---|---|---|---|---|---|',
    ]
    print('%-15s %-20s %-10s %-10s %-8s %s'
          % ('factor', 'health b→a', 'raw_flip', 'lam_flip', 'gate', 'attr'))
    for name in before:
        b, a = before[name], after[name]
        attr = _attribution(b, a)
        line = ('| %s | %s→%s | %.4f / %.4f | %.4f / %.4f | %s→%s | '
                '%s→%s | %s→%s | %s |'
                % (name, b['premium_health'], a['premium_health'],
                   b['raw_sign_flip_rate'], b['raw_nonpositive_share'],
                   a['lambda_sign_flip_rate'], a['lambda_nonpositive_share'],
                   b['decay_sign_unstable'], a['decay_sign_unstable'],
                   b['has_decay'], a['has_decay'],
                   b['half_life'], a['half_life'], attr))
        lines.append(line)
        print('%-15s %-20s %-10.4f %-10.4f %-8s %s'
              % (name, '%s→%s' % (b['premium_health'], a['premium_health']),
                 b['raw_sign_flip_rate'], a['lambda_sign_flip_rate'],
                 '%s→%s' % (b['decay_sign_unstable'],
                            a['decay_sign_unstable']), attr))

    lines += [
        '',
        '## 门状态对照',
        '',
        '| factor | raw 门 | λ̂ 门 | after 实际 |',
        '|---|---|---|---|',
    ]
    for name in after:
        a = after[name]
        lines.append('| %s | %s | %s | %s |'
                     % (name, a['raw_sign_unstable'],
                        a['lambda_sign_unstable'],
                        a['decay_sign_unstable']))

    lines += [
        '',
        '## legacy 保真断言',
        '',
        '全部 6 因子: `after(legacy_abs).has_decay == '
        'p032_label_snapshot_before.has_decay` 且 half_life 相对差 ≤ 1e-9 '
        '—— **PASS**（旧口径可机械复现）。',
    ]

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print('\ndiff -> %s' % out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--data-root', default=DATA_ROOT)
    ap.add_argument('--bandwidth', type=int, default=12)
    ap.add_argument('--alpha', type=float, default=0.05)
    ap.add_argument('--mode', choices=('before', 'after'), default='before')
    ap.add_argument('--output', default=None)
    ap.add_argument('--compare', nargs=2, default=None,
                    metavar=('BEFORE', 'AFTER'))
    args = ap.parse_args()

    if args.compare:
        compare(args.compare[0], args.compare[1],
                args.output or 'out/p033_label_diff.md')
        return
    if not args.output:
        raise SystemExit('--output 必填 (或用 --compare BEFORE AFTER)')
    snapshot(args)


if __name__ == '__main__':
    main()
