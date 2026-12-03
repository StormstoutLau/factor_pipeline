# P-033 设计 — U-1 符号门噪声稳健化（DESIGN）

---
id: p033-sign-gate-robustness-DESIGN
type: design
version: 1.1
status: verified
date: 2026-12-01
depends: [p033-sign-gate-robustness-RESEARCH]
upstream: docs/PROGRESS.md P-033
---

> **Feature**: `modules/factor_health/__init__.py` 的 Premium 符号稳定性门——把门统计对象由 raw β_t 改为平滑 λ̂，阈值继承，保持诊断键 / 词表 / 单参接口不变。
> **创建日期**: 2026-12-01
> **状态**: verified（Step 3 自查 PASS_WITH_NOTES（2×P3）+ Step 4 异构复核 PASS_WITH_FIXES（0×P1 / 0×P2 / 7×P3 全部就地修复，见 §9.5））
> **Spec 步骤**: Step 3-4
> **基于调研**: [RESEARCH.md](./RESEARCH.md)（v1.1 verified；F-1~F-10 + E-1~E-6 + U-0 关闭 / U-1~U-5 登记）
> **批次档位**: **T1**（`modules/factor_health/` 运行时 + `tests/`）
> **包版本**: 3.11.5 → **3.11.6**（patch：符号门基准变更；键 / 词表不变）

---

## 1. 设计目标

把 P-033 的裁决写死为可实施、可审计的设计：

1. **对象纠正**：符号门统计量从 raw β_t 的实现符号改为平滑 λ̂（潜在均值路径），解决「低信噪比下实现符号天然≈50% 翻转」的对象错配（D1-D2）。
2. **口径分离**：显式区分 gate / anchor 基准（λ̂）与衰减拟合基准（raw β_t），消除 C1 探针中隐含的三基准混合（D3）。
3. **接口稳定**：`_detect_decay(y, mode='raw')` 保持单参签名，9 处单参 monkeypatch 与 P-032 T03-T13 全部兼容；不新增参数、不新增诊断键（D4-D6）。
4. **披露与留痕**：前视、带宽敏感性、键语义变化写进 docstring / CHANGELOG；before/after 真实 6 因子 diff 逐项归因（D7-D9）。

**职责外（不回答）**：FM t / HAC 口径与阈值 2.0/1.0；断点检测；`legacy_abs` 旧口径的语义；形式化恒定性检验（U-4）；单边区制滤波（U-2）；阈值重新标定（U-1）。

---

## 2. 设计依据

### 2.1 调研结论

| 调研发现 | 设计决策 | 引用 |
|---------|---------|------|
| F-1 现行门在 raw β_t 实现符号上统计；F-2 6/6 恒触发 | D1 改在平滑 λ̂ 上统计 | RESEARCH §3.1 / §3.0 |
| F-3 SE 加权后仍 0.44-0.60 翻转，实现符号不是方向稳定性的充分统计量 | D1 拒绝「精度加权实现符号」；对象改为潜在均值 | RESEARCH §3.2.1 / §3.4 |
| F-4 λ̂ 统计 flip 0.014-0.056、nonpos 0.041-0.397；仅 high_52w 触发 | D1-D2 采用 λ̂ + 继承阈值 | RESEARCH §3.2.1 |
| F-5 标签对 bw 6/12/24 稳健、门状态不稳健 | D9 冻结证据链 bw=12；不改类默认 24；披露 | RESEARCH §3.2.2 / V-4 |
| F-6 零穿越 / CI 全程排除 0 过严 | D2 保留带容忍度的占比阈值，不采用严格规则 | RESEARCH §3.2.3 |
| F-7 C2 AND 与 OR 同真；F-9 C3 仍检验实现符号；E-4 反对事后调阈值 | §5 否决 C2/C3/C4 | RESEARCH §3.5 / §4.6 |
| F-8 / E-1 参数恒定性检验尺寸可控但不直接输出符号 | 本批不实现（不新增设计决策），登记 U-4 | RESEARCH §3.3 |
| E-3 局部水平 / 状态空间：λ̂ 是 smoothed state 估计 | D1 的对象依据；D8 前视披露 | RESEARCH §3.3 E-3 |
| V-3 C1 探针 gate/anchor/fit 三基准混合 | D3 显式分离三基准 | RESEARCH §5.4 V-3 |
| F-10 诊断键 41 个、词表被测试固定；生产调用点仅 diagnose | D6 键 / 词表不变；D4 单参接口 | RESEARCH §3.1 / §3.7 |
| P-032 D1 单参签名契约（8 处 `monkeypatch.setattr` + p032 T12 实例属性直接赋值单参 lambda，共 9 处单参替换点） | D4 内置平滑，不新增 `gate_series` 参数 | RESEARCH §3.7；P-032 DESIGN D1；复核 P3-③ 核对 L756-L978 / T12 L276 |

### 2.2 相关 ADR

（无——仓内未建立 ADR 目录；本 feature 的裁决记录见 RESEARCH §6.4 与本文 §3。）

### 2.3 职责边界

- **职责内**：Premium 符号门的统计对象、阈值继承方式、`_detect_decay` 内部 gate 计算、`diagnose` 的单源接线、诊断键语义披露、测试迁移与真实面板 diff。
- **职责外**：FM t 口径、断点检测、衰减模型形式、`premium_mean/std` 的平滑口径、形式化稳定性检验、单边滤波。
- **不越界**：不改变 `legacy_abs` 旧口径；不改变 `_premium_sign_stats` 的公式与阈值常量；不新增诊断键或词表；不引入新依赖。

---

## 3. 设计决策

### D1｜符号门统计对象：平滑 λ̂（潜在均值）

- `_detect_decay(y, mode='raw')` 在计算符号统计前，先用 **同一估计器带宽** 对 `y` 做 Epanechnikov 平滑：
  `gate_series = self.estimator._smooth_betas(arr)`。
- `sign_stats = _premium_sign_stats(gate_series)`；`sign_unstable`、`sign_flip_rate`、`nonpositive_share`、`sign_anchor` 全部来自该统计。
- 平滑器与 `diagnose` 现有 `lambda_hat` 完全同源（同一 `beta_raw`、同一 `bandwidth`、同一 `_smooth_betas`），因此生产路径上 `diagnose` 的 `premium_sign_*` 与 `_detect_decay` 的 `decay_sign_*` **逐值一致**。
- **拒绝**：raw β_t（现状，F-2/F-3）；SE 加权 raw（C3，F-3）；两阈值 AND（C2，F-7）——见 §5。
- **证据**：RESEARCH §3.4 代数 + §3.2.1 E1；E-3 状态空间框架。

### D2｜阈值：继承 0.25 / 0.30，不新增调参

- `SIGN_NONPOSITIVE_MAX = 0.25`、`SIGN_FLIP_MAX = 0.30` **不改数值、不改语义位置**；只把统计量从 raw 符号换成 λ̂ 符号。
- 判定式不变：`unstable = nonpositive_share(λ̂) > 0.25 or sign_flip_rate(λ̂) > 0.30`。
- **理由**：P-032 E4 预注册禁止回改；本批不引入新阈值、不按标签调参（RESEARCH §3.6 T1 路线）。若 Step 4 复核认为阈值迁移不可接受，走 T2 蒙特卡洛标定（U-1），新增 λ̂ 专用常量并保留 raw 常量，**不回改 P-032 常量**。
- **披露**：阈值来源在 docstring / CHANGELOG 写明「继承 P-032 raw 阈值，应用于 λ̂ 统计量；未重新标定」。

### D3｜三基准显式分离

| 基准 | 取值 | 用途 |
|------|------|------|
| **gate / anchor 基准** | `lambda_hat = _smooth_betas(raw β_t)` | `sign_anchor`、`sign_flip_rate`、`nonpositive_share`、`sign_unstable` |
| **fit 基准** | `raw β_t` | 衰减拟合序列 `series = sign_anchor × β_t`；`decay_n_used` 统计 `series > 1e-12` |
| **legacy 基准** | `y` 本身（调用方传入，通常是 λ̂） | `mode='legacy_abs'`：`abs(y)` + 旧 lag，不做平滑、不走门 |

- 明确写入 `_detect_decay` docstring：**anchor 来自 λ̂，拟合值是 raw β_t**；不得把 `decay_basis='raw'` 误读为「符号统计也来自 raw」。
- 拒绝「anchor 来自 raw、gate 来自 λ̂」：门通过而 anchor 与门方向冲突时不可解释（V-3）。
- 拒绝「拟合值也用 λ̂」：会回到 P-032 D1 已否决的平滑衰减口径。

### D4｜接口：保持 `_detect_decay(y, mode='raw')` 单参签名

- **不新增** `gate_series` / `sign_stats` 参数；平滑在方法内部完成。
- 理由：
  1. P-032 D1 明确「单参签名，确保 8 处 `monkeypatch.setattr(diag, '_detect_decay', lambda y: ...)` 不破」；当前仓内单参替换点共 **9 处**（`test_layer3_factor_health.py` 8 处 `monkeypatch.setattr`（L756/L777/L801/L874/L899/L920/L941/L961）+ `test_p032_premium_health.py` T12 1 处实例属性直接赋值 `d._detect_decay = lambda y: ...`（L276））。
  2. 自包含：`_detect_decay` 的语义不依赖调用方是否传 λ̂；直接调用与 `diagnose` 走同一口径。
  3. 避免「调用方传错基准」的隐性接口。
- 代价：`diagnose` 已算过 λ̂，`_detect_decay` 内部会再平滑一次；T≤300、h≤24 时开销可忽略（Step 9 性能披露）。
- **拒绝**：可选 `gate_series` 参数（需改 9 处测试 + 新增参数契约）；实例属性传递（隐式状态、易污染直接调用）。

### D5｜`diagnose` 单源接线

- 顺序改为：
  1. `lambda_hat = self.estimator.estimate(...)`；
  2. `beta_raw = getattr(..., '_beta_raw', lambda_hat)`；
  3. `sign_stats = _premium_sign_stats(lambda_hat)`；若 `n_valid == 0`，回退 `_premium_sign_stats(beta_raw)`；
  4. `td_result = self._detect_decay(beta_raw)`（内部平滑得到同一 λ̂）；
  5. `fm_t = self._premium_fm_t(beta_raw)`；
  6. `_classify_premium_health(..., sign_stats=sign_stats, fm_t=fm_t)`。
- `premium_sign_*` 与 `decay_sign_*` 在正常路径上逐值一致（同一 λ̂）；`decay_sign_*` 由 `_detect_decay` 内部统计，`premium_sign_*` 由 `diagnose` 统计。
- `_classify_premium_health` 的 `sign_stats=None` 回退仍为 raw（直接调用兼容）；生产路径始终注入 λ̂ 统计。

### D6｜诊断键与词表：41 键不变，语义改为 λ̂ 基准

- **键名 / 数量 / 词表全部不变**（`ES/TD/ES+TD/stable/suspect/insignificant`）。
- 数值语义变化（7 个键，复核 P3-② 勘误，分布见下）：
  - `premium_sign_flip_rate`、`premium_nonpositive_share`、`premium_sign_unstable`；
  - `decay_sign_flip_rate`、`decay_nonpositive_share`、`decay_sign_unstable`；
  - `decay_sign_anchor`。
  以上均由 λ̂ 统计；`decay_basis='raw'` 仍指「拟合输入为 raw β_t」。
- **不新增键**（拒绝 raw + 新键的 41→42+ 方案，登记 U-3）；若未来下游需要 raw 描述读数，再独立裁决。
- **键分布精确说明（复核 P3-②）**：上列共 **7 个键**（非 6）：`premium_sign_*`（3）+ `decay_sign_anchor`（1）在 `diagnose` 41 键 dict 中；`decay_sign_flip_rate` / `decay_nonpositive_share` / `decay_sign_unstable`（3）在 `_detect_decay` 的 12 键 dict 中（`diagnose` 不透出，经 `td_result` 内部消费）。两组全部由 λ̂ 统计。
- docstring 在 `diagnose` / `_detect_decay` 的返回键说明处加一行：`sign gate basis = smoothed lambda_hat; decay fit basis = raw beta_t`。

### D7｜`legacy_abs` 与短样本：零行为变更

- `mode='legacy_abs'`：**不平滑、不走门**；符号统计仍对传入 `y`（快照脚本传 λ̂）计算，`series = abs(y)`，lag 仍 `min(4, n_used//4)`。P-032 legacy 保真断言继续成立。
- `n_valid < 30`：在平滑之前早退，返回 12 键默认值（`decay_sign_*` 为 None/False），不调用 `_smooth_betas`。
- 全 NaN / 短样本：同早退。
- `_smooth_betas` 返回全 NaN（异常退化）：gate 统计 `n_valid == 0` → 回退 `_premium_sign_stats(arr)`（raw），不静默放行。

### D8｜前视与带宽披露

- **前视**：λ̂ 是中心 Epanechnikov 平滑（使用 `t±h` 信息），属 smoothed state；`diagnose` 的 `premium_mean/std` 已使用同一 λ̂，本批不新增前视面。docstring / CHANGELOG 显式披露；若 `premium_health` 未来进入决策链，按 U-2 改单边 rolling。
- **带宽**：类默认 `bandwidth=24` 不变；P-033 证据链（真实 6 因子快照）沿用 **bw=12**（与 P-032 证据链一致）。门状态对带宽敏感（RESEARCH F-5），docstring 注明「gate 依赖 smoothing bandwidth；换带宽需重新披露，不得按标签选带宽」。

### D9｜版本与留痕

- 包版本 **3.11.5 → 3.11.6**（patch）；六锚点同步。
- CHANGELOG「行为影响」写明：
  - `diagnose` 的 `premium_health` 在真实 6 因子上由 `suspect×5 + insignificant×1` 变为（预期）`stable×3 + TD×1 + suspect×1 + insignificant×1`；
  - 6 个 sign 披露键由 raw 改为 λ̂ 基准；
  - `_detect_decay` 单参接口与 `legacy_abs` 不变；
  - 无新增依赖、无新增键。

---

## 4. 接口定义

### 4.1 `PremiumEstimator._smooth_betas`（复用，不改）

```python
def _smooth_betas(self, beta_t: np.ndarray) -> np.ndarray:
    """Epanechnikov kernel smoothing of β_t → λ̂(t)."""
```

- 保持现状；P-033 仅在 `_detect_decay` 内部调用，不修改。

### 4.2 `FactorHealthDiagnoser._detect_decay`（签名不变，内部口径变更）

```python
def _detect_decay(self, y: np.ndarray, mode: str = 'raw') -> Dict:
    """Detect exponential decay in premium via log-linear fit.

    mode='raw'        : fit on raw β_t; sign gate on smoothed λ̂
                        (same bandwidth as estimator); NW1994 lag.
    mode='legacy_abs' : fit on abs(y) with min(4, n//4); no smoothing,
                        no sign gate (legacy reproduction only).

    gate/anchor basis   = smoothed λ̂ = _smooth_betas(y)
    fit basis           = raw β_t (mode='raw') / abs(y) (mode='legacy_abs')

    Raises:
        ValueError: mode 非法。
    """
```

内部顺序：

```python
arr = np.asarray(y, dtype=float).ravel()
valid = np.isfinite(arr)
n_valid = int(valid.sum())
if n_valid < 30:
    return result

if mode == 'raw':
    gate = self.estimator._smooth_betas(arr)
    stats_sign = _premium_sign_stats(gate)
    if stats_sign['n_valid'] == 0:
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
    return result

if mode == 'raw':
    series = stats_sign['sign_anchor'] * arr[valid]
else:
    series = np.abs(arr[valid])
```

- 其余（`keep > 1e-12`、`n_used >= 10`、log 拟合、NW1994、单侧 p、`half_life_threshold`）**逐行不变**。
- 返回 12 键不变；短样本 / 全 NaN 的默认值不变。

### 4.3 `FactorHealthDiagnoser.diagnose`（签名不变，接线顺序变更）

```python
lambda_hat = self.estimator.estimate(factor, forward_returns)
beta_raw = getattr(self.estimator, '_beta_raw', lambda_hat)
bp_result = self._resolve_breakpoints(beta_raw, breakpoint_mode, m_max)

sign_stats = _premium_sign_stats(lambda_hat)
if sign_stats['n_valid'] == 0:
    sign_stats = _premium_sign_stats(beta_raw)

td_result = self._detect_decay(beta_raw)   # 单参；内部对 beta_raw 平滑
fm_t = self._premium_fm_t(beta_raw)
premium_health = self._classify_premium_health(
    beta_raw, bp_result, td_result,
    sign_stats=sign_stats, fm_t=fm_t,
)
```

- `td_result = self._detect_decay(beta_raw)` 必须保持**单位置参数**，不传 `gate_series`。
- `_classify_premium_health` 签名与回退不变。

### 4.4 `_premium_sign_stats`（不改）

```python
def _premium_sign_stats(beta: np.ndarray) -> Dict[str, object]:
    """Premium 符号统计；输入由调用方决定（生产为 λ̂）。"""
```

- 公式、边界、零值处理、`n_valid` 语义全部不变；Step 9 不改该函数。

### 4.5 诊断字典（fitted=True，41 键不变）

| 键组 | 键 | 本批语义 |
|------|----|---------|
| sign 披露（3） | `premium_sign_flip_rate` / `premium_nonpositive_share` / `premium_sign_unstable` | **λ̂ 基准** |
| decay sign（1，在 41 键 dict） | `decay_sign_anchor` | **λ̂ 基准**（anchor 用于 raw 拟合序列的符号） |
| decay 口径（4） | `decay_basis` / `decay_hac_lag` / `decay_n_used` | `decay_basis='raw'` 不变；`decay_n_used` 基于 raw β_t |
| 其余 30 键 | —— | 不变 |

> 注（复核 P3-②）：`decay_sign_flip_rate` / `decay_nonpositive_share` / `decay_sign_unstable` 属 `_detect_decay` 12 键 dict（TD_KEYS），**不在** `diagnose` 返回值中（`diagnose` 仅透出 `decay_sign_anchor`，见 [__init__.py](../../modules/factor_health/__init__.py) L945-L957）；语义同改 λ̂ 基准。

---

## 5. 替代方案

### 5.1 方案 A：λ̂ 门 + 内置平滑 + 阈值继承（选择）

- **描述**：`_detect_decay` 内部对 raw `y` 做同带宽 Epanechnikov 平滑，再沿用 0.25/0.30 判定。
- **优点**：对象正确（潜在均值）；单参接口与 9 处单参替换点不变；P-032 T03-T13 兼容（E1 探针已验：T06/T07/T13 仍触发，T04/T05 仍检出）；零新键 / 零新依赖。
- **缺点**：阈值原为 raw 统计预注册，迁移到 λ̂ 属「统计量替换、阈值继承」；中心平滑含前视；带宽敏感。
- **选择理由**：判据映射（RESEARCH §4.5）——J1 通过（对象为潜在均值）；J4 通过（键 / 词表 / 依赖契约最小）；J6 通过（D8 披露 smoothed 前视）；J5 为**报告义务**（stable 可达性 + before/after diff），由 §10.4 快照方案承载，不以最大化 stable 调参；J2/J3 在 T1 继承路线下按 RESEARCH §4.5 J2 行注「视为已冻结，不重标定」豁免（若复核推翻 T1 则走 T2 补 size/power 标定）。C1b（filtered）仅在前视进入决策链时启用（U-2）。

### 5.2 方案 B：`gate_series` 可选参数（否决）

- **描述**：`_detect_decay(y, mode='raw', gate_series=None)`，`diagnose` 传 λ̂。
- **优点**：无重复平滑；基准显式。
- **缺点**：破坏 9 处单参 monkeypatch；新增参数契约；调用方可能传错基准。
- **否决理由**：P-032 D1 单参契约；收益仅为一次 O(T·h) 平滑，成本不匹配。

### 5.3 方案 C：保持 raw 门（否决）

- **描述**：现状；仅在文档裁决「stable 在 raw 月频不可达」。
- **优点**：零代码改动。
- **缺点**：6/6 恒触发；`stable` 不可达；衰减整体早退（volatility TD 丢失）。
- **否决理由**：RESEARCH F-2/F-3 证明对象错配；P-033 台账要求裁决。

### 5.4 方案 D：SE 加权 raw 符号（否决）

- **描述**：只统计 `|t| ≥ t_min` 的月份符号。
- **优点**：利用估计精度。
- **缺点**：E1 显示 |t|≥1.96 仍 0.44-0.60 翻转；仍检验实现符号。
- **否决理由**：对象未变；新增 `t_min` 参数；无外部锚点。

### 5.5 方案 E：两阈值 AND（否决）

- **描述**：`nonpositive > 0.25 and flip > 0.30` 才 unstable。
- **优点**：零新参数。
- **缺点**：当前 6/6 两个阈值同时越线，AND 与 OR 同真；无统计锚点。
- **否决理由**：E1 F-7；纯逻辑改动无效果。

### 5.6 方案 F：阈值提高（否决）

- **描述**：把 flip / nonpos 阈值提到实测分布之外。
- **优点**：stable 可达。
- **缺点**：阈值由标签反推；等于关闭门；违反 E4 预注册。
- **否决理由**：RESEARCH E-4 / §4.6；data snooping。

### 5.7 方案 G：形式化恒定性检验 / 区制转换（本批否决，登记 U-4）

- **描述**：Nyblom / Hansen / CUSUM 或 2 状态 Markov switching。
- **优点**：尺寸可控 / 概率化；外部锚点强。
- **缺点**：不直接输出符号；实现与测试成本高；需新增键 / 判定规则。
- **否决理由**：超出 P2 patch 范围；C1 已满足 J1/J4/J6；登记 U-4。

---

## 6. 数据结构

### 6.1 配置与常量（不变）

```python
SIGN_NONPOSITIVE_MAX = 0.25  # 不变
SIGN_FLIP_MAX = 0.30         # 不变

class FactorHealthDiagnoser:
    def __init__(self, bandwidth: int = 24, alpha: float = 0.05, ...):
        # 默认 bandwidth=24 不变；P-033 证据链使用 12
```

### 6.2 诊断字典（41 键，语义表见 §4.5）

- `fitted=True`：`OLD_KEYS` 30 + `NEW_KEYS` 11 = 41。
- `fitted=False` 表述勘误（复核 P3-①）：`FactorHealthDiagnoser.diagnose` **无** `enabled` / `fitted` 分支（grep `fitted|enabled` 在 `modules/factor_health/__init__.py` 0 命中），恒返回 41 键 dict；`{'enabled': False, 'fitted': False}` 形态属于其他模块（如 backtest enable 模式），与本批无关。
- `_detect_decay` 返回 12 键不变。

---

## 7. 错误处理

| 错误场景 | 处理方式 | 用户可见信息 |
|---------|---------|------------|
| `mode` 非法 | `_detect_decay` 抛 `ValueError`（现状） | `unknown decay mode: ...` |
| `y` 短样本（n_valid < 30） | 早退，返回 12 键默认值；**不调用平滑** | `has_decay=False`、`half_life=None`、`decay_n_used=0` |
| `y` 全 NaN | 同上 | 同上 |
| `y` 恒 0（零序列，如 `np.zeros`） | 平滑 λ̂ 恒 0 → `nonpositive_share=1.0` → gate 触发 | `decay_sign_unstable=True`、`half_life=None` |
| `y` 非零常数（零方差非零均值） | 平滑 λ̂ 恒该常数 → gate 不触发 → 走拟合 | `decay_sign_unstable=False`；T03 常数正序列同路径 |
| `_smooth_betas` 全 NaN（异常退化） | gate 统计 `n_valid==0` → 回退 raw 统计 | 键值正常，不抛异常 |
| `diagnose` 的 λ̂ 全 NaN | `sign_stats` 回退 raw 统计 | `premium_sign_*` 为 raw 读数 |
| `legacy_abs` + 任何输入 | 不平滑、不走门；旧口径逐值不变 | —— |
| 外部 monkeypatch `_detect_decay`（单参） | `diagnose` 仍以单参调用，patch 生效 | —— |

---

## 8. 不变式（Invariants）

1. **对象**：`diagnose` 的 sign 门统计（`premium_sign_*` / `decay_sign_*` / anchor）基于 `lambda_hat`，不基于 raw β_t。
2. **拟合**：`mode='raw'` 的衰减拟合序列恒为 `sign_anchor × raw β_t`；`decay_n_used` 只由 raw β_t 计算。
3. **阈值**：`SIGN_NONPOSITIVE_MAX == 0.25`、`SIGN_FLIP_MAX == 0.30` 逐值不变；判定式结构不变（OR）。
4. **单参接口**：`_detect_decay` 的位置参数个数与默认值不变；9 处单参替换点（8 处 `monkeypatch.setattr` + T12 实例属性赋值）全部继续生效。
5. **legacy 保真**：`mode='legacy_abs'` 的 12 键输出与 P-032 实现逐值相等（快照 `has_decay` 逐项相等、`half_life` 相对差 ≤ 1e-9）。
6. **键 / 词表**：`diagnose` 返回 41 键；词表 `ES/TD/ES+TD/stable/suspect/insignificant` 不变；无新增 / 删除键。
7. **单源一致**：正常路径（未 monkeypatch estimator）下 `premium_sign_flip_rate == decay_sign_flip_rate`、`premium_nonpositive_share == decay_nonpositive_share`、`premium_sign_unstable == decay_sign_unstable`。
8. **早退安全**：`n_valid < 30` / 全 NaN 不调用 `_smooth_betas`；`_smooth_betas` 全 NaN 时回退 raw，不静默放行。
9. **无新依赖**：`modules/factor_health/__init__.py` 现有 imports 仅 numpy / pandas / scipy / typing（L23-L27；HAC 为仓内手写 `_newey_west_se` / `_hac_long_run_variance`，无 statsmodels——复核 P3-⑦ 勘误）；本批零新增；Python 3.9 语法。
10. **职责不扩散**：不改 FM t、断点、`premium_mean/std`、`_premium_sign_stats`、`_classify` 的判定树。

---

## 9. 幻觉抑制审查（Step 4 Review）

### 9.1 设计基于已验证的调研结论

- [x] 所有设计决策可追溯到 RESEARCH.md 的 F / E 编号（见 §2.1）。
- [x] 无未经验证的假设：λ̂ 平滑器与带宽为既有实现；阈值继承为 E4 决定；T2 标定登记 U-1。
- [x] 无论证驱动的归因扭曲：C2/C3/C4 的否决由 E1 读数独立支撑，不依赖标签偏好。

### 9.2 替代方案审查

- [x] 至少列 2 个替代方案（共 7 个）。
- [x] 每个替代方案有明确的采纳 / 否决理由与代价（§5）。

### 9.3 职责边界审查

- [x] 职责边界清晰（§2.3）；只改 `_detect_decay` 内部 gate 与 `diagnose` 接线 / docstring。
- [x] 不越界吞并 FM t、断点、形式化检验或区制转换。

### 9.4 Step 3 自查

- **结论**：PASS_WITH_NOTES（0×P1 / 0×P2；2×P3 已处置）。
- **P3-1**：阈值迁移争议（raw 阈值用于 λ̂）→ 已在 D2 / §7 / U-1 显式披露 T1 继承，T2 标定作为复核备选。
- **P3-2**：重复平滑开销（diagnose 已算 λ̂，`_detect_decay` 再平滑）→ 已在 D4 记录；T≤300、h≤24 可忽略，Step 9 性能披露。
- **待 Step 4**：异构复核逐条核对 D1-D9 / INV-1~10 / 测试矩阵与 RESEARCH 证据；确认后升 v1.1 verified。

### 9.5 Step 4 异构复核记录（2026-12-01，换模型 pass：GLM 独立基座对 DeepSeek 撰写的 v1.0）

- **结论**：**PASS_WITH_FIXES**（0×P1 / 0×P2 / 7×P3，全部就地修复 → 升 v1.1 verified）。
- **核对范围**：DESIGN 全文 vs 代码锚点（`modules/factor_health/__init__.py` L43-71 / L204-220 / L823-959 / L1196-1268 / L1271-1345）、P-032 测试（T03-T13 + T12 L276 + T13 L287-L321）、layer3 测试 8 处 patch（L756-L978）、版本六锚点（`__init__.py:58` / `config_v2.py:371` / `reporting.py:40` / `pyproject.toml:7` / `test_fix3_version_unification.py:34` / `verify_fix3_manual.py:21` 全部 grep `3.11.5` 命中）、RESEARCH §4.5 J1-J6 与 §3.6 T1/T2。
- **确认成立的关键声明**：
  1. §4.3 接线与现行 `diagnose` L894-L909 结构一一对应（仅 `sign_stats` 数据源从 `beta_raw` 改 `lambda_hat` + 回退）；`_classify_premium_health` 的 `sign_stats=None` raw 回退在 L1243-L1244，D5「签名与回退不变」成立。
  2. §4.2 伪代码与现行 `_detect_decay` L1280-L1311 逐行对应：`mode` 校验 / 12 键默认 / `n_valid<30` 早退 / gate 早退 / `series = anchor×arr[valid]` / legacy `abs` 全部保持；legacy_abs 路径（stats 来自 arr、不 gate、不平滑）零行为变更（P3-③ 修复后 T12 兼容性成立：patch 缺键 → `get` 默认 None/0/'raw'）。
  3. INV-7 单源一致：`estimate()` 的 λ̂ 与 `_detect_decay` 内部 `_smooth_betas(beta_raw)` 同输入同带宽（L840 `PremiumEstimator(bandwidth=bandwidth)` 单一来源），逐值一致；两处 `n_valid==0` 回退语义对齐。
  4. `_smooth_betas` 含 NaN 安全（窗口内 `valid.sum()>=3` 门 + 加权平均，L204-L220）；非零常数 / 零序列 / 符号切换探针读数与 §7 表一致。
  5. J 映射修复后（P3-⑥）§5.1 与 RESEARCH §4.5 冻结判据完全对齐；J2 行注「T1 路线视为已冻结」支持 D2 阈值继承，本轮复核**不**对阈值迁移提出 P1/P2 → U-1 维持 T1。
- **7×P3 处置清单**（全部就地修复）：
  - **P3-①**（事实错误）：§6.2 `fitted=False / {'enabled': False, 'fitted': False}` 形态在 `factor_health` 不存在（grep 0 命中）→ 勘误为「`diagnose` 无 enabled/fitted 分支，恒返回 41 键」。
  - **P3-②**（计数 + 键分布）：D6「6 个键」实列 7 键；且 `decay_sign_{flip_rate,nonpositive_share,unstable}` 3 键在 `_detect_decay` 12 键 dict、不在 41 键 dict（`diagnose` 仅透出 `decay_sign_anchor`，L947）→ D6 / §4.5 表加分布注。
  - **P3-③**（措辞精度）：「9 处 monkeypatch」→「8 处 `monkeypatch.setattr` + T12 实例属性直接赋值单参 lambda（L276）」→ D4 / §2.1 / INV-4 同步。
  - **P3-④**（测试矩阵精度）：T033-4 `>0` → `>1e-12`（代码 `keep` 阈值）；T033-5 注明 `decay_sign_*` 需经 `_detect_decay(beta_raw)` 对照取值。
  - **P3-⑤**（错误表精度）：§7「y 零方差 → λ̂ 恒 0」仅对零序列成立 → 拆分「恒 0」（gate 触发）与「非零常数」（gate 不触发、走拟合）两行。
  - **P3-⑥**（判据映射缺口）：§5.1 仅提 J1/J4/J6 → 补 J5 报告义务（§10.4 承载）与 J2/J3 T1 冻结豁免（RESEARCH §4.5 J2 行注）。
  - **P3-⑦**（依赖清单勘误）：INV-9「仅 numpy/pandas/scipy/statsmodels」→ 实际 imports 无 statsmodels（L23-L27，HAC 手写）。
- **未升级 / 维持原判项**：D2 阈值继承（T1）维持；D4 内置平滑的重复平滑开销维持 P3-2 披露；`_patch_estimator` 路径下 β_raw 回退 λ̂ 导致的「平滑后再平滑」为既有测试特例、符号单调不变，Step 9 全量跑 layer3 + p032 覆盖。
- **Step 8 一致性复核注记（2026-12-01，GLM）**：§2.1 L48「D10」编号悬空勘误（DESIGN 仅 D1-D9）→「本批不实现（不新增设计决策），登记 U-4」；其余 RESEARCH 引用（§3.0 发现总表 / §3.2.1-3.2.3 / §3.3 / §3.4 / §3.5 / §3.6 / §3.7 / §4.6 / §5.4 V-3 / V-4）经章节清单逐一核对全部存在。版本号保持 v1.1（修复为引用勘误级，沿 P-035 Step 8 先例）。

---

## 10. 对实施的输入

### 10.1 关键工程约束

1. **改动面**：`modules/factor_health/__init__.py`（`_detect_decay` 内部 + `diagnose` 接线 + docstring）；`tests/test_p032_premium_health.py`（新增 T033 用例，不改既有断言）；新增 `tests/test_p033_sign_gate.py`。
2. **签名**：`_detect_decay(y, mode='raw')` 不变；`diagnose(...)` 不变；`_classify_premium_health(...)` 不变；`_premium_sign_stats(...)` 不变。
3. **阈值常量**：不改 `SIGN_NONPOSITIVE_MAX` / `SIGN_FLIP_MAX`；不加新常量（T1 路线）。
4. **平滑**：只在 `mode='raw'` 内调用 `self.estimator._smooth_betas(arr)`；`legacy_abs` 不调用。
5. **早退**：`n_valid < 30` 在平滑前返回；`_smooth_betas` 全 NaN 时回退 raw。
6. **键 / 词表**：41 键、6 词表不变；不新增键。
7. **零新依赖**；Python 3.9 语法。
8. **版本**：3.11.5 → 3.11.6；六锚点（包根 `__init__.py:58`、`config_v2.py:371`、`reporting.py:40`、`pyproject.toml:7`、`tests/test_fix3_version_unification.py:34`、`tests/test_backtest/verify_fix3_manual.py:21`）。
9. **留痕**：Step 9 产出 before/after 真实 6 因子标签 diff（`out/p033_label_diff.md`），逐项归因；CHANGELOG 写明基准变化与前视披露。
10. **台账**：P-033 行补 DESIGN 链接与进度；Step 10 回填 E-TODO。

### 10.2 风险与缓解

| 风险 | 缓解措施 |
|------|---------|
| 阈值迁移争议 | D2 显式披露「统计量替换、阈值继承」；U-1 备选 T2 模拟标定（不改 P-032 常量） |
| 中心平滑前视 | D8 docstring / CHANGELOG 披露；U-2 触发时改单边 rolling |
| 带宽敏感 | D8 固定证据链 bw=12；不按标签换带宽；披露门状态随 bw 变化 |
| 重复平滑开销 | D4 记录；Step 9 性能读数（预期 <1 ms） |
| 单参 monkeypatch 破坏 | D4 保持单参；Step 9 跑 `test_layer3_factor_health` + `test_p032_premium_health` 全量 |
| 键语义误读 | D6 / §4.5 表 + docstring「gate basis = λ̂, fit basis = raw」 |
| legacy 保真破坏 | D7 不平滑 / 不走门；Step 9 机械断言 has_decay 逐项相等、half_life 相对差 ≤ 1e-9 |
| 真实标签变化被误读为 bug | Step 9 diff 逐项归因；CHANGELOG 行为影响段 |

### 10.3 测试矩阵（Step 9 固化）

| ID | 覆盖点 | 断言 |
|----|--------|------|
| T033-1 | 门基准为 λ̂ | 构造 raw 符号高翻转、平滑路径稳定的序列：`_premium_sign_stats(y)['sign_unstable']=True` 且 `_detect_decay(y)['decay_sign_unstable']=False` |
| T033-2 | 阈值继承 | `SIGN_NONPOSITIVE_MAX == 0.25`、`SIGN_FLIP_MAX == 0.30`；判定仍为 OR |
| T033-3 | P-032 直接调用兼容 | T04/T05 仍 `has_decay=True`、`half_life≈22.76`；T06/T07/T13-zero 仍 gate 触发 |
| T033-4 | 拟合基准为 raw | 构造 raw 正/负混合序列：`decay_n_used` 等于 `sign_anchor×y > 1e-12`（代码 `keep` 阈值）的 raw 计数，不等于 λ̂ 正计数 |
| T033-5 | 单源一致 | 正常合成面板：`diagnose` 返回的 `premium_sign_flip_rate` == `diag._detect_decay(beta_raw)` 返回的 `decay_sign_flip_rate`（该 3 键不经 `diagnose` 透出，见 §4.5 注）；nonpos / unstable 同理 |
| T033-6 | 键 / 词表不变 | `len(res)==41`；6 词表内；12 个 `_detect_decay` 键不变 |
| T033-7 | legacy_abs 零变更 | monkeypatch `_smooth_betas` 抛错：`mode='legacy_abs'` 不调用、正常返回；`mode='raw'` 触发（证明只在 raw 平滑） |
| T033-8 | 平滑全 NaN 回退 | monkeypatch `_smooth_betas` 返回全 NaN：gate 统计等于 raw 统计 |
| T033-9 | 短样本 / 全 NaN 早退 | monkeypatch `_smooth_betas` 抛错：n=20 / 全 NaN 不调用、12 键默认值 |
| T033-10 | 合成符号切换 | `+0.03 → −0.03` 阶跃：`decay_sign_unstable=True`、`has_decay=False`、`classify != 'stable'` |
| T033-11 | 合成稳定含噪 | 均值 0.02 / 噪声 0.03：raw gate unstable、λ̂ gate stable（对象差异的正面用例） |
| T033-12 | 零方差 | `np.zeros(60)`：`decay_sign_unstable=True`、`half_life=None` |
| T033-13 | 版本锚点 | 六锚点 + 版本测试 9 passed（Step 9 机械） |
| T033-14 | 语法 / 依赖 | AST 通过、无 PEP 604 / `match`；`pyproject.toml` 仅版本行（Step 9 机械） |

> T033-1~T033-12 为单元测试；T033-13/T033-14 为 Step 9 机械校验。P-032 既有 T03-T13 测试**不改断言**；若实际需要迁移，必须在 CHECKLIST 登记并说明。

### 10.4 真实面板快照方案

- **脚本**：新增 `scripts/p033_label_snapshot.py`（复用 `verify_layer3_hac_real` 的 `DATA_ROOT / load_market / build_eligible / month_end / cross_section_prep` 与 6 因子构造，与 P-032 同口径）。
- **before**：在 3.11.5 代码上运行 `--mode before --output out/p033_label_before.json`（当前代码，raw 门）。
- **after**：在 3.11.6 代码上运行 `--mode after --output out/p033_label_after.json`。
- **记录字段**：`premium_health`、`diagnosis`、`premium_sign_{flip_rate,nonpositive_share,unstable}`、`decay_sign_{anchor,flip_rate,nonpositive_share,unstable}`、`has_decay`、`half_life`、`decay_p_value`、`decay_n_used`、`fm_t_stat`、`premium_mean/std`、`n_valid`；另记 raw 统计（`_premium_sign_stats(_beta_raw)`）与 λ̂ 统计（`_premium_sign_stats(lambda_hat)`）两套，便于归因。
- **compare**：`--compare before after` 产出 `out/p033_label_diff.md`：标签转移表、sign 统计前后、raw vs λ̂ 门触发对照、逐因子归因（门基准变化 / FM t / 断点 / TD）。
- **legacy 保真**：对每个因子额外跑 `_detect_decay(lambda_hat, mode='legacy_abs')`，机械断言与 P-032 before 快照 `has_decay` 逐项相等、`half_life` 相对差 ≤ 1e-9。

---

## 11. 未决项登记（四元块）与决策矩阵

### 11.1 未决项登记

> 形态权威定义见 `SPEC_PROCESS.md`「迭代收敛与未决项登记」节；本模板只引不复制。

- **U-1 阈值来源：继承 vs 模拟标定**
  - **判据**：Step 4 复核接受 T1 继承（D2）及披露；或 T2 的 size≤5% / power≥80% 读数达标。
  - **触发条件**：Step 4 复核对阈值迁移提出 P1/P2；或后续真实面板出现误判。
  - **当前倾向**：T1 继承（本设计）；T2 作为备选，不改 P-032 常量。
  - **证据等级**：E4（预注册）+ E1（RESEARCH F-4/F-5）。

- **U-2 平滑器：中心 λ̂ vs 单边 rolling**
  - **判据**：`premium_health` 是否进入决策链；若否，中心 λ̂ 可接受。
  - **触发条件**：下游把 `premium_health` 用于选因子 / 仓位 / 门禁。
  - **当前倾向**：中心 λ̂（与 `premium_mean/std` 同源）+ 披露；触发时转单边。
  - **证据等级**：E4 + T3（Durbin-Koopman smoothed / filtered 概念）。

- **U-3 键语义：λ̂ 口径 vs raw + 新键**（**本设计关闭**）
  - **判据**：键名 / 数量 / 词表不变，且披露与判定一致。
  - **触发条件**：无（已关闭）；若下游明确需要 raw 描述读数，按新需求重开。
  - **当前倾向**：3 + 4 个既有键改报 λ̂ 口径；不新增键。
  - **证据等级**：E3 + E4。

- **U-4 形式化升级：Nyblom / Hansen / 区制转换**
  - **判据**：C1 在合成符号切换用例上误判，或下游要求尺寸可控的符号检验。
  - **触发条件**：Step 9 T033-10/T033-11 失败，或新增决策消费。
  - **当前倾向**：本批不实现，登记后续独立批次。
  - **证据等级**：T1（Nyblom / Hansen）+ T3（Hamilton）。

- **U-5 带宽：证据链 12 vs 类默认 24**
  - **判据**：证据链 bw=12；类默认不改；docstring 披露门状态随 bw 变化。
  - **触发条件**：换默认带宽，或真实面板出现标签翻转。
  - **当前倾向**：冻结证据链 12、类默认 24；不按标签选带宽。
  - **证据等级**：E1（RESEARCH F-5 / V-4）+ E4。

> **净进展**：本轮关闭 U-3（键语义裁决），保留 U-1 / U-2 / U-4 / U-5（均带可机械识别触发条件）；U-0 已在 RESEARCH 关闭。

### 11.2 决策矩阵

**不启用**：本 feature 为 Type-2（可逆）——代码层回退 `_detect_decay` 单点即可恢复 raw 门；无 schema / 数据迁移 / 不可逆契约。按 `SPEC_PROCESS.md`，可逆项先做再改，不启动决策矩阵。

---

**Review 签字**: _________ 日期: _________
