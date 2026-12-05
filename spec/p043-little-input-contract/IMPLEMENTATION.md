# P-043 实施方案 — S1 Little 输入契约与 N>80 护栏（IMPLEMENTATION）

---
id: p043-little-input-contract-IMPLEMENTATION
type: design
version: 1.1
status: verified
date: 2026-12-05
depends: [p043-little-input-contract-DESIGN, p043-little-input-contract-RESEARCH]
upstream: docs/PROGRESS.md P-043
---

> **Feature**: 在 `MissingTypeDiagnoser._little_mcar_test` 插入 `N>80` 工程护栏（五键不可检验契约 + `RuntimeWarning`），修正三处 docstring 契约；`N≤80` 与 J2 标定零变更；版本 3.13.1 → 3.13.2。
> **创建日期**: 2026-12-05
> **状态**: **verified**（Step 6 异构复核 PASS_WITH_FIXES：0×P1/**2×P2**/2×P3 就地修复，记录 §14；**Step 9 实施完成**：红 5F/4P（`out/p043_step9_red.log`，T043-8 因 pytest.warns 归入必红）→ 绿 9 passed 1.06 s（`out/p043_step9_green.log`）；定向 60 passed；J2 逐位不变；护栏 E2E 21.21 ms；版本八锚点 3.13.2）
> **Spec 步骤**: Step 5-6
> **基于设计**: [DESIGN.md](./DESIGN.md)（v1.1 verified；D1-D7 / INV-1~8 / T043-1~9）
> **基于调研**: [RESEARCH.md](./RESEARCH.md)（v1.1 verified）
> **批次档位**: **T1** ｜ **包版本**: 3.13.1 → **3.13.2**（patch）｜ **新依赖**: 0

---

## 1. 实施目标与范围

| # | 目标 | 落点 |
|---|---|---|
| 1 | 护栏：`N>80` 且有缺失 → 五键不可检验契约 + `RuntimeWarning` | `missing_diagnoser.py` |
| 2 | 常量：`_LITTLE_MAX_N = 80`（工程预算，非统计常数） | 同上（模块级） |
| 3 | 契约：三处 docstring 修正（列=变量 / 因子宽表 / not_testable 语义） | `missing_diagnoser.py` ×2 + `missingness_checker.py` ×1 |
| 4 | 测试：T043-1~9（5 红→绿 + 4 守护） | `tests/test_p043_little_contract.py` |
| 5 | 收口：版本 3.13.2 八锚点 + CHANGELOG | 见 §7 |

**不做**（DESIGN §5 / §1 职责外）：EM 算法优化、T×N 联合预算、S1 代码改动、`MissingImputationModule` 护栏、J2 脚本改动、Little 统计量/df/α 改动。

---

## 2. 改动清单（逐行锚点）

> 行号基于当前工作树（HEAD `d669295`，包版本 3.13.1）。

| # | 文件 | 符号 | 锚点 | 改动 |
|---|---|---|---|---|
| M-1 | `modules/factor_imputer/core/missing_diagnoser.py` | `_LITTLE_MAX_N` | L14（`from .base` 之后） | 新增模块常量 + 3 行注释 |
| M-2 | 同上 | `_little_mcar_test` | L359-365（`n_missing==0` 早退与 `_em_estimate` 之间） | 插入护栏分支（约 12 行） |
| M-3 | 同上 | `_little_mcar_test.__doc__` | L325-350 | 重写 Args/Returns（契约 + N<=80 + 不检验语义） |
| M-4 | 同上 | `diagnose.__doc__` | L30-42（「因子数据，行为时间，列为资产」在 L35-36） | 改「行=时间，列=变量（因子宽表）」+ 禁股票宽表 |
| M-5 | `modules/endogeneity_check/core/missingness_checker.py` | `diagnose.__doc__` | L35-49 | 补输入契约 + `not_testable → MAR/0.3` 披露 |
| M-6 | `tests/test_p043_little_contract.py` | 新增 | — | T043-1~9 全文（§5） |
| M-7 | 版本八锚点 + `CHANGELOG.md` | — | §7 | 3.13.1 → 3.13.2 |

**零改动确认**：`_em_estimate`（L400-478）、`_group_by_missingness`（L480-500）、`_detect_missing_mechanism`（L148-173）、`missingness_checker.py` 逻辑（L50-90）、`scripts/p036_size_calibration.py`。

---

## 3. 代码骨架

### 3.1 M-1 模块常量

插入位置：`from .base import ...`（L14）之后、`class MissingTypeDiagnoser`（L17）之前。

```python
# 精确 EM 的工程预算上限（列数），不是统计常数（P-043 RESEARCH F-6）：
# T=60 时 N=80 实测 ~1.0 s、N=110 起 11.6–18.8 s、N=120 194.9 s。
# 真实输入（股票宽表 242/500/5589 列）远超此值，必须走 not_testable。
_LITTLE_MAX_N = 80
```

### 3.2 M-2 护栏分支（before → after）

**Before**（L359-366）：

```python
        n_missing = int(np.isnan(data).sum())
        if n_missing == 0:
            # no missing: trivial MCAR (single complete pattern)
            return {'statistic': 0.0, 'p_value': 1.0, 'df': 0,
                    'patterns': 1, 'is_mcar': True}

        mu, sigma = self._em_estimate(data)
```

**After**：

```python
        n_missing = int(np.isnan(data).sum())
        if n_missing == 0:
            # no missing: trivial MCAR (single complete pattern)
            return {'statistic': 0.0, 'p_value': 1.0, 'df': 0,
                    'patterns': 1, 'is_mcar': True}

        if N > _LITTLE_MAX_N:
            # Engineering budget (P-043 D1/D2): exact EM is unusable above
            # this width, so disclose "not testable" instead of blocking.
            warnings.warn(
                f'Little MCAR skipped: N={N} exceeds exact-EM budget '
                f'(N<={_LITTLE_MAX_N}); mark not_testable instead of blocking.',
                RuntimeWarning,
            )
            return {
                'statistic': float('nan'),
                'p_value': float('nan'),
                'df': 0,
                'patterns': len(self._group_by_missingness(data)),
                'is_mcar': False,
            }

        mu, sigma = self._em_estimate(data)
```

要点：
- `N > _LITTLE_MAX_N` 位于 `n_missing == 0` 之后（INV-2）；
- `_group_by_missingness` 为 `@staticmethod`（L480-481），`self.` 调用合法；
- 五键与 N<2 / `total_df<1` 分支同形（INV-3）；
- 不抛异常（INV-4）。

### 3.3 M-3 `_little_mcar_test` docstring（目标全文）

```python
        """Little (1988) MCAR test: exact-EM chi-squared.

        Little, R. J. A. (1988). "A Test of Missing Completely at Random
        for Multivariate Data with Missing Values."
        JASA, 83(404), 1198-1202.

        Algorithm (N <= 80):
        1. Exact EM estimation of mu_hat, Sigma_hat.
        2. Group observations by missingness pattern.
        3. d2_g = n_g * (ybar_g - mu_g)' Sigma_tilde_g^-1 (ybar_g - mu_g),
           Sigma_tilde = n/(n-1) * Sigma_hat (Li 2013, eq. 7).
        4. d2 = sum_g d2_g ~ chi2(df), df = sum_j p_j - p (singletons included).

        Input contract: rows = time, columns = variables (factors). Callers
        (S1) must pass a factor-wide panel (T, N_factors); do NOT pass a
        stock-wide panel (T, N_stocks) -- Little requires the columns to be
        approximately multivariate normal, which stock cross-sections are not.

        Engineering budget: exact EM is practical for N<=80 only. When
        N > 80 and missing values exist, the test is NOT run: returns
        statistic=NaN, p_value=NaN, df=0, patterns=<actual count>,
        is_mcar=False, and emits a RuntimeWarning. is_mcar=False means
        "MCAR could not be established" (including not testable); it is
        NOT a rejection of MCAR.

        工程预算（中文契约句，T043-9 机械断言锚，Step 6 F-1 补）：精确 EM
        仅适用于 N<=80；S1 只接受因子宽表 `(T, N_factors)`，不得传股票宽表；
        `N>80` 且有缺失时返回不可检验契约并告警；`is_mcar=False` 表示未能
        判定 MCAR（含不可检验），不等于拒绝 MCAR。

        Args:
            data: (T, N) numpy array with NaN for missing values.

        Returns:
            dict with 'statistic', 'p_value', 'df', 'patterns', 'is_mcar'
        """
```

### 3.4 M-4 `diagnose` docstring（L34-42 目标）

```python
        Parameters:
        -----------
        data : pd.DataFrame
            因子数据，行 = 时间，列 = 变量（因子宽表 `(T, N_factors)`）。
            不得传股票宽表 `(T, N_stocks)`：Little (1988) 要求变量近似
            多元正态，且 N>80 超出精确 EM 预算（此时返回不可检验契约）。

        Returns:
        --------
        diagnosis : Dict[str, Any]
            完整的诊断结果（`mechanism_analysis['mcar_test']` 含 N>80 的
            not-testable 契约与 RuntimeWarning）。
```

### 3.5 M-5 S1 docstring 追加（L48 后）

```python
        输入契约：`raw_factor_with_missing` 应为因子宽表 `(T, N_factors)`。
        N>80 且有缺失时 Little 检验不执行（精确 EM 工程预算）：
        `little_mcar_status='not_testable'`、`little_mcar_pvalue=NaN`；
        无 returns 相关时 `missingness_mechanism='MAR'`、
        `mnar_risk_prior=0.3`（既有回退链，本批不改代码）。
```

---

## 4. 接口契约（实施后）

| 输入 | `statistic` | `p_value` | `df` | `patterns` | `is_mcar` | 告警 |
|---|---|---|---|---|---|---|
| `N<2` | NaN | NaN | 0 | 0 | False | 无 |
| `N>80` 无缺失 | 0.0 | 1.0 | 0 | 1 | True | 无 |
| `N>80` 有缺失 | NaN | NaN | 0 | 实际模式数 | False | `RuntimeWarning` |
| `N≤80` 有缺失（正常） | d² | `chi2.sf` | Σp_j−p | 实际模式数 | `p>0.05` | 无 |
| `N≤80` 奇异全删 | NaN | NaN | 0 | 实际模式数 | False | 无 |

签名、返回类型、S1 返回键均不变。

---

## 5. 测试文件全文（`tests/test_p043_little_contract.py`）

```python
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
```

---

## 6. 红→绿预期（Step 9 执行前预登记）

| # | 改码前 | 改码后 | 类型 |
|---|---|---|---|
| T043-1 | **红**：`p_value=1.0` 有限（N=81 走 EM，~1 s） | 绿 | 必红 |
| T043-2 | 绿：N=80 正常 | 绿 | 守护 |
| T043-3 | 绿：早退既有 | 绿 | 守护 |
| T043-4 | 绿：N<2 既有 | 绿 | 守护 |
| T043-5 | **红**：无 RuntimeWarning | 绿 | 必红 |
| T043-6 | 绿：基线取自改码前 | 绿 | 守护（零漂移） |
| T043-7 | **红**：`status='tested'`、mechanism='MCAR' | 绿 | 必红 |
| T043-8 | **红**：`pytest.warns` 包裹，改码前无告警（N=95 EM ~1 s） | 绿 | 必红（Step 9 实测校正） |
| T043-9 | **红**：docstring 无 `N<=80`/`因子宽表` | 绿 | 必红 |

**红日志**：`out/p043_step9_red.log`（**实测 5 failed / 4 passed**：T043-1/5/7/8/9 红，T043-2/3/4/6 绿）；**绿日志**：`out/p043_step9_green.log`（9 passed, 1.06 s）。

---

## 7. 版本八锚点与 CHANGELOG

| # | 位置 | 现值 | 改后 |
|---|---|---|---|
| 1 | `pyproject.toml` L7 | `version = "3.13.1"` | `"3.13.2"` |
| 2 | `__init__.py` L58 | `__version__ = "3.13.1"` | `"3.13.2"` |
| 3 | `config_v2.py` L371 | `default="3.13.1"` | `"3.13.2"` |
| 4 | `reporting.py` L40 | `pipeline_version: str = "3.13.1"` | `"3.13.2"` |
| 5 | `README.md` L44-48 | `v3.13.1` 区块 | 新增 `v3.13.2` 区块 |
| 6 | `CHANGELOG.md` L3 | v3.13.1 条目 | 顶部插入 v3.13.2 |
| 7 | `tests/test_fix3_version_unification.py` L35 | `EXPECTED_VERSION = "3.13.1"` | `"3.13.2"` |
| 8 | `tests/test_backtest/verify_fix3_manual.py` L21 | `EXPECTED_VERSION = "3.13.1"` | `"3.13.2"` |

**CHANGELOG 草稿**：

```markdown
## v3.13.2 — S1 Little 输入契约与 N>80 护栏（P-043）(已实施, 2026-12-05)

### 行为变更
- `MissingTypeDiagnoser._little_mcar_test`：`N > 80` 且存在缺失时不再执行精确 EM，
  返回不可检验契约（`statistic`/`p_value`=NaN、`df=0`、`patterns`=实际模式数、
  `is_mcar=False`）并发出 `RuntimeWarning`。`N<=80` 路径逐位不变。
- S1 `MissingnessMechanismChecker`：上述情形 `little_mcar_status='not_testable'`、
  `little_mcar_pvalue=NaN`；无 returns 相关时 `missingness_mechanism='MAR'`、
  `mnar_risk_prior=0.3`（既有回退链，本批未改代码）。

### 文档
- 三处 docstring 明确「行=时间，列=变量（因子宽表）」，禁止股票宽表；
  注明 80 为精确 EM 工程预算（非统计常数），`is_mcar=False` 不等于拒绝 MCAR。

### 性能
- N>80 有缺失：从 11.6 s–>25 min → <50 ms（含 patterns 计数，242×5589 实测 21.5 ms）。
```

---

## 8. 回退点

| 回退 | 操作 | 影响 |
|---|---|---|
| R-1 行为回退 | 删除 `_LITTLE_MAX_N` + 护栏分支 | 完全回到 3.13.1；docstring 可保留 |
| R-2 版本回退 | 八锚点反向改 + 删 CHANGELOG 条目 | 版本号一致 |
| R-3 告警降噪 | 删除 `warnings.warn` 3 行（保留契约） | 行为不变，仅静默 |

---

## 9. 低效排除（明确不做）

| 候选 | 不做的理由 |
|---|---|
| Cholesky 复用 / 模式聚合 / 降维 | 改变检验口径，须重跑 J2 标定；N>80 已是「不检验」 |
| T×N 联合预算/动态阈值 | 实测 T 近似线性，N≤80 最坏 3.45 s；引入复杂度无收益（U-2） |
| S1 代码改造（短路 `diagnose()` 其余分析） | 属 P-045 M-13；本批保持单变更面 |
| `MissingImputationModule` 同批加护栏 | 无生产调用方（U-5） |
| 全局 `filterwarnings` 忽略 RuntimeWarning | 淹没真实告警；仅测试内局部捕获 |
| 新增配置项/开关 | 护栏是契约不是特性，无常驻开关 |

---

## 10. INV 映射

| INV | 实施/测试锚点 |
|---|---|
| INV-1 零漂移 | M-2 不改 N≤80 路径；T043-2 / T043-4 / T043-6 |
| INV-2 早退优先 | 护栏置于 L363 之后；T043-3 |
| INV-3 护栏契约 | §3.2 返回 dict；T043-1 / T043-8 |
| INV-4 不阻塞 | 仅 `warnings.warn`；T043-1（无异常） |
| INV-5 口径冻结 | `_em_estimate` / df / α 零改动（§2 零改动确认） |
| INV-6 J2 冻结 | 脚本零改动；Step 9 复跑 `calibrate_little` 段读数比对 |
| INV-7 单一真值源 | 常量与分支仅在 `missing_diagnoser.py`；grep 断言 |
| INV-8 可回滚 | §8 R-1 三行删除 |

---

## 11. 性能预算与验证

| 项 | 预算 | 验证 |
|---|---|---|
| 护栏分支（patterns 计数） | ≤50 ms @242×5589 | Step 9 以独立验证写 `out/p043_group_verify.json`（实测 21.5 ms）；**禁止复跑 `out/p043_probe.py`**——会覆盖 Step 1 冻结工件（Step 6 F-3） |
| N>80 有缺失 E2E | <0.1 s（含 patterns） | T043-1/7 运行时长（pytest `--durations=5`） |
| N≤80 路径 | 0 增量 | T043-6 数值逐位 + 全量回归 |

---

## 12. Step 5 自查（PASS_WITH_NOTES）

| # | 发现 | 处置 |
|---|---|---|
| N-1 | T043-6 采用**字面基线值**（`round(...,6)`）而非动态对照；numpy/BLAS 升级可能导致末位漂移 | 保留字面量（零漂移的最强机械证据）；若未来漂移，更新基线并记录 CHANGELOG（触发器：全量回归该用例红且统计量差异 <1e-6） |
| N-2 | T043-3 用 dict 全等断言锁定五键；未来新增返回键会红 | 期望的契约锁定；新增键须同步 DESIGN §4.3 与本用例（属显式接口变更） |
| N-3 | T043-1/5/7/8 各触发一次 RuntimeWarning，pytest 汇总会多 4 条 warning | 可接受；不引入全局忽略，保持告警可见性 |

**自查结论**：覆盖 DESIGN D1-D7 / INV-1~8 / T043-1~9；测试全文可 py_compile；无 P1/P2 缺口。待 Step 6 异构复核。

---

## 13. Step 9 执行清单（供后续步骤直接照做）

1. **红**：新建 `tests/test_p043_little_contract.py`（§5 原文）→ `pytest tests/test_p043_little_contract.py -q` → **实测 5 failed / 4 passed** → 存 `out/p043_step9_red.log`。
2. **改码**：M-1/M-2/M-3/M-4/M-5（§3）。
3. **绿**：同命令 → 预期 `9 passed` → 存 `out/p043_step9_green.log`。
4. **定向回归**：`pytest tests/test_endogeneity_check/test_endogeneity.py tests/test_p036_statistical_caliber.py tests/unit/test_fix_p0_little_mcar.py -q` → 全绿。
5. **J2 复跑**：`python scripts/p036_size_calibration.py`（或仅 `calibrate_little` 段）→ Little size 与 df 读数与 P-036 记录一致。
6. **版本**：§7 八锚点 + CHANGELOG。
7. **全量**：`pytest -q` → 0 failed（基线 2420 passed / 36 skipped；本批 +9 → 预期 2429）。

---

## 14. Step 6 异构复核记录（2026-12-05，RULE-5）

> **异构声明**：本文件 v1.0 由 DeepSeek-V4.1-Flash 会话撰写；本复核由 GLM-5.3-Flash 会话执行 → 异构成立。

**复核方式**：① 行锚点逐个回查（M-1 L14/L17、M-2 L359-365、M-3 L325-350、M-4 L30-42、M-5 L35-49、八锚点 8 处）；② T043-6 基线复现推演（probe 与测试的 RandomState 调用序列逐字一致：multivariate_normal → rand）；③ 测试全文走查（imports / 断言 / 红绿可达性逐例推演）；④ 护栏分支代码审计（`warnings` L7 既有、@staticmethod 经 self 合法、f-string 常量可见）；⑤ 红阶段执行顺序推演（§13 步骤 1 先建测试）。

**结论：PASS_WITH_FIXES**——0×P1 / **2×P2** / 2×P3，全部就地修复。

| # | 级别 | 发现 | 处置 |
|---|---|---|---|
| F-1 | **P2** | T043-9 断言中文关键词（`因子宽表`/`不等于拒绝`），但 §3.3 docstring 草稿全英文——**照文实施后绿态不可达**（T043-9 永红） | §3.3 补中文契约句（含三个断言锚），标注 Step 6 F-1 |
| F-2 | **P2** | 测试顶部 `from ... import _LITTLE_MAX_N`：改码前常量不存在 → 红阶段 collection error（ImportError），与预登记「4 failed / 5 passed」矛盾，且掩蔽守护型绿的验证价值（P-041 红日志同病先例） | 改为模块级 `import missing_diagnoser as _md` + 测试内属性访问；import 纪律写入测试 docstring；红态 4F/5P 预登记恢复成立 |
| F-3 | P3 | §11 原验证规程「复跑 `out/p043_probe.py`」会覆盖 Step 1 冻结工件（同脚本固定 OUT 路径），违反工件冻结纪律（P-036 FOLLOWUP R-6 先例） | 改为独立验证写 `out/p043_group_verify.json`；显式禁止复跑 probe |
| F-4 | P3 | T043-8 红态跑 N=95 精确 EM ~1 s（守护型用例的红阶段耗时未披露） | §6 表注记；与 §10 预算一致 |

**机械读数**：锚点 13/13 命中；T043-6 DGP 与 `out/p043_baseline.json` 生成脚本逐字一致（同 seed=2026 同调用序）；红绿推演 9/9（修复后 4F/5P 成立）；护栏分支与 DESIGN D2/D3 逐行一致；八锚点 8/8。

**复核后一致性**：IMPLEMENTATION v1.1 ↔ DESIGN v1.1（D1-D7/INV-1~8/T043-1~9 全映射）↔ RESEARCH v1.1 ↔ PROGRESS P-043 行同步；§13 执行清单顺序可照做（红→改码→绿→定向→J2→版本→全量 2429）。

---

**Review 签字**: AI 复核（GLM-5.3-Flash，异构 pass） 日期: 2026-12-05
