# -*- coding: utf-8 -*-
"""P-056: 多日执行模型 exQ1 容量真实口径复算（T056-1~11）

规格: spec/p056-multiday-capacity-recompute/DESIGN.md v1.0 §5
验收: 本文件全绿；真实运行产出严格 JSON 与独立报告；全量回归 0 新增失败
"""

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'scripts' / 'p056_multiday_capacity.py'
REPORT = ROOT / 'docs' / 'analysis' / 'PORTFOLIO_CAPACITY_MULTIDAY_RECOMPUTE.md'
OLD_REPORT = ROOT / 'docs' / 'analysis' / 'PORTFOLIO_CAPACITY_IMPACT_STRESS.md'
PROJECT_STATUS = ROOT / 'docs' / 'PROJECT_STATUS.md'

_MOD = None


def _mod():
    global _MOD
    if _MOD is None:
        for path in (str(ROOT.parent), str(ROOT), str(ROOT / 'scripts')):
            if path not in sys.path:
                sys.path.insert(0, path)
        spec = importlib.util.spec_from_file_location(
            'p056_multiday_mod', SCRIPT)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        _MOD = module
    return _MOD


def test_execution_days_profile():
    """T056-1: execution_days_profile 计数/占比/均值与缺失 ADV 处理"""
    mod = _mod()
    traded = pd.DataFrame([[0.1, 0.2, 0.5, 1.0]], dtype=float)
    adv = pd.DataFrame([[10.0, 10.0, 10.0, 10.0]], dtype=float)
    prof = mod.execution_days_profile(
        traded, adv, aum=10.0, p_cap=0.10, d_max=5)
    assert prof['n_total_cells'] == 4
    assert prof['n_trade_cells'] == 4
    assert prof['n_missing_adv'] == 0
    assert prof['n_finite'] == 3
    assert prof['n_infeasible'] == 1
    assert prof['infeasible_rate'] == pytest.approx(0.25)
    assert prof['share_gt1'] == pytest.approx(2.0 / 3.0)
    assert prof['share_gt2'] == pytest.approx(1.0 / 3.0)
    assert prof['share_gt3'] == pytest.approx(1.0 / 3.0)
    assert prof['share_gt4'] == pytest.approx(1.0 / 3.0)
    assert prof['mean_days'] == pytest.approx(8.0 / 3.0)
    assert prof['median_days'] == pytest.approx(2.0)
    assert prof['max_days'] == pytest.approx(5.0)

    traded2 = pd.DataFrame([[0.0, np.nan, 0.2, 0.3]], dtype=float)
    adv2 = pd.DataFrame([[10.0, 10.0, np.nan, 10.0]], dtype=float)
    prof2 = mod.execution_days_profile(
        traded2, adv2, aum=10.0, p_cap=0.10, d_max=5)
    assert prof2['n_trade_cells'] == 1
    assert prof2['n_missing_adv'] == 1
    assert prof2['n_finite'] + prof2['n_infeasible'] == 1


def test_delay_drag_from_curve():
    """T056-2: 延迟拖累 (h-j)/h 权重公式与 NaN 传播"""
    mod = _mod()
    A = np.array([[0.01, 0.03, 0.06],
                  [np.nan, 0.02, 0.05]], dtype=float)
    np.testing.assert_allclose(mod.delay_drag_from_curve(A, 1), [0.0, 0.0])
    h2 = mod.delay_drag_from_curve(A, 2)
    assert h2[0] == pytest.approx(0.5 * 0.01)
    assert np.isnan(h2[1])
    h3 = mod.delay_drag_from_curve(A, 3)
    assert h3[0] == pytest.approx((2.0 / 3.0) * 0.01
                                  + (1.0 / 3.0) * (0.03 - 0.01))
    assert np.isnan(h3[1])

    marginals = np.array([[0.01, 0.02], [np.nan, 0.01]], dtype=float)
    got = mod.delay_drag_from_marginals(marginals, 3)
    assert got[0] == pytest.approx((2.0 / 3.0) * 0.01
                                   + (1.0 / 3.0) * 0.02)
    assert np.isnan(got[1])
    assert mod.delay_drag_from_marginals(marginals, 1).tolist() == [0.0, 0.0]
    with pytest.raises(ValueError):
        mod.delay_drag_from_marginals(marginals, 4)


def test_delay_stats():
    """T056-3: 延迟拖累统计年化/NW t/空序列"""
    mod = _mod()
    vals = np.array([0.001, -0.002, 0.003, 0.0005, -0.001], dtype=float)
    stats = mod.delay_stats(vals)
    assert stats['n'] == 5
    assert stats['mean_monthly'] == pytest.approx(float(vals.mean()))
    assert stats['annualized'] == pytest.approx(float(vals.mean()) * 12.0)
    assert stats['nw_t'] is not None
    assert np.isfinite(stats['nw_t'])
    expected_t = float(mod.vci.nw_t(vals * 12.0))
    assert stats['nw_t'] == pytest.approx(expected_t)

    empty = mod.delay_stats([np.nan, np.inf])
    assert empty == {'n': 0, 'mean_monthly': None,
                     'annualized': None, 'nw_t': None}
    zeros = mod.delay_stats(np.zeros(4))
    assert zeros['annualized'] == 0.0


def test_multiday_impact_scaling():
    """T056-4: 多日均匀拆分总冲击 = 单日/√h（无截断）与 c 线性缩放"""
    mod = _mod()
    index = pd.Index(['m1', 'm2'])
    traded = pd.DataFrame([[0.2, 0.4], [0.1, 0.3]],
                          index=index, columns=['A', 'B'])
    adv = pd.DataFrame([[100.0, 100.0], [100.0, 100.0]],
                       index=index, columns=['A', 'B'])
    sig = pd.DataFrame([[0.02, 0.03], [0.01, 0.02]],
                       index=index, columns=['A', 'B'])
    aum = 100.0
    c = 0.5
    imp1 = mod.multiday_impact(traded, adv, sig, aum, 1, c)
    imp2 = mod.multiday_impact(traded, adv, sig, aum, 2, c)
    imp3 = mod.multiday_impact(traded, adv, sig, aum, 3, c)
    np.testing.assert_allclose(imp2.values,
                               imp1.values / np.sqrt(2.0), rtol=1e-12)
    np.testing.assert_allclose(imp3.values,
                               imp1.values / np.sqrt(3.0), rtol=1e-12)
    imp_c1 = mod.multiday_impact(traded, adv, sig, aum, 1, 1.0)
    np.testing.assert_allclose(imp_c1.values, imp1.values * 2.0,
                               rtol=1e-12)
    _, direct = mod.vci.impact_panel(traded, adv, sig, aum)
    np.testing.assert_allclose(imp1.values, direct['sqrt_c0.5'].values,
                               rtol=1e-12)

    # 截断情形（p/h > 1）：逐票按 min(p/h, 1) 计算
    traded_c = pd.DataFrame([[1.0, 1.0]], columns=['A', 'B'])
    adv_c = pd.DataFrame([[1.0, 1.0]], columns=['A', 'B'])
    sig_c = pd.DataFrame([[0.02, 0.03]], columns=['A', 'B'])
    got = mod.multiday_impact(traded_c, adv_c, sig_c,
                              aum=1e6, h=2, c=0.5)
    expected = (traded_c * 0.5 * sig_c
                * np.sqrt(np.minimum(traded_c * 1e6 / 2.0 / adv_c, 1.0))
                ).sum(axis=1)
    np.testing.assert_allclose(got.values, expected.values, rtol=1e-12)


def test_capacity_scaling_h():
    """T056-5: h 日拆分容量/分层 cap10 按 h 倍缩放（直接计算）"""
    mod = _mod()
    index = pd.Index(['m1', 'm2'])
    traded = pd.DataFrame([[0.4, 0.2], [0.1, 0.3]],
                          index=index, columns=['A', 'B'])
    adv = pd.DataFrame([[100.0, 100.0], [100.0, 100.0]],
                       index=index, columns=['A', 'B'])
    sig = pd.DataFrame([[0.02, 0.03], [0.01, 0.02]],
                       index=index, columns=['A', 'B'])
    amt_rank = pd.DataFrame([[0.2, 0.9], [0.4, 0.8]],
                            index=index, columns=['A', 'B'])
    aum_ref = 1e10
    tables = {}
    for h in (1, 2, 3):
        part_h, _ = mod.vci.impact_panel(traded, adv, sig,
                                         aum_ref / float(h))
        tables[h] = mod.capacity_table(part_h, traded, amt_rank, aum_ref)
    for h in (2, 3):
        for cap in ('0.05', '0.10', '0.20'):
            for quant in ('p95', 'p99'):
                got = tables[h]['capacity'][cap][quant]
                want = h * tables[1]['capacity'][cap][quant]
                assert got == pytest.approx(want, rel=1e-12)
        for tier in ('low', 'mid', 'high'):
            got = tables[h]['tiers'][tier]['cap10_aum']
            want = h * tables[1]['tiers'][tier]['cap10_aum']
            assert got == pytest.approx(want, rel=1e-12)


def test_cli_help_and_import_contract():
    """T056-6: 脚本 CLI --help 退出码 0 与核心函数导出"""
    mod = _mod()
    for name in ('execution_days_profile', 'delay_drag_from_curve',
                 'multiday_impact', 'capacity_table', 'build_payload',
                 'render_markdown', 'write_strict_json'):
        assert callable(getattr(mod, name))
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), '--help'],
        cwd=str(ROOT), capture_output=True, text=True, timeout=90)
    assert proc.returncode == 0, proc.stderr
    assert '--output-json' in proc.stdout
    assert '--report-md' in proc.stdout
    assert '--calibration-json' in proc.stdout


def test_report_md_contract():
    """T056-7: 新报告存在、章节/关键读数/无运行时间戳"""
    assert REPORT.is_file(), '缺少独立报告: %s' % REPORT
    text = REPORT.read_text(encoding='utf-8')
    for heading in (
            '# 多日执行模型 exQ1 容量真实口径复算（P-056）',
            '## §1 核心结论',
            '## §2 数据与口径',
            '## §3 基线对账与执行天数尾部诊断',
            '## §4 延迟成本（1-2 日 alpha 衰减）',
            '## §5 多日执行复算结果',
            '## §6 结论与建议',
            '## §7 限制与观察',
            '## §8 复现',
    ):
        assert heading in text, '报告缺少章节: %s' % heading
    for token in ('184 亿', '368 亿', '552 亿', 'execution_days',
                  'old-vs-new', '3.18.3', '2023-03-30'):
        assert token in text, '报告缺少关键内容: %s' % token
    assert 'NaN' not in text
    assert 'generated_at' not in text
    assert 'PORTFOLIO_CAPACITY_IMPACT_STRESS.md' in text


def test_old_report_pointer_and_roadmap():
    """T056-8: 旧报告文首指针 + roadmap #4 收口 + PROGRESS 登记"""
    old_lines = OLD_REPORT.read_text(encoding='utf-8').splitlines()
    head = '\n'.join(old_lines[:12])
    assert 'PORTFOLIO_CAPACITY_MULTIDAY_RECOMPUTE.md' in head
    assert 'P-056' in head
    status_text = PROJECT_STATUS.read_text(encoding='utf-8')
    roadmap_lines = [line for line in status_text.splitlines()
                     if '多日执行模型' in line]
    assert roadmap_lines, 'PROJECT_STATUS 缺少 roadmap #4 行'
    assert any('P-056' in line and '✅' in line
               and 'PORTFOLIO_CAPACITY_MULTIDAY_RECOMPUTE'
               in line for line in roadmap_lines)
    progress_text = (ROOT / 'docs' / 'PROGRESS.md').read_text(
        encoding='utf-8')
    p056_lines = [line for line in progress_text.splitlines()
                  if line.startswith('| P-056 ')]
    assert p056_lines and 'done' in p056_lines[0]
    assert 'PORTFOLIO_CAPACITY_MULTIDAY_RECOMPUTE.md' in p056_lines[0]


def test_no_version_bump_guard():
    """T056-9: 不升版本（3.18.3）、缓存键与 P-046 默认口径不变"""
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


def test_source_contract():
    """T056-10: 脚本复用既有函数、默认输出独立、不写现行锚点"""
    text = SCRIPT.read_text(encoding='utf-8')
    assert 'import verify_capacity_impact as vci' in text
    assert 'from backtest.execution.core.decay import execution_days' in text
    assert "DEFAULT_OUTPUT = REPO_ROOT / 'out' / 'p056_multiday_capacity.json'" in text
    assert "ANCHOR_PATH = REPO_ROOT / 'out' / 'capacity_impact.json'" in text
    assert 'ANCHOR_PATH.write' not in text
    assert 'write_strict_json(ANCHOR_PATH' not in text
    assert 'allow_nan=False' in text
    assert 'formation_decay_curve' in text
    assert 'tier_capacity' in text
    assert 'capacity_from_p95' in text
    assert 'render_markdown' in text
    assert '--report-md' in text


def test_strict_json_sanitizer(tmp_path):
    """T056-11: NaN/Inf → null，严格 JSON 可解析"""
    mod = _mod()
    payload = {
        'a': float('nan'),
        'b': np.inf,
        'c': -np.inf,
        'd': np.float32(1.5),
        'e': np.int64(2),
        'f': [np.nan, 0.25],
        'g': {'nested': np.float64('nan')},
    }
    target = tmp_path / 'strict.json'
    written = mod.write_strict_json(target, payload)
    assert Path(written) == target
    text = target.read_text(encoding='utf-8')
    assert 'NaN' not in text
    assert 'Infinity' not in text
    assert 'null' in text
    parsed = json.loads(text)
    assert parsed['a'] is None
    assert parsed['b'] is None
    assert parsed['c'] is None
    assert parsed['d'] == pytest.approx(1.5)
    assert parsed['e'] == 2
    assert parsed['f'] == [None, 0.25]
    assert parsed['g']['nested'] is None
