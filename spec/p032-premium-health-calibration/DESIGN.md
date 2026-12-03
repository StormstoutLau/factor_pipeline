# P-032 设计 — Premium health 口径校准（DESIGN）

---
id: p032-premium-health-calibration-DESIGN
type: design
version: 1.1
status: verified
date: 2026-12-01
depends: [p032-premium-health-calibration-RESEARCH]
upstream: docs/private/REVIEW_V3.3.0_STRICT.md §3.1 / §3.2
---

> **Feature**: Layer 3 `FactorHealthDiagnoser` 的衰减检测（TD）与溢价显著性分档（stable / suspect / insignificant）口径校准
> **创建日期**: 2026-12-01
> **状态**: verified（Step 4 自查 PASS_WITH_FIXES，2×P3 已处置，见 §9.4）
> **Spec 步骤**: Step 3-4
> **基于调研**: [RESEARCH.md](./RESEARCH.md)（v1.1 verified；D1-D6 + F-1~F-8 + E-1~E-9）
> **批次档位**: **T1**（`modules/` + `tests/`）
> **包版本**: 3.11.3 → **3.11.4**（patch：诊断标签口径修正，默认管线数值不变）

---

## 1. 目标与边界

把 P-032 的六个决策锚点（RESEARCH §5）写死为可实施、可审计的设计：

1. 衰减检测输入从**核平滑 λ̂** 改为 **raw β_t**（D1）；
2. 用**锚定符号 + 符号稳定性门**替代 `np.abs` 折叠（D2）；
3. HAC 滞后统一到 **NW 1994 自动规则**（D3）；
4. FM t 改为 **raw β_t 均值 / HAC 均值 SE**，不再用 `T_eff=非 NaN 个数`（D4）；
5. 阈值 **2.0 / 1.0 不变**，仅文档化（D5）；
6. 词表不变，新增披露键；符号不稳定 → 降为 `suspect`（D6）。

**职责外（不回答）**：λ̂ 估计与 Epanechnikov 带宽选择；断点 / ES / gap risk 逻辑；`combined label` 语义；E3/E5 内生性；默认回测管线（`run`）数值与 SHA。
**能力边界（回答不了）**：半衰期与真实结构变化/regime 的因果区分；A 股样本外可迁移性；「未检出衰减」不等于「无衰减」。

---

## 2. 设计依据

| 调研发现 | 设计决策 | 引用 |
|---|---|---|
| F-1 衰减用平滑 λ̂、断点用 raw β_t，同链两套口径 | D1 衰减改 raw β_t | RESEARCH §3.1 |
| F-2 `abs` 折叠把「零均值 + 噪声方差下降」判成 TD | D2 锚定符号 + 稳定性门 | RESEARCH §3.3/§3.6 |
| F-3 `min(4,n//4)` 与 `estimate_with_errors` 的 NW1994 规则不一致 | D3 统一 `_nw1994_lag` | RESEARCH §3.2 |
| F-4 h=24 诱导 MA(48)，平滑序列 lag≤4 不足 | D1/D3（raw + 自动 lag） | RESEARCH §3.2 |
| F-5 `T_eff=非NaN个数` 忽略核 ESS≈40 | D4 raw + HAC 均值 SE | RESEARCH §3.3/§3.6(c) |
| F-6 局部常数核端点 O(h) 边界偏倚 | D1（不在平滑值上判趋势） | RESEARCH §3.2/§4.1 |
| F-7 词表被测试/下游固定，消费面窄 | D6 词表不变 + 披露键 | RESEARCH §3.4 |
| Pénasse 2022：衰减 = 异常预期收益向 0 收缩；符号翻转时无定义 | D2 符号锚 + 不稳定门 | RESEARCH §4.1 (E-1) |
| HLZ 2016：t=2 是单检验 5%，t=3 是发现门槛 | D5 保留 2/1，文档化 | RESEARCH §4.4 (E-8) |

---

## 3. 设计决策

### D1｜衰减输入：raw β_t 主口径

- `diagnose` 调用 `_detect_decay(beta_raw)`；`lambda_hat` 仅用于展示与 `premium_mean`/`premium_std`。
- `decay_basis='raw'`；保留内部 `mode='legacy_abs'` 复现旧口径（输入平滑 λ̂、`abs`、旧 lag），仅用于 Step 9 归因，不参与生产标签。
- `_detect_decay` 保持**单位置参数**签名，确保现有 8 处 `monkeypatch.setattr(diag, '_detect_decay', lambda y: ...)` 不破。

### D2｜符号：锚定符号 + 稳定性门

- 统计量（模块级 `_premium_sign_stats`）：
  - `sign_anchor = +1 if median(β_valid) >= 0 else -1`；
  - `nonpositive_share = mean(sign_anchor · β_valid <= 0)`；
  - `sign_flip_rate`：仅统计**两端均非零**的相邻对 `pairs = (s_{t−1}≠0)&(s_t≠0)`，`flip = #{s_{t−1}≠s_t | pairs} / #{pairs}`；`pairs=0` 时记 0（零值已由 `nonpositive_share` 捕获，避免零点双计）；
  - `sign_unstable = nonpositive_share > 0.25 or sign_flip_rate > 0.30`。
- 衰减拟合序列 `y_t = sign_anchor · β_t`；仅 `y_t > 1e-12` 进入 log 拟合。
- `sign_unstable=True` → 直接返回 `has_decay=False`、`half_life=None`、`decay_rate/t/p=None`，并披露。
- 阈值 0.25 / 0.30 为 **E4 预注册**，本批不得在看到真实标签后调整。

### D3｜HAC：NW 1994 自动滞后单一来源

- 新增模块级 `_nw1994_lag(n) = max(1, floor(4·(n/100)^(2/9)))`。
- `estimate_with_errors` 的 L103 改调用该 helper（公式等价，行为不变）。
- `_detect_decay` raw 模式 `q=_nw1994_lag(n_used)`；legacy 模式 `q=min(4, n_used//4)`（保真复现旧口径）。
- `decay_hac_lag` 输出实际 q。

### D4｜FM t：raw β_t + HAC 均值 SE

- 新增 `_premium_fm_t(β)`：
  - `b = β[isfinite]`，`n=len(b)`；`q=_nw1994_lag(n)`；
  - `Ω = PremiumEstimator._hac_long_run_variance(b, q)`；
  - `se = sqrt(Ω/n)`（`Ω` 非有限或 ≤0 时回退 `std(b, ddof=1)/sqrt(n)`）；
  - `fm_t = mean(b)/se`（`se≈0` 时按均值符号给 ±inf / 0）；输出 `fm_t_stat` / `fm_t_n_valid` / `fm_t_hac_lag` / `fm_t_basis='raw'`。
- `_classify_premium_health` 用 `abs(fm_t)` 分档；`T_eff` 不再参与分母。
- 平滑 λ̂ 的旧 t 只作为 `legacy` 敏感性，不参与标签。

### D5｜阈值：2.0 / 1.0 不变

- 模块常量 `FM_T_STABLE=2.0`、`FM_T_INSIGNIFICANT=1.0`；docstring 注明 2.0≈1.96（双侧 5% 单检验）、1.0 为描述性缓冲；不采用 HLZ 3.0。
- 本批不改阈值；若 Step 9 真实 diff 显示 1.0 边界造成大量不稳定翻转，登记 U-2 再裁决。

### D6｜标签：词表不变，符号不稳定降档

- 词表保持 `stable / suspect / insignificant / TD / ES / ES+TD`。
- 分档逻辑（ES/TD/gap 分支优先级不变）：
  1. `n_valid < 10` → `suspect`；
  2. `std < 1e-12` → `stable if |mean|>0 else suspect`；
  3. `|fm_t| > 2.0` → `stable`；`1.0 < |fm_t| ≤ 2.0` → `suspect`；`≤1.0` → `insignificant`；
  4. 若 `sign_unstable` 且结果为 `stable` → 改 `suspect`。
- `_detect_decay` 在 `sign_unstable` 时已强制 `has_decay=False`，因此 TD 不会被误触发；ES 分支不受影响。

---

## 4. 接口与数据结构

### 4.1 模块级常量与 helper

```python
# modules/factor_health/__init__.py
FM_T_STABLE = 2.0
FM_T_INSIGNIFICANT = 1.0
SIGN_NONPOSITIVE_MAX = 0.25
SIGN_FLIP_MAX = 0.30

def _nw1994_lag(n: int) -> int: ...
def _premium_sign_stats(beta: np.ndarray) -> Dict[str, object]: ...
```

`_premium_sign_stats` 返回（schema 说明；Step 8 D-2：类型移入注释，代码栅栏内不写联合类型注解）：

```python
{
    'sign_anchor': int,            # +1 / -1
    'sign_flip_rate': None,        # float（n>=1 时）或 None（n==0）
    'nonpositive_share': None,     # float（n>=1 时）或 None（n==0）
    'sign_unstable': bool,
    'n_valid': int,
}
```

### 4.2 `FactorHealthDiagnoser` 私有接口

```python
def _detect_decay(self, y: np.ndarray, mode: str = 'raw') -> Dict:
    """mode='raw' 锚定符号 + NW1994；mode='legacy_abs' 复现旧 abs+lag4。"""

def _premium_fm_t(self, beta: np.ndarray) -> Dict:
    """返回 fm_t_stat / fm_t_n_valid / fm_t_hac_lag / fm_t_basis。"""

def _classify_premium_health(
    self,
    premium_series: np.ndarray,          # raw β_t
    bp_result: Dict,
    td_result: Dict,
    sign_stats: Optional[Dict] = None,   # 缺省时内部计算
    fm_t: Optional[Dict] = None,         # 缺省时内部计算
) -> str:
```

> 签名兼容：`_detect_decay` 仍可只传 1 个位置参数；`_classify_premium_health` 前 3 个位置参数不变，新增参数均为可选。

### 4.3 `diagnose` 输出追加键（11 个，30 → 41）

| 键 | 类型 | 来源 |
|---|---|---|
| `decay_basis` | str | `td_result['decay_basis']`，默认 `'raw'` |
| `decay_sign_anchor` | int / None | `td_result` |
| `decay_hac_lag` | int / None | `td_result` |
| `decay_n_used` | int | `td_result` |
| `fm_t_stat` | float / None | `_premium_fm_t` |
| `fm_t_basis` | str | 固定 `'raw'` |
| `fm_t_n_valid` | int | `_premium_fm_t` |
| `fm_t_hac_lag` | int / None | `_premium_fm_t` |
| `premium_sign_flip_rate` | float / None | `diagnose` 内 `_premium_sign_stats(beta_raw)`（不依赖 td_result，保证 monkeypatch 下一致） |
| `premium_nonpositive_share` | float / None | 同上 |
| `premium_sign_unstable` | bool | 同上 |

**保持不变的既有键**：`premium_health`、`diagnosis`、`premium_mean`、`premium_std`、`half_life`、`lambda_hat`、断点/gap 全部键。
`_detect_decay` 内部结果在既有 5 键外追加 `decay_basis` / `decay_sign_anchor` / `decay_sign_flip_rate` / `decay_nonpositive_share` / `decay_sign_unstable` / `decay_hac_lag` / `decay_n_used`。

---

## 5. 算法细节

### 5.1 `_detect_decay(y, mode='raw')`

```
result = 空结果（has_decay=False, half_life/decay_rate/t/p=None, 新键默认）
arr = asarray(y, float); valid = isfinite(arr); n_valid = sum(valid)
if n_valid < 30: return result
stats = _premium_sign_stats(arr)
result.update(sign_anchor, sign_flip_rate, nonpositive_share, ...)
if mode == 'raw' and stats.sign_unstable:
    result['decay_sign_unstable'] = True
    return result
series = anchor*arr[valid] if mode=='raw' else abs(arr[valid])
keep = series > 1e-12; n_used = sum(keep)
if n_used < 10: return result
t = arange(n_valid)[keep]; log_y = log(series[keep])
β = OLS(log_y ~ t)
if β < 0:
    q = _nw1994_lag(n_used) if mode=='raw' else min(4, n_used//4)
    se = _newey_west_se(t, residuals, max_lag=q)
    p = t.sf(|β/se|, df=max(n_used-2,1))
    half_life = ln2/(-β)
    has_decay = p<0.05 and half_life < self.half_life_threshold
    fill decay_rate/t/p/half_life/hac_lag/n_used
return result
```

### 5.2 `_premium_fm_t(beta)`

见 D4；`Ω` 复用 `PremiumEstimator._hac_long_run_variance`（静态方法，L222-L242）。

### 5.3 `_classify_premium_health`

按 D6 顺序；`sign_stats`/`fm_t` 为 None 时内部计算。`fm_t` 非有限时的回退：
- `std>0` → 用 iid `mean/(std/√n)`；
- ~~仍不可用 → `stable if mean>0 else suspect`~~（Step 8 D-1 同步：Step 6 V-1 修复后 `std_val ≥ 1e-12, n ≥ 10` → `se > 0` 恒成立，iid 回退恒可得有限 t，**第三分支不可达**，已从实施方案移除）。

---

## 6. 不变式（INV）

- **INV-1**：`premium_health` 词表不变；`diagnosis` 映射 `_combine_label` 不改。
- **INV-2**：`diagnose` 既有键名/类型不变；`premium_mean`/`premium_std` 仍由平滑 λ̂ 计算；只追加 §4.3 的 11 键。
- **INV-3**：`lambda_hat` 估计、`_smooth_betas`、断点/ES/gap 逻辑零改动。
- **INV-4**：`_detect_decay` 可单参数调用；`_classify_premium_health` 前 3 个位置参数不变（monkeypatch 兼容）。
- **INV-5**：raw 模式下 `decay_basis='raw'` 且 `decay_hac_lag == _nw1994_lag(decay_n_used)`；legacy 模式为 `min(4, n_used//4)`。
- **INV-6**：`sign_unstable=True` → `has_decay=False`、`half_life=None`、分类结果 ≠ `stable`。
- **INV-7**：全 NaN / n_valid<30 / n_used<10 / 零方差 → 返回完整键集，不抛异常。
- **INV-8**：零新增运行时依赖；默认 `run` 管线数值与 SHA 不变（`factor_health` 非默认主链）。

---

## 7. 测试矩阵

| ID | 用例 | 断言 |
|---|---|---|
| P032-T01 | `_premium_sign_stats`：正/负中位、翻转、零值 | anchor ±1；flip/nonpositive 精确；阈值边界 0.25/0.30 |
| P032-T02 | `_nw1994_lag` | 72→3 / 120→4 / 250→4 / 500→5 / 1→1 |
| P032-T03 | 常数正溢价 + 噪声 | `has_decay=False`；`decay_basis='raw'`；anchor=+1 |
| P032-T04 | `0.05·0.97^t` 正衰减 | `has_decay=True`；`half_life≈22.76`（容差 ±3） |
| P032-T05 | `−0.05·0.97^t` 负溢价向 0 | `has_decay=True`；anchor=−1 |
| P032-T06 | μ=0，σ_t 由 0.08 降到 0.01 | `sign_unstable=True`；`has_decay=False`；`half_life=None` |
| P032-T07 | 前半 +0.03、后半 −0.03 | `sign_unstable=True`；`has_decay=False`；分类 ≠ stable |
| P032-T08 | legacy：平滑 + abs + lag4 | `decay_basis='legacy_abs'`；旧口径可复现（仅归因） |
| P032-T09 | `_premium_fm_t`：AR(1) β | `fm_t_stat == mean/sqrt(Ω/n)` 手工值；`fm_t_hac_lag=_nw1994_lag(n)` |
| P032-T10 | 符号门：`|t|>2` + flip>30% | 分类 `suspect`（不得 stable）；`|t|≤1` → insignificant |
| P032-T11 | `diagnose` 输出契约 | `len(res)==41`；11 个新键存在；既有键不变；词表不变 |
| P032-T12 | monkeypatch 兼容 | `diag._detect_decay = lambda y: {...}` 仍可 `diagnose` |
| P032-T13 | 短样本 / 全 NaN / 零方差 | 完整键集、不抛异常、`has_decay=False` |

**既有测试更新**：
- `tests/unit/test_layer3_factor_health.py::test_f8_default_diagnose_contract` 的 `len(res)==30` → **41**，并补 11 键断言。
- 8 处 `_detect_decay` monkeypatch 保持单参数 lambda（INV-4）。
- 若真实数据标签变化导致既有断言失败（如 `test_healthy_factor_label`），按新口径更新并登记理由。

---

## 8. 兼容性与行为影响

| 面 | 影响 |
|---|---|
| `premium_health` 词表 | 不变 |
| `diagnose` 既有键 | 不变（名称/类型/含义）；`premium_mean`/`std` 仍平滑口径 |
| 标签行为 | 预期变化：raw t 与平滑 t 量级差 1.3~2.5×；符号不稳定因子从 stable 降为 suspect；零均值噪声因子从 TD 变为无衰减 |
| 默认管线 | 无影响（`factor_health` 非 `run` 主链；无 SHA 契约） |
| 测试 | F8 键数更新；新增 13 例；monkeypatch 兼容 |
| 版本 | 3.11.3 → 3.11.4（6 锚点 + CHANGELOG） |

---

## 9. Step 4 Review（设计文档幻觉抑制）

### 9.1 设计基于已验证的调研结论

- [x] D1-D6 逐条可追溯到 RESEARCH v1.1 §3/§5（F-1~F-8、E-1~E-9）
- [x] 无未经验证的方法学假设：仅 0.25/0.30 与 2.0/1.0 为 E4 预注册阈值，已显式标注
- [x] 无论证驱动归因扭曲：Pénasse 仅用于「衰减对象=异常预期收益水平」；未把其非平稳结论扩大为「半衰期无意义」

### 9.2 替代方案审查

- [x] 至少 2 个被拒方案（§12：保持现状 / 仅 ESS / HLZ 3.0 / 新词 / 平滑+2h lag）
- [x] 每个方案有明确否决理由

### 9.3 职责边界审查

- [x] 职责外：λ̂ 估计、断点/ES/gap、combined label、E3/E5、默认管线
- [x] 能力边界：半衰期可识别性、真实结构变化区分、样本外迁移（U-6 登记）

### 9.4 复审记录（自查 · 单视角，2026-12-01）

**复审方式**：① README/RESEARCH → DESIGN 逐条映射；② 运行时探针确认 `diagnose` 当前键数 = **30**（临时脚本，未改代码）；③ 核对 `_hac_long_run_variance`（L222-L242）与 `estimate_with_errors` L131-L138 的 `Ω/n` 口径；④ 核对 8 处 `_detect_decay` monkeypatch 单参数 lambda；⑤ 逐条检查 D1-D6 的边界与回退。

| # | 级别 | 发现 | 处置 |
|---|---|---|---|
| V-1 | P3 | `sign_flip_rate` 若直接对 `np.sign` 相邻比较，精确零值会被前后两次计为翻转，且分母含零值对 | 已修复（D2）：仅统计两端非零的相邻对，零值由 `nonpositive_share` 捕获 |
| V-2 | P3 | §4.3 原把 `premium_sign_*` 输出源写成 `td_result`；monkeypatch `_detect_decay` 时该三键缺失/不一致 | 已修复：`diagnose` 内独立计算 `sign_stats` 并传给 `_classify`，输出不依赖 td_result |
| V-3 | P3 | 键数契约「30→41」需实测确认 | 已确认：运行时探针 `len(res)==30`；11 个新键 → 41 |

**复核通过项**：

| 项 | 结果 |
|---|---|
| 设计→调研映射 | 6/6 决策有 F/E 锚点（D1←F-1/F-4/F-6；D2←F-2/E-1；D3←F-3；D4←F-5/E-3/E-4；D5←E-8；D6←F-7） |
| 接口可实现性 | `_hac_long_run_variance` 为静态方法已存在；`_beta_raw` 已保存；`_detect_decay` 单参数兼容；`_classify` 新增参数均可选 |
| 键数契约 | 30 → 41，逐键列于 §4.3；F8 同步更新 |
| monkeypatch | 8 处单参数 lambda 兼容；新增 T12 显式覆盖 |
| 阈值纪律 | 0.25/0.30 与 2.0/1.0 均为 E4 预注册；不因真实标签回调 |
| 职责边界 | 职责外/能力边界分列 §1；未吞并 λ̂ 估计、断点、E3/E5 |

**结论：PASS_WITH_FIXES（已闭环）**——0×P1 / 0×P2 / 3×P3（V-1~V-3），已最小修复；D1-D6 实质内容不变。异构复审未在本 pass 执行，建议 Step 6 前补做（与 P-031 同惯例）。

---

## 10. 对实施的输入

### 10.1 实施顺序

1. 改动前运行 `scripts/p032_label_snapshot.py --output out/p032_label_snapshot_before.json`（6 因子基线）；
2. 加模块常量/helper（`_nw1994_lag` / `_premium_sign_stats`）；
3. `estimate_with_errors` 改用 helper（等价重构）；
4. 重写 `_detect_decay`（raw + legacy）；
5. 新增 `_premium_fm_t`；改造 `_classify_premium_health`；
6. 更新 `diagnose`：计算一次 `sign_stats=_premium_sign_stats(beta_raw)` 与 `fm_t=_premium_fm_t(beta_raw)`，传给 `_classify` 并写入 11 个输出键；
7. 新增 `tests/test_p032_premium_health.py`（T01-T13）；更新 F8 键数；
8. 运行 after snapshot + diff，逐项归因；
9. 全量回归 + 版本 3.11.4 + CHANGELOG。

### 10.2 关键工程约束

- Python 3.9 语法；零新增依赖；模块无 `__all__`（实测），新增模块级常量（`FM_T_*` / `SIGN_*` / helper）不改变既有导入契约。
- 不改 `PremiumEstimator.estimate` 返回值；`_beta_raw` 已存在（L62/L92）。
- `diagnose` 新键全部用 `.get` 兜底，兼容 monkeypatch 的 2 键 td_result。
- 真实 diff 脚本只读 `E:\Ashare_data`，输出到 `out/`；不进默认管线。

### 10.3 风险与缓解

| 风险 | 缓解 |
|---|---|
| 标签大面积变化 | 预注册归因表；披露 fm_t/sign 统计；分因子解释 |
| 符号锚不稳（median≈0） | `nonpositive_share` 门先行；锚为 0 时 sign_unstable |
| 半衰期不可识别 | U-6 登记；Step 9 记录 `half_life` vs `n_used` |
| F8 键数破测 | 同步更新 30→41 + 键清单 |
| monkeypatch 破测 | INV-4 单参数兼容；新增 T12 |
| 环境型失败混淆 | 以 P-031 收口后的 2286/36/0 为基线；P-032 只认新增失败 |

---

## 11. 未决项（四元块）

- **U-1 符号锚与不稳定阈值**（承接 RESEARCH U-1）
  - **判据**：T06/T07 与真实 diff 支持 0.25/0.30；若真实触发过多，先记录分布再裁决。
  - **触发条件**：Step 9 真实 diff 后。
  - **当前倾向**：保持 0.25/0.30，不因标签结果回调。
  - **证据等级**：E3 + T1（Pénasse）+ E4。

- **U-2 阈值 2.0/1.0**
  - **判据**：Step 9 记录 1.0 边界附近因子；若出现大量 1.0~1.96 翻转，再议 1.96/1.645。
  - **触发条件**：真实 diff 后。
  - **当前倾向**：保留 2.0/1.0。
  - **证据等级**：T1（HLZ）+ E4。

- **U-3 `premium_mean`/`premium_std` 展示口径**
  - **判据**：保持平滑口径 + 新 t 口径，无下游键删除。
  - **触发条件**：Step 6 接口复审。
  - **当前倾向**：不新增 raw mean/std 键（fm_t_stat 已足够审计）。
  - **证据等级**：E3。

- **U-4 `half_life=None` 语义**
  - **判据**：符号不稳定/样本不足时统一 None；文档写明「None=不可定义，不等于无衰减」。
  - **触发条件**：Step 5 测试。
  - **当前倾向**：None + `premium_sign_unstable` 披露。
  - **证据等级**：E3 + T1。

- **U-5 真实标签 diff 接受范围**
  - **判据**：每处变化可归因到 D1/D2/D3/D4；无法归因则回退该项。
  - **触发条件**：Step 9。
  - **当前倾向**：不要求零变化，要求可解释。
  - **证据等级**：E4。

- **U-6 半衰期可识别性**
  - **判据**：Step 9 记录 `half_life` 与 `decay_n_used`；若出现 `half_life > decay_n_used/2` 仍判 TD，评估是否加披露键 `half_life_censored`。
  - **触发条件**：真实 diff 出现上述情形。
  - **当前倾向**：本批不加门/键，避免在评审范围外改变 TD 语义。
  - **证据等级**：E3 + E4。

---

## 12. 被拒方案

| 方案 | 否决理由 |
|---|---|
| A 保持现状（平滑 λ̂ + abs + lag4 + T_eff=非 NaN） | RESEARCH F-1~F-6：伪衰减/伪显著/边界偏倚/HAC 不足 |
| B 仅把 T_eff 改为核 ESS | 治标：输入仍平滑、abs 与边界问题仍在；ESS 只改方差量级 |
| C 阈值改 HLZ 3.0 | 目标不同（发现 vs 健康分档）；大规模降档且与 T_eff 修复混杂 |
| D 新增 `sign_unstable` 标签词 | 破坏词表/测试/下游；改用披露键 + suspect 降档 |
| E 平滑 λ̂ 上把 lag 提到 2h | 方向对但仍未解决 abs/边界；只作 legacy 敏感性 |
| F 引入 statsmodels HAC | 违反零新增依赖；自实现已与 Stata 对拍（v3.4.12） |
| G 本批同时做 half-life censoring 标签门 | 超出评审 3.1/3.2；登记 U-6，待真实 diff 触发 |

---

**Review 签字**: 自查（单视角，RULE-4 声明） 日期: 2026-12-01｜结论: **PASS_WITH_FIXES（3×P3 已闭环）**；异构复审建议 Step 6 前补做
