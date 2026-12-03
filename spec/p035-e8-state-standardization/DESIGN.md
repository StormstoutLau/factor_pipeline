# P-035 设计 — E8 状态条件性能三缺陷（DESIGN）

---
id: p035-e8-state-standardization-DESIGN
type: design
version: 1.1
status: verified
date: 2026-12-01
depends: [p035-e8-state-standardization-RESEARCH]
upstream: docs/private/REVIEW_V3.3.0_STRICT.md §3.6
---

> **Feature**: `backtest/state_conditioned_performance.py` 的 E8 状态条件性能分析——状态变量标准化、Ferson-Schadt 署名纠正、`regime_labels` / 日期索引校验
> **创建日期**: 2026-12-01
> **状态**: verified（Step 4 自查 PASS + 异构复核 PASS_WITH_FIXES（2×P3 已修），见 §9.4）
> **Spec 步骤**: Step 3-4
> **基于调研**: [RESEARCH.md](./RESEARCH.md)（v1.1 verified；F-1~F-8 + E-1~E-9 + U-1 关闭 / U-2~U-5 登记）
> **批次档位**: **T1**（`backtest/` + `tests/`；Layer-1 运行时改动）
> **包版本**: 3.11.4 → **3.11.5**（patch：标准化口径 + 校验；默认 opt-in 行为变更留痕）

---

## 1. 设计目标

把 P-035 的三项缺陷写死为可实施、可审计的设计：

1. **标准化**：12 个状态变量改为**逐变量 as-of z-score**（默认 rolling W=12；可选 expanding），消除量纲差异，同时不引入前视、不做同日行内 z（D1-D3）。
2. **署名**：删除 `factor_return_regression` 的 Ferson-Schadt 1996 署名，改为 Ferson-Harvey 1991 条件可预测性 / Ferson 2003 记号；明确「无基准收益、无交互项」（D6）。
3. **校验**：`regime_labels` 的 1-D / 长度 / 索引校验 + `state_data` / `fwd_returns` / `factor_returns` 日期轴一致性校验，消除 `(N,T)` / `(T,N)` 位置索引静默错位（D4-D5）。
4. **披露**：诊断键加法式新增标准化配置与 VIF 上限；`standardize=False` 精确保留旧口径（D7-D8）。

**职责外（不回答）**：`StateDataLoader` 的数据源 / 频率；`MarkovRegimeIdentifier` 的体制识别；`R_factor` 多空构造；HAC 滞后与 BH-FDR 口径；PCA 降维；默认回测管线（`run`）数值。

---

## 2. 设计依据

### 2.1 调研结论

| 调研发现 | 设计决策 | 引用 |
|---------|---------|------|
| F-1 方法 docstring 仍标 FS 1996，模块 / 类已标 Ferson 2003 | D6 删除 FS 1996，统一为 FH 1991 / Ferson 2003 | RESEARCH §3.3 |
| F-2 / F-5 原始量纲直接进含截距 OLS，系数不可比、无共线性披露 | D1-D3 逐变量 as-of z；D8 VIF 披露 | RESEARCH §3.2 / §4.2 |
| F-3 `regime_labels` 无校验 | D4 严格校验 | RESEARCH §3.1 |
| F-4 `iloc[:, mask]` 位置索引静默错位 | D4 + D5 双重对齐守卫 | RESEARCH §3.1 |
| E-5 行内 z 零和 → `[1,Z]` 秩 `12/13`、条件数 `3.9e15` | D3 禁止行内 z 进入 OLS；仅登记展示用途 U-3 | RESEARCH §3.4 |
| E-6 全样本逐列 z 有前视，只保斜率 t / p | D2 只允许 as-of rolling / expanding | RESEARCH §3.4 |
| E-3 / E-4 Qlib `ZScoreNorm` 只用 fit 区间；`CSZScoreNorm` 是同日跨股票 | D2 逐变量 as-of；不把「截面」误读为跨变量 | RESEARCH §3.4 |
| F-6 / F-7 消费面仅 demo + 12 测试，日期轴一致 | D4 严格校验可行 | RESEARCH §3.6 |
| F-8 诊断键只增不改，测试仅断言 3 键 | D7 加法式披露 | RESEARCH §3.6 |
| RESEARCH §6.3 风险「趋势型状态被 z 去除水平」 | D9 拆分 legacy（raw）/ standardized（平稳）两条已知依赖测试 | RESEARCH §6.3 |

### 2.2 相关 ADR

（无——仓内未建立 ADR 目录；本 feature 的裁决记录见 RESEARCH §6.4 U-1 与本文 §3。）

### 2.3 职责边界

- **职责内**：`StateConditionedAnalyzer` 的输入校验、状态变量标准化、回归设计矩阵、诊断披露、docstring 归属。
- **职责外**：状态数据加载 / 频率对齐（`StateDataLoader`）、体制识别（`MarkovRegimeIdentifier`）、因子多空构造、HAC / BH-FDR 口径、PCA。
- **不越界**：不改变 `compute_performance_matrix` 的 IC / 多空收益定义；不改变 `enable=False` 的 no-op 语义；不引入新的研究方法范式。

---

## 3. 设计决策

### D1｜标准化对象与默认开关

- `__init__` 新增 `standardize: bool = True`。
- 默认开启：12 个状态变量进入回归前，逐列做 as-of z-score。
- `standardize=False` 时完全走旧口径（raw `shift(1)` + `dropna`），用于复现与对照。
- **默认行为变更留痕**：DESIGN、CHANGELOG、Step 9 before/after diff 三处披露；系数解释从「每 1 原始单位」变为「每 1 个历史标准差」。对默认 `enable=False` 的用户无影响；变更只作用于显式 `enable=True` 的调用者。

### D2｜标准化口径：逐变量 as-of z

- 新增 `standardize_mode: str = 'rolling'`，取值 `{'rolling', 'expanding'}`。
- 新增 `zscore_window: int = 12`：
  - `rolling`：`window=W, min_periods=W`；
  - `expanding`：`min_periods=W`（W 作为 warm-up 最小样本）。
- 公式（逐列 `j`）：
  `μ_{j,t} = mean(S_{j,t−W+1..t})`，`σ_{j,t} = std(S_{j,t−W+1..t}, ddof=1)`，
  `z_{j,t} = (S_{j,t} − μ_{j,t}) / σ_{j,t}`，当 `σ_{j,t} ≤ 1e-12` 时置 `NaN`。
- **时点**：先在原始面板上标准化，再沿用 `_prepare_regression_data` 的 `shift(1)`。因此回归量 `z_{j,t−1}` 只使用 `≤ t−1` 的数据，满足 as-of。
- **不做**：不全样本 z（前视）、不 winsorize、不 fillna；NaN 交给既有 `dropna()`。
- 若 `standardize=True` 且 `len(state_data) < zscore_window`，`fit` 抛 `ValueError`（标准化无法产生任何有效窗口）。

### D3｜禁止同日行内 z

- 不提供 `standardize_mode='cross_sectional'` / `'row'`。
- 理由：`Σ_j z_j ≡ 0`，含截距 OLS 精确共线（`rank 12/13`，条件数 `3.9e15`）；只能保留相对信息。
- 若未来需要「单一复合状态指数」，登记 U-3；实现时必须声明「仅展示、不进入含截距 OLS」，或删截距 / 删一个变量 / 施加 `1ᵀβ=0` 约束。

### D4｜输入校验（fit）

新增 `_validate_inputs(...) -> np.ndarray`，在 `enable=True` 的 `fit` 开头调用：

| 对象 | 校验 | 失败 |
|------|------|------|
| `state_data` | `DataFrame`；`DatetimeIndex`；索引唯一；索引单调递增；列名唯一；全列为数值型 | `ValueError` |
| `state_data` 长度 | `>= zscore_window`（仅 `standardize=True`） | `ValueError` |
| `fwd_returns` | `DataFrame`；`index.equals(state_data.index)` | `ValueError` |
| `factor_returns` | 非空 `dict`；每个值为 `DataFrame`；`columns.equals(state_data.index)` | `ValueError` |
| `regime_labels` | 1-D；不含 NaN；长度 `== len(state_data)`；若为 `Series`，`index.equals(state_data.index)` | `ValueError` |
| `enable=False` | 直接返回 `self`，不校验、不存储 | 保持旧语义 |

- `regime_labels` 若为 `Series`，校验后取 `.to_numpy()`；若为 `ndarray/list`，按**位置**解释（与 `state_data` 同序）。位置语义在 docstring 中显式写明。
- 错误信息包含：对象名、期望值、实际值、首个不匹配日期（适用时）。

### D5｜`compute_performance_matrix` 的二次对齐守卫

- 在方法开头新增：
  - `len(self._regime_labels) == len(self._fwd_returns)`；
  - 每个 `factor_returns[fname].shape[1] == len(self._regime_labels)`。
- 不符则 `ValueError`。这防止 `fit` 之后外部对 `_factor_returns` / `_fwd_returns` 的原地修改导致 `iloc[:, mask]` 静默错位。
- 不改 IC / 多空收益的计算逻辑。

### D6｜docstring 归属纠正

- 模块 docstring L5：`(Ferson & Harvey 1991 条件可预测性；记号见 Ferson 2003)`。
- 类 docstring L35：`(主, Ferson & Harvey 1991 条件可预测性；记号见 Ferson 2003)`。
- `factor_return_regression` docstring L238：删除 `Ferson & Schadt 1996 条件绩效评估, JF 51(2), 425-461`；
  改为 `Ferson & Harvey 1991 条件可预测性回归；记号见 Ferson 2003`，并补一句：
  「本实现无基准收益 `r_b` 与 `z_t ⊗ r_b` 交互项，故不宣称 FS 1996 条件绩效模型。」
- `ic_on_state_regression` 保持「项目认识论」表述，不新增学术署名。

### D7｜诊断披露（加法式）

`get_diagnostics()` 从 10 键扩到 **14 键**，新增：

| 键 | 类型 | 语义 |
|----|------|------|
| `standardized` | `bool` | 是否启用标准化（= 配置值） |
| `standardize_mode` | `str \| None` | `'rolling'` / `'expanding'`；`standardize=False` 时为 `None` |
| `zscore_window` | `int \| None` | 窗口 / warm-up；`standardize=False` 时为 `None` |
| `state_vif_max` | `float \| None` | 标准化（或 raw）滞后状态矩阵的最大 VIF；不可计算时 `None`；共线时可为 `inf` |

- 既有 10 键保持不变；不删除、不改名。
- `state_vif_max` 在 `get_diagnostics()` 调用时计算（12 列以内，成本可忽略）；不写入 `fit` 热路径。

### D8｜VIF 披露，不引入 PCA

- 新增 `_compute_vif_max(X: pd.DataFrame) -> Optional[float]`：
  - `X` 为 `_state_data_for_regression.shift(1).dropna()`；
  - 对每列 `j`，用其余列 + 截距做 OLS，`VIF_j = 1/(1−R²_j)`；
  - 若 `R²_j ≥ 1−1e-12` → 返回 `inf`；若所有列方差为 0 → `None`；
  - 否则返回 `max(VIF_j)`。
- 不实现 PCA；登记 U-4（触发条件：`state_vif_max > 10` 或条件数 `> 1e3`）。
- `standardize=False` 时同样计算 VIF（VIF 对列缩放不变），用于对照。

### D9｜测试迁移：`test_12` 保留 legacy 路径

- `test_12_known_state_dependency` 使用 `standardize=False`，继续验证 raw 口径的已知依赖（原始 ramp 的**水平**依赖）。
- 新增 `test_13_standardized_known_dependency`（已知依赖对的默认路径用例）：用**平稳**状态（正弦 + 噪声）生成 `R_factor`，在默认 `standardize=True` 下验证 β 显著。
- 其余 T035-1~T035-11 断言按 §10.3 落为独立用例，不复用 `test_12` 的数据生成。
- `make_state_dependent_data` 保持不变（供 raw 用例）；新增 `make_stationary_state_dependent_data`（正弦 + 噪声）供默认标准化用例。
- 理由：rolling / expanding z 会去除趋势型状态的局部水平；ramp fixture 在默认口径下可能失去显著性，这是标准化的预期行为，不是回归 bug。legacy 测试与标准化测试分别覆盖两条路径。

---

## 4. 接口定义

### 4.1 `StateConditionedAnalyzer.__init__`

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
    """
    Args:
        alpha: 显著性水平。
        correction: 多重检验校正方法。
        min_obs_per_cell: 每格 / 每次回归最小观测数。
        n_lags: Newey-West HAC 最大滞后。
        enable: 是否启用（默认 False，opt-in）。
        standardize: 是否对状态变量做逐变量 as-of z-score（默认 True）。
        standardize_mode: 'rolling'（默认）或 'expanding'。
        zscore_window: rolling 窗口 / expanding warm-up 最小样本，默认 12。

    Raises:
        ValueError: standardize_mode 非法，或 zscore_window < 2。
    """
```

- 新增字段：`self.standardize`、`self.standardize_mode`、`self.zscore_window`、`self._state_data_for_regression`。
- `__init__` 内校验：`standardize_mode in {'rolling', 'expanding'}`；`zscore_window >= 2`。即使 `standardize=False` 也校验配置（fail-fast，避免隐藏的非法配置）。

### 4.2 `fit`

```python
def fit(
    self,
    factor_returns: Dict[str, pd.DataFrame],
    state_data: pd.DataFrame,
    regime_labels: np.ndarray,
    fwd_returns: pd.DataFrame,
) -> 'StateConditionedAnalyzer':
    """拟合状态条件分析。

    Args:
        factor_returns: {因子名: (N_stocks, T_dates) DataFrame}，columns 必须与 state_data.index 同序等长。
        state_data: (T, 12) 状态变量，DatetimeIndex 唯一且单调递增。
        regime_labels: (T,) 体制标签；ndarray 按位置对齐，Series 按索引对齐。
        fwd_returns: (T, N_stocks) 前向收益，index 必须与 state_data.index 完全一致。

    Raises:
        ValueError: 形状 / 索引 / 标签不一致，或 state_data 长度小于 zscore_window。
    """
```

- 签名不变；行为新增校验与标准化缓存。
- 存储：`self._state_data = state_data`（raw）；`self._state_data_for_regression = standardized or raw`；`self._regime_labels = validated_labels`。
- `enable=False` 时直接 `return self`（不校验、不存储）。

### 4.3 私有方法

```python
def _validate_inputs(
    self,
    factor_returns: Dict[str, pd.DataFrame],
    state_data: pd.DataFrame,
    regime_labels,
    fwd_returns: pd.DataFrame,
) -> np.ndarray:
    """校验输入并返回一维体制标签数组。"""

def _standardize_state_data(self, state_data: pd.DataFrame) -> pd.DataFrame:
    """逐变量 as-of z-score；standardize=False 时原样返回。"""

def _compute_vif_max(self, X: pd.DataFrame) -> Optional[float]:
    """返回设计矩阵的最大 VIF；不可计算时 None，共线时 inf。"""
```

### 4.4 `get_diagnostics`

- 返回键从 10 → 14；新增键见 D7。
- `fitted=False` 分支仍返回 `{'enabled': self.enable, 'fitted': False}`，不新增键。

---

## 5. 替代方案

> **编号映射**（与 RESEARCH §4.2 对照）：本文 A = RESEARCH 的 A+B 合并（rolling / expanding 同族，均采纳）；B = RESEARCH C；C = RESEARCH D；D 与 E 对应 RESEARCH 方案 E 的两个半边（D 整体否决，其 VIF 披露半边单独经 §3 D8 采纳；E = PCA 本批否决）。

### 5.1 方案 A：逐变量 as-of rolling / expanding z（选择）

- **描述**：每个状态变量用自身历史（只用 `≤ t`）估均值 / 标准差；先标准化、后 `shift(1)`。
- **优点**：无前视；保留每个变量的独立信息；系数可比；与 Qlib `ZScoreNorm` 的 as-of 纪律一致。
- **缺点**：warm-up 丢样本；窗口是超参数；趋势型状态的水平信息被去除。
- **选择理由**：唯一同时满足「无前视 + 满秩 + 可解释」的方案；默认窗口 W=12 可配。

### 5.2 方案 B：同日 12 变量行内 z（否决）

- **描述**：每期对 12 个变量做行内 z。
- **优点**：无前视；每期量纲统一。
- **缺点**：`Σ_j z_j ≡ 0`，含截距 OLS 秩亏（`12/13`，条件数 `3.9e15`）；只保留相对信息；系数不可识别。
- **否决理由**：数学上不可识别；只能用于展示型复合指数（U-3）。

### 5.3 方案 C：全样本逐列 z（否决）

- **描述**：用全样本均值 / 标准差标准化每一列。
- **优点**：满秩；斜率 `t` / `p` / `R²` 不变。
- **缺点**：使用未来信息；截距与 `alpha_pvalue` 改变（数值：截距 t `17.7027 → 2.4599`）；不满足 as-of。
- **否决理由**：前视；与条件绩效的时点语义冲突。

### 5.4 方案 D：原始量纲 + 仅 VIF 披露（否决）

- **描述**：不标准化，只输出 VIF / 条件数。
- **优点**：零行为变更；实现最小。
- **缺点**：系数仍不可跨变量比较；评审缺陷 ② 未闭环。
- **否决理由**：标准化是缺陷 ② 的核心，VIF 只是披露。

### 5.5 方案 E：PCA 降维（本批否决）

- **描述**：对 12 个状态变量做 PCA，取前 k 个主成分。
- **优点**：彻底消除共线性；降维。
- **缺点**：主成分不可解释；需要选择 k；改变回归语义；增加测试面。
- **否决理由**：超出本批 patch 范围；登记 U-4，触发条件为 VIF 越线。

---

## 6. 数据结构

### 6.1 配置字段

| 字段 | 类型 | 默认 | 语义 |
|------|------|------|------|
| `standardize` | `bool` | `True` | 是否启用逐变量 as-of z |
| `standardize_mode` | `str` | `'rolling'` | `'rolling'` / `'expanding'` |
| `zscore_window` | `int` | `12` | rolling 窗口 / expanding warm-up |
| `_state_data` | `Optional[pd.DataFrame]` | `None` | 原始状态面板 |
| `_state_data_for_regression` | `Optional[pd.DataFrame]` | `None` | 标准化后的面板（或 raw） |
| `_regime_labels` | `Optional[np.ndarray]` | `None` | 校验后的 1-D 标签 |

### 6.2 诊断字典（fitted=True）

```python
{
    'enabled': bool,
    'fitted': True,
    'n_factors': int,
    'n_state_variables': int,
    'n_regimes': int,
    'n_observations': int,
    'min_obs_per_cell': int,
    'n_lags': int,
    'correction': str,
    'n_regression_results': int,
    # 新增（D7）
    'standardized': bool,
    'standardize_mode': Optional[str],
    'zscore_window': Optional[int],
    'state_vif_max': Optional[float],
}
```

---

## 7. 错误处理

| 错误场景 | 处理方式 | 用户可见信息 |
|---------|---------|------------|
| `standardize_mode` 非法 | `__init__` 抛 `ValueError` | 列出合法取值 |
| `zscore_window < 2` | `__init__` 抛 `ValueError` | 要求 `>= 2` |
| `state_data` 非 `DataFrame` / 非 `DatetimeIndex` | `fit` 抛 `ValueError` | 对象名 + 实际类型 |
| 索引重复 / 非单调 | `fit` 抛 `ValueError` | 首个重复 / 逆序位置 |
| 列名重复 | `fit` 抛 `ValueError` | 重复列名 |
| 非数值列 | `fit` 抛 `ValueError` | 列名 |
| `regime_labels` 含 NaN | `fit` 抛 `ValueError` | NaN 位置 |
| `len(state_data) < zscore_window`（且 `standardize=True`） | `fit` 抛 `ValueError` | T 与 W |
| `fwd_returns.index` 与 `state_data.index` 不一致 | `fit` 抛 `ValueError` | 长度 / 首个不匹配日期 |
| `factor_returns[f].columns` 不一致 | `fit` 抛 `ValueError` | 因子名 + 首个不匹配日期 |
| `regime_labels` 非 1-D / 长度不符 | `fit` 抛 `ValueError` | 期望 / 实际形状 |
| `regime_labels` 为 `Series` 但索引不符 | `fit` 抛 `ValueError` | 首个不匹配日期 |
| 窗口内方差为 0 | 该期 z 置 `NaN`，不抛异常 | 回归可能返回 `{'error': 'insufficient observations'}` |
| VIF 不可计算 | `state_vif_max = None` | 诊断键为 `None` |
| 完全共线 | `state_vif_max = inf` | 诊断键为 `inf`（仓内已有先例） |
| `enable=False` | `fit` 直接返回 `self` | 不校验、不报错 |

---

## 8. 不变式（Invariants）

1. **无前视**：标准化参数只使用 `index ≤ t` 的数据；回归量 `X_t` 只含 `index ≤ t−1` 的信息。
2. **逐变量**：标准化按列进行；不存在 `Σ_j z_{j,t} = 0` 的行内约束。
3. **旧口径保真**：`standardize=False` 时 `_prepare_regression_data` 的输出与当前实现逐值相等（raw `shift(1)` + 交集 + `dropna`）。
4. **关闭即 no-op**：`enable=False` 时 `fit` 不校验、不存储、不标准化，返回 `self`；`compute_performance_matrix` 返回空 `DataFrame`。
5. **对齐**：成功 `fit` 后，`len(regime_labels) == len(state_data) == len(fwd_returns)`，且每个 `factor_returns[f].columns.equals(state_data.index)`。
6. **无静默错位**：`compute_performance_matrix` 在任何 `iloc[:, mask]` 之前完成长度 / 日期轴校验；不符即 `ValueError`。
7. **归属**：模块 / 类 / `factor_return_regression` docstring 不含 `Ferson & Schadt`；`factor_return_regression` 明确声明无基准收益与交互项。
8. **诊断兼容**：`get_diagnostics` 既有 10 键不变；新增 4 键只增不改；`fitted=False` 分支不变。
9. **数值安全**：零方差窗口产生 `NaN`，不产生 `inf`；VIF 可为 `inf`，但不参与回归计算。
10. **依赖不变**：不新增运行时依赖；仅使用 numpy / pandas / statsmodels / scipy。

---

## 9. 幻觉抑制审查（Step 4 Review）

### 9.1 设计基于已验证的调研结论

- [x] 所有设计决策可追溯到 RESEARCH.md 的 F / E 编号（见 §2.1）。
- [x] 无未经验证的假设：W=12 登记为 E4 / U-2；Ferson 2003 仅作记号引用。
- [x] 无论证驱动的归因扭曲：FS 1996 署名删除；行内 z 的秩亏有代数证明。

### 9.2 替代方案审查

- [x] 至少列 2 个替代方案（共 5 个）。
- [x] 每个替代方案有明确的否决 / 采纳理由（§5）。

### 9.3 职责边界审查

- [x] 职责边界清晰（§2.3）；只改 `StateConditionedAnalyzer`。
- [x] 不越界吞并数据加载、体制识别、PCA 或其他研究范式。

### 9.4 自查结果

- **结论**：PASS（0×P1 / 0×P2）。
- **P3 已处置**：
  1. 台账行「截面标准化」措辞与方案 A 不一致 → 本文 §3 D2 / D3 与 RESEARCH §1 已显式纠正，PROGRESS 行已同步。
  2. `test_12` 的 ramp fixture 在默认 z 下可能失去水平依赖 → D9 拆为 legacy（raw）与 standardized（平稳）两条测试。
- **异构复核（2026-12-01，换模型）**：PASS_WITH_FIXES（2×P3 已修）→ v1.1 verified。复核面：代码锚点 F-1~F-8 逐条命中；T035-1~11 唯一且与 D1-D9 / INV-1~10 对齐；诊断键 10→14 与代码现状核对；U-2~U-5 四元块齐全；Crossref 重取发现 FH 1991 页码错配（285-315 → 385-415，已在 RESEARCH §5.1 / §7 修正）。修复：① §5 补方案编号映射；② §2.1 补 D9 溯源行。
- **待独立复核**：Step 8 文档一致性复核可对本文与 RESEARCH / 代码锚点做异构比对。

---

## 10. 对实施的输入

### 10.1 关键工程约束

1. **改动面**：`backtest/state_conditioned_performance.py` + `tests/test_backtest/test_state_conditioned_performance.py`；版本六锚点与 CHANGELOG / PROGRESS 在 Step 9-10 回填。
2. **签名兼容**：`fit` / `compute_performance_matrix` / `factor_return_regression` / `ic_on_state_regression` / `get_diagnostics` 签名不变；`__init__` 只加可选参数。
3. **标准化顺序**：先标准化，后 `shift(1)`；不得对 `y`（R_factor / IC）标准化。
4. **HAC / BH-FDR 不变**：`n_lags`、`cov_type='HAC'`、`apply_bh_fdr` 逻辑不动。
5. **测试迁移**：`test_12` 加 `standardize=False`；新增 `test_13` 覆盖默认标准化的已知依赖；其余 T035-1~T035-11 按 §10.3 落为独立用例；原 11 个测试的既有断言不改。
6. **零新依赖**：只使用 numpy / pandas / statsmodels / scipy。
7. **版本**：`3.11.4 → 3.11.5`；六锚点同步（包根 `__init__.py:58`、`config_v2.py:371`、`reporting.py:40`、`pyproject.toml:7`、`tests/test_fix3_version_unification.py:34`、`tests/test_backtest/verify_fix3_manual.py:21`）。
8. **留痕**：Step 9 产出 6 因子 before/after 系数 diff（raw vs as-of z），逐项归因；CHANGELOG 写明默认行为变更与 `standardize=False` 回退。
9. **台账**：P-035 行补 RESEARCH / DESIGN 链接与进度；验收 ② 的「截面」措辞同步为「逐变量 as-of z」。

### 10.2 风险与缓解

| 风险 | 缓解措施 |
|------|---------|
| 默认行为变更影响外部调用 | `enable=False` 默认关闭；`standardize=False` 精确回退；CHANGELOG + diff |
| warm-up 后样本不足 | `min_obs_per_cell` 兜底；U-2 触发条件；错误信息给 T / W |
| 趋势型状态失去水平依赖 | D9 拆分 legacy / standardized 测试；文档说明 z 的经济含义 |
| 低方差窗口 z 爆炸 | 零方差阈值 `1e-12` 置 NaN；回归 `dropna` |
| 严格校验破坏外部调用 | 错误信息含首个不匹配日期；`enable=False` 不受影响；消费面仅 demo + 测试 |
| VIF 为 `inf` | 诊断允许 `inf`；不参与回归；不影响既有键 |
| 系数变化被误读为 bug | Step 9 diff 逐项归因；DESIGN / CHANGELOG 披露 |

### 10.3 测试矩阵（Step 9 固化）

| ID | 覆盖点 | 断言 |
|----|--------|------|
| T035-1 | docstring 归属 | `inspect.getdoc` 中模块 / 类 / 方法均无 `Ferson & Schadt`；方法含 `Ferson & Harvey 1991` |
| T035-2 | 默认标准化 | 诊断 `standardized=True`、`standardize_mode='rolling'`、`zscore_window=12`；回归仍返回字段 |
| T035-3 | 无前视 | 修改 `t >= t0` 的未来状态后重新 fit，`X` 在 `t < t0` 逐值不变 |
| T035-4 | legacy 保真 | `standardize=False` 的 `X` 与手工 raw `shift(1)+dropna` 逐值相等 |
| T035-5 | expanding / 非法配置 | `standardize_mode='expanding'` 可运行；非法 mode / `zscore_window<2`（`__init__`）与 `len(state_data) < zscore_window`（`fit`，仅 `standardize=True`）抛 `ValueError` |
| T035-6 | 零方差 | 常数列 z 全 `NaN`，无 `inf`；回归返回 `{'error': ...}` |
| T035-7 | 标签校验 | 长度不符 / 2-D / 含 NaN / Series 索引不符抛 `ValueError`；正确 Series 通过 |
| T035-8 | 日期对齐 | `fwd_returns` / `factor_returns` 日期轴不符、`state_data` 乱序 / 索引重复 / 列名重复抛 `ValueError`；`enable=False` 不校验 |
| T035-9 | 诊断加法 | 既有 10 键仍在；新增 4 键类型正确；正常面板 `state_vif_max >= 1` 或 `None`；重复列可为 `inf` |
| T035-10 | 已知依赖 | `test_12`（raw）与 `test_13`（平稳 + 默认 z）均满足 `abs(beta)>0.01` 且 `p<0.10` |
| T035-11 | 矩阵二次守卫 | fit 后篡改 `_fwd_returns` 长度，`compute_performance_matrix` 抛 `ValueError` |

---

## 11. 未决项登记（四元块）与决策矩阵

### 11.1 未决项登记

> 形态权威定义见 `SPEC_PROCESS.md`「迭代收敛与未决项登记」节；本模板只引不复制。

- **U-2 默认窗口 W=12 是否足够**
  - **判据**：真实 12 状态面板上，warm-up 后每个因子的回归样本仍 ≥ `min_obs_per_cell`，且 6 因子系数方向可解释。
  - **触发条件**：首次真实面板回测，或任一因子 warm-up 后样本 < `min_obs_per_cell`。
  - **当前倾向**：rolling W=12（月度口径）；不足时改 expanding 或按因子披露。
  - **证据等级**：E4。

- **U-3 行内 z 是否作为展示型复合指数**
  - **判据**：下游明确需要单一 state index，且该指数不进入含截距 OLS。
  - **触发条件**：下游提出 composite state index 需求。
  - **当前倾向**：本批不实现；若实现，必须披露仅相对信息、不可与截距同时识别。
  - **证据等级**：E3 + E4。

- **U-4 VIF 阈值与 PCA 是否升级为主流程**
  - **判据**：`state_vif_max` 持续 > 10，或条件数 > `1e3`，且回归系数符号不稳定。
  - **触发条件**：`get_diagnostics()` 的 VIF 读数越线。
  - **当前倾向**：仅披露 VIF；PCA 本批不实现。
  - **证据等级**：E4。

- **U-5 真实面板 before/after diff 的解释边界**
  - **判据**：6 因子定向面板完成逐项归因（尺度 / 样本 / 共线性）。
  - **触发条件**：Step 9 实施完成并产出快照。
  - **当前倾向**：diff 仅作为默认行为变更证据，不据此回调窗口。
  - **证据等级**：E4。

### 11.2 决策矩阵

**不启用**：本 feature 为 Type-2（可逆）——`standardize=False` 可即时回退，且无不可逆数据 / 契约变更；按 `SPEC_PROCESS.md`，可逆项先做再改。

---

**Review 签字**: _________ 日期: _________
