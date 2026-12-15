# -*- coding: utf-8 -*-
"""P-052: ρ_step 多因子口径与 JSON 落盘（T052-1 ~ T052-14）

规格: spec/p052-rho-step-multifactor/DESIGN.md v1.1 §5
验收: 本文件全绿 + test_ablation_runner / test_ablation_decoupler_arm /
      test_p051_rho_step_integrity 全绿
"""

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from factor_pipeline.backtest.ablation_runner import (
    AblationConfig,
    AblationResult,
    AblationRunner,
    build_rho_step_payload,
    to_json_safe,
)

L1_MODULES = set(AblationRunner.L1_MODULES)


def _panel(seed=7, n_dates=6, n_stocks=12):
    rng = np.random.default_rng(seed)
    dates = pd.date_range('2022-01-31', periods=n_dates, freq='ME')
    return pd.DataFrame(
        rng.standard_normal((n_dates, n_stocks)),
        index=dates, columns=[f'S{i:03d}' for i in range(n_stocks)],
    )


class _Pipe:
    def __init__(self, intermediate):
        self._intermediate = intermediate

    def get_intermediate_data(self):
        return self._intermediate


class _Pipeline:
    def __init__(self, factor_pipelines, hooks=None):
        self.factor_pipelines = factor_pipelines
        self.post_transform_hooks = [] if hooks is None else hooks


def _collect(pipes, originals, processeds, hooks=None, pre_hooks=None):
    """pipes: name -> (pipe_type, intermediate)"""
    factor_pipelines = {
        name: {pipe_type: _Pipe(data)} for name, (pipe_type, data) in pipes.items()
    }
    runner = AblationRunner(base_config=object())
    return runner._collect_rho_steps(
        _Pipeline(factor_pipelines, hooks),
        originals, processeds,
        pre_hook_data=pre_hooks,
    )


def _chain(panel):
    """static 逐级秩反转链: imputer→outlier→neutralize→transform→standardize"""
    d1, d2, d3, d4, d5 = -panel, panel, -panel, panel, -panel
    return {
        'imputer': d1, 'outlier': d2, 'neutralize': d3,
        'transform': d4, 'standardize': d5,
    }


# =============================================================================
# T052-1 ~ T052-3: 聚合口径与 NaN 感知
# =============================================================================

class TestAggregation:
    def test_equal_weight_mean_across_factors(self):
        """T052-1: 两因子 ρ=−1 与 ρ=1 → 聚合 0；明细正确"""
        d0, e0 = _panel(7), _panel(8)
        rho, detail = _collect(
            {'factor_a': ('static', {'imputer': -d0}),
             'factor_b': ('static', {'imputer': e0})},
            {'factor_a': d0, 'factor_b': e0},
            {'factor_a': -d0, 'factor_b': e0},
        )
        assert rho['imputer'] == pytest.approx(0.0, abs=1e-12)
        assert detail['factor_a']['imputer'] == pytest.approx(-1.0, abs=1e-9)
        assert detail['factor_b']['imputer'] == pytest.approx(1.0, abs=1e-12)

    def test_nan_aware_skips_unmeasurable_factor(self):
        """T052-2: 因子 B 缺键 → 聚合 = 因子 A 值（非 NaN）"""
        d0, e0 = _panel(7), _panel(8)
        rho, detail = _collect(
            {'factor_a': ('static', {'imputer': -d0}),
             'factor_b': ('static', {})},
            {'factor_a': d0, 'factor_b': e0},
            {'factor_a': -d0, 'factor_b': e0},
        )
        assert rho['imputer'] == pytest.approx(-1.0, abs=1e-9)
        assert np.isnan(detail['factor_b']['imputer'])

    def test_all_unmeasurable_becomes_nan(self):
        """T052-3: 全部因子缺该步数据 → NaN"""
        d0, e0 = _panel(7), _panel(8)
        rho, _ = _collect(
            {'factor_a': ('static', {}), 'factor_b': ('static', {})},
            {'factor_a': d0, 'factor_b': e0},
            {'factor_a': d0, 'factor_b': e0},
        )
        assert np.isnan(rho['imputer'])


# =============================================================================
# T052-4 / T052-5: 异构管型与未知类型
# =============================================================================

class TestHeterogeneous:
    def test_static_plus_dynamic_union_keys(self):
        """T052-4: static+dynamic → 6 键；各步仅可测因子贡献"""
        d0, e0 = _panel(7), _panel(8)
        rho, detail = _collect(
            {'factor_a': ('static', _chain(d0)),
             'factor_b': ('dynamic', {'imputation': -e0, 'decoupling': e0})},
            {'factor_a': d0, 'factor_b': e0},
            {'factor_a': -d0, 'factor_b': -e0},
        )

        assert set(rho) == L1_MODULES | {'decoupler'}
        # winsorizer 仅 static 可测
        assert rho['winsorizer'] == pytest.approx(-1.0, abs=1e-9)
        # decoupler 仅 dynamic 可测
        assert rho['decoupler'] == pytest.approx(-1.0, abs=1e-9)
        # 无 hook → 正交化各因子 1.0 → 聚合 1.0
        assert rho['orthogonalizer'] == pytest.approx(1.0, abs=1e-12)
        assert np.isnan(detail['factor_a']['decoupler'])
        assert np.isnan(detail['factor_b']['winsorizer'])

    def test_unknown_pipe_type_excluded(self):
        """T052-5: 未知 pipe_type → 明细 {} 且不影响其他因子"""
        d0, e0 = _panel(7), _panel(8)
        rho, detail = _collect(
            {'factor_x': ('unknown', {'imputer': -d0}),
             'factor_b': ('static', {'imputer': -e0})},
            {'factor_x': d0, 'factor_b': e0},
            {'factor_x': -d0, 'factor_b': -e0},
        )
        assert detail['factor_x'] == {}
        assert set(rho) == L1_MODULES
        assert rho['imputer'] == pytest.approx(-1.0, abs=1e-9)


# =============================================================================
# T052-6 / T052-7: B0 明细与单因子回归
# =============================================================================

class TestB0AndSingleFactor:
    @staticmethod
    def _data(n_periods=6, n_stocks=12):
        dates = pd.date_range('2022-01-31', periods=n_periods, freq='ME')
        rng = np.random.default_rng(42)
        stocks = [f'S{i:03d}' for i in range(n_stocks)]
        fwd = pd.DataFrame(rng.standard_normal((n_periods, n_stocks)) * 0.02,
                           index=dates, columns=stocks)
        return {'f0': _panel(1), 'f1': _panel(2)}, fwd

    def test_b0_detail_all_identity(self):
        """T052-6: B0 5 键 1.0；明细覆盖全部因子 × 5 步"""
        from factor_pipeline.pipelines_v2 import PipelineV2Config

        factor_data, fwd = self._data()
        runner = AblationRunner(PipelineV2Config())
        result = runner.run_single(
            AblationConfig(name='B0', layer='baseline', baseline_level='B0'),
            factor_data, fwd)

        assert set(result.rho_step) == L1_MODULES
        assert all(v == 1.0 for v in result.rho_step.values())
        assert result.rho_step_by_factor is not None
        assert set(result.rho_step_by_factor) == set(factor_data)
        for name, steps in result.rho_step_by_factor.items():
            assert set(steps) == L1_MODULES
            assert all(v == 1.0 for v in steps.values())

    def test_single_factor_equals_detail(self):
        """T052-7: 单因子聚合 = 该因子明细（逐键）"""
        d0 = _panel()
        rho, detail = _collect(
            {'factor_a': ('static', _chain(d0))},
            {'factor_a': d0}, {'factor_a': -d0},
        )
        assert set(detail) == {'factor_a'}
        for step, val in detail['factor_a'].items():
            if np.isfinite(val):
                assert rho[step] == pytest.approx(val, abs=1e-12)


# =============================================================================
# T052-8: 报告注记与列不变
# =============================================================================

class TestReport:
    @staticmethod
    def _result(name='B3', n_factors=2):
        return AblationResult(
            config=AblationConfig(name=name, layer='baseline'),
            metrics={'ic_mean': 0.01, 'icir': 0.5, 'sharpe_ls': 0.8,
                     'max_drawdown': np.nan, 'hit_rate': 0.5},
            ic_series=np.array([0.01]), ls_return_series=np.array([0.001]),
            rho_step={'imputer': 1.0, 'winsorizer': 1.0, 'scaler': 1.0,
                      'neutralizer': 0.9, 'orthogonalizer': 1.0},
            ortho_diagnostics={'condition_number': np.nan, 'vrr_mean': np.nan},
            n_factors=n_factors, n_periods=6, runtime_sec=0.0,
        )

    def _report(self, results):
        return AblationRunner(base_config=object()).generate_report(results, [])

    def test_multi_factor_note_and_columns(self):
        report = self._report([self._result(n_factors=2)])
        assert '因子近似等权均值' in report
        header = ('| Experiment | imputer | winsorizer | scaler | '
                  'neutralizer | orthogonalizer |')
        assert header in report

    def test_single_factor_no_note(self):
        report = self._report([self._result(n_factors=1)])
        assert '因子近似等权均值' not in report


# =============================================================================
# T052-9 / T052-10: JSON helper
# =============================================================================

class TestJsonHelpers:
    def test_to_json_safe_recursive(self):
        obj = {
            'nan': float('nan'), 'inf': float('inf'), 'ninf': float('-inf'),
            'npf': np.float64(1.5), 'npi': np.int64(3), 'npb': np.bool_(True),
            'seq': (1.0, float('nan')),
            'arr': np.array([1.0, float('nan')]),
            1: 'int-key',
        }
        safe = to_json_safe(obj)

        assert safe['nan'] is None
        assert safe['inf'] is None
        assert safe['ninf'] is None
        assert safe['npf'] == 1.5
        assert safe['npi'] == 3
        assert safe['npb'] is True
        assert safe['seq'] == [1.0, None]
        assert safe['arr'] == [1.0, None]
        assert safe['1'] == 'int-key'

        text = json.dumps(safe, allow_nan=False)
        assert json.loads(text)['nan'] is None

    def test_build_rho_step_payload(self):
        nan = float('nan')
        r = AblationResult(
            config=AblationConfig(name='B3'),
            metrics={}, ic_series=np.array([]), ls_return_series=np.array([]),
            rho_step={'imputer': nan, 'neutralizer': 0.9},
            ortho_diagnostics={}, n_factors=2, n_periods=6, runtime_sec=0.0,
            rho_step_by_factor={'f0': {'imputer': nan}, 'f1': {'imputer': 0.9}},
        )
        payload = build_rho_step_payload([r])

        assert payload['B3']['rho_step'] == {'imputer': None, 'neutralizer': 0.9}
        assert payload['B3']['rho_step_by_factor'] == {
            'f0': {'imputer': None}, 'f1': {'imputer': 0.9}}
        json.dumps(payload, allow_nan=False)


# =============================================================================
# T052-13: 多因子正交化
# =============================================================================

class TestOrthogonalizer:
    def test_multi_factor_mean(self):
        """T052-13: 一因子秩反转、一因子恒等 → orthogonalizer 聚合 0"""
        d0, e0 = _panel(7), _panel(8)
        rho, detail = _collect(
            {'factor_a': ('static', {'imputer': d0}),
             'factor_b': ('static', {'imputer': e0})},
            {'factor_a': d0, 'factor_b': e0},
            {'factor_a': -d0, 'factor_b': e0},
            hooks=[object()],
            pre_hooks={'factor_a': d0, 'factor_b': e0},
        )
        assert rho['orthogonalizer'] == pytest.approx(0.0, abs=1e-9)
        assert detail['factor_a']['orthogonalizer'] == pytest.approx(-1.0, abs=1e-9)
        assert detail['factor_b']['orthogonalizer'] == pytest.approx(1.0, abs=1e-12)


# =============================================================================
# T052-14: transform 跳过因子
# =============================================================================

class TestTransformSkipped:
    def test_skipped_factor_partial_measurable(self):
        """T052-14: static 因子 B 不在 processed → 各步仍可测（不依赖 processed）"""
        d0, e0 = _panel(7), _panel(8)
        rho, detail = _collect(
            {'factor_a': ('static', _chain(d0)),
             'factor_b': ('static', _chain(e0))},
            {'factor_a': d0, 'factor_b': e0},
            {'factor_a': -d0},  # factor_b 被 transform 跳过
        )
        assert set(detail) == {'factor_a', 'factor_b'}
        # static 映射：imputer 走原始面板，scaler 走 transform→standardize
        assert np.isfinite(detail['factor_b']['imputer'])
        assert np.isfinite(detail['factor_b']['scaler'])
        assert np.isfinite(detail['factor_b']['winsorizer'])
        # 聚合仅含可测值，非全 NaN
        assert np.isfinite(rho['scaler'])

    def test_skipped_factor_final_step_nan(self):
        """T052-14: dynamic 因子 B 不在 processed → scaler（__final__）NaN，其余可测"""
        d0, e0 = _panel(7), _panel(8)
        rho, detail = _collect(
            {'factor_a': ('static', _chain(d0)),
             'factor_b': ('dynamic',
                          {'imputation': e0, 'decoupling': -e0})},
            {'factor_a': d0, 'factor_b': e0},
            {'factor_a': -d0},  # factor_b 被 transform 跳过
        )
        assert np.isnan(detail['factor_b']['scaler'])
        assert np.isfinite(detail['factor_b']['imputer'])
        assert np.isfinite(detail['factor_b']['decoupler'])
        # 聚合因子 B 的 NaN 被跳过：scaler 仍由 static 因子贡献
        assert np.isfinite(rho['scaler'])


# =============================================================================
# T052-12: 返回值契约
# =============================================================================

class TestContract:
    def test_collect_returns_pair(self):
        """T052-12: _collect_rho_steps 返回 (聚合, 明细) 二元组"""
        d0 = _panel()
        rho, detail = _collect(
            {'factor_a': ('static', {'imputer': -d0})},
            {'factor_a': d0}, {'factor_a': -d0},
        )
        assert isinstance(rho, dict) and isinstance(detail, dict)
        assert set(rho) == L1_MODULES


# =============================================================================
# T052-INV-3: 端到端读数（真实 B3 管线，聚合 = 明细有限值均值）
# =============================================================================

class TestEndToEnd:
    @staticmethod
    def _data(n_periods=12, n_stocks=12, seed=42):
        np.random.seed(seed)
        dates = pd.date_range('2022-01-31', periods=n_periods, freq='ME')
        stocks = [f'S{i:03d}' for i in range(n_stocks)]
        factor_data = {
            'f0': pd.DataFrame(np.random.randn(n_periods, n_stocks),
                               index=dates, columns=stocks),
            'f1': pd.DataFrame(np.random.randn(n_periods, n_stocks),
                               index=dates, columns=stocks),
        }
        fwd = pd.DataFrame(np.random.randn(n_periods, n_stocks) * 0.02,
                           index=dates, columns=stocks)
        industry = pd.Series(
            np.random.choice(['IND_A', 'IND_B', 'IND_C'], size=n_stocks),
            index=stocks)
        return factor_data, fwd, industry

    def test_b3_aggregate_equals_mean_of_detail(self):
        """INV-3: 聚合逐键等于明细有限值均值；明细覆盖全部因子"""
        from factor_pipeline.pipelines_v2 import PipelineV2Config

        factor_data, fwd, industry = self._data()
        runner = AblationRunner(PipelineV2Config())
        result = runner.run_single(
            AblationConfig(name='B3_full', layer='baseline', baseline_level='B3'),
            factor_data, fwd, industry)

        assert set(result.rho_step) == L1_MODULES
        assert set(result.rho_step_by_factor) == set(factor_data)
        for step, agg in result.rho_step.items():
            vals = [result.rho_step_by_factor[name][step]
                    for name in factor_data
                    if np.isfinite(result.rho_step_by_factor[name][step])]
            if not vals:
                assert np.isnan(agg)
            else:
                assert agg == pytest.approx(float(np.mean(vals)), abs=1e-12)


# =============================================================================
# T052-11: 版本守卫
# =============================================================================

class TestVersionAnchor:
    ROOT = Path(__file__).resolve().parents[1]

    def _read(self, rel):
        return (self.ROOT / rel).read_text(encoding='utf-8')

    def test_version_3_18_2_everywhere(self):
        assert 'version = "3.18.2"' in self._read('pyproject.toml')
        assert '__version__ = "3.18.2"' in self._read('__init__.py')
        assert 'default="3.18.2"' in self._read('config_v2.py')
        assert 'pipeline_version: str = "3.18.2"' in self._read('reporting.py')
        assert '### v3.18.2' in self._read('README.md')
        assert '## v3.18.2' in self._read('CHANGELOG.md')

    def test_changelog_order(self):
        changelog = self._read('CHANGELOG.md')
        assert changelog.index('## v3.18.2') < changelog.index('## v3.18.1')

    def test_runtime_version_matches(self):
        import factor_pipeline
        assert factor_pipeline.__version__ == '3.18.2'
