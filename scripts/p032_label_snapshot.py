# -*- coding: utf-8 -*-
"""P-032 Premium health 口径校准 — 真实数据标签快照与 before/after 对比.

数据: E:\\Ashare_data (与 verify_layer3_hac_real.py 同口径: 月末 FM + 下月前瞻收益,
上市满 250 交易日, 横截面 winsorize 1/99 + z-score).

用法:
    python scripts/p032_label_snapshot.py --mode before --output out/p032_label_snapshot_before.json
    python scripts/p032_label_snapshot.py --mode after  --output out/p032_label_snapshot_after.json
    python scripts/p032_label_snapshot.py --compare out/p032_label_snapshot_before.json \
            out/p032_label_snapshot_after.json

after 快照额外记录 legacy_abs 读数 (has_decay_legacy / half_life_legacy /
decay_p_legacy / decay_n_used_legacy), 由 `_detect_decay(lambda_hat, mode='legacy_abs')`
取得。compare 时机械校验 after(legacy_abs) ≈ before(旧代码): has_decay 逐项相等,
half_life 相对差 <= 1e-9 —— 任何不一致 = legacy 复现有误, 先修再归因 (IMPL §5.1 V-2).
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

import numpy as np

from factor_pipeline.modules.factor_health import FactorHealthDiagnoser
from verify_layer3_hac_real import (
    DATA_ROOT, load_market, build_eligible, month_end, cross_section_prep,
)

NEW_KEYS = (
    'decay_basis', 'decay_sign_anchor', 'decay_hac_lag', 'decay_n_used',
    'fm_t_stat', 'fm_t_basis', 'fm_t_n_valid', 'fm_t_hac_lag',
    'premium_sign_flip_rate', 'premium_nonpositive_share',
    'premium_sign_unstable',
)


def build_factors(adj_price, amount):
    """日频滚动因子 (右对齐, 只用 <=t); 6 个: base 4 + momentum_3m + high_52w."""
    log_ret = np.log(adj_price).diff()
    amt = amount.where(amount > 0)
    return {
        'momentum_1m': log_ret.rolling(21, min_periods=15).sum(),
        'reversal_1w': -log_ret.rolling(5, min_periods=4).sum(),
        'volatility_1m': -log_ret.rolling(21, min_periods=15).std(),
        'amihud_1m': -(log_ret.abs() / amt).rolling(21, min_periods=15).mean() * 1e8,
        'momentum_3m': log_ret.rolling(63, min_periods=45).sum(),
        'high_52w': adj_price / adj_price.rolling(252, min_periods=200).max(),
    }


def _jsonable(v):
    if isinstance(v, (bool, str)) or v is None:
        return v
    if isinstance(v, (int, np.integer)):
        return int(v)
    if isinstance(v, (float, np.floating)):
        f = float(v)
        return f if np.isfinite(f) else None
    return v


def _row(name, diag, d, legacy):
    row = {
        'factor': name,
        'premium_health': d['premium_health'],
        'diagnosis': d['diagnosis'],
        'half_life': _jsonable(d.get('half_life')),
        'has_decay': bool(legacy.get('has_decay')),
        'premium_mean': _jsonable(d.get('premium_mean')),
        'premium_std': _jsonable(d.get('premium_std')),
        'n_valid': int(np.isfinite(diag.estimator._beta_raw).sum()),
    }
    for k in NEW_KEYS:
        row[k] = _jsonable(d.get(k))
    return row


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
    print('P-032 label snapshot [%s] — %s, bandwidth=%d'
          % (args.mode, root.name, args.bandwidth))
    print('=' * 100)
    for name, fac in factors.items():
        f_p, r_p = cross_section_prep(month_end(fac), ret_m, eligible)
        diag = FactorHealthDiagnoser(bandwidth=args.bandwidth, alpha=args.alpha)
        d = diag.diagnose(f_p, r_p, return_type='static')
        lam = d['lambda_hat']
        beta = diag.estimator._beta_raw
        if args.mode == 'after':
            td_prod = diag._detect_decay(beta)                  # 新口径 (raw)
            legacy = diag._detect_decay(lam, mode='legacy_abs')  # 旧口径复现
        else:
            td_prod = diag._detect_decay(lam)   # 旧口径 = 改动前生产口径
            legacy = td_prod

        row = _row(name, diag, d, td_prod)
        row['half_life'] = _jsonable(td_prod.get('half_life'))
        if args.mode == 'after':
            row['has_decay_legacy'] = bool(legacy.get('has_decay'))
            row['half_life_legacy'] = _jsonable(legacy.get('half_life'))
            row['decay_p_legacy'] = _jsonable(legacy.get('decay_p_value'))
            row['decay_n_used_legacy'] = _jsonable(legacy.get('decay_n_used'))
        rows.append(row)
        print('%-15s health=%-13s half_life=%-10s fm_t=%-8s sign_unstable=%s'
              % (name, row['premium_health'], str(row['half_life']),
                 str(row['fm_t_stat']), row['premium_sign_unstable']))

    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(rows, ensure_ascii=False, indent=2),
                   encoding='utf-8')
    print('\nJSON -> %s' % out)


def _load_rows(path):
    return {r['factor']: r for r in
            json.loads(Path(path).read_text(encoding='utf-8'))}


def compare(before_path, after_path):
    before = _load_rows(before_path)
    after = _load_rows(after_path)
    assert set(before) == set(after), '因子集不一致'

    lines = [
        '# P-032 标签口径 diff（before → after）',
        '',
        '- before: 旧口径（平滑 λ̂ + abs + lag min(4,n//4)）',
        '- after: 新口径（raw β_t + 符号锚定/门 + NW1994；FM t = raw/HAC）',
        '- legacy 保真断言: after(legacy_abs).has_decay == before.has_decay，'
        'half_life 相对差 ≤ 1e-9',
        '',
    ]
    failures = []
    for name in before:
        b, a = before[name], after[name]
        # V-2: legacy 复现保真
        if bool(a['has_decay_legacy']) != bool(b['has_decay']):
            failures.append('%s: legacy has_decay %s != before %s'
                            % (name, a['has_decay_legacy'], b['has_decay']))
        if b['half_life'] is None:
            if a['half_life_legacy'] is not None:
                failures.append('%s: legacy half_life %s != before None'
                                % (name, a['half_life_legacy']))
        else:
            rel = abs(a['half_life_legacy'] - b['half_life']) / max(
                1.0, abs(b['half_life']))
            if rel > 1e-9:
                failures.append('%s: legacy half_life rel=%.3e > 1e-9'
                                % (name, rel))

    if failures:
        raise SystemExit('legacy 保真断言失败:\n' + '\n'.join(failures))

    fmt = ('| %-14s | %-13s | %-13s | %-10s | %-9s | %-8s | %-10s | %s |'
           % ('factor', 'before health', 'after health', 'half_life',
              'fm_t', 'flip', 'sign_unstable', 'has_decay b→a'))
    lines += ['| factor | before health | after health | half_life (b→a) '
              '| fm_t | flip | sign_unstable | has_decay b→a |',
              '|---|---|---|---|---|---|---|---|']
    print(fmt)
    print('-' * len(fmt))
    for name in before:
        b, a = before[name], after[name]
        row = ('| %-14s | %-13s | %-13s | %-8s→%-8s | %-9s | %-8s | %-10s | %s→%s |'
               % (name, b['premium_health'], a['premium_health'],
                  str(b['half_life']), str(a['half_life']),
                  str(a['fm_t_stat']), str(a['premium_sign_flip_rate']),
                  str(a['premium_sign_unstable']),
                  b['has_decay'], a['has_decay']))
        lines.append(row)
        print(row.replace('|', ' '))
    lines += ['', '## 既有键读数', '',
              '| factor | before diagnosis | after diagnosis | premium_mean b→a | premium_std b→a |',
              '|---|---|---|---|---|']
    for name in before:
        b, a = before[name], after[name]
        lines.append('| %s | %s | %s | %s→%s | %s→%s |'
                     % (name, b['diagnosis'], a['diagnosis'],
                        b['premium_mean'], a['premium_mean'],
                        b['premium_std'], a['premium_std']))
    lines += ['', '## legacy 保真断言', '',
              '全部 6 因子: `after(legacy_abs).has_decay == before.has_decay` 且 '
              'half_life 相对差 ≤ 1e-9 —— **PASS**（旧口径可机械复现）。']

    out = Path('out/p032_label_diff.md')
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
        compare(args.compare[0], args.compare[1])
        return
    if not args.output:
        raise SystemExit('--output 必填 (或用 --compare BEFORE AFTER)')
    snapshot(args)


if __name__ == '__main__':
    main()
