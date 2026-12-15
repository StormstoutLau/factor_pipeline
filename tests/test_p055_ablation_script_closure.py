# -*- coding: utf-8 -*-
"""P-055: 消融脚本收尾与 L2 市值 NaN 守卫（T055-1~12）

规格: spec/p055-ablation-script-closure/DESIGN.md v1.0 §5
验收: 本文件全绿；真实工件重跑后 l2_n_comparisons > 0；全量回归 0 新增失败
"""

import importlib.util
import json
import subprocess
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
REAL = ROOT / 'scripts' / 'run_ablation_real.py'
ARTIFACT = ROOT / 'notebooks' / 'ablation_real_results.json'


def _load_real_module():
    spec = importlib.util.spec_from_file_location('p055_real_mod', REAL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _make_panel(n_periods=40, n_stocks=24, seed=7):
    rng = np.random.default_rng(seed)
    dates = pd.date_range('2020-01-31', periods=n_periods, freq='ME')
    stocks = [f'S{i:03d}' for i in range(n_stocks)]
    data = rng.normal(size=(n_periods, n_stocks))
    for t in range(1, n_periods):
        data[t] = 0.3 * data[t - 1] + 0.7 * data[t]
    return pd.DataFrame(data, index=dates, columns=stocks)


def _industry(columns):
    return pd.Series([f'IND{i % 4}' for i in range(len(columns))],
                     index=columns)


def _market_cap(panel, seed=11):
    rng = np.random.default_rng(seed)
    return pd.DataFrame(
        rng.uniform(10.0, 500.0, size=panel.shape),
        index=panel.index, columns=panel.columns,
    )


def _industry_dummies(industry, columns):
    common = columns.intersection(industry.index)
    return pd.get_dummies(industry[common], drop_first=True, dtype=float)


def _expected_dual(panel, industry, market_cap):
    """按 P-055 契约计算 DualNeutralizer 期望输出（NaN 市值走有效子集/退化）。"""
    dummies = _industry_dummies(industry, panel.columns)
    out = pd.DataFrame(np.nan, index=panel.index, columns=panel.columns)
    for date in panel.index:
        row = panel.loc[date]
        common = row.dropna().index
        if len(common) < 10:
            out.loc[date] = row
            continue
        y = row[common].to_numpy(dtype=float)
        ind = dummies.loc[common].to_numpy(dtype=float)
        X_ind = np.column_stack([np.ones(len(y)), ind])
        beta1 = np.linalg.lstsq(X_ind, y, rcond=None)[0]
        r1 = y - X_ind @ beta1

        if market_cap is not None and date in market_cap.index:
            mc_row = market_cap.loc[date].reindex(common).to_numpy(dtype=float)
            valid = np.isfinite(mc_row) & np.isfinite(r1)
            if int(valid.sum()) >= 2:
                X_mc = np.column_stack(
                    [np.ones(int(valid.sum())), mc_row[valid]])
                beta2 = np.linalg.lstsq(X_mc, r1[valid], rcond=None)[0]
                rf = r1.copy()
                rf[valid] = r1[valid] - X_mc @ beta2
            else:
                beta2 = np.linalg.lstsq(X_ind, r1, rcond=None)[0]
                rf = r1 - X_ind @ beta2
        else:
            beta2 = np.linalg.lstsq(X_ind, r1, rcond=None)[0]
            rf = r1 - X_ind @ beta2
        out.loc[date, common] = rf
    return out


class TestDualNeutralizerNaNGuard:
    def test_finite_market_cap_behavior_unchanged(self):
        """T055-1: 全有限市值输入行为与旧实现逐位一致"""
        from factor_pipeline.modules.factor_decoupler.core.dual_neutralizer import (
            DualNeutralizer,
        )
        panel = _make_panel()
        industry = _industry(panel.columns)
        mc = _market_cap(panel)
        out = DualNeutralizer(
            industry_data=industry, market_cap_data=mc).fit(panel).transform(panel)
        expected = _expected_dual(panel, industry, mc)
        np.testing.assert_allclose(
            out.values, expected.values, equal_nan=True, atol=1e-10)

    def test_nan_market_cap_does_not_crash(self):
        """T055-2: 含 NaN 市值面板不再抛 SVD 异常，且按有效子集回归"""
        from factor_pipeline.modules.factor_decoupler.core.dual_neutralizer import (
            DualNeutralizer,
        )
        panel = _make_panel()
        industry = _industry(panel.columns)
        mc = _market_cap(panel)
        mc.iloc[0, 0:5] = np.nan
        mc.iloc[5, 3] = np.nan
        mc.iloc[10, [1, 2]] = np.nan
        # 因子里也放一个 NaN，验证 common_stocks 过滤保持
        panel.iloc[0, 0] = np.nan

        out = DualNeutralizer(
            industry_data=industry, market_cap_data=mc).fit(panel).transform(panel)
        expected = _expected_dual(panel, industry, mc)
        assert out.shape == panel.shape
        assert out.index.equals(panel.index)
        assert out.columns.equals(panel.columns)
        np.testing.assert_allclose(
            out.values, expected.values, equal_nan=True, atol=1e-10)

        # Inf / -Inf 同样按非有限值走有效子集
        mc_inf = _market_cap(panel)
        mc_inf.iloc[0, 1:4] = np.inf
        mc_inf.iloc[3, 2] = -np.inf
        out_inf = DualNeutralizer(
            industry_data=industry, market_cap_data=mc_inf).fit(panel).transform(panel)
        expected_inf = _expected_dual(panel, industry, mc_inf)
        np.testing.assert_allclose(
            out_inf.values, expected_inf.values, equal_nan=True, atol=1e-10)

        # 重复日期 → loc[date] 为 DataFrame，取首行
        dup = pd.concat([mc.iloc[[0]], mc])
        out_dup = DualNeutralizer(
            industry_data=industry, market_cap_data=dup).fit(panel).transform(panel)
        assert out_dup.shape == panel.shape
        np.testing.assert_allclose(
            out_dup.values, expected.values, equal_nan=True, atol=1e-10)

    def test_all_or_single_missing_market_cap_falls_back(self, monkeypatch):
        """T055-3: 有效市值 < 2 / 回归异常 → 退化行业中性化，不抛异常"""
        from factor_pipeline.modules.factor_decoupler.core.dual_neutralizer import (
            DualNeutralizer,
        )
        panel = _make_panel()
        industry = _industry(panel.columns)
        mc = _market_cap(panel)
        mc.iloc[0, :] = np.nan          # 整日缺失
        mc.iloc[1, :] = np.nan
        mc.iloc[1, 0] = 100.0           # 仅 1 个有效值

        out = DualNeutralizer(
            industry_data=industry, market_cap_data=mc).fit(panel).transform(panel)
        expected = _expected_dual(panel, industry, mc)
        assert np.isfinite(out.values).all()
        np.testing.assert_allclose(
            out.values, expected.values, equal_nan=True, atol=1e-10)

        # Stage 2 lstsq 异常 → 回退行业中性化（第 3 次调用抛错，第 4 次为回退回归）
        panel1 = panel.iloc[[0]]
        mc1 = _market_cap(panel1)
        expected_fb = _expected_dual(
            panel1, industry,
            pd.DataFrame(np.nan, index=panel1.index, columns=panel1.columns))
        calls = {'n': 0}
        real_lstsq = np.linalg.lstsq

        def flaky(a, b, rcond=None):
            calls['n'] += 1
            if calls['n'] == 3:
                raise np.linalg.LinAlgError(
                    "SVD did not converge in Linear Least Squares")
            return real_lstsq(a, b, rcond=rcond)

        monkeypatch.setattr(np.linalg, 'lstsq', flaky)
        out_fb = DualNeutralizer(
            industry_data=industry, market_cap_data=mc1).fit(panel1).transform(panel1)
        np.testing.assert_allclose(
            out_fb.values, expected_fb.values, equal_nan=True, atol=1e-10)

    def test_composite_decoupler_end_to_end_with_nan_market_cap(self):
        """T055-4: CompositeDecoupler（dynamic 路径）含 NaN 市值可完成"""
        from factor_pipeline.modules.factor_decoupler.core.dual_neutralizer import (
            CompositeDecoupler,
        )
        panel = _make_panel()
        industry = _industry(panel.columns)
        mc = _market_cap(panel)
        mc.iloc[:6, 0] = np.nan
        mc.iloc[8, 1] = np.nan
        dec = CompositeDecoupler(
            industry_data=industry, market_cap_data=mc,
            max_ar_order=2, enable_ar=False,
        )
        out = dec.fit_transform(panel)
        assert out.shape == panel.shape
        assert np.isfinite(out.values).all()

    def test_run_l2_dynamic_with_nan_market_cap(self):
        """T055-5: AblationRunner.run_l2 在含 NaN 市值下两臂均产出"""
        from factor_pipeline.pipelines_v2 import PipelineV2Config
        from factor_pipeline.backtest.ablation_runner import AblationRunner

        rng = np.random.default_rng(21)
        n_periods, n_stocks = 60, 40
        dates = pd.date_range('2021-01-31', periods=n_periods, freq='ME')
        stocks = [f'S{i:03d}' for i in range(n_stocks)]
        raw = rng.normal(size=(n_periods, n_stocks))
        factor_data = {
            'momentum_1m': pd.DataFrame(raw, index=dates, columns=stocks),
            'volatility_1m': pd.DataFrame(
                np.abs(raw) + 0.1, index=dates, columns=stocks),
            'turnover': pd.DataFrame(
                rng.uniform(0.1, 2.0, size=(n_periods, n_stocks)),
                index=dates, columns=stocks),
        }
        fwd_returns = pd.DataFrame(
            rng.normal(0, 0.01, size=(n_periods, n_stocks)),
            index=dates, columns=stocks)
        industry = pd.Series(
            [f'IND{i % 4}' for i in range(n_stocks)], index=stocks)
        mc = pd.DataFrame(
            rng.uniform(10.0, 500.0, size=(n_periods, n_stocks)),
            index=dates, columns=stocks)
        mc.iloc[:4, 0:3] = np.nan
        mc.iloc[10, 5] = np.nan

        runner = AblationRunner(
            PipelineV2Config(), alpha=0.05, n_bootstrap=10, random_seed=42)
        results = runner.run_l2(
            factor_data, fwd_returns, industry, market_cap_data=mc)
        names = [r.config.name for r in results]
        assert 'L2_unified' in names and 'L2_dynamic' in names
        assert all(isinstance(r.metrics, dict) and r.metrics for r in results)


class TestRealScriptReport:
    def test_analyze_and_save_uses_runner_and_writes_report(self, tmp_path, monkeypatch):
        """T055-6: 报告生成经 runner 实例调用并写出 markdown"""
        mod = _load_real_module()
        monkeypatch.setattr(mod, '_OUT_DIR', str(tmp_path))

        class _Cfg:
            def __init__(self, layer, name):
                self.layer = layer
                self.name = name

        class _Res:
            def __init__(self, layer, name):
                self.config = _Cfg(layer, name)
                self.rho_step = {}
                self.rho_step_by_factor = {}

        class _B3:
            metrics = {
                'ic_mean': 0.01, 'ic_ir': 0.5, 'sharpe_ls': 0.4,
                'max_drawdown': -0.1, 'hit_rate': 0.55,
            }

        class _DummyRunner:
            def __init__(self):
                self.calls = []

            def generate_report(self, results, comparisons):
                self.calls.append((len(results), len(comparisons)))
                return '# P-055 report\n\nbody\n'

        runner = _DummyRunner()
        results = {
            'baselines': [_Res('baseline', 'B0')], 'b3': _B3(),
            'l1_results': [_Res('baseline', 'B3_dup'), _Res('L1', 'L1_x')],
            'l1_comparisons': [],
            'l2_results': [_Res('L2', 'L2_x'), _Res('baseline', 'B3_l2dup')],
            'l2_comparisons': [],
            'runner': runner,
        }
        summary = mod.analyze_and_save(
            results, {'momentum_1m': pd.DataFrame({'a': [1.0, 2.0]})},
            None, None)
        report_path = tmp_path / 'ablation_real_report.md'
        json_path = tmp_path / 'ablation_real_results.json'
        assert report_path.exists()
        assert report_path.read_text(encoding='utf-8') == '# P-055 report\n\nbody\n'
        assert json_path.exists()
        assert runner.calls == [(3, 0)]  # baseline 4→1 去重；仅 L2 层进入
        assert summary['data_info']['n_periods'] == 2

    def test_report_failure_writes_json_only(self, tmp_path, monkeypatch, capsys):
        """T055-7: 报告生成失败时仍写 JSON，Saved 不谎报 md"""
        mod = _load_real_module()
        monkeypatch.setattr(mod, '_OUT_DIR', str(tmp_path))

        class _B3:
            metrics = {
                'ic_mean': 0.01, 'ic_ir': 0.5, 'sharpe_ls': 0.4,
                'max_drawdown': -0.1, 'hit_rate': 0.55,
            }

        class _BadRunner:
            def generate_report(self, results, comparisons):
                raise RuntimeError('boom')

        results = {
            'baselines': [], 'b3': _B3(),
            'l1_results': [], 'l1_comparisons': [],
            'l2_results': [], 'l2_comparisons': [],
            'runner': _BadRunner(),
        }
        mod.analyze_and_save(
            results, {'momentum_1m': pd.DataFrame({'a': [1.0, 2.0]})},
            None, None)
        assert (tmp_path / 'ablation_real_results.json').exists()
        assert not (tmp_path / 'ablation_real_report.md').exists()
        out = capsys.readouterr().out
        saved = [line for line in out.splitlines() if 'Saved:' in line]
        assert len(saved) == 1
        assert str(tmp_path) in saved[0]
        assert 'ablation_real_results.json' in saved[0]
        assert 'ablation_real_report.md' not in saved[0]

    def test_banner_uses_runtime_version(self):
        """T055-8: 启动横幅不再硬编码 v3.1.0，使用包版本"""
        src = REAL.read_text(encoding='utf-8')
        assert 'Factor Pipeline v3.1.0' not in src
        assert 'Factor Pipeline v' not in src
        assert 'print(f"Factor Pipeline {FACTOR_PIPELINE_VERSION} — Real A-Share Ablation")' in src
        mod = _load_real_module()
        assert getattr(mod, 'FACTOR_PIPELINE_VERSION', None) == '3.18.3'


class TestArtifactAndRelease:
    def test_real_artifact_has_l2_comparisons(self):
        """T055-9: 真实工件 L2 消融不再为空"""
        raw = ARTIFACT.read_text(encoding='utf-8')
        assert 'NaN' not in raw
        data = json.loads(raw)
        assert isinstance(data.get('l2_n_comparisons'), int)
        assert data['l2_n_comparisons'] > 0

    def test_report_md_absent_and_untracked(self):
        """T055-10: 报告 md 验证后删除且不被 git 跟踪"""
        rel = 'notebooks/ablation_real_report.md'
        assert not (ROOT / rel).exists()
        proc = subprocess.run(
            ['git', 'ls-files', '--error-unmatch', rel],
            cwd=str(ROOT), capture_output=True, text=True, timeout=60,
        )
        assert proc.returncode == 1, f"returncode={proc.returncode}"

    def test_version_3183_and_cache(self):
        """T055-11: 版本 3.18.3 锚点与缓存键 v2.4.0-cache"""
        def _read(rel):
            return (ROOT / rel).read_text(encoding='utf-8')

        assert 'version = "3.18.3"' in _read('pyproject.toml')
        assert '__version__ = "3.18.3"' in _read('__init__.py')
        assert 'default="3.18.3"' in _read('config_v2.py')
        assert 'pipeline_version: str = "3.18.3"' in _read('reporting.py')
        assert '### v3.18.3' in _read('README.md')
        assert '## v3.18.3' in _read('CHANGELOG.md')
        changelog = _read('CHANGELOG.md')
        assert changelog.index('## v3.18.3') < changelog.index('## v3.18.2')
        assert 'v2.4.0-cache' in _read('backtest/cache_manager.py')
        import factor_pipeline
        assert factor_pipeline.__version__ == '3.18.3'

    def test_protected_scripts_unchanged(self):
        """T055-12（守护）: P-054 消融脚本契约保持（turnover / out_dir）"""
        src = REAL.read_text(encoding='utf-8')
        assert 'turnover_raw = _load_pickle_checked(' in src
        assert 'turnover_raw = _load_turnover_source()' in src
        assert 'out_dir = _OUT_DIR' in src
        assert 'os.path.join(out_dir' in src
        saved_lines = [line for line in src.splitlines() if 'Saved:' in line]
        assert saved_lines
        assert all('out_dir' in line for line in saved_lines)
        assert 'Saved: notebooks/' not in src
