# -*- coding: utf-8 -*-
"""P-057: 流动性 regime / 极端月 exQ1 容量压力测试（T057-1~11）

规格: spec/p057-regime-capacity-stress/DESIGN.md v1.0 §5
验收: 本文件全绿；真实运行产出严格 JSON 与独立报告；全量回归 0 新增失败
"""

import importlib.util
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'scripts' / 'p057_regime_capacity.py'
REPORT = ROOT / 'docs' / 'analysis' / 'PORTFOLIO_CAPACITY_REGIME_STRESS.md'
P056_REPORT = (
    ROOT / 'docs' / 'analysis' / 'PORTFOLIO_CAPACITY_MULTIDAY_RECOMPUTE.md')
OLD_REPORT = (
    ROOT / 'docs' / 'analysis' / 'PORTFOLIO_CAPACITY_IMPACT_STRESS.md')
PROJECT_STATUS = ROOT / 'docs' / 'PROJECT_STATUS.md'
PROGRESS = ROOT / 'docs' / 'PROGRESS.md'

_MOD = None


def _mod():
    global _MOD
    if _MOD is None:
        for path in (str(ROOT.parent), str(ROOT), str(ROOT / 'scripts')):
            if path not in sys.path:
                sys.path.insert(0, path)
        spec = importlib.util.spec_from_file_location(
            'p057_regime_mod', SCRIPT)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        _MOD = module
    return _MOD


def test_assign_regimes():
    """T057-1: 五分位分配（确定性/单调/非法输入）"""
    mod = _mod()
    idx = pd.Index(['m%d' % (i + 1) for i in range(10)])
    vals = pd.Series(
        [10, 3, 7, 1, 9, 2, 8, 4, 6, 5], index=idx, dtype=float)
    out = mod.assign_regimes(vals)
    assert list(out.index) == list(idx)
    counts = out.astype(str).value_counts().to_dict()
    assert counts == {'Q1': 2, 'Q2': 2, 'Q3': 2, 'Q4': 2, 'Q5': 2}
    assert str(out.loc[idx[3]]) == 'Q1'  # 1
    assert str(out.loc[idx[5]]) == 'Q1'  # 2
    assert str(out.loc[idx[4]]) == 'Q5'  # 9
    assert str(out.loc[idx[0]]) == 'Q5'  # 10
    with pytest.raises(ValueError):
        mod.assign_regimes(pd.Series([], dtype=float))
    with pytest.raises(ValueError):
        mod.assign_regimes(pd.Series([1.0, np.nan, 3.0, 4.0, 5.0]))
    with pytest.raises(ValueError):
        mod.assign_regimes(pd.Series([1.0, 2.0, 3.0, 4.0]))
    with pytest.raises(ValueError):
        mod.assign_regimes(pd.Series([1.0, 2.0, 3.0, 4.0, 5.0]),
                           labels=['Q1'])


def test_regime_capacity_table():
    """T057-2: 分位/容量/分层切片公式"""
    mod = _mod()
    rows = pd.Index(['m1', 'm2', 'm3'])
    part = pd.DataFrame(
        [[0.01, 0.02], [0.03, 0.04], [0.05, 0.06]],
        index=rows, columns=['A', 'B'])
    traded = pd.DataFrame(
        [[0.2, 0.3], [0.4, 0.0], [0.5, 0.5]],
        index=rows, columns=['A', 'B'])
    amt_rank = pd.DataFrame(
        [[0.1, 0.9], [0.2, 0.8], [0.9, 0.5]],
        index=rows, columns=['A', 'B'])
    table = mod.regime_capacity_table(
        part, traded, ['m1', 'm2'], aum_ref=1e10, amt_rank=amt_rank)
    vals = np.array([0.01, 0.02, 0.03], dtype=float)
    assert table['n_months'] == 2
    assert table['n_cells'] == 3
    assert table['p50'] == pytest.approx(float(np.percentile(vals, 50)))
    assert table['p95'] == pytest.approx(
        float(np.percentile(vals, 95)))
    assert table['p99'] == pytest.approx(
        float(np.percentile(vals, 99)))
    p95 = float(np.percentile(vals, 95))
    p99 = float(np.percentile(vals, 99))
    for cap in (0.05, 0.10, 0.20):
        key = '%.2f' % cap
        assert table['capacity'][key]['p95'] == pytest.approx(
            cap * 1e10 / p95, rel=1e-12)
        assert table['capacity'][key]['p99'] == pytest.approx(
            cap * 1e10 / p99, rel=1e-12)
    tiers = table['tiers']
    assert set(tiers) == {'low', 'high'}
    assert tiers['low']['p50'] == pytest.approx(0.02)
    assert tiers['low']['cap10_aum'] == pytest.approx(
        0.10 * 1e10 / float(np.percentile([0.01, 0.03], 95)),
        rel=1e-12)


def test_kappa_scenarios():
    """T057-3: κ 三情景公式、键集与单调性"""
    mod = _mod()
    out = mod.kappa_scenarios(
        0.08, aum_ref=1e10, cap_levels=(0.05, 0.10, 0.20),
        kappas=(1.0, 1.5, 2.0))
    assert set(out) == {'0.05', '0.10', '0.20'}
    for cap_key, scen in out.items():
        cap = float(cap_key)
        assert set(scen) == {'1.0', '1.5', '2.0'}
        for kappa in (1.0, 1.5, 2.0):
            want = cap * 1e10 / (0.08 * kappa)
            assert scen['%.1f' % kappa] == pytest.approx(
                want, rel=1e-12)
        assert scen['1.0'] > scen['1.5'] > scen['2.0']
        assert scen['1.0'] == pytest.approx(
            mod.vci.capacity_from_p95(0.08, 1e10, cap), rel=1e-12)


def test_window_capacity_profile():
    """T057-4: 窗长容量/AveW/spread/降级"""
    mod = _mod()
    idx5 = pd.Index(['m%d' % (i + 1) for i in range(5)])
    part = pd.DataFrame(
        np.full((5, 1), 0.05), index=idx5, columns=['A'])
    out = mod.window_capacity_profile(
        part, windows=(2, 4), aum_ref=1e10, cap=0.10)
    assert out['windows']['2']['n_points'] == 4
    assert out['windows']['4']['n_points'] == 2
    for width in ('2', '4'):
        blk = out['windows'][width]
        assert blk['median_p95'] == pytest.approx(0.05)
        assert blk['capacity'] == pytest.approx(2e10)
    avew = out['avew']
    assert avew['avew'] == pytest.approx(2e10)
    assert avew['spread'] == pytest.approx(0.0)
    assert avew['degraded'] is False
    assert avew['primary'] == pytest.approx(2e10)

    idx3 = pd.Index(['m1', 'm2', 'm3'])
    part2 = pd.DataFrame(
        [[0.01], [0.05], [0.5]], index=idx3, columns=['A'])
    out2 = mod.window_capacity_profile(
        part2, windows=(1, 3), aum_ref=1e10, cap=0.10)
    assert out2['windows']['1']['median_p95'] == pytest.approx(0.05)
    p95_3 = float(np.percentile([0.01, 0.05, 0.5], 95))
    assert out2['windows']['3']['median_p95'] == pytest.approx(p95_3)
    caps = [out2['windows'][w]['capacity'] for w in ('1', '3')]
    assert out2['avew']['degraded'] is True
    assert out2['avew']['primary'] == pytest.approx(min(caps))
    arr = np.array(caps, dtype=float)
    median = float(np.median(arr))
    assert out2['avew']['spread'] == pytest.approx(
        (arr.max() - arr.min()) / abs(median))
    assert out2['avew']['evidence_warnings']
    assert '降级' in out2['avew']['evidence_warnings'][0]


def test_extreme_month_block_and_stress():
    """T057-5: 极端月块（单月分位/容量/执行天数）与单月压力"""
    mod = _mod()
    idx = pd.Index(pd.to_datetime(['2024-02-29', '2024-03-31']))
    part = pd.DataFrame(
        [[0.02, 0.04], [0.03, 0.05]], index=idx, columns=['A', 'B'])
    traded = pd.DataFrame(
        [[0.2, 0.4], [0.1, 0.5]], index=idx, columns=['A', 'B'])
    adv = pd.DataFrame(
        [[10.0, 10.0], [10.0, 10.0]], index=idx, columns=['A', 'B'])
    blk = mod.extreme_month_block(
        part, traded, adv, idx[0], aum_ref=1e10, p_cap=0.10, d_max=5)
    vals = np.array([0.02, 0.04], dtype=float)
    assert blk['n_months'] == 1
    assert blk['n_cells'] == 2
    assert blk['p95'] == pytest.approx(float(np.percentile(vals, 95)))
    prof = blk['execution_days']
    assert prof['n_trade_cells'] == 2
    assert prof['n_finite'] == 0
    assert prof['n_infeasible'] == 2
    assert prof['infeasible_rate'] == pytest.approx(1.0)

    ex = pd.Series([0.01, 0.02], index=idx)
    turn = pd.Series([0.2, 0.1], index=idx)
    imp = pd.Series([0.002, 0.003], index=idx)
    st = mod.month_stress(ex, turn, imp, idx[0], fee_bps=10)
    assert st['month'] == '2024-02-29'
    assert st['excess_gross_monthly'] == pytest.approx(0.01)
    assert st['fee_monthly'] == pytest.approx(2 * 0.2 * 10 / 1e4)
    assert st['impact_monthly'] == pytest.approx(0.002)
    assert st['net_monthly'] == pytest.approx(0.01 - 0.0004 - 0.002)
    missing = mod.month_stress(
        ex, turn, imp, pd.Timestamp('2024-01-31'), fee_bps=10)
    assert missing['month'] == '2024-01-31'
    assert missing['excess_gross_monthly'] is None
    assert missing['fee_monthly'] is None
    assert missing['impact_monthly'] is None
    assert missing['net_monthly'] is None


def test_regime_capacity_scaling_h():
    """T057-6: regime 子集容量 h 倍缩放恒等式"""
    mod = _mod()
    index = pd.Index(['m1', 'm2'])
    traded = pd.DataFrame(
        [[0.4, 0.2], [0.1, 0.3]], index=index, columns=['A', 'B'])
    adv = pd.DataFrame(
        [[100.0, 100.0], [100.0, 100.0]], index=index,
        columns=['A', 'B'])
    sig = pd.DataFrame(
        [[0.02, 0.03], [0.01, 0.02]], index=index, columns=['A', 'B'])
    out = mod.capacity_by_horizon(
        traded, adv, sig, index, horizons=(1, 2, 3), aum_ref=1e10)
    for h in (2, 3):
        for cap in ('0.05', '0.10', '0.20'):
            for quant in ('p95', 'p99'):
                got = out['h%d' % h]['capacity'][cap][quant]
                want = h * out['h1']['capacity'][cap][quant]
                assert got == pytest.approx(want, rel=1e-12)


def test_cli_help_and_import_contract():
    """T057-7: CLI --help 退出码 0 与核心函数导出"""
    mod = _mod()
    for name in ('assign_regimes', 'regime_capacity_table',
                 'kappa_scenarios', 'window_capacity_profile',
                 'month_stress', 'extreme_month_block',
                 'capacity_by_horizon', 'build_payload',
                 'render_markdown'):
        assert callable(getattr(mod, name))
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), '--help'],
        cwd=str(ROOT), capture_output=True, text=True, timeout=90)
    assert proc.returncode == 0, proc.stderr
    assert '--output-json' in proc.stdout
    assert '--report-md' in proc.stdout
    assert '--calibration-json' in proc.stdout
    assert '--horizons' in proc.stdout


def test_report_md_contract():
    """T057-8: 新报告章节/关键读数/无时间戳/无 NaN"""
    assert REPORT.is_file(), '缺少独立报告: %s' % REPORT
    text = REPORT.read_text(encoding='utf-8')
    for heading in (
            '# 流动性 regime / 极端月 exQ1 容量压力测试（P-057）',
            '## §1 核心结论',
            '## §2 数据与口径',
            '## §3 基线对账与 regime 五分位容量',
            '## §4 极端月压力（2024-02 与 2024-08）',
            '## §5 κ co-impact 情景与 AveW 多窗',
            '## §6 h=2/3 容量缩放对照',
            '## §7 结论与建议',
            '## §8 限制与观察',
            '## §9 复现',
    ):
        assert heading in text, '报告缺少章节: %s' % heading
    for token in ('114 亿', '202 亿', '52 亿', '116 亿', '32 亿',
                  '341 亿', '76 亿', '57 亿', '182 亿', 'AveW', 'κ',
                  '3.18.3', '2023-03-30', '2024-02', '2024-08',
                  'PORTFOLIO_CAPACITY_MULTIDAY_RECOMPUTE.md',
                  'PORTFOLIO_CAPACITY_IMPACT_STRESS.md'):
        assert token in text, '报告缺少关键内容: %s' % token
    assert 'NaN' not in text
    assert 'generated_at' not in text


def test_pointers_and_roadmap():
    """T057-9: P-056/旧报告文首指针 + roadmap #5 + PROGRESS"""
    for path in (P056_REPORT, OLD_REPORT):
        head = '\n'.join(
            path.read_text(encoding='utf-8').splitlines()[:12])
        assert 'PORTFOLIO_CAPACITY_REGIME_STRESS.md' in head
        assert 'P-057' in head
    old_head = '\n'.join(
        OLD_REPORT.read_text(encoding='utf-8').splitlines()[:12])
    assert 'PORTFOLIO_CAPACITY_MULTIDAY_RECOMPUTE.md' in old_head
    assert 'P-056' in old_head
    status_text = PROJECT_STATUS.read_text(encoding='utf-8')
    roadmap_lines = [line for line in status_text.splitlines()
                     if '流动性 regime 容量压力测试' in line
                     and line.startswith('| 5 |')]
    assert roadmap_lines, 'PROJECT_STATUS 缺少 roadmap #5 行'
    assert any('P-057' in line and '✅' in line
               and 'PORTFOLIO_CAPACITY_REGIME_STRESS'
               in line for line in roadmap_lines)
    progress_text = PROGRESS.read_text(encoding='utf-8')
    p057_lines = [line for line in progress_text.splitlines()
                  if line.startswith('| P-057 ')]
    assert p057_lines and 'done' in p057_lines[0]
    assert 'PORTFOLIO_CAPACITY_REGIME_STRESS.md' in p057_lines[0]


def test_no_version_bump_guard():
    """T057-10: 不升版本 3.18.3、缓存键与 P-046/κ/窗口默认不变"""
    pyproject = (ROOT / 'pyproject.toml').read_text(encoding='utf-8')
    assert 'version = "3.18.3"' in pyproject
    assert 'version = "3.18.4"' not in pyproject
    init_text = (ROOT / '__init__.py').read_text(encoding='utf-8')
    assert '__version__ = "3.18.3"' in init_text
    cache_text = (ROOT / 'backtest' / 'cache_manager.py').read_text(
        encoding='utf-8')
    assert 'CODE_VERSION = "v2.4.0-cache"' in cache_text
    exec_config = (ROOT / 'backtest' / 'execution' / 'config.py').read_text(
        encoding='utf-8')
    assert "cost_quantile: str = \"p95\"" in exec_config
    assert 'execution_days: int = 1' in exec_config
    assert 'p_cap: float = 0.10' in exec_config
    assert 'd_max: int = 5' in exec_config
    assert 'kappa: float = 1.5' in exec_config
    assert 'windows: Tuple[int, ...] = (24, 36, 48, 60)' in exec_config


def test_source_contract():
    """T057-11: 复用 vci/p056/runner、默认输出独立、不写锚点"""
    text = SCRIPT.read_text(encoding='utf-8')
    assert 'import verify_capacity_impact as vci' in text
    assert 'import p056_multiday_capacity as p056' in text
    assert 'from backtest.execution.shell.runner import' in text
    assert 'apply_kappa' in text
    assert 'average_capacity' in text
    assert 'regime_capacity' in text
    assert 'capacity_from_p95' in text
    assert 'tier_capacity' in text
    assert 'p056.write_strict_json' in text
    assert "DEFAULT_OUTPUT = REPO_ROOT / 'out' / 'p057_regime_capacity.json'" in text
    assert "ANCHOR_PATH = REPO_ROOT / 'out' / 'capacity_impact.json'" in text
    assert 'ANCHOR_PATH.write' not in text
    assert 'write_strict_json(ANCHOR_PATH' not in text
    assert 'render_markdown' in text
    assert '--report-md' in text
    assert '--output-json' in text
    assert '2024-02' in text and '2024-08' in text
