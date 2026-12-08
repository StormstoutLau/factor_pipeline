# 实施文档：P-037 E9 三通道分解检验口径与滚动窗口

---
id: p037-e9-three-channel-caliber-IMPLEMENTATION
type: design
version: 1.2
status: verified
date: 2026-12-08
depends: [p037-e9-three-channel-caliber-DESIGN, p037-e9-three-channel-caliber-RESEARCH]
upstream: null
---

> **Feature**：`ThreeChannelDecomposition` 默认 White 型异方差检验（三通道 + 平方/交叉项，LM+F）、显式 `bp_trend`/`none`、接通 `min_observations`、新增 `rolling_decompose`（window/expanding）、负 σ 日志 abs；版本 **3.17.1**。
> **状态**：verified（v1.2，2026-12-08：Step 9 TDD 实施完成——红 15F/1P → 绿 16P；全量 2538/36/0；记录 §9；v1.1 为 Step 6 独立复核 PASS_WITH_FIXES——1×P1 / 3×P3，S6-1~S6-3 已订正，记录 §8）
> **基于设计**：[DESIGN.md](./DESIGN.md)（v1.1 verified）
> **基于调研**：[RESEARCH.md](./RESEARCH.md)（v1.1 verified）
> **基线**：v3.17.0，全量 **2522 passed / 36 skipped / 0 failed**（`out/p042d_step9_full.log`）；E9 既有 **12 passed / 1 warning**

---

## 1. 实施目标与前置

### 1.1 目标

1. `__init__` 追加 `window` / `expanding`（只增不改），三参数校验（方法名 / `min_observations>=3` / `window>=min_observations`）。
2. `test_heteroskedasticity` 实现 `'white'`（默认）/ `'bp_trend'` / `'none'`，返回 12 键 + `status` 四态；异常不再静默 `p=1.0`。
3. `_trend` 改为方法并使用 `self.min_observations`；`classify_divergence_pattern` 不足门槛返回 `insufficient_data`。
4. 新增 `rolling_decompose`（逐窗 records + summary）；`decompose` 9 键契约不变。
5. `log_sigma_factor/log_sigma_R` 取 abs；负 σ 输入不再全 NaN。
6. 新增 `tests/test_backtest/test_p037_e9_three_channel_caliber.py`（T037-1~16，红 15 / 守护 1）。
7. 版本 **3.17.1**：11 pin + P-042d 守卫（test_07/test_09）+ test_p042a L250 文案；README/CHANGELOG/DEV_PROGRESS/PROGRESS 同步。
8. 全量 `python -m pytest` = **2538 passed / 36 skipped / 0 failed**；`ruff check .` 绿。

### 1.2 前置

| 项 | 值 |
|---|---|
| 基线 | v3.17.0，2522/36/0；E9 定向 12 passed / 1 warning |
| 工具 venv | `out/p042b_toolvenv`（ruff 0.17.6 / mypy 2.4.1） |
| 测试入口 | `python -m pytest` |
| 依赖 | 零新增；statsmodels 0.14.6（lock）/ 0.14.4（本机）两参数 `het_white` |
| 生产调用方 | E9 无（`pipelines_v2.py` 0 引用）；默认数值路径零变更 |

### 1.3 低效排除（Step 5 必填）

| 低效操作 | 排除理由 | 替代 |
|---|---|---|
| 全量重跑 E9 notebook | 手动、耗时长 | 定向 pytest + 小样本探针 |
| 逐窗 White | 小窗口 df 不足、多重检验未校正 | 仅全样本 White |
| 手写 White 辅助回归 | 重复 statsmodels 官方实现 | `het_white` |
| 为滚动引入 `RollingOLS` | E9 不估计 OLS 系数 | 自算窗口切片 |
| 改 `_compute_channel_series` 定义 | 超出 P-037 范围 | 保持现状 |
| 全仓 `ruff format` / 新门禁 | P-042d 已完成 | 仅定向 ruff check |
| 删除 `bp_trend` 旧实现 | 需兼容回退路径 | 显式保留 + `test='bp_trend'` |

## 2. 逐项改动（I-1~I-10）

### I-1 模块/类 docstring（`backtest/three_channel_decomposition.py` L1-55）

- 模块 docstring L20 与类 docstring L54 的 `异方差检验: White (1980)` 改为：
  `异方差检验: White 型辅助回归（默认，ê² 对三通道 + 平方/交叉项）/ BP 趋势检验（opt-in，ê² 对 t, t²）`。
- 类 docstring 追加 H₀ 边界一句：`White 型检验作用于固定系数恒等式残差，不宣称是估计回归的 White 检验。`

### I-2 `__init__`（L65-77）

```python
def __init__(
    self,
    enable: bool = False,
    heteroskedasticity_test: str = 'white',
    min_observations: int = 60,
    window: Optional[int] = None,
    expanding: bool = False,
):
    if heteroskedasticity_test not in {'white', 'bp_trend', 'none'}:
        raise ValueError(
            f"heteroskedasticity_test 必须是 'white'/'bp_trend'/'none'，收到 {heteroskedasticity_test!r}"
        )
    if min_observations < 3:
        raise ValueError(f"min_observations 必须 >= 3，收到 {min_observations}")
    if window is not None and window < min_observations:
        raise ValueError(
            f"window({window}) 必须 >= min_observations({min_observations})"
        )
    self.enable = enable
    self.heteroskedasticity_test = heteroskedasticity_test
    self.min_observations = min_observations
    self.window = window
    self.expanding = expanding
    self._factor_returns: Optional[Dict[str, pd.DataFrame]] = None
    self._fwd_returns: Optional[pd.DataFrame] = None
    self._regime_labels: Optional[np.ndarray] = None
    self._decomposition_results: Dict[str, Dict] = {}
    self._rolling_results: Dict[str, pd.DataFrame] = {}
```

### I-3 私有 helper 与 `classify_divergence_pattern`（L211-298）

**I-3a `_trend` 改为方法**（原嵌套函数 L243-257）：

```python
def _trend(self, s: pd.Series) -> float:
    """归一化趋势: slope / detrended_residual_std（低于 min_observations 返回 0）。"""
    if len(s) < self.min_observations:
        return 0.0
    x = np.arange(len(s))
    values = s.values
    slope, intercept = np.polyfit(x, values, 1)
    residuals = values - (slope * x + intercept)
    residual_std = float(np.std(residuals))
    if residual_std < 1e-10:
        return 0.0
    return float(slope / residual_std)
```

**I-3b `_classify_trends`**（抽取原 L268-285 逻辑，行为不变）：

```python
def _classify_trends(
    self, r_norm: float, ic_norm: float, sf_norm: float, sr_norm: float,
) -> str:
    threshold = 0.1
    r_up = r_norm > threshold
    ic_up = ic_norm > threshold
    ic_down = ic_norm < -threshold
    sf_up = sf_norm > threshold
    sr_up = sr_norm > threshold
    if r_up and ic_up and sf_up and sr_up:
        return 'A'
    if r_up and not ic_up and sf_up:
        return 'B'
    if r_up and not ic_up and sr_up and not sf_up:
        return 'C'
    if not r_up and ic_up:
        return 'D'
    if r_up and ic_down:
        return 'E'
    return 'unclassified'
```

**I-3c `classify_divergence_pattern`**：

- disabled / 未 fit / 因子缺失：返回 3 键 + `'status': 'skipped'`（加法键，既有断言不受影响）。
- `series = self.decompose(factor_name)` 后：
  `if len(r) < self.min_observations:` 返回
  ```python
  {
      'factor': factor_name,
      'pattern': 'unclassified',
      'pattern_name': 'unclassified',
      'trends': {'R_factor': 0.0, 'IC': 0.0, 'sigma_factor': 0.0, 'sigma_R': 0.0},
      'interpretation': self._interpret_pattern('unclassified'),
      'status': 'insufficient_data',
  }
  ```
- 正常：`r_norm = self._trend(r)`…；`pattern = self._classify_trends(...)`；返回原键 + `'status': 'ok'`。

### I-4 `test_heteroskedasticity`（L312-367 全重写）

```python
def _empty_test_result(self, factor_name: str, status: str, n_obs: int = 0) -> Dict[str, Any]:
    nan = float('nan')
    return {
        'factor': factor_name,
        'test': self.heteroskedasticity_test,
        'status': status,
        'statistic': nan,
        'pvalue': nan,
        'f_statistic': nan,
        'f_pvalue': nan,
        'df': 0,
        'n_obs': int(n_obs),
        'is_heteroskedastic': False,
        'white_statistic': nan,
        'white_pvalue': nan,
    }

def test_heteroskedasticity(self, factor_name: str) -> Dict[str, Any]:
    method = self.heteroskedasticity_test
    if not self.enable or self._factor_returns is None:
        return self._empty_test_result(factor_name, 'skipped')
    if factor_name not in self._factor_returns:
        return self._empty_test_result(factor_name, 'skipped')
    series = self.decompose(factor_name)
    if not series:
        return self._empty_test_result(factor_name, 'skipped')
    resid = series['log_residual'].to_numpy()
    n = len(resid)
    if method == 'none':
        return self._empty_test_result(factor_name, 'skipped', n_obs=n)
    if n < self.min_observations:
        return self._empty_test_result(factor_name, 'insufficient_data', n_obs=n)

    statistic = nan = float('nan')
    pvalue = nan
    f_stat = nan
    f_p = nan
    df = 0
    try:
        if method == 'white':
            channels = np.column_stack([
                series['log_IC'].to_numpy(),
                series['log_sigma_factor'].to_numpy(),
                series['log_sigma_R'].to_numpy(),
            ])
            x_aux = sm.add_constant(channels)
            statistic, pvalue, f_stat, f_p = het_white(resid, x_aux)
            i0, i1 = np.triu_indices(x_aux.shape[1])
            aux = x_aux[:, i0] * x_aux[:, i1]
            df = int(sm.OLS(resid ** 2, aux).fit().df_model)
        else:  # bp_trend
            residual_sq = resid ** 2
            t = np.arange(n)
            X = sm.add_constant(np.column_stack([t, t ** 2]))
            model = sm.OLS(residual_sq, X).fit()
            statistic = float(n * model.rsquared)
            pvalue = float(sps.chi2.sf(statistic, df=2))
            f_stat = float(model.fvalue)
            f_p = float(model.f_pvalue)
            df = 2
    except Exception as e:
        logger.warning("异方差检验失败: %s", e)
        return self._empty_test_result(factor_name, 'error', n_obs=n)

    return {
        'factor': factor_name,
        'test': method,
        'status': 'ok',
        'statistic': float(statistic),
        'pvalue': float(pvalue),
        'f_statistic': float(f_stat),
        'f_pvalue': float(f_p),
        'df': int(df),
        'n_obs': int(n),
        'is_heteroskedastic': bool(pvalue < 0.05),
        'white_statistic': float(statistic),
        'white_pvalue': float(pvalue),
    }
```

- 顶部 import：`from statsmodels.stats.diagnostic import het_white`。
- `white` 的 `df` 取辅助回归 `df_model`（满秩 9；不硬编码）。
- `bp_trend` 保留原 `n·R²` / `df=2`，`test='bp_trend'`。

### I-5 `rolling_decompose`（L369 之前新增）

```python
# 类属性（置于 class ThreeChannelDecomposition 内）
_ROLLING_COLUMNS = (
    'window_end', 'n_obs',
    'R_factor_mean', 'IC_mean', 'sigma_factor_mean', 'sigma_R_mean',
    'log_residual_mean', 'log_residual_std',
    'r_trend', 'ic_trend', 'sf_trend', 'sr_trend',
    'pattern', 'pattern_name', 'status',
)

def _empty_rolling_result(self, factor_name: str) -> Dict[str, Any]:
    return {
        'factor': factor_name,
        'window': self.window,
        'expanding': self.expanding,
        'min_observations': self.min_observations,
        'records': pd.DataFrame(columns=list(self._ROLLING_COLUMNS)),
        'summary': {
            'n_windows': 0,
            'pattern_counts': {**{k: 0 for k in self.PATTERN_NAMES}, 'unclassified': 0},
            'mean_trends': {
                'R_factor': float('nan'), 'IC': float('nan'),
                'sigma_factor': float('nan'), 'sigma_R': float('nan'),
            },
            'status': 'insufficient_data',
        },
    }

def rolling_decompose(self, factor_name: str) -> Dict[str, Any]:
    if self.window is None:
        raise ValueError("rolling_decompose 需要 window 配置")
    if not self.enable or self._factor_returns is None or factor_name not in self._factor_returns:
        return self._empty_rolling_result(factor_name)
    r, ic, sf, sr = self._compute_channel_series(factor_name)
    T = len(r)
    if T < self.min_observations:
        return self._empty_rolling_result(factor_name)

    eps = 1e-10
    first_end = self.min_observations - 1 if self.expanding else self.window - 1
    records = []
    for end in range(first_end, T):
        start = 0 if (self.expanding and end < self.window - 1) else end - self.window + 1
        n_obs = end - start + 1
        if n_obs < self.min_observations:
            continue
        rr, ii, ss, sr_ = r.iloc[start:end + 1], ic.iloc[start:end + 1], sf.iloc[start:end + 1], sr.iloc[start:end + 1]
        log_r = np.log(np.abs(rr) + eps)
        log_ic = np.log(np.abs(ii) + eps)
        log_sf = np.log(np.abs(ss) + eps)
        log_sr = np.log(np.abs(sr_) + eps)
        residual = log_r - log_ic - log_sf - log_sr
        r_norm, ic_norm = self._trend(rr), self._trend(ii)
        sf_norm, sr_norm = self._trend(ss), self._trend(sr_)
        pattern = self._classify_trends(r_norm, ic_norm, sf_norm, sr_norm)
        records.append({
            'window_end': r.index[end],
            'n_obs': int(n_obs),
            'R_factor_mean': float(rr.mean()),
            'IC_mean': float(ii.mean()),
            'sigma_factor_mean': float(ss.mean()),
            'sigma_R_mean': float(sr_.mean()),
            'log_residual_mean': float(residual.mean()),
            'log_residual_std': float(residual.std(ddof=1)),
            'r_trend': r_norm, 'ic_trend': ic_norm,
            'sf_trend': sf_norm, 'sr_trend': sr_norm,
            'pattern': pattern,
            'pattern_name': self.PATTERN_NAMES.get(pattern, 'unclassified'),
            'status': 'ok',
        })
    if not records:
        return self._empty_rolling_result(factor_name)

    frame = pd.DataFrame(records, columns=list(self._ROLLING_COLUMNS))
    pattern_counts = {**{k: 0 for k in self.PATTERN_NAMES}, 'unclassified': 0}
    for p in frame['pattern']:
        pattern_counts[p] = pattern_counts.get(p, 0) + 1
    summary = {
        'n_windows': int(len(frame)),
        'pattern_counts': pattern_counts,
        'mean_trends': {
            'R_factor': float(frame['r_trend'].mean()),
            'IC': float(frame['ic_trend'].mean()),
            'sigma_factor': float(frame['sf_trend'].mean()),
            'sigma_R': float(frame['sr_trend'].mean()),
        },
        'status': 'ok',
    }
    self._rolling_results[factor_name] = frame
    return {
        'factor': factor_name,
        'window': self.window,
        'expanding': self.expanding,
        'min_observations': self.min_observations,
        'records': frame,
        'summary': summary,
    }
```

> Note：`_ROLLING_COLUMNS` 可放类属性；`PATTERN_NAMES` 键为 A-E，`pattern_counts` 另加 `unclassified`。

### I-6 `decompose` 日志 abs（L186-194）

```python
log_r = np.log(np.abs(r) + eps)
log_ic = np.log(np.abs(ic) + eps)
log_sf = np.log(np.abs(sf) + eps)   # 原 sf + eps
log_sr = np.log(np.abs(sr) + eps)   # 原 sr + eps
```

### I-7 `get_diagnostics`（L369-389）

两个分支均追加：

```python
'window': self.window,
'expanding': self.expanding,
'n_rolling_decompositions': len(self._rolling_results),
```

### I-8 新增测试文件全文

`tests/test_backtest/test_p037_e9_three_channel_caliber.py`：

```python
# -*- coding: utf-8 -*-
"""P-037 E9 三通道分解检验口径与滚动窗口测试（T037-1~16）。"""
import math
import warnings
from unittest.mock import patch

import numpy as np
import pandas as pd
import pytest

from factor_pipeline.backtest.three_channel_decomposition import ThreeChannelDecomposition

T = 200
_RESULT_KEYS = {
    'factor', 'test', 'status', 'statistic', 'pvalue', 'f_statistic', 'f_pvalue',
    'df', 'n_obs', 'is_heteroskedastic', 'white_statistic', 'white_pvalue',
}
_DECOMPOSE_KEYS = {
    'R_factor', 'IC', 'sigma_factor', 'sigma_R',
    'log_R', 'log_IC', 'log_sigma_factor', 'log_sigma_R', 'log_residual',
}
_ROLLING_COLUMNS = {
    'window_end', 'n_obs',
    'R_factor_mean', 'IC_mean', 'sigma_factor_mean', 'sigma_R_mean',
    'log_residual_mean', 'log_residual_std',
    'r_trend', 'ic_trend', 'sf_trend', 'sr_trend',
    'pattern', 'pattern_name', 'status',
}


def _empty_frame():
    return pd.DataFrame(index=['s'], columns=['d'], dtype=float)


def _fit(dec):
    dec.fit({'f': _empty_frame()}, _empty_frame().T)
    return dec


def _inject(dec, channels):
    dec._compute_channel_series = lambda factor_name: channels  # type: ignore[assignment]
    return dec


def _make_channels(residual, seed):
    rng = np.random.default_rng(seed)
    log_ic = 0.8 + rng.normal(0.0, 0.1, T)
    log_sf = 0.6 + rng.normal(0.0, 0.1, T)
    log_sr = 0.5 + rng.normal(0.0, 0.1, T)
    shift = max(0.0, -(log_ic + log_sf + log_sr + residual).min()) + 0.1
    log_ic, log_sf, log_sr = log_ic + shift, log_sf + shift, log_sr + shift
    log_r = log_ic + log_sf + log_sr + residual
    return (
        pd.Series(np.sign(log_r) * np.exp(np.abs(log_r))),
        pd.Series(np.exp(log_ic)),
        pd.Series(np.exp(log_sf)),
        pd.Series(np.exp(log_sr)),
    )


def _probe_cases():
    """复刻 out/p037_probe.py 的四场景（固定 RNG 顺序）。"""
    rng = np.random.default_rng(42)
    t = np.arange(T, dtype=float)
    cases = {}
    _ = rng.normal(0, 1.0, T)  # 探针 run_case 的未使用 residual 参数（保持 RNG 顺序）
    h = rng.normal(0, 1.0, T)
    cases['H'] = (_make_channels(h, 1), h)
    _ = rng.normal(0, 1.0, T) * (0.5 + 0.02 * t)
    v = rng.normal(0, 1.0, T) * (0.5 + 0.02 * t)
    cases['V'] = (_make_channels(v, 2), v)
    _ = 0.02 * t + rng.normal(0, 1.0, T)
    m = 0.02 * t + rng.normal(0, 1.0, T)
    cases['M'] = (_make_channels(m, 3), m)
    r2 = np.random.default_rng(4)
    log_ic = 0.8 + r2.normal(0.0, 0.1, T)
    log_sf = 0.6 + r2.normal(0.0, 0.1, T)
    log_sr = 0.5 + r2.normal(0.0, 0.1, T)
    resid_c = rng.normal(0, 1.0, T) * (0.3 + 0.8 * np.abs(log_ic - log_ic.mean()))
    shift = max(0.0, -(log_ic + log_sf + log_sr + resid_c).min()) + 0.1
    log_ic, log_sf, log_sr = log_ic + shift, log_sf + shift, log_sr + shift
    log_r = log_ic + log_sf + log_sr + resid_c
    channels_c = (
        pd.Series(np.sign(log_r) * np.exp(np.abs(log_r))),
        pd.Series(np.exp(log_ic)), pd.Series(np.exp(log_sf)), pd.Series(np.exp(log_sr)),
    )
    cases['C'] = (channels_c, resid_c)
    return cases


_CASES = _probe_cases()


def _dec_with(channels, **kwargs):
    dec = ThreeChannelDecomposition(enable=True, **kwargs)
    _fit(dec)
    _inject(dec, channels)
    return dec


def test_t037_1_default_white_contract():
    r = _dec_with(_CASES['H'][0]).test_heteroskedasticity('f')
    assert set(r.keys()) == _RESULT_KEYS
    assert r['test'] == 'white'
    assert r['status'] == 'ok'
    assert r['df'] == 9
    assert r['n_obs'] == T
    assert math.isfinite(r['statistic']) and math.isfinite(r['pvalue'])
    assert math.isfinite(r['f_statistic']) and math.isfinite(r['f_pvalue'])


def test_t037_2_white_homoskedastic_not_rejected():
    r = _dec_with(_CASES['H'][0]).test_heteroskedasticity('f')
    assert r['status'] == 'ok'
    assert r['df'] == 9
    assert r['pvalue'] > 0.05
    assert r['is_heteroskedastic'] is False


def test_t037_3_white_mean_trend_not_heteroskedastic():
    r = _dec_with(_CASES['M'][0]).test_heteroskedasticity('f')
    assert r['status'] == 'ok'
    assert r['pvalue'] > 0.05
    assert r['is_heteroskedastic'] is False


def test_t037_4_white_channel_heteroskedasticity_detected():
    r = _dec_with(_CASES['C'][0]).test_heteroskedasticity('f')
    assert r['status'] == 'ok'
    assert r['pvalue'] < 0.05
    assert r['is_heteroskedastic'] is True


def test_t037_5_bp_trend_variance_trend_detected():
    r = _dec_with(_CASES['V'][0], heteroskedasticity_test='bp_trend').test_heteroskedasticity('f')
    assert r['test'] == 'bp_trend'
    assert r['status'] == 'ok'
    assert r['df'] == 2
    assert r['pvalue'] < 0.05


def test_t037_6_none_skips_test():
    r = _dec_with(_CASES['H'][0], heteroskedasticity_test='none').test_heteroskedasticity('f')
    assert r['test'] == 'none'
    assert r['status'] == 'skipped'
    assert r['df'] == 0
    assert math.isnan(r['pvalue'])
    assert r['is_heteroskedastic'] is False


def test_t037_7_invalid_method_raises():
    with pytest.raises(ValueError):
        ThreeChannelDecomposition(enable=True, heteroskedasticity_test='foo')
    with pytest.raises(ValueError):
        ThreeChannelDecomposition(enable=True, min_observations=2)


def test_t037_8_min_observations_wired_in_classify():
    short = pd.Series(np.linspace(0.1, 0.5, 12) + np.random.default_rng(12).normal(0, 0.01, 12))
    channels = (short, short, short, short)

    strict = _dec_with(channels, min_observations=60).classify_divergence_pattern('f')
    assert strict['status'] == 'insufficient_data'
    assert strict['trends'] == {'R_factor': 0.0, 'IC': 0.0, 'sigma_factor': 0.0, 'sigma_R': 0.0}

    loose = _dec_with(channels, min_observations=5).classify_divergence_pattern('f')
    assert loose['status'] == 'ok'
    assert loose['trends']['R_factor'] != 0.0


def test_t037_9_min_observations_wired_in_test():
    short = pd.Series(np.linspace(0.1, 0.5, 12) + np.random.default_rng(12).normal(0, 0.01, 12))
    r = _dec_with((short, short, short, short), min_observations=60).test_heteroskedasticity('f')
    assert r['status'] == 'insufficient_data'
    assert r['df'] == 0
    assert r['n_obs'] == 12
    assert math.isnan(r['pvalue'])
    assert r['is_heteroskedastic'] is False


def test_t037_10_rolling_records():
    res = _dec_with(_CASES['H'][0], min_observations=60, window=60).rolling_decompose('f')
    assert set(res['records'].columns) == _ROLLING_COLUMNS
    assert len(res['records']) == T - 60 + 1
    assert res['summary']['n_windows'] == T - 60 + 1
    assert res['summary']['status'] == 'ok'
    assert sum(res['summary']['pattern_counts'].values()) == len(res['records'])


def test_t037_11_rolling_expanding():
    expanding = _dec_with(
        _CASES['H'][0], min_observations=60, window=90, expanding=True,
    ).rolling_decompose('f')
    rolling = _dec_with(
        _CASES['H'][0], min_observations=60, window=90,
    ).rolling_decompose('f')
    assert expanding['summary']['n_windows'] == T - 60 + 1
    assert rolling['summary']['n_windows'] == T - 90 + 1
    assert expanding['records'].iloc[0]['n_obs'] == 60

    short_expanding = _dec_with(
        _CASES['H'][0], min_observations=60, window=300, expanding=True,
    ).rolling_decompose('f')
    assert short_expanding['summary']['n_windows'] == T - 60 + 1
    assert short_expanding['summary']['status'] == 'ok'


def test_t037_12_rolling_validation():
    with pytest.raises(ValueError):
        ThreeChannelDecomposition(enable=True, min_observations=60, window=50)
    dec = _dec_with(_CASES['H'][0])
    with pytest.raises(ValueError):
        dec.rolling_decompose('f')

    tiny = tuple(c.iloc[:12] for c in _CASES['H'][0])
    empty = _dec_with(tiny, min_observations=60, window=60).rolling_decompose('f')
    assert empty['summary']['n_windows'] == 0
    assert empty['summary']['status'] == 'insufficient_data'
    wide = _dec_with(_CASES['H'][0], min_observations=60, window=300).rolling_decompose('f')
    assert wide['summary']['n_windows'] == 0
    assert wide['summary']['status'] == 'insufficient_data'


def test_t037_13_negative_sigma_logs_finite():
    channels = (
        pd.Series(np.linspace(0.1, 0.2, T)),
        pd.Series(np.linspace(0.2, 0.3, T)),
        pd.Series(-np.linspace(0.1, 1.0, T)),
        pd.Series(-np.linspace(0.1, 0.5, T)),
    )
    dec = _dec_with(channels)
    with warnings.catch_warnings():
        warnings.simplefilter('error')
        series = dec.decompose('f')
    for key in ('log_sigma_factor', 'log_sigma_R', 'log_residual'):
        assert np.isfinite(series[key]).all()


def test_t037_14_decompose_contract_guard():
    dec = _dec_with(_CASES['H'][0])
    assert set(dec.decompose('f').keys()) == _DECOMPOSE_KEYS

    disabled = ThreeChannelDecomposition(enable=False)
    _fit(disabled)
    assert disabled.decompose('f') == {}


def test_t037_15_error_status():
    dec = _dec_with(_CASES['H'][0])
    with patch(
        'factor_pipeline.backtest.three_channel_decomposition.het_white',
        side_effect=RuntimeError('boom'),
    ):
        r = dec.test_heteroskedasticity('f')
    assert r['status'] == 'error'
    assert math.isnan(r['pvalue'])
    assert math.isnan(r['statistic'])
    assert r['is_heteroskedastic'] is False


def test_t037_16_diagnostics_and_disabled_shape():
    dec = _dec_with(_CASES['H'][0], min_observations=60, window=60)
    diag = dec.get_diagnostics()
    assert diag['window'] == 60
    assert diag['expanding'] is False
    assert diag['n_rolling_decompositions'] == 0
    dec.rolling_decompose('f')
    assert dec.get_diagnostics()['n_rolling_decompositions'] == 1

    disabled = ThreeChannelDecomposition(enable=False)
    r = disabled.test_heteroskedasticity('f')
    assert set(r.keys()) == _RESULT_KEYS
    assert r['status'] == 'skipped'
    assert r['df'] == 0
    assert math.isnan(r['pvalue'])
    assert r['is_heteroskedastic'] is False
```

### I-9 版本 3.17.1 与文档

**11 pin**（同 DESIGN §8）：

| # | 文件 | 目标 |
|---|---|---|
| 1 | `pyproject.toml` L7 | `"3.17.1"` |
| 2 | `__init__.py` | `__version__ = "3.17.1"` |
| 3 | `config_v2.py` L360 | `default="3.17.1"` |
| 4 | `reporting.py` L40 | `"3.17.1"` |
| 5 | `tests/test_fix3_version_unification.py` L35 | `EXPECTED_VERSION = "3.17.1"` |
| 6 | `tests/test_backtest/verify_fix3_manual.py` L21 | `EXPECTED_VERSION = "3.17.1"` |
| 7 | `README.md` | `### v3.17.1 ...`（置 L44 v3.17.0 前） |
| 8 | `CHANGELOG.md` | `## v3.17.1 ...` 首条 |
| 9 | `tests/test_p042b_ci_adapters.py` test_16 | 8 锚点 + L169 交叉断言 → 3.17.1 |
| 10 | `tests/test_p042a_types_config_cleanup.py` test_11 | 6 正则 + README/CHANGELOG + L250 文案 → 3.17.1 |
| 11 | `tests/test_p042c_static_gate_tightening.py` test_09 | 10 锚点 + L188 字面量 → 3.17.1 |

**P-042d 守卫**：

- `tests/test_p042d_ruff_wide_rules.py::test_07` 的 11 needle + L137 `assertIn(r"3\\.17\\.0", ...)` → 3.17.1；
- `::test_09` 的 README/CHANGELOG 断言 → 3.17.1，并保持 `3.17.1 < 3.17.0 < 3.16.0`。

**README 块**（置于 `### v3.17.0` 前）：

```markdown
### v3.17.1 E9 三通道检验口径与滚动窗口 (2026.12, 已实施)

> **状态**: 已实施，新增 T037-1~16（红 15F → 绿 16P）；E9 默认异方差检验改为 White 型（三通道 + 平方/交叉项，LM+F），保留 `bp_trend`/`none`；接通 `min_observations`；新增 `rolling_decompose`（window/expanding）；详见 [CHANGELOG](CHANGELOG.md) v3.17.1
> **版本 / 缓存**: 3.17.1 / `v2.4.0-cache`（无缓存键变更）
> **核心变更**: 默认检验切换（趋势 BP → White）；短序列按 `min_observations` 归 0；负 σ 日志取 abs；全量 2538 passed
```

**CHANGELOG 块**（首条）：

```markdown
## v3.17.1 — E9 三通道检验口径与滚动窗口（P-037）(已实施, 2026-12-08)

- **默认检验**：`heteroskedasticity_test='white'` 改为真 White 型辅助回归（三通道 + 平方/交叉项，`het_white`，LM+F，满秩 df=9）；`'bp_trend'` 保留原趋势检验（df=2），`'none'` 关闭；非法值构造即 `ValueError`。
- **结果契约**：保留 `white_statistic/white_pvalue/is_heteroskedastic/test`；新增 `statistic/pvalue/f_statistic/f_pvalue/df/n_obs/status`；异常返回 `status='error'`，不再静默 `p=1.0`。
- **min_observations**：接入 `_trend`/`classify`/`test`/rolling；低于门槛返回 `insufficient_data`（p=NaN）。
- **滚动窗口**：新增 `rolling_decompose`（`window`/`expanding`；逐窗 records + summary）；`decompose` 9 键契约不变。
- **健壮性**：`log_sigma_factor/log_sigma_R` 取 abs，负 σ 输入不再全 NaN。
- **可见变化**：默认 E9 检验读数变化（demo 不调用该检验，输出不变；`test_10` 的 `is_heteroskedastic` 可能翻转）；短序列分类与负 σ 日志读数变化；E9 不入生产，默认数值路径/SHA 零变更。
- **版本**：3.17.0 → **3.17.1**（patch），11 pin + P-042d 守卫同步。
```

**DEV_PROGRESS**：§2 追加 `> v3.17.1 模块影响 (P-037): E9 默认 White 型检验 + min_observations 接线 + rolling_decompose；仅诊断模块，默认数值路径零变化，矩阵单元格不变。`；§5 版本表新增 v3.17.1 行（IMPLEMENTATION/DESIGN 链接）。

**PROGRESS**：P-037 行 Step 9-10 回填（红 15F/1P → 绿 16P；全量 2538/36/0；版本 3.17.1；CHECKLIST final）。

### I-10 红绿预算与回归

| 阶段 | 命令 | 预期 |
|---|---|---|
| 红 | `python -m pytest tests/test_backtest/test_p037_e9_three_channel_caliber.py -q` | **15 failed / 1 passed**（T037-14 guard） |
| 绿 | 同上 | **16 passed** |
| 既有 E9 | `python -m pytest tests/test_backtest/test_three_channel_decomposition.py -q` | 12 passed（warning 消失） |
| 版本守卫 | T042d/T042a/T042b/T042c 版本用例 | 全绿 |
| 全量 | `python -m pytest` | **2538 passed / 36 skipped / 0 failed** |

## 3. 接口与回退点

| 接口 | 变更 | 回退点 |
|---|---|---|
| `__init__` | 追加 `window` / `expanding` | 删除两参数与校验 |
| `test_heteroskedasticity` | 12 键 + 三方法 | revert I-4 |
| `classify_divergence_pattern` | `status` + `min_observations` | revert I-3 |
| `rolling_decompose` | 新增 | 删除方法 |
| `decompose` | abs 日志 | revert I-6 |
| `get_diagnostics` | 3 加法键 | revert I-7 |

## 4. 测试矩阵与红绿映射

见 I-8/I-10；T037-1~16 与 DESIGN §5 一一对应（T037-1 使用 H 通道注入；T037-14 仅守护 `decompose` 9 键与 disabled `{}`，disabled 12 键由 T037-16 承载），红 15 / 守护 1。

## 5. 版本核验

| 依赖 | lock | 本机 | 说明 |
|---|---|---|---|
| statsmodels | 0.14.6 | 0.14.4 | `het_white(resid, exog)` 两参数均可用 |
| numpy | 2.1.3 | — | `np.triu_indices` / `np.polyfit` |
| pandas | 2.2.3 | — | `iloc` / `DataFrame` |

## 6. 实施顺序

1. I-2 构造器 → I-3 helpers/classify → I-4 test → I-5 rolling → I-6 abs → I-7 diagnostics。
2. I-8 测试文件 → 红跑（15F/1P）。
3. I-9 版本/docs → 绿跑（16P）→ 既有 12 例 → 版本守卫 → 全量。
4. 文档回填（README/CHANGELOG/DEV_PROGRESS/PROGRESS）。

## 8. Step 6 独立复核记录（2026-12-08）

**方式**：独立只读子代理（general-purpose，未参与撰写、未改写文件）逐项核对锚点、接口、测试红绿、RNG 夹具、版本 pin、依赖与 ruff。**判定 PASS_WITH_FIXES（1×P1 / 3×P3）**，主代理逐条回源核验后全部采信并订正。

| 编号 | 等级 | 发现（证据） | 处置 |
|---|---|---|---|
| S6-1 | **P1** | I-8 `_probe_cases` 的 H/V/M 各少一次 `rng.normal` draw（探针为「run_case 未使用 residual draw + 通道 draw」两次）；实测 C 的 White p=0.1897 > 0.05，T037-4 绿跑失败 | 按探针顺序补未使用 draw + 通道 draw；复算 H 0.1348 / M 0.4499 / C 6.31e-4 / V bp 9.42e-9，阈值全满足 |
| S6-2 | P3 | DESIGN §5 T037-14 含 disabled 12 键（现码红）；T037-1 写 `make_e9_data` 但 IMPL 用 H 注入；IMPL §4 称「一一对应」 | T037-1 改 H 注入；T037-14 仅守护 `decompose` 9 键 + disabled `{}`；disabled 12 键移 T037-16；IMPL §4 同步 |
| S6-3 | P3 | `expanding=True` 且 `T < window` 的 `summary.status` 未写明 | DESIGN §3.3 补：仍按扩展窗输出 `status='ok'`，仅 `T < min_observations` 才 `insufficient_data` |
| S6-4 | 确认 | `statistic = nan = float('nan')` 合法；锚点全命中；2538=2522+16；ruff 0 违规；statsmodels 两版本两参数 | 无需修改 |

**核验读数**：锚点 L20/L54/L65-77/L211-298/L312-367/L369-389 全命中；探针复算（修正序）H 0.1348 / M 0.4499 / C 6.31e-4 / V bp 9.42e-9；红 15 / 守护 1；版本 pin 覆盖功能面（含 test_p042d L137、test_p042a L250、test_p042b L169、test_p042c L188）；statsmodels 0.14.6/0.14.4 均两参数 `het_white`；py310；ruff 0。

**判定 PASS_WITH_FIXES（1×P1 / 3×P3，就地修复）→ IMPLEMENTATION v1.1 verified，可进 Step 7。**

## 9. Step 9 TDD 实施记录（2026-12-08）

**实施**：I-1~I-7 全部落地（`backtest/three_channel_decomposition.py`）；I-8 新建 `tests/test_backtest/test_p037_e9_three_channel_caliber.py`（T037-1~16）；I-9 版本 3.17.1 共 14 处（11 pin + 2 守卫 + 1 文案）与 README/CHANGELOG/DEV_PROGRESS 同步。

| 阶段 | 命令 | 读数 | 证据 |
|---|---|---|---|
| 红 | `pytest tests/test_backtest/test_p037_e9_three_channel_caliber.py -q` | **15 failed / 1 passed**（仅 T037-14 守护绿） | `out/p037_step9_red.log` |
| 绿 | 同上 | **16 passed**（0.80 s） | `out/p037_step9_green2.log` |
| 既有 E9 | `pytest tests/test_backtest/test_three_channel_decomposition.py -q` | **12 passed**（1.35 s，原 `is_heteroskedastic` RuntimeWarning 消失） | `out/p037_step9_e9_existing.log` |
| 版本守卫 | 6 个版本/门禁用例文件 | **59 passed**（12.46 s） | `out/p037_step9_version_guard.log` |
| ruff | `ruff check .` | `All checks passed!` | `out/p037_step9_ruff.log` |
| mypy（CI 口径） | `mypy --config-file factor_pipeline/pyproject.toml factor_pipeline/modules factor_pipeline/backtest` | `Success: no issues found in 167 source files` | `out/p037_step9_mypy.log` |
| 导入烟测 | `python -c "from factor_pipeline.backtest... import ..."` | `import ok`（默认白名单 `white`，`window=None`） | `out/p037_step9_import.log` |
| P-01 性能 | 手工计时 10 次取中位（T=200 / window=60） | **median 109.60 ms**（101.87–161.46） | `out/p037_step9_perf.log` |
| 全量 | `python -m pytest` | **2538 passed / 36 skipped / 0 failed**（1644.67 s） | `out/p037_step9_full.log` |

**红→绿机制**：默认 `'white'` 契约（12 键 + df=9）、H/M 不拒绝与 C 拒绝、`bp_trend`/`none` 分支、`min_observations` 接线（classify/test）、`rolling_decompose`（141/111 窗 + 空路径）、负 σ abs、异常 `status='error'`、disabled 12 键、diagnostics 3 键。

**版本守卫首跑失败与修复**：`test_p042c` L184（单反斜杠）、`test_p042d` L132/L133（单反斜杠）三处 `3.17.0` 正则未同步 → 改为 `3.17.1` 后 59 passed；其余 11 pin 首跑即绿。

**判定**：Step 9 完成，CHECKLIST 功能/接口/不变式/错误/性能/兼容项可回填；待 Step 10。IMPLEMENTATION v1.2 verified。
