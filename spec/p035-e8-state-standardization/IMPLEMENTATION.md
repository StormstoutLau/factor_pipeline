# P-035 实施方案（IMPLEMENTATION）

---
id: p035-e8-state-standardization-IMPLEMENTATION
type: implementation
version: 1.1
status: verified
date: 2026-12-01
depends: [p035-e8-state-standardization-DESIGN, p035-e8-state-standardization-RESEARCH]
upstream: null
---

> **Feature**: `backtest/state_conditioned_performance.py` 的 E8 状态条件性能三缺陷——状态变量 as-of z-score、Ferson-Schadt 署名纠正、`regime_labels` / 日期索引校验
> **创建日期**: 2026-12-01
> **Spec 步骤**: Step 5-6（v1.1 verified：Step 6 自查 PASS_WITH_FIXES（2×P3）+ 异构复核 PASS_WITH_FIXES（4×P3 已修），见 §9.4）
> **基于设计**: [DESIGN.md](./DESIGN.md)（v1.1 verified；D1-D9 / INV-1~10 / T035-1~11）
> **基于调研**: [RESEARCH.md](./RESEARCH.md)（v1.1 verified；F-1~F-8 + E-1~E-9）
> **基线**: P-032 收口后全量 **2316 passed / 36 skipped / 0 failed**（2026-12-01）；包版本 **3.11.4**
> **目标版本**: **3.11.5**（patch）
> **执行约束**: 运行时只改 `backtest/state_conditioned_performance.py` + 其测试（另加证据脚本 `scripts/p035_coef_snapshot.py`，不被包导入）；零新增运行时依赖；`enable=False` 保持 no-op；HAC / BH-FDR 逻辑不动；不改 `compute_performance_matrix` 的 IC / 多空收益定义

---

## 1. 实施范围

| # | 改动 | 文件 | 决策 |
|---|------|------|------|
| 1 | 删除 FS 1996 署名；模块 / 类 / 方法 docstring 统一为 FH 1991 / Ferson 2003 | `backtest/state_conditioned_performance.py` L5 / L35 / L238 | D6 |
| 2 | `__init__` 新增 `standardize` / `standardize_mode` / `zscore_window` + 配置校验 | 同文件 L46-L64 | D1/D2 |
| 3 | 新增 `_validate_inputs`（标签 / 日期轴 / 数值列 / 重复列 / NaN） | 同文件，`fit` 之前 | D4 |
| 4 | 新增 `_standardize_state_data`（逐变量 as-of z） | 同文件 | D2/D3 |
| 5 | `fit` 接入校验与标准化缓存 | 同文件 L66-L92 | D1/D4 |
| 6 | `_prepare_regression_data` 改用 `_state_data_for_regression` | 同文件 L224 | D2 |
| 7 | `compute_performance_matrix` 二次对齐守卫 | 同文件 L104-L109 | D5 |
| 8 | 新增 `_compute_vif_max` + `get_diagnostics` 10→14 键 | 同文件 L398-L431 | D7/D8 |
| 9 | 修改 `test_12`；新增 `test_13`~`test_23` | `tests/test_backtest/test_state_conditioned_performance.py` | D9 / T035-1~11 |
| 10 | 新增 before/after 系数快照脚本 | `scripts/p035_coef_snapshot.py`（新） | Step 9 证据 |
| 11 | 版本 3.11.4 → 3.11.5（6 锚点）+ CHANGELOG + 台账 | 见 §7 | 发布 |

**不做**：`StateDataLoader` / `MarkovRegimeIdentifier` 改动；PCA；`R_factor` 构造；HAC 滞后 / BH-FDR 口径；默认回测管线数值。

---

## 2. 代码基线与锚点

| 对象 | 位置（改动前快照） | 现状 |
|------|------------------|------|
| 模块 docstring | L5 | `(Ferson 2003)`，无 FS 1996 |
| 类 docstring | L35 | `Ferson 2003 标准条件因子模型` |
| `__init__` | L46-L64 | 5 参数；无标准化配置 |
| `fit` | L66-L92 | L85-L86 `enable=False` 返回；L90 `np.asarray(regime_labels)`；无校验 |
| `compute_performance_matrix` | L94-L130 | L104-L105 空返回；L114 `mask`；L120-L121 `iloc[:, mask]` / `iloc[mask]` |
| `_prepare_regression_data` | L208-L235 | L224 `self._state_data.shift(1)` |
| `factor_return_regression` | L237-L291 | L238 FS 1996；L265 `add_constant`；L268-L270 HAC |
| `ic_on_state_regression` | L293-L342 | 无 FS 署名；L319 `add_constant` |
| `test_all_factors` | L344-L396 | 不改 |
| `get_diagnostics` | L398-L431 | 10 键；L406-L407 未 fit 分支 |
| 测试 helpers | `tests/test_backtest/test_state_conditioned_performance.py` L23-L95 | `make_e8_data` / `make_state_dependent_data` |
| `test_12` | 同文件 L237-L250 | ramp 已知依赖；现用默认配置 |
| 版本锚点 | `__init__.py:58` / `config_v2.py:371` / `reporting.py:40` / `pyproject.toml:7` / `tests/test_fix3_version_unification.py:34` / `tests/test_backtest/verify_fix3_manual.py:21` | 3.11.4 |

> **行号纪律**：本节锚点为**改动前**快照。`__init__` 新增参数与两个私有方法会使其后行号整体下移；Step 9 一律按唯一代码片段定位，不按行号硬编码。方法 docstring 补 2 行后，L239 起再 +2。

---

## 3. 逐项实现

### 3.1 docstring 归属（D6）

模块 L5：

```python
# 改前
- Track 1 (R_factor): R_factor,t = α + β' × S_{t-1} + ε_t  (Ferson 2003)
# 改后
- Track 1 (R_factor): R_factor,t = α + β' × S_{t-1} + ε_t
  (Ferson & Harvey 1991 条件可预测性；记号见 Ferson 2003)
```

类 L35：

```python
# 改前
    - R_factor on state (主, Ferson 2003 标准条件因子模型)
# 改后
    - R_factor on state (主, Ferson & Harvey 1991 条件可预测性；记号见 Ferson 2003)
```

方法 L238：

```python
# 改前
        """轨道 1: R_factor on state (Ferson & Schadt 1996 条件绩效评估, JF 51(2), 425-461)
# 改后
        """轨道 1: R_factor on state (Ferson & Harvey 1991 条件可预测性回归；记号见 Ferson 2003)

        本实现无基准收益 r_b 与 z_t ⊗ r_b 交互项，故不宣称 FS 1996 条件绩效模型。
```

- `ic_on_state_regression` 保持「项目认识论」表述，不加学术署名。
- 模块 L2-L17 的「规划但未实现」段不动（P-031 已对齐）。

### 3.2 `__init__`（D1/D2）

```python
def __init__(
    self,
    alpha: float = 0.05,
    correction: str = 'benjamini_hochberg',
    min_obs_per_cell: int = 30,
    n_lags: int = 5,
    enable: bool = False,
    standardize: bool = True,
    standardize_mode: str = 'rolling',
    zscore_window: int = 12,
) -> None:
    if standardize_mode not in ('rolling', 'expanding'):
        raise ValueError(
            f"standardize_mode 必须是 'rolling' 或 'expanding'，"
            f"收到 {standardize_mode!r}"
        )
    if zscore_window < 2:
        raise ValueError(
            f"zscore_window 必须 >= 2，收到 {zscore_window}"
        )
    self.alpha = alpha
    self.correction = correction
    self.min_obs_per_cell = min_obs_per_cell
    self.n_lags = n_lags
    self.enable = enable
    self.standardize = standardize
    self.standardize_mode = standardize_mode
    self.zscore_window = zscore_window
    self._factor_returns: Optional[Dict[str, pd.DataFrame]] = None
    self._state_data: Optional[pd.DataFrame] = None
    self._state_data_for_regression: Optional[pd.DataFrame] = None
    self._regime_labels: Optional[np.ndarray] = None
    self._fwd_returns: Optional[pd.DataFrame] = None
    self._performance_matrix: Optional[pd.DataFrame] = None
    self._regression_results: Dict[str, Dict] = {}
```

- `standardize_mode` / `zscore_window` 即使 `standardize=False` 也校验（fail-fast，避免隐藏非法配置）。
- 不改变默认 `enable=False` 的 opt-in 语义。
- `__init__` docstring 按 DESIGN §4.1 补齐（Args 8 项 + Raises；现状无 docstring，属新增而非替换）。

### 3.3 `_validate_inputs`（D4）

放在 `fit` 之前：

```python
@staticmethod
def _first_mismatch(a, b):
    """首个不等位置的元素（D4 错误信息「首个不匹配日期（适用时）」）。

    等长同序或一方为空时返回 None（此时错误信息只报行数）。
    """
    for i in range(min(len(a), len(b))):
        if a[i] != b[i]:
            return a[i]
    return None


def _validate_inputs(
    self,
    factor_returns: Dict[str, pd.DataFrame],
    state_data: pd.DataFrame,
    regime_labels,
    fwd_returns: pd.DataFrame,
) -> np.ndarray:
    """校验输入并返回一维体制标签数组。

    Raises:
        ValueError: 形状 / 日期轴 / 类型 / NaN 不一致。
    """
    if not isinstance(state_data, pd.DataFrame):
        raise ValueError(
            f"state_data 必须是 pd.DataFrame，收到 {type(state_data).__name__}"
        )
    if not isinstance(state_data.index, pd.DatetimeIndex):
        raise ValueError("state_data.index 必须是 DatetimeIndex")
    if not state_data.index.is_unique:
        raise ValueError("state_data.index 存在重复日期")
    if not state_data.index.is_monotonic_increasing:
        raise ValueError("state_data.index 必须单调递增（按时间排序）")
    if not state_data.columns.is_unique:
        raise ValueError("state_data 列名存在重复")
    non_numeric = [
        str(c) for c in state_data.columns
        if not pd.api.types.is_numeric_dtype(state_data[c])
    ]
    if non_numeric:
        raise ValueError(f"state_data 存在非数值列: {non_numeric}")

    if not isinstance(fwd_returns, pd.DataFrame):
        raise ValueError(
            f"fwd_returns 必须是 pd.DataFrame，收到 {type(fwd_returns).__name__}"
        )
    if not fwd_returns.index.equals(state_data.index):
        first = self._first_mismatch(state_data.index, fwd_returns.index)
        raise ValueError(
            "fwd_returns.index 必须与 state_data.index 完全一致（同序等长）；"
            f"state_data={len(state_data)} 行，fwd_returns={len(fwd_returns)} 行"
            + (f"；首个不匹配日期：{first}" if first is not None else "")
        )

    if not isinstance(factor_returns, dict) or not factor_returns:
        raise ValueError("factor_returns 必须是非空 dict")
    for fname, fdata in factor_returns.items():
        if not isinstance(fdata, pd.DataFrame):
            raise ValueError(
                f"factor_returns[{fname!r}] 必须是 pd.DataFrame，"
                f"收到 {type(fdata).__name__}"
            )
        if not fdata.columns.equals(state_data.index):
            raise ValueError(
                f"factor_returns[{fname!r}].columns 必须与 state_data.index "
                "完全一致（同序等长）"
            )

    labels = np.asarray(regime_labels)
    if labels.ndim != 1:
        raise ValueError(
            f"regime_labels 必须是 1-D，收到 shape={labels.shape}"
        )
    if len(labels) != len(state_data):
        raise ValueError(
            f"regime_labels 长度 {len(labels)} 与 state_data 长度 "
            f"{len(state_data)} 不一致"
        )
    if pd.isna(labels).any():
        raise ValueError("regime_labels 含 NaN")
    if isinstance(regime_labels, pd.Series):
        if not regime_labels.index.equals(state_data.index):
            raise ValueError(
                "regime_labels 为 Series 时 index 必须与 state_data.index 完全一致"
            )

    if self.standardize and len(state_data) < self.zscore_window:
        raise ValueError(
            f"state_data 长度 {len(state_data)} < zscore_window "
            f"{self.zscore_window}，无法标准化"
        )
    return labels
```

**边界说明**：
- `regime_labels` 为 `ndarray` / `list` 时按**位置**解释（与 `state_data` 同序）；为 `Series` 时先校验索引，再取 `to_numpy()`。
- 标签允许字符串 / 整数；只拒绝 1-D 之外、长度不符、含 NaN、Series 索引不符。
- `state_data` 允许含 NaN（交给 rolling / `dropna`），但拒绝非数值列与重复列。
- `_first_mismatch` 满足 DESIGN D4「首个不匹配日期（适用时）」；`factor_returns[f].columns` 与 `regime_labels`（Series）两处索引校验同模式复用。

### 3.4 `_standardize_state_data`（D2/D3）

```python
def _standardize_state_data(self, state_data: pd.DataFrame) -> pd.DataFrame:
    """逐变量 as-of z-score（D2）。

    - rolling: window=W, min_periods=W
    - expanding: min_periods=W
    - 零方差窗口（sd <= 1e-12）置 NaN，不产生 inf
    - standardize=False 原样返回（旧口径）
    """
    if not self.standardize:
        return state_data
    if self.standardize_mode == 'rolling':
        window = state_data.rolling(
            window=self.zscore_window,
            min_periods=self.zscore_window,
        )
    else:  # 'expanding'（__init__ 已校验）
        window = state_data.expanding(min_periods=self.zscore_window)
    mu = window.mean()
    sd = window.std(ddof=1)
    return (state_data - mu) / sd.where(sd > 1e-12)
```

- 先标准化、后 `shift(1)`：回归量 `z_{t−1}` 只含 `≤ t−1` 信息（INV-1）。
- 不做全样本 z、不 winsorize、不 fillna、不做行内 z（D3）。

### 3.5 `fit`（D1/D4）

```python
def fit(
    self,
    factor_returns: Dict[str, pd.DataFrame],
    state_data: pd.DataFrame,
    regime_labels: np.ndarray,
    fwd_returns: pd.DataFrame,
) -> 'StateConditionedAnalyzer':
    """拟合状态条件分析（签名不变；新增校验与标准化缓存）。

    docstring 采用 DESIGN §4.2 全文：保留原 Args 四项（factor_returns /
    state_data / regime_labels / fwd_returns 形状说明），并追加：
    regime_labels:
        ndarray/list 按位置对齐；Series 按索引对齐。
    Raises:
        ValueError: 形状 / 日期轴 / 标签不一致，或 state_data 长度 < zscore_window。
    """
    if not self.enable:
        return self

    labels = self._validate_inputs(
        factor_returns, state_data, regime_labels, fwd_returns,
    )
    self._factor_returns = factor_returns
    self._state_data = state_data
    self._state_data_for_regression = self._standardize_state_data(state_data)
    self._regime_labels = labels
    self._fwd_returns = fwd_returns
    return self
```

- 校验在存储之前：失败不留下半初始化状态。
- `enable=False` 在任何校验之前返回（INV-4）。

### 3.6 `_prepare_regression_data`（D2）

只改一行数据源：

```python
# 改前（L224）
state_lagged = self._state_data.shift(1)
# 改后
state_lagged = self._state_data_for_regression.shift(1)
```

- 后续 `intersection` / `dropna` / `y_aligned.loc[X_aligned.index]` 全部不动。
- `standardize=False` 时 `_state_data_for_regression is _state_data`，逐值复现旧口径（INV-3）。

### 3.7 `compute_performance_matrix` 二次守卫（D5）

在空返回之后、`regimes = np.unique(...)` 之前插入：

```python
n_periods = len(self._regime_labels)
if len(self._fwd_returns) != n_periods:
    raise ValueError(
        f"fwd_returns 行数 {len(self._fwd_returns)} 与 regime_labels "
        f"长度 {n_periods} 不一致"
    )
for fname, fdata in self._factor_returns.items():
    if fdata.shape[1] != n_periods:
        raise ValueError(
            f"因子 {fname!r} 的日期列数 {fdata.shape[1]} 与 "
            f"regime_labels 长度 {n_periods} 不一致"
        )
```

- 防止 `fit` 之后外部原地修改 `_factor_returns` / `_fwd_returns` 导致 `iloc[:, mask]` 静默错位。
- IC / 多空收益计算逻辑不变。

### 3.8 `_compute_vif_max` + `get_diagnostics`（D7/D8）

```python
def _compute_vif_max(self, X: Optional[pd.DataFrame]) -> Optional[float]:
    """返回设计矩阵最大 VIF；不可计算 None；共线 inf。"""
    if X is None or X.shape[1] < 2 or len(X) < 2:
        return None
    values = X.to_numpy(dtype=float)
    values = values[np.isfinite(values).all(axis=1)]
    if values.shape[0] < 2:
        return None
    n, k = values.shape
    vifs: List[float] = []
    for j in range(k):
        y = values[:, j]
        others = np.delete(values, j, axis=1)
        design = np.column_stack([np.ones(n), others])
        coef, *_ = np.linalg.lstsq(design, y, rcond=None)
        resid = y - design @ coef
        ss_res = float(resid @ resid)
        centered = y - y.mean()
        ss_tot = float(centered @ centered)
        if ss_tot <= 1e-24:
            continue  # 常数列：VIF 无定义
        r2 = 1.0 - ss_res / ss_tot
        if not np.isfinite(r2):
            continue  # 数值异常：跳过该列
        if r2 >= 1.0 - 1e-12:
            return float('inf')
        vifs.append(1.0 / (1.0 - r2))
    return float(max(vifs)) if vifs else None
```

`get_diagnostics` 在 `fitted=True` 分支追加：

```python
state_for_vif = self._state_data_for_regression
vif_input = (
    state_for_vif.shift(1).dropna()
    if state_for_vif is not None
    else None
)
return {
    # ... 既有 10 键不变 ...
    'standardized': bool(self.standardize),
    'standardize_mode': (
        self.standardize_mode if self.standardize else None
    ),
    'zscore_window': self.zscore_window if self.standardize else None,
    'state_vif_max': self._compute_vif_max(vif_input),
}
```

- VIF 只在诊断调用时算（≤12 列，成本可忽略），不进 `fit` 热路径。
- `fitted=False` 分支保持 `{'enabled': ..., 'fitted': False}` 两键不变。
- `state_vif_max` 允许 `inf`（仓内 `regime_persistence` 已有先例）；不参与回归计算。

### 3.9 低效操作排除

| 潜在低效 | 排除措施 |
|---------|---------|
| 每个因子回归时重复标准化 | `fit` 内一次计算 `_state_data_for_regression`，所有因子复用 |
| VIF 进入 `fit` 热路径 | 只在 `get_diagnostics()` 调用时计算 |
| 逐列 `apply` 标准化 | 向量化 `rolling` / `expanding`（O(T·k)） |
| `np.delete` 重复拷贝大矩阵 | k ≤ 12，O(k²) 拷贝可忽略；不引入额外依赖 |
| 重复构造 `X_with_const` | 沿用既有 `sm.add_constant`，不在本批改动 |

---

## 4. 测试实施

### 4.1 新 fixture：`make_stationary_state_dependent_data`

放在 `tests/test_backtest/test_state_conditioned_performance.py` 的 helper 区（`make_state_dependent_data` 之后）：

```python
def make_stationary_state_dependent_data(
    n_obs: int = 300, n_stocks: int = 100, seed: int = 42,
):
    """平稳状态已知依赖：market_turnover = 1.5*sin(2πt/50) + N(0,0.1)。

    与 make_state_dependent_data 的 ramp 区分：rolling z 会去除趋势水平，
    ramp 依赖只在 raw 口径下可检出；平稳正弦在默认 z 下仍保留显著依赖。
    """
    from factor_pipeline.backtest.state_data_loader import StateDataLoader
    rng = np.random.default_rng(seed)
    dates = pd.date_range('2020-01-01', periods=n_obs, freq='B')
    stocks = [f'S{i:03d}' for i in range(n_stocks)]

    state_dict = {}
    for var in StateDataLoader.ALL_VARIABLES:
        state_dict[var] = rng.normal(0, 1, n_obs)
    t = np.arange(n_obs)
    state_dict['market_turnover'] = (
        1.5 * np.sin(2 * np.pi * t / 50.0) + rng.normal(0, 0.1, n_obs)
    )
    state_data = pd.DataFrame(state_dict, index=dates)

    regime_labels = np.zeros(n_obs, dtype=int)
    regime_labels[n_obs // 2:] = 1

    f_vals = rng.normal(0, 1, (n_stocks, n_obs))
    factor_returns = {
        'factor_dep': pd.DataFrame(f_vals, index=stocks, columns=dates)
    }
    beta = 0.5
    mt = state_data['market_turnover'].values
    fwd_vals = (
        beta * np.outer(mt, np.ones(n_stocks)) * f_vals.T
        + rng.normal(0, 0.3, (n_obs, n_stocks))
    )
    fwd_returns = pd.DataFrame(fwd_vals, index=dates, columns=stocks)
    return factor_returns, state_data, regime_labels, fwd_returns
```

### 4.2 `test_12` 修改 + 新增 `test_13`

`test_12_known_state_dependency` 加 `standardize=False`，保留 raw 口径的 ramp 水平依赖：

```python
analyzer = StateConditionedAnalyzer(
    enable=True, min_obs_per_cell=30, n_lags=3, standardize=False,
)
```

新增 `test_13_standardized_known_dependency`：

```python
def test_13_standardized_known_dependency(self):
    """平稳状态 + 默认 as-of z：market_turnover β 仍显著。"""
    from factor_pipeline.backtest.state_conditioned_performance import (
        StateConditionedAnalyzer,
    )
    fr, sd, rl, fwd = make_stationary_state_dependent_data()
    analyzer = StateConditionedAnalyzer(
        enable=True, min_obs_per_cell=30, n_lags=3,
    )
    analyzer.fit(fr, sd, rl, fwd)
    result = analyzer.factor_return_regression('factor_dep')
    assert 'market_turnover' in result['betas']
    assert abs(result['betas']['market_turnover']) > 0.01
    assert result['beta_pvalues']['market_turnover'] < 0.10
```

> **fixture 风险**：若 Step 9 实测正弦 fixture 在 `p<0.10` 上不显著，改为用 `analyzer._standardize_state_data(sd)` 生成 z、再以 z 构造 `fwd_returns`；**不得放宽阈值**，并在 `out/p035_coef_diff.md` 记录选择。

### 4.3 T035-1~11 映射

| Spec ID | 测试方法 | 核心断言 |
|---------|---------|---------|
| T035-1 | `test_14_docstring_attribution` | 模块 / 类 / 方法 doc 均无 `Ferson & Schadt`；方法含 `Ferson & Harvey 1991` |
| T035-2 | `test_15_default_standardization_diagnostics` | `standardized=True` / `standardize_mode='rolling'` / `zscore_window=12`；VIF ≥ 1 或 None |
| T035-3 | `test_16_standardization_no_lookahead` | 改未来行后，`t < cut` 的 X 逐值不变 |
| T035-4 | `test_17_legacy_raw_reproduction` | `standardize=False` 的 X 与手工 `shift(1)+dropna` 逐值相等 |
| T035-5 | `test_18_expanding_and_invalid_config` | expanding 可运行；非法 mode / `zscore_window<2`（`__init__`）与 `len(state_data) < zscore_window`（`fit`）抛 `ValueError` |
| T035-6 | `test_19_zero_variance_window` | 常数列 z 全 NaN、无 inf；回归返回 `{'error': ...}` |
| T035-7 | `test_20_regime_label_validation` | 长度 / 2-D / NaN / Series 索引不符 → `ValueError`；正确 Series 通过 |
| T035-8 | `test_21_date_alignment_validation` | `fwd_returns` / `factor_returns` 日期轴不符、乱序 / 重复索引 / 重复列 → `ValueError`；`enable=False` 不校验 |
| T035-9 | `test_22_diagnostics_additive_and_vif` | 既有 10 键 + 新增 4 键；正常面板 VIF ≥ 1；重复列 VIF `inf` |
| T035-10 | `test_12`（raw）+ `test_13`（默认 z） | 两者均 `abs(beta)>0.01` 且 `p<0.10` |
| T035-11 | `test_23_performance_matrix_guard` | 篡改 `_fwd_returns` 长度后 `compute_performance_matrix` 抛 `ValueError` |

**关键测试骨架（T035-3）**：

```python
def test_16_standardization_no_lookahead(self):
    from factor_pipeline.backtest.state_conditioned_performance import (
        StateConditionedAnalyzer,
    )
    fr, sd, rl, fwd = make_e8_data(n_obs=300)
    analyzer = StateConditionedAnalyzer(enable=True)
    analyzer.fit(fr, sd, rl, fwd)
    y = fwd.mean(axis=1)
    _, x_before = analyzer._prepare_regression_data(y)

    cut = sd.index[200]
    sd_future = sd.copy()
    sd_future.loc[cut:, :] = 999.0
    analyzer2 = StateConditionedAnalyzer(enable=True)
    analyzer2.fit(fr, sd_future, rl, fwd)
    _, x_after = analyzer2._prepare_regression_data(y)

    pd.testing.assert_frame_equal(
        x_before.loc[x_before.index < cut],
        x_after.loc[x_after.index < cut],
    )
```

**关键测试骨架（T035-4）**：

```python
def test_17_legacy_raw_reproduction(self):
    from factor_pipeline.backtest.state_conditioned_performance import (
        StateConditionedAnalyzer,
    )
    fr, sd, rl, fwd = make_e8_data()
    analyzer = StateConditionedAnalyzer(enable=True, standardize=False)
    analyzer.fit(fr, sd, rl, fwd)
    y = fwd.mean(axis=1)
    _, x_actual = analyzer._prepare_regression_data(y)

    lagged = sd.shift(1)
    common = y.index.intersection(lagged.index)
    expected = lagged.loc[common].dropna()
    pd.testing.assert_frame_equal(x_actual, expected)
```

**关键测试骨架（T035-9 重复列 VIF）**：

```python
def test_22_diagnostics_additive_and_vif(self):
    fr, sd, rl, fwd = make_e8_data()
    analyzer = StateConditionedAnalyzer(enable=True)
    analyzer.fit(fr, sd, rl, fwd)
    diag = analyzer.get_diagnostics()
    for key in ('standardized', 'standardize_mode', 'zscore_window',
                'state_vif_max'):
        assert key in diag
    assert diag['state_vif_max'] is None or diag['state_vif_max'] >= 1.0

    sd_dup = sd.copy()
    sd_dup['market_turnover_copy'] = sd_dup['market_turnover']
    analyzer2 = StateConditionedAnalyzer(enable=True)
    analyzer2.fit(fr, sd_dup, rl, fwd)
    assert math.isinf(analyzer2.get_diagnostics()['state_vif_max'])
```

**测试文件头部新增**：

```python
import inspect
import math
```

### 4.4 命令

```powershell
# 定向
python -m pytest tests/test_backtest/test_state_conditioned_performance.py -q

# 全量（Step 9 收口）
python -m pytest tests -q
```

---

## 5. before/after 系数快照与 diff

### 5.1 新脚本 `scripts/p035_coef_snapshot.py`

**目的**：为默认标准化提供数值归因证据；不是生产代码，不被包导入。

**数据**：优先真实 12 状态面板；若不可得，用固定 seed 的 **6 因子合成面板**（300 交易日 × 100 股票 × 12 状态变量），并在输出中标注 `panel=synthetic`。禁止把合成读数写成真实 A 股结论。

**模式**：

```powershell
python scripts/p035_coef_snapshot.py --mode before --output out/p035_coef_before.json
python scripts/p035_coef_snapshot.py --mode after  --output out/p035_coef_after.json
python scripts/p035_coef_snapshot.py --compare out/p035_coef_before.json out/p035_coef_after.json --output out/p035_coef_diff.md
```

**签名兼容**：`--mode before` 用 `inspect.signature(StateConditionedAnalyzer).parameters` 判断是否存在 `standardize`：
- 存在 → 显式 `standardize=False`（复现旧口径）；
- 不存在（改动前）→ 不传该参数。

`--mode after` 必须传 `standardize=True, standardize_mode='rolling', zscore_window=12`；若签名不存在则该模式报错并提示「先实施 §3」。

**记录字段**（每因子 × 双轨）：

```json
{
  "panel": "synthetic",
  "seed": 35,
  "mode": "before",
  "factors": {
    "factor_1": {
      "R_factor_on_state": {
        "alpha": 0.0, "alpha_pvalue": 0.0,
        "betas": {}, "beta_pvalues": {},
        "r_squared": 0.0, "n_observations": 300
      },
      "IC_on_state": {
        "alpha_ic": 0.0, "gammas": {}, "gamma_pvalues": {},
        "r_squared": 0.0, "n_observations": 300
      }
    }
  }
}
```

**compare 输出**（`out/p035_coef_diff.md`）：
1. 样本变化：`n_observations` before/after，expected delta **−11**（before 299 → after 288；绝对损失 12 = 11 warm-up + 1 shift）；
2. 系数变化：每系数 `delta` / `rel_delta`；
3. 显著性变化：`p` 跨 0.05 / 0.10 的项；
4. 归因标签：`sample`（warm-up）/ `scale`（z 尺度）/ `collinearity`（VIF 变化）/ `unexplained`。

### 5.2 执行顺序（关键）

1. **先写脚本**，在**未改模块**时跑 `--mode before` → `out/p035_coef_before.json`；
2. 再实施 §3、跑定向测试；
3. 跑 `--mode after` → `out/p035_coef_after.json`；
4. `--compare` → `out/p035_coef_diff.md`；
5. 用 `test_17` 机械验证 `standardize=False` 与旧口径逐值一致（legacy 保真）。

> 若先改代码再跑 before，`--mode before` 会走 `standardize=False`，行为等价于旧口径；但**首次 before 必须在改码前采集**，避免默认值变更污染证据。

---

## 6. 不变式验证矩阵

| 不变式（DESIGN §8） | 实施位置 | 验证 |
|--------------------|---------|------|
| INV-1 无前视 | `_standardize_state_data` + `_prepare_regression_data` L224 | T035-3 |
| INV-2 逐变量、无行内零和 | `_standardize_state_data`（按列 rolling / expanding） | T035-2 / 代码审查 |
| INV-3 旧口径保真 | `standardize=False` 时 `_state_data_for_regression is _state_data` | T035-4 |
| INV-4 `enable=False` no-op | `fit` 首行 `if not self.enable: return self` | 既有 `test_11` |
| INV-5 对齐 | `_validate_inputs` | T035-7 / T035-8 |
| INV-6 无静默错位 | `compute_performance_matrix` 二次守卫 | T035-11 |
| INV-7 归属 | 模块 / 类 / 方法 docstring | T035-1 |
| INV-8 诊断兼容 | `get_diagnostics` 既有 10 键 + 新增 4 键 | T035-9 / 既有 `test_10` |
| INV-9 数值安全 | 零方差 → NaN；VIF 允许 inf 但不入回归 | T035-6 / T035-9 |
| INV-10 依赖不变 | 只用 numpy / pandas / statsmodels / scipy | Step 6 依赖核对 |

---

## 7. 版本与文档

### 7.1 版本 3.11.4 → 3.11.5（6 锚点）

| 锚点 | 位置 | 现值 | 目标 |
|------|------|------|------|
| 包版本 | `__init__.py:58` | `3.11.4` | `3.11.5` |
| 配置默认 | `config_v2.py:371` | `3.11.4` | `3.11.5` |
| 报告版本 | `reporting.py:40` | `3.11.4` | `3.11.5` |
| 构建版本 | `pyproject.toml:7` | `3.11.4` | `3.11.5` |
| 版本测试 | `tests/test_fix3_version_unification.py:34` | `3.11.4` | `3.11.5` |
| 手工验证 | `tests/test_backtest/verify_fix3_manual.py:21` | `3.11.4` | `3.11.5` |

### 7.2 CHANGELOG

新增条目（放在 v3.11.4 之上）：

```markdown
## v3.11.5 — E8 状态变量 as-of z + FH 1991 归属 + 标签/日期校验（P-035）(已实施, 2026-12-01)

- `StateConditionedAnalyzer` 默认对 12 状态变量做逐变量 as-of z-score
  （rolling W=12 / expanding 可选）；`standardize=False` 精确回退旧口径。
- 删除 `factor_return_regression` 的 Ferson-Schadt 1996 署名，改为
  Ferson-Harvey 1991 条件可预测性 / Ferson 2003。
- `regime_labels` / `state_data` / `fwd_returns` / `factor_returns` 日期轴严格校验；
  `compute_performance_matrix` 增二次对齐守卫。
- `get_diagnostics` 10 → 14 键（`standardized` / `standardize_mode` /
  `zscore_window` / `state_vif_max`）。
- 行为变更：显式 `enable=True` 的调用者默认进入标准化口径；`enable=False` 不变。
```

### 7.3 台账

- P-035 行 status → `done`；补 IMPLEMENTATION / CHECKLIST 链接、定向 / 全量回归读数、before/after diff 读数。
- 优先级视图 P2 行同步。

---

## 8. 风险与回退

| 风险 | 触发条件 | 回退 / 缓解 |
|------|---------|------------|
| 默认标准化改变系数 | 显式 `enable=True` 的调用者 | `standardize=False` 即时回退；CHANGELOG + diff 披露 |
| warm-up 后样本不足 | 回归 `n_observations < min_obs_per_cell` | 诊断 / diff 记录；U-2 触发（改 expanding 或按因子披露） |
| `test_13` 正弦依赖不显著 | `p >= 0.10` | 改用 `_standardize_state_data` 生成 z 构造 fwd；不放宽阈值 |
| 严格校验破坏外部调用 | 日期乱序 / 标签长度不符 | 错误信息给出行数 / 首个不匹配日期；`enable=False` 不受影响 |
| VIF `inf` 序列化问题 | 诊断被 `json.dumps` | 允许 `inf`（仓内先例）；若下游严格要求有限值，Step 9 记录并另开 U |
| 行号漂移导致误改 | 实施顺序变化 | 按唯一代码片段定位；§2 锚点仅作改动前参考 |

**回退**：代码层 `git revert` 单提交即可；运行时层 `standardize=False`；无数据迁移、无 schema 变更。

---

## 9. Step 6 Review（自查，2026-12-01）

### 9.1 门禁核对

- [x] **依赖**：零新增运行时依赖；仅 numpy / pandas / statsmodels / scipy（均为现有依赖）。
- [x] **接口签名**：`fit` / `compute_performance_matrix` / `factor_return_regression` / `ic_on_state_regression` / `get_diagnostics` 不变；`__init__` 只加 3 个可选参数。
- [x] **设计与实施对齐**：D1/D2/D3 → §3.2 + §3.4；D4 → §3.3 + §3.5；D5 → §3.7；D6 → §3.1；D7/D8 → §3.8；D9 → §4.2。
- [x] **低效操作**：§3.9 已列；标准化一次计算、VIF 仅诊断、向量化 rolling。
- [x] **测试映射**：T035-1~11 全部有唯一测试方法（§4.3）；`test_12` 迁移有理由。

### 9.2 测试迁移风险

- `test_12` 改为 `standardize=False`：保留 raw ramp 水平依赖；默认路径由 `test_13` 覆盖。
- 其余 11 个既有测试断言不变；`test_10` 仍断言 `n_state_variables == 12`（诊断取 raw 列数）。
- `test_09` BH-FDR `n_tests > 0`：12 列 × 2 因子 × 2 轨仍有充足 p 值。

### 9.3 发现与处置

| # | 级别 | 发现 | 处置 |
|---|------|------|------|
| P3-1 | P3 | `_compute_vif_max` 对含 `inf` 的行或列可能触发 `lstsq` 不收敛 / NaN R² | 已加 `np.isfinite` 行过滤 + `np.isfinite(r2)` 跳过（§3.8） |
| P3-2 | P3 | `test_13` 正弦 fixture 的显著性在实现前无法机械保证 | 已在 §4.2 写明替代构造；不放宽阈值 |
| P3-3 | P3 | 新增方法导致行号整体下移 | 已在 §2 行号纪律 + §8 风险表登记 |
| P3-4 | P3 | 异构复核：§3.2 骨架缺 `__init__` docstring，DESIGN §4.1 已定义（现状无 docstring，属新增） | 已在 §3.2 补说明 |
| P3-5 | P3 | 异构复核：DESIGN D4 要求错误信息含「首个不匹配日期（适用时）」，§3.3 三处索引校验骨架只报行数 | 已补 `_first_mismatch` helper + fwd_returns 示例 + 边界说明（§3.3） |
| P3-6 | P3 | 异构复核：§3.5 缩写 docstring 若照抄会丢失原 Args 四项文档 | 已改为「采用 DESIGN §4.2 全文」（§3.5） |
| P3-7 | P3 | 异构复核：DESIGN §7 行「`len(state_data) < zscore_window` → fit 抛 ValueError」无测试覆盖 | 已并入 T035-5 / `test_18`（§4.3） |

### 9.4 结论

- **自查（2026-12-01）**：PASS_WITH_FIXES（2×P3 已修 + 1×P3 已注明），无 P1/P2。
- **异构复核（2026-12-01，换模型）**：PASS_WITH_FIXES（4×P3 已修）→ v1.1 verified。复核面：§2 锚点逐条命中；骨架逐段可运行性复核（`sd.where(sd>1e-12)` 零方差→NaN 无 inf；VIF min-norm 解 + 手工残差，不依赖 `lstsq` residuals；test_16 尾段全 999 窗口 sd=0→NaN 仅影响 cut 之后行，断言域不受影响；test_17 手工复算与实现逐行对齐）；demo 兼容实证（`returns` index=dates，`notebooks/demo_v3_3_0.py` L166-L169，且 `compute_performance_matrix` 不消费 state 值）；fixture 信噪比估算（R_factor≈1.8·mt、噪声≈0.047）支持 test_13 显著性；六锚点现值 3.11.4 / 基线 2316-36-0 / 零新增依赖 / 五个公开方法签名不变，均与 DESIGN 一致。

---

## 10. 实施步骤（Step 9 执行顺序）

1. **Before 快照**：新建 `scripts/p035_coef_snapshot.py`，在未改模块前跑 `--mode before` → `out/p035_coef_before.json`。
2. **TDD Red**：改 `test_12` + 新增 `test_13`~`test_23`；跑定向，确认新用例因缺参数 / 缺校验而失败。
3. **模块改造**：按 §3.1 → §3.2 → §3.3 → §3.4 → §3.5 → §3.6 → §3.7 → §3.8 顺序落代码。
4. **定向绿**：`python -m pytest tests/test_backtest/test_state_conditioned_performance.py -q` 全绿。
5. **After 快照 + diff**：跑 `--mode after` + `--compare` → `out/p035_coef_diff.md`；核 `n_observations` 与 legacy 保真。
6. **全量回归**：`python -m pytest tests -q`，目标 **0 新增失败**（基线 2316/36/0）。
7. **版本 / 文档**：6 锚点 → 3.11.5；CHANGELOG；PROGRESS 回填；`out/p035_*.log` 留证。
8. **Step 10**：ADD 审计 + E-TODO 门禁 + CHECKLIST 勾选。

**证据出口**：

```
out/p035_coef_before.json
out/p035_coef_after.json
out/p035_coef_diff.md
out/p035_targeted_tests.log
out/p035_full_regression.log
```

---

**Review 签字**: _________ 日期: _________
