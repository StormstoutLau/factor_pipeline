# P-032 实施方案（IMPLEMENTATION）

---
id: p032-premium-health-calibration-IMPLEMENTATION
type: implementation
version: 1.1
status: verified
date: 2026-12-01
depends: [p032-premium-health-calibration-DESIGN]
upstream: null
---

> **Feature**: Premium health 口径校准（评审 3.1 + 3.2）
> **创建日期**: 2026-12-01
> **Spec 步骤**: Step 5-6（v1.1 verified：Step 6 复核 PASS_WITH_FIXES，3×P3 已修，见 §9）
> **基于设计**: [DESIGN.md](./DESIGN.md)（v1.1 verified；D1-D6 / INV-1~8 / T01-T13）
> **基线**: P-031 收口后全量 **2286 passed / 36 skipped / 0 failed**（2026-12-01）；包版本 **3.11.3**
> **目标版本**: **3.11.4**（patch）
> **执行约束**: 不改 `PremiumEstimator.estimate` 返回值、断点/ES/gap、默认 `run` 管线；零新增运行时依赖

---

## 1. 实施范围

| # | 改动 | 文件 | 决策 |
|---|---|---|---|
| 1 | 新增常量与 `_nw1994_lag` / `_premium_sign_stats` | `modules/factor_health/__init__.py` | D2/D3 |
| 2 | `estimate_with_errors` 改用 `_nw1994_lag`（等价重构） | 同上 | D3 |
| 3 | `_detect_decay` 改 raw β_t + 锚定符号 + 符号门 + NW1994 + legacy 模式 | 同上 | D1/D2/D3 |
| 4 | 新增 `_premium_fm_t`（raw β_t + HAC 均值 SE） | 同上 | D4 |
| 5 | `_classify_premium_health` 改 raw FM t + 可选预计算 + 符号降档 | 同上 | D4/D6 |
| 6 | `diagnose` 调用与 11 个输出键（30→41） | 同上 | D1-D6 |
| 7 | 新增 P-032 测试 13 例 + 更新 F8 键数 | `tests/test_p032_premium_health.py`（新）/ `tests/unit/test_layer3_factor_health.py` | T01-T13 |
| 8 | 新增 before/after 快照与 diff 脚本 | `scripts/p032_label_snapshot.py`（新） | Step 9 证据 |
| 9 | 版本 3.11.3 → 3.11.4（6 锚点）+ CHANGELOG + 台账 | 见 §7 | 发布 |

**不做**：λ̂ 估计/带宽、断点/ES/gap、`_combine_label` 词表、E3/E5、`premium_mean/premium_std` 口径、默认管线 SHA。

---

## 2. 代码基线与锚点

| 对象 | 位置 | 现状 |
|---|---|---|
| `_beta_raw` 保存 | L62 / L92 | raw β_t 已可用 |
| NW1994 自动滞后 | L100-L103 | `max(1, int(4*(n_valid/100)**(2/9)))`（内联） |
| `hac_lag` 输出 | L156 | `int(q_global)` |
| `_smooth_betas` | L160-L176 | 不改 |
| `_hac_long_run_variance` | L222-L242 | 静态方法，`Ω = γ0 + 2Σ...`；不除 n |
| `diagnose` | L843-L891 | L844 estimate；L845 beta_raw；L848 断点；L851 decay；L854 classify |
| `_classify_premium_health` | L1100-L1149 | 平滑 λ̂ + `T_eff`；阈值 2.0/1.0 |
| `_detect_decay` | L1151-L1201 | 平滑 λ̂ + `abs` + `min(4,n//4)` |
| `_newey_west_se` | L1204-L1237 | 不改 |
| `diagnose` 输出 | L859-L891 | 30 键（运行时实测） |
| F8 键数测试 | `tests/unit/test_layer3_factor_health.py` L1091-L1101 | `len(res)==30` |
| monkeypatch 兼容 | 同文件 8 处（L756/L777/L801/L874/L899/L920/L941/L961/L978） | `lambda y: {...}` 单参数 |

---

## 3. 逐项实现

### 3.1 模块级常量与 helper（插在 imports 后、`class PremiumEstimator` 前）

```python
FM_T_STABLE = 2.0
FM_T_INSIGNIFICANT = 1.0
SIGN_NONPOSITIVE_MAX = 0.25
SIGN_FLIP_MAX = 0.30


def _nw1994_lag(n: int) -> int:
    """Newey & West (1994) automatic Bartlett lag: floor(4*(n/100)^(2/9))."""
    n = max(int(n), 1)
    return max(1, int(4.0 * (n / 100.0) ** (2.0 / 9.0)))


def _premium_sign_stats(beta: np.ndarray) -> Dict[str, object]:
    """Premium 符号统计（D2）。

    sign_flip_rate 只在两端均非零的相邻对上统计，避免精确零值双计；
    零值风险由 nonpositive_share 捕获。
    """
    arr = np.asarray(beta, dtype=float).ravel()
    arr = arr[np.isfinite(arr)]
    n = int(arr.size)
    if n == 0:
        return {'sign_anchor': 1, 'sign_flip_rate': None,
                'nonpositive_share': None, 'sign_unstable': False,
                'n_valid': 0}
    anchor = 1 if float(np.median(arr)) >= 0.0 else -1
    y = anchor * arr
    nonpositive_share = float(np.mean(y <= 0.0))
    if n >= 2:
        s = np.sign(arr)
        pair = (s[:-1] != 0) & (s[1:] != 0)
        denom = int(pair.sum())
        flips = int(np.sum((s[:-1] != s[1:]) & pair))
        flip_rate = float(flips / denom) if denom else 0.0
    else:
        flip_rate = 0.0
    unstable = bool(nonpositive_share > SIGN_NONPOSITIVE_MAX
                    or flip_rate > SIGN_FLIP_MAX)
    return {'sign_anchor': anchor, 'sign_flip_rate': flip_rate,
            'nonpositive_share': nonpositive_share,
            'sign_unstable': unstable, 'n_valid': n}
```

### 3.2 `estimate_with_errors` 改用 helper（等价重构）

L100-L103 替换为：

```python
if max_lag is not None:
    q_global = max(1, int(max_lag))
else:
    q_global = _nw1994_lag(n_valid)
```

**验证**：`tests/unit/test_layer3_factor_health.py` 的 `hac_lag` 相关断言（E3 元信息 L304-L318 / E5 缺失场景 L376 / E6 estimate 不变 L399）数值不变（Step 8 D-4：测试 ID 已核对修正）。

### 3.3 `_detect_decay` 重写（L1151-L1201）

```python
def _detect_decay(self, y: np.ndarray, mode: str = 'raw') -> Dict:
    """Detect exponential decay in premium via log-linear fit.

    mode='raw'          : raw β_t，锚定符号 + 符号稳定性门 + NW1994（生产口径）
    mode='legacy_abs'   : 平滑 λ̂，abs 折叠 + min(4,n//4)（仅 Step 9 归因复现）

    模型: y_t = sign_anchor · β_t > 0, log(y_t) = log(A) - t/τ
    half_life = τ·ln2；H₀: β ≥ 0，H₁: β < 0（单侧）。
    """
    if mode not in ('raw', 'legacy_abs'):
        raise ValueError(f"unknown decay mode: {mode!r}")

    result = {
        'has_decay': False, 'half_life': None, 'decay_rate': None,
        'decay_t_stat': None, 'decay_p_value': None,
        'decay_basis': mode, 'decay_sign_anchor': None,
        'decay_sign_flip_rate': None, 'decay_nonpositive_share': None,
        'decay_sign_unstable': False, 'decay_hac_lag': None,
        'decay_n_used': 0,
    }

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
        return result  # 符号不稳定 → 不判衰减（half_life=None）

    if mode == 'raw':
        series = stats_sign['sign_anchor'] * arr[valid]
    else:
        series = np.abs(arr[valid])

    keep = series > 1e-12
    n_used = int(keep.sum())
    result['decay_n_used'] = n_used
    if n_used < 10:
        return result

    t_valid = np.arange(n_valid, dtype=float)[keep]
    log_y = np.log(series[keep])

    denom = float(np.sum((t_valid - np.mean(t_valid)) ** 2))
    if denom < 1e-12:
        return result
    beta = float(np.sum((t_valid - np.mean(t_valid))
                        * (log_y - np.mean(log_y))) / denom)

    if beta < 0:
        residuals = log_y - (np.mean(log_y)
                             + beta * (t_valid - np.mean(t_valid)))
        q = _nw1994_lag(n_used) if mode == 'raw' else min(4, n_used // 4)
        se_hac = self._newey_west_se(t_valid, residuals, max_lag=q)
        t_stat = beta / se_hac if se_hac > 1e-12 else 0.0
        p_value = float(stats.t.sf(abs(t_stat), df=max(n_used - 2, 1)))
        half_life = float((-1.0 / beta) * np.log(2.0))
        result.update(
            decay_rate=beta, half_life=half_life,
            decay_t_stat=float(t_stat), decay_p_value=p_value,
            decay_hac_lag=int(q),
            has_decay=bool(p_value < 0.05
                           and half_life < self.half_life_threshold),
        )
    return result
```

> 注：局部变量命名 `stats_sign`，避免遮蔽文件顶部 `from scipy import stats`；`stats.t.sf(...)` 仍指向 scipy 的 t 分布。

**关键点**：
- `result` 初始化即含全部 12 键 → INV-7；
- `mode='raw'` 符号不稳定早退 → INV-6；
- `decay_n_used=0` 表示未进入拟合（非 None）；
- legacy 模式保持 `abs` + `min(4,n//4)`，不应用符号门。

### 3.4 新增 `_premium_fm_t`（放在 `_classify_premium_health` 之前）

```python
def _premium_fm_t(self, beta: np.ndarray) -> Dict:
    """FM t on raw β_t: mean / HAC SE(mean)."""
    arr = np.asarray(beta, dtype=float).ravel()
    b = arr[np.isfinite(arr)]
    n = int(b.size)
    if n < 2:
        return {'fm_t_stat': None, 'fm_t_n_valid': n,
                'fm_t_hac_lag': None, 'fm_t_basis': 'raw'}

    q = _nw1994_lag(n)
    omega = PremiumEstimator._hac_long_run_variance(b, q)
    se = float(np.sqrt(omega / n)) if np.isfinite(omega) and omega > 0 else np.nan
    if not np.isfinite(se) or se <= 0:
        sd = float(np.std(b, ddof=1))
        se = sd / np.sqrt(n) if sd > 1e-12 else 0.0

    mean = float(np.mean(b))
    if se > 1e-12:
        t = mean / se
    else:
        t = 0.0 if abs(mean) <= 1e-12 else float(np.sign(mean) * np.inf)

    return {'fm_t_stat': float(t), 'fm_t_n_valid': n,
            'fm_t_hac_lag': int(q), 'fm_t_basis': 'raw'}
```

**口径核对**：`Ω` 来自 L222-L242（不除 n）；`se=sqrt(Ω/n)` 与 `estimate_with_errors` L135-L138 的 `premium_mean_se` 一致。

### 3.5 `_classify_premium_health` 改造（L1100-L1149）

```python
def _classify_premium_health(
    self,
    premium_series: np.ndarray,          # raw β_t
    bp_result: Dict,
    td_result: Dict,
    sign_stats: Optional[Dict] = None,
    fm_t: Optional[Dict] = None,
) -> str:
    """...决策树不变；FM t 改为 raw β_t + HAC；符号不稳定降档。"""
    has_bp = bp_result['has_breakpoint']
    confirmed = bp_result.get('breakpoint_confirmed', has_bp)
    has_td = td_result.get('has_decay', False)
    gap_risk = bool(bp_result.get('breakpoint_gap_risk', False))

    if has_bp and confirmed and not gap_risk:
        return 'ES+TD' if has_td else 'ES'
    if has_td:
        return 'TD'
    if gap_risk:
        return 'suspect'
    if has_bp:
        return 'suspect'

    arr = np.asarray(premium_series, dtype=float).ravel()
    valid = np.isfinite(arr)
    n_valid = int(valid.sum())
    if n_valid < 10:
        return 'suspect'

    b = arr[valid]
    mean_val = float(np.mean(b))
    std_val = float(np.std(b))
    if sign_stats is None:
        sign_stats = _premium_sign_stats(arr)
    sign_unstable = bool(sign_stats.get('sign_unstable', False))

    if std_val < 1e-12:
        label = 'stable' if abs(mean_val) > 0 else 'suspect'
        return 'suspect' if (label == 'stable' and sign_unstable) else label

    if fm_t is None:
        fm_t = self._premium_fm_t(arr)
    t = fm_t.get('fm_t_stat')
    if t is None or not np.isfinite(t):
        # DESIGN §5.3 iid 回退: std_val ≥ 1e-12 且 n_valid ≥ 10 → se > 0 恒成立,
        # 恒可得有限 t, 不存在第三分支（复审 V-1: 移除原 'se > 1e-12 else 0.0' 死分支）
        se = std_val / np.sqrt(n_valid)
        t = mean_val / se

    if abs(t) > FM_T_STABLE:
        label = 'stable'
    elif abs(t) > FM_T_INSIGNIFICANT:
        label = 'suspect'
    else:
        label = 'insignificant'

    if label == 'stable' and sign_unstable:
        label = 'suspect'
    return label
```

> docstring 同步：`no ES, no TD, |FM t| > 2 → stable` 等；注明 t 基于 raw β_t + HAC。

### 3.6 `diagnose` 调用与输出（L843-L891）

L851 改为：

```python
td_result = self._detect_decay(beta_raw)
sign_stats = _premium_sign_stats(beta_raw)
fm_t = self._premium_fm_t(beta_raw)
premium_health = self._classify_premium_health(
    beta_raw, bp_result, td_result,
    sign_stats=sign_stats, fm_t=fm_t,
)
```

`result` dict（L860-L891）追加 11 键：

```python
'decay_basis': td_result.get('decay_basis', 'raw'),
'decay_sign_anchor': td_result.get('decay_sign_anchor'),
'decay_hac_lag': td_result.get('decay_hac_lag'),
'decay_n_used': td_result.get('decay_n_used', 0),
'fm_t_stat': fm_t.get('fm_t_stat'),
'fm_t_basis': fm_t.get('fm_t_basis', 'raw'),
'fm_t_n_valid': fm_t.get('fm_t_n_valid', 0),
'fm_t_hac_lag': fm_t.get('fm_t_hac_lag'),
'premium_sign_flip_rate': sign_stats.get('sign_flip_rate'),
'premium_nonpositive_share': sign_stats.get('nonpositive_share'),
'premium_sign_unstable': bool(sign_stats.get('sign_unstable', False)),
```

**保持不变**：L864-L865 `premium_mean/premium_std` 仍用 `lambda_hat`；L890 `lambda_hat` 原样返回；断点/gap 键不动。

---

## 4. 测试实施

### 4.1 新文件 `tests/test_p032_premium_health.py`

| ID | 实施方式 | 关键断言 |
|---|---|---|
| T01 | 直接调 `_premium_sign_stats` | anchor ±1；flip 只计非零对；0.25/0.30 边界 |
| T02 | 直接调 `_nw1994_lag` | 72→3 / 120→4 / 250→4 / 500→5 / 1→1 |
| T03 | `_detect_decay(0.05+noise)` | `has_decay=False`；`decay_basis='raw'`；anchor=+1 |
| T04 | `_detect_decay(0.05*0.97**t+noise)` | `has_decay=True`；`half_life≈22.76±3` |
| T05 | `_detect_decay(-0.05*0.97**t+noise)` | `has_decay=True`；anchor=−1 |
| T06 | `μ=0, σ_t=0.08→0.01` | `decay_sign_unstable=True`；`has_decay=False`；`half_life=None` |
| T07 | 前 +0.03 / 后 −0.03 | `decay_sign_unstable=True`；`has_decay=False` |
| T08 | `_detect_decay(λ̂, mode='legacy_abs')` | `decay_basis='legacy_abs'`；旧口径可复现 |
| T09 | `_premium_fm_t(AR(1) β)` | t == `mean/sqrt(Ω/n)` 手工值；`fm_t_hac_lag=_nw1994_lag(n)` |
| T10 | `_classify_premium_health` | `|t|>2` + unstable → suspect；`|t|≤1` → insignificant |
| T11 | `diagnose`（T=120,N=60 合成面板） | `len(res)==41`；11 新键；词表不变 |
| T12 | monkeypatch `diag._detect_decay=lambda y:{...}` | `diagnose` 不抛异常，标签正常 |
| T13 | 全 NaN / n<30 / 零方差 | 完整键集；`has_decay=False`；不抛异常 |

**种子与容差**：固定 `np.random.seed(… )`；T04 容差 ±3（OLS log 拟合偏差）；T06/T08 选择能稳定触发符号门的种子，并在注释记录。

### 4.2 既有测试更新

- `tests/unit/test_layer3_factor_health.py::test_f8_default_diagnose_contract`：
  - `assert len(res) == 30` → `== 41`；
  - 追加 `for k in (11 键): assert k in res`。
- 8 处 `_detect_decay` monkeypatch **不改**（INV-4 保证单参数调用）。
- 若 `test_healthy_factor_label` 等因 raw t 改变而失败：按新口径更新断言，并在 CHECKLIST 记录理由（不得放宽为 `in (...)` 大集合掩盖问题）。

### 4.3 命令

```powershell
$env:PYTHONPATH='F:\Coding'
python -m pytest -q tests/test_p032_premium_health.py
python -m pytest -q tests/unit/test_layer3_factor_health.py
python -m pytest -q tests/test_backtest/test_health_bridge.py tests/test_fix7_import_order.py
```

---

## 5. 真实数据快照与 diff

### 5.1 新脚本 `scripts/p032_label_snapshot.py`

**复用**：`from verify_layer3_hac_real import (DATA_ROOT, load_market, build_eligible, month_end, cross_section_prep)`（运行目录 `scripts/` 在 `sys.path[0]`）。

**因子（6）**：base 4（`momentum_1m/reversal_1w/volatility_1m/amihud_1m`）+ `momentum_3m`（63 日）+ `high_52w`（252 日高点比）。

**字段**：`factor / premium_health / diagnosis / half_life / premium_mean / premium_std / decay_basis / decay_sign_anchor / decay_hac_lag / decay_n_used / fm_t_stat / fm_t_n_valid / fm_t_hac_lag / premium_sign_flip_rate / premium_nonpositive_share / premium_sign_unstable / n_valid`。

**模式**：
- `--output out/p032_label_snapshot_before.json`（**改动前**执行，新键为 None）；
- `--output out/p032_label_snapshot_after.json`（改动后执行；每因子**额外记录 `legacy_abs` 对照读数**：`has_decay_legacy / half_life_legacy / decay_p_legacy`，由 `_detect_decay(lambda_hat, mode='legacy_abs')` 取得）；
- `--compare before.json after.json` → 打印 `factor / before / after / half_life / fm_t / sign_flip / sign_unstable` 转移表，并写 `out/p032_label_diff.md`；
- **legacy 保真断言（复审 V-2）**：compare 时机械校验 `after(legacy_abs) ≈ before(旧代码)`（half_life 相对差 ≤1e-9，has_decay 逐项相等）——把「旧口径可复现」从口头承诺变为可审计断言；任何不一致 = legacy 复现有误，先修再归因。

**数据缺失**：`Path(data_root).exists()` 为 False → `SystemExit` 并打印路径；不得静默跳过。

### 5.2 执行顺序

1. **改代码前**跑 before 快照；
2. 实施 §3；
3. 跑 after 快照 + compare；
4. 逐项归因：`n_used/fm_t/sign_*` 解释每处标签变化；无法归因 → 回退该项并登记。

---

## 6. 不变式验证矩阵

| INV | 验证 |
|---|---|
| INV-1 词表不变 | T11 + `_combine_label` 零改动 |
| INV-2 既有键/类型不变 | T11 键集对比；F8 更新为 41 |
| INV-3 λ̂/断点/ES/gap 零改动 | diff 仅 `factor_health` 目标段；断点测试全绿 |
| INV-4 单参数兼容 | T12 + 既有 8 处 monkeypatch |
| INV-5 raw HAC lag | T02/T09/T11 |
| INV-6 符号不稳定降档 | T06/T07/T10 |
| INV-7 退化键集 | T13 |
| INV-8 零依赖/默认管线 | `git diff --stat`；全量回归 |

---

## 7. 版本与文档

| # | 锚点 | 原值 → 新值 |
|---|---|---|
| 1 | `__init__.py` L58 | `3.11.3` → `3.11.4` |
| 2 | `config_v2.py` L371 | 同上 |
| 3 | `reporting.py` L40 | 同上 |
| 4 | `pyproject.toml` L7 | 同上 |
| 5 | `tests/test_fix3_version_unification.py` L34 | 同上 |
| 6 | `tests/test_backtest/verify_fix3_manual.py` L21 | 同上 |

- `CHANGELOG.md` 顶部加 **v3.11.4**：D1-D6 摘要、行为影响（标签口径）、定向/全量读数、键数 30→41。
- `docs/PROGRESS.md` P-032：Step 5-6 完成后更新；Step 9-10 后置 `done`。
- `docs/PROJECT_STATUS.md`：v3.11.4 路线图行 + 当前标记；P1 视图更新。

---

## 8. 风险与回退

| 风险 | 触发 | 回退 |
|---|---|---|
| F8 键数破测 | `len(res)==30` | 同步 41（本批计划内） |
| monkeypatch 破测 | `_detect_decay` 多参数 | 保持单位置参数；新增参数仅 keyword 且有默认 |
| 标签大面积变化 | 真实 diff | 逐项归因；必要时保留 `legacy_abs` 读数，不回退 D1-D4 |
| 符号门过严 | nonpositive>25% 触发过多 | U-1 记录分布，Step 9 后裁决；不先改阈值 |
| 数据根不可用 | `E:\Ashare_data` 缺失 | 快照脚本显式失败；用合成 T11 先验收代码，真实 diff 待数据可用 |
| 版本锚点遗漏 | 6 锚点 | `grep -rn "3.11.3"` 机械核对 |

---

## 9. Step 6 Review（复核记录，2026-12-01）

> **异构声明**：本 pass 由与 §1-§8 撰写会话**不同的模型基座**执行（会话内模型切换；复审方依会话记录声明基座差异，不自证撰写方基座）→ RULE-5 意义上的异构复审。

### 9.1 门禁核对

- [x] 所有 DESIGN 的 D1-D6/INV-1~8 在 §3/§6 有落点（§6 矩阵逐条映射，8/8）
- [x] 代码签名可实现：`_hac_long_run_variance` 静态（L222-L242，内部自滤 NaN + q 钳制 `min(q, n−1)`）；`_beta_raw` 存在且 `_patch_estimator` 显式设置（test L830/L1015）；`_newey_west_se(x, residuals, max_lag)` 签名匹配（L1204）；`half_life_threshold` 在 `__init__`（L787）
- [x] 无虚构 API / 依赖：仅 numpy + scipy（顶部已导入）；`stats.t.sf` / `np.median` / `np.sign` 均真实；Python 3.9 语法（typing.Dict/Optional 已导入，无 3.10+ 语法）
- [x] 测试覆盖 T01-T13 + F8 键数更新（§4.1/§4.2）
- [x] 版本 6 锚点 + CHANGELOG 计划完整（§7，锚点已逐条 grep 确认）
- [x] 与 RESEARCH/DESIGN 无矛盾（除 V-1，已修）
- [x] 失败路径有处置：数据根缺失显式 `SystemExit`、退化键集 T13、monkeypatch T12

### 9.2 既有测试迁移风险（逐案核对）

| 测试 | 新口径下行为 | 断言相容性 |
|---|---|---|
| F8（L781-789） | healthy 面板 raw HAC t 大 → stable | `!= 'suspect' or has_breakpoint is False` 恒真；`not in ('ES','ES+TD')` ✓ |
| test_healthy（L215-224） | stable→pricing 或噪声→suspect | `in ('pricing','suspect')` 两态均满足 ✓ |
| G3/G4（gap 系列） | gap 分支先于 FM t | 标签不受 FM t 改动影响 ✓ |
| E4 短面板（T=20） | n_valid<10 → suspect | `in ('stable','suspect','insignificant')` ✓ |
| 8 处 `_detect_decay` monkeypatch | 单参数 lambda + `.get` 兜底 | INV-4 ✓ |

### 9.3 发现与处置

| # | 级别 | 发现 | 处置 |
|---|---|---|---|
| V-1 | P3 | §3.5 回退分支 `t = mean/se if se > 1e-12 else 0.0` 与 DESIGN §5.3「仍不可用 → stable if mean>0 else suspect」矛盾；且该分支在 `std_val ≥ 1e-12, n ≥ 10` 下 `se > 0` 恒成立，`else 0.0` 为死分支（若触发会误判 insignificant） | 已修复：guard 改为无条件 `t = mean_val / se`（se 恒 > 0），与 DESIGN 对齐，死分支移除 |
| V-2 | P3 | §5 legacy 归因仅有「旧口径可复现」表述，缺机械校验 | 已修复：§5.1 增补 after 快照记录 `legacy_abs` 对照读数 + compare 时断言 `after(legacy_abs) ≈ before`（half_life rel ≤1e-9、has_decay 逐项相等） |
| V-3 | P3 | DESIGN §10.2「`__all__` 不越界（公开导出不变）」与新增公开常量（`FM_T_*` / `SIGN_*`）措辞冲突；实测模块无 `__all__` | 已修复：DESIGN §10.2 措辞精确为「模块无 `__all__`；新增模块级常量不改变既有导入契约」 |

### 9.4 结论

**PASS_WITH_FIXES（已闭环）**——0×P1 / 0×P2 / 3×P3（V-1~V-3），已最小修复；§1-§8 实施方案实质内容不变。`IMPLEMENTATION.md` v1.0 → **v1.1**，`status: verified`。

可进入 **Step 7-10 实施**：先跑 before 快照（改代码前），再按 §2.1 顺序改代码。
