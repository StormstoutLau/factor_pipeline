# -*- coding: utf-8 -*-
"""P-058: exQ1 覆盖层工程化（T058-1~12）

规格: spec/p058-exq1-overlay-engineering/DESIGN.md v1.0 §3.3
验收: 本文件全绿；真实对账脚本产出严格 JSON 与报告；全量回归 0 新增失败
"""

import ast
import importlib.util
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'scripts' / 'p058_exq1_overlay.py'
OVERLAY = ROOT / 'backtest' / 'overlay.py'
REPORT = ROOT / 'docs' / 'analysis' / 'EXQ1_OVERLAY_ENGINEERING.md'
PROJECT_STATUS = ROOT / 'docs' / 'PROJECT_STATUS.md'
PROGRESS = ROOT / 'docs' / 'PROGRESS.md'

for _path in (str(ROOT.parent), str(ROOT), str(ROOT / 'scripts')):
    if _path not in sys.path:
        sys.path.insert(0, _path)

_OVERLAY = None
_SCRIPT_MOD = None


def _overlay():
    global _OVERLAY
    if _OVERLAY is None:
        import backtest.overlay as mod
        _OVERLAY = mod
    return _OVERLAY


def _script_mod():
    global _SCRIPT_MOD
    if _SCRIPT_MOD is None:
        spec = importlib.util.spec_from_file_location(
            'p058_overlay_script_mod', SCRIPT)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        _SCRIPT_MOD = module
    return _SCRIPT_MOD


def _panel(n_rows=1, n_cols=10, index=None):
    idx = index or pd.Index(['m%d' % (i + 1) for i in range(n_rows)])
    cols = [chr(ord('a') + i) for i in range(n_cols)]
    return idx, cols


def test_default_matches_research_formula():
    """T058-1: 默认口径与 weights_exclude_bottom 合成逐位一致"""
    ov = _overlay()
    idx, cols = _panel(2)
    factor = pd.DataFrame([range(1, 11), range(1, 11)],
                          index=idx, columns=cols, dtype=float)
    ret = pd.DataFrame(1.0, index=idx, columns=cols)
    universe = pd.DataFrame(
        [[True] * 10, [False] * 10], index=idx, columns=cols)
    w = ov.build_exq1_overlay_weights(factor, ret, universe,
                                      exclude_frac=0.2)
    assert list(w.index) == list(idx)
    assert list(w.columns) == list(cols)
    # m1: 最低 2 只 (数值 1,2) 被剔除, 其余 8 只等权 1/8; m2: 全 0
    assert w.iloc[0, 0] == 0.0 and w.iloc[0, 1] == 0.0
    np.testing.assert_allclose(w.iloc[0, 2:].to_numpy(), 0.125)
    assert w.iloc[1].sum() == 0.0
    rs = w.sum(axis=1)
    assert bool(((np.isclose(rs, 0.0) | np.isclose(rs, 1.0)).all()))
    assert float(w.values.min()) >= 0.0

    from verify_long_side_research import weights_exclude_bottom
    w_ref = weights_exclude_bottom(factor, ret, universe, frac=0.2)
    np.testing.assert_allclose(w.to_numpy(), w_ref.to_numpy(),
                               rtol=0.0, atol=0.0)

    # NaN 过滤: 单只有效股票 → 权重 1.0; 无效标的不参与秩
    f2 = pd.DataFrame([[np.nan, 2.0, 3.0]], columns=['a', 'b', 'c'])
    r2 = pd.DataFrame([[0.01, np.nan, 0.01]], columns=['a', 'b', 'c'])
    u2 = pd.DataFrame([[True, True, True]], columns=['a', 'b', 'c'])
    w2 = ov.build_exq1_overlay_weights(f2, r2, u2, exclude_frac=0.2)
    np.testing.assert_allclose(w2.to_numpy(), [[0.0, 0.0, 1.0]])


def test_tradable_mask_excludes_holdings():
    """T058-2: tradable=False 不持仓且不进入因子秩域"""
    ov = _overlay()
    idx, cols = _panel(1)
    factor = pd.DataFrame([range(1, 11)], index=idx, columns=cols,
                          dtype=float)
    ret = pd.DataFrame(1.0, index=idx, columns=cols)
    universe = pd.DataFrame([[True] * 10], index=idx, columns=cols)
    tradable = pd.DataFrame(
        [[True, True, True, True, False, True, True, True, True, False]],
        index=idx, columns=cols)
    w = ov.build_exq1_overlay_weights(
        factor, ret, universe, exclude_frac=0.2, tradable=tradable)
    held = w.iloc[0] > 0
    assert not bool(held['e']) and not bool(held['j'])
    # 有效 8 只 (剔除 e,j) 的最低 20% = a (rank 1/8=0.125) 被剔除
    expected = {'b', 'c', 'd', 'f', 'g', 'h', 'i'}
    assert set(held.index[held]) == expected
    np.testing.assert_allclose(w.iloc[0][list(expected)], 1.0 / 7.0)
    eff = ov.exq1_overlay_universe(universe, tradable=tradable)
    assert not bool(eff.iloc[0]['e']) and not bool(eff.iloc[0]['j'])
    assert int(eff.iloc[0].sum()) == 8


def test_min_mv_rank_floor():
    """T058-3: 分位下限秩在输入 universe 内计算, 默认 None 关闭"""
    ov = _overlay()
    idx, cols = _panel(1)
    factor = pd.DataFrame([range(1, 11)], index=idx, columns=cols,
                          dtype=float)
    ret = pd.DataFrame(1.0, index=idx, columns=cols)
    universe = pd.DataFrame([[True] * 10], index=idx, columns=cols)
    mv = pd.DataFrame([range(1, 11)], index=idx, columns=cols, dtype=float)
    eff = ov.exq1_overlay_universe(
        universe, min_mv_rank=0.3, market_value=mv)
    assert set(eff.columns[eff.iloc[0]]) == {'d', 'e', 'f', 'g', 'h', 'i', 'j'}
    w = ov.build_exq1_overlay_weights(
        factor, ret, universe, exclude_frac=0.2,
        min_mv_rank=0.3, market_value=mv)
    held = w.iloc[0] > 0
    assert set(held.index[held]) == {'e', 'f', 'g', 'h', 'i', 'j'}
    np.testing.assert_allclose(w.iloc[0][held], 1.0 / 6.0)
    assert not bool(held['a']) and not bool(held['b'])
    assert not bool(held['c']) and not bool(held['d'])

    # None 关闭与无下限逐位相同
    w_none = ov.build_exq1_overlay_weights(
        factor, ret, universe, exclude_frac=0.2,
        min_mv_rank=None, market_value=mv)
    w_plain = ov.build_exq1_overlay_weights(
        factor, ret, universe, exclude_frac=0.2)
    np.testing.assert_allclose(w_none.to_numpy(), w_plain.to_numpy(),
                               rtol=0.0, atol=0.0)

    # 秩在原始 universe (含 tradable=False 的 j) 内计算:
    # threshold 0.2 时 j 参与排名, b 的 mv_rank=0.2 不保留
    tradable = pd.DataFrame(
        [[True] * 9 + [False]], index=idx, columns=cols)
    eff2 = ov.exq1_overlay_universe(
        universe, tradable=tradable, min_mv_rank=0.2, market_value=mv)
    assert not bool(eff2.iloc[0]['b'])
    assert set(eff2.columns[eff2.iloc[0]]) == {'c', 'd', 'e', 'f', 'g', 'h', 'i'}


def test_min_amt_rank_and_combined_floors():
    """T058-4: 流动性下限与双下限独立交集（非顺序重排）"""
    ov = _overlay()
    idx, cols = _panel(1)
    factor = pd.DataFrame([range(1, 11)], index=idx, columns=cols,
                          dtype=float)
    ret = pd.DataFrame(1.0, index=idx, columns=cols)
    universe = pd.DataFrame([[True] * 10], index=idx, columns=cols)
    mv = pd.DataFrame([range(1, 11)], index=idx, columns=cols, dtype=float)
    amt = pd.DataFrame([list(range(10, 0, -1))], index=idx,
                       columns=cols, dtype=float)
    eff_amt = ov.exq1_overlay_universe(
        universe, min_amt_rank=0.3, amount=amt)
    assert set(eff_amt.columns[eff_amt.iloc[0]]) == {
        'a', 'b', 'c', 'd', 'e', 'f', 'g'}
    w_amt = ov.build_exq1_overlay_weights(
        factor, ret, universe, exclude_frac=0.2,
        min_amt_rank=0.3, amount=amt)
    held = w_amt.iloc[0] > 0
    assert set(held.index[held]) == {'b', 'c', 'd', 'e', 'f', 'g'}
    np.testing.assert_allclose(w_amt.iloc[0][held], 1.0 / 6.0)

    eff_both = ov.exq1_overlay_universe(
        universe, min_mv_rank=0.3, min_amt_rank=0.3,
        market_value=mv, amount=amt)
    # mv>0.3 -> d..j; amt>0.3 -> a..g; 独立交集 -> d,e,f,g
    assert set(eff_both.columns[eff_both.iloc[0]]) == {
        'd', 'e', 'f', 'g'}
    w_both = ov.build_exq1_overlay_weights(
        factor, ret, universe, exclude_frac=0.2,
        min_mv_rank=0.3, min_amt_rank=0.3,
        market_value=mv, amount=amt)
    held2 = w_both.iloc[0] > 0
    assert set(held2.index[held2]) == {'d', 'e', 'f', 'g'}
    np.testing.assert_allclose(w_both.iloc[0][held2], 0.25)


def test_parameter_validation():
    """T058-5: 参数校验（越界/缺面板/对齐/类型）"""
    ov = _overlay()
    idx, cols = _panel(2)
    factor = pd.DataFrame([range(1, 11)] * 2, index=idx, columns=cols,
                          dtype=float)
    ret = pd.DataFrame(1.0, index=idx, columns=cols)
    universe = pd.DataFrame([[True] * 10] * 2, index=idx, columns=cols)
    mv = pd.DataFrame([range(1, 11)] * 2, index=idx, columns=cols,
                      dtype=float)
    for bad in (-0.01, 1.0, 1.5, 'x', None):
        with pytest.raises(ValueError):
            ov.build_exq1_overlay_weights(
                factor, ret, universe, exclude_frac=bad)
    with pytest.raises(ValueError):
        ov.build_exq1_overlay_weights(
            factor, ret, universe, min_mv_rank=0.3)
    with pytest.raises(ValueError):
        ov.build_exq1_overlay_weights(
            factor, ret, universe, min_amt_rank=0.3)
    with pytest.raises(ValueError):
        ov.build_exq1_overlay_weights(
            factor, ret, universe, min_mv_rank=1.0, market_value=mv)
    with pytest.raises(ValueError):
        ov.build_exq1_overlay_weights(
            factor, ret, universe, min_amt_rank=-0.1, amount=mv)
    with pytest.raises(ValueError):
        ov.build_exq1_overlay_weights([1, 2], ret, universe)
    with pytest.raises(ValueError):
        ov.build_exq1_overlay_weights(
            factor, ret.iloc[:1], universe)
    with pytest.raises(ValueError):
        ov.build_exq1_overlay_weights(
            factor.rename(columns={'a': 'z'}), ret, universe)
    with pytest.raises(ValueError):
        ov.build_exq1_overlay_weights(
            factor, ret, universe,
            tradable=universe.iloc[:1])
    with pytest.raises(ValueError):
        ov.build_exq1_overlay_weights(
            factor, ret, universe, min_mv_rank=0.3,
            market_value=mv.rename(columns={'a': 'z'}))
    with pytest.raises(ValueError):
        ov.exq1_overlay_universe([True, False])


def test_no_top_selection_api():
    """T058-6: 不新增多头选股 API；__all__ 仅覆盖层两项"""
    ov = _overlay()
    assert list(ov.__all__) == [
        'build_exq1_overlay_weights', 'exq1_overlay_universe']
    for name in ('weights_top_quantile', 'weights_top_n',
                 'build_top_quantile_weights', 'select_top_quantile'):
        assert not hasattr(ov, name)
    import backtest
    assert callable(backtest.build_exq1_overlay_weights)
    assert callable(backtest.exq1_overlay_universe)


def test_module_independence():
    """T058-7: backtest/overlay.py 仅依赖 numpy/pandas, 不依赖 scripts"""
    tree = ast.parse(OVERLAY.read_text(encoding='utf-8'))
    modules = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules.update(alias.name.split('.')[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0
            modules.add(node.module.split('.')[0])
    assert modules <= {'numpy', 'pandas'}
    text = OVERLAY.read_text(encoding='utf-8')
    assert 'import verify_' not in text
    assert 'from verify_' not in text
    assert 'p056' not in text


def test_cli_help_and_import_contract():
    """T058-8: 对账脚本 CLI --help exit 0 与函数导出"""
    mod = _script_mod()
    for name in ('build_overlay_panels', 'summarize_metrics',
                 'published_rounding_check', 'reconcile_research_artifact',
                 'reconcile_capacity_anchor', 'build_payload',
                 'render_markdown'):
        assert callable(getattr(mod, name))
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), '--help'],
        cwd=str(ROOT), capture_output=True, text=True, timeout=90)
    assert proc.returncode == 0, proc.stderr
    assert '--output-json' in proc.stdout
    assert '--report-md' in proc.stdout
    assert '--research-json' in proc.stdout
    assert '--data-root' in proc.stdout


def test_report_md_contract():
    """T058-9: 新报告章节/关键读数/无时间戳/无 NaN"""
    assert REPORT.is_file(), '缺少独立报告: %s' % REPORT
    text = REPORT.read_text(encoding='utf-8')
    for heading in (
            '# exQ1 覆盖层工程化（P-058）',
            '## §1 核心结论',
            '## §2 模块与 API 契约',
            '## §3 默认口径逐位对账',
            '## §4 规模/流动性下限敏感性',
            '## §5 合规边界（不新增多头选股 API）',
            '## §6 限制与观察',
            '## §7 复现',
    ):
        assert heading in text, '报告缺少章节: %s' % heading
    for token in ('3459', '17.98%', '15.07%', '3.15%', '4.23', '2.78%',
                  '3.71', '2.40%', '22.50%', '1.94', '0.842',
                  '3.19.0', 'min_mv_rank', 'min_amt_rank',
                  'backtest/overlay.py', '不新增多头选股 API',
                  'LONG_SIDE_PORTFOLIO_RESEARCH.md',
                  '0.000000', 'max_abs_diff'):
        assert token in text, '报告缺少关键内容: %s' % token
    assert 'NaN' not in text
    assert 'generated_at' not in text


def test_roadmap_and_progress():
    """T058-10: roadmap #6 ✅ + PROGRESS P-058 done + 报告名"""
    status_text = PROJECT_STATUS.read_text(encoding='utf-8')
    roadmap_lines = [line for line in status_text.splitlines()
                     if line.startswith('| 6 |')
                     and 'exQ1 覆盖层工程化' in line]
    assert roadmap_lines, 'PROJECT_STATUS 缺少 roadmap #6 行'
    assert any('P-058' in line and '✅' in line
               and 'EXQ1_OVERLAY_ENGINEERING' in line
               for line in roadmap_lines)
    progress_text = PROGRESS.read_text(encoding='utf-8')
    p058_lines = [line for line in progress_text.splitlines()
                  if line.startswith('| P-058 ')]
    assert p058_lines and 'done' in p058_lines[0]
    assert 'EXQ1_OVERLAY_ENGINEERING.md' in p058_lines[0]


def test_version_3190_and_guards():
    """T058-11: 版本 3.19.0 锚点 + 缓存键/P-046 默认不变"""
    def _read(rel):
        return (ROOT / rel).read_text(encoding='utf-8')

    assert 'version = "3.19.0"' in _read('pyproject.toml')
    assert '__version__ = "3.19.0"' in _read('__init__.py')
    assert 'default="3.19.0"' in _read('config_v2.py')
    assert 'pipeline_version: str = "3.19.0"' in _read('reporting.py')
    assert '### v3.19.0' in _read('README.md')
    changelog = _read('CHANGELOG.md')
    assert '## v3.19.0' in changelog
    assert changelog.index('## v3.19.0') < changelog.index('## v3.18.3')
    cache_text = _read('backtest/cache_manager.py')
    assert 'CODE_VERSION = "v2.4.0-cache"' in cache_text
    exec_config = _read('backtest/execution/config.py')
    assert 'cost_quantile: str = "p95"' in exec_config
    assert 'execution_days: int = 1' in exec_config
    assert 'p_cap: float = 0.10' in exec_config
    assert 'd_max: int = 5' in exec_config
    import factor_pipeline
    assert factor_pipeline.__version__ == '3.19.0'


def test_source_contract():
    """T058-12: 源码契约（复用/默认输出独立/不写锚点）"""
    text = SCRIPT.read_text(encoding='utf-8')
    assert 'import verify_long_side_research as vls' in text
    assert 'from backtest.overlay import' in text
    assert 'import p056_multiday_capacity as p056' in text
    assert 'p056.write_strict_json' in text
    assert "DEFAULT_OUTPUT = REPO_ROOT / 'out' / 'p058_exq1_overlay.json'" in text
    assert "RESEARCH_JSON = REPO_ROOT / 'out' / 'long_side_research.json'" in text
    assert "ANCHOR_PATH = REPO_ROOT / 'out' / 'capacity_impact.json'" in text
    assert 'ANCHOR_PATH.write' not in text
    assert 'RESEARCH_JSON.write' not in text
    assert 'published_rounding_check' in text
    assert 'FLOOR_VARIANTS' in text
    assert 'render_markdown' in text
    assert '--report-md' in text
    assert '--output-json' in text
    assert '--research-json' in text
    overlay_text = OVERLAY.read_text(encoding='utf-8')
    assert "build_exq1_overlay_weights" in overlay_text
    assert "exq1_overlay_universe" in overlay_text
    assert 'def weights_top' not in overlay_text
