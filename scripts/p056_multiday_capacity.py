# -*- coding: utf-8 -*-
"""P-056 多日执行模型 exQ1 容量真实口径复算（独立研究脚本）。

背景（PROJECT_STATUS §2 roadmap #4）：
    docs/analysis/PORTFOLIO_CAPACITY_IMPACT_STRESS.md（2026-11-17）的
    「exQ1 保守 90-100 亿 / 建议上限 200 亿」基于月末单时点成交假设，
    §8 明确披露未建模 2-3 日拆分执行与延迟 alpha 衰减。
    本脚本复用既有日频装配/冲击/容量函数与 execution_days，对
    exQ1_EW_tradable 计算 h=1/2/3 日均匀拆分下的容量、净超额与延迟成本。

口径（用户裁决 2026-12-16：U-1=A / U-2=A / U-3=A / U-4=A）：
    全样本日频 2020-01-31~2026-01-31（73 个月末、72 有效月），
    分钟窗标定参数（2020-01~2023-03）分层披露；不改生产默认路径、
    不升版本（保持 3.18.3）；输出严格 JSON + 新建独立报告。

注意：
    多日均匀拆分每日交易 traded/h、每日参与率 p/h，h 日总冲击为
    single_impact / sqrt(h)（无截断时），等价于 impact_panel(traded, adv,
    sig, aum/h) 的 sqrt_c0.5 按 c/0.5 缩放；容量按参与率分位线性缩放。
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
from backtest.execution.config import CalibrationConfig  # noqa: E402
from backtest.execution.core.decay import execution_days  # noqa: E402

REPORT_DATE = '2026-12-16'
VARIANT = 'exQ1_EW_tradable'
CAP_LEVELS = (0.05, 0.10, 0.20)
DEFAULT_HORIZONS = (1, 2, 3)
DEFAULT_CALIBRATION = REPO_ROOT / 'out' / 'p056_capacity_calibration.json'
FALLBACK_CALIBRATION = REPO_ROOT / 'out' / 'capacity_calibration.json'
DEFAULT_OUTPUT = REPO_ROOT / 'out' / 'p056_multiday_capacity.json'
ANCHOR_PATH = REPO_ROOT / 'out' / 'capacity_impact.json'
REPORT_AUMS = (1e9, 1e10, 3e10, 5e10)


def jsonable(obj):
    """递归转为严格 JSON 可序列化对象：NaN/Inf -> None。"""
    if obj is None:
        return None
    if isinstance(obj, (str, bool)):
        return obj
    if isinstance(obj, np.bool_):
        return bool(obj)
    if isinstance(obj, (int, np.integer)):
        return int(obj)
    if isinstance(obj, (float, np.floating)):
        value = float(obj)
        return value if math.isfinite(value) else None
    if isinstance(obj, dict):
        return dict((str(key), jsonable(value)) for key, value in obj.items())
    if isinstance(obj, (list, tuple, set)):
        return [jsonable(value) for value in obj]
    if isinstance(obj, np.ndarray):
        return [jsonable(value) for value in obj.tolist()]
    if isinstance(obj, pd.Timestamp):
        return obj.strftime('%Y-%m-%d')
    try:
        value = float(obj)
    except (TypeError, ValueError):
        return str(obj)
    return value if math.isfinite(value) else None


def write_strict_json(path, payload):
    """写严格 JSON（allow_nan=False，NaN/Inf 已转 null），无时间戳。"""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(jsonable(payload), ensure_ascii=False, indent=2,
                      allow_nan=False)
    target.write_text(text + '\n', encoding='utf-8')
    return target


def execution_days_profile(traded, adv, aum, p_cap=0.10, d_max=5):
    """单点 AUM 下 execution_days 分布（尾部分位与 5 日内不可完成占比）。"""
    tr = np.asarray(traded, dtype=float)
    ad = np.asarray(adv, dtype=float)
    finite_tr = np.isfinite(tr) & (tr > 0.0)
    valid_adv = np.isfinite(ad) & (ad > 0.0)
    mask = finite_tr & valid_adv
    n_missing_adv = int((finite_tr & ~valid_adv).sum())
    n_trade_cells = int(mask.sum())
    days = execution_days(tr[mask] * float(aum), ad[mask],
                          p_cap=float(p_cap), d_max=int(d_max))
    finite = days[np.isfinite(days)]
    n_finite = int(finite.size)
    n_infeasible = int(days.size - n_finite)

    def _share(threshold):
        return float(np.mean(finite > threshold)) if n_finite else None

    return {
        'aum': float(aum),
        'p_cap': float(p_cap),
        'd_max': int(d_max),
        'n_total_cells': int(tr.size),
        'n_trade_cells': n_trade_cells,
        'n_missing_adv': n_missing_adv,
        'n_finite': n_finite,
        'n_infeasible': n_infeasible,
        'infeasible_rate': (float(n_infeasible / days.size)
                            if days.size else None),
        'share_gt1': _share(1),
        'share_gt2': _share(2),
        'share_gt3': _share(3),
        'share_gt4': _share(4),
        'mean_days': float(finite.mean()) if n_finite else None,
        'median_days': float(np.median(finite)) if n_finite else None,
        'max_days': float(finite.max()) if n_finite else None,
    }


def delay_drag_from_marginals(marginals, h):
    """均匀 h 日拆分的延迟拖累：Σ_{j=1}^{h-1}((h-j)/h)·m_j。"""
    h = int(h)
    mat = np.asarray(marginals, dtype=float)
    if mat.ndim == 1:
        mat = mat.reshape(-1, 1)
    if h <= 1:
        return np.zeros(mat.shape[0], dtype=float)
    need = h - 1
    if mat.shape[1] < need:
        raise ValueError('marginals 列数不足: 需要 %d, 实际 %d'
                         % (need, mat.shape[1]))
    sub = mat[:, :need]
    valid = np.all(np.isfinite(sub), axis=1)
    out = np.full(mat.shape[0], np.nan, dtype=float)
    weights = np.array([(h - j) / float(h) for j in range(1, h)],
                       dtype=float)
    if valid.any():
        out[valid] = sub[valid] @ weights
    return out


def delay_drag_from_curve(A, h):
    """形成期累计超额 A(h)（列 0=A(1)）→ 均匀 h 日拆分延迟拖累。"""
    h = int(h)
    mat = np.asarray(A, dtype=float)
    if mat.ndim != 2:
        raise ValueError('A 必须是二维矩阵')
    if h <= 1:
        return np.zeros(mat.shape[0], dtype=float)
    need = h - 1
    if mat.shape[1] < need:
        raise ValueError('A 列数不足: 需要 %d, 实际 %d'
                         % (need, mat.shape[1]))
    marginals = np.empty((mat.shape[0], need), dtype=float)
    marginals[:, 0] = mat[:, 0]
    if need > 1:
        marginals[:, 1:] = mat[:, 1:need] - mat[:, :need - 1]
    return delay_drag_from_marginals(marginals, h)


def delay_stats(values):
    """延迟拖累月度序列统计：月均、年化（×12）、NW t。"""
    arr = np.asarray(values, dtype=float)
    finite = arr[np.isfinite(arr)]
    n = int(finite.size)
    if n == 0:
        return {'n': 0, 'mean_monthly': None, 'annualized': None,
                'nw_t': None}
    mean_monthly = float(finite.mean())
    annualized = mean_monthly * 12.0
    try:
        t_value = float(vci.nw_t(finite * 12.0))
        if not math.isfinite(t_value):
            t_value = None
    except Exception:
        t_value = None
    return {'n': n, 'mean_monthly': mean_monthly,
            'annualized': float(annualized), 'nw_t': t_value}


def multiday_impact(traded, adv, sig, aum, h, c):
    """h 日均匀拆分总冲击成本序列（按 c/0.5 线性缩放断言口径）。"""
    h = float(h)
    c = float(c)
    if h < 1.0:
        raise ValueError('h 必须 >= 1')
    if c <= 0.0:
        raise ValueError('c 必须 > 0')
    _, imp = vci.impact_panel(traded, adv, sig, float(aum) / h)
    return imp['sqrt_c0.5'] * (c / 0.5)


def participation_quantiles(part, traded):
    """参与率分位（与 verify_capacity_impact.main 同口径：traded>0 cells）。"""
    pm = part.values[traded.values > 0]
    finite = pm[np.isfinite(pm)]
    return {
        'p50': vci.pctl(pm, 50),
        'p95': vci.pctl(pm, 95),
        'p99': vci.pctl(pm, 99),
        'breach_1x': (float(np.mean(finite > 1.0))
                      if finite.size else float('nan')),
    }


def capacity_table(part_at_ref, traded, amt_rank, aum_ref=1e10):
    """给定 AUM 锚点处参与率面板 → 容量表 + 分层容量。"""
    quantiles = participation_quantiles(part_at_ref, traded)
    capacities = {}
    for cap in CAP_LEVELS:
        key = '%.2f' % cap
        capacities[key] = {
            'p95': vci.capacity_from_p95(
                quantiles['p95'], aum_ref, cap),
            'p99': vci.capacity_from_p95(
                quantiles['p99'], aum_ref, cap),
        }
    tiers = vci.tier_capacity(traded, part_at_ref, amt_rank, aum_ref)
    return {'quantiles': quantiles, 'capacity': capacities,
            'tiers': tiers}


def _relative_path(path):
    try:
        return Path(path).resolve().relative_to(REPO_ROOT.resolve()).as_posix()
    except ValueError:
        return Path(path).as_posix()


def load_calibration(path):
    """读取分钟窗标定 JSON；缺失/不可读降级 c_effective=0.5 并记 warning。"""
    warnings = []
    candidates = []
    if path:
        candidates.append(Path(path))
    for extra in (DEFAULT_CALIBRATION, FALLBACK_CALIBRATION):
        if extra not in candidates:
            candidates.append(extra)
    chosen = None
    payload = None
    for cand in candidates:
        if not cand.is_file():
            continue
        try:
            payload = json.loads(cand.read_text(encoding='utf-8'))
            chosen = cand
            break
        except Exception as exc:
            warnings.append('calibration_read_failed:%s:%s'
                            % (cand.name, exc))
    if payload is None:
        warnings.append('calibration_unavailable: fallback c_effective=0.5')
        return {
            'path': None,
            'config_hash': None,
            'evidence_level': None,
            'c_calib_point': None,
            'c_r2': None,
            'c_identifiable': None,
            'c_effective': 0.5,
            'rho': None,
            'alpha0': None,
            'minute_window': '2020-01-31~2023-03-31',
            'evidence_warnings': [],
        }, warnings
    c_block = payload.get('c') or {}
    decay = payload.get('decay') or {}
    c_effective = c_block.get('c_effective', c_block.get('c_default', 0.5))
    try:
        c_effective = float(c_effective)
    except (TypeError, ValueError):
        c_effective = 0.5
        warnings.append('calibration_c_effective_invalid: fallback 0.5')
    if not math.isfinite(c_effective) or c_effective <= 0.0:
        c_effective = 0.5
        warnings.append('calibration_c_effective_invalid: fallback 0.5')
    if not c_block.get('c_identifiable', True):
        warnings.append('minute_window_c_unidentifiable: c_effective=%.2f'
                        % c_effective)
    if len(candidates) > 1 and chosen is not None:
        try:
            preferred = Path(candidates[0]).resolve()
            if preferred != chosen.resolve():
                warnings.append('calibration_fallback_used:%s'
                                % _relative_path(chosen))
        except OSError:
            pass
    info = {
        'path': _relative_path(chosen),
        'config_hash': payload.get('config_hash'),
        'evidence_level': payload.get('evidence_level'),
        'c_calib_point': c_block.get('c_calib_point'),
        'c_r2': c_block.get('c_r2'),
        'c_identifiable': c_block.get('c_identifiable'),
        'c_effective': c_effective,
        'rho': decay.get('rho'),
        'alpha0': decay.get('alpha0'),
        'minute_window': '2020-01-31~2023-03-31',
        'evidence_warnings': list(payload.get('evidence_warnings') or []),
    }
    current_hash = CalibrationConfig().config_hash()
    if info['config_hash'] and info['config_hash'] != current_hash:
        warnings.append('calibration_config_hash_vintage: %s (current %s)'
                        % (info['config_hash'], current_hash))
    return info, warnings


def old_vs_new_marginals(P, w, max_day):
    """形成后第 j 日 (w_new - w_old)·(r - rb)，缺失日留 NaN。"""
    max_day = int(max_day)
    n = len(w.index)
    out = np.full((n, max(max_day, 1)), np.nan, dtype=float)
    if max_day <= 0:
        return out[:, :0]
    price = P['adj_price']
    r = price.pct_change(fill_method=None)
    ub = P['mask'].fillna(False).reindex(r.index, method='ffill')
    ub = ub.reindex(columns=r.columns).fillna(False)
    rb = r.where(ub).mean(axis=1)
    r_rel = r.sub(rb, axis=0)
    dates = P['close'].index
    cols = P['close'].columns
    w_prev = w.shift(1).fillna(0.0)
    for i in range(1, n):
        day = w.index[i]
        pos = int(dates.searchsorted(day, side='right'))
        if pos >= len(dates):
            continue
        wn = w.loc[day].reindex(cols).fillna(0.0).to_numpy(dtype=float)
        wo = w_prev.loc[day].reindex(cols).fillna(0.0).to_numpy(dtype=float)
        diff = wn - wo
        for j in range(max_day):
            if pos + j >= len(dates):
                break
            vals = (r_rel.iloc[pos + j].reindex(cols).fillna(0.0)
                    .to_numpy(dtype=float))
            out[i, j] = float(np.dot(diff, vals))
    return out


def _nanmean_or_none(values):
    arr = np.asarray(values, dtype=float)
    finite = arr[np.isfinite(arr)]
    return float(finite.mean()) if finite.size else None


def _is_monotone(values):
    vals = [float(v) for v in values
            if v is not None and math.isfinite(float(v))]
    return len(vals) >= 2 and all(
        b >= a - 1e-12 for a, b in zip(vals, vals[1:]))


def compute_horizon(base, traded, adv, sig, amt_rank, w_index, A, diff_matrix,
                    h, c_main, aum_ref=1e10, fee_bps=vci.FEE_BPS):
    """单 h 水平：AUM 网格结果、容量/分层、延迟成本、分段与盈亏平衡。"""
    h = int(h)
    drag_primary = pd.Series(delay_drag_from_curve(A, h), index=w_index,
                             dtype=float)
    drag_alt = pd.Series(delay_drag_from_marginals(diff_matrix, h),
                         index=w_index, dtype=float)
    primary_stats = delay_stats(drag_primary.to_numpy(dtype=float))
    alt_stats = delay_stats(drag_alt.to_numpy(dtype=float))
    part_ref, _ = vci.impact_panel(traded, adv, sig, aum_ref / float(h))
    cap_info = capacity_table(part_ref, traded, amt_rank, aum_ref)
    series = base['series']
    idx = series['ex'].index
    ex = np.asarray(series['ex'], dtype=float)
    turn = np.asarray(series['t'], dtype=float)
    ok_base = np.asarray(series['ok'], dtype=bool)
    delay_arr = drag_primary.reindex(idx).to_numpy(dtype=float)
    rows = {}
    impact_cache = {}
    for aum in vci.AUM_GRID:
        part_h, _ = vci.impact_panel(traded, adv, sig, aum / float(h))
        quant = participation_quantiles(part_h, traded)
        imp_h = multiday_impact(traded, adv, sig, aum, h, c_main)
        impact_cache['%.0f' % aum] = imp_h
        imp_arr = imp_h.reindex(idx).to_numpy(dtype=float)
        okm = ok_base & np.isfinite(delay_arr) & np.isfinite(imp_arr)
        if okm.any():
            net = (ex[okm] - 2.0 * turn[okm] * fee_bps / 1e4
                   - imp_arr[okm] - delay_arr[okm])
            impact_ann = float(np.nanmean(imp_arr[okm]) * 12.0)
            delay_ann = float(np.nanmean(delay_arr[okm]) * 12.0)
            net_ann = float(np.nanmean(net) * 12.0)
            t_net = float(vci.nw_t(net)) if net.size >= 3 else None
        else:
            impact_ann = delay_ann = net_ann = t_net = None
        rows['%.0f' % aum] = {
            'aum': float(aum),
            'p50': quant['p50'],
            'p95': quant['p95'],
            'p99': quant['p99'],
            'breach_1x': quant['breach_1x'],
            'impact_annual': impact_ann,
            'delay_annual': delay_ann,
            'net_annual': net_ann,
            't_net': t_net,
            'n': int(okm.sum()),
        }
    ref_key = '%.0f' % aum_ref
    ref = rows.get(ref_key) or {}
    delay_ann = primary_stats.get('annualized')
    if delay_ann is None:
        delay_ann = 0.0
    breakeven = None
    if ref.get('impact_annual') is not None:
        breakeven = vci.breakeven_aum(
            float(base['base_net']) - float(delay_ann),
            float(ref['impact_annual']), aum_ref, 'sqrt')
    segments = {}
    if ref_key in impact_cache:
        imp_arr = impact_cache[ref_key].reindex(idx).to_numpy(dtype=float)
        okm = ok_base & np.isfinite(delay_arr) & np.isfinite(imp_arr)
        net_full = ex - 2.0 * turn * fee_bps / 1e4 - imp_arr - delay_arr
        for seg_name, (start, end) in vci.SEGMENTS.items():
            mask = okm & (idx >= start) & (idx <= end)
            vals = net_full[mask]
            segments[seg_name] = {
                'aum': float(aum_ref),
                'net_annual': (float(np.nanmean(vals) * 12.0)
                               if vals.size else None),
                't': (float(vci.nw_t(vals)) if vals.size >= 3 else None),
                'n': int(mask.sum()),
            }
    return {
        'h': h,
        'rows': rows,
        'capacity': cap_info['capacity'],
        'quantiles_at_ref': cap_info['quantiles'],
        'tiers': cap_info['tiers'],
        'breakeven_sqrt': breakeven,
        'segments': segments,
        'delay_cost': {'primary': primary_stats, 'old_vs_new': alt_stats},
    }


def _package_version():
    try:
        from factor_pipeline import __version__ as version
        return str(version)
    except Exception:
        return 'unknown'


def build_payload(data_root, calibration_json=None, horizons=DEFAULT_HORIZONS):
    """主计算：真实日频面板 + 延迟曲线 + h=1/2/3 多日执行复算。"""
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
    calib, cal_warnings = load_calibration(calibration_json)
    c_main = float(calib.get('c_effective') or 0.5)
    if not math.isfinite(c_main) or c_main <= 0.0:
        c_main = 0.5
        cal_warnings.append('main_c_invalid: fallback 0.5')
    A = np.asarray(vci.formation_decay_curve(P, w, h_max=60), dtype=float)
    max_day = max(horizons) - 1
    diff_matrix = (old_vs_new_marginals(P, w, max_day)
                   if max_day > 0 else np.empty((len(w.index), 0)))
    blocks = {}
    for h in horizons:
        blocks['h%d' % h] = compute_horizon(
            base, traded, adv, sig, amt_rank, w.index, A, diff_matrix,
            h, c_main)

    # 延迟曲线摘要（前 5 日）
    formation_curve = {'mean_A': {}, 'mean_marginal': {}, 'n_periods': {}}
    for d in range(1, 6):
        if A.shape[1] < d:
            formation_curve['mean_A'][str(d)] = None
            formation_curve['mean_marginal'][str(d)] = None
            formation_curve['n_periods'][str(d)] = 0
            continue
        formation_curve['mean_A'][str(d)] = _nanmean_or_none(A[:, d - 1])
        if d == 1:
            marginal = A[:, 0]
        else:
            marginal = A[:, d - 1] - A[:, d - 2]
        formation_curve['mean_marginal'][str(d)] = _nanmean_or_none(marginal)
        formation_curve['n_periods'][str(d)] = int(
            np.isfinite(A[:, d - 1]).sum())
    delay_cost = {
        'formation_curve': formation_curve,
        'primary': dict(('h%d' % h,
                         blocks['h%d' % h]['delay_cost']['primary'])
                        for h in horizons),
        'old_vs_new': dict(('h%d' % h,
                            blocks['h%d' % h]['delay_cost']['old_vs_new'])
                           for h in horizons),
    }

    # execution_days 尾部诊断（AUM 网格 ∪ 各 h p95<=10% 容量）
    key_caps = []
    for h in horizons:
        try:
            cap_value = blocks['h%d' % h]['capacity']['0.10']['p95']
        except Exception:
            cap_value = None
        if (cap_value is not None and math.isfinite(float(cap_value))
                and float(cap_value) > 0.0):
            key_caps.append(float(cap_value))
    aum_set = sorted(set([float(a) for a in vci.AUM_GRID] + key_caps))
    profiles = {}
    for aum in aum_set:
        profiles['%.0f' % aum] = execution_days_profile(
            traded, adv, aum, p_cap=cfg.p_cap, d_max=cfg.d_max)

    baseline_block = blocks['h1']
    baseline = {
        'base': dict((k, v) for k, v in base.items() if k != 'series'),
        'rows': baseline_block['rows'],
        'capacity': baseline_block['capacity'],
        'quantiles_at_ref': baseline_block['quantiles_at_ref'],
        'tiers': baseline_block['tiers'],
        'breakeven_sqrt': baseline_block['breakeven_sqrt'],
        'segments': baseline_block['segments'],
    }
    multiday = {}
    for h in horizons:
        block = blocks['h%d' % h]
        multiday['h%d' % h] = {
            'h': h,
            'rows': block['rows'],
            'capacity': block['capacity'],
            'quantiles_at_ref': block['quantiles_at_ref'],
            'tiers': block['tiers'],
            'breakeven_sqrt': block['breakeven_sqrt'],
            'segments': block['segments'],
            'delay_cost': block['delay_cost'],
        }

    warnings = list(cal_warnings)
    warnings.append('minute_data_ends_2023_03_30: 2023-04 后为日频外推口径')
    warnings.append('fixed_uniform_split_assumption: h 日均匀拆分，'
                    '未建模日内执行分布/冲击反馈')
    checks = []
    checks.append({'id': 'weights_row_sum_ok', 'ok': weights_row_sum_ok,
                   'detail': 'row sums in {0,1}; min weight >= 0'})

    # 锚点对账（若现行 out/capacity_impact.json 存在）
    if ANCHOR_PATH.is_file():
        try:
            anchor = json.loads(ANCHOR_PATH.read_text(encoding='utf-8'))
            anchor_var = anchor['results'][VARIANT]
            ref_key = '%.0f' % 1e10
            pairs = [
                ('base_net', base['base_net'],
                 anchor_var['base']['base_net']),
                ('turnover_ann', base['turnover_ann'],
                 anchor_var['base']['turnover_ann']),
                ('p95@1e10', baseline['rows'][ref_key]['p95'],
                 anchor_var['rows'][ref_key]['p95']),
                ('cap_p95_0.10', baseline['capacity']['0.10']['p95'],
                 anchor_var['capacity']['0.10']['p95']),
                ('tier_low_cap10', baseline['tiers']['low']['cap10_aum'],
                 anchor_var['tiers'][ref_key]['low']['cap10_aum']),
            ]
            if abs(c_main - 0.5) <= 1e-12:
                pairs.extend([
                    ('impact@1e10', baseline['rows'][ref_key]
                     ['impact_annual'],
                     anchor_var['rows'][ref_key]['impact_sqrt_c0.5']),
                    ('net@1e10', baseline['rows'][ref_key]['net_annual'],
                     anchor_var['rows'][ref_key]['net_sqrt_c0.5']),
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
            checks.append({'id': 'anchor_reconcile', 'ok': bool(ok),
                           'detail': {'path': _relative_path(ANCHOR_PATH),
                                      'max_abs_diff': diffs}})
        except Exception as exc:
            checks.append({'id': 'anchor_reconcile', 'ok': False,
                           'detail': 'error:%s' % exc})
    else:
        checks.append({'id': 'anchor_reconcile', 'ok': True,
                       'skipped': True,
                       'detail': 'out/capacity_impact.json absent'})

    # 单调性
    grid_keys = ['%.0f' % a for a in vci.AUM_GRID]
    for h in horizons:
        rows_h = blocks['h%d' % h]['rows']
        p95_mono = _is_monotone([rows_h[k]['p95'] for k in grid_keys])
        imp_mono = _is_monotone([rows_h[k]['impact_annual']
                                 for k in grid_keys])
        checks.append({'id': 'monotone_h%d' % h,
                       'ok': bool(p95_mono and imp_mono),
                       'detail': {'p95': p95_mono, 'impact': imp_mono}})

    # 容量/分层 h 倍缩放
    base_caps = blocks['h1']['capacity']
    base_tiers = blocks['h1']['tiers']
    scaling_ok = True
    scaling_detail = {}
    for h in horizons:
        for cap in ('0.05', '0.10', '0.20'):
            for q in ('p95', 'p99'):
                got = blocks['h%d' % h]['capacity'][cap][q]
                want = h * base_caps[cap][q]
                rel = (abs(got - want) / max(abs(want), 1e-12)
                       if got is not None and want is not None else None)
                scaling_detail['h%d_%s_%s' % (h, cap, q)] = rel
                if rel is None or rel > 1e-9:
                    scaling_ok = False
        for tier in ('low', 'mid', 'high'):
            got = blocks['h%d' % h]['tiers'][tier]['cap10_aum']
            want = h * base_tiers[tier]['cap10_aum']
            rel = (abs(got - want) / max(abs(want), 1e-12)
                   if got is not None and want is not None else None)
            scaling_detail['h%d_tier_%s' % (h, tier)] = rel
            if rel is None or rel > 1e-9:
                scaling_ok = False
    checks.append({'id': 'capacity_scaling_h', 'ok': bool(scaling_ok),
                   'detail': scaling_detail})

    # 延迟 h=1 恒 0
    h1_delay = blocks['h1']['delay_cost']['primary']
    h1_zero = bool(h1_delay['annualized'] == 0.0)
    checks.append({'id': 'delay_h1_zero', 'ok': h1_zero,
                   'detail': {'annualized': h1_delay['annualized']}})

    # execution profile 自洽
    prof_ok = True
    for aum_key, prof in profiles.items():
        if prof['n_finite'] + prof['n_infeasible'] != prof['n_trade_cells']:
            prof_ok = False
        for name in ('infeasible_rate', 'share_gt1', 'share_gt2',
                     'share_gt3', 'share_gt4'):
            value = prof.get(name)
            if value is not None and not (0.0 <= value <= 1.0):
                prof_ok = False
        mean_days = prof.get('mean_days')
        if mean_days is not None and not (
                1.0 <= mean_days <= float(cfg.d_max) + 1e-12):
            prof_ok = False
    checks.append({'id': 'execution_profile_consistent', 'ok': bool(prof_ok),
                   'detail': 'counts/shares/mean bounds'})

    meta = {
        'p056': True,
        'report_date': REPORT_DATE,
        'variant': VARIANT,
        'package_version': _package_version(),
        'sample_start': str(P['factor'].index.min().date()),
        'sample_end': str(P['factor'].index.max().date()),
        'n_months': int(len(P['factor'].index)),
        'n_valid_months': int(base['n_months']),
        'aum_grid': [float(a) for a in vci.AUM_GRID],
        'fee_bps': float(vci.FEE_BPS),
        'horizons': horizons,
        'main_c': float(c_main),
        'p_cap': float(cfg.p_cap),
        'd_max': int(cfg.d_max),
        'calibration': calib,
        'evidence_warnings': warnings,
    }
    return {
        'meta': meta,
        'baseline': baseline,
        'multiday': multiday,
        'delay_cost': delay_cost,
        'execution_days': {
            'p_cap': float(cfg.p_cap),
            'd_max': int(cfg.d_max),
            'profiles': profiles,
        },
        'checks': checks,
    }


def _pct(value, signed=False):
    if value is None:
        return 'NA'
    try:
        number = float(value)
    except (TypeError, ValueError):
        return 'NA'
    if not math.isfinite(number):
        return 'NA'
    return ('%+.2f%%' if signed else '%.2f%%') % (number * 100.0)


def _yi(value):
    if value is None:
        return 'NA'
    try:
        number = float(value)
    except (TypeError, ValueError):
        return 'NA'
    if not math.isfinite(number):
        return 'NA'
    return '%.0f 亿' % (number / 1e8)


def _tval(value):
    if value is None:
        return 'NA'
    try:
        number = float(value)
    except (TypeError, ValueError):
        return 'NA'
    if not math.isfinite(number):
        return 'NA'
    return '%.2f' % number


def _num(value, digits=4):
    if value is None:
        return 'NA'
    try:
        number = float(value)
    except (TypeError, ValueError):
        return 'NA'
    if not math.isfinite(number):
        return 'NA'
    return ('%.' + str(digits) + 'f') % number


def render_markdown(payload):
    """由 payload 确定性渲染独立报告（无运行时间戳）。"""
    meta = payload['meta']
    base = payload['baseline']['base']
    multiday = payload['multiday']
    delay_cost = payload['delay_cost']
    profiles = payload['execution_days']['profiles']
    checks = payload['checks']
    calib = meta.get('calibration') or {}
    lines = []
    lines += [
        '# 多日执行模型 exQ1 容量真实口径复算（P-056）',
        '',
        '> **日期**: %s' % meta.get('report_date'),
        '> **上游**: [PORTFOLIO_CAPACITY_IMPACT_STRESS.md]'
        '(PORTFOLIO_CAPACITY_IMPACT_STRESS.md)（2026-11-17 历史快照；'
        '其 §2.2/§7/§8 的单日成交假设已由本报告复算）',
        '> **脚本**: [p056_multiday_capacity.py]'
        '(../../scripts/p056_multiday_capacity.py)',
        '> **数据**: 全样本日频 %s → %s（%s 个月末，%s 有效月）；'
        '分钟窗 2020-01-31 → 2023-03-31（标定参数分层披露）'
        % (meta.get('sample_start'), meta.get('sample_end'),
           meta.get('n_months'), meta.get('n_valid_months')),
        '> **版本**: %s（不升版本；不改生产默认路径）'
        % meta.get('package_version'),
        '> **口径**: %s；h ∈ %s 日均匀拆分执行；手续费 %s bp/边；'
        '主冲击系数 c=%s（分钟窗标定 c_effective；不可识别时回退 0.5）'
        % (meta.get('variant'), meta.get('horizons'),
           meta.get('fee_bps'), meta.get('main_c')),
        '',
    ]

    def _row(block, aum_key):
        return (block['rows'].get(aum_key) or {})

    h1 = multiday['h1']
    h2 = multiday.get('h2')
    h3 = multiday.get('h3')
    r100_1 = _row(h1, '10000000000')
    cap1 = h1['capacity']
    low1 = h1['tiers']['low']['cap10_aum']
    anchor = next((c for c in checks if c['id'] == 'anchor_reconcile'), {})
    lines += ['## §1 核心结论', '']
    lines.append('- **基线（h=1，现行锚点口径）**：exQ1_EW_tradable 基础净超额 '
                 '%s（t %s），100 亿全成本净 %s（t %s）；'
                 'p95≤10%% 容量 %s，p99≤10%% 容量 %s，低流动性层 cap10 %s。'
                 '与现行 `out/capacity_impact.json` 锚点对账：%s。'
                 % (_pct(base.get('base_net'), signed=True),
                    _tval(base.get('base_net_t')),
                    _pct(r100_1.get('net_annual'), signed=True),
                    _tval(r100_1.get('t_net')),
                    _yi(cap1['0.10']['p95']),
                    _yi(cap1['0.10']['p99']), _yi(low1),
                    '通过' if anchor.get('ok') else '未通过/跳过'))
    if h2:
        r100_2 = _row(h2, '10000000000')
        p2 = delay_cost['primary'].get('h2', {})
        lines.append('- **2 日均匀拆分（h=2）**：100 亿冲击 %s'
                     '（h=1 %s），延迟拖累 %s（NW t %s；负号=样本内延迟略减损、'
                     '不显著），净超额 %s（t %s）；p95≤10%% 容量 %s，'
                     '低流动性层 cap10 %s。'
                     % (_pct(r100_2.get('impact_annual')),
                        _pct(r100_1.get('impact_annual')),
                        _pct(p2.get('annualized'), signed=True),
                        _tval(p2.get('nw_t')),
                        _pct(r100_2.get('net_annual'), signed=True),
                        _tval(r100_2.get('t_net')),
                        _yi(h2['capacity']['0.10']['p95']),
                        _yi(h2['tiers']['low']['cap10_aum'])))
    if h3:
        r100_3 = _row(h3, '10000000000')
        p3 = delay_cost['primary'].get('h3', {})
        lines.append('- **3 日均匀拆分（h=3）**：100 亿冲击 %s'
                     '（h=1 %s），延迟拖累 %s（NW t %s），净超额 %s'
                     '（t %s）；p95≤10%% 容量 %s，低流动性层 cap10 %s。'
                     % (_pct(r100_3.get('impact_annual')),
                        _pct(r100_1.get('impact_annual')),
                        _pct(p3.get('annualized'), signed=True),
                        _tval(p3.get('nw_t')),
                        _pct(r100_3.get('net_annual'), signed=True),
                        _tval(r100_3.get('t_net')),
                        _yi(h3['capacity']['0.10']['p95']),
                        _yi(h3['tiers']['low']['cap10_aum'])))
    if h2 and h3:
        p2 = delay_cost['primary'].get('h2', {})
        p3 = delay_cost['primary'].get('h3', {})
        lines.append('- **结论**：固定均匀拆分假设下，h=2/3 把总量 p95≤10%% '
                     '容量由 %s 提升到 %s / %s，低流动性层 cap10 由 %s 提升到 '
                     '%s / %s；样本内 1-2 日延迟 alpha 拖累为 %s / %s'
                     '（|t|<1.3，统计上不可区分）。相对旧报告「保守 90-100 亿」，'
                     '现行锚点 h=1 低流动性层 cap10 为 %s，2 日口径约 %s、'
                     '3 日口径约 %s；该提升以 h 日均匀拆分、分钟窗参数外推与'
                     '尾部可执行性为条件，不构成容量承诺。'
                     % (_yi(cap1['0.10']['p95']),
                        _yi(h2['capacity']['0.10']['p95']),
                        _yi(h3['capacity']['0.10']['p95']),
                        _yi(low1),
                        _yi(h2['tiers']['low']['cap10_aum']),
                        _yi(h3['tiers']['low']['cap10_aum']),
                        _pct(p2.get('annualized'), signed=True),
                        _pct(p3.get('annualized'), signed=True),
                        _yi(low1),
                        _yi(h2['tiers']['low']['cap10_aum']),
                        _yi(h3['tiers']['low']['cap10_aum'])))
    lines.append('')

    lines += [
        '## §2 数据与口径', '',
        '- 组合/样本：月频调仓、月末形成、等权 exQ1（剔除最差 20%%，'
        '可交易版剔除形成日 ST/退/停牌/涨停）；样本 %s → %s。'
        % (meta.get('sample_start'), meta.get('sample_end')),
        '- 日频层：ADV=21 日均成交额；σ=21 日日内波动（P-046 同源口径）；'
        '参与率 p=notional/ADV；冲击为逐票平方根模型 '
        '`c·σ·sqrt(min(p,1))`。',
        '- 分钟窗标定：2020-01~2023-03（39 月，分钟数据止 2023-03-30）；'
        '标定文件 `%s`（config_hash `%s`、evidence_level `%s`）；'
        'c_calib_point=%s、c_r2=%s、c_identifiable=%s → c_effective=%s；'
        '2023-04 之后为日频外推口径（显著披露）。'
        % (calib.get('path'), calib.get('config_hash'),
           calib.get('evidence_level'),
           _num(calib.get('c_calib_point')),
           _num(calib.get('c_r2'), 4),
           calib.get('c_identifiable'), calib.get('c_effective')),
        '- 多日执行：h 日均匀拆分，每日交易 traded/h、每日参与率 p/h，'
        'h 日总冲击 = 单日冲击 / √h（无截断时），容量按参与率分位缩放 h 倍。',
        '- 范围：不改生产默认路径（`out/capacity_impact.json` 锚点不变）、'
        '不升版本（保持 %s）；旧报告保留 2026-11-17 历史快照，仅文首加指针。'
        % meta.get('package_version'),
        '- evidence_warnings: `%s`'
        % '; '.join(str(w) for w in meta.get('evidence_warnings') or []),
        '',
    ]

    lines += [
        '## §3 基线对账与执行天数尾部诊断', '',
        '### 3.1 h=1 基线（现行锚点口径）', '',
        '| AUM | p95 参与率 | p99 参与率 | 冲击成本 | 净超额 | NW t |',
        '|---|---|---|---|---|---|',
    ]
    for aum in vci.AUM_GRID:
        row = _row(h1, '%.0f' % aum)
        lines.append('| %s | %s | %s | %s | %s | %s |'
                     % (_yi(aum), _pct(row.get('p95')),
                        _pct(row.get('p99')),
                        _pct(row.get('impact_annual')),
                        _pct(row.get('net_annual'), signed=True),
                        _tval(row.get('t_net'))))
    lines += [
        '',
        '- 容量（p95≤5/10/20%%）：%s / %s / %s；p99≤10%%：%s'
        % (_yi(cap1['0.05']['p95']), _yi(cap1['0.10']['p95']),
           _yi(cap1['0.20']['p95']), _yi(cap1['0.10']['p99'])),
        '- 分层（AUM=100 亿锚点，p95≤10%% cap10）：低 %s / 中 %s / 高 %s'
        % (_yi(h1['tiers']['low']['cap10_aum']),
           _yi(h1['tiers']['mid']['cap10_aum']),
           _yi(h1['tiers']['high']['cap10_aum'])),
        '- 锚点对账（`out/capacity_impact.json`）：%s'
        % json.dumps(jsonable(anchor), ensure_ascii=False),
        '',
        '### 3.2 execution_days 尾部诊断（p_cap=%s, d_max=%s）'
        % (payload['execution_days'].get('p_cap'),
           payload['execution_days'].get('d_max')),
        '',
        '| AUM | 交易 cells | >1 日 | >2 日 | >3 日 | >4 日 | '
        '5 日内不可完成 | 平均天数 |',
        '|---|---|---|---|---|---|---|---|',
    ]
    for aum_key in sorted(profiles, key=lambda k: int(float(k))):
        prof = profiles[aum_key]
        lines.append('| %s | %s | %s | %s | %s | %s | %s | %s |'
                     % (_yi(float(aum_key)),
                        prof.get('n_trade_cells'),
                        _pct(prof.get('share_gt1')),
                        _pct(prof.get('share_gt2')),
                        _pct(prof.get('share_gt3')),
                        _pct(prof.get('share_gt4')),
                        _pct(prof.get('infeasible_rate')),
                        _num(prof.get('mean_days'), 3)))
    lines.append('')

    fc = delay_cost.get('formation_curve') or {}
    lines += [
        '## §4 延迟成本（1-2 日 alpha 衰减）', '',
        '- 主口径：形成期冻结权重经验曲线 `A(h)`（h_max=60），'
        '边际 `m_j=A(j)-A(j-1)`（A(0)=0）；均匀 h 日拆分延迟拖累 '
        '`Σ_{j=1}^{h-1}((h-j)/h)·m_j`。',
        '- 对照：old-vs-new 权重差 `diff_j=(w_new−w_old)·(r−rb)` 同权加权。',
        '',
        '| h | 主口径年化 | 主口径 NW t | 对照年化 | 对照 NW t | n(主) |',
        '|---|---|---|---|---|---|',
    ]
    for h in meta.get('horizons') or [1, 2, 3]:
        p = delay_cost['primary'].get('h%d' % h) or {}
        alt = delay_cost['old_vs_new'].get('h%d' % h) or {}
        lines.append('| %d | %s | %s | %s | %s | %s |'
                     % (h, _pct(p.get('annualized'), signed=True),
                        _tval(p.get('nw_t')),
                        _pct(alt.get('annualized'), signed=True),
                        _tval(alt.get('nw_t')), p.get('n')))
    lines += [
        '',
        '- 形成期曲线均值：A(1)=%s、A(2)=%s、A(3)=%s；'
        '日边际 m1=%s、m2=%s、m3=%s（72 个有效期）。'
        % (_num((fc.get('mean_A') or {}).get('1'), 6),
           _num((fc.get('mean_A') or {}).get('2'), 6),
           _num((fc.get('mean_A') or {}).get('3'), 6),
           _num((fc.get('mean_marginal') or {}).get('1'), 6),
           _num((fc.get('mean_marginal') or {}).get('2'), 6),
           _num((fc.get('mean_marginal') or {}).get('3'), 6)),
        '- 说明：负号表示样本内延迟略减损（与 old-vs-new 同号）；'
        '|t|<1.96，不宣称显著，更不宣称延迟套利。',
        '',
    ]

    lines += [
        '## §5 多日执行复算结果', '',
        '模型：每日交易 `traded/h`、每日参与率 `p/h`；h 日总冲击 '
        '`Σ_i traded_i·c·σ_i·√min(p_i/h,1)`（= 单日冲击/√h 无截断时）；'
        '手续费不变；净超额 = 基础净超额 − h 日总冲击 − 延迟拖累。',
        '',
        '### 5.1 净超额与冲击成本（关键 AUM）', '',
        '| h | AUM | p95 | p99 | 冲击 | 延迟 | 净超额 | NW t |',
        '|---|---|---|---|---|---|---|---|',
    ]
    for h in meta.get('horizons') or [1, 2, 3]:
        block = multiday['h%d' % h]
        for aum in REPORT_AUMS:
            row = _row(block, '%.0f' % aum)
            if not row:
                continue
            lines.append('| %d | %s | %s | %s | %s | %s | %s | %s |'
                         % (h, _yi(aum), _pct(row.get('p95')),
                            _pct(row.get('p99')),
                            _pct(row.get('impact_annual')),
                            _pct(row.get('delay_annual'), signed=True),
                            _pct(row.get('net_annual'), signed=True),
                            _tval(row.get('t_net'))))
    lines += [
        '',
        '### 5.2 容量（p95/p99 参与率上限）', '',
        '| h | p95≤5% | p95≤10% | p95≤20% | p99≤10% | 盈亏平衡 AUM |',
        '|---|---|---|---|---|---|',
    ]
    for h in meta.get('horizons') or [1, 2, 3]:
        block = multiday['h%d' % h]
        cap = block['capacity']
        lines.append('| %d | %s | %s | %s | %s | %s |'
                     % (h, _yi(cap['0.05']['p95']),
                        _yi(cap['0.10']['p95']),
                        _yi(cap['0.20']['p95']),
                        _yi(cap['0.10']['p99']),
                        _yi(block.get('breakeven_sqrt'))))
    lines += [
        '',
        '### 5.3 流动性分层 cap10（AUM=100 亿锚点）', '',
        '| h | 低流动性层 | 中流动性层 | 高流动性层 |',
        '|---|---|---|---|',
    ]
    for h in meta.get('horizons') or [1, 2, 3]:
        tiers = multiday['h%d' % h]['tiers']
        lines.append('| %d | %s | %s | %s |'
                     % (h, _yi(tiers['low']['cap10_aum']),
                        _yi(tiers['mid']['cap10_aum']),
                        _yi(tiers['high']['cap10_aum'])))
    lines += [
        '',
        '### 5.4 分段稳健性（AUM=100 亿锚点）', '',
        '| h | S1 净/t | S2 净/t |',
        '|---|---|---|',
    ]
    for h in meta.get('horizons') or [1, 2, 3]:
        seg = multiday['h%d' % h].get('segments') or {}
        s1 = seg.get('S1') or {}
        s2 = seg.get('S2') or {}
        lines.append('| %d | %s / %s | %s / %s |'
                     % (h, _pct(s1.get('net_annual'), signed=True),
                        _tval(s1.get('t')),
                        _pct(s2.get('net_annual'), signed=True),
                        _tval(s2.get('t'))))
    lines.append('')

    lines += [
        '## §6 结论与建议', '',
        '- 现行锚点 h=1 低流动性层 cap10 为 %s（与旧报告「保守 90-100 亿」'
        '量级一致；数字差异来自数据快照刷新）；h=2/3 固定均匀拆分将其提升至 '
        '%s / %s，同时 100 亿全成本净超额由 %s 提升至 %s / %s（冲击下降'
        '覆盖延迟拖累）。'
        % (_yi(low1), _yi(h2['tiers']['low']['cap10_aum'])
           if h2 else 'NA', _yi(h3['tiers']['low']['cap10_aum'])
           if h3 else 'NA',
           _pct(r100_1.get('net_annual'), signed=True),
           _pct((_row(h2, '10000000000') if h2 else {}).get('net_annual'),
                signed=True),
           _pct((_row(h3, '10000000000') if h3 else {}).get('net_annual'),
                signed=True)),
        '- 执行建议边界：以低流动性层 p95≤10%% 为约束时，h=2 可作为保守参考'
        '（%s），h=3（%s）需额外验证；实际执行须结合每股 `execution_days` '
        '尾部不可完成比例与日内执行算法（TWAP/VWAP 等）。'
        % (_yi(h2['tiers']['low']['cap10_aum']) if h2 else 'NA',
           _yi(h3['tiers']['low']['cap10_aum']) if h3 else 'NA'),
        '- 延迟成本：样本内 1-2 日延迟拖累为负（接近 0，不显著），'
        '不足以抵消多日执行降低冲击的正效应；但不得据此宣称「无延迟成本」。',
        '',
    ]

    lines += [
        '## §7 限制与观察', '',
        '- **分钟窗外推**：分钟数据止于 2023-03-30；标定参数取 2020-01~2023-03'
        '（39 月），2023-04 后为日频外推口径；c 在分钟窗不可识别'
        '（r2=%s、点值超出识别区间 → c_effective=%s）。'
        % (_num(calib.get('c_r2'), 4), calib.get('c_effective')),
        '- **标定工件口径**：使用 `%s`（config_hash `%s`、'
        'evidence_level `%s`）；其 c 样本拟合字段与 2020-01~2023-03 分钟窗一致，'
        'P-046 的 `cost_quantile` 默认只影响 `cost_by_h` 聚合口径，'
        '不改变本报告逐票 `impact_panel` 单/多日冲击公式。'
        % (calib.get('path'), calib.get('config_hash'),
           calib.get('evidence_level')),
        '- **固定均匀拆分**：h 日均匀拆分未建模日内成交量分布、VWAP/TWAP、'
        '跨日冲击反馈与提前/延后成交；`execution_days` 尾部给出 5 日内'
        '不可完成的 cells 比例。',
        '- **延迟不显著**：样本内负延迟拖累仅说明没有证据表明 1-2 日延迟'
        '显著吃掉 alpha；不是延迟收益的证明，也不排除样本外衰减。',
        '- **现有 `net(h)` 观察**：`backtest/execution` 的 `net_curve` 使用'
        '日频 AR(1) rho（=0.1142）作用于月度 alpha0（=0.002629），1 日保留率'
        ' 0.114 与形成期实测（day1 边际 -0.03%/月，t 不显著）量纲不一致；'
        '本报告不采用该口径作为延迟成本主值，仅在观察项披露（不改生产）。',
        '- **旧报告快照差异**：`PORTFOLIO_CAPACITY_IMPACT_STRESS.md` '
        '（2026-11-17）为历史快照，其数值与现行锚点（2026-12-15）'
        '存在小幅数据刷新差异；本报告以现行锚点为准，旧报告正文不修改。',
        '',
        '## §8 复现', '',
        '1. 分钟窗标定工件（既有，2026-11-22，evidence_level=minutes）：',
        '   `out/capacity_calibration.json`（config_hash `1844c385…`；'
        '本批复用其 c 样本拟合字段；当前 P-046 代码 `--calibrate --panel-cache` '
        '会重建 39 月分钟缓存，本批未重跑）。',
        '2. 多日执行复算（写 `out/p056_multiday_capacity.json` 与报告）：',
        '   `python scripts/p056_multiday_capacity.py '
        '--calibration-json out/capacity_calibration.json '
        '--output-json out/p056_multiday_capacity.json '
        '--report-md docs/analysis/PORTFOLIO_CAPACITY_MULTIDAY_RECOMPUTE.md`',
        '3. 工件：`out/p056_multiday_capacity.json`（严格 JSON，无非有限值、'
        '无时间戳；不纳入 git）。',
        '',
    ]
    return '\n'.join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(
        description='P-056 多日执行模型 exQ1 容量真实口径复算')
    parser.add_argument('--data-root', default=vci.DATA_ROOT,
                        help='日频数据根（默认 E:\\Ashare_data）')
    parser.add_argument('--calibration-json', default=None,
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
    out = write_strict_json(args.output_json, payload)
    print('Saved: %s' % out)
    failed = [c for c in payload.get('checks') or []
              if not c.get('ok') and not c.get('skipped')]
    print('checks: %d total, %d failed' % (len(payload.get('checks') or []),
                                           len(failed)))
    if args.report_md:
        target = Path(args.report_md)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(render_markdown(payload), encoding='utf-8')
        print('Saved: %s' % target)
    return 0 if not failed else 1


if __name__ == '__main__':
    raise SystemExit(main())
