# -*- coding: utf-8 -*-
"""P-043 S1 Little 输入契约与 N>80 护栏 — TDD 测试（T043-1 ~ T043-9）。

红→绿（DESIGN §9 / Step 4 R-1）：
  必红 = T043-1 / T043-5 / T043-7 / T043-9（未加护栏或未改 docstring 时失败）
  守护型绿 = T043-2 / T043-3 / T043-4 / T043-6 / T043-8

import 纪律（Step 6 F-2）：`_LITTLE_MAX_N` 以模块属性 `_md._LITTLE_MAX_N` 访问——
若顶部 from-import，改码前红阶段将 ImportError collection error，掩蔽守护型绿。
"""

import inspect
import warnings

import numpy as np
import pandas as pd
import pytest

from factor_pipeline.modules.factor_imputer.core import (
    missing_diagnoser as _md,
)
from factor_pipeline.modules.factor_imputer.core.missing_diagnoser import (
    MissingTypeDiagnoser,
)
from factor_pipeline.modules.endogeneity_check.core.missingness_checker import (
    MissingnessMechanismChecker,
)


def _panel(T=60, N=81, missing_rate=0.10, seed=2026):
    """AR(1) 面板（与 P-036/U-7 探针同 DGP），MCAR 掩码。"""
    rng = np.random.RandomState(seed)
    x = np.empty((T, N))
    x[0] = rng.randn(N)
    for t in range(1, T):
        x[t] = 0.95 * x[t - 1] + rng.randn(N) * 0.1
    mask = rng.random((T, N)) < missing_rate
    x[mask] = np.nan
    return x


def test_t043_1_n81_with_missing_not_testable():
    """T043-1：N=81 有缺失 → 五键契约 + RuntimeWarning。"""
    data = _panel(N=81)
    with pytest.warns(RuntimeWarning, match='Little MCAR skipped'):
        res = MissingTypeDiagnoser()._little_mcar_test(data)
    assert np.isnan(res['p_value'])
    assert np.isnan(res['statistic'])
    assert res['df'] == 0
    assert res['is_mcar'] is False
    expected = len(MissingTypeDiagnoser._group_by_missingness(data))
    assert res['patterns'] == expected


def test_t043_2_n80_still_testable():
    """T043-2：N=80 守护——p 有限、df>0、无护栏告警。"""
    data = _panel(N=80)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter('always')
        res = MissingTypeDiagnoser()._little_mcar_test(data)
    assert not any('Little MCAR skipped' in str(w.message) for w in caught)
    assert np.isfinite(res['p_value'])
    assert res['df'] > 0
    assert res['patterns'] > 1


def test_t043_3_n81_no_missing_trivial_mcar():
    """T043-3：N=81 无缺失 → n_missing==0 早退优先（p=1），不告警。"""
    data = _panel(N=81, missing_rate=0.0)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter('always')
        res = MissingTypeDiagnoser()._little_mcar_test(data)
    assert not caught
    assert res == {'statistic': 0.0, 'p_value': 1.0, 'df': 0,
                   'patterns': 1, 'is_mcar': True}


def test_t043_4_single_column_early_return():
    """T043-4：N=1 → N<2 早退（先于护栏）。"""
    data = _panel(T=20, N=1, missing_rate=0.2)
    res = MissingTypeDiagnoser()._little_mcar_test(data)
    assert np.isnan(res['p_value'])
    assert res['df'] == 0
    assert res['patterns'] == 0
    assert res['is_mcar'] is False


def test_t043_5_warning_message_contract():
    """T043-5：告警文案含 N 实际值、阈值 80 与 not_testable。"""
    data = _panel(N=81)
    with pytest.warns(RuntimeWarning) as record:
        MissingTypeDiagnoser()._little_mcar_test(data)
    msg = str(record[0].message)
    assert _md._LITTLE_MAX_N == 80
    assert 'N=81' in msg
    assert 'N<=80' in msg
    assert 'not_testable' in msg


def test_t043_6_n_le_80_numeric_baseline():
    """T043-6：N≤80 数值零漂移——改码前基线（out/p043_baseline.json）。"""
    rng = np.random.RandomState(2026)
    data = rng.multivariate_normal(np.zeros(10), np.eye(10), size=200)
    data[rng.rand(200, 10) < 0.10] = np.nan
    res = MissingTypeDiagnoser()._little_mcar_test(data)
    assert round(float(res['statistic']), 6) == 328.507626
    assert round(float(res['p_value']), 6) == 0.703939
    assert (int(res['df']), int(res['patterns'])) == (343, 44)
    assert res['is_mcar'] is True


def test_t043_7_s1_marks_not_testable():
    """T043-7：S1 包装 N=81 → not_testable + MAR/0.3（无 returns）。"""
    data = pd.DataFrame(_panel(N=81))
    with pytest.warns(RuntimeWarning):
        res = MissingnessMechanismChecker().diagnose(data)
    assert res['little_mcar_status'] == 'not_testable'
    assert np.isnan(res['little_mcar_pvalue'])
    assert res['missingness_mechanism'] != 'MCAR'
    assert res['mnar_risk_prior'] == pytest.approx(0.3)


def test_t043_8_patterns_count_matches_grouping():
    """T043-8：护栏分支 patterns 为真实计数，非 0/1 占位。"""
    data = _panel(T=40, N=95, missing_rate=0.05)
    with pytest.warns(RuntimeWarning):
        res = MissingTypeDiagnoser()._little_mcar_test(data)
    expected = len(MissingTypeDiagnoser._group_by_missingness(data))
    assert expected > 1
    assert res['patterns'] == expected


def test_t043_9_docstring_contract_synced():
    """T043-9：三处 docstring 契约机械断言（D5 同步门禁）。"""
    core = inspect.getdoc(MissingTypeDiagnoser._little_mcar_test)
    assert 'N<=80' in core
    assert '因子宽表' in core
    assert '不等于拒绝' in core

    diag = inspect.getdoc(MissingTypeDiagnoser.diagnose)
    assert '因子宽表' in diag
    assert '变量' in diag

    s1 = inspect.getdoc(MissingnessMechanismChecker.diagnose)
    assert 'not_testable' in s1
