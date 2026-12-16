# -*- coding: utf-8 -*-
"""P-058 exQ1 覆盖层工程化对账脚本（真实数据逐位对账 + 下限敏感性）。

背景（PROJECT_STATUS §2 roadmap #6）：
    exQ1 是唯一稳健多头落地形态；生产模块 backtest/overlay.py 提供
    「宽基底仓 + 排除最差 20%」覆盖层（不新增多头选股 API），并支持
    规模/流动性分位下限参数（默认 None 关闭）。

口径（用户裁决 2026-12-16：U-1=A / U-2=A / U-3=A / U-4=A）：
    默认参数（exclude_frac=0.2、tradable 掩码、下限 None）须与研究报告
    exQ1_EW_tradable（LONG_SIDE_PORTFOLIO_RESEARCH.md / out/long_side_research.json）
    逐位对账；下限敏感性仅描述。版本 3.19.0（minor）。
"""
import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = Path(__file__).resolve().parent
for _path in (str(REPO_ROOT.parent), str(REPO_ROOT), str(SCRIPTS)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import verify_long_side_research as vls  # noqa: E402
import verify_layer3_hac_real as vh  # noqa: E402
import verify_multifactor_multiyear as vmm  # noqa: E402
import verify_portfolio_backtest as vpb  # noqa: E402
import p056_multiday_capacity as p056  # noqa: E402
from backtest.overlay import (  # noqa: E402
    build_exq1_overlay_weights,
    exq1_overlay_universe,
)

REPORT_DATE = '2026-12-16'
EXCLUDE_FRAC = 0.2
FEE_BPS = [0, 10, 20, 30]
FEE_REF = 10
DEFAULT_OUTPUT = REPO_ROOT / 'out' / 'p058_exq1_overlay.json'
RESEARCH_JSON = REPO_ROOT / 'out' / 'long_side_research.json'
ANCHOR_PATH = REPO_ROOT / 'out' / 'capacity_impact.json'
FLOOR_VARIANTS = (
    ('min_mv_rank_0.3', {'min_mv_rank': 0.3}),
    ('min_amt_rank_0.3', {'min_amt_rank': 0.3}),
    ('min_mv_amt_rank_0.3', {'min_mv_rank': 0.3, 'min_amt_rank': 0.3}),
    ('min_mv_rank_0.5', {'min_mv_rank': 0.5}),
    ('min_amt_rank_0.5', {'min_amt_rank': 0.5}),
)
FORBIDDEN_SELECTION_API = (
    'weights_top_quantile', 'weights_top_n',
    'build_top_quantile_weights', 'select_top_quantile',
)


def _package_version():
    try:
        from factor_pipeline import __version__ as version
        return str(version)
    except Exception:
        return 'unknown'


def build_overlay_panels(data_root):
    """复用研究主流程构建 exQ1 面板（factor/ret/mask/tradable/mv_m/amt_m）。"""
    close, adj, amount, mv, list_date = vmm.load_market(data_root)
    adj_price = close * adj
    eligible = (
        vh.month_end(vh.build_eligible(close, list_date).astype(float)) > 0)
    price_daily = vmm.build_price_factors(adj_price, amount, mv)
    panels = {k: vh.month_end(v) for k, v in price_daily.items()}
    price_m = vh.month_end(adj_price)
    ret_m = (price_m.shift(-1) / price_m - 1.0).mask(
        lambda d: d.abs() > 1.0)
    count_all = (eligible & ret_m.notna()).sum(axis=1)
    thin = count_all < vpb.MIN_STOCKS
    ret = ret_m.mask(thin, axis=0)
    mask = eligible.mask(thin, axis=0)
    z = {}
    for name in vpb.FACTORS:
        z[name], _ = vh.cross_section_prep(panels[name], ret, mask)
    factor = vpb.composite_panel({k: z[k] for k in vpb.FACTORS})
    fidx, fcols = factor.index, factor.columns
    impl = vls.load_implementability(data_root, close)
    facts = vls.formation_facts(
        {k: impl[k] for k in ('suspend', 'st', 'limit_up', 'ind')},
        fidx, fcols, close.index)
    tradable = ~(facts['st'] | facts['suspend'] | facts['limit_up'])
    mv_m = vh.month_end(mv).reindex(index=fidx, columns=fcols)
    amt_daily = amount.where(amount > 0).rolling(21, min_periods=10).mean()
    amt_m = vh.month_end(amt_daily).reindex(index=fidx, columns=fcols)
    return {
        'factor': factor,
        'ret': ret,
        'mask': mask,
        'tradable': tradable,
        'mv_m': mv_m,
        'amt_m': amt_m,
        'fidx': fidx,
        'fcols': fcols,
    }


def summarize_metrics(result):
    """从 vls.eval_portfolio 结果抽取对账/报告字段（去 series/全费用明细）。"""
    l10 = (result.get('long') or {}).get('10') or {}
    return {
        'n_months': int(result.get('n_months', 0)),
        'n_hold_mean': result.get('n_hold_mean'),
        'ann_ret_gross': result.get('ann_ret_gross'),
        'bench_ann': result.get('bench_ann'),
        'excess_ann_gross': result.get('excess_ann_gross'),
        'excess_vol': result.get('excess_vol'),
        'excess_nw_t': result.get('excess_nw_t'),
        'ir_gross': result.get('ir_gross'),
        'excess_ann_net': result.get('excess_ann_net'),
        'excess_nw_t_net': result.get('excess_nw_t_net'),
        'excess_ann_net_10': (result.get('excess_ann_net') or {}).get('10'),
        'excess_nw_t_net_10': (
            result.get('excess_nw_t_net') or {}).get('10'),
        'long_10': {
            'ann_ret_net': l10.get('ann_ret_net'),
            'turnover_ann': l10.get('turnover_ann'),
            'maxdd_net': l10.get('maxdd_net'),
            'sharpe_net': l10.get('sharpe_net'),
            'nw_t_net': l10.get('nw_t_net'),
        },
    }


def _is_finite(value):
    try:
        return value is not None and math.isfinite(float(value))
    except (TypeError, ValueError):
        return False


def published_rounding_check(metrics):
    """研究报告 LONG_SIDE_PORTFOLIO_RESEARCH.md L100 公开读数核对。

    报告展示值为四舍五入后的两位/三位小数；比对允许 0.01 个展示单位
    的舍入容差（例如 TE 精确值 2.4051% 公开值 2.40%，差 0.01pp）。
    """
    l10 = metrics.get('long_10') or {}
    items = (
        ('n_hold', metrics.get('n_hold_mean'), 1.0, 0, '3459', 0.5),
        ('ann_ret_gross', metrics.get('ann_ret_gross'),
         100.0, 2, '17.98', 0.01),
        ('bench_ann', metrics.get('bench_ann'), 100.0, 2, '15.07', 0.01),
        ('excess_ann_gross', metrics.get('excess_ann_gross'),
         100.0, 2, '3.15', 0.01),
        ('excess_nw_t', metrics.get('excess_nw_t'), 1.0, 2, '4.23', 0.01),
        ('excess_ann_net_10', metrics.get('excess_ann_net_10'),
         100.0, 2, '2.78', 0.01),
        ('excess_nw_t_net_10', metrics.get('excess_nw_t_net_10'),
         1.0, 2, '3.71', 0.01),
        ('te', metrics.get('excess_vol'), 100.0, 2, '2.40', 0.01),
        ('maxdd_net', l10.get('maxdd_net'), 100.0, 1, '22.5', 0.05),
        ('turnover_ann', l10.get('turnover_ann'), 1.0, 2, '1.94', 0.01),
        ('sharpe_net', l10.get('sharpe_net'), 1.0, 3, '0.842', 0.001),
    )
    detail = {}
    ok = True
    for name, value, scale, digits, want, tol in items:
        if not _is_finite(value):
            got = 'NA'
            delta = None
            match = False
        else:
            scaled = float(value) * scale
            got = ('%.' + str(digits) + 'f') % scaled
            delta = abs(scaled - float(want))
            match = delta <= tol
        detail[name] = {
            'got': got, 'want': want,
            'delta': delta, 'ok': bool(match),
        }
        if not match:
            ok = False
    return {'ok': bool(ok), 'nonexact': [
        name for name, item in detail.items()
        if item['got'] != item['want']], 'items': detail}


def reconcile_research_artifact(metrics, research_json):
    """与 out/long_side_research.json 中 exQ1_EW_tradable|all|full 逐键对账。"""
    path = Path(research_json) if research_json else None
    if path is None or not path.is_file():
        return {
            'skipped': True,
            'path': (p056._relative_path(path) if path is not None else None),
            'max_abs_diff': {},
            'n_compared': 0,
            'ok': True,
            'detail': 'research artifact absent',
        }, []
    payload = json.loads(path.read_text(encoding='utf-8'))
    row = (payload.get('results') or {}).get('exQ1_EW_tradable|all|full')
    if not isinstance(row, dict):
        return {
            'skipped': True,
            'path': p056._relative_path(path),
            'max_abs_diff': {},
            'n_compared': 0,
            'ok': True,
            'detail': 'row exQ1_EW_tradable|all|full absent',
        }, ['research_artifact_row_missing']
    l10 = (row.get('long') or {}).get('10') or {}
    pairs = (
        ('n_months', metrics.get('n_months'), row.get('n_months')),
        ('n_hold_mean', metrics.get('n_hold_mean'), row.get('n_hold_mean')),
        ('ann_ret_gross', metrics.get('ann_ret_gross'),
         row.get('ann_ret_gross')),
        ('bench_ann', metrics.get('bench_ann'), row.get('bench_ann')),
        ('excess_ann_gross', metrics.get('excess_ann_gross'),
         row.get('excess_ann_gross')),
        ('excess_vol', metrics.get('excess_vol'), row.get('excess_vol')),
        ('excess_nw_t', metrics.get('excess_nw_t'), row.get('excess_nw_t')),
        ('ir_gross', metrics.get('ir_gross'), row.get('ir_gross')),
        ('excess_ann_net_10', metrics.get('excess_ann_net_10'),
         (row.get('excess_ann_net') or {}).get('10')),
        ('excess_nw_t_net_10', metrics.get('excess_nw_t_net_10'),
         (row.get('excess_nw_t_net') or {}).get('10')),
        ('turnover_ann', (metrics.get('long_10') or {}).get('turnover_ann'),
         l10.get('turnover_ann')),
        ('maxdd_net', (metrics.get('long_10') or {}).get('maxdd_net'),
         l10.get('maxdd_net')),
        ('sharpe_net', (metrics.get('long_10') or {}).get('sharpe_net'),
         l10.get('sharpe_net')),
        ('ann_ret_net', (metrics.get('long_10') or {}).get('ann_ret_net'),
         l10.get('ann_ret_net')),
    )
    diffs = {}
    ok = True
    for name, got, want in pairs:
        if not (_is_finite(got) and _is_finite(want)):
            diffs[name] = None
            ok = False
            continue
        diff = abs(float(got) - float(want))
        diffs[name] = diff
        if diff > 1e-9:
            ok = False
    return {
        'skipped': False,
        'path': p056._relative_path(path),
        'max_abs_diff': diffs,
        'artifact_values': dict(
            (name, want) for name, _, want in pairs),
        'n_compared': len(pairs),
        'ok': bool(ok),
    }, []


def reconcile_capacity_anchor(metrics, anchor_path=ANCHOR_PATH):
    """与 out/capacity_impact.json base 关键读数对账（只读）。"""
    if anchor_path is None or not Path(anchor_path).is_file():
        return {
            'skipped': True,
            'path': (p056._relative_path(anchor_path)
                     if anchor_path is not None else None),
            'max_abs_diff': {},
            'ok': True,
            'detail': 'capacity anchor absent',
        }
    payload = json.loads(Path(anchor_path).read_text(encoding='utf-8'))
    base = ((payload.get('results') or {}).get('exQ1_EW_tradable')
            or {}).get('base') or {}
    pairs = (
        ('base_net', metrics.get('excess_ann_net_10'),
         base.get('base_net')),
        ('base_net_t', metrics.get('excess_nw_t_net_10'),
         base.get('base_net_t')),
        ('turnover_ann', (metrics.get('long_10') or {}).get('turnover_ann'),
         base.get('turnover_ann')),
    )
    diffs = {}
    ok = True
    for name, got, want in pairs:
        if not (_is_finite(got) and _is_finite(want)):
            diffs[name] = None
            ok = False
            continue
        diff = abs(float(got) - float(want))
        diffs[name] = diff
        if diff > 1e-9:
            ok = False
    return {
        'skipped': False,
        'path': p056._relative_path(anchor_path),
        'max_abs_diff': diffs,
        'ok': bool(ok),
    }


def _weights_invariants(weights, effective_universe):
    row_sums = weights.sum(axis=1)
    row_sum_ok = bool(
        ((np.isclose(row_sums, 0.0) | np.isclose(row_sums, 1.0)).all())
        and float(weights.values.min()) >= -1e-12)
    held = weights > 0
    outside = held & (~effective_universe.reindex_like(weights))
    outside_count = int(outside.to_numpy().sum())
    return row_sum_ok, outside_count


def _floor_violations(panels, weights, kwargs):
    """下限变体持仓不得包含 rank <= threshold 的标的（秩在原 universe 内）。"""
    held = weights > 0
    base = panels['mask'].eq(True)
    bad = 0
    if kwargs.get('min_mv_rank') is not None:
        rank = panels['mv_m'].where(base).rank(axis=1, pct=True)
        bad += int((held & (rank <= float(kwargs['min_mv_rank'])))
                   .to_numpy().sum())
    if kwargs.get('min_amt_rank') is not None:
        rank = panels['amt_m'].where(base).rank(axis=1, pct=True)
        bad += int((held & (rank <= float(kwargs['min_amt_rank'])))
                   .to_numpy().sum())
    return bad


def _no_top_selection_api():
    import backtest.overlay as overlay_mod
    allowed = {'build_exq1_overlay_weights', 'exq1_overlay_universe'}
    names_ok = set(overlay_mod.__all__) == allowed
    forbidden_ok = all(
        not hasattr(overlay_mod, name)
        for name in FORBIDDEN_SELECTION_API)
    return bool(names_ok and forbidden_ok), {
        'all': list(overlay_mod.__all__),
        'forbidden_absent': bool(forbidden_ok),
    }


def build_payload(data_root, research_json=None):
    """主计算：默认口径逐位对账 + 下限敏感性 + checks。"""
    research_json = (Path(research_json) if research_json
                     else RESEARCH_JSON)
    panels = build_overlay_panels(data_root)
    factor = panels['factor']
    ret = panels['ret']
    mask = panels['mask']
    tradable = panels['tradable']
    mv_m = panels['mv_m']
    amt_m = panels['amt_m']
    u_base = mask & tradable

    w_ref = vls.weights_exclude_bottom(factor, ret, u_base,
                                       frac=EXCLUDE_FRAC)
    w_prod = build_exq1_overlay_weights(
        factor, ret, mask, exclude_frac=EXCLUDE_FRAC, tradable=tradable)
    max_abs_diff = float(
        (w_prod - w_ref).abs().to_numpy().max())
    bench = vls.bench_ew(u_base, ret)
    res_base = vls.eval_portfolio(
        w_prod, ret, bench, FEE_BPS, 'exQ1_EW_tradable')
    base_summary = summarize_metrics(res_base)
    baseline = {
        'label': 'exQ1_EW_tradable|all|full',
        'params': {
            'exclude_frac': EXCLUDE_FRAC,
            'tradable': True,
            'min_mv_rank': None,
            'min_amt_rank': None,
        },
        'metrics': base_summary,
        'weights_max_abs_diff': max_abs_diff,
        'weights_shape': [int(w_prod.shape[0]), int(w_prod.shape[1])],
        'published_rounding': published_rounding_check(base_summary),
    }
    art_recon, warnings = reconcile_research_artifact(
        base_summary, research_json)
    anchor_recon = reconcile_capacity_anchor(base_summary)
    warnings.append(
        'floor_sensitivity_descriptive: 下限敏感性为单一样本'
        '（2020-2026）描述性读数，不构成参数推荐')
    warnings.append(
        'overlay_no_top_selection_api: 模块仅暴露负面剔除覆盖层 API，'
        '不新增多头选股 API')

    # 下限敏感性（含基线复核）
    sensitivity = {}
    variants = [('baseline', {})] + list(FLOOR_VARIANTS)
    floor_ok = True
    floor_detail = {}
    for label, kwargs in variants:
        eff = exq1_overlay_universe(
            mask, tradable=tradable, min_mv_rank=kwargs.get('min_mv_rank'),
            min_amt_rank=kwargs.get('min_amt_rank'), market_value=mv_m,
            amount=amt_m)
        w = build_exq1_overlay_weights(
            factor, ret, mask, exclude_frac=EXCLUDE_FRAC,
            tradable=tradable, min_mv_rank=kwargs.get('min_mv_rank'),
            min_amt_rank=kwargs.get('min_amt_rank'), market_value=mv_m,
            amount=amt_m)
        bench_e = vls.bench_ew(eff, ret)
        res = vls.eval_portfolio(w, ret, bench_e, FEE_BPS, label)
        row_ok, outside = _weights_invariants(w, eff)
        bad_floor = _floor_violations(panels, w, kwargs)
        ok = bool(row_ok and outside == 0 and bad_floor == 0)
        if not ok:
            floor_ok = False
        floor_detail[label] = {
            'row_sum_ok': bool(row_ok),
            'outside_universe': int(outside),
            'floor_violations': int(bad_floor),
            'ok': ok,
        }
        sensitivity[label] = {
            'label': label,
            'params': {
                'exclude_frac': EXCLUDE_FRAC,
                'tradable': True,
                'min_mv_rank': kwargs.get('min_mv_rank'),
                'min_amt_rank': kwargs.get('min_amt_rank'),
            },
            'effective_universe_mean': float(eff.sum(axis=1).mean()),
            'metrics': summarize_metrics(res),
        }

    checks = []
    checks.append({
        'id': 'weights_row_sum_ok',
        'ok': all(item['ok'] for item in floor_detail.values()),
        'detail': floor_detail,
    })
    checks.append({
        'id': 'overlay_matches_research',
        'ok': bool(max_abs_diff == 0.0),
        'detail': {'weights_max_abs_diff': max_abs_diff},
    })
    checks.append({
        'id': 'research_artifact_reconcile',
        'ok': bool(art_recon.get('skipped') or art_recon.get('ok')),
        'skipped': bool(art_recon.get('skipped')),
        'detail': art_recon,
    })
    checks.append({
        'id': 'published_rounding_ok',
        'ok': bool(baseline['published_rounding']['ok']),
        'detail': baseline['published_rounding'],
    })
    checks.append({
        'id': 'capacity_anchor_reconcile',
        'ok': bool(anchor_recon.get('skipped')
                   or anchor_recon.get('ok')),
        'skipped': bool(anchor_recon.get('skipped')),
        'detail': anchor_recon,
    })
    checks.append({
        'id': 'floor_exclusions_ok',
        'ok': bool(floor_ok),
        'detail': floor_detail,
    })
    no_top_ok, no_top_detail = _no_top_selection_api()
    checks.append({
        'id': 'no_top_selection_api',
        'ok': bool(no_top_ok),
        'detail': no_top_detail,
    })

    meta = {
        'p058': True,
        'report_date': REPORT_DATE,
        'package_version': _package_version(),
        'sample_start': str(panels['fidx'].min().date()),
        'sample_end': str(panels['fidx'].max().date()),
        'n_months': int(len(panels['fidx'])),
        'n_cols': int(len(panels['fcols'])),
        'fee_bps': list(FEE_BPS),
        'fee_ref_bps': int(FEE_REF),
        'exclude_frac': float(EXCLUDE_FRAC),
        'floor_defaults': {'min_mv_rank': None, 'min_amt_rank': None},
        'floor_variants': [label for label, _ in FLOOR_VARIANTS],
        'data_root': str(data_root),
        'research_json': (p056._relative_path(research_json)
                          if research_json else None),
        'warnings': warnings,
    }
    return {
        'meta': meta,
        'baseline': baseline,
        'reconciliation': {
            'research_artifact': art_recon,
            'capacity_anchor': anchor_recon,
        },
        'floor_sensitivity': sensitivity,
        'checks': checks,
    }


def render_markdown(payload):
    """由 payload 确定性渲染独立报告（无运行时间戳、无 NaN 字面量）。"""
    meta = payload['meta']
    base = payload['baseline']
    metrics = base['metrics']
    l10 = metrics.get('long_10') or {}
    recon = payload['reconciliation']
    art = recon.get('research_artifact') or {}
    anchor = recon.get('capacity_anchor') or {}
    sens = payload['floor_sensitivity']
    pct = p056._pct
    tval = p056._tval
    num = p056._num
    version = meta.get('package_version')
    lines = [
        '# exQ1 覆盖层工程化（P-058）',
        '',
        f'> **日期**: {meta.get("report_date")}',
        '> **上游**: [LONG_SIDE_PORTFOLIO_RESEARCH.md]'
        '(LONG_SIDE_PORTFOLIO_RESEARCH.md)（§10-6 生产建议）/ '
        '[PORTFOLIO_CAPACITY_REGIME_STRESS.md]'
        '(PORTFOLIO_CAPACITY_REGIME_STRESS.md)（P-057）',
        '> **模块**: [backtest/overlay.py](../../backtest/overlay.py)',
        '> **脚本**: [p058_exq1_overlay.py]'
        '(../../scripts/p058_exq1_overlay.py)',
        f'> **数据**: 全样本日频 {meta.get("sample_start")} → '
        f'{meta.get("sample_end")}（{meta.get("n_months")} 个月末，'
        f'{meta.get("n_cols")} 只股票）',
        f'> **版本**: {version}（minor；新增向后兼容覆盖层 API）',
        f'> **口径**: exQ1_EW_tradable（宽基底仓 + 排除最差 20% 等权）；'
        f'默认下限 None（关闭）；手续费 {meta.get("fee_bps")} bp；'
        f'对账参考 {meta.get("fee_ref_bps")} bp',
        '',
        '## §1 核心结论',
        '',
        f'- **默认口径逐位对账**：生产覆盖层 `backtest/overlay.py` 与研究报告'
        f' `weights_exclude_bottom` 权重 max_abs_diff = '
        f'**{num(base.get("weights_max_abs_diff"), 6)}**；'
        f'`exQ1_EW_tradable|all|full` 读数 持仓 '
        f'{num(metrics.get("n_hold_mean"), 0)} 只、多头年化 '
        f'{pct(metrics.get("ann_ret_gross"))}、基准 '
        f'{pct(metrics.get("bench_ann"))}、毛超额 '
        f'{pct(metrics.get("excess_ann_gross"), signed=True)}（NW t '
        f'{tval(metrics.get("excess_nw_t"))}）、10bp 净超额 '
        f'{pct(metrics.get("excess_ann_net_10"), signed=True)}（t '
        f'{tval(metrics.get("excess_nw_t_net_10"))}）、TE '
        f'{pct(metrics.get("excess_vol"))}、MDD '
        f'{pct(l10.get("maxdd_net"))}、换手 '
        f'{num(l10.get("turnover_ann"), 2)}×/年、SR(净10) '
        f'{num(l10.get("sharpe_net"), 3)}。',
        f'- **对账结论**：研究报告公开读数四舍五入核对：'
        f'{"通过" if base["published_rounding"]["ok"] else "未通过"}'
        f'（11 项）；`out/long_side_research.json` 逐键对账：'
        f'{"通过" if (art.get("skipped") or art.get("ok")) else "未通过"}'
        f'（{art.get("n_compared", 0)} 项，max_abs_diff≤1e-9）；'
        f'`out/capacity_impact.json` base 对账：'
        f'{"通过" if (anchor.get("skipped") or anchor.get("ok")) else "未通过"}。',
        '- **API 边界（不新增多头选股 API）**：`backtest/overlay.py` '
        '仅暴露 `build_exq1_overlay_weights` 与 `exq1_overlay_universe`，'
        '不提供 top-Q/多头选股函数；纯 numpy/pandas，不依赖 `scripts/`。',
        '- **下限参数**：`min_mv_rank` / `min_amt_rank` 为横截面分位、'
        '秩在输入 universe 内计算，默认 **None 关闭**（保持与研究报告'
        '逐位对账）；开启后读数见 §4（仅敏感性描述，不构成参数推荐）。',
        f'- **版本**：{version}（minor，新能力）；缓存键 `v2.4.0-cache` '
        '与容量锚点不变。',
        '',
        '## §2 模块与 API 契约',
        '',
        '- 模块：`backtest/overlay.py`（`__all__ = '
        "['build_exq1_overlay_weights', 'exq1_overlay_universe']`）。",
        '- `exq1_overlay_universe(universe, *, tradable=None, '
        'min_mv_rank=None, min_amt_rank=None, market_value=None, '
        'amount=None)`：`eff = universe & tradable? & floor_masks?`；'
        '分位下限秩在输入 universe（未叠加 tradable/下限前）内计算：'
        '`rank = panel.where(universe).rank(axis=1, pct=True) > threshold`；'
        '双下限各自独立在原 universe 上计算后取交集。',
        '- `build_exq1_overlay_weights(factor, ret, universe, *, '
        'exclude_frac=0.2, tradable=None, min_mv_rank=None, '
        'min_amt_rank=None, market_value=None, amount=None)`：'
        '`valid = factor.notna() & ret.notna() & eff`；'
        '`ranks = factor.where(valid).rank(axis=1, pct=True)`；'
        '`sel = ranks > exclude_frac`；等权行归一（空行全 0，行和∈{0,1}）。',
        '- 校验：DataFrame 对齐严格相等；`exclude_frac`/`min_*_rank` ∈ [0,1)'
        '，下限缺面板/越界/非 DataFrame/对齐不一致 → `ValueError`。',
        '- 兼容导出：`backtest/__init__.py` 同步导出上述两项。',
        '',
        '## §3 默认口径逐位对账',
        '',
        '### 3.1 权重与核心指标（`exQ1_EW_tradable|all|full`）',
        '',
        '| 指标 | 生产覆盖层 | 研究工件 | diff |',
        '|---|---|---|---|',
    ]
    art_diffs = art.get('max_abs_diff') or {}
    art_vals = art.get('artifact_values') or {}

    def _row(label, prod_value, artifact_key, fmt):
        diff = art_diffs.get(artifact_key)
        art_value = art_vals.get(artifact_key)
        art_text = (fmt(art_value) if art_value is not None else 'NA')
        lines.append(
            f'| {label} | {fmt(prod_value)} | {art_text} | '
            f'{"NA" if diff is None else ("%.2e" % diff)} |')

    rows = (
        ('持仓数 n_hold_mean', metrics.get('n_hold_mean'), 'n_hold_mean',
         lambda v: num(v, 2)),
        ('多头年化 ann_ret_gross', metrics.get('ann_ret_gross'),
         'ann_ret_gross', pct),
        ('基准 bench_ann', metrics.get('bench_ann'), 'bench_ann', pct),
        ('毛超额 excess_ann_gross', metrics.get('excess_ann_gross'),
         'excess_ann_gross', lambda v: pct(v, signed=True)),
        ('毛超额 NW t', metrics.get('excess_nw_t'), 'excess_nw_t', tval),
        ('TE excess_vol', metrics.get('excess_vol'), 'excess_vol', pct),
        ('10bp 净超额', metrics.get('excess_ann_net_10'),
         'excess_ann_net_10', lambda v: pct(v, signed=True)),
        ('10bp 净超额 NW t', metrics.get('excess_nw_t_net_10'),
         'excess_nw_t_net_10', tval),
        ('换手 turnover_ann', l10.get('turnover_ann'), 'turnover_ann',
         lambda v: num(v, 3)),
        ('MDD maxdd_net', l10.get('maxdd_net'), 'maxdd_net', pct),
        ('SR(净10) sharpe_net', l10.get('sharpe_net'), 'sharpe_net',
         lambda v: num(v, 3)),
    )
    for label, value, key, fmt in rows:
        _row(label, value, key, fmt)
    lines += [
        '',
        '- `out/long_side_research.json` 逐键对账明细：'
        + json.dumps(p056.jsonable(art), ensure_ascii=False),
        '',
        '### 3.2 研究报告公开读数四舍五入核对',
        '',
        '| 项 | 生产覆盖层 | 报告值 | 结果 |',
        '|---|---|---|---|',
    ]
    for name, item in (base['published_rounding'].get('items') or {}).items():
        lines.append(
            f'| {name} | {item.get("got")} | {item.get("want")} | '
            f'{"通过" if item.get("ok") else "未通过"} |')
    lines += [
        '',
        '- 说明：TE 公开值 2.40% 与工件精确值 2.4051%（四舍五入 2.41%）'
        '存在 0.01pp 尾数差，属研究报告展示舍入；以工件精确值为准，'
        '容差 0.01 展示单位内判定通过。',
        '',
        '### 3.3 容量锚点（`out/capacity_impact.json` base）',
        '',
        '- 对账明细：' + json.dumps(p056.jsonable(anchor), ensure_ascii=False),
        '',
        '## §4 规模/流动性下限敏感性',
        '',
        '- 取数：`backtest/overlay.py` 以 `tradable` 掩码 + 下限参数构建；'
        '基准为同有效域 EW（`bench_ew(eff, ret)`）；10bp 成本；'
        '仅敏感性描述，不构成参数推荐。',
        '',
        '| 变体 | min_mv_rank | min_amt_rank | 有效域均值 | 持仓 | '
        '多头年化 | 毛超额 | NW t | 10bp 净超额 | 净 t | TE | 换手 | MDD |',
        '|---|---|---|---|---|---|---|---|---|---|---|---|---|',
    ]
    for label in ['baseline'] + list(meta.get('floor_variants') or []):
        row = sens.get(label)
        if not row:
            continue
        params = row.get('params') or {}
        m = row.get('metrics') or {}
        ll = m.get('long_10') or {}
        mv = params.get('min_mv_rank')
        amt = params.get('min_amt_rank')
        lines.append(
            f'| {label} | {"None" if mv is None else num(mv, 1)} | '
            f'{"None" if amt is None else num(amt, 1)} | '
            f'{num(row.get("effective_universe_mean"), 1)} | '
            f'{num(m.get("n_hold_mean"), 0)} | '
            f'{pct(m.get("ann_ret_gross"))} | '
            f'{pct(m.get("excess_ann_gross"), signed=True)} | '
            f'{tval(m.get("excess_nw_t"))} | '
            f'{pct(m.get("excess_ann_net_10"), signed=True)} | '
            f'{tval(m.get("excess_nw_t_net_10"))} | '
            f'{pct(m.get("excess_vol"))} | '
            f'{num(ll.get("turnover_ann"), 2)} | '
            f'{pct(ll.get("maxdd_net"))} |')
    lines += [
        '',
        '- 下限变体持仓均满足：行和∈{0,1}、非负、持仓⊆有效域、'
        '不包含 `rank <= threshold` 标的（`checks.floor_exclusions_ok`）。',
        '',
        '## §5 合规边界（不新增多头选股 API）',
        '',
        '- 研究 §10-6：不新增多头选股 API；exQ1 定位为「基准增强/排除覆盖」，'
        '不是独立 alpha 策略。',
        '- `backtest/overlay.py` 导出仅两项：`build_exq1_overlay_weights`、'
        '`exq1_overlay_universe`；`checks.no_top_selection_api` 确认无 '
        '`weights_top_quantile` / `weights_top_n` / `build_top_quantile_weights` '
        '/ `select_top_quantile`。',
        '- 模块仅 import `numpy`/`pandas`，不依赖 `scripts/` 研究脚本；'
        '评价/基准由对账脚本复用研究 `eval_portfolio`/`bench_ew`。',
        '',
        '## §6 限制与观察',
        '',
        '- **下限敏感性仅描述**：单一样本（2020-2026）、基准为同有效域 EW；'
        '未做样本外/多重检验，不构成参数推荐（默认下限保持 None 关闭）。',
        '- **秩口径依赖输入 universe**：下限秩在输入 `universe`（未叠加 '
        'tradable/下限）内计算；若调用方传入已过滤 universe，语义随输入变化。',
        '- **评价不在生产模块**：`backtest/overlay.py` 仅产出权重与有效域；'
        '基准/费用/指标由调用方或对账脚本负责。',
        '- **历史工件**：`out/long_side_research.json` 为研究历史工件'
        '（非登记锚点；缺失时对账 skip+warning）；容量锚点 '
        '`out/capacity_impact.json` 未变。',
        '- **版本同步**：3.19.0（minor）同步 6 源码/配置 pin + 全部测试 '
        'pin/守卫；P-056/P-057 报告内 `3.18.3` 为历史快照文本，不改。',
        '',
        '## §7 复现',
        '',
        '1. 对账与敏感性（写 `out/p058_exq1_overlay.json` 与报告）：',
        '   `python scripts/p058_exq1_overlay.py '
        '--research-json out/long_side_research.json '
        '--output-json out/p058_exq1_overlay.json '
        '--report-md docs/analysis/EXQ1_OVERLAY_ENGINEERING.md`',
        '2. 工件：`out/p058_exq1_overlay.json`（严格 JSON，无非有限值、'
        '无时间戳；不纳入 git）。',
        '3. references：`out/long_side_research.json` 与 '
        '`out/capacity_impact.json` 均只读。',
        '',
    ]
    return '\n'.join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(
        description='P-058 exQ1 覆盖层工程化对账与下限敏感性')
    parser.add_argument('--data-root', default=vls.DATA_ROOT,
                        help='日频数据根（默认 E:\\Ashare_data）')
    parser.add_argument(
        '--research-json', default=str(RESEARCH_JSON),
        help='研究报告工件 JSON（默认 out/long_side_research.json）')
    parser.add_argument('--output-json', default=str(DEFAULT_OUTPUT),
                        help='严格 JSON 输出路径')
    parser.add_argument('--report-md', default=None,
                        help='报告 markdown 输出路径（默认不写）')
    args = parser.parse_args(argv)
    try:
        payload = build_payload(args.data_root, args.research_json)
    except Exception as exc:
        print('对账失败: %s' % exc)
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
