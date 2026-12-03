# P-033 实施方案（IMPLEMENTATION）

---
id: p033-sign-gate-robustness-IMPLEMENTATION
type: implementation
version: 1.1
status: verified
date: 2026-12-01
depends: [p033-sign-gate-robustness-DESIGN, p033-sign-gate-robustness-RESEARCH]
upstream: null
---

> **Feature**: `modules/factor_health/__init__.py` 的 Premium 符号稳定性门——门统计对象由 raw β_t 改为平滑 λ̂，阈值继承 0.25/0.30，保持诊断键 / 词表 / 单参接口不变
> **创建日期**: 2026-12-01
> **Spec 步骤**: Step 5-6（v1.1 verified：Step 5 自查 PASS_WITH_NOTES（3×P3）+ Step 6 异构复核 PASS_WITH_FIXES（1×P2 / 2×P3 全部就地修复，见 §9.4）；Step 9 实施记录见 §9.5）
> **基于设计**: [DESIGN.md](./DESIGN.md)（v1.1 verified；D1-D9 / INV-1~10 / T033-1~14）
> **基于调研**: [RESEARCH.md](./RESEARCH.md)（v1.1 verified；F-1~F-10 + E-1~E-6 + J1-J6）
> **基线**: P-035 收口后全量 **2327 passed / 36 skipped / 0 failed**（1425.06 s，2026-12-01）；包版本 **3.11.5**
> **目标版本**: **3.11.6**（patch）
> **执行约束**: 运行时只改 `modules/factor_health/__init__.py`；新增 `tests/test_p033_sign_gate.py` 与证据脚本 `scripts/p033_label_snapshot.py`（不被包导入）；零新增运行时依赖；`_detect_decay` 保持单参；41 键 / 6 词表不变；不改 `_premium_sign_stats` 公式与阈值常量

---

## 1. 实施范围

| # | 改动 | 文件 / 位置 | 决策 |
|---|------|------------|------|
| 1 | `_detect_decay` 的 `mode='raw'`：门统计先对 `arr` 做同带宽平滑，统计改 λ̂；全 NaN 回退 raw；拟合仍用 raw β_t（D2 = 阈值常量零改动，落在本项不触碰 L33-L34 + §11.2 继承披露） | `modules/factor_health/__init__.py` L1292-L1311 | D1/D2/D3/D4/D7 |
| 2 | `diagnose`：`sign_stats` 数据源 `beta_raw` → `lambda_hat`（含全 NaN 回退） | 同文件 L901-L902 | D5 |
| 3 | `_detect_decay` docstring：写明 gate basis = λ̂、fit basis = raw | 同文件 L1271-L1279 | D6/D8 |
| 4 | `diagnose` docstring：`premium_sign_*` / `decay_sign_anchor` 语义注 | 同文件 L880-L885 | D6 |
| 5 | 新增 `tests/test_p033_sign_gate.py`（T033-1~12） | 新文件 | §4 |
| 6 | 新增 `scripts/p033_label_snapshot.py`（before/after/diff + legacy 保真） | 新文件 | §5 |
| 7 | 版本 3.11.5 → 3.11.6（6 锚点）+ CHANGELOG + 台账 | §11 | D9 |

**不做**：FM t / HAC 口径与 2.0/1.0 阈值；断点检测；衰减模型形式与 `half_life_threshold`；`legacy_abs` 语义；`_premium_sign_stats` 公式；新增诊断键；新增参数；新依赖。

---

## 2. 代码基线与锚点

| 对象 | 位置（改动前快照） | 现状 |
|------|------------------|------|
| 阈值常量 | L33-L34 | `SIGN_NONPOSITIVE_MAX = 0.25` / `SIGN_FLIP_MAX = 0.30`（**不改**） |
| `_premium_sign_stats` | L43-L71 | 纯函数；OR 判定（**不改**） |
| `PremiumEstimator._smooth_betas` | L204-L220 | 中心 Epanechnikov，边缘单边，窗口内 ≥3 有效点（**复用不改**） |
| `FactorHealthDiagnoser.__init__` | L823-L843 | `bandwidth=24`；L840 `PremiumEstimator(bandwidth=bandwidth)` 单一来源 |
| `diagnose` | L845-L959 | L894 `lambda_hat`；L895 `beta_raw`；L898 断点；L901 `td_result`；L902 `sign_stats = _premium_sign_stats(beta_raw)`；L906 `_classify` |
| `_classify_premium_health` | L1196-L1268 | L1243-L1244 `sign_stats=None → raw` 回退；L1267-L1268 `stable + unstable → suspect`（**不改**） |
| `_detect_decay` | L1271-L1345 | L1292-L1296 早退；L1298-L1306 raw 门 + 早退；L1308-L1311 拟合序列；L1331 lag |
| P-032 直接调用测试 | `tests/test_p032_premium_health.py` T03-T13 | L131-L204 / L276 / L287-L321；fixture `bandwidth=12`（L49） |
| layer3 单参替换点 | `tests/unit/test_layer3_factor_health.py` L756-L978 | 8 处 `monkeypatch.setattr(diag, '_detect_decay', ...)` |
| 版本锚点 | `__init__.py:58` / `config_v2.py:371` / `reporting.py:40` / `pyproject.toml:7` / `tests/test_fix3_version_unification.py:34` / `tests/test_backtest/verify_fix3_manual.py:21` | 3.11.5 |

> **行号纪律**：本表为**改动前**快照。本批只改方法体内若干行 + docstring 数行，行号位移 ≤ 5；Step 9 一律按唯一代码片段定位（如 `stats_sign = _premium_sign_stats(arr)`、`td_result = self._detect_decay(beta_raw)`），不按行号硬编码。

---

## 3. 逐项实现

### 3.1 `_detect_decay`：raw 门改 λ̂（D1/D3/D4/D7）

**改前**（L1292-L1311）：

```python
arr = np.asarray(y, dtype=float).ravel()
valid = np.isfinite(arr)
n_valid = int(valid.sum())
if n_valid < 30:
    return result

stats_sign = _premium_sign_stats(arr)
result.update(
    decay_sign_anchor=stats_sign['sign_anchor'],
    decay_sign_flip_rate=stats_sign['sign_flip_rate'],
    decay_nonpositive_share=stats_sign['nonpositive_share'],
    decay_sign_unstable=bool(stats_sign['sign_unstable']),
)
if mode == 'raw' and stats_sign['sign_unstable']:
    return result  # 符号不稳定 → 不判衰减 (half_life=None)

if mode == 'raw':
    series = stats_sign['sign_anchor'] * arr[valid]
else:
    series = np.abs(arr[valid])
```

**改后**：

```python
arr = np.asarray(y, dtype=float).ravel()
valid = np.isfinite(arr)
n_valid = int(valid.sum())
if n_valid < 30:
    return result

if mode == 'raw':
    # P-033 D1: 门统计在平滑 lambda_hat 上 (潜在均值), 非 raw beta_t
    gate = self.estimator._smooth_betas(arr)
    stats_sign = _premium_sign_stats(gate)
    if stats_sign['n_valid'] == 0:
        # 平滑异常退化 (全 NaN): 回退 raw, 不静默放行 (D7)
        stats_sign = _premium_sign_stats(arr)
else:
    stats_sign = _premium_sign_stats(arr)

result.update(
    decay_sign_anchor=stats_sign['sign_anchor'],
    decay_sign_flip_rate=stats_sign['sign_flip_rate'],
    decay_nonpositive_share=stats_sign['nonpositive_share'],
    decay_sign_unstable=bool(stats_sign['sign_unstable']),
)
if mode == 'raw' and stats_sign['sign_unstable']:
    return result  # 符号不稳定 → 不判衰减 (half_life=None)

if mode == 'raw':
    # P-033 D3: 拟合仍用 raw beta_t; anchor 来自 lambda_hat
    series = stats_sign['sign_anchor'] * arr[valid]
else:
    series = np.abs(arr[valid])
```

**实现要点**：

1. 平滑位置在 `n_valid < 30` 早退**之后**（T033-9：短样本 / 全 NaN 不调用 `_smooth_betas`）。
2. 仅 `mode='raw'` 平滑；`legacy_abs` 不调用（T033-7：monkeypatch 抛错仍正常返回）。
3. 回退条件为 `stats_sign['n_valid'] == 0`（λ̂ 全 NaN），回退后 anchor 也来自 raw——避免「门用 raw、anchor 用 λ̂」半混合。
4. `series` / `keep = series > 1e-12` / `n_used >= 10` / log 拟合 / NW1994 / 单侧 p / `half_life_threshold` **逐行不变**。
5. `decay_basis` 仍为 `mode`（`'raw'`），语义 = 拟合基准；docstring 另行说明（§3.3）。

### 3.2 `diagnose` 接线（D5）

**改前**（L900-L909）：

```python
        # Step 3: Decay detection on RAW betas (v3.11.4 / P-032 D1)
        td_result = self._detect_decay(beta_raw)
        sign_stats = _premium_sign_stats(beta_raw)
        fm_t = self._premium_fm_t(beta_raw)

        # Step 4: Premium health classification (raw β_t + HAC FM t, P-032 D4/D6)
        premium_health = self._classify_premium_health(
            beta_raw, bp_result, td_result,
            sign_stats=sign_stats, fm_t=fm_t,
        )
```

**改后**：

```python
        # Step 3: Sign stats on smoothed lambda_hat (P-033 D1/D5)
        sign_stats = _premium_sign_stats(lambda_hat)
        if sign_stats['n_valid'] == 0:
            sign_stats = _premium_sign_stats(beta_raw)

        # Step 4: Decay detection on RAW betas; gate inside on lambda_hat
        td_result = self._detect_decay(beta_raw)   # 单参, 不传 gate_series
        fm_t = self._premium_fm_t(beta_raw)

        # Step 5: Premium health classification (unchanged)
        premium_health = self._classify_premium_health(
            beta_raw, bp_result, td_result,
            sign_stats=sign_stats, fm_t=fm_t,
        )
```

**实现要点**：

1. `td_result = self._detect_decay(beta_raw)` **保持单位置参数**——9 处单参替换点（8 处 `monkeypatch.setattr` + p032 T12 实例属性赋值）继续生效。
2. `sign_stats` 在 `_detect_decay` 之前计算，仅为可读性；两者无数据依赖。
3. `_classify_premium_health` 调用不变；其 `sign_stats=None` raw 回退仍保留（直接调用兼容）。
4. 生产路径单源一致：`estimate()` 的 λ̂ 与 `_detect_decay` 内部 `_smooth_betas(beta_raw)` 同输入、同带宽（L840 单一来源）→ `premium_sign_*` 与 `decay_sign_*` 逐值相等（INV-7 / T033-5）。

### 3.3 docstring（D6/D8）

`_detect_decay` docstring（L1271-L1279）改为：

```python
def _detect_decay(self, y: np.ndarray, mode: str = 'raw') -> Dict:
    """Detect exponential decay in premium via log-linear fit.

    mode='raw'        : fit on raw β_t; sign gate on smoothed λ̂
                        (same Epanechnikov bandwidth as estimator); NW1994 lag.
    mode='legacy_abs' : fit on abs(y) with min(4, n//4); no smoothing,
                        no sign gate (legacy reproduction only).

    gate / anchor basis = smoothed λ̂ = _smooth_betas(y)  (mode='raw')
    fit basis           = raw β_t (mode='raw') / abs(y) (mode='legacy_abs')

    前视披露: λ̂ 为中心核平滑 (使用 t±h 信息), 属 smoothed state;
    进入决策链前须改单边 rolling (DESIGN U-2)。门状态依赖 bandwidth,
    换带宽需重新披露, 不得按标签选择带宽 (DESIGN D8)。

    模型: y_t = sign_anchor · β_t > 0, log(y_t) = log(A) - t/τ
    half_life = τ·ln2；H₀: β ≥ 0，H₁: β < 0（单侧）。
    """
```

`diagnose` docstring（L880-L885）在键说明后补一行：

```python
            premium_sign_flip_rate / premium_nonpositive_share /
            premium_sign_unstable : 溢价符号稳定性披露键 (v3.11.6 / P-033:
                门统计基准为平滑 λ̂; 阈值继承 P-032 raw 预注册值 0.25/0.30)
```

### 3.4 测试文件 `tests/test_p033_sign_gate.py`（T033-1~12）

```python
# -*- coding: utf-8 -*-
"""P-033: 符号门噪声稳健化 — T033-1~12 (v3.11.6).

门统计对象由 raw β_t 改为平滑 λ̂; 阈值 0.25/0.30 继承;
拟合基准仍为 raw β_t; legacy_abs 零变更.
"""
import numpy as np
import pandas as pd
import pytest

from factor_pipeline.modules.factor_health import (
    SIGN_FLIP_MAX,
    SIGN_NONPOSITIVE_MAX,
    FactorHealthDiagnoser,
    _premium_sign_stats,
)

NO_BP = {'has_breakpoint': False, 'breakpoint_confirmed': False,
         'breakpoint_gap_risk': False}

TD_KEYS = {'has_decay', 'half_life', 'decay_rate', 'decay_t_stat',
           'decay_p_value', 'decay_basis', 'decay_sign_anchor',
           'decay_sign_flip_rate', 'decay_nonpositive_share',
           'decay_sign_unstable', 'decay_hac_lag', 'decay_n_used'}


@pytest.fixture
def diag():
    return FactorHealthDiagnoser(bandwidth=12, alpha=0.05)


def _panel(seed=11, T=120, N=60):
    rng = np.random.RandomState(seed)
    dates = pd.date_range('2015-01-01', periods=T, freq='ME')
    stocks = [f'S{i:02d}' for i in range(N)]
    factor = pd.DataFrame(rng.randn(T, N), index=dates, columns=stocks)
    ret = pd.DataFrame(0.02 * factor.values + rng.randn(T, N) * 0.05,
                       index=dates, columns=stocks)
    return factor, ret


def test_t033_1_gate_basis_is_smoothed(diag):
    """raw 符号每期翻转, 平滑 λ̂ 稳定 → 门不触发."""
    T = 120
    y = 0.02 + 0.05 * np.tile([1.0, -1.0], T // 2)
    assert _premium_sign_stats(y)['sign_unstable'] is True
    td = diag._detect_decay(y)
    assert td['decay_sign_unstable'] is False
    assert td['decay_sign_anchor'] == 1


def test_t033_2_threshold_inheritance(diag):
    """常量不变; OR 结构不变 (nonpos 单独越线即触发)."""
    assert SIGN_NONPOSITIVE_MAX == 0.25
    assert SIGN_FLIP_MAX == 0.30
    y = np.concatenate([np.full(70, 0.01), np.full(40, -0.01),
                        np.full(10, 0.01)])
    s = _premium_sign_stats(y)
    assert s['nonpositive_share'] == pytest.approx(40.0 / 120.0)
    assert s['sign_flip_rate'] == pytest.approx(2.0 / 119.0)
    assert s['sign_unstable'] is True


def test_t033_3_p032_direct_call_compat(diag):
    """P-032 T04/T05/T06/T07/T13 语义保持 (bw=12)."""
    rng = np.random.RandomState(4)
    y = 0.05 * 0.97 ** np.arange(120) * np.exp(0.05 * rng.randn(120))
    td = diag._detect_decay(y)
    assert td['has_decay'] is True
    assert td['half_life'] == pytest.approx(22.76, abs=3.0)
    assert td['decay_sign_unstable'] is False

    rng = np.random.RandomState(5)
    y = -0.05 * 0.97 ** np.arange(120) * np.exp(0.05 * rng.randn(120))
    td = diag._detect_decay(y)
    assert td['decay_sign_anchor'] == -1
    assert td['has_decay'] is True

    rng = np.random.RandomState(6)
    y = rng.randn(120) * np.linspace(0.08, 0.01, 120)
    td = diag._detect_decay(y)
    assert td['decay_sign_unstable'] is True
    assert td['has_decay'] is False

    rng = np.random.RandomState(7)
    y = np.concatenate([0.03 + 0.005 * rng.randn(60),
                        -0.03 + 0.005 * rng.randn(60)])
    td = diag._detect_decay(y)
    assert td['decay_sign_unstable'] is True
    assert td['has_decay'] is False

    td = diag._detect_decay(np.zeros(60))
    assert td['decay_sign_unstable'] is True
    assert td['half_life'] is None


def test_t033_4_fit_basis_is_raw(diag):
    """decay_n_used 由 raw β_t 计算, 不是 λ̂ 正计数."""
    T = 120
    y = 0.02 + 0.05 * np.tile([1.0, -1.0], T // 2)
    td = diag._detect_decay(y)
    assert td['decay_sign_anchor'] == 1
    expected_raw = int(np.sum(np.asarray(y) > 1e-12))
    assert expected_raw == 60
    assert td['decay_n_used'] == expected_raw
    assert td['decay_n_used'] != int(np.isfinite(y).sum())   # 120


def test_t033_5_single_source_consistency(diag):
    """diagnose 的 premium_sign_* 与 _detect_decay 的 decay_sign_* 逐值一致."""
    factor, ret = _panel()
    res = diag.diagnose(factor, ret, return_type='static')
    td = diag._detect_decay(diag.estimator._beta_raw)
    assert res['premium_sign_flip_rate'] == td['decay_sign_flip_rate']
    assert res['premium_nonpositive_share'] == td['decay_nonpositive_share']
    assert res['premium_sign_unstable'] == td['decay_sign_unstable']


def test_t033_6_keys_unchanged(diag):
    factor, ret = _panel()
    res = diag.diagnose(factor, ret, return_type='static')
    assert len(res) == 41
    assert res['premium_health'] in ('ES', 'TD', 'ES+TD', 'stable',
                                     'suspect', 'insignificant')
    td = diag._detect_decay(diag.estimator._beta_raw)
    assert set(td) == TD_KEYS


def test_t033_7_legacy_abs_no_smoothing(diag, monkeypatch):
    """legacy_abs 不调用平滑; raw 调用 (证明平滑只在 raw)."""
    def _raise(*args, **kwargs):
        raise AssertionError('_smooth_betas must not be called')

    y = 0.05 * 0.97 ** np.arange(120)
    monkeypatch.setattr(diag.estimator, '_smooth_betas', _raise)
    legacy = diag._detect_decay(y, mode='legacy_abs')
    assert legacy['decay_basis'] == 'legacy_abs'
    assert legacy['has_decay'] is True
    with pytest.raises(AssertionError):
        diag._detect_decay(y)


def test_t033_8_smooth_all_nan_falls_back_raw(diag, monkeypatch):
    """平滑全 NaN → 门统计回退 raw, 不静默放行."""
    rng = np.random.RandomState(6)
    y = rng.randn(120) * np.linspace(0.08, 0.01, 120)
    monkeypatch.setattr(diag.estimator, '_smooth_betas',
                        lambda arr: np.full(len(arr), np.nan))
    td = diag._detect_decay(y)
    raw = _premium_sign_stats(y)
    assert td['decay_sign_flip_rate'] == pytest.approx(raw['sign_flip_rate'])
    assert td['decay_nonpositive_share'] == pytest.approx(
        raw['nonpositive_share'])
    assert td['decay_sign_unstable'] is raw['sign_unstable']
    assert td['has_decay'] is False


def test_t033_9_short_and_all_nan_early_exit(diag, monkeypatch):
    """n_valid<30 / 全 NaN 在平滑前早退."""
    def _raise(*args, **kwargs):
        raise AssertionError('_smooth_betas must not be called')

    monkeypatch.setattr(diag.estimator, '_smooth_betas', _raise)
    for y in (np.full(20, 0.01), np.full(60, np.nan)):
        td = diag._detect_decay(y)
        assert td['has_decay'] is False
        assert td['half_life'] is None
        assert td['decay_n_used'] == 0
        assert td['decay_sign_unstable'] is False


def test_t033_10_sign_switch_unstable_not_td(diag):
    """+0.03 → -0.03 阶跃: 符号不稳定, 不判 TD, 不判 stable."""
    rng = np.random.RandomState(10)
    y = np.concatenate([0.03 + 0.005 * rng.randn(60),
                        -0.03 + 0.005 * rng.randn(60)])
    td = diag._detect_decay(y)
    assert td['decay_sign_unstable'] is True
    assert td['has_decay'] is False
    assert td['half_life'] is None
    assert diag._classify_premium_health(y, NO_BP, td) != 'stable'


def test_t033_11_object_difference_stable_noisy(diag):
    """低信噪比: raw 门触发, λ̂ 门放行 (对象差异的正面用例)."""
    rng = np.random.RandomState(11)
    y = 0.02 + 0.03 * rng.randn(120)
    assert _premium_sign_stats(y)['sign_unstable'] is True
    td = diag._detect_decay(y)
    assert td['decay_sign_unstable'] is False
    assert td['decay_sign_anchor'] == 1


def test_t033_12_zero_and_constant(diag):
    """零序列 gate 触发; 非零常数不触发 (走拟合)."""
    td = diag._detect_decay(np.zeros(60))
    assert td['decay_sign_unstable'] is True
    assert td['half_life'] is None

    td = diag._detect_decay(np.full(60, 0.01))
    assert td['decay_sign_unstable'] is False
```

**测试映射**（DESIGN §10.3）：

| 用例 | 覆盖 D / INV | 关键读数（`out/p033_impl_probe.py`，2026-12-01） |
|------|-------------|------------------------------------------|
| T033-1 | D1 / INV-1 | raw flip=1.000 → unstable；λ̂ flip=0.000 → stable |
| T033-2 | D2 / INV-3 | nonpos=0.333 单独越线 → OR 成立；常量逐值 |
| T033-3 | D4/D7 / INV-4/5 | T04 half_life=22.7933；T05=22.7378 anchor=−1；T06 nonpos=0.35；T07 nonpos=0.50；T13 zeros nonpos=1.0 |
| T033-4 | D3 / INV-2 | `decay_n_used=60` vs n=120（λ̂ 全正） |
| T033-5 | D5 / INV-7 | 同一 λ̂ → 三组键逐值相等 |
| T033-6 | D6 / INV-6 | len=41；TD_KEYS 12 键 |
| T033-7 | D7 | legacy 不调用平滑；raw 调用 |
| T033-8 | D7 / INV-8 | 回退后统计 = raw 统计 |
| T033-9 | D7 / INV-8 | n=20 / 全 NaN → 12 键默认 |
| T033-10 | D1 / INV-1 | λ̂ nonpos=0.50 → unstable；classify=insignificant |
| T033-11 | D1 / INV-1 | raw flip=0.3529 → unstable；λ̂ flip=0.0 |
| T033-12 | D7 / INV-8 | zeros nonpos=1.0 触发；const 不触发 |

> T033-13（版本六锚点 + 版本测试 9 passed）与 T033-14（AST / 无 PEP 604 / `pyproject.toml` 仅版本行）为 Step 9 机械校验，不写入单测文件。

### 3.5 快照脚本 `scripts/p033_label_snapshot.py`

**目的**：真实 6 因子面板 before/after 标签 diff + 逐项归因 + legacy 保真（台账 ②）。

**复用**（与 P-032 同口径，不重写数据层）：

```python
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from verify_layer3_hac_real import (  # noqa: E402
    DATA_ROOT, load_market, build_eligible, month_end, cross_section_prep,
)
from p032_label_snapshot import build_factors, _jsonable  # noqa: E402  同一 6 因子构造 + JSON 序列化
```

**模式**：

```powershell
python scripts/p033_label_snapshot.py --mode before --output out/p033_label_before.json
python scripts/p033_label_snapshot.py --mode after  --output out/p033_label_after.json
python scripts/p033_label_snapshot.py --compare out/p033_label_before.json out/p033_label_after.json --output out/p033_label_diff.md
```

**记录字段**（每因子；中间变量取得语句见下）：

```python
# 改码前后通用（--mode before 时 _detect_decay 仍为 raw 门旧实现, 读数即改前口径）
res = diag.diagnose(f_p, r_p, return_type='static')
lam = res['lambda_hat']                       # diagnose 返回键 (L957)
beta = diag.estimator._beta_raw
raw_stats = _premium_sign_stats(beta)         # raw 门口径对照
lam_stats = _premium_sign_stats(lam)          # λ̂ 门口径对照
td_raw = diag._detect_decay(beta)             # 生产口径 (before=raw 门 / after=λ̂ 门)
legacy = diag._detect_decay(lam, mode='legacy_abs')   # legacy_abs 复现 (两模式都跑)

row = {
    'factor': name,
    'premium_health': res['premium_health'],
    'diagnosis': res['diagnosis'],
    'premium_sign_flip_rate': res['premium_sign_flip_rate'],
    'premium_nonpositive_share': res['premium_nonpositive_share'],
    'premium_sign_unstable': res['premium_sign_unstable'],
    'raw_sign_flip_rate': raw_stats['sign_flip_rate'],
    'raw_nonpositive_share': raw_stats['nonpositive_share'],
    'raw_sign_unstable': raw_stats['sign_unstable'],
    'lambda_sign_flip_rate': lam_stats['sign_flip_rate'],
    'lambda_nonpositive_share': lam_stats['nonpositive_share'],
    'lambda_sign_unstable': lam_stats['sign_unstable'],
    'decay_sign_anchor': td_raw['decay_sign_anchor'],
    'decay_sign_flip_rate': td_raw['decay_sign_flip_rate'],
    'decay_nonpositive_share': td_raw['decay_nonpositive_share'],
    'decay_sign_unstable': td_raw['decay_sign_unstable'],
    'has_decay': td_raw['has_decay'],
    'half_life': res['half_life'],
    'decay_p_value': td_raw['decay_p_value'],
    'decay_n_used': td_raw['decay_n_used'],
    'fm_t_stat': res['fm_t_stat'],
    'premium_mean': res['premium_mean'],
    'premium_std': res['premium_std'],
    'n_valid': int(np.isfinite(beta).sum()),
    'has_decay_legacy': bool(legacy['has_decay']),
    'half_life_legacy': _jsonable(legacy['half_life']),
}
```

**compare 输出**（`out/p033_label_diff.md`）：
1. 标签转移表（before `premium_health` × after `premium_health` 计数）；
2. 每因子 sign 统计 before/after + raw vs λ̂ 两套对照；
3. 门状态表（raw 门 / λ̂ 门 / after 实际）；
4. 逐项归因：`gate_basis`（门基准变化）/ `td`（TD 恢复或丢失）/ `fm_t` / `breakpoint` / `unexplained`；
5. **legacy 保真断言（复核 P2-1 勘误基线）**：`after.has_decay_legacy` 对照 **`out/p032_label_snapshot_before.json`** 的 `has_decay` 逐项相等、`half_life_legacy` 与其 `half_life` 相对差 ≤ 1e-9。
   - **不得**用 p033 自身 before 快照作 legacy 基线：p033 before 的 `has_decay` 是 **raw 门口径**（6/6 gate 早退 → 全 False），而 `has_decay_legacy`（λ̂ abs 拟合）在 P-032 读数中有 True（volatility_1m 等）→ 对照必失败。
   - p032 before 的 `has_decay` 字段语义 = 3.11.4 旧生产口径（`p032_label_snapshot.py` L104-L109：before 模式 `td_prod = diag._detect_decay(lam)`，即对 λ̂ 的 abs 拟合）≡ `legacy_abs` 复现目标；P-032 V-2 已验证 `after(legacy_abs) == p032_before`。
   - 不通过则先修再归因（沿用 p032 脚本 compare 纪律）。

---

## 4. 接口实施

| 接口 | 签名 | 变更 |
|------|------|------|
| `FactorHealthDiagnoser.diagnose` | `(factor, forward_returns, return_type='unknown', breakpoint_mode='single', m_max=5) -> Dict` | 不变（仅接线） |
| `FactorHealthDiagnoser._detect_decay` | `(y: np.ndarray, mode: str = 'raw') -> Dict` | **不变**（内部口径） |
| `FactorHealthDiagnoser._classify_premium_health` | `(premium_series, bp_result, td_result, sign_stats=None, fm_t=None) -> str` | 不变 |
| `_premium_sign_stats` | `(beta: np.ndarray) -> Dict[str, object]` | 不变 |
| `PremiumEstimator._smooth_betas` | `(beta_t: np.ndarray) -> np.ndarray` | 不变 |

**签名一致性**：与 DESIGN §4.1-§4.4 一致 ✅。生产调用点仅 `diagnose` → `_detect_decay` 一处，无新增参数。

---

## 5. 兼容性

| 兼容面 | 结论 | 证据 |
|--------|------|------|
| P-032 直接调用 T03-T13 | 语义保持 | T033-3 / 探针：T04 half_life=22.7933、T05=22.7378、T06/T07/T13 gate 触发 |
| 9 处单参替换点 | 保持 | 8 处 `monkeypatch.setattr`（layer3 L756-L978）+ p032 T12 实例属性赋值（L276） |
| `legacy_abs` 旧口径 | 逐值不变 | T033-7；快照 legacy 断言（has_decay 相等、half_life 相对差 ≤1e-9） |
| 41 键 / 6 词表 | 不变 | T033-6；不新增键 |
| Python 3.9 语法 | 不变 | 无 PEP 604 / `match`（T033-14 机械） |
| 依赖 | 零新增 | 仅 numpy / pandas / scipy / typing（模块 L23-L27） |
| 下游消费 | 键名不变，数值语义改为 λ̂ | CHANGELOG 行为影响段 + docstring 披露 |

---

## 6. 错误处理实施

| 错误场景（DESIGN §7） | 实现位置 | 测试 |
|----------------------|---------|------|
| `mode` 非法 → `ValueError` | L1280-L1281（不变） | p032 T08 既有 |
| `n_valid < 30` / 全 NaN → 12 键默认、不调用平滑 | L1292-L1296（早退在平滑前） | T033-9 |
| 零序列 → λ̂ 恒 0 → `nonpositive_share=1.0` → gate 触发 | `_detect_decay` gate 分支 | T033-12 |
| 非零常数 → λ̂ 恒常数 → gate 不触发 → 走拟合 | 同上 | T033-12 第二段 |
| `_smooth_betas` 全 NaN → 回退 raw 统计 | `stats_sign['n_valid']==0` 分支 | T033-8 |
| `diagnose` 的 λ̂ 全 NaN → `premium_sign_*` 回退 raw | `diagnose` 接线回退 | 代码审查（λ̂ 全 NaN 不构造 fixture） |
| `legacy_abs` 任何输入 → 不平滑、不走门 | `else` 分支 | T033-7 |
| 外部单参 monkeypatch | `diagnose` 单参调用 | p032 T12 既有 |

---

## 7. 不变式实施

| 不变式（DESIGN §8） | 实施位置 | 验证 |
|--------------------|---------|------|
| INV-1 门对象 = λ̂ | `_detect_decay` gate 分支 + `diagnose` L901 | T033-1 / T033-10 / T033-11 |
| INV-2 拟合 = `anchor × raw` | `series = stats_sign['sign_anchor'] * arr[valid]` | T033-4 |
| INV-3 阈值 0.25/0.30、OR | 常量未改、`_premium_sign_stats` 未改 | T033-2 |
| INV-4 单参接口 | 签名未改、`diagnose` 单位置参数 | p032 T12 + T033-7 |
| INV-5 legacy 保真 | `legacy_abs` 分支未改 | T033-7 + 快照机械断言 |
| INV-6 41 键 / 6 词表 | 输出 dict 未增删 | T033-6 |
| INV-7 单源一致 | 同 `bandwidth` / 同 `_smooth_betas` | T033-5 |
| INV-8 早退安全 | 早退在平滑前 + 全 NaN 回退 | T033-8 / T033-9 |
| INV-9 零新依赖 / Py3.9 | 不新增 import | T033-14 机械 |
| INV-10 职责不扩散 | diff 仅 `_detect_decay` + `diagnose` + docstring | Step 9 `git diff --stat` 审查 |

---

## 8. 测试策略

### 8.1 定向测试

```powershell
python -m pytest tests/test_p033_sign_gate.py -q
python -m pytest tests/test_p032_premium_health.py -q
python -m pytest tests/unit/test_layer3_factor_health.py -q
```

- 新增 **12** 用例（T033-1~12）；
- P-032 **30** 用例不改断言（T12 单参兼容继续覆盖）；
- layer3 **60** 用例不改断言（8 处单参 patch 继续覆盖）。

### 8.2 红→绿顺序

1. 先建 `tests/test_p033_sign_gate.py`；
2. 跑定向 → 预期 **4 红**：T033-1（raw 门触发 → td unstable=True≠False）、T033-4（raw 门触发早退 → `decay_n_used=0`≠60）、T033-7（第二段：改码前 raw 不调用 `_smooth_betas` → 不抛 `AssertionError` → `pytest.raises` 失败）、T033-11（raw unstable=True≠False）；
3. 其余 8 例改码前即绿（**守护型**，改码前后都必须绿）：T033-2（纯常量 / OR）、T033-3（现行为兼容）、T033-5（改码前 `premium_sign_*` 与 `decay_sign_*` 同为 raw 读数 → 相等）、T033-6（键数不变）、T033-8（改码前 `_detect_decay` 不调用 `_smooth_betas` → patch 无效 → td 恒等 raw 统计）、T033-9（早退）、T033-10（raw 门同样触发 → 同断言）、T033-12（raw 读数同）；若守护型在改码前意外变红，属基线漂移，先排查再实施；
4. 实施 §3.1-§3.3；
5. 重跑 → 12/12 绿。

### 8.3 全量回归

```powershell
python -m pytest tests -q
```

- 基线 **2327 passed / 36 skipped / 0 failed**（1425.06 s，v3.11.5）；
- 目标：**2339 passed / 36 skipped / 0 failed**（+12）；0 新增失败。

### 8.4 真实面板快照

见 §3.5；`before` 必须在改码前采集。

---

## 9. Step 5 自查与 Step 6 待复核

### 9.1 门禁核对

- [x] **依赖**：零新增；仅既有 numpy / pandas / scipy / typing。
- [x] **签名**：5 个接口签名全部不变（§4）。
- [x] **设计对齐**：D1/D2/D3/D4/D7 → §3.1（D2 = 常量零改动 + §11.2 披露）；D5 → §3.2；D6/D8 → §3.3；D9 → §11；测试矩阵 T033-1~12 → §3.4（T033-13/14 → §10 / §11 机械）。
- [x] **低效操作**：唯一新增开销为 `_detect_decay` 内一次 O(T·h) 平滑（DESIGN P3-2 已披露）；`diagnose` 路径重复平滑一次，T≤300 / h≤24 可忽略，Step 9 记性能读数。
- [x] **测试可实现性**：T033-1~12 关键断言已由 `out/p033_impl_probe.py` 在 `bw=12` 下实测（§3.4 表）。

### 9.2 探针读数（2026-12-01，只读）

```
T033-1  raw flip=1.0000 / nonpos=0.5000 → unstable;  λ̂ flip=0.0000 / nonpos=0.0000 → stable
T033-4  decay_n_used(raw)=60, n_valid=120
T033-10 λ̂ nonpos=0.5000 → unstable; has_decay=False; classify=insignificant
T033-11 seed=11 raw flip=0.3529 → unstable; λ̂ flip=0.0000 → stable
T033-12 zeros λ̂ nonpos=1.0000 → unstable; const 0.01 → stable
T033-3  T04 has_decay=True half_life=22.7933; T05 anchor=-1 half_life=22.7378;
        T06 λ̂ nonpos=0.3500; T07 λ̂ nonpos=0.5000
```

### 9.3 Step 5 自查发现（PASS_WITH_NOTES，3×P3；P3-3 与 DESIGN P3-2 同源）

| # | 级别 | 发现 | 处置 |
|---|------|------|------|
| P3-1 | P3 | `diagnose` 的 λ̂ 全 NaN 回退分支无独立单测（正常 `estimate` 不产生全 NaN λ̂） | 已列入 §6 代码审查项；若 Step 9 需要，可 monkeypatch `estimator.estimate` 返回全 NaN 补测（不扩 T033 编号） |
| P3-2 | P3 | `test_t033_5` 依赖 `diag.estimator._beta_raw` 私有属性 | 沿用 p032 / layer3 既有测试同口径（`est._beta_raw`），Step 9 不改 |
| P3-3 | P3 | 重复平滑开销（同 DESIGN P3-2） | §9.1 已披露；Step 9 记录 `diagnose` 耗时 |

### 9.4 Step 6 异构复核记录（2026-12-01，换模型 pass：GLM 独立基座对 DeepSeek 撰写的 v1.0）

- **结论**：**PASS_WITH_FIXES**（0×P1 / 1×P2 / 2×P3，全部就地修复 → 升 v1.1 verified）。
- **核对范围**：§2 锚点逐条命中（常量 L33-L34 / `_premium_sign_stats` L43-L71 / `_smooth_betas` L204-L220 / `__init__` L823-L843 / `diagnose` L894-L959 / `_classify` L1196-L1268 / `_detect_decay` L1271-L1345 / p032 测试 L131-L204·L276·L287-L321 + fixture L49 / layer3 8 处 L756-L978 / 版本六锚点 grep `3.11.5` 全命中）；§3.1 骨架 vs DESIGN §4.2、§3.2 骨架 vs DESIGN §4.3 逐行一致；§3.4 12 用例逐个推演断言可实现性（结合 `out/p033_impl_probe.py` 实测读数）；§3.5 快照字段与断言基线（对照 `p032_label_snapshot.py` L60-L155 源码）；§7 / §11 版本锚点与 CHANGELOG。
- **确认成立的关键声明**：
  1. §3.1 改后代码与 DESIGN §4.2 伪代码逐行一致（平滑在早退后、仅 raw 调用、`n_valid==0` 回退 raw 且 anchor 同源、拟合序列语句不变）。
  2. §3.2 接线与 DESIGN §4.3 一致；`_detect_decay(beta_raw)` 保持单位置参数 → 9 处单参替换点（8 `setattr` + T12 赋值）兼容；T12 交互复核：patch 后 `sign_stats` 仍真实计算 λ̂ 统计，T12 断言（anchor None / basis 'raw' / n_used 0 / len 41）全部保持。
  3. 12 用例断言逐个推演可实现：T033-1（交替序列 y 有 60 个负值，keep 后 n_used=60，但用例不断言 n_used/has_decay → 安全）；T033-2（nonpos=40/120、flip=2/119 手工复算成立，nonpos 单独越线证明 OR）；T033-3/4/10/11/12 有探针实证；T033-5（同输入同带宽 → 确定性逐位相等，合成面板 λ̂ 无 NaN）；T033-7（`_raise(*args, **kwargs)` 签名兼容实例属性 patch；legacy 全正序列确定 has_decay=True）；T033-8（`_premium_sign_stats` 返回 Python `bool` → `is` 断言成立）；T033-9/6 早退与键集推演成立（`TD_KEYS` 12 键与 L1283-L1290 逐一对齐）。
  4. 快照 import 链可行：p033 脚本先插 `F:\Coding` 再插 `scripts/` 目录 → `from p032_label_snapshot import build_factors` 及其内部 `from verify_layer3_hac_real import ...` 均可解析（脚本目录由 p033 脚本显式入 path）。
  5. §11.1 六锚点现值 `3.11.5` 已 grep 确认；§8.3 全量目标 2339 = 基线 2327 + 12。
- **发现与处置**（全部就地修复）：
  - **P2-1**（断言基线错误）：§3.5 legacy 保真断言写「与 before 快照 `has_decay` 逐项相等」——若按 p033 自身 before 执行则**必失败**：p033 before 的 `has_decay` 是 raw 门口径（6/6 gate 早退 → 全 False），而 `has_decay_legacy`（λ̂ abs 拟合）有 True（volatility_1m 等）。基线勘误为 **`out/p032_label_snapshot_before.json`**（其 `has_decay` = 3.11.4 旧生产口径，`p032_label_snapshot.py` L104-L109 源码确认；P-032 V-2 已验证 ≡ `legacy_abs`）。同步补 `legacy = diag._detect_decay(lam, mode='legacy_abs')` 取得语句（原缺）。
  - **P3-1**（红→绿预期不准）：原「预期 T033-1/4/5/8/11 红」——T033-5 改码前两套 sign 键同为 raw → 相等（绿）；T033-8 改码前 `_detect_decay` 不调用 `_smooth_betas` → patch 无效（绿）。修正为 **4 红（T033-1/4/7/11）+ 8 守护型绿（T033-2/3/5/6/8/9/10/12）**，并加「守护型意外变红 = 基线漂移，先排查」纪律。
  - **P3-2**（变量来源不完整）：§3.5 row 字段依赖的 `raw_stats` / `lam_stats` / `td_raw` / `legacy` 取得语句原文缺失 → 已并入 §3.5 改后代码块显式写明（与 P2-1 同一编辑）。
- **维持原判项**：§9.3 P3-1（λ̂ 全 NaN 回退无独立单测）与 P3-2（`_beta_raw` 私有属性沿用既有口径）维持；重复平滑开销披露维持。
- **Step 8 一致性复核注记（2026-12-01，GLM）**：§1 表 #7「§7」章节引用勘误 → §11（版本 / CHANGELOG / 台账实际位于 §11.1-11.3）；§1 表 #1 与 §9.1 补 D2 显式落点（常量零改动 + §11.2 继承披露）。版本号保持 v1.1。

### 9.5 Step 9 实施记录（2026-12-01）

- **before 快照**（3.11.5 未改码）：`out/p033_label_before.json` —— 6 因子 `suspect×5 + insignificant×1`；raw 门 6/6 `True`、λ̂ 门仅 high_52w `True`；`has_decay` 全 False（raw 门早退）。
- **TDD 红**：`tests/test_p033_sign_gate.py` 首跑 **4 failed / 8 passed** —— 红 = T033-1/4/7/11，与 Step 6 P3-1 修正后的预测完全一致；8 守护型用例改码前即绿。
- **实施**：§3.1 `_detect_decay` gate 分支 + §3.2 `diagnose` 接线 + §3.3 两处 docstring，逐行按 §3 骨架落码；`_premium_sign_stats` / `_smooth_betas` / `_classify_premium_health` 函数体零改动。
- **定向绿**：T033 **12 passed**；`tests/test_p032_premium_health.py` **30 passed**（断言未改）；`tests/unit/test_layer3_factor_health.py` **60 passed**（8 处单参 patch 未改）。
- **after 快照 + diff**：`out/p033_label_after.json` + `out/p033_label_diff.md` —— `stable×3（reversal_1w / amihud_1m / momentum_3m）+ TD×1（volatility_1m, half_life 49.85）+ suspect×1（momentum_1m, FM t=−1.893）+ insignificant×1（high_52w, λ̂ nonpositive 0.3973）`；归因 gate_basis×3 + td_recovered×1 + unchanged×2；**legacy 保真 PASS**（6/6 `has_decay` 与 p032 before 相等、half_life rel ≤1e-9）。
- **性能**：P-1 单次平滑 **5.896 ms**、P-2 diagnose 增量 **28.79% / 5.9 ms**、P-3 快照全链路 **9.65 s**；P-1/P-2 预算在 Step 9 实测后修订（D4 单参契约下重复平滑不可消除），CHANGELOG 已披露。
- **全量回归**：**2339 passed / 36 skipped / 0 failed**（1068.17 s；基线 2327 + 12）。首跑 78 ERROR 为并发 pytest 的 `pytest-of-Peng/pytest-N` tmpdir 编号冲突（本会话另起版本测试所致），非代码失败；干净重跑通过。
- **版本**：3.11.5 → **3.11.6** 六锚点 + CHANGELOG v3.11.6（行为影响 / 前视 / 性能披露）。

### 9.6 结论

- **Step 5 自查（2026-12-01）**：PASS_WITH_NOTES（3×P3 已注明，见 §9.3），无 P1/P2。
- **Step 6 异构复核（2026-12-01，换模型）**：PASS_WITH_FIXES（1×P2 / 2×P3 已修，见 §9.4）→ **v1.1 verified**。复核面：§2 锚点逐条命中；§3.1/§3.2 骨架与 DESIGN §4.2/§4.3 逐行一致；12 用例断言逐个推演可实现（T033-2 flip=2/119 与 nonpos=40/120 手工复算、T033-7 patch 签名、T033-8 bool `is` 断言、T12 交互）；快照 import 链（p033 → p032 → verify_layer3_hac_real 三级 path 解析）与 legacy 断言基线（`p032_label_snapshot.py` L104-L109 源码语义）；六锚点现值 3.11.5 / 基线 2327-36-0 / 全量目标 2339 / 零新增依赖 / 五个接口签名不变，均与 DESIGN 一致。

---

## 10. 实施步骤（Step 9 执行顺序）

1. **Before 快照**：新建 `scripts/p033_label_snapshot.py`，在未改模块时跑 `--mode before --output out/p033_label_before.json`（v3.11.5，raw 门）。
2. **TDD Red**：新建 `tests/test_p033_sign_gate.py`；跑定向，记录红用例集合。
3. **实施 §3.1-§3.3**：`_detect_decay` gate 分支 + `diagnose` 接线 + docstring。
4. **定向绿**：`pytest tests/test_p033_sign_gate.py tests/test_p032_premium_health.py tests/unit/test_layer3_factor_health.py -q`。
5. **After 快照**：`--mode after --output out/p033_label_after.json` → `--compare` → `out/p033_label_diff.md`；机械断言 legacy 保真。
6. **全量回归**：`pytest tests -q`，0 新增失败（目标 2339/36/0）。
7. **版本与台账**：3.11.5 → 3.11.6（6 锚点）+ CHANGELOG + PROGRESS P-033 行证据回填。

---

## 11. 版本与文档

### 11.1 版本 3.11.5 → 3.11.6（6 锚点）

| 锚点 | 位置 | 现值 | 目标 |
|------|------|------|------|
| 包版本 | `__init__.py:58` | `3.11.5` | `3.11.6` |
| 配置默认 | `config_v2.py:371` | `3.11.5` | `3.11.6` |
| 报告版本 | `reporting.py:40` | `3.11.5` | `3.11.6` |
| 构建版本 | `pyproject.toml:7` | `3.11.5` | `3.11.6` |
| 版本测试 | `tests/test_fix3_version_unification.py:34` | `3.11.5` | `3.11.6` |
| 手工验证 | `tests/test_backtest/verify_fix3_manual.py:21` | `3.11.5` | `3.11.6` |

### 11.2 CHANGELOG

```markdown
## v3.11.6 — 符号门噪声稳健化：门统计改平滑 λ̂（P-033）(已实施, 2026-12-01)

- `_detect_decay`（`mode='raw'`）的符号稳定性门统计对象由 raw β_t 改为
  同带宽 Epanechnikov 平滑 λ̂；阈值 0.25 / 0.30 继承 P-032 预注册值，未重标定。
- `diagnose` 的 `premium_sign_flip_rate` / `premium_nonpositive_share` /
  `premium_sign_unstable` 改报 λ̂ 基准，与 `decay_sign_*` 单源一致。
- `decay_basis='raw'` 仍表示「衰减拟合输入为 raw β_t」；anchor / 门来自 λ̂。
- `_detect_decay` 保持单参签名；`legacy_abs` 口径逐值不变；41 键 / 6 词表不变。
- 行为变更：真实 6 因子面板 `premium_health` 由 suspect×5 + insignificant×1
  变为 stable×3 + TD×1 + suspect×1 + insignificant×1（预期；见
  `out/p033_label_diff.md`）。
- 前视披露：λ̂ 为中心核平滑（使用 t±h 信息），属 smoothed state；
  若进入决策链改单边 rolling（U-2）。门状态依赖 bandwidth（U-5）。
- 无新增键 / 词表 / 依赖。
```

### 11.3 台账

- PROGRESS P-033 行：补 IMPLEMENTATION / CHECKLIST 链接、定向 / 全量读数、diff 读数；status → done（Step 10 后）。
- E-TODO 门禁：P-032 CHECKLIST §12.1 #1 映射到本批，Step 10 回填。

---

## 12. 风险与回退

| 风险 | 触发条件 | 回退 / 缓解 |
|------|---------|------------|
| λ̂ 门使真实标签变化被误读为 bug | before/after diff 出现 stable 恢复 | diff 逐项归因（gate_basis / td / fm_t / bp）；CHANGELOG 行为影响段 |
| 阈值迁移争议 | 复核或真实面板误判 | U-1：T1 继承已冻结；如推翻走 T2 标定（新增 λ̂ 专用常量，不改 P-032 常量） |
| 中心平滑前视 | 下游将 `premium_health` 入决策链 | U-2：改单边 rolling（C1b），本批仅披露 |
| 带宽敏感 | 换 `bandwidth` 默认值 | U-5：冻结证据链 bw=12、类默认 24；不按标签选带宽 |
| 重复平滑开销 | 大 T / 大 h 面板 | 实测披露；必要时 U-3 重开（raw + 新键）而非加参数 |
| P-032 测试断裂 | 直接调用 T04/T05 语义变化 | T033-3 已验；若仍断裂，先按 DESIGN §10.3 注记迁移并在 CHECKLIST 登记 |
| legacy 保真破坏 | 快照断言不等 | 立即回退 `legacy_abs` 改动（本批未改），先修再归因 |

**回退**：代码层回退 `_detect_decay` gate 分支与 `diagnose` 两行接线即可恢复 raw 门（单点可逆，Type-2）；无 schema / 数据迁移 / 新键。

---

**Review 签字**: _________ 日期: _________
