# -*- coding: utf-8 -*-
"""P-057 流动性 regime / 极端月 exQ1 容量压力测试（独立研究脚本）。

背景（PROJECT_STATUS §2 roadmap #5）：
    v3.8.0 已交付 regime_capacity / κ 三情景 / AveW 多窗机制，v3.8.1
    分钟面板接线已完成，但真实 regime 复算尚未立项。
    旧容量报告 §8 明确披露 ADV 未预测、容量对流动性 regime 敏感、
    样本含极端流动性收缩（2024-02），需压力测试。

口径（用户裁决 2026-12-16：U-1=A / U-2=A / U-3=A / U-4=A）：
    exQ1_EW_tradable；regime=月末全市场 21 日 ADV 合计五分位
    （Q1 最差 → Q5）；极端月 2024-02 + 样本最差月 2024-08；
    κ∈{1.0,1.5,2.0} 作用于最差 regime p95；AveW 24/36/48/60 窗；
    主口径 h=1，附 h=2/3 容量缩放对照；不改生产默认路径、
    不升版本（保持 3.18.3）；输出严格 JSON + 新建独立报告。
"""
import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = Path(__file__).resolve().parent
for _path in (str(REPO_ROOT.parent), str(REPO_ROOT), str(SCRIPTS)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import verify_capacity_impact as vci  # noqa: E402
import p056_multiday_capacity as p056  # noqa: E402
from backtest.execution.config import CalibrationConfig  # noqa: E402
from backtest.execution.shell.runner import (  # noqa: E402
    apply_kappa,
    average_capacity,
    regime_capacity,
)

REPORT_DATE = '2026-12-16'
VARIANT = 'exQ1_EW_tradable'
CAP_LEVELS = (0.05, 0.10, 0.20)
DEFAULT_HORIZONS = (1, 2, 3)
N_REGIMES = 5
REGIME_LABELS = ('Q1', 'Q2', 'Q3', 'Q4', 'Q5')
EXTREME_MONTHS = (('2024-02', 'legacy_extreme'),
                  ('2024-08', 'worst_liquidity_month'))
KAPPA_SCENARIOS = (1.0, 1.5, 2.0)
AUM_REF = 1e10
DEFAULT_CALIBRATION = REPO_ROOT / 'out' / 'p056_capacity_calibration.json'
FALLBACK_CALIBRATION = REPO_ROOT / 'out' / 'capacity_calibration.json'
DEFAULT_OUTPUT = REPO_ROOT / 'out' / 'p057_regime_capacity.json'
ANCHOR_PATH = REPO_ROOT / 'out' / 'capacity_impact.json'


def assign_regimes(amt_total, n_bins=N_REGIMES, labels=REGIME_LABELS):
    """按全市场成交额合计五分位分桶（Q1 最差 → Q5 最优）。"""
    s = pd.Series(amt_total, dtype=float)
    if s.empty:
        raise ValueError('amt_total 为空')
    if not np.isfinite(s.to_numpy(dtype=float)).all():
        raise ValueError('amt_total 含非有限值')
    if len(s) < int(n_bins):
        raise ValueError('样本月数 %d < 分桶数 %d' % (len(s), int(n_bins)))
    if len(labels) != int(n_bins):
        raise ValueError('labels 长度 %d 与 n_bins %d 不一致'
                         % (len(labels), int(n_bins)))
    ranked = s.rank(method='first')
    return pd.qcut(ranked, int(n_bins), labels=list(labels))


def regime_capacity_table(part_at_ref, traded, rows, aum_ref=AUM_REF,
                          cap_levels=CAP_LEVELS, amt_rank=None):
    """给定 AUM 锚点参与率面板与月份子集 → 分位/容量/（可选）分层容量。"""
    rows_idx = pd.Index(rows)
    part_s = part_at_ref.reindex(rows_idx)
    traded_s = traded.reindex(rows_idx)
    quantiles = p056.participation_quantiles(part_s, traded_s)
    finite_mask = (
        (traded_s.to_numpy(dtype=float) > 0.0)
        & np.isfinite(part_s.to_numpy(dtype=float)))
    capacities = {}
    for cap in cap_levels:
        key = '%.2f' % float(cap)
        capacities[key] = {
            'p95': vci.capacity_from_p95(
                quantiles['p95'], aum_ref, float(cap)),
            'p99': vci.capacity_from_p95(
                quantiles['p99'], aum_ref, float(cap)),
        }
    out = {
        'n_months': int(len(rows_idx)),
        'n_cells': int(finite_mask.sum()),
        'p50': quantiles['p50'],
        'p95': quantiles['p95'],
        'p99': quantiles['p99'],
        'breach_1x': quantiles['breach_1x'],
        'capacity': capacities,
    }
    if amt_rank is not None:
        out['tiers'] = vci.tier_capacity(
            traded_s, part_s, amt_rank.reindex(rows_idx), aum_ref)
    return out


def kappa_scenarios(worst_p95, aum_ref=AUM_REF, cap_levels=CAP_LEVELS,
                    kappas=KAPPA_SCENARIOS):
    """co-impact 情景：最差 regime p95 按 κ 放大后重算 容量。"""
    out = {}
    for cap in cap_levels:
        cap_key = '%.2f' % float(cap)
        out[cap_key] = {}
        for kappa in sorted(set(float(k) for k in kappas)):
            key = '%.1f' % kappa
            out[cap_key][key] = apply_kappa(
                float(worst_p95), aum_ref, float(cap), kappa,
                vci.capacity_from_p95)
    return out


def window_capacity_profile(part_at_ref, windows=(24, 36, 48, 60),
                            aum_ref=AUM_REF, cap=0.10):
    """滚动窗长 p95 参与率中位数 → 容量 → AveW（等权均值 + 漂移降级）。"""
    part = part_at_ref
    out = {
        'cap': float(cap),
        'windows': {},
        'avew': {
            'avew': None,
            'weights': [],
            'spread': None,
            'degraded': False,
            'primary': None,
            'evidence_warnings': [],
        },
    }
    window_caps = {}
    for width in windows:
        width = int(width)
        points = []
        for i in range(max(0, len(part) - width + 1)):
            vals = part.iloc[i:i + width].to_numpy(dtype=float).ravel()
            ok = np.isfinite(vals) & (vals > 0.0)
            vals = vals[ok]
            if vals.size:
                points.append(float(np.percentile(vals, 95)))
        if points:
            median_p95 = float(np.median(points))
            cap_value = vci.capacity_from_p95(
                median_p95, aum_ref, float(cap))
            window_caps[str(width)] = cap_value
            out['windows'][str(width)] = {
                'width': width,
                'n_points': int(len(points)),
                'median_p95': median_p95,
                'capacity': cap_value,
            }
        else:
            out['windows'][str(width)] = {
                'width': width,
                'n_points': 0,
                'median_p95': None,
                'capacity': None,
            }
    if window_caps:
        avg = average_capacity(list(window_caps.values()))
        out['avew'] = {
            'avew': avg.get('avew'),
            'weights': list(avg.get('weights') or []),
            'spread': avg.get('spread'),
            'degraded': bool(avg.get('degraded')),
            'primary': avg.get('primary'),
            'evidence_warnings': list(
                avg.get('evidence_warnings') or []),
        }
    return out


def month_stress(excess, turnover, impact_series, month_ts,
                 fee_bps=vci.FEE_BPS):
    """单月毛超额/手续费/冲击/净超额（AUM=100 亿，h=1 口径）。"""
    ts = pd.Timestamp(month_ts)

    def _pick(series):
        if series is None or ts not in series.index:
            return float('nan')
        try:
            return float(series.loc[ts])
        except (TypeError, ValueError):
            return float('nan')

    ex = _pick(excess)
    turn = _pick(turnover)
    imp = _pick(impact_series)
    fee = (2.0 * turn * float(fee_bps) / 1e4
           if math.isfinite(turn) else float('nan'))
    net = (ex - fee - imp
           if (math.isfinite(ex) and math.isfinite(fee)
               and math.isfinite(imp)) else float('nan'))
    return {
        'month': ts.strftime('%Y-%m-%d'),
        'excess_gross_monthly': ex if math.isfinite(ex) else None,
        'fee_monthly': fee if math.isfinite(fee) else None,
        'impact_monthly': imp if math.isfinite(imp) else None,
        'net_monthly': net if math.isfinite(net) else None,
    }


def extreme_month_block(part_at_ref, traded, adv, month_ts, aum_ref=AUM_REF,
                        cap_levels=CAP_LEVELS, p_cap=0.10, d_max=5):
    """单月极端压力块：分位/容量 + execution_days 分布。"""
    rows = pd.Index([pd.Timestamp(month_ts)])
    block = regime_capacity_table(
        part_at_ref, traded, rows, aum_ref, cap_levels)
    block['execution_days'] = p056.execution_days_profile(
        traded.reindex(rows), adv.reindex(rows), aum_ref,
        p_cap=p_cap, d_max=d_max)
    return block


def capacity_by_horizon(traded, adv, sig, rows, horizons=DEFAULT_HORIZONS,
                        aum_ref=AUM_REF, cap_levels=CAP_LEVELS):
    """同一月份子集在不同 h（均匀拆分）下的容量表（用于 h 倍缩放验证）。"""
    rows_idx = pd.Index(rows)
    traded_s = traded.reindex(rows_idx)
    adv_s = adv.reindex(rows_idx)
    sig_s = sig.reindex(rows_idx)
    out = {}
    for h in horizons:
        h = int(h)
        if h < 1:
            raise ValueError('h 必须 >= 1')
        part_h, _ = vci.impact_panel(
            traded_s, adv_s, sig_s, float(aum_ref) / float(h))
        table = regime_capacity_table(
            part_h, traded, rows_idx, aum_ref, cap_levels)
        out['h%d' % h] = {
            'h': h,
            'capacity': table['capacity'],
            'p95': table['p95'],
            'p99': table['p99'],
        }
    return out


def _package_version():
    try:
        from factor_pipeline import __version__ as version
        return str(version)
    except Exception:
        return 'unknown'


def _nanmean_or_none(values):
    arr = np.asarray(values, dtype=float)
    finite = arr[np.isfinite(arr)]
    return float(finite.mean()) if finite.size else None


def _is_finite_number(value):
    try:
        return value is not None and math.isfinite(float(value))
    except (TypeError, ValueError):
        return False


def _full_sample_stress(base, imp_series, fee_bps=vci.FEE_BPS):
    """全样本 AUM=100 亿 h=1 冲击/净超额（锚点对账口径）。"""
    series = base['series']
    idx = series['ex'].index
    ex = np.asarray(series['ex'], dtype=float)
    turn = np.asarray(series['t'], dtype=float)
    ok_base = np.asarray(series['ok'], dtype=bool)
    imp_arr = imp_series.reindex(idx).to_numpy(dtype=float)
    okm = ok_base & np.isfinite(imp_arr)
    if not okm.any():
        return {
            'excess_gross_annual': None,
            'impact_annual': None,
            'net_annual': None,
            't_net': None,
            'n_months': 0,
        }, None, None, []
    net = (ex[okm] - 2.0 * turn[okm] * float(fee_bps) / 1e4
           - imp_arr[okm])
    excluded_months = [ts.strftime('%Y-%m-%d')
                       for ts, m in zip(idx, okm) if not m]
    return {
        'excess_gross_annual': float(np.nanmean(ex[okm]) * 12.0),
        'impact_annual': float(np.nanmean(imp_arr[okm]) * 12.0),
        'net_annual': float(np.nanmean(net) * 12.0),
        't_net': (float(vci.nw_t(net)) if net.size >= 3 else None),
        'n_months': int(okm.sum()),
    }, imp_arr, okm, excluded_months


def _subset_stress(series, imp_arr, okm, rows, fee_bps=vci.FEE_BPS):
    """regime 月份子集上的描述性冲击/净超额（AUM=100 亿，h=1）。"""
    idx = series['ex'].index
    ex = np.asarray(series['ex'], dtype=float)
    turn = np.asarray(series['t'], dtype=float)
    mask = np.asarray(okm, dtype=bool) & idx.isin(pd.Index(rows))
    if not mask.any():
        return {
            'excess_gross_annual': None,
            'impact_annual': None,
            'net_annual': None,
            't_net': None,
            'n_months': 0,
        }
    net = ex[mask] - 2.0 * turn[mask] * float(fee_bps) / 1e4 - imp_arr[mask]
    return {
        'excess_gross_annual': float(np.nanmean(ex[mask]) * 12.0),
        'impact_annual': float(np.nanmean(imp_arr[mask]) * 12.0),
        'net_annual': float(np.nanmean(net) * 12.0),
        't_net': (float(vci.nw_t(net)) if net.size >= 3 else None),
        'n_months': int(mask.sum()),
    }


def _execution_profile_consistent(profiles, d_max):
    ok = True
    for prof in profiles:
        if prof is None:
            continue
        if prof['n_finite'] + prof['n_infeasible'] != prof['n_trade_cells']:
            ok = False
        for name in ('infeasible_rate', 'share_gt1', 'share_gt2',
                     'share_gt3', 'share_gt4'):
            value = prof.get(name)
            if value is not None and not (0.0 <= value <= 1.0):
                ok = False
        mean_days = prof.get('mean_days')
        if mean_days is not None and not (
                1.0 <= mean_days <= float(d_max) + 1e-12):
            ok = False
    return ok


def build_payload(data_root, calibration_json=None,
                  horizons=DEFAULT_HORIZONS):
    """主计算：全样本基线 + 五分位 regime + 极端月 + κ + AveW + h 缩放。"""
    horizons = [int(h) for h in horizons]
    if not horizons or any(h < 1 for h in horizons):
        raise ValueError('horizons 必须为正整数')
    if 1 not in horizons:
        raise ValueError('horizons 必须包含 1（基线）')
    cfg = CalibrationConfig()
    P = vci.build_panels(data_root)
    spec = dict((name, (kind, kw, tr))
                for name, kind, kw, tr in vci.VARIANTS)[VARIANT]
    w = vci.make_weights(P, spec[0], spec[1], spec[2])
    universe = P['mask'] & P['tradable'] if spec[2] else P['mask']
    base = vci.evaluate(w, P, universe)
    row_sums = w.sum(axis=1)
    weights_row_sum_ok = bool(
        ((np.isclose(row_sums, 0.0) | np.isclose(row_sums, 1.0)).all())
        and float(w.values.min()) >= -1e-12)
    traded = vci.month_trades(w)
    adv = P['amt_m'].reindex_like(w)
    sig = P['sig_m'].reindex_like(w)
    amt_rank = P['amt_rank'].reindex_like(w)
    amt_total = adv.sum(axis=1).dropna()
    bucket = assign_regimes(amt_total)
    calib, cal_warnings = p056.load_calibration(calibration_json)
    c_main = float(calib.get('c_effective') or 0.5)
    if not math.isfinite(c_main) or c_main <= 0.0:
        c_main = 0.5
        cal_warnings.append('main_c_invalid: fallback 0.5')

    part_ref, _ = vci.impact_panel(traded, adv, sig, AUM_REF)
    imp_series = p056.multiday_impact(traded, adv, sig, AUM_REF, 1, c_main)
    full_table = regime_capacity_table(
        part_ref, traded, w.index, AUM_REF, CAP_LEVELS, amt_rank)
    full_stress, imp_arr, okm, excluded_months = _full_sample_stress(
        base, imp_series, vci.FEE_BPS)
    baseline = {
        'base': dict((k, v) for k, v in base.items() if k != 'series'),
        'n_months': int(len(w.index)),
        'n_cells': full_table['n_cells'],
        'p50': full_table['p50'],
        'p95': full_table['p95'],
        'p99': full_table['p99'],
        'breach_1x': full_table['breach_1x'],
        'capacity': full_table['capacity'],
        'tiers': full_table['tiers'],
        'stress_at_ref': full_stress,
        'stress_excluded_months': excluded_months,
    }

    series = base['series']
    ex_series = (series['ex'] if hasattr(series['ex'], 'index')
                 else pd.Series(series['ex'], index=w.index))
    turn_series = (series['t'] if hasattr(series['t'], 'index')
                   else pd.Series(series['t'], index=w.index))
    regimes = {}
    for label in REGIME_LABELS:
        rows = bucket.index[bucket == label]
        table = regime_capacity_table(
            part_ref, traded, rows, AUM_REF, CAP_LEVELS, amt_rank)
        entry = dict(table)
        entry['label'] = label
        entry['months'] = [ts.strftime('%Y-%m-%d') for ts in rows]
        entry['amt_total_mean'] = (
            float(amt_total.reindex(rows).mean())
            if len(rows) else None)
        entry['capacity_h'] = capacity_by_horizon(
            traded, adv, sig, rows, horizons, AUM_REF, CAP_LEVELS)
        entry['stress_at_ref'] = (
            _subset_stress(series, imp_arr, okm, rows, vci.FEE_BPS)
            if imp_arr is not None and okm is not None else
            {'excess_gross_annual': None, 'impact_annual': None,
             'net_annual': None, 't_net': None, 'n_months': 0})
        regimes[label] = entry

    cap10_map = dict(
        (label, regimes[label]['capacity']['0.10']['p95'])
        for label in REGIME_LABELS)
    reg_summary = regime_capacity(cap10_map)
    worst_p95 = max(float(regimes[label]['p95'])
                    for label in REGIME_LABELS)
    regime_summary = {
        'worst_p95': worst_p95,
        'cap10_p95': cap10_map,
        'regime_capacity': reg_summary,
    }

    kappas = tuple(sorted(set(
        (1.0, float(cfg.kappa), 2.0))))
    kappa = {
        'worst_p95': worst_p95,
        'cap_levels': [float(c) for c in CAP_LEVELS],
        'kappas': [float(k) for k in kappas],
        'scenarios': kappa_scenarios(
            worst_p95, AUM_REF, CAP_LEVELS, kappas),
    }

    window_capacity = window_capacity_profile(
        part_ref, cfg.windows, AUM_REF, cfg.p_cap)

    extreme_months = {}
    extreme_profiles = []
    for ym, role in EXTREME_MONTHS:
        target = None
        for ts in amt_total.index:
            if ts.strftime('%Y-%m') == ym:
                target = ts
                break
        if target is None:
            cal_warnings.append('extreme_month_missing:%s' % ym)
            extreme_months[ym] = {'ym': ym, 'role': role, 'month': None}
            continue
        block = extreme_month_block(
            part_ref, traded, adv, target, AUM_REF, CAP_LEVELS,
            cfg.p_cap, cfg.d_max)
        entry = dict(block)
        entry['ym'] = ym
        entry['role'] = role
        entry['month'] = target.strftime('%Y-%m-%d')
        entry['regime'] = str(bucket.loc[target])
        entry['amt_total'] = float(amt_total.loc[target])
        entry['amt_total_rank_pct'] = float(
            amt_total.rank(pct=True).loc[target])
        entry['capacity_h'] = capacity_by_horizon(
            traded, adv, sig, pd.Index([target]), horizons,
            AUM_REF, CAP_LEVELS)
        entry['stress_at_ref'] = month_stress(
            ex_series, turn_series, imp_series, target, vci.FEE_BPS)
        extreme_profiles.append(entry['execution_days'])
        extreme_months[ym] = entry

    warnings = list(cal_warnings)
    warnings.append(
        'minute_data_ends_2023_03_30: 2023-04 后为日频外推口径；'
        '2024-02/2024-08 极端月属外推区')
    warnings.append(
        'regime_subset_descriptive: 每个 regime 约 14-15 个月，'
        'regime 内净超额/冲击仅描述，t 值不具推断力')
    warnings.append(
        'extreme_month_single_month: 2024-02/2024-08 为单月切片，'
        '仅压力情景读数')
    warnings.append(
        'fixed_uniform_split_assumption: h=2/3 仅容量 h 倍缩放对照'
        '（继承 P-056），未重算延迟成本')

    checks = []
    checks.append({
        'id': 'weights_row_sum_ok',
        'ok': bool(weights_row_sum_ok),
        'detail': 'row sums in {0,1}; min weight >= 0',
    })

    # 锚点对账（out/capacity_impact.json）
    if ANCHOR_PATH.is_file():
        try:
            anchor = json.loads(ANCHOR_PATH.read_text(encoding='utf-8'))
            av = anchor['results'][VARIANT]
            ref_key = '%.0f' % AUM_REF
            pairs = [
                ('base_net', base['base_net'],
                 av['base']['base_net']),
                ('turnover_ann', base['turnover_ann'],
                 av['base']['turnover_ann']),
                ('p95@1e10', baseline['p95'],
                 av['rows'][ref_key]['p95']),
                ('p99@1e10', baseline['p99'],
                 av['rows'][ref_key]['p99']),
                ('cap_p95_0.10', baseline['capacity']['0.10']['p95'],
                 av['capacity']['0.10']['p95']),
                ('cap_p99_0.10', baseline['capacity']['0.10']['p99'],
                 av['capacity']['0.10']['p99']),
                ('tier_low_cap10',
                 baseline['tiers']['low']['cap10_aum'],
                 av['tiers'][ref_key]['low']['cap10_aum']),
            ]
            if abs(c_main - 0.5) <= 1e-12:
                pairs.extend([
                    ('impact@1e10',
                     baseline['stress_at_ref']['impact_annual'],
                     av['rows'][ref_key]['impact_sqrt_c0.5']),
                    ('net@1e10',
                     baseline['stress_at_ref']['net_annual'],
                     av['rows'][ref_key]['net_sqrt_c0.5']),
                ])
            diffs = {}
            ok = True
            for label, got, want in pairs:
                if got is None or want is None:
                    diffs[label] = None
                    ok = False
                    continue
                diff = abs(float(got) - float(want))
                diffs[label] = diff
                if diff > 1e-9 * max(1.0, abs(float(want))):
                    ok = False
            checks.append({
                'id': 'anchor_reconcile',
                'ok': bool(ok),
                'detail': {
                    'path': p056._relative_path(ANCHOR_PATH),
                    'max_abs_diff': diffs,
                },
            })
        except Exception as exc:
            checks.append({
                'id': 'anchor_reconcile',
                'ok': False,
                'detail': 'error:%s' % exc,
            })
    else:
        checks.append({
            'id': 'anchor_reconcile',
            'ok': True,
            'skipped': True,
            'detail': 'out/capacity_impact.json absent',
        })

    # regime 分桶完备
    labels_present = set(str(x) for x in bucket.astype(str).unique())
    n_month_sum = sum(int(regimes[label]['n_months'])
                      for label in REGIME_LABELS)
    partition_ok = bool(
        labels_present == set(REGIME_LABELS)
        and len(bucket) == len(amt_total) == len(w.index)
        and n_month_sum == len(w.index))
    checks.append({
        'id': 'regime_partition_complete',
        'ok': partition_ok,
        'detail': {
            'n_months': int(len(w.index)),
            'label_counts': dict(
                (label, int(regimes[label]['n_months']))
                for label in REGIME_LABELS),
            'sum_n_months': n_month_sum,
        },
    })

    # regime 单调性
    cap_series = [float(regimes[label]['capacity']['0.10']['p95'])
                  for label in REGIME_LABELS]
    p95_series = [float(regimes[label]['p95'])
                  for label in REGIME_LABELS]
    p99_series = [float(regimes[label]['p99'])
                  for label in REGIME_LABELS]

    def _nonincreasing(values):
        return all(b <= a + 1e-12 * max(1.0, abs(a), abs(b))
                   for a, b in zip(values, values[1:]))

    def _nondecreasing(values):
        return all(b >= a - 1e-9 * max(1.0, abs(a), abs(b))
                   for a, b in zip(values, values[1:]))

    cap_mono = _nondecreasing(cap_series)
    p95_mono = _nonincreasing(p95_series)
    p99_mono = _nonincreasing(p99_series)
    checks.append({
        'id': 'regime_monotone',
        'ok': bool(cap_mono and p95_mono and p99_mono),
        'detail': {
            'capacity_non_decreasing': cap_mono,
            'p95_non_increasing': p95_mono,
            'p99_non_increasing': p99_mono,
        },
    })

    # min_regime 等于最差 regime（Q1）
    min_reg = reg_summary.get('min_regime')
    q1_cap = cap_series[0]
    min_ok = bool(
        _is_finite_number(min_reg)
        and abs(float(min_reg) - q1_cap)
        <= 1e-9 * max(1.0, abs(q1_cap))
        and abs(float(min_reg) - min(cap_series))
        <= 1e-9 * max(1.0, abs(min(cap_series))))
    checks.append({
        'id': 'min_regime_worst',
        'ok': min_ok,
        'detail': {'min_regime': min_reg, 'Q1_cap10_p95': q1_cap},
    })

    # κ 情景单调且 κ=1.0 与 Q1 一致
    kappa_ok = True
    kappa_detail = {}
    for cap_key in sorted(kappa['scenarios']):
        scen = kappa['scenarios'][cap_key]
        keys = sorted(scen, key=float)
        vals = [float(scen[k]) for k in keys]
        dec = all(b < a for a, b in zip(vals, vals[1:]))
        q1_ref = float(regimes['Q1']['capacity'][cap_key]['p95'])
        eq_q1 = abs(float(scen.get('1.0', float('nan'))) - q1_ref) \
            <= 1e-9 * max(1.0, abs(q1_ref))
        kappa_detail[cap_key] = {
            'decreasing': bool(dec),
            'kappa1_equals_Q1': bool(eq_q1),
        }
        if not (dec and eq_q1):
            kappa_ok = False
    checks.append({
        'id': 'kappa_monotone',
        'ok': bool(kappa_ok),
        'detail': kappa_detail,
    })

    # AveW 口径一致
    win_caps = [float(w_blk['capacity'])
                for w_blk in window_capacity['windows'].values()
                if _is_finite_number(w_blk.get('capacity'))]
    avew_block = window_capacity.get('avew') or {}
    avew_ok = True
    avew_detail = {}
    if len(win_caps) != len(cfg.windows) or not win_caps:
        avew_ok = False
        avew_detail['reason'] = 'window_capacity_missing'
    else:
        arr = np.asarray(win_caps, dtype=float)
        want_avew = float(arr.mean())
        median = float(np.median(arr))
        want_spread = (float((arr.max() - arr.min()) / abs(median))
                       if median != 0.0 else None)
        want_degraded = bool(want_spread is not None
                             and want_spread > 0.30)
        want_primary = (float(arr.min()) if want_degraded
                        else want_avew)
        got_avew = avew_block.get('avew')
        got_spread = avew_block.get('spread')
        avew_detail = {
            'n_windows': int(arr.size),
            'avew': got_avew,
            'want_avew': want_avew,
            'spread': got_spread,
            'want_spread': want_spread,
            'degraded': avew_block.get('degraded'),
            'want_degraded': want_degraded,
            'primary': avew_block.get('primary'),
            'want_primary': want_primary,
        }
        if not (
                _is_finite_number(got_avew)
                and abs(float(got_avew) - want_avew)
                <= 1e-9 * max(1.0, abs(want_avew))):
            avew_ok = False
        if want_spread is None:
            avew_ok = False
        elif not (
                _is_finite_number(got_spread)
                and abs(float(got_spread) - want_spread)
                <= 1e-9 * max(1.0, abs(want_spread))):
            avew_ok = False
        if bool(avew_block.get('degraded')) != want_degraded:
            avew_ok = False
        if not (
                _is_finite_number(avew_block.get('primary'))
                and abs(float(avew_block.get('primary')) - want_primary)
                <= 1e-9 * max(1.0, abs(want_primary))):
            avew_ok = False
    checks.append({
        'id': 'avew_consistent',
        'ok': bool(avew_ok),
        'detail': avew_detail,
    })

    # 极端月存在 + 最差月核对
    e02 = extreme_months.get('2024-02') or {}
    e08 = extreme_months.get('2024-08') or {}
    worst_ts = amt_total.idxmin()
    worst_month = worst_ts.strftime('%Y-%m-%d')
    present_ok = bool(
        e02.get('month') is not None
        and e08.get('month') is not None
        and e08.get('month') == worst_month)
    checks.append({
        'id': 'extreme_months_present',
        'ok': present_ok,
        'detail': {
            '2024-02': e02.get('month'),
            '2024-08': e08.get('month'),
            'worst_liquidity_month': worst_month,
        },
    })

    # 极端月尾部抬升
    tail_ok = bool(
        present_ok
        and _is_finite_number(e02.get('p99'))
        and _is_finite_number(e08.get('p99'))
        and _is_finite_number(e08.get('p95'))
        and float(e02['p99']) >= float(baseline['p99']) - 1e-12
        and float(e08['p99']) >= float(baseline['p99']) - 1e-12
        and float(e08['p95']) >= float(baseline['p95']) - 1e-12)
    checks.append({
        'id': 'extreme_tail_elevated',
        'ok': tail_ok,
        'detail': {
            'full_p99': baseline['p99'],
            '2024-02_p99': e02.get('p99'),
            '2024-08_p99': e08.get('p99'),
            'full_p95': baseline['p95'],
            '2024-08_p95': e08.get('p95'),
        },
    })

    # 容量 h 倍缩放（regime + 极端月）
    scaling_ok = True
    max_rel = 0.0
    n_pairs = 0
    scaling_failures = []
    targets = []
    for label in REGIME_LABELS:
        targets.append(('regime:%s' % label, regimes[label]))
    for ym in ('2024-02', '2024-08'):
        entry = extreme_months.get(ym) or {}
        if entry.get('month') is not None:
            targets.append(('extreme:%s' % ym, entry))
    for name, entry in targets:
        base_caps = entry['capacity']
        for h in horizons:
            if h == 1:
                continue
            h_block = entry['capacity_h'].get('h%d' % h) or {}
            h_caps = h_block.get('capacity') or {}
            for cap_key in sorted(base_caps):
                for quant in ('p95', 'p99'):
                    got = (h_caps.get(cap_key) or {}).get(quant)
                    want_ref = (base_caps.get(cap_key) or {}).get(quant)
                    if not (_is_finite_number(got)
                            and _is_finite_number(want_ref)):
                        scaling_ok = False
                        scaling_failures.append(
                            '%s_h%d_%s_%s' % (name, h, cap_key, quant))
                        continue
                    want = float(h) * float(want_ref)
                    rel = abs(float(got) - want) / max(abs(want), 1e-12)
                    max_rel = max(max_rel, rel)
                    n_pairs += 1
                    if rel > 1e-9:
                        scaling_ok = False
                        if len(scaling_failures) < 8:
                            scaling_failures.append(
                                '%s_h%d_%s_%s' % (name, h, cap_key, quant))
    checks.append({
        'id': 'capacity_scaling_h',
        'ok': bool(scaling_ok),
        'detail': {
            'max_rel_diff': max_rel,
            'n_pairs': n_pairs,
            'failures': scaling_failures,
        },
    })

    # 极端月 execution_days 自洽
    exec_ok = _execution_profile_consistent(extreme_profiles, cfg.d_max)
    checks.append({
        'id': 'execution_profile_consistent',
        'ok': bool(exec_ok),
        'detail': 'extreme-month counts/shares/mean bounds',
    })

    meta = {
        'p057': True,
        'report_date': REPORT_DATE,
        'variant': VARIANT,
        'package_version': _package_version(),
        'sample_start': str(P['factor'].index.min().date()),
        'sample_end': str(P['factor'].index.max().date()),
        'n_months': int(len(P['factor'].index)),
        'n_valid_months': int(base['n_months']),
        'aum_ref': float(AUM_REF),
        'fee_bps': float(vci.FEE_BPS),
        'horizons': horizons,
        'n_regimes': int(N_REGIMES),
        'regime_labels': list(REGIME_LABELS),
        'extreme_months': [ym for ym, _ in EXTREME_MONTHS],
        'kappa_scenarios': [float(k) for k in kappas],
        'windows': [int(x) for x in cfg.windows],
        'main_c': float(c_main),
        'p_cap': float(cfg.p_cap),
        'd_max': int(cfg.d_max),
        'calibration': calib,
        'evidence_warnings': warnings,
    }
    return {
        'meta': meta,
        'baseline': baseline,
        'regimes': regimes,
        'regime_summary': regime_summary,
        'kappa': kappa,
        'window_capacity': window_capacity,
        'extreme_months': extreme_months,
        'checks': checks,
    }


def _excluded_months_note(baseline, meta):
    """§3.3 脚注：stress 有效月口径排除的月份（末月数据停更说明）。"""
    excluded = list(baseline.get('stress_excluded_months') or [])
    if not excluded:
        return ''
    note = '；有效月口径不含 %s' % '、'.join(excluded)
    if excluded == [meta.get('sample_end')]:
        note += ('（末月因 market_value 停更不进入绩效，'
                 '见 [数据缺口诊断](DATA_GAPS_DIAGNOSIS.md)）')
    return note


def render_markdown(payload):
    """由 payload 确定性渲染独立报告（无运行时间戳、无 NaN 字面量）。"""
    meta = payload['meta']
    baseline = payload['baseline']
    base = baseline['base']
    regimes = payload['regimes']
    summary = payload['regime_summary']
    kappa = payload['kappa']
    window = payload['window_capacity']
    extremes = payload['extreme_months']
    checks = payload['checks']
    calib = meta.get('calibration') or {}
    pct = p056._pct
    yi = p056._yi
    tval = p056._tval
    num = p056._num

    lines = [
        '# 流动性 regime / 极端月 exQ1 容量压力测试（P-057）',
        '',
        f'> **日期**: {meta.get("report_date")}',
        '> **上游**: [PORTFOLIO_CAPACITY_MULTIDAY_RECOMPUTE.md]'
        '(PORTFOLIO_CAPACITY_MULTIDAY_RECOMPUTE.md)（P-056 多日执行复算）/ '
        '[PORTFOLIO_CAPACITY_IMPACT_STRESS.md]'
        '(PORTFOLIO_CAPACITY_IMPACT_STRESS.md)（2026-11-17 历史快照）',
        '> **脚本**: [p057_regime_capacity.py]'
        '(../../scripts/p057_regime_capacity.py)',
        f'> **数据**: 全样本日频 {meta.get("sample_start")} → '
        f'{meta.get("sample_end")}（{meta.get("n_months")} 个月末，'
        f'{meta.get("n_valid_months")} 有效月）；分钟窗 2020-01-31 → '
        '2023-03-31（标定参数分层披露）',
        f'> **版本**: {meta.get("package_version")}（不升版本；不改生产默认路径）',
        f'> **口径**: {meta.get("variant")}；regime=月末全市场 21 日 ADV '
        '合计五分位（Q1 最差→Q5）；极端月 2024-02 / 2024-08；'
        f'κ ∈ {meta.get("kappa_scenarios")}；AveW '
        f'{meta.get("windows")}；h=1 主 + h=2/3 容量缩放；'
        f'手续费 {meta.get("fee_bps")} bp/边；主冲击系数 '
        f'c={meta.get("main_c")}',
        '',
        '## §1 核心结论',
        '',
    ]

    cap = baseline['capacity']
    low_tier = baseline['tiers']['low']['cap10_aum']
    q1 = regimes['Q1']
    q5 = regimes['Q5']
    min_reg = summary['regime_capacity'].get('min_regime')
    median_reg = summary['regime_capacity'].get('median')
    e02 = extremes.get('2024-02') or {}
    e08 = extremes.get('2024-08') or {}
    anchor_check = next(
        (c for c in checks if c['id'] == 'anchor_reconcile'), {})
    kappa_cap10 = (kappa['scenarios'].get('0.10') or {})
    avew_block = window.get('avew') or {}
    q1_h2 = (q1['capacity_h'].get('h2') or {}).get('capacity', {})
    q1_h3 = (q1['capacity_h'].get('h3') or {}).get('capacity', {})
    e08_h2 = (e08.get('capacity_h') or {}).get('h2', {}).get(
        'capacity', {})
    e08_h3 = (e08.get('capacity_h') or {}).get('h3', {}).get(
        'capacity', {})

    lines += [
        f'- **全样本基线（h=1，锚点口径）**：exQ1_EW_tradable 基础净超额 '
        f'{pct(base.get("base_net"), signed=True)}（t '
        f'{tval(base.get("base_net_t"))}）；p95≤10% 容量 '
        f'{yi(cap["0.10"]["p95"])}，p99≤10% 容量 '
        f'{yi(cap["0.10"]["p99"])}，低流动性层 cap10 '
        f'{yi(low_tier)}。与现行 `out/capacity_impact.json` 锚点对账：'
        f'{"通过" if anchor_check.get("ok") else "未通过/跳过"}。',
        f'- **regime 五分位（月末全市场 21 日 ADV 合计，Q1 最差→Q5）**：'
        f'最差 Q1 cap10 p95 容量 {yi(q1["capacity"]["0.10"]["p95"])}、'
        f'p99 容量 {yi(q1["capacity"]["0.10"]["p99"])}；最好 Q5 cap10 '
        f'p95 容量 {yi(q5["capacity"]["0.10"]["p95"])}。min_regime '
        f'{yi(min_reg)}（为全样本 p95≤10% 容量的 '
        f'{_ratio_pct(min_reg, cap["0.10"]["p95"])}），median '
        f'{yi(median_reg)}。',
        '- **regime 子样本描述（100 亿，h=1）**：Q1（n='
        f'{(q1.get("stress_at_ref") or {}).get("n_months")}）毛超额年化 '
        f'{pct((q1.get("stress_at_ref") or {}).get("excess_gross_annual"), signed=True)}、'
        f'冲击年化 {pct((q1.get("stress_at_ref") or {}).get("impact_annual"))}、'
        f'净超额年化 {pct((q1.get("stress_at_ref") or {}).get("net_annual"), signed=True)}'
        f'（t {tval((q1.get("stress_at_ref") or {}).get("t_net"))}，仅描述）；'
        '低流动性 regime 下 alpha 与成本双重承压。',
        f'- **极端月压力**：2024-02（旧报告所指）总量排名 '
        f'{_rank_pct_text(e02.get("amt_total_rank_pct"))}'
        f'（{e02.get("regime")}），p95 容量 '
        f'{yi((e02.get("capacity") or {}).get("0.10", {}).get("p95"))}、'
        f'p99 容量 '
        f'{yi((e02.get("capacity") or {}).get("0.10", {}).get("p99"))}；'
        f'2024-08（样本最差流动性月，{e08.get("regime")}）p95 容量 '
        f'{yi((e08.get("capacity") or {}).get("0.10", {}).get("p95"))}、'
        f'p99 容量 '
        f'{yi((e08.get("capacity") or {}).get("0.10", {}).get("p99"))}。'
        '2024-02 压力集中在 p99 尾部（总量并非最差月），2024-08 的 '
        'p95/p99 参与率均明显高于全样本。',
        '- **压力情景**：最差 regime p95 的 κ co-impact 三情景（cap10）：'
        f'κ=1.0 {yi(kappa_cap10.get("1.0"))}、κ=1.5 '
        f'{yi(kappa_cap10.get("1.5"))}、κ=2.0 '
        f'{yi(kappa_cap10.get("2.0"))}；AveW 4 窗（24/36/48/60）容量 '
        f'{_window_caps_text(window)} → avew {yi(avew_block.get("avew"))}，'
        f'spread {pct(avew_block.get("spread"))}'
        f'（{"降级" if avew_block.get("degraded") else "不降级"}）。',
        '- **h=2/3 容量缩放对照**：Q1 cap10 p95 容量 '
        f'{yi(q1["capacity"]["0.10"]["p95"])} → '
        f'{yi((q1_h2.get("0.10") or {}).get("p95"))} / '
        f'{yi((q1_h3.get("0.10") or {}).get("p95"))}；2024-08 → '
        f'{yi((e08_h2.get("0.10") or {}).get("p95"))} / '
        f'{yi((e08_h3.get("0.10") or {}).get("p95"))}'
        '（固定均匀拆分下容量按 h 倍缩放，仅容量对照，未重算延迟成本）。',
        '- **结论边界**：以上为证据级压力边界，不构成容量承诺；'
        '披露分钟窗外推（止 2023-03-30）、c=0.5 与标定 vintage、'
        'regime 子样本仅 14-15 月、极端月单月尾部样本与固定 h 日拆分假设。',
        '',
        '## §2 数据与口径',
        '',
        f'- 组合/样本：月频调仓、月末形成、等权 exQ1（剔除最差 20%，'
        '可交易版剔除形成日 ST/退/停牌/涨停）；样本 '
        f'{meta.get("sample_start")} → {meta.get("sample_end")}。',
        '- 日频层：ADV=21 日均成交额（月末快照）；σ=21 日日内波动'
        '（P-046 同源口径）；参与率 p=notional/ADV；冲击为逐票平方根模型 '
        '`c·σ·sqrt(min(p,1))`。',
        '- regime 定义：`amt_total=adv.sum(axis=1).dropna()` 为月末全市场 '
        '21 日 ADV 合计；`pd.qcut(amt_total.rank(method="first"), 5, '
        'labels=["Q1".."Q5"])`（Q1 最差→Q5 最好；与 '
        '`build_portfolio_panels` 现有口径一致）；分桶月份数：'
        + '、'.join(
            f'{label} {regimes[label]["n_months"]}'
            for label in meta.get('regime_labels') or [])
        + '。',
        '- 极端月：2024-02（旧报告 §8 所指的极端流动性收缩月）+ 2024-08'
        '（样本内全市场 21 日 ADV 合计最低月）；两者均在分钟窗之外'
        '（分钟数据止 2023-03-30），属日频外推口径。',
        '- κ 情景：`apply_kappa(worst_p95, aum_ref, cap, κ, '
        'capacity_from_p95)`，κ∈{1.0,1.5,2.0} 作用于最差 regime p95；'
        'AveW：各窗长（24/36/48/60）滚动 p95 参与率中位数折算容量'
        '（`cap·aum_ref/p95`）后按 `average_capacity` 等权平均，'
        'spread=(max−min)/median > 0.30 时降级为最差窗。',
        '- h 缩放：固定均匀拆分每日交易 traded/h、每日参与率 p/h，'
        '容量按参与率分位缩放 h 倍（P-056 已验证）；本报告附 h=2/3 '
        '容量对照，不重算延迟成本与净超额。',
        '- 分钟窗标定：2020-01~2023-03（39 月，分钟数据止 2023-03-30）；'
        f'标定文件 `{calib.get("path")}`（config_hash '
        f'`{calib.get("config_hash")}`、evidence_level '
        f'`{calib.get("evidence_level")}`）；c_calib_point='
        f'{num(calib.get("c_calib_point"))}、c_r2='
        f'{num(calib.get("c_r2"), 4)}、c_identifiable='
        f'{calib.get("c_identifiable")} → c_effective='
        f'{calib.get("c_effective")}。',
        f'- 范围：不改生产默认路径（`out/capacity_impact.json` 锚点不变）、'
        f'不升版本（保持 {meta.get("package_version")}）；旧报告保留原文，'
        '仅文首加指针。',
        '- evidence_warnings: `'
        + '; '.join(str(w) for w in meta.get('evidence_warnings') or [])
        + '`',
        '',
        '## §3 基线对账与 regime 五分位容量',
        '',
        '### 3.1 全样本基线（h=1，AUM=100 亿锚点口径）',
        '',
        '| 指标 | 读数 |',
        '|---|---|',
        f'| 基础净超额（t） | {pct(base.get("base_net"), signed=True)}'
        f'（{tval(base.get("base_net_t"))}） |',
        f'| 年化换手 | {num(base.get("turnover_ann"), 3)} |',
        f'| p95 / p99 参与率 | {pct(baseline.get("p95"))} / '
        f'{pct(baseline.get("p99"))} |',
        f'| p95≤5% / 10% / 20% 容量 | {yi(cap["0.05"]["p95"])} / '
        f'{yi(cap["0.10"]["p95"])} / {yi(cap["0.20"]["p95"])} |',
        f'| p99≤10% 容量 | {yi(cap["0.10"]["p99"])} |',
        f'| 分层 cap10（低/中/高） | '
        f'{yi(baseline["tiers"]["low"]["cap10_aum"])} / '
        f'{yi(baseline["tiers"]["mid"]["cap10_aum"])} / '
        f'{yi(baseline["tiers"]["high"]["cap10_aum"])} |',
        f'| 100 亿冲击 / 净超额（t） | '
        f'{pct(baseline["stress_at_ref"]["impact_annual"])} / '
        f'{pct(baseline["stress_at_ref"]["net_annual"], signed=True)}'
        f'（{tval(baseline["stress_at_ref"]["t_net"])}） |',
        '',
        '- 锚点对账（`out/capacity_impact.json`）：'
        + json.dumps(p056.jsonable(anchor_check), ensure_ascii=False),
        '',
        '### 3.2 regime 五分位容量（h=1，AUM=100 亿锚点）',
        '',
        '| regime | 月份 | p50 | p95 | p99 | cap10 p95 | cap10 p99 '
        '| 低层 cap10 | 中层 cap10 | 高层 cap10 |',
        '|---|---|---|---|---|---|---|---|---|---|',
    ]
    for label in meta.get('regime_labels') or []:
        r = regimes[label]
        tiers = r.get('tiers') or {}
        lines.append(
            f'| {label} | {r["n_months"]} | {pct(r["p50"])} | '
            f'{pct(r["p95"])} | {pct(r["p99"])} | '
            f'{yi(r["capacity"]["0.10"]["p95"])} | '
            f'{yi(r["capacity"]["0.10"]["p99"])} | '
            f'{yi((tiers.get("low") or {}).get("cap10_aum"))} | '
            f'{yi((tiers.get("mid") or {}).get("cap10_aum"))} | '
            f'{yi((tiers.get("high") or {}).get("cap10_aum"))} |')
    lines += [
        '',
        f'- 汇总：min_regime {yi(min_reg)}（最差 regime Q1）、'
        f'median {yi(median_reg)}；最差 p95={pct(summary.get("worst_p95"))}。',
        '',
        '### 3.3 regime 子样本描述性冲击/净超额（AUM=100 亿，h=1）',
        '',
        '| regime | 有效月 | 毛超额年化 | 冲击年化 | 净超额年化 | NW t |',
        '|---|---|---|---|---|---|',
    ]
    for label in meta.get('regime_labels') or []:
        st = regimes[label].get('stress_at_ref') or {}
        lines.append(
            f'| {label} | {st.get("n_months")} | '
            f'{pct(st.get("excess_gross_annual"), signed=True)} | '
            f'{pct(st.get("impact_annual"))} | '
            f'{pct(st.get("net_annual"), signed=True)} | '
            f'{tval(st.get("t_net"))} |')
    lines += [
        '',
        '- 说明：每个 regime 仅约 14-15 个月，上表为描述性读数，'
        't 值不具推断力'
        + _excluded_months_note(baseline, meta) + '.',
        '',
        '## §4 极端月压力（2024-02 与 2024-08）',
        '',
        '### 4.1 参与率与容量（h=1 主 + h=2/3 缩放）',
        '',
        '| 指标 | 2024-02 | 2024-08 |',
        '|---|---|---|',
    ]
    for title, key in (
            ('角色', 'role'),
            ('月末日期', 'month'),
            ('regime', 'regime'),
            ('全市场 21 日 ADV 合计（十亿元）',
             'amt_total_billion'),
            ('总量排名百分位', 'rank_pct'),
            ('cells', 'n_cells'),
            ('p50', 'p50'),
            ('p95', 'p95'),
            ('p99', 'p99'),
            ('cap10 p95', 'cap10_p95'),
            ('cap10 p99', 'cap10_p99'),
            ('h=2 cap10 p95 / p99', 'h2_cap10'),
            ('h=3 cap10 p95 / p99', 'h3_cap10')):
        lines.append(f'| {title} | {_extreme_cell(e02, key)} '
                     f'| {_extreme_cell(e08, key)} |')
    lines += [
        '',
        '### 4.2 月度冲击/净超额与 execution_days（AUM=100 亿，h=1）',
        '',
        '| 指标 | 2024-02 | 2024-08 |',
        '|---|---|---|',
    ]
    for title, key in (
            ('月度毛超额', 'excess_gross_monthly'),
            ('月度冲击', 'impact_monthly'),
            ('月度净超额', 'net_monthly'),
            ('需 >1 日占比', 'share_gt1'),
            ('5 日内不可完成占比', 'infeasible_rate'),
            ('平均所需天数', 'mean_days')):
        lines.append(f'| {title} | {_extreme_cell(e02, key, "stress")} '
                     f'| {_extreme_cell(e08, key, "stress")} |')
    lines += [
        '',
        '- 解读：2024-02 总量排名处于中游（Q3），p95 容量高于全样本但 '
        'p99 尾部明显抬升；2024-08 为样本最差流动性月，p95 与 p99 '
        '均明显弱于全样本。二者应分别作为「尾部冲击月」与「总量收缩月」'
        '的压力情景，不可混称。',
        '',
        '## §5 κ co-impact 情景与 AveW 多窗',
        '',
        f'- 最差 regime p95 参与率（AUM=100 亿锚点）：'
        f'{pct(kappa.get("worst_p95"))}；κ 情景 `'
        'capacity = cap·aum_ref/(p95·κ)`。',
        '',
        '| cap \\ κ | '
        + ' | '.join(f'κ={k:.1f}' for k in kappa.get('kappas') or [])
        + ' |',
        '|---|' + '---|' * len(kappa.get('kappas') or []),
    ]
    for cap_key in sorted(kappa['scenarios']):
        scen = kappa['scenarios'][cap_key]
        cells = ' | '.join(
            yi(scen.get(f'{float(k):.1f}'))
            for k in kappa.get('kappas') or [])
        lines.append(f'| {pct(float(cap_key))} | {cells} |')
    lines += [
        '',
        '| 窗长 | 滚动点数 | 窗内 p95 中位数 | cap10 容量 |',
        '|---|---|---|---|',
    ]
    for width in sorted(window['windows'],
                        key=lambda x: int(float(x))):
        w_blk = window['windows'][width]
        lines.append(
            f'| {width} | {w_blk.get("n_points")} | '
            f'{pct(w_blk.get("median_p95"))} | '
            f'{yi(w_blk.get("capacity"))} |')
    lines += [
        '',
        f'- AveW 汇总：avew {yi(avew_block.get("avew"))}、spread '
        f'{pct(avew_block.get("spread"))}、degraded '
        f'`{avew_block.get("degraded")}`、primary '
        f'{yi(avew_block.get("primary"))}。',
        '- evidence_warnings: `'
        + ('; '.join(
            str(w) for w in avew_block.get('evidence_warnings') or [])
           or '无')
        + '`',
        '',
        '## §6 h=2/3 容量缩放对照',
        '',
        '| regime | h=1 cap10 p95 | h=2 cap10 p95 | h=3 cap10 p95 '
        '| h=1 cap10 p99 | h=2 cap10 p99 | h=3 cap10 p99 |',
        '|---|---|---|---|---|---|---|',
    ]
    for label in meta.get('regime_labels') or []:
        r = regimes[label]
        caps = dict(
            (h, (r['capacity_h'].get('h%d' % h) or {}).get(
                'capacity', {}).get('0.10', {}))
            for h in (1, 2, 3))
        lines.append(
            f'| {label} | {yi(caps[1].get("p95"))} | '
            f'{yi(caps[2].get("p95"))} | {yi(caps[3].get("p95"))} | '
            f'{yi(caps[1].get("p99"))} | {yi(caps[2].get("p99"))} | '
            f'{yi(caps[3].get("p99"))} |')
    lines += [
        '',
        '| 极端月 | h=1 cap10 p95 / p99 | h=2 cap10 p95 / p99 '
        '| h=3 cap10 p95 / p99 |',
        '|---|---|---|---|',
    ]
    for ym in ('2024-02', '2024-08'):
        entry = extremes.get(ym) or {}
        parts = []
        for h in (1, 2, 3):
            block = ((entry.get('capacity_h') or {}).get('h%d' % h)
                     or {}).get('capacity', {}).get('0.10', {})
            parts.append(
                f'{yi(block.get("p95"))} / {yi(block.get("p99"))}')
        lines.append(f'| {ym} | ' + ' | '.join(parts) + ' |')
    lines += [
        '',
        '- 缩放恒等式 `cap_h = h × cap_1` 已在 `checks.capacity_scaling_h` '
        '逐位验证；h=2/3 仅容量缩放对照，不含延迟成本与净超额复算'
        '（见 P-056 报告）。',
        '',
        '## §7 结论与建议',
        '',
        f'- **压力边界**：全样本 p95≤10% 容量 {yi(cap["0.10"]["p95"])} '
        f'并非任何时点都可达；按全市场流动性五分位，最差 regime（Q1）'
        f'降至 {yi(q1["capacity"]["0.10"]["p95"])}（p99 '
        f'{yi(q1["capacity"]["0.10"]["p99"])}），κ=1.5 情景降至 '
        f'{yi(kappa_cap10.get("1.5"))}；最差流动性月（2024-08）单月 '
        f'p95/p99 容量为 '
        f'{yi((e08.get("capacity") or {}).get("0.10", {}).get("p95"))} / '
        f'{yi((e08.get("capacity") or {}).get("0.10", {}).get("p99"))}。',
        f'- **容量监控建议**：以 regime 分层与 p99 尾部为监控口径'
        '（min_regime 与极端月 p99），将 AveW 多窗作为稳定性对照'
        f'（当前 spread {pct(avew_block.get("spread"))}、'
        f'{"降级" if avew_block.get("degraded") else "不降级"}）；'
        '若采用 h=2/3 执行，须同时满足 P-056 的执行边界与可执行性约束。',
        '- **解读边界**：本报告为独立研究证据，不构成容量承诺；'
        'regime 子样本与单月切片仅作压力情景描述，不外推概率，'
        '不做显著性宣称。',
        '',
        '## §8 限制与观察',
        '',
        '- **分钟窗外推**：分钟数据止于 2023-03-30；标定参数取 '
        '2020-01~2023-03（39 月），2023-04 后（含 2024-02/2024-08）'
        '为日频外推口径；c 不可识别（r2='
        f'{num(calib.get("c_r2"), 4)} → c_effective='
        f'{calib.get("c_effective")}）。',
        f'- **标定工件 vintage**：使用 `{calib.get("path")}`'
        f'（config_hash `{calib.get("config_hash")}`、evidence_level '
        f'`{calib.get("evidence_level")}`），与当前 `CalibrationConfig` '
        '的 config_hash 存在版本差（见 evidence_warnings）。',
        '- **regime 子样本小**：每个 regime 约 14-15 个月，'
        '3.3 节的净超额/冲击为描述性读数，t 值不具推断力。',
        '- **单月切片**：2024-02/2024-08 分位由单月约 4.4-4.6 千 cells '
        '估计，尾部受单月样本影响，仅作压力情景。',
        '- **固定均匀拆分**：h=2/3 仅按 P-056 缩放律给出容量对照，'
        '未重算延迟成本/净超额，也未建模日内执行分布与冲击反馈。',
        '- **口径观察（不改生产）**：生产 shell 的 '
        '`build_portfolio_panels` 将窗长 p95 参与率中位数写入 '
        '`window_capacity`，而 `runner.average_capacity` 的语义/测试为'
        '容量值；本报告按容量口径先折算（`cap·aum_ref/p95`）再聚合，'
        '未修改生产代码。',
        '- **2024-02 与 2024-08 的角色差异**：2024-02 在总量口径并非'
        '最差月（Q3），其压力体现在 p99 尾部；2024-08 为样本最差总量月，'
        'p95/p99 均明显弱于全样本。',
        '- **旧报告快照**：`PORTFOLIO_CAPACITY_IMPACT_STRESS.md`'
        '（2026-11-17）为历史快照，本报告以现行锚点（2026-12-15）'
        '为基线，旧报告正文不修改。',
        '',
        '## §9 复现',
        '',
        '1. 分钟窗标定工件（既有，2026-11-22，evidence_level=minutes）：',
        '   `out/capacity_calibration.json`（config_hash `1844c385…`；'
        '本批复用其 c 样本拟合字段）。',
        '2. regime / 极端月复算（写 `out/p057_regime_capacity.json` 与报告）：',
        '   `python scripts/p057_regime_capacity.py '
        '--calibration-json out/capacity_calibration.json '
        '--output-json out/p057_regime_capacity.json '
        '--report-md docs/analysis/PORTFOLIO_CAPACITY_REGIME_STRESS.md`',
        '3. 工件：`out/p057_regime_capacity.json`（严格 JSON，无非有限值、'
        '无时间戳；不纳入 git）。',
        '',
    ]
    return '\n'.join(lines)


def _ratio_pct(numerator, denominator):
    if not (_is_finite_number(numerator)
            and _is_finite_number(denominator)):
        return 'NA'
    value = float(denominator)
    if value == 0.0:
        return 'NA'
    return '%.1f%%' % (float(numerator) / value * 100.0)


def _rank_pct_text(value):
    if not _is_finite_number(value):
        return 'NA'
    return '%.1f%%' % (float(value) * 100.0)


def _window_caps_text(window):
    parts = []
    for width in sorted(window.get('windows') or {},
                        key=lambda x: int(float(x))):
        block = window['windows'][width]
        parts.append('%s: %s' % (width, p056._yi(block.get('capacity'))))
    return ' / '.join(parts) if parts else 'NA'


def _extreme_cell(entry, key, mode=None):
    if not entry:
        return 'NA'
    if key == 'role':
        return str(entry.get('role'))
    if key == 'month':
        return str(entry.get('month'))
    if key == 'regime':
        return str(entry.get('regime'))
    if key == 'amt_total_billion':
        value = entry.get('amt_total')
        return ('%.1f' % (float(value) / 1e9)
                if _is_finite_number(value) else 'NA')
    if key == 'rank_pct':
        return _rank_pct_text(entry.get('amt_total_rank_pct'))
    if key == 'n_cells':
        return str(entry.get('n_cells'))
    if key in ('p50', 'p95', 'p99'):
        return p056._pct(entry.get(key))
    if key in ('cap10_p95', 'cap10_p99'):
        quant = 'p95' if key.endswith('p95') else 'p99'
        return p056._yi(
            ((entry.get('capacity') or {}).get('0.10') or {}).get(quant))
    if key in ('h2_cap10', 'h3_cap10'):
        h = key[:2]
        block = (((entry.get('capacity_h') or {}).get(h) or {})
                 .get('capacity', {}).get('0.10', {}))
        return '%s / %s' % (p056._yi(block.get('p95')),
                            p056._yi(block.get('p99')))
    if mode == 'stress':
        stress = entry.get('stress_at_ref') or {}
        if key in ('excess_gross_monthly', 'impact_monthly',
                   'net_monthly'):
            return p056._pct(stress.get(key), signed=(key != 'impact_monthly'))
        prof = entry.get('execution_days') or {}
        if key in ('share_gt1', 'infeasible_rate'):
            return p056._pct(prof.get(key))
        if key == 'mean_days':
            return p056._num(prof.get(key), 3)
    return 'NA'


def main(argv=None):
    parser = argparse.ArgumentParser(
        description='P-057 流动性 regime / 极端月 exQ1 容量压力测试')
    parser.add_argument('--data-root', default=vci.DATA_ROOT,
                        help='日频数据根（默认 E:\\Ashare_data）')
    parser.add_argument(
        '--calibration-json', default=None,
        help='分钟窗标定 JSON（默认 out/p056_capacity_calibration.json，'
             '回退 out/capacity_calibration.json）')
    parser.add_argument('--output-json', default=str(DEFAULT_OUTPUT),
                        help='严格 JSON 输出路径')
    parser.add_argument('--report-md', default=None,
                        help='报告 markdown 输出路径（默认不写）')
    parser.add_argument('--horizons', default='1,2,3',
                        help='执行天数水平，逗号分隔（默认 1,2,3）')
    args = parser.parse_args(argv)
    try:
        horizons = [int(part.strip())
                    for part in str(args.horizons).split(',')
                    if part.strip()]
    except ValueError:
        print('horizons 非法: %s' % args.horizons)
        return 2
    try:
        payload = build_payload(args.data_root, args.calibration_json,
                                horizons)
    except Exception as exc:
        print('复算失败: %s' % exc)
        return 2
    out = p056.write_strict_json(args.output_json, payload)
    print('Saved: %s' % out)
    failed = [c for c in payload.get('checks') or []
              if not c.get('ok') and not c.get('skipped')]
    print('checks: %d total, %d failed'
          % (len(payload.get('checks') or []), len(failed)))
    if args.report_md:
        target = Path(args.report_md)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(render_markdown(payload), encoding='utf-8')
        print('Saved: %s' % target)
    return 0 if not failed else 1


if __name__ == '__main__':
    raise SystemExit(main())
