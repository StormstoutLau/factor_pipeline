# P-036 设计 — 统计口径三缺陷：DF τ_μ / VR m+z2 / Little 精确 EM（DESIGN）

---
id: p036-statistical-caliber-DESIGN
type: design
version: 1.2
status: verified
date: 2026-12-02
depends: [p036-statistical-caliber-RESEARCH]
upstream: docs/PROGRESS.md P-036
---

> **Feature**: `modules/statistical_classifier/__init__.py`（DF τ / VR）与 `modules/factor_imputer/core/missing_diagnoser.py` + `modules/endogeneity_check/core/missingness_checker.py`（Little MCAR）的统计口径修正。
> **创建日期**: 2026-12-02
> **状态**: verified（Step 3 自查 PASS_WITH_NOTES（5×P3 已处置/披露）+ Step 4 异构复核 PASS_WITH_FIXES（0×P1 / 0×P2 / 5×P3 全部就地修复，见 §9.5）；v1.2：Step 10 后遗留项复核——U-6 关闭（真实快照已补）、U-7 触发成立待裁决（见 §11.1））
> **Spec 步骤**: Step 3-4
> **基于调研**: [RESEARCH.md](./RESEARCH.md)（v1.1 verified；F-1~F-15 + E1 探针 + U-0 关闭 / U-1~U-6 登记）
> **批次档位**: **T1**（`modules/` 运行时 + `tests/`）
> **包版本**: 3.11.6 → **3.11.7**（patch：DF/VR/Little 均为行为变更）

---

## 1. 设计目标

把 P-036 的调研裁决写死为可实施、可审计的设计：

1. **DF 口径纠正**：生产路径改为**显式含截距 τ_μ**，临界值用 MacKinnon (2010) 响应面（τ_c, N=1）；删除「去均值统计量 + 无截距 −1.95」的错配（D1-D2）。目标 size 从 31% 回到 5%。
2. **VR 口径补全**：保留「水平序列无自相关（VR=1）」对象，补 Lo-MacKinlay m 无偏修正、z1 + 异方差稳健 z2；`classify` 用 z2 判定；H₀ 文案与规则表统一（D3-D5）。目标异方差 size 从 13%-15% 回到 5%。
3. **Little 实现纠正**：EM 改为**精确 EM**（含缺失块条件协方差）、M-step MLE；检验覆盖**全部模式**（含 singleton）、df=Σp_j−p、奇异模式从 d² 与 df **同时**删除；`Σ̃=nΣ̂/(n−1)`（D6-D7）。目标 MCAR size 从 36% 回到 6%。
4. **伪 p 语义清除**：`missingness_checker` 删除缺失率启发式回退；真实 p 不可得时 `little_mcar_pvalue=NaN` + `little_mcar_status='not_testable'`；`diagnose` 不再把启发式当 p 值消费（D8）。
5. **接口 / 版本稳定**：`classify` 返回词表不变；`_little_mcar_test` 5 键不变；`diagnose` 仅新增 1 个状态键；零新增运行时依赖；patch 3.11.7（D9-D10）。

**职责外（不回答）**：P-032/P-033 的 premium 阈值与符号门；E9 White / 滚动窗口（P-037）；反向因果（P-029）；MNAR 形式检验；IPCA/DML（P-030）；真实因子标签择优。

---

## 2. 设计依据

### 2.1 调研结论

| 调研发现 | 设计决策 | 引用 |
|---------|---------|------|
| F-1 评审所述 Bartlett SE / `+4.8/T` 已不在现码；DF 已是真 t-ratio | D1 不重写 t-ratio；只改回归形式与临界值 | RESEARCH §3.1.1 |
| F-2 `demean=True` + 无截距 −1.95 错配 | D1 显式含截距 τ_μ；D2 τ_μ 临界值 | RESEARCH §3.1.1 / §3.4.1 |
| F-3 现行 DF size 31.4%（T=231）；τ_μ 修正后 5.05% | D1/D2 冻结；T036-1~T036-3 守卫 | RESEARCH §3.2.1 |
| F-4 `_df_critical_value` docstring 三方矛盾、忽略 T | D2 改写为 MacKinnon 响应面 + 零均值分支 | RESEARCH §3.1.1 |
| F-5 DF 测试盲区（只测 `demean=False`） | D10 新增生产路径 size / τ_μ 参考单测；保留旧参考守卫 | RESEARCH §3.1.5 |
| F-6 VR 无 m 修正、无 z2 | D3 m 修正；D4 z1+z2 | RESEARCH §3.1.2 |
| F-7 现行 mean VR 偏低 1.8%（T=231） | D3 `var1` 用 1/(T−1)、`var_q` 用 1/m + qμ 中心化 | RESEARCH §3.2.2 |
| F-8 异方差 z1 size 12%-15%；z2 4.9%-5.5% | D4 `classify` 用 z2；z1 仅测试 / 诊断 | RESEARCH §3.2.2 |
| F-9 H₀ 标签只改一半（L13 vs L19） | D5 统一为「levels uncorrelated (VR=1)」 | RESEARCH §3.1.2 |
| F-10 Little 已是 EM χ²，但 fill-in EM 缺条件协方差、singleton 跳过、奇异 df 累加 | D6 精确 EM；D7 全模式 + df + 奇异一致 | RESEARCH §3.1.3 |
| F-11 现行 Little size 36%；精确 EM 6%；Σ̂ diag 0.948 vs 0.993 | D6 精确 EM 为硬门；D7 df 修正 | RESEARCH §3.2.3 |
| F-12 df 164 vs 386；50% 缺失 df 1-21、p 非单调 | D7 df=Σp_j−p；极端缺失披露 | RESEARCH §3.0 F-12 / §3.2.3 |
| F-13 checker 伪 p 语义仍在 | D8 删除回退；NaN + status | RESEARCH §3.1.4 / §3.2.4 |
| F-14 Little 测试盲区 | D10 新增 size / df / 精确 EM / 奇异 / 回退负例 | RESEARCH §3.1.5 |
| F-15 `StatisticalClassifier` 不在生产路由 | D10 合成面板快照即可；真实面板可选 | RESEARCH §3.0 F-15 |

### 2.2 相关 ADR

（无——仓内未建立 ADR 目录；本 feature 的裁决记录见 RESEARCH §6.4 与本文 §3。）

### 2.3 职责边界

- **职责内**：DF 回归形式与临界值、VR 点估计与推断、Little EM / df / 奇异 / 回退、checker 语义、三处 docstring 与测试。
- **职责外**：P-032/P-033 premium 口径；E9 White / 滚动窗口；反向因果；MNAR 形式检验；`StatisticalClassifier` 的 majority-vote 规则本身（保持现状）。
- **不越界**：不新增运行时依赖；不改 `classify` 返回词表；不改 `_little_mcar_test` 5 键；不按真实标签调 q / alpha / 阈值。

---

## 3. 设计决策

### D1｜DF 统计量：显式含截距 τ_μ

- `_compute_panel_df_tau(arr, demean=True)` 的 `demean=True` 语义改为**含截距 DF 回归**：
  ```
  Δy_t = α + γ·y_{t−1} + ε_t
  γ̂ = Σ(x_t−x̄)(Δy_t−Δȳ) / Σ(x_t−x̄)²
  α̂ = Δȳ − γ̂·x̄
  ε̂_t = Δy_t − α̂ − γ̂·y_{t−1}
  σ̂² = Σε̂_t² / max(T_eff−2, 1)
  SE(γ̂) = sqrt(σ̂² / Σ(x_t−x̄)²)
  τ_μ = γ̂ / SE(γ̂) = (ρ̂−1)/SE(ρ̂)
  ```
- `demean=False` 保留现行**零均值**分支（无截距、`T_eff−1`），仅用于测试 / 兼容；生产 `classify` 使用默认 `demean=True`。
- **理由**：因子水平通常非零均值；去均值近似含截距但不严格等价（均值参考系、残差 df 不同）。显式截距是 DF (1979) 的 τ_μ 定义，临界值可外部锚定。
- **拒绝**：保持去均值 no-intercept（现状，size 31%）；改回 no-demean（零均值假设不成立）；仅改文档（size 未修）。
- **证据**：RESEARCH F-2/F-3；DF 1979；E1 `demean + τ_μ` 5.11% vs `τ_μ` 5.05%。

### D2｜DF 临界值：MacKinnon (2010) τ_c 响应面 + 零均值分支

- 新增常量 `_DF_TAU_MU_COEF`（N=1，constant-only，MacKinnon 2010 Table，与 `statsmodels.tsa.adfvalues.tau_c_2010[0]` 逐值一致）：
  ```
  1%:  (-3.43035, -6.5393, -16.786, -79.433)
  5%:  (-2.86154, -2.8903, -4.234, -40.040)
  10%: (-2.56677, -1.5384, -2.809, 0.0)
  ```
- `_df_critical_value(T, alpha=0.05, intercept=True)`：
  ```
  x = 1 / max(T, 1)
  crit = c0 + c1·x + c2·x² + c3·x³
  ```
  - `intercept=True`：τ_μ（生产路径）；α 分档沿用现行（≤0.01→1%，≤0.05→5%，≤0.10→10%，否则 5%）。
  - `intercept=False`：DF (1979) 零均值 τ 渐近值 −2.58 / −1.95 / −1.62（保留旧测试语义）。
- **T 的口径**：传入面板行数 `T`；MacKinnon 的 `nobs` 是回归样本量（约 T−1），差异在 T≥120 时 <1e-3，docstring 显式说明。
- **理由**：验收要求「含截距 −2.86 或 MacKinnon 响应面」；响应面零新增依赖、T 依赖可复现；MacKinnon (2010) 是 1991/1994 响应面的更新版，系数与 `statsmodels` `tau_c_2010[0]` 逐值一致；T=231 交叉验证 −2.8741。
- **拒绝**：仅用渐近 −2.86（可接受但少有限样本项）；自造 T 修正（无出处，正是评审 §2.1 的问题）。
- **证据**：RESEARCH §3.3 E-1；statsmodels 0.14.4 `mackinnoncrit`；T036-2。

### D3｜VR 点估计：Lo-MacKinlay m 无偏修正

- 新增 `_panel_variance_ratio(arr, q) -> (vr, z1, z2)`：
  ```
  μ = nanmean(arr, axis=0)
  var1 = Σ(arr−μ)² / (T−1)
  S_t = rolling(q).sum()                         # 水平序列 q 期和
  m = q·(T−q+1)·(1−q/T)
  var_q = Σ(S_t − q·μ)² / m
  vr = var_q / var1
  ```
- **零方差 / NaN 安全**：`var1 ≤ 1e-12` 或 `var_q` 非有限 → `vr=1, z1=0, z2=0`（不拒绝；constant 列不再伪拒绝）。
- **理由**：现行 `np.nanvar`（窗口均值、ddof=0）使 E[VR]≈0.982（T=231）；m 修正后≈1.000（E1 F-7）。m 的定义与 `arch` 8.0.0 `VarianceRatio(debiased=True)` 一致。
- **拒绝**：保留 ddof=0 窗口方差（偏差 −1.8%~−3.5%）；改为一阶差分 VR（改变「水平持续性」语义）。
- **证据**：RESEARCH F-6/F-7；LM 1988；`arch` 1994；T036-5。

### D4｜VR 推断：z1 + z2，`classify` 用 z2

- 同方差统计量（保留作测试 / 诊断）：
  ```
  φ1 = 2(2q−1)(q−1)/(3qT)
  z1 = (vr−1)/sqrt(φ1)
  ```
- 异方差稳健统计量（生产判定）：
  ```
  δ_j = T·Σ_{t=j+1}^{T}(x_t−μ)²(x_{t−j}−μ)² / [Σ(x−μ)²]²
  θ  = 4·Σ_{j=1}^{q−1}(1−j/q)²·δ_j
  z2 = sqrt(T)·(vr−1)/sqrt(θ)
  p  = 2Φ(−|z2|)
  ```
- `classify`：`vr_rejects = p < alpha`，使用 z2；z1 不参与判定，仅 `_panel_variance_ratio` 返回供测试。
- **理由**：异方差下 z1 size 12%-15%；z2 4.9%-5.5%（E1 F-8）；`arch` 参数化逐项一致（δ 含 `nq`、统计量 `sqrt(nq)`）。
- **拒绝**：仅 z1（异方差 size 未修）；仅改标签（验收允许但需披露，本设计不选）；改对象为一阶差分（语义漂移）。
- **证据**：RESEARCH F-8；LM 1988/1989；1990 RFS 勘误；T036-6。

### D5｜VR H₀ 文案与对象

- 统一为：**H₀: factor level series is serially uncorrelated (VR=1)**；拒绝 → 水平序列可预测 / 持续。
- 类 docstring 表：
  ```
  │ Panel Variance Ratio (q=5) │ levels uncorrelated (VR=1) │ predictable │
  ```
- 分类规则表：`VR rejects uncorrelated?`（删除 `VR rejects RW?`）。
- 模块 docstring 加注：「VR 检验水平序列自相关；单位根由 DF τ_μ 检验，二者不是同一 H₀」。
- `test_step7_statistical_classifier.py` 的 docstring `VR rejects RW` 同步改为 `VR rejects uncorrelated`（仅文案）。
- **理由**：现码 L13 已写 `uncorrelated`，L19 仍 `RW`；测试 docstring 仍 `RW`（F-9）。对象是水平序列滚动和，不是随机游走。
- **证据**：RESEARCH §3.4.2；LM 1988；T036-7。

### D6｜Little EM：精确 EM（条件协方差）

- `_em_estimate(data, max_iter=100, tol=1e-6)` 改为精确 EM：
  - 初始化保持 `mu=np.nanmean`、`sigma=np.ma.cov`（ddof=1）；初始化尺度不影响不动点。
  - E-step（按模式分组）：
    ```
    b = Σ_mo · inv(Σ_oo)                 # 失败 → b=0
    C = Σ_mm − b·Σ_mo.T                 # 缺失块条件协方差
    fill[obs] = y_obs
    fill[mis] = μ_mis + (y_obs−μ_obs)·b.T
    sum_y += Σ fill
    sum_yy += fill.T·fill
    sum_yy[mis,mis] += n_g·C
    ```
  - M-step（MLE，ddof=0）：
    ```
    μ_new = sum_y / T
    Σ_new = sum_yy / T − μ_new·μ_new.T
    Σ_new = (Σ_new + Σ_new.T)/2
    ```
  - 收敛：`max|Δμ| < tol` **且** `max|ΔΣ| < tol`（绝对）；未收敛返回当前估计，不抛异常。
- **理由**：现行 fill-in EM 只填条件均值，Σ̂ 对角低估 5.2%（0.948 vs 1.0），d² 膨胀 → size 36%；精确 EM → 6%（E1 F-11）。
- **拒绝**：仅修 df / singleton（size 仍 20%-36%）；保留 fill-in 并加文档（验收 ③ 未满足）。
- **证据**：RESEARCH F-10/F-11；Little 1988；Li 2013；T036-10。

### D7｜Little 模式 / df / 奇异一致性

- `_little_mcar_test`：
  - **执行顺序**：① N<2 → `p=NaN`；② **无缺失**（`np.isnan(data).sum()==0`）→ `p=1, df=0, is_mcar=True`；③ 否则计算 d²/df；④ 若 `df<1` 或无任何观测列 → `p=NaN, df=0, statistic=NaN, is_mcar=False`。
  - **单模式含缺失**（全部行缺失同一列组，`len(patterns)==1` 且有 NaN）：不经过步骤 ②，直接 ③/④ → df=Σp_j−p<1 → `NaN`（现行代码 L355 `len(patterns)<2 → p=1` 在此场景误判 MCAR，本批纠正；复核 V-2）。
  - 覆盖**全部** `p_j>0` 的模式（含 singleton，n_j=1）；不再 `len(indices)<2: continue`；全 NaN 行（p_j=0）跳过（不计入 d²/df）。
  - `df = Σ_j p_j − p`（步骤 ③/④）；覆盖全部 p_j>0 模式。
  - 奇异 `Σ_g`：该模式从 **d² 与 df 同时删除**；不再 `d2+=0` 而 df 累加。若删除后 df<1 → NaN。
  - N<2：保持 `p=NaN, df=0, patterns=0, is_mcar=False`（步骤 ①）。
  - 检验用 `Σ̃ = T/(T−1)·Σ̂`（Li 2013 式 (7)）。
- **理由**：Little 原始 df=Σp_j−p 覆盖 singleton；现行 df 164 vs 386；50% 缺失 df 1-21、p 非单调（F-12）。精确 EM + 全模式 size 6%；删 singleton 2%（保守）。
- **披露**：df 很小（如 <5）时 χ² 近似不可靠；docstring 明示，不在代码中加任意阈值。
- **拒绝**：删 singleton（df 失真、保守）；奇异只丢 d²（df 失真、保守）。
- **证据**：RESEARCH F-12；Little 1988；Li 2013；T036-9/T036-11。

### D8｜checker：删除伪 p，NaN + status

- `_little_mcar_test_simplified(data) -> Optional[float]`：
  - 真实 p 有限 → 返回 float；
  - p 为 NaN / 异常 / N<2 → 返回 `None`（删除 `max(0.01, 1−2·rate)` 回退）。
- `diagnose`：
  ```
  little_pvalue = self._little_mcar_test_simplified(...)
  little_status = 'tested' if little_pvalue is not None else 'not_testable'
  ...
  elif little_pvalue is not None and little_pvalue > 0.05:
      mechanism = 'MCAR'; prior = 0.1
  else:
      mechanism = 'MAR'; prior = 0.3
  ```
- 返回键新增 `little_mcar_status: 'tested' | 'not_testable'`；`little_mcar_pvalue` 不可检验时为 `NaN`。
- docstring 删除 p=0.5 / p=0.01 文案；类 docstring 改为「输出 MCAR / MAR 标签 + MNAR 风险先验；MNAR 不可由观测数据直接检验（Li 2013）」。
- **理由**：N=1 时现行返回 0.4，`diagnose` 判 MCAR；语义误标（F-13）。不可检验时默认 MAR（prior 0.3）是保守选择。
- **拒绝**：保留启发式并改名（可接受但多一个键，语义仍易误用）；保持现状（验收 ③ 未满足）。
- **证据**：RESEARCH F-13 / §3.2.4；Li 2013 §1；T036-12。

### D9｜文档与披露

- `MissingTypeDiagnoser` / `_determine_missing_type` 注明：MNAR 标签由时序缺失依赖启发式给出，非形式检验。
- `_little_mcar_test` docstring：精确 EM、df=Σp_j−p、singleton、奇异一致、`Σ̃`。
- `_em_estimate` docstring：条件协方差、MLE、收敛条件。
- `StatisticalClassifier` docstring：VR H₀、DF τ_μ、MacKinnon 临界值。
- CHANGELOG v3.11.7「行为影响」段：DF 临界值、VR z2、Little 检验、checker NaN；`StatisticalClassifier` 标签可能变化；`MissingTypeDiagnoser` 的 `missing_type` / `recommendations` 可能随 p 修正翻转（合成数据探针 E3_T01/E3_T03 确认 MCAR 不翻转，复核 V-4）；无新增依赖。
- **理由**：P-036 验收 ⑤ 要求 CHANGELOG 行为变更；F-9 / F-13 是文案缺陷。

### D10｜版本、测试与快照

- 包版本 **3.11.6 → 3.11.7**；六锚点：
  `__init__.py:58`、`config_v2.py:371`、`reporting.py:40`、`pyproject.toml:7`、`tests/test_fix3_version_unification.py:34`、`tests/test_backtest/verify_fix3_manual.py:21`。
- 新增测试 `tests/test_p036_statistical_caliber.py`（T036-1~T036-15）；既有测试按 §10.3 迁移 / 守护。
- 快照：`scripts/p036_classifier_snapshot.py`（before/after 合成面板 + diff）；标定：`scripts/p036_size_calibration.py`（≥500 次 size）。
- **理由**：行为变更需可复现证据；`StatisticalClassifier` 不在生产路由（F-15），合成面板足够；真实面板可选、不用于调参。

---

## 4. 接口定义

### 4.1 `StatisticalClassifier.classify`（签名 / 返回词表不变）

```python
def classify(self, factor_data: pd.DataFrame) -> str:
    """'static' | 'dynamic' | 'mixed'.

    VR: H0 = level series serially uncorrelated (VR=1); uses LM (1988)
    m-corrected VR and heteroskedasticity-robust z2.
    DF: tau_mu from Delta y_t = alpha + gamma*y_{t-1} + eps_t;
    critical values from MacKinnon (2010) response surface.
    """
```

内部顺序：

```python
arr = factor_data.values
T, N = arr.shape
if T < self.vr_q * 2 or N < 10:
    return 'static'

vr, z1, z2 = self._panel_variance_ratio(arr, self.vr_q)
p_vr = 2 * norm.cdf(-np.abs(z2))
vr_rejects = p_vr < self.alpha

tau_df = self._compute_panel_df_tau(arr)          # demean=True -> tau_mu
tau_crit = self._df_critical_value(T, self.alpha)  # intercept=True
is_stationary = tau_df < tau_crit

# majority vote unchanged
```

### 4.2 `_compute_panel_df_tau`

```python
@staticmethod
def _compute_panel_df_tau(arr: np.ndarray, demean: bool = True) -> np.ndarray:
    """Panel DF tau.

    demean=True : tau_mu, Delta y = alpha + gamma*y_{t-1} + eps,
                  sigma2 / (T_eff-2), used by classify.
    demean=False: zero-mean tau, Delta y = gamma*y_{t-1} + eps,
                  sigma2 / (T_eff-1), retained for legacy tests.
    """
```

### 4.3 `_df_critical_value`

```python
_DF_TAU_MU_COEF = {
    0.01: (-3.43035, -6.5393, -16.786, -79.433),
    0.05: (-2.86154, -2.8903, -4.234, -40.040),
    0.10: (-2.56677, -1.5384, -2.809, 0.0),
}

@staticmethod
def _df_critical_value(T: int, alpha: float = 0.05,
                       intercept: bool = True) -> float:
    """MacKinnon (2010) tau_c response surface (intercept=True)
    or DF (1979) zero-mean tau asymptotic values (intercept=False).
    """
```

### 4.4 `_panel_variance_ratio`

```python
@staticmethod
def _panel_variance_ratio(arr: np.ndarray, q: int) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return (vr, z1, z2), each shape (N,).

    vr = sigma2_q / sigma2_1, with
      sigma2_1 = sum((x-mu)^2)/(T-1)
      sigma2_q = sum((S_t - q*mu)^2)/m, m=q*(T-q+1)*(1-q/T)
    NaN policy: nanmean/nansum throughout; a column with
    var1 <= 1e-12 (or non-finite) -> vr=1, z1=z2=0 (degenerate branch).
    z1 = homoskedastic LM statistic; z2 = heteroskedasticity-robust.
    """
```

### 4.5 `MissingTypeDiagnoser._em_estimate`

```python
def _em_estimate(self, data: np.ndarray, max_iter: int = 100,
                 tol: float = 1e-6) -> Tuple[np.ndarray, np.ndarray]:
    """Exact EM for multivariate normal mean/covariance with missing data.

    E-step includes conditional covariance
        C = Sigma_mm - Sigma_mo inv(Sigma_oo) Sigma_om.
    M-step is MLE (divide by n); convergence checks both mu and Sigma.
    """
```

### 4.6 `_little_mcar_test`（5 键不变）

```python
def _little_mcar_test(self, data: np.ndarray) -> Dict[str, Any]:
    """Little (1988) MCAR test.

    Returns {'statistic','p_value','df','patterns','is_mcar'}.
    df = sum_j p_j - p over all patterns with p_j > 0 (singletons included).
    Singular Sigma_g: pattern dropped from both d2 and df.
    Not testable (df < 1 / no observed cols): p=NaN, df=0, is_mcar=False.
    """
```

### 4.7 `MissingnessMechanismChecker.diagnose`（新增 1 键）

```python
def diagnose(self, raw_factor_with_missing: pd.DataFrame,
             returns: Optional[pd.DataFrame] = None) -> Dict[str, Any]:
    """Returns {
        'missingness_mechanism': 'MCAR' | 'MAR',
        'mnar_risk_prior': float,
        'little_mcar_pvalue': float,       # NaN if not testable
        'little_mcar_status': 'tested' | 'not_testable',
        'missing_return_correlation': float,
        'missing_pattern': str,
        'interpretation': str,
    }.
    """
```

### 4.8 `_little_mcar_test_simplified`

```python
def _little_mcar_test_simplified(self, data: pd.DataFrame) -> Optional[float]:
    """Return Little p-value, or None when the test is not testable.

    No heuristic fallback; callers must treat None as 'not_testable'.
    """
```

---

## 5. 替代方案

### 5.1 DF 方案 A：显式含截距 τ_μ + MacKinnon 响应面（选择）

- **描述**：D1 + D2。
- **优点**：对象与临界值严格匹配；T 依赖可复现；零新依赖；statsmodels 交叉验证。
- **缺点**：`demean` 语义变化；测试需迁移。
- **选择理由**：J1/J2 通过（size 5.05%）；外部锚点最强。

### 5.2 DF 方案 B：保留去均值统计量，仅改 τ_μ 临界值（否决）

- **描述**：只改 `_df_critical_value`。
- **优点**：改动最小；E1 size 5.11%。
- **缺点**：统计量是去均值近似，不是严格 τ_μ；MacKinnon 响应面严格对应含截距回归。
- **否决理由**：J1 严格性不足；改动面差异很小（同一方法内）。

### 5.3 DF 方案 C：改回 no-demean + τ 临界值（否决）

- **描述**：恢复零均值分支为生产路径。
- **优点**：与旧测试参考一致。
- **缺点**：因子水平通常非零均值；零均值假设不成立。
- **否决理由**：评审 §2.1 正是要求去均值；对象错误。

### 5.4 DF 方案 D：保持现状 + 文档（否决）

- **描述**：只改 docstring。
- **优点**：零代码。
- **缺点**：size 31%。
- **否决理由**：验收 ① 未满足。

### 5.5 VR 方案 A：m 修正 + z1 + z2（选择）

- **描述**：D3 + D4 + D5。
- **优点**：点估计无偏、异方差 size 5%、H₀ 文案正确；零新依赖。
- **缺点**：标签可能变化；需快照 / CHANGELOG。
- **选择理由**：J1/J2 通过；外部锚点最强。

### 5.6 VR 方案 B：仅改标签（否决）

- **描述**：只改 docstring / 规则表。
- **优点**：零行为变更。
- **缺点**：异方差 size 12%-15% 未修；验收 ② 允许但需披露。
- **否决理由**：本设计选择修复而非仅披露；若 Step 4 认为行为变更风险过高，可回退 B 并登记 U-2。

### 5.7 VR 方案 C：改为一阶差分 VR（否决）

- **描述**：对 `diff(arr)` 做 VR。
- **优点**：标准价格随机游走语义。
- **缺点**：改变「水平持续性」分类语义；`static` / `dynamic` 含义漂移。
- **否决理由**：超出 P-036 口径修正范围。

### 5.8 Little 方案 A：精确 EM + 全模式 + df + 奇异一致（选择）

- **描述**：D6 + D7。
- **优点**：MCAR size 6%；df 正确；奇异不膨胀 df。
- **缺点**：EM 代码更复杂；大 N 性能需测。
- **选择理由**：J1/J2 通过；现行 36% 不可接受。

### 5.9 Little 方案 B：仅修 singleton / df，保留 fill-in EM（否决）

- **描述**：只改模式循环与 df。
- **优点**：改动小。
- **缺点**：Σ̂ 仍低估 5.2%，size 20%-36%。
- **否决理由**：J2 不通过。

### 5.10 Little 方案 C：保持现状 + 文档（否决）

- **描述**：只改 docstring。
- **优点**：零代码。
- **缺点**：size 36%；df 失真。
- **否决理由**：验收 ③ 未满足。

### 5.11 checker 方案 A：删除伪 p + NaN/status（选择）

- **描述**：D8。
- **优点**：语义清晰；不可检验可识别。
- **缺点**：新增 1 键；N<2 行为变化。
- **选择理由**：J1/J4 通过；验收 ③。

### 5.12 checker 方案 B：启发式改名保留（否决）

- **描述**：新增 `mcar_prior_heuristic`，`little_mcar_pvalue=NaN`。
- **优点**：保留先验信息。
- **缺点**：多一个键；仍易误用。
- **否决理由**：本设计的 `mnar_risk_prior` 已承载先验；无需重复。

### 5.13 checker 方案 C：保持现状（否决）

- **描述**：`max(0.01, 1−2·rate)` 继续作 p。
- **优点**：零改动。
- **缺点**：N=1 → 0.4 → MCAR。
- **否决理由**：语义误标；验收 ③。

---

## 6. 数据结构

### 6.1 常量

```python
# statistical_classifier
_DF_TAU_MU_COEF = {
    0.01: (-3.43035, -6.5393, -16.786, -79.433),
    0.05: (-2.86154, -2.8903, -4.234, -40.040),
    0.10: (-2.56677, -1.5384, -2.809, 0.0),
}
_DF_TAU_COEF = {0.01: -2.58, 0.05: -1.95, 0.10: -1.62}  # zero-mean, DF 1979
```

### 6.2 返回结构

- `classify`：`str` 词表不变。
- `_panel_variance_ratio`：`Tuple[np.ndarray, np.ndarray, np.ndarray]`，形状 `(N,)`。
- `_little_mcar_test`：5 键不变（`statistic` / `p_value` / `df` / `patterns` / `is_mcar`）。
- `diagnose`：原 6 键 + `little_mcar_status`（共 7 键）。

---

## 7. 错误处理

| 错误场景 | 处理方式 | 用户可见信息 |
|---------|---------|------------|
| DF：`T_eff < 3`（含截距） | `sigma2` 分母 max(1)；τ 有限 / 0，不抛异常 | 正常 dict / label |
| DF：常数 / 零方差列 | `den=0` → γ=0、τ=0；不拒绝单位根 | label 由 majority vote |
| DF：`alpha` 非 0.01/0.05/0.10 | 分档到 5%（现行行为） | 同现行 |
| VR：`q = 1` | `theta=0` → z2=0；不拒绝；DF 仍生效 | label 正常 |
| VR：`q < 1` | 非法配置（构造默认 5；不新增校验） | 由调用方保证 |
| VR：`T < q*2` 或 `N < 10` | 早退 `'static'`（现行） | `'static'` |
| VR：常数 / 全 NaN 列 | `var1<=1e-12` → vr=1、z=0；不拒绝 | 不因 VR 伪拒绝 |
| Little：N < 2 | `p=NaN, df=0, patterns=0, is_mcar=False` | checker → `not_testable` |
| Little：无缺失 | `p=1, df=0, patterns=1, is_mcar=True` | MCAR |
| Little：单缺失模式（全部行缺同一列组） | `df=Σp_j−p<1` → `NaN` / not_testable | 不再伪 MCAR（复核 V-2 纠正现行 L355） |
| Little：df < 1 / 无观测列 | `p=NaN, df=0, statistic=NaN, is_mcar=False` | checker → `not_testable` |
| Little：奇异 Σ_g | 该模式从 d² 与 df 同时删除；df<1 → NaN | 同上 |
| Little：EM 未收敛（100 iter） | 返回当前估计，不抛异常 | p 正常 / NaN |
| checker：真实 p NaN / 异常 | `little_mcar_pvalue=NaN` + `little_mcar_status='not_testable'`；mechanism 默认 MAR（prior 0.3） | 明确状态 |
| checker：N=1 | 同上；不再返回 0.4 | 不再伪 MCAR |

---

## 8. 不变式（Invariants）

1. **DF 对象**：生产 `classify` 的 DF 统计量为显式含截距 τ_μ；`demean=False` 的零均值路径保留但仅测试 / 兼容。
2. **DF 临界值**：`intercept=True` 返回 MacKinnon τ_c 响应面；`T=231, α=0.05` ≈ −2.874；`intercept=False` 返回 −1.95。
3. **DF size**：随机游走面板（T=231，N≥100，≥100 次）拒绝率 ≤10%（目标 5%）。
4. **VR 点估计**：iid 面板 `mean VR` 与 1 的偏差 <0.01（T=231，N≥500）。
5. **VR 推断**：`classify` 使用 z2；异方差（两段 / 正弦）size ≤8%；`vr_rejects` 与 z2 的 p 判定一致。
6. **VR 文案**：类 docstring / 规则表不再出现 `VR rejects RW?`；H₀ 为 levels uncorrelated。
7. **Little EM**：完整数据下 `_em_estimate` 等于样本均值 + MLE 协方差；缺失数据下 Σ̂ 对角均值 >0.98（T≥1000，10% MCAR）。
8. **Little df**：`df = Σ_j p_j − p` 覆盖全部 p_j>0 模式（含 singleton）；不因 `len(indices)<2` 丢弃。
9. **Little 奇异**：奇异 Σ_g 从 d² 与 df 同时删除；不得 `d2+=0` 而 df 累加。
10. **checker 语义**：真实 p 不可得时不得输出启发式 p；`little_mcar_status` 明确 `'tested'|'not_testable'`。
11. **契约**：`classify` 返回词表不变；`_little_mcar_test` 5 键不变；`diagnose` 仅新增 1 键。
12. **依赖 / 语法**：零新增运行时依赖；Python 3.9；版本 3.11.7 六锚点。

---

## 9. 幻觉抑制审查（Step 3 自查 + Step 4 异构复核完成）

### 9.1 设计基于已验证的调研结论

- [x] 所有设计决策可追溯到 RESEARCH.md 的 F / E 编号（见 §2.1）。
- [x] 无未经验证的假设：τ_μ 临界值系数与 statsmodels 逐值一致；VR m/z2 与 `arch` 逐项一致；Little 精确 EM 经完备性 sanity。
- [x] 无论证驱动的归因扭曲：D-VR2 / D-L2 / 保持现状的否决由 E1 读数独立支撑。

### 9.2 替代方案审查

- [x] 至少列 2 个替代方案（DF 4 / VR 3 / Little 3 / checker 3）。
- [x] 每个替代方案有明确的采纳 / 否决理由与代价（§5）。

### 9.3 职责边界审查

- [x] 职责边界清晰（§2.3）；只改三模块的统计口径、docstring 与测试。
- [x] 不越界吞并 premium / E9 / 反向因果 / MNAR 形式检验。

### 9.4 Step 3 自查

- **结论**：PASS_WITH_NOTES（0×P1 / 0×P2；5×P3 已处置 / 披露）。
- **P3-1**：精确 EM 在大 N 下可能变慢 → Step 9 测 T=60,N=80（Step 3 探针 1.01 s，与现行 0.9 s 同级）；登记 U-7。
- **P3-2**：`little_mcar_status` 是新增键 → D8 / §4.7 / §10.3 已写明契约与测试；既有消费不读取该键，安全。
- **P3-3**：`demean=True` 语义由「去均值 no-intercept」改为「含截距 τ_μ」→ D1 / §4.2 docstring 明示；`demean=False` 旧路径保留。
- **P3-4**：DF 临界值用面板 T 而非逐列 nobs → §D2 已披露差异 <1e-3；逐列 `T_eff` 用于残差 df。
- **P3-5**：VR `q=1` 未显式校验 → §7 规定 theta=0 → z2=0，不拒绝；`q<1` 属非法配置（默认 5），不新增参数校验。
- **Step 4 复核**：见 §9.5（PASS_WITH_FIXES，5×P3 就地修复，升 v1.1 verified）。

### 9.5 Step 4 异构复核记录（2026-12-02，换模型 pass：GLM 独立基座对 DeepSeek 撰写的 v1.0）

- **结论**：**PASS_WITH_FIXES**（0×P1 / 0×P2 / 5×P3，全部就地修复 → 升 v1.1 verified）。
- **核对范围**：DESIGN 全文 vs RESEARCH v1.1（F 编号逐条映射 §2.1）、`statsmodels/tsa/adfvalues.py`（`tau_c_2010` N=1 三行系数逐值重读）、`arch` 8.0.0 z2/m 参数化（Step 2 已核 L1741/L1755/L1757/L1762）、版本 6 锚点 grep（`__init__.py:58` / `config_v2.py:371` / `reporting.py:40` / `pyproject.toml:7` / `test_fix3_version_unification.py:34` / `verify_fix3_manual.py:21` 全部在位 `3.11.6`）、checker 消费面（`threat_assessor.py` L132 仅消费 `missingness_mechanism` / `mnar_risk_prior`，不读 `little_mcar_*`）、现行 `missing_diagnoser.py` L355-356 边界、既有测试红→绿预期（E3_T01 / E3_T03 / task4 / step7 由 Step 3 探针支撑）。
- **确认成立的关键声明**：
  1. D2 系数表与 `tau_c_2010[0]` 三行逐值一致（1%: −3.43035/−6.5393/−16.786/−79.433；5%: −2.86154/−2.8903/−4.234/−40.040；10%: −2.56677/−1.5384/−2.809/0）；T036-2 的 −2.8741@231 与 Step 2 重测吻合，±0.005 容差可行（响应面手算 −2.874135）。
  2. D1 公式与 Step 1 探针 `df_tau_mu` 一致（xc=yl−x̄、yc=dy−Δȳ、残差 df n−2）；E1：τ_μ size 5.05%（200 reps）、快速 60 次 4.72%。
  3. D3/D4 与 `arch` 参数化一致；§4.4 退化分支（vr=1 / z=0）不破坏 `classify` 既有早退（T<2q / N<10 → 'static'）。
  4. D6 精确 EM 与完备性 sanity（Step 2：完整数据 mu/sigma diff 0 / 6.7e-16）及 Step 3 探针（E3_T01 p=1.0、seed42 MCAR p=0.94、MAR p≈2.8e-10）一致；既有弱断言不破。
  5. D8 加法键安全：`threat_assessor` 不读 `little_mcar_status`；`diagnostic_orchestrator` 整体透传 s1_report，无键级白名单。
  6. T036 红绿预期核对：T036-1/2/3/5/6/7/8/9/10/11/12 红（旧码无对应实现或数值不符）、T036-4/13 绿（守护）、T036-14 红→绿（版本）、T036-15 机械——与 §10.3 一致。
  7. §11.1 U-1~U-6 关闭 / U-7 开放的四元块齐全，净进展满足「关闭 ≥1 或新开 ≥1」。
- **5×P3 处置清单**（全部就地修复）：

| ID | 级别 | 位置 | 缺陷 | 处置 |
|----|------|------|------|------|
| V-1 | P3 | §10.4 | 标定脚本「MCAR 10%/25%, reps=200/100」与 RESEARCH J2「Little ≥200」不一致 | 已修：统一 reps=200/200 并注明满足 J2 |
| V-2 | P3 | D7 步骤② / §7 | `len(patterns)<2` 未区分「无缺失」与「单模式含缺失」——后者 df=Σp_j−p<1 应 not_testable；现行代码 L355-356 在此场景返回 p=1 属误判 MCAR，设计原文未显式纠正 | 已修：步骤② 条件改为「无缺失」；新增「单模式含缺失 → NaN」行与 L355 勘误注；§7 表补一行 |
| V-3 | P3 | §4.4 | VR 伪代码未声明 NaN 策略（因子面板含 NaN 是常态） | 已修：docstring 补 nanmean/nansum + 退化分支（并与既有 Degenerate 行合并去重） |
| V-4 | P3 | D9 | CHANGELOG 范围未提 `MissingTypeDiagnoser` 的 `missing_type` / `recommendations` 可能随 p 修正翻转 | 已修：CHANGELOG 段补披露（E3_T01/E3_T03 探针确认合成数据 MCAR 不翻转） |
| V-5 | P3 | §10.5 / T036-8 | T036-8（60 reps × 精确 EM ~0.5-1.5 s）无运行时预算 | 已修：§10.5 加「<90 s 总时长」预算行；超预算降 reps 并由标定脚本承载 J2 |

- **未升级 / 维持原判的项**：INV-3（单测 size 守卫 ≤10%）与 RESEARCH J2（≤7%，≥500 reps）分层维持——守卫粗粒度 + `p036_size_calibration.py` 精确，§10.3 注已披露；D8 不可检验默认 MAR（prior 0.3）维持（保守选择，CHANGELOG 披露）；D2 临界值传面板 T 而非回归 nobs（差 <1e-3，docstring 披露）维持；D7 小 df χ² 近似仅 docstring 披露、不加任意代码阈值维持；§11.2 决策矩阵不启用维持（Type-2 可逆）。
- **Step 5 输入**：D7 步骤② 精化后，IMPLEMENTATION 的 `_little_mcar_test` 骨架需含「无缺失 / 单模式含缺失」两分支；T036-9 断言需注明「无奇异模式时 df==Σp_j−p」。
- **Step 8 注记（2026-12-02，异构 pass：GLM-5.3-Flash 复核 DeepSeek 撰写的四文档）**：一致性复核 PASS_WITH_FIXES（0×P1 / 0×P2 / 4×P3 就地修复）——① §10.3 增 T036-16 行（单模式含缺失，Step 7 派生 → C-5 回填）；② §10.3 T036-11 断言收紧为「p=NaN、df=0」（与 IMPL Step 6 V-1 修复后构造一致）；③ §10.3 脚注 pytest 计数 13→14；④ 其余锚点零漂移，C-1~C-6 全过（详见 CHECKLIST §1.6）。

---

## 10. 对实施的输入

### 10.1 关键工程约束

1. **改动面**：
   - `modules/statistical_classifier/__init__.py`：DF 回归 / 临界值 / VR helper / docstring；
   - `modules/factor_imputer/core/missing_diagnoser.py`：`_em_estimate` / `_little_mcar_test` / docstring；
   - `modules/endogeneity_check/core/missingness_checker.py`：回退删除 / status / docstring；
   - `tests/unit/test_step7_statistical_classifier.py`（文案）；`tests/test_p036_statistical_caliber.py`（新增）；版本锚点 2 个测试。
2. **签名**：`classify` / `_compute_panel_df_tau` / `_em_estimate` / `_little_mcar_test` 不变；`_df_critical_value` 加 `intercept=True`（加法）；`_little_mcar_test_simplified` 返回 `Optional[float]`。
3. **阈值 / 常量**：不新增调参阈值；DF 系数为文献表；VR q 默认 5 不变；Little α=0.05 不变。
4. **零新依赖**；Python 3.9 语法。
5. **版本**：3.11.6 → 3.11.7；六锚点（§D10）。
6. **留痕**：CHANGELOG v3.11.7；`out/p036_classifier_before/after.json` + `p036_classifier_diff.md`；`out/p036_size_calibration.json`。
7. **台账**：P-036 行补 DESIGN 链接与进度；Step 10 回填 E-TODO。

### 10.2 风险与缓解

| 风险 | 缓解措施 |
|------|---------|
| DF 标签分布变化（随机游走从过度 stationary 转 mixed） | 合成快照 + CHANGELOG；`StatisticalClassifier` 不在生产路由（F-15） |
| VR z2 改变 `vr_rejects` | 合成快照；可回退 D-VR2（仅标签）并登记 U-2 |
| Little 精确 EM 改变 p / 既有测试 | Step 3 探针：MCAR seed42 p=0.94、E3_T01 p=1.0、E3_T03 p=1.0；既有断言不破 |
| `little_mcar_status` 新键 | 加法键；既有消费不读取；新测试断言 |
| `demean=True` 语义变化 | docstring + 单测；`demean=False` 保留 |
| 精确 EM 大 N 性能 | Step 9 测 T=60,N=80（1.01 s）与 T=200,N=10；U-7 |
| 小 df 的 χ² 近似不可靠 | docstring 披露；不在代码中加任意阈值 |
| 真实标签被误读为 bug | 合成 diff 逐项归因；CHANGELOG 行为影响段 |

### 10.3 测试矩阵（Step 9 固化）

| ID | 覆盖点 | 断言 | 旧码预期 |
|----|--------|------|---------|
| T036-1 | DF τ_μ 构造 | `_compute_panel_df_tau(demean=True)` vs 逐列含截距 OLS t 统计量，`allclose(rtol=1e-10)` | 红（旧为 demean no-intercept） |
| T036-2 | DF 临界值 | `_df_critical_value(231,0.05)` ≈ −2.8741 ±0.005；`intercept=False` = −1.95 | 红（旧 −1.95） |
| T036-3 | DF size | 随机游走 T=231,N=100,reps=100；拒绝率 ≤0.10 | 红（旧 ~31%） |
| T036-4 | DF 零均值守卫 | `demean=False` vs 既有参考，`allclose` | 绿（守护） |
| T036-5 | VR m 修正 | iid T=231,N=500,reps=100；`abs(mean VR−1)<0.01` | 红（旧 ~0.982） |
| T036-6 | VR z2 size | 两段方差 T=231,N=500,reps=300；z2 size ≤0.08 | 红（旧无 z2；z1 ~13%） |
| T036-7 | VR H₀ 文案 | `__doc__` 含 `uncorrelated`，不含 `RW?` | 红 |
| T036-8 | Little MCAR size | T=200,N=10,mr=0.1,reps=60；拒绝率 ≤0.15 | 红（旧 ~36%） |
| T036-9 | Little df | 10% MCAR；`res['df'] == Σp_j−N`（全模式） | 红（旧 164 vs 386） |
| T036-10 | 精确 EM | T=1000,N=10,10% MCAR；`mean(diag(Σ̂))>0.98` | 红（旧 0.948） |
| T036-11 | 奇异一致 | 共线构造（col2=col1 位相同线 + 前 2 行缺第 4 列）；`p=NaN`、`df=0`（旧码 df=3 / p=1.0） | 红（旧 df 累加） |
| T036-12 | checker 无伪 p | N=1,30% 缺失；`little_mcar_pvalue` 为 NaN + `little_mcar_status='not_testable'` | 红（旧 0.4） |
| T036-13 | 既有兼容 | E3_T01 MCAR / T03 prior / task4 n_static≥3 / step7 static/dynamic / fix_p0_df_tau / fix_p0_little_mcar | 绿（守护） |
| T036-16（Step 8 派生回填） | 单模式含缺失 | 20×4 第 4 列全 NaN（patterns=1，p_j=3）：`p=NaN`、`df=0`、`patterns=1`、`is_mcar=False`；旧码同构造实测 `p=1.0 / df=0 / is_mcar=True`（伪 MCAR） | 红（旧伪 MCAR） |
| T036-14 | 版本锚点 | 六锚点 3.11.7；`test_fix3_version_unification` 9 passed | 红（旧 3.11.6） |
| T036-15 | 语法 / 依赖 | AST 通过；无 PEP 604 / `match`；无新 import | 绿 / 机械 |

> T036-1~T036-12 与 T036-16 为单元测试（共 14 例 pytest）；T036-13 为既有测试兼容守护；T036-14/T036-15 为 Step 9 机械校验。T036-3/T036-8 为**粗粒度 size 守卫**（60-100 次）；精确 size 由 `scripts/p036_size_calibration.py`（≥500 次）在 Step 9 报告。

### 10.4 快照与标定方案

- **`scripts/p036_classifier_snapshot.py`**：
  - 面板：random walk（T=231,N=60）、AR(1)=0.95、AR(1)=0.5、白噪声、AR(1)=−0.3、异方差白噪声、常数；
  - 字段：`label`、`n_static/n_dynamic/n_mixed`、`mean_vr`、`z1_reject_count`、`z2_reject_count`、`df_tau_median`、`df_crit`、`df_reject_rate`；
  - `--mode before|after --output out/p036_classifier_{before,after}.json`；`--compare` → `out/p036_classifier_diff.md`；
  - before 在 v3.11.6 代码上运行，after 在 v3.11.7 上运行；只读、不改生产。
- **`scripts/p036_size_calibration.py`**：
  - DF：T ∈ {120,231,500}，reps=500；VR：iid/两段/正弦，reps=500；Little：MCAR 10%/25%，**reps=200/200**（均满足 RESEARCH J2「Little ≥200」；复核 V-1）；
  - 输出 `out/p036_size_calibration.json` + `p036_size_calibration.md`（size + 二项 95% CI）。
- **真实面板**：可选；若 `E:\Ashare_data` 可用，可对一个 6 因子面板跑 before/after，但**不得用于选择 q / alpha / 临界值**；不作为 J2 证据。
- **Step 3 兼容性探针**：[out/p036_step3_probe.py](../../out/p036_step3_probe.py) / [p036_step3_probe.json](../../out/p036_step3_probe.json)（E3_T01 p=1.0、task4 n_static=7、step7 static/dynamic、DF size 4.72%、精确 EM T=60,N=80 1.01 s）。

### 10.5 性能预算

| 项 | 预算 | 依据 |
|----|------|------|
| `classify`（T=231,N=100） | <10 ms | 现行 <5 ms；新增 z2 为 q−1=4 次向量化运算，O(q·T·N)，量级不变 |
| `_little_mcar_test`（T=60,N=80，10% MCAR） | <2 s | Step 3 探针精确 EM 1.01 s（现行 0.9 s） |
| `_little_mcar_test`（T=200,N=10） | <0.5 s | 精确 EM 100 次内收敛；Step 9 实测 |
| T036-8 单测（60 reps × 精确 EM） | <90 s 总时长 | 单次 ~0.5-1.5 s；超预算则降 reps 并由标定脚本承载 J2（复核 V-5） |
| 新增依赖 | 0 | numpy / pandas / scipy 既有 |

---

## 11. 未决项登记（四元块）与决策矩阵

### 11.1 未决项登记

> 形态权威定义见 `SPEC_PROCESS.md`「迭代收敛与未决项登记」节；本模板只引不复制。

- **U-1 DF 口径：显式含截距 τ_μ vs 去均值近似**（**本设计关闭**）
  - **判据**：J1（含截距 τ_μ）+ J2（size ≤7%）+ J4（契约最小改动）。
  - **触发条件**：无（已关闭）；若 Step 4 复核认为 `demean` 语义变化不可接受，回退 D-DF2（仅临界值）并重开。
  - **当前倾向**：D1 + D2（显式含截距 + MacKinnon 响应面）。
  - **证据等级**：E1（31% → 5%）+ T3/T1-code（DF 1979 / MacKinnon 2010 / statsmodels）。

- **U-2 VR 口径：m+z1+z2 vs 仅标签**（**本设计关闭**）
  - **判据**：J1（H₀ 语义）+ J2（异方差 size ≤7%）。
  - **触发条件**：无（已关闭）；若 Step 4 认为行为变更风险过高，回退 D-VR2 并披露 z1 size 12%-15%。
  - **当前倾向**：D3 + D4 + D5（m + z2 + 标签）。
  - **证据等级**：E1（z1 12%-15% vs z2 5%）+ T1-code（LM 1988 / arch）。

- **U-3 Little 实现：精确 EM vs 仅 pattern/df**（**本设计关闭**）
  - **判据**：J1（df=Σp_j−p、Σ̃）+ J2（MCAR size ≤7%）。
  - **触发条件**：无（已关闭）；若 U-7 性能不可接受，降级为「精确 EM + 全模式」并保留 df/奇异修正，不得保留 fill-in EM。
  - **当前倾向**：D6 + D7。
  - **证据等级**：E1（36% → 6%；diag 0.948 → 0.993）+ T1（Little 1988 / Li 2013）。

- **U-4 checker 伪 p：删除 vs 改名**（**本设计关闭**）
  - **判据**：J1（键语义）+ J4（契约）+ J6（披露）。
  - **触发条件**：无（已关闭）；若下游依赖启发式 prior，重开并新增 `mcar_prior_heuristic`。
  - **当前倾向**：D8（删除回退；NaN + `little_mcar_status`）。
  - **证据等级**：E3 + E1（N=1 → 0.4）+ T1（Li 2013 §1）。

- **U-5 H₀ 文案：uncorrelated vs random walk**（**本设计关闭**）
  - **判据**：J1（与统计对象一致）。
  - **触发条件**：无（已关闭）。
  - **当前倾向**：D5（levels uncorrelated）。
  - **证据等级**：E3（L13/L19）+ T1（LM 1988）。

- **U-6 快照：合成 vs 真实面板**（**已关闭；Step 10 后复核 2026-12-02**）
  - **判据**：`StatisticalClassifier` 不在生产路由（F-15）；合成面板足够。
  - **触发条件**：下游新增真实面板消费；重开并补真实快照。
  - **当前倾向**：D10 合成面板 + 可选真实面板（不用于调参）。
  - **证据等级**：E3 + E4。
  - **复核结论**：生产路由 0 命中（`pipelines_v2.py` L1239-1240 明确不再调用 + 全仓 import 仅 demo/scripts/tests）；真实面板快照已补（`out/p036_u6_real_snapshot.{json,md}`：LT_debt_ratio 242×5589 `mixed→mixed`、UTR_turnover 12×5659 `dynamic→mixed`），仅作披露、不用于调参；触发条件未发生 → **关闭**。

- **U-7 精确 EM 大 N 性能**（**触发成立；Step 10 后复核 2026-12-02，待裁决处置**）
  - **判据**：T=60,N=80 的 `_little_mcar_test` <2 s；T=200,N=10 <0.5 s。
  - **触发条件**：Step 9 实测超预算，或下游 N>80 的面板进入 S1。
  - **当前倾向**：精确 EM；必要时限制模式数 / 迭代，但不得牺牲 J2。
  - **证据等级**：E1（Step 3 探针 1.01 s）+ E4。
  - **复核读数**（`out/p036_u7_probe.{json,md}`，seed=2026）：判据两档 **PASS**（60×80 = 1.010 s；200×10 = 0.021 s）；S1 端到端 1.055 s / 0.034 s；瓶颈 = Little EM（分段 0.963/1.0 s）。但规模曲线 **N>80 超线性恶化**：T=60 下 N=40 0.47 s / N=80 1.01 s / **N=120 194.9 s** / **N=160 >25 min**（中断）。下游触发面：demo `(60,500)`、`cache/` 真实矩阵 `(242,5589)` / `(12,5659)`；S1 默认关（`enable_missingness_diagnosis=False`）但可显式启用。→ 触发条件「下游 N>80 面板进入 S1」**成立**；处置选项 A（N>80 护栏 → not_testable）/ B（仅文档约束）/ C（算法优化）**已落档初步方案**（[FOLLOWUP_U6_U7.md](./FOLLOWUP_U6_U7.md) §4），**暂不处置**（用户裁决 2026-12-02）。

> **净进展**：本轮关闭 U-1~U-6（设计裁决），新开 U-7（性能，带可机械识别触发条件），满足「关闭 ≥1 或新开 ≥1 且带触发条件」。

### 11.2 决策矩阵

**不启用**：本 feature 为 Type-2（可逆）——DF / VR / Little 均为代码层单点回退（保留旧公式 / 旧路径），无 schema / 数据迁移 / 不可逆契约。按 `SPEC_PROCESS.md`，可逆项先做再改，不启动决策矩阵。

---

**Review 签字**: _________ 日期: _________
