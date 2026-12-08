# 设计文档：P-037 E9 三通道分解检验口径与滚动窗口

---
id: p037-e9-three-channel-caliber-DESIGN
type: design
version: 1.1
status: verified
date: 2026-12-08
depends: [p037-e9-three-channel-caliber-RESEARCH]
upstream: null
---

> **Feature**：`ThreeChannelDecomposition` 默认异方差检验改为真 White（三通道 + 平方/交叉项，LM+F），保留显式 `bp_trend` 与 `none`；接通 `min_observations`；新增 `rolling_decompose`（window / expanding）；版本 **3.17.1**。
> **状态**：verified（v1.1，2026-12-08：Step 4 独立复核 PASS_WITH_FIXES——0×P1 / 3×P2 / 4×P3，S4-1~S4-7 已订正，记录 §12）
> **基于调研**：[RESEARCH.md](./RESEARCH.md)（v1.1 verified）
> **决策（用户已确认，2026-12-08）**：默认 `heteroskedasticity_test='white'`；滚动窗口采用新增 `rolling_decompose`；版本 3.17.1（patch）。

---

## 1. 设计目标与范围

### 1.1 目标

1. **口径修正**：`heteroskedasticity_test='white'`（默认）改为 `statsmodels.stats.diagnostic.het_white` 的真 White 型辅助回归；`'bp_trend'` 保留当前「ê² 对 `(t, t²)`」实现并显式命名；`'none'` 关闭检验。非法取值构造即 `ValueError`。
2. **死参数接线**：`min_observations` 进入 `_trend` 与检验/窗口门槛；不足返回显式 `insufficient_data`，不再静默判 0 或伪造 p。
3. **滚动窗口**：新增 `rolling_decompose(factor_name)`，返回逐窗记录 DataFrame + 汇总；`decompose` 的 9 序列契约不变。
4. **结果契约**：保留既有 5 键，新增 `statistic/pvalue/f_statistic/f_pvalue/df/n_obs/status`；异常返回 `status='error'`，不再静默 `p=1.0`。
5. **健壮性**：`log_sigma_factor` / `log_sigma_R` 与 R/IC 一致取 `abs`，消除负 σ 输入的全 NaN 与 `RuntimeWarning`。
6. **发布**：版本 **3.17.1**（patch）；11 pin + P-042d 守卫同步；CHANGELOG 披露默认检验切换。

### 1.2 非目标（职责边界）

- 不把 E9 接入生产编排（`pipelines_v2.py` 保持 0 引用）；默认数值路径/SHA 零变更。
- 不改 `_compute_channel_series` 的 R/IC/σ 定义、A-E 模式词表与阈值 0.1。
- 不做逐窗 White 检验、多重检验校正或滚动推断；滚动窗口仅作描述性诊断（模式稳定性）。
- 不新增运行时依赖；不调用 `RollingOLS`（E9 不估计 OLS 系数）。
- 不改 `fit` / `decompose` / `classify_divergence_pattern` 的公开签名参数名、默认值、顺序。

## 2. 决策表（D1-D10）

| # | 决策 | 被拒绝的替代方案 | 拒绝理由 / 代价 |
|---|---|---|---|
| D1 | 默认 `heteroskedasticity_test='white'`，实现 `'white'` / `'bp_trend'` / `'none'`；非法值构造时 `ValueError` | ① 默认 `bp_trend` 保留现读数；② 静默把非法值回退 `white` | ① 类声明与文档一直写 White，默认不生效属口径错标；② 静默回退隐藏配置错误。代价：demo/测试读数变化，CHANGELOG 披露 |
| D2 | 结果保留 `white_statistic/white_pvalue/is_heteroskedastic/test`，新增 `statistic/pvalue/f_statistic/f_pvalue/df/n_obs/status`；`test` 键承载方法名，不新增 `method` 键 | 删除 `white_*` 旧键、只留新键；另设 `method` 键 | 旧键是既有公开契约（`test_10` 断言）；删除属破坏性变更；`method` 与 `test` 双源冗余。加法键代价：结果字典变大 |
| D3 | `min_observations` 统一作为 `_trend`、`classify`、`test_heteroskedasticity` 与滚动窗口的最低观测门槛；不足返回 `status='insufficient_data'` | ① 只用于滚动窗口；② 保留 `_trend` 硬编码 10 | ① 评审点名 `_trend` 硬编码 10；② 死参数不接线。代价：短序列分类读数变化（12 点由非 0 变 0），披露 |
| D4 | 新增 `rolling_decompose`，`window` / `expanding` 追加在 `__init__` 末尾；`decompose` 9 键契约不变 | ① `decompose(window=...)` 返回形状随窗口变化；② 不做滚动 | ① 破坏 9 键契约，调用方需分支；② 不满足 P-037 验收②。代价：新增 API 面与测试 |
| D5 | `log_sf/log_sr` 取 `np.log(np.abs(sf)+eps)`，与 R/IC 一致 | ① 保留现状（NaN + warning）；② 负值抛错 | ① 既有测试已触发 warning；② σ 理论非负，抛错属过度防御。代价：异常输入读数变化 |
| D6 | `test_heteroskedasticity` 异常 → `status='error'`、`p=NaN`、`is_heteroskedastic=False` + warning | 保留 `p=1.0` 静默回退 | 把「检验失败」伪装成「同方差」是误导。代价：依赖 p=1.0 的调用方需改读 `status`（仓内无） |
| D7 | 版本 **3.17.1**（patch） | 3.18.0（minor） | E9 非生产、无 SHA 影响；新增 `rolling_decompose` 属诊断能力，按 patch + CHANGELOG 披露。代价：minor 语义让位于 patch 惯例 |
| D8 | 测试：新增 `tests/test_backtest/test_p037_e9_three_channel_caliber.py`，T037-1~16（红 15 / 守护 1） | 改既有 12 例 / 不新增测试 | 既有 12 例是历史契约，保留；新行为需独立红→绿证据。代价：测试文件增加 |
| D9 | 滚动窗口仅描述性：逐窗趋势 + 模式 + 残差均值/标准差，不做推断 | 逐窗 White / 多重检验 | 小窗口 df 不足、多重检验未校正；会制造虚假显著性。代价：滚动结果不能宣称显著性 |
| D10 | 文档：模块/类 docstring、README `### v3.17.1`、CHANGELOG `## v3.17.1`、DEV_PROGRESS §2/§5、PROGRESS P-037 行 | 仅 CHANGELOG | 版本账本与入口文档需一致；避免「代码已改、文档滞后」。代价：每版需同步 5 处文档 |

## 3. 接口设计

### 3.1 公开签名（只增不改）

```python
class ThreeChannelDecomposition:
    def __init__(
        self,
        enable: bool = False,
        heteroskedasticity_test: str = 'white',   # 'white' | 'bp_trend' | 'none'
        min_observations: int = 60,
        window: Optional[int] = None,
        expanding: bool = False,
    ): ...

    def fit(
        self,
        factor_returns: Dict[str, pd.DataFrame],
        fwd_returns: pd.DataFrame,
        regime_labels: Optional[np.ndarray] = None,
    ) -> 'ThreeChannelDecomposition': ...

    def decompose(self, factor_name: str) -> Dict[str, pd.Series]: ...  # 9 键不变

    def classify_divergence_pattern(self, factor_name: str) -> Dict[str, Any]: ...

    def test_heteroskedasticity(self, factor_name: str) -> Dict[str, Any]: ...

    def rolling_decompose(self, factor_name: str) -> Dict[str, Any]: ...  # 新增

    def get_diagnostics(self) -> Dict[str, Any]: ...
```

**构造校验**：

| 条件 | 行为 |
|---|---|
| `heteroskedasticity_test not in {'white','bp_trend','none'}` | `ValueError` |
| `min_observations < 3` | `ValueError`（`polyfit` + 去趋势残差标准差至少 3 点） |
| `window is not None and window < min_observations` | `ValueError` |
| `window is not None and window < 3` | `ValueError`（由上一行覆盖，min_observations ≥ 3） |

### 3.2 `test_heteroskedasticity` 返回契约

**公共键**（所有状态）：

| 键 | 类型 | 含义 |
|---|---|---|
| `factor` | str | 因子名 |
| `test` | str | `'white'` / `'bp_trend'` / `'none'` |
| `status` | str | `'ok'` / `'insufficient_data'` / `'skipped'` / `'error'` |
| `statistic` | float | LM 统计量（`none`/不足/错误为 NaN） |
| `pvalue` | float | LM p 值（同上） |
| `f_statistic` | float | 辅助回归 F（`none`/不足/错误为 NaN） |
| `f_pvalue` | float | F p 值（同上） |
| `df` | int | LM 自由度（`white` 满秩 9，实际取辅助回归 `df_model`；`bp_trend`=2；`none`/不足/错误=0） |
| `n_obs` | int | 有效观测数 |
| `is_heteroskedastic` | bool | `status=='ok' and pvalue < 0.05` |
| `white_statistic` / `white_pvalue` | float | 兼容别名，等于 `statistic` / `pvalue` |

**方法差异**：

| 方法 | 辅助回归 | `statistic` | `df` | `f_statistic` |
|---|---|---|---|---|
| `white` | `ê² ~ 1 + 三通道 + 平方 + 交叉项`（`het_white(resid, add_constant(channels))`） | `lm` | 满秩 9（`2k + k(k−1)/2`，实际取辅助回归 `df_model`） | `het_white` 返回的 F |
| `bp_trend` | `ê² ~ 1 + t + t²`（当前实现） | `n·R²` | 2 | 辅助 OLS 的 `fvalue` |
| `none` | 不执行 | NaN | 0 | NaN |

**状态规则**：

- `len(residual) < min_observations` → `status='insufficient_data'`，`statistic/pvalue/f_*=NaN`，`df=0`，`n_obs=len`。
- `none` → `status='skipped'`，同上。
- 异常 → `status='error'`，`logger.warning`，不抛错。
- 其余 → `status='ok'`。
- **disabled / 未 fit / 因子缺失**：同样返回上述 12 键，`status='skipped'`、`df=0`、`n_obs=0`、`statistic/pvalue/f_*=NaN`、`is_heteroskedastic=False`、`test=配置的方法名`；T037-14 守护形状。

**H₀ 与解释边界**（必须写入 docstring）：

- `white`：H₀ = 恒等式残差 `log_residual` 的方差与三通道水平值（二次型）无关。残差来自固定系数恒等式 `log|R| − log|IC| − log|σ_f| − log|σ_R|`，不是 OLS 拟合残差；该检验是 **White 型辅助诊断**，不宣称是某个估计回归的 White 检验。
- `bp_trend`：H₀ = 残差方差与时间趋势 `(t, t²)` 无关。
- 两者均只给「是否拒绝同方差」的读数，不构成因果或设定检验的充分证据。

### 3.3 `rolling_decompose` 返回契约

```python
{
  'factor': str,
  'window': int,
  'expanding': bool,
  'min_observations': int,
  'records': pd.DataFrame,   # 逐窗记录
  'summary': {
      'n_windows': int,
      'pattern_counts': {'A': int, 'B': int, 'C': int, 'D': int, 'E': int, 'unclassified': int},
      'mean_trends': {'R_factor': float, 'IC': float, 'sigma_factor': float, 'sigma_R': float},
      'status': 'ok' | 'insufficient_data',
  },
}
```

**`records` 列**（固定顺序）：

`window_end`（窗口末日期）、`n_obs`、`R_factor_mean`、`IC_mean`、`sigma_factor_mean`、`sigma_R_mean`、`log_residual_mean`、`log_residual_std`、`r_trend`、`ic_trend`、`sf_trend`、`sr_trend`、`pattern`、`pattern_name`、`status`。

**窗口规则**：

- `window is None` → `ValueError`（未配置窗口不得调用）。
- 非扩展：`end = window-1 .. T-1`，`start = end-window+1`；`n_obs=window`。
- `expanding=True`：`end = min_observations-1 .. T-1`；`start = 0 if end < window-1 else end-window+1`；`n_obs=end+1`（达到 `window` 后 `n_obs=window`）；即先用扩展窗填满初始结果，达到 `window` 后转为滚动（对齐 `RollingOLS` 官方语义）。
- `T < min_observations` 或 `window > T`（非扩展）→ `records` 为空（固定列）、`summary.status='insufficient_data'`、`n_windows=0`。
- `expanding=True` 且 `min_observations <= T < window` → 仍按扩展窗输出（`n_obs=end+1`，`status='ok'`）；只有 `T < min_observations` 才 `insufficient_data`。
- 每个窗口的 `pattern` 复用 `_classify_trends`；`status` 为 `'ok'`（窗口长度始终 ≥ `min_observations`）。

**性能**：`_compute_channel_series` 只算一次全序列，窗口内切片；逐窗 `_trend` 为 O(window)，总 O(T×window)，T=200/window=60 可忽略。不做滚动优化（非目标）。

### 3.4 `get_diagnostics` 加法键

在既有键（`enabled/fitted/n_factors/n_decompositions/min_observations/heteroskedasticity_test`）基础上新增：

- `window`（int | None）
- `expanding`（bool）
- `n_rolling_decompositions`（int）

## 4. 算法细节

### 4.1 White 实现

```python
from statsmodels.stats.diagnostic import het_white
series = self.decompose(factor_name)
resid = series['log_residual'].to_numpy()
channels = np.column_stack([
    series['log_IC'].to_numpy(),
    series['log_sigma_factor'].to_numpy(),
    series['log_sigma_R'].to_numpy(),
])
x_aux = sm.add_constant(channels)
lm, lm_p, f_stat, f_p = het_white(resid, x_aux)
i0, i1 = np.triu_indices(x_aux.shape[1])
aux = x_aux[:, i0] * x_aux[:, i1]
df = int(sm.OLS(resid ** 2, aux).fit().df_model)   # 满秩 9，随辅助回归秩下降
```

- 只使用 0.14.6 的两参数 API；不传 `interaction_terms`。
- `df` 与 `het_white` 的 p 同源（辅助回归 `df_model`），不硬编码 9；满秩时 k=3 → 9。
- 若 `het_white` 抛错（奇异/样本不足）→ `status='error'`，p=NaN。
- 不手算 df 之外的统计量。

### 4.2 BP 趋势实现（保留现行为）

```python
residual_sq = resid ** 2
x = np.arange(len(resid))
X = sm.add_constant(np.column_stack([x, x ** 2]))
model = sm.OLS(residual_sq, X).fit()
stat = len(resid) * model.rsquared
p = float(sps.chi2.sf(stat, df=2))
f_stat, f_p = float(model.fvalue), float(model.f_pvalue)
```

- 仅当 `heteroskedasticity_test='bp_trend'` 执行；`test='bp_trend'`。
- 保留 `white_statistic/white_pvalue` 别名（历史键名）。

### 4.3 `_trend` 与 `min_observations`

```python
def _trend(self, s: pd.Series) -> float:
    x = np.arange(len(s))
    if len(s) < self.min_observations:
        return 0.0
    values = s.values
    slope, intercept = np.polyfit(x, values, 1)
    residuals = values - (slope * x + intercept)
    residual_std = float(np.std(residuals))
    if residual_std < 1e-10:
        return 0.0
    return float(slope / residual_std)
```

- 由嵌套函数改为私有方法（行为可测；不进入公开 API）。
- `classify_divergence_pattern` 在 `len(r) < self.min_observations` 时提前返回 `status='insufficient_data'` + `trends` 全 0 + `pattern='unclassified'`；否则 `status='ok'`。
- `decompose` 不加长度门槛（保持返回 9 序列的描述性契约）。

### 4.4 `rolling_decompose` 实现

```python
def rolling_decompose(self, factor_name):
    if self.window is None:
        raise ValueError("rolling_decompose 需要 window")
    if not self.enable or self._factor_returns is None or factor_name not in self._factor_returns:
        return _empty_rolling_result(...)   # status='insufficient_data'
    r, ic, sf, sr = self._compute_channel_series(factor_name)
    T = len(r)
    if T < self.min_observations:
        return _empty_rolling_result(...)
    records = []
    for end in range(self._window_start(), T):
        start = self._window_slice_start(end)
        # 切片 → 均值/残差/tends/pattern
    ...
```

- `_window_start()`：`min_observations-1` if expanding else `window-1`。
- `_window_slice_start(end)`：`0 if expanding and end < window-1 else end-window+1`。
- 残差均值/标准差用窗口内 `log_r - log_ic - log_sf - log_sr`。
- `pattern` 由 `_classify_trends` 产出；`pattern_name` 用 `PATTERN_NAMES`。
- `summary.mean_trends` 为各窗口趋势均值；`n_windows = len(records)`；`n_windows==0 → summary.status='insufficient_data'`。
- 结果缓存到 `self._rolling_results[factor_name]`（仅用于 `n_rolling_decompositions` 诊断，不改变 `decompose` 缓存）。
- **新增私有 helper**：`_classify_trends(r_norm, ic_norm, sf_norm, sr_norm) -> str`（`classify_divergence_pattern` 与 rolling 共用，行为不变）、`_empty_rolling_result(factor_name) -> Dict[str, Any]`（空 records + summary）。T037-14 守护 classify 行为不变。

### 4.5 日志健壮性

- `log_sf = np.log(np.abs(sf) + eps)`、`log_sr = np.log(np.abs(sr) + eps)`；与 `log_r/log_ic` 一致。
- 结果 docstring 注明「σ 理论非负；abs 为防御性处理」。

## 5. 测试设计

新增 `tests/test_backtest/test_p037_e9_three_channel_caliber.py`（T037-1~16）。合成数据复用 `make_e9_data` / 手工通道注入（不依赖外部数据）。

| 用例 | 断言 | 红/绿（对现码） |
|---|---|---|
| T037-1 | 默认 `white`（H 通道注入）：`test='white'`、`status='ok'`、`df=9`、`n_obs=T`、`statistic/pvalue/f_*` 有限、旧键存在（不判 H0） | 红（缺新键/df） |
| T037-2 | **手工注入 H 通道**（探针 H）：`pvalue > 0.05`、`status='ok'`、`df=9` | 红（缺 status/df） |
| T037-3 | **手工注入 M 通道**（纯均值趋势、方差不变）：`pvalue > 0.05`（不得判异方差） | **红**（现 p=1.99e-21） |
| T037-4 | **手工注入 C 通道**（方差随 `log_IC`）：`pvalue < 0.05`（White 功效） | **红**（现 p=0.849） |
| T037-5 | `bp_trend` + V 方差趋势：`test='bp_trend'`、`pvalue < 0.05`、`df=2` | 红（现 test='white'） |
| T037-6 | `none`：`status='skipped'`、`pvalue=NaN`、`is_heteroskedastic=False`、`df=0` | 红（现忽略参数） |
| T037-7 | 非法 `heteroskedasticity_test='foo'` → `ValueError` | 红（现静默接受） |
| T037-8 | 12 点序列：`min_observations=60` → `classify` `status='insufficient_data'`、trend=0；`min_observations=5` → trend≠0 | 红（现 min_observations 无效） |
| T037-9 | 12 点序列 + `min_observations=60`：`test_heteroskedasticity` `status='insufficient_data'`、`p=NaN`、`df=0` | 红（现计算 p） |
| T037-10 | `rolling_decompose(window=60)`：`records` 列集合精确、`n_windows=141`、`pattern_counts` 合计 141 | 红（无方法） |
| T037-11 | `window=90, min_observations=60, expanding=True` → `n_windows=141`；非扩展 → 111；扩展且 `window=300>T` → 141 / `status='ok'` | 红（无方法） |
| T037-12 | `window=None` 调 `rolling_decompose` → `ValueError`；`window < min_observations` → 构造 `ValueError`；`T<min_obs` 与 `window>T` 非扩展 → 空 records + `insufficient_data` | 红（无校验/空路径） |
| T037-13 | 负 σ 输入：`log_sigma_factor/log_sigma_R/log_residual` 全有限、无 `RuntimeWarning` | 红（现 200/200 NaN） |
| T037-14 | 守护：`decompose` 9 键精确不变；`enable=False` 时 `decompose` 返回 `{}`；既有 12 例仍绿 | 绿（guard） |
| T037-15 | `het_white` monkeypatch 抛错 → `status='error'`、`p=NaN`、`is_heteroskedastic=False` | 红（现 p=1.0） |
| T037-16 | `get_diagnostics` 含 `window/expanding/n_rolling_decompositions`；滚动后计数递增；disabled 的 `test_heteroskedasticity` 返回 12 键 + `status='skipped'` | 红（缺键） |

**红绿预算**：红 **15** / 守护 **1**；全量目标 **2522 + 16 = 2538 passed / 36 skipped / 0 failed**。既有 12 例的断言均不失败（`test_10` 只断言 `p∈[0,1]` 与键存在）；但 `make_e9_data` 上 White p=1.51e-18，`is_heteroskedastic` 由 False 翻 True，属读数变化（CHANGELOG 披露，见 §7）。

## 6. 不变式（INV-1~10）

| # | 不变式 | 验证 |
|---|---|---|
| INV-1 | `decompose` 9 键精确不变；`enable=False` 无操作 | T037-14 |
| INV-2 | 默认检验为真 White（`test='white'` + df=9 + LM/F 键） | T037-1/2 |
| INV-3 | `heteroskedasticity_test` 三取值生效；非法值 `ValueError` | T037-5/6/7 |
| INV-4 | `min_observations` 生效于 `_trend`/`classify`/`test`/rolling；不足显式 `insufficient_data` | T037-8/9 |
| INV-5 | `rolling_decompose` 窗口/扩展语义；`window=None` 与非法窗口报错 | T037-10/11/12 |
| INV-6 | 零新增运行时依赖；statsmodels 0.14.6 两参数 API | `requirements*` diff 空；代码审查 |
| INV-7 | E9 不入生产；默认数值路径/SHA 零变更 | `pipelines_v2.py` 0 引用；全量回归 |
| INV-8 | 结果键：旧 5 键保留 + 新增键；`status` 四态；`ok` 时 p∈[0,1] | T037-1/5/6/15 |
| INV-9 | 负 σ 输入日志有限，无 `RuntimeWarning` | T037-13 |
| INV-10 | Python 3.10 兼容；测试入口 `python -m pytest` | 语法/命令 |

## 7. 影响与回退

| 面 | 影响 | 回退 |
|---|---|---|
| 默认检验读数 | E9 从趋势 BP 改为真 White；`test_heteroskedasticity` 读数变化；demo（L741-781）不调用该检验，故 demo 输出不变；`test_10` 的 `is_heteroskedastic` 可能翻转（非断言） | 回退 `heteroskedasticity_test='bp_trend'` 或代码 revert |
| 短序列分类 | `min_observations` 生效后低于门槛的序列趋势归 0；demo 传 30 且通道长度 ≥30 时不受影响 | 显式调小 `min_observations` |
| 负 σ 日志 | 由 NaN 变为有限值 | revert 4.5 |
| 生产路径 | 零变更（E9 未接入） | — |
| 版本 | 3.17.0 → 3.17.1；11 pin + 2 处 P-042d 守卫 + 1 处文案同步 | 回退 3.17.0 |

## 8. 版本与发布（3.17.1）

**11 pin**（沿用 P-042d 清单）+ P-042d 守卫同步：

| # | 文件 | 目标 |
|---|---|---|
| 1 | `pyproject.toml` L7 | `version = "3.17.1"` |
| 2 | `__init__.py` | `__version__ = "3.17.1"` |
| 3 | `config_v2.py` | `default="3.17.1"` |
| 4 | `reporting.py` | `pipeline_version: str = "3.17.1"` |
| 5 | `tests/test_fix3_version_unification.py` | `EXPECTED_VERSION = "3.17.1"` |
| 6 | `tests/test_backtest/verify_fix3_manual.py` | `EXPECTED_VERSION = "3.17.1"` |
| 7 | `README.md` | 新增 `### v3.17.1 ...` 块（置 v3.17.0 前） |
| 8 | `CHANGELOG.md` | 新增 `## v3.17.1 ...` 首条 |
| 9 | `tests/test_p042b_ci_adapters.py` test_16 | 8 锚点 + 交叉断言 → 3.17.1 |
| 10 | `tests/test_p042a_types_config_cleanup.py` test_11 | 6 正则 + README/CHANGELOG → 3.17.1 |
| 11 | `tests/test_p042c_static_gate_tightening.py` test_09 | 10 锚点 + 字面量 → 3.17.1 |

**P-042d 守卫同步**（不计入 11 pin）：

- `tests/test_p042d_ruff_wide_rules.py::test_07` 的 11 个 needle + L137 `assertIn(r"3\\.17\\.0", test_p042b)` 改为 3.17.1；
- `tests/test_p042d_ruff_wide_rules.py::test_09` 的 README/CHANGELOG 断言改为 3.17.1，并保持 `3.17.1 < 3.17.0 < 3.16.0` 顺序。
- `tests/test_p042a_types_config_cleanup.py` L250 失败消息 3.17.0 → 3.17.1（非断言，避免误导）。

**计数口径**：本批 = 11 pin + 2 处 P-042d 守卫 + 1 处文案；不称「12 pin」。

**文档**：README 新增块（默认 White、rolling API、min_observations、3.17.1/`v2.4.0-cache`）；CHANGELOG「可见变化」明示默认检验切换与短序列分类变化；DEV_PROGRESS §2 追加 v3.17.1 模块影响注记、§5 版本表新增行；PROGRESS P-037 行 Step 9-10 回填。

**ADR**：不需要新增 ADR（无跨模块架构面；属模块内口径修正）。

## 9. 低效排除（Step 5 必填）

| 低效操作 | 排除理由 | 替代 |
|---|---|---|
| 全量重跑所有 E9 相关 notebook | demo 手动运行，耗时长 | 定向 pytest + 小样本探针 |
| 逐窗 White 检验 | 小窗口 df 不足、多重检验未校正 | 仅全样本 White |
| 手写 White 辅助回归 | 重复 statsmodels 官方实现 | `het_white` |
| 为滚动窗口引入 `RollingOLS` | E9 不估计 OLS 系数，语义不符 | 自算窗口切片 |
| 修改 `_compute_channel_series` 定义 | 超出 P-037 范围，影响 E9 语义 | 保持现状 |
| 全仓 `ruff format` / 新门禁 | P-042d 已完成；非本批目标 | 仅定向 ruff check |
| 删除 `bp_trend` 旧实现 | 需要兼容回退路径 | 显式保留 + `test='bp_trend'` |

## 10. 未决项裁决（U-1~U-6 关闭）

| U | 裁决 | 依据 |
|---|---|---|
| U-1 默认检验 | `'white'` | 用户确认 2026-12-08；D1 |
| U-2 滚动形态 | 新增 `rolling_decompose` | 用户确认；D4 |
| U-3 min_observations | 统一门槛，`_trend` 改用；不足 `insufficient_data` | D3/§4.3 |
| U-4 负 σ | 取 abs | D5/§4.5 |
| U-5 逐窗 White | 不做 | D9/§1.2 |
| U-6 版本 | 3.17.1 patch | 用户确认；D7/§8 |

## 11. Step 3 自查

- 每个关键决策都有被拒替代方案与代价（D1-D10）。
- 公开签名只增不改；`decompose` 9 键契约有守护测试。
- 默认检验切换、短序列分类变化、负 σ 读数变化均列入「可见变化」与回退。
- 低效排除表非空。
- 外部事实（White/BP/RollingOLS/0.14.6 API）均来自 RESEARCH v1.1 verified。
- 未决项 U-1~U-6 全部关闭；无「待定」进入下游。

## 12. Step 4 独立复核记录（2026-12-08）

**方式**：独立只读子代理（general-purpose，未参与撰写、未改写文件）核对设计 ↔ RESEARCH ↔ 现码 ↔ 测试 ↔ 版本 pin。**判定 PASS_WITH_FIXES（0×P1 / 3×P2 / 4×P3）**，主代理逐条回源核验后全部采信并订正。

| 编号 | 等级 | 发现（证据） | 处置 |
|---|---|---|---|
| S4-1 | **P2** | §5 混用 `make_e9_data` 与探针 H 数据；实测 `make_e9_data` White p=1.51e-18，T037-2「H p>0.05」不可达；`test_10` 的 `is_heteroskedastic` 由 False 翻 True | T037-2/3/4 改手工通道注入；§5 增读数变化说明；§7 修正 demo 表述 |
| S4-2 | **P2** | §3.2 未定义 disabled/未 fit/因子缺失分支；现码返回 4/3 键 | 补 12 键 + `status='skipped'`；T037-14 增形状守护 |
| S4-3 | **P2** | `test_p042d` test_07 的 L137 交叉断言 `3\\.17\\.0` 未列入同步清单 | §8 明确 L137 改 3.17.1；补 test_p042a L250 文案；统一「11 pin + 2 守卫 + 1 文案」计数 |
| S4-4 | P3 | `_classify_trends` / `_empty_rolling_result` 为新增私有 helper，设计未写明抽取 | §4.4 明确抽取并保 classify 行为；T037-14 守护 |
| S4-5 | P3 | §4.1 硬编码 df=9；`het_white` p 按辅助回归秩，共线时脱钩 | 改为 `df = aux_OLS.df_model`（满秩 9；随秩下降） |
| S4-6 | P3 | `window > T` 非扩展时 records 空但 summary 仍 'ok'；expanding 的 n_obs 未写；demo 不调用 test | §3.3 补 `n_windows=0 → insufficient_data`、`n_obs=end+1`；§7 修正 demo 表述 |
| S4-7 | P3 | §7「12 处 pin」与 §8「11 pin+2 守卫」计数不一致；D10 缺代价；RESEARCH §6.1 的 `method` 键未说明 | 统一计数；D10 补代价；D2 注明 `test` 承载方法名 |

**核验读数（吻合）**：`het_white` 4 元组 + `df_model=9`（0.14.4）；`make_e9_data` LM=105.019 / p=1.51e-18 / F=23.342；rolling 141/111 与设计一致；红 15/守 1 可达；2538=2522+16；全仓 `3.17.0` 功能面遗漏仅 test_p042d L137 与 test_p042a L250 文案；tox/CI 无版本字面量。

**判定 PASS_WITH_FIXES（3×P2 / 4×P3，就地修复）→ DESIGN v1.1 verified，可进 Step 5。**
