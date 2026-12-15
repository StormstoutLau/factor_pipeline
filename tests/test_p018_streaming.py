# -*- coding: utf-8 -*-
"""P-018 流式通道验收用例（T018-1~12）。

覆盖：五步逐位、窗口不变性、缺失面板、`keep_intermediate` 开关、
不支持即失败、轴向前置、多因子编排、sink 一致性、dtype 分支、默认路径零变更、
版本一致性、`StreamingLimits` 六字段。

设计契约：spec/p018-factor-pipeline-streaming/DESIGN.md v1.3；
实施契约：spec/p018-factor-pipeline-streaming/IMPLEMENTATION.md v1.1。
"""
from __future__ import annotations

import inspect
import types

import numpy as np
import pandas as pd
import pytest

from factor_pipeline.adapters.imputer import ImputerAdapter
from factor_pipeline.adapters.processing import ProcessingAdapter
from factor_pipeline.pipelines_v2 import FactorProcessingPipelineV2, PipelineV2Config
from factor_pipeline.streaming import (
    FfillCarry,
    StreamingLimits,
    StreamingReport,
    StreamingUnsupportedError,
    iter_periods,
    transform_pipeline_streaming,
    transform_static_streaming,
)


# --------------------------------------------------------------------------- #
# 夹具
# --------------------------------------------------------------------------- #
def _make_panel(n_dates=80, n_stocks=30, seed=7, nan_frac=0.05):
    rng = np.random.RandomState(seed)
    dates = pd.date_range('2021-01-04', periods=n_dates, freq='B')
    stocks = [f'S{i:03d}' for i in range(n_stocks)]
    data = rng.randn(n_dates, n_stocks)
    mask = rng.random_sample((n_dates, n_stocks)) < nan_frac
    data[mask] = np.nan
    data[5, 3] = 12.0
    data[9, 7] = -9.0
    return pd.DataFrame(data, index=dates, columns=stocks)


def _make_industry(panel):
    stocks = list(panel.columns)
    ind = np.array(['银行', '医药', '科技', '消费', '能源', '地产'])
    return pd.Series(ind[np.arange(len(stocks)) % len(ind)], index=stocks)


def _make_market_cap(panel, seed=11):
    rng = np.random.RandomState(seed)
    return pd.DataFrame(
        rng.lognormal(20, 1.0, panel.shape),
        index=panel.index,
        columns=panel.columns,
    )


@pytest.fixture(scope='module')
def panel():
    return _make_panel()


@pytest.fixture(scope='module')
def fitted(panel):
    """已 fit 的 unified 管线（生产默认配置 → static 五步）。"""
    pipe = FactorProcessingPipelineV2(PipelineV2Config())
    pipe.fit(
        {'f1': panel},
        industry_data=_make_industry(panel),
        market_cap_data=_make_market_cap(panel),
    )
    return pipe


def _sub(pipe, name='f1'):
    return pipe.factor_pipelines[name]['static']


# --------------------------------------------------------------------------- #
# T018-1 / T018-2 / T018-3：逐位、窗口不变性、缺失面板
# --------------------------------------------------------------------------- #
def test_t018_1_five_steps_bitwise(fitted, panel):
    """五步逐位：流式输出与批量 transform 完全一致（含 NaN/极值）。"""
    sub = _sub(fitted)
    batch = sub.transform(panel)
    stream = transform_static_streaming(sub, panel, window=20)
    pd.testing.assert_frame_equal(stream, batch, check_exact=True)
    assert list(stream.columns) == list(panel.columns)


def test_t018_2_window_invariance(fitted, panel):
    """窗口不变性：W ∈ {20, 60, T} 逐位相等；W=1 为 ULP 级（≤1e-15）。

    W=1 的差异来自 pandas 单行归约路径（`DataFrame.std(axis=1)` 的求和顺序），
    属环境级 ULP 抖动，已在 IMPLEMENTATION §9 D-5 登记；W≥2 逐位。
    """
    sub = _sub(fitted)
    exact_windows = (20, 60, len(panel))
    outs = [transform_static_streaming(sub, panel, window=w) for w in exact_windows]
    for i in range(1, len(outs)):
        pd.testing.assert_frame_equal(outs[0], outs[i], check_exact=True)

    single = transform_static_streaming(sub, panel, window=1)
    gap = float((single - outs[0]).abs().max().max())
    assert gap <= 1e-15, f"W=1 与 W=20 的差异超出 ULP 级：{gap}"


def test_t018_3_missing_patterns(fitted, panel):
    """三类缺失：首行缺失 / 中段缺失 / 整列缺失，均与批量逐位一致。"""
    sub = _sub(fitted)

    head_nan = panel.copy()
    head_nan.iloc[:2, :5] = np.nan

    mid_nan = panel.copy()
    mid_nan.iloc[30:33, 10:14] = np.nan

    col_nan = panel.copy()
    col_nan.iloc[:, 0] = np.nan

    for frame in (head_nan, mid_nan, col_nan):
        batch = sub.transform(frame)
        stream = transform_static_streaming(sub, frame, window=7)
        pd.testing.assert_frame_equal(stream, batch, check_exact=True)


def test_t018_4_keep_intermediate_off(panel):
    """4a/4b：`keep_intermediate=False` 时 fit/transform 两侧均无中间副本。"""
    pipe = FactorProcessingPipelineV2(PipelineV2Config())
    pipe.fit(
        {'f1': panel},
        industry_data=_make_industry(panel),
        market_cap_data=_make_market_cap(panel),
        keep_intermediate=False,
    )
    sub = _sub(pipe)
    assert sub._intermediate_data == {}
    assert pipe.get_intermediate_data() == {}

    # 4a：直调子管线
    direct = type(sub)()
    direct.fit(panel, keep_intermediate=False)
    assert direct._intermediate_data == {}

    # 4b：缺省 True → 5 键齐全（键集与改前一致）
    pipe2 = FactorProcessingPipelineV2(PipelineV2Config())
    pipe2.fit(
        {'f1': panel},
        industry_data=_make_industry(panel),
        market_cap_data=_make_market_cap(panel),
    )
    keys = set(_sub(pipe2)._intermediate_data)
    assert keys == {'imputer', 'outlier', 'neutralize', 'transform', 'standardize'}


# --------------------------------------------------------------------------- #
# T018-5 / T018-6：不支持即失败、轴向前置、imputer 关闭
# --------------------------------------------------------------------------- #
def _stub(steps, is_fitted=True):
    return types.SimpleNamespace(is_fitted=is_fitted, steps=steps)


def test_t018_5_unsupported_raises(panel):
    """GARCH / 正交化 / dynamic / robust / 非 ffill_ts 五处均显式失败。"""
    garch_stub = _stub([('garch_whiten', object())])
    with pytest.raises(StreamingUnsupportedError, match='garch_whiten'):
        transform_static_streaming(garch_stub, panel, window=10)

    hooks_stub = types.SimpleNamespace(
        post_transform_hooks=[object()], factor_pipelines={})
    with pytest.raises(StreamingUnsupportedError, match='post_transform_hooks'):
        transform_pipeline_streaming(hooks_stub, {'f1': panel}, window=10)

    dyn_stub = _stub([('decouple', object())])
    with pytest.raises(StreamingUnsupportedError, match='decouple'):
        transform_static_streaming(dyn_stub, panel, window=10)

    robust_stub = _stub([('standardize',
                          ProcessingAdapter(process_type='standardization',
                                            method='robust'))])
    with pytest.raises(StreamingUnsupportedError, match='标准化方法不支持'):
        transform_static_streaming(robust_stub, panel, window=10)

    imputer_stub = _stub([('imputer', ImputerAdapter(strategy='median'))])
    with pytest.raises(StreamingUnsupportedError, match='插补策略不支持'):
        transform_static_streaming(imputer_stub, panel, window=10)

    not_fitted = _stub([], is_fitted=False)
    with pytest.raises(StreamingUnsupportedError, match='未 fit'):
        transform_static_streaming(not_fitted, panel, window=10)


def test_t018_6_axis_and_imputer_disabled(panel):
    """非单调 / 重复索引抛错；`imputer.enabled=False` 时与 identity 一致。"""
    shuffled = panel.iloc[np.r_[1, 0, 2:len(panel)]]
    with pytest.raises(StreamingUnsupportedError, match='单调递增'):
        list(iter_periods(shuffled, window=5))

    dup = pd.concat([panel, panel.iloc[[-1]]])
    with pytest.raises(StreamingUnsupportedError, match='重复标签'):
        list(iter_periods(dup, window=5))

    with pytest.raises(StreamingUnsupportedError, match='window'):
        list(iter_periods(panel, window=0))

    # imputer 关闭：流式不得做 ffill，结果须与批量（identity 插补）一致
    pipe = FactorProcessingPipelineV2(
        PipelineV2Config(module_enabled={'imputer': False}))
    pipe.fit(
        {'f1': panel},
        industry_data=_make_industry(panel),
        market_cap_data=_make_market_cap(panel),
    )
    sub = _sub(pipe)
    batch = sub.transform(panel)
    stream = transform_static_streaming(sub, panel, window=9)
    pd.testing.assert_frame_equal(stream, batch, check_exact=True)


# --------------------------------------------------------------------------- #
# T018-7 / T018-8 / T018-9：多因子、sink、dtype
# --------------------------------------------------------------------------- #
def test_t018_7_multi_factor(panel):
    """多因子编排：每因子逐位一致。"""
    panel2 = _make_panel(seed=13)
    pipe = FactorProcessingPipelineV2(PipelineV2Config())
    pipe.fit(
        {'f1': panel, 'f2': panel2},
        industry_data=_make_industry(panel),
        market_cap_data=_make_market_cap(panel),
    )
    reports = {}
    out = transform_pipeline_streaming(pipe, {'f1': panel, 'f2': panel2},
                                       window=15, reports=reports)
    for name, frame in (('f1', panel), ('f2', panel2)):
        batch = pipe.factor_pipelines[name]['static'].transform(frame)
        pd.testing.assert_frame_equal(out[name], batch, check_exact=True)
        assert reports[name].n_periods == int(np.ceil(len(frame) / 15))


def test_t018_8_sink_equivalence(fitted, panel):
    """sink 分块写与内存版逐位一致，且块数/行数守恒。"""
    sub = _sub(fitted)
    memory_out = transform_static_streaming(sub, panel, window=13)

    chunks = []

    def sink(_end_date, block):
        chunks.append(block)

    empty = transform_static_streaming(sub, panel, window=13, sink=sink)
    assert empty.empty
    joined = pd.concat(chunks, axis=0)
    pd.testing.assert_frame_equal(joined, memory_out, check_exact=True)
    assert len(chunks) == int(np.ceil(len(panel) / 13))


def test_t018_9_non_float64_input(fitted, panel):
    """非 float64 输入：先显式转换并记录，结果与「转换后批量」逐位一致。"""
    sub = _sub(fitted)
    panel32 = panel.astype(np.float32)
    rep = StreamingReport()
    stream = transform_static_streaming(sub, panel32, window=11, report=rep)
    assert rep.input_dtype_cast is True
    assert stream.to_numpy().dtype == np.float64

    batch = sub.transform(panel32.astype(np.float64))
    pd.testing.assert_frame_equal(stream, batch, check_exact=True)


# --------------------------------------------------------------------------- #
# T018-10 / T018-11 / T018-12：默认路径、版本、边界常量
# --------------------------------------------------------------------------- #
def test_t018_10_default_path_unchanged(fitted, panel):
    """默认路径：缺省 fit 的中间数据非空，且 transform 结果与流式一致。"""
    sub = _sub(fitted)
    assert set(sub._intermediate_data) == {
        'imputer', 'outlier', 'neutralize', 'transform', 'standardize'}
    batch = sub.transform(panel)
    stream = transform_static_streaming(sub, panel, window=25)
    pd.testing.assert_frame_equal(stream, batch, check_exact=True)


def test_t018_11_version_and_cache_pins():
    """版本一致性：包版本与 4 个源文件、pyproject 一致；缓存两处版本未动。"""
    import tomllib
    from pathlib import Path

    import factor_pipeline

    root = Path(__file__).resolve().parents[1]
    with open(root / 'pyproject.toml', 'rb') as fh:
        version = tomllib.load(fh)['project']['version']

    assert factor_pipeline.__version__ == version
    for rel in ('__init__.py', 'config_v2.py', 'reporting.py', 'CHANGELOG.md'):
        text = (root / rel).read_text(encoding='utf-8')
        assert version in text, f'{rel} 未同步到 {version}'

    from factor_pipeline.backtest.cache_manager import CODE_VERSION
    from factor_pipeline.backtest.factor_cache import FactorMatrixCache

    assert CODE_VERSION == 'v2.4.0-cache'
    src = inspect.getsource(FactorMatrixCache._make_key)
    assert "version='v1'" in src or 'version="v1"' in src


def test_t018_12_streaming_limits_fields():
    """StreamingLimits 六字段默认值与 DESIGN §6 一致。"""
    limits = StreamingLimits()
    assert limits.allowed_imputer == 'ffill_ts'
    assert limits.allowed_outlier == 'percentile'
    assert limits.allowed_transform == 'rank'
    assert limits.allowed_standardize == 'z_score'
    assert limits.allow_garch is False
    assert limits.allow_orthogonalization is False


def test_t018_13_ffill_carry_state_only_raw(panel):
    """FfillCarry 只存原始末值：首行缺失时不做中位数污染。"""
    imputer = ImputerAdapter(strategy='ffill_ts')
    imputer.fit(panel)
    carry = FfillCarry(imputer=imputer)

    first = panel.iloc[:5]
    carry.apply(first)
    carry.update(first)

    second = panel.iloc[5:10].copy()
    filled = carry.apply(second)
    batch = imputer._transform_ffill_ts(pd.concat([first, second]))
    pd.testing.assert_frame_equal(filled, batch.iloc[5:], check_exact=True)
    assert carry.last_valid is not None
    # 状态值必须来自原始面板（不得是 0 或中位数填充值）
    assert set(carry.last_valid.dropna().unique()).issubset(
        set(first.ffill().iloc[-1].dropna().unique()))
