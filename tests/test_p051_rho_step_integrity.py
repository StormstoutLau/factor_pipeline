# -*- coding: utf-8 -*-
"""P-051: ρ_step 数据完整性回归（T051-1 ~ T051-15）

规格: spec/p051-rho-step-integrity/DESIGN.md v1.2 §5
验收: 本文件全绿 + tests/test_backtest/test_ablation_runner.py 全绿

覆盖三类缺陷面:
  1. 轴向 — 逐日截面 Spearman（T051-1~4）
  2. 键映射 — static / dynamic / mixed 三型（T051-5/6/8/9/14/15）
  3. 不可测表达 — 缺键/异常/未知类型 → NaN，报告 → N/A（T051-6/7/10/11）

T051-16（旧单测迁移）由 tests/test_backtest/test_ablation_runner.py
的 TestRhoStep 承接。
"""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from factor_pipeline.backtest import ablation_runner as ar
from factor_pipeline.backtest.ablation_runner import (
    AblationConfig,
    AblationResult,
    AblationRunner,
    compute_rho_step,
)

STOCKS = [f'S{i:03d}' for i in range(12)]
L1_MODULES = set(AblationRunner.L1_MODULES)


def _panel(seed=7, n_dates=6, n_stocks=12):
    """生成 dates × stocks 面板"""
    rng = np.random.default_rng(seed)
    dates = pd.date_range('2022-01-31', periods=n_dates, freq='ME')
    return pd.DataFrame(
        rng.standard_normal((n_dates, n_stocks)),
        index=dates, columns=STOCKS[:n_stocks],
    )


class _FakePipe:
    """最小管线替身：只提供 get_intermediate_data"""

    def __init__(self, intermediate):
        self._intermediate = intermediate

    def get_intermediate_data(self):
        return self._intermediate


class _FakePipeline:
    """最小主管线替身：factor_pipelines + post_transform_hooks"""

    def __init__(self, factor_pipelines, hooks=None):
        self.factor_pipelines = factor_pipelines
        self.post_transform_hooks = [] if hooks is None else hooks


def _collect(intermediate, pipe_type='static', original=None,
             processed=None, pre_hook=None, hooks=None):
    """调用 _collect_rho_steps 的便捷封装（单因子 factor_0）"""
    original = _panel() if original is None else original
    processed = original if processed is None else processed
    pipeline = _FakePipeline(
        {'factor_0': {pipe_type: _FakePipe(intermediate)}}, hooks=hooks,
    )
    runner = AblationRunner(base_config=object())
    return runner._collect_rho_steps(
        pipeline,
        {'factor_0': original},
        {'factor_0': processed},
        pre_hook_data=None if pre_hook is None else {'factor_0': pre_hook},
    )[0]


# =============================================================================
# T051-1 ~ T051-4: 轴向（逐日截面）
# =============================================================================

class TestCrossSectionalAxis:
    """ρ_step 按日期（行）算截面 Spearman，再对日期取均值"""

    def test_rowwise_rank_reversal_is_minus_one(self):
        """T051-1: 每日秩反转 → 该日 ρ=−1，均值仍 −1"""
        df = _panel()
        assert compute_rho_step(df, -df) == pytest.approx(-1.0, abs=1e-9)

    def test_identity_is_one(self):
        """T051-1: 恒等 → 1.0"""
        df = _panel()
        assert compute_rho_step(df, df) == pytest.approx(1.0, abs=1e-12)

    def test_rowwise_monotonic_zscore(self):
        """T051-2: 逐行 z-score（单调）→ ρ≈1"""
        df = _panel()
        z = df.sub(df.mean(axis=1), axis=0).div(df.std(axis=1), axis=0)
        assert compute_rho_step(df, z) == pytest.approx(1.0, abs=1e-6)

    def test_partial_row_swap_between_zero_and_one(self):
        """T051-3: 每行交换少量股票 → 0<ρ<1"""
        df = _panel()
        after = df.copy()
        for dt in after.index:
            vals = after.loc[dt].to_numpy().copy()
            swapped = vals.copy()
            swapped[[0, 1, 2]] = vals[[9, 10, 11]]
            swapped[[9, 10, 11]] = vals[[0, 1, 2]]
            after.loc[dt] = swapped
        rho = compute_rho_step(df, after)
        assert 0.0 < rho < 1.0

    def test_nan_cells_are_skipped(self):
        """T051-4: 少量 NaN → 跳过该股票，不崩溃且秩不变"""
        df = _panel()
        after = df.copy()
        after.iloc[0, 0] = np.nan
        after.iloc[2, 5] = np.nan
        rho = compute_rho_step(df, after)
        assert not np.isnan(rho)
        assert rho == pytest.approx(1.0, abs=1e-12)

    def test_all_nan_panel_returns_nan(self):
        """T051-4: 无有效截面 → NaN（不以 1.0 冒充）"""
        df = _panel()
        all_nan = pd.DataFrame(np.nan, index=df.index, columns=df.columns)
        assert np.isnan(compute_rho_step(all_nan, all_nan))


# =============================================================================
# T051-5 ~ T051-7: static 键映射 / 缺键 / 异常
# =============================================================================

class TestStaticKeyMapping:
    """static: imputer/outlier/neutralize/transform/standardize"""

    def test_each_step_pairs_correct_keys(self):
        """T051-5: 相邻键对逐级秩反转 → 每步 ρ=−1（证明取到正确键对）"""
        d0 = _panel()
        d1, d2, d3, d4, d5 = -d0, d0, -d0, d0, -d0
        rho = _collect({
            'imputer': d1, 'outlier': d2, 'neutralize': d3,
            'transform': d4, 'standardize': d5,
        }, original=d0)

        assert set(rho) == L1_MODULES
        for step in ('imputer', 'winsorizer', 'neutralizer', 'scaler'):
            assert rho[step] == pytest.approx(-1.0, abs=1e-9), (
                f"{step} 应取到正确键对（ρ=−1），实得 {rho[step]!r}"
            )
        assert rho['orthogonalizer'] == pytest.approx(1.0)

    def test_missing_keys_become_nan(self):
        """T051-6: 缺键 → NaN（非 1.0）"""
        d0 = _panel()
        rho = _collect({'imputer': -d0}, original=d0)

        assert not np.isnan(rho['imputer'])
        for step in ('winsorizer', 'neutralizer', 'scaler'):
            assert np.isnan(rho[step]), f"{step} 缺键应为 NaN，实得 {rho[step]!r}"
        assert rho['orthogonalizer'] == pytest.approx(1.0)

    def test_empty_intermediate_all_nan(self):
        """T051-6: 中间字典为空 → 可测步骤全 NaN，orthogonalizer 仍 1.0"""
        rho = _collect({})
        assert set(rho) == L1_MODULES
        for step in ('imputer', 'winsorizer', 'neutralizer', 'scaler'):
            assert np.isnan(rho[step])
        assert rho['orthogonalizer'] == pytest.approx(1.0)

    def test_compute_exception_becomes_nan(self, monkeypatch, caplog):
        """T051-7: compute_rho_step 抛异常 → NaN + warning（不吞成 1.0）"""
        d0 = _panel()

        def _boom(*args, **kwargs):
            raise RuntimeError('boom')

        monkeypatch.setattr(ar, 'compute_rho_step', _boom)
        with caplog.at_level('WARNING'):
            rho = _collect({
                'imputer': d0, 'outlier': d0, 'neutralize': d0,
                'transform': d0, 'standardize': d0,
            }, original=d0)

        for step in ('imputer', 'winsorizer', 'neutralizer', 'scaler'):
            assert np.isnan(rho[step]), f"{step} 异常应为 NaN，实得 {rho[step]!r}"
        assert rho['orthogonalizer'] == pytest.approx(1.0)
        assert '计算失败' in caplog.text


# =============================================================================
# T051-8 / T051-9: dynamic / mixed 映射
# =============================================================================

class TestDynamicKeyMapping:
    """dynamic: imputation/decoupling；无独立缩尾与中性化阶段"""

    def test_mapping(self):
        """T051-8: imputer/decoupler/scaler 有效；winsorizer/neutralizer=NaN"""
        d0 = _panel()
        d1, d2 = -d0, d0           # imputation, decoupling
        processed = -d2            # hooks 前最终输出
        rho = _collect(
            {'imputation': d1, 'decoupling': d2}, pipe_type='dynamic',
            original=d0, processed=processed,
        )

        assert set(rho) == L1_MODULES | {'decoupler'}
        assert rho['imputer'] == pytest.approx(-1.0, abs=1e-9)
        assert rho['decoupler'] == pytest.approx(-1.0, abs=1e-9)
        assert rho['scaler'] == pytest.approx(-1.0, abs=1e-9)
        assert np.isnan(rho['winsorizer'])
        assert np.isnan(rho['neutralizer'])
        assert rho['orthogonalizer'] == pytest.approx(1.0)


class TestMixedKeyMapping:
    """mixed: imputation/outlier/neutralize/transform + 最终输出"""

    def test_mapping(self):
        """T051-9: 前三步 + scaler（final）有效"""
        d0 = _panel()
        d1, d2, d3, d4 = -d0, d0, -d0, d0
        processed = -d4
        rho = _collect(
            {'imputation': d1, 'outlier': d2,
             'neutralize': d3, 'transform': d4},
            pipe_type='mixed', original=d0, processed=processed,
        )

        assert set(rho) == L1_MODULES
        for step in ('imputer', 'winsorizer', 'neutralizer', 'scaler'):
            assert rho[step] == pytest.approx(-1.0, abs=1e-9), (
                f"mixed {step} 期望 −1，实得 {rho[step]!r}"
            )


# =============================================================================
# T051-10: 正交化反事实
# =============================================================================

class TestOrthogonalizerCounterfactual:
    """无 hook → 1.0；有 hook → 与前值比较；重跑失败 → NaN"""

    def test_identity_without_hooks(self):
        """T051-10: hooks 为空 → 1.0"""
        rho = _collect({'imputer': _panel()}, hooks=[])
        assert rho['orthogonalizer'] == pytest.approx(1.0, abs=1e-12)

    def test_measured_against_pre_hook_data(self):
        """T051-10: 有 hook + 秩反转前值 → <0.5"""
        before = _panel()
        rho = _collect(
            {'imputer': before}, processed=-before,
            pre_hook=before, hooks=[object()],
        )
        assert rho['orthogonalizer'] < 0.5

    def test_missing_pre_hook_data_becomes_nan(self):
        """T051-10: 有 hook 但反事实重跑失败（pre_hook=None）→ NaN"""
        d0 = _panel()
        rho = _collect({'imputer': d0}, processed=d0, pre_hook=None,
                       hooks=[object()])
        assert np.isnan(rho['orthogonalizer'])


# =============================================================================
# T051-11: 报告渲染
# =============================================================================

class TestReportRendering:
    """NaN → N/A；列集合不变（无 decoupler 时不新增列）"""

    def _result(self):
        nan = float('nan')
        return AblationResult(
            config=AblationConfig(name='B3_nan', layer='baseline',
                                  baseline_level='B3'),
            metrics={'ic_mean': 0.01, 'icir': 0.5, 'sharpe_ls': 0.8,
                     'max_drawdown': nan, 'hit_rate': 0.5},
            ic_series=np.array([0.01]),
            ls_return_series=np.array([0.001]),
            rho_step={'imputer': nan, 'winsorizer': nan, 'scaler': nan,
                      'neutralizer': nan, 'orthogonalizer': 1.0},
            ortho_diagnostics={'condition_number': nan, 'vrr_mean': nan},
            n_factors=1, n_periods=1, runtime_sec=0.0,
        )

    def test_nan_rendered_as_na(self):
        report = AblationRunner(base_config=object()).generate_report(
            [self._result()], [])
        assert '| B3_nan | N/A | N/A | N/A | N/A | 1.000 |' in report

    def test_rho_columns_unchanged(self):
        report = AblationRunner(base_config=object()).generate_report(
            [self._result()], [])
        header = ('| Experiment | imputer | winsorizer | scaler | '
                  'neutralizer | orthogonalizer |')
        assert header in report
        assert '| decoupler |' not in report


# =============================================================================
# T051-12: 端到端 static（B3 / B0）
# =============================================================================

class TestEndToEndStatic:
    """真实管线：键映射命中（非 NaN）+ neutralizer<1；B0 恒等"""

    @staticmethod
    def _data(n_periods=24, n_stocks=20, n_factors=2, seed=42):
        np.random.seed(seed)
        dates = pd.date_range('2022-01-01', periods=n_periods, freq='ME')
        stocks = [f'S{i:03d}' for i in range(n_stocks)]
        factor_data = {}
        for k in range(n_factors):
            arr = np.random.randn(n_periods, n_stocks)
            arr[np.random.random((n_periods, n_stocks)) < 0.03] = np.nan
            factor_data[f'factor_{k}'] = pd.DataFrame(
                arr, index=dates, columns=stocks)
        fwd_returns = pd.DataFrame(
            np.random.randn(n_periods, n_stocks) * 0.02,
            index=dates, columns=stocks)
        industry = pd.Series(
            np.random.choice(['IND_A', 'IND_B', 'IND_C'], size=n_stocks),
            index=stocks)
        return factor_data, fwd_returns, industry

    def test_b3_all_keys_measured(self):
        """T051-12: 5 键非 NaN；neutralizer<1；无 hook 时 orthogonalizer=1.0"""
        from factor_pipeline.pipelines_v2 import PipelineV2Config

        factor_data, fwd_returns, industry = self._data()
        runner = AblationRunner(PipelineV2Config())
        result = runner.run_single(
            AblationConfig(name='B3_full', layer='baseline',
                           baseline_level='B3'),
            factor_data, fwd_returns, industry)

        assert set(result.rho_step) == L1_MODULES
        for step, rho in result.rho_step.items():
            assert not np.isnan(rho), f"{step} 不应为 NaN（键映射必须命中）"
        assert result.rho_step['neutralizer'] < 1.0, (
            f"neutralizer 应真实改变排序（<1），实得 {result.rho_step['neutralizer']!r}"
        )
        assert result.rho_step['orthogonalizer'] == pytest.approx(1.0)

    def test_b0_all_identity(self):
        """T051-12: B0 五键全 1.0（恒等语义不变）"""
        from factor_pipeline.pipelines_v2 import PipelineV2Config

        factor_data, fwd_returns, industry = self._data()
        runner = AblationRunner(PipelineV2Config())
        result = runner.run_single(
            AblationConfig(name='B0_raw', layer='baseline', baseline_level='B0'),
            factor_data, fwd_returns, industry)

        assert set(result.rho_step) == L1_MODULES
        for step, rho in result.rho_step.items():
            assert rho == pytest.approx(1.0, abs=1e-12)

    def test_static_intermediate_keys_cover_mapping(self):
        """T051-12: 真实 static 管线中间键 ⊇ 映射键（结构契约）"""
        from factor_pipeline.pipelines_v2 import StaticFactorPipeline

        pipe = StaticFactorPipeline()
        pipe.fit(_panel(n_dates=8, n_stocks=10))
        actual = set(pipe.get_intermediate_data())

        assert {'imputer', 'outlier', 'neutralize',
                'transform', 'standardize'} <= actual

        mapped = set()
        for spec in AblationRunner.RHO_INTERMEDIATE_KEYS['static'].values():
            for key in spec:
                if key is None or key == '__final__':
                    continue
                mapped |= set(key) if isinstance(key, tuple) else {key}
        # garch_whiten 仅在 enable_garch=True 时出现，属可选键
        assert mapped - {'garch_whiten'} <= actual


# =============================================================================
# T051-13: 版本守卫
# =============================================================================

class TestVersionAnchor:
    """当前版本（3.18.3）与 11 pin + 4 守卫一致（本文件守护核心 7 处）"""

    ROOT = Path(__file__).resolve().parents[1]

    def _read(self, rel):
        return (self.ROOT / rel).read_text(encoding='utf-8')

    def test_version_3_18_2_everywhere(self):
        assert 'version = "3.18.3"' in self._read('pyproject.toml')
        assert '__version__ = "3.18.3"' in self._read('__init__.py')
        assert 'default="3.18.3"' in self._read('config_v2.py')
        assert 'pipeline_version: str = "3.18.3"' in self._read('reporting.py')
        assert '### v3.18.3' in self._read('README.md')
        assert '## v3.18.3' in self._read('CHANGELOG.md')

    def test_changelog_order(self):
        changelog = self._read('CHANGELOG.md')
        assert changelog.index('## v3.18.3') < changelog.index('## v3.18.1')
        assert changelog.index('## v3.18.1') < changelog.index('## v3.18.0')

    def test_runtime_version_matches(self):
        import factor_pipeline
        assert factor_pipeline.__version__ == '3.18.3'


# =============================================================================
# T051-14 / T051-15: 缺中间数据 / 未知管线类型
# =============================================================================

class TestUnmeasurable:
    """不可测一律 NaN，且键集合契约不变"""

    def test_dynamic_keeps_decoupler_key_with_empty_intermediate(self):
        """T051-14: keep_intermediate=False（空中间数据）→ 保留 decoupler=NaN"""
        d0 = _panel()
        rho = _collect({}, pipe_type='dynamic', original=d0, processed=d0)

        assert set(rho) == L1_MODULES | {'decoupler'}
        assert np.isnan(rho['decoupler'])
        for step in ('imputer', 'winsorizer', 'neutralizer', 'scaler'):
            assert np.isnan(rho[step])
        assert rho['orthogonalizer'] == pytest.approx(1.0)

    def test_no_factor_pipelines_all_nan(self):
        """T051-14: 管线无 factor_pipelines（mock/旧调用）→ 五键全 NaN"""
        runner = AblationRunner(base_config=object())
        pipeline = type('_NoPipelines', (), {})()
        rho, _ = runner._collect_rho_steps(
            pipeline, {'factor_0': _panel()}, {'factor_0': _panel()})

        assert set(rho) == L1_MODULES
        assert all(np.isnan(v) for v in rho.values())

    def test_unknown_pipe_type_all_nan(self):
        """T051-15: 未知 pipe_type → 不猜测映射，五键全 NaN"""
        rho = _collect({'imputer': _panel()}, pipe_type='unknown')

        assert set(rho) == L1_MODULES
        assert all(np.isnan(v) for v in rho.values())
