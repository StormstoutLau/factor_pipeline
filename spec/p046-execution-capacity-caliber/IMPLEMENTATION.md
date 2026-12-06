# 实施文档：P-046 execution 容量/成本口径一致性

---
id: p046-execution-capacity-caliber-IMPLEMENTATION
type: design
version: 1.2
status: verified
date: 2026-12-05
depends: [p046-execution-capacity-caliber-DESIGN, p046-execution-capacity-caliber-RESEARCH]
upstream: null
---

> **Feature**: 收口 `backtest/execution` 容量/成本口径 8 缺陷 + 4 残余（D1-D14 + INV-1~12 + T046-1~17）
> **创建日期**: 2026-12-05
> **状态**: **verified**（Step 5 自查 PASS_WITH_NOTES 4×P3；Step 6 异构复核 **PASS_WITH_FIXES**：0×P1/2×P2/4×P3；Step 8 复核回填 I-11 价差脚注 → v1.2）
> **Spec 步骤**: Step 5-6
> **基于设计**: [DESIGN.md](./DESIGN.md)（v1.1 verified）
> **基于调研**: [RESEARCH.md](./RESEARCH.md)（v1.1 verified）

---

## 1. 实施概述

按 DESIGN 方案 C 实施 12 项改动（I-1~I-12）：config 新增 2 字段、panels 常量/纯函数/成本装配改造、runner 守卫与三分速率、spread `align` 参数、alignment 守卫前置、report 标注、脚本 ADV 接线与 σ 同源。全部为 `backtest/execution` 壳层 + 脚本 + 5 个测试文件追加，**无新文件、无新依赖**。红→绿：17 例红（新键/新参数/数值不等），守护由既有套件承担。

## 2. 工程细节

### 2.1 技术栈

| 组件 | 技术 | 验证状态 |
|---|---|---|
| 语言 | Python 3.11+（仓内既有） | ✅ |
| 依赖 | **零新增**（numpy/pandas 既有） | ✅ DESIGN INV-11 |
| 版本 | `3.13.3 → 3.14.0`（八锚点，Step 7 Glob 盘点 `3\.13\.3` 全仓命中） | ✅ DESIGN D13 |

### 2.2 文件清单

```
backtest/execution/config.py            # I-1  字段 +2
backtest/execution/shell/panels.py      # I-2~I-5  常量/纯函数/_predict_bps/成本装配
backtest/execution/shell/runner.py      # I-6~I-8  守卫/三分速率/覆盖键
backtest/execution/core/spread.py       # I-9  align 参数（CS/AR）
backtest/execution/shell/alignment.py   # I-10 守卫前置
backtest/execution/shell/report.py      # I-11 md 标注
scripts/verify_capacity_impact.py       # I-12 ADV 接线/σ 同源/新键/attach 注入
tests/test_minute_panels.py             # T046-1/2/4/5/7/8/16
tests/test_execution_capacity.py        # T046-3/6/9/10/14/17
tests/test_execution_spread.py          # T046-11/12
tests/test_data_alignment.py            # T046-13
tests/test_execution_decay.py           # T046-15
CHANGELOG.md + 八锚点                    # I-13（Step 7 盘点）
```

## 3. 模块实施（I-1~I-12）

### 3.1 I-1 `config.py`（D1/D3 字段）

- 锚点：[config.py](../../backtest/execution/config.py#L36-L40) `lambda_min_days` 与 `adv_window_days` 之间插入 2 字段（字段数 19 → 21）。
- 实施要点：frozen dataclass 语义不变；**校验不进 `__post_init__`**（保持既有构造面），在 `build_daily_panels` 入口抛 `ValueError`（DESIGN §4.1）。

```python
    execution_days: int = 1                # v3.14.0：参与率折算执行天数（1=单日成交）
    cost_quantile: str = "p95"             # v3.14.0：成本分位（p95 | median=旧口径回退）
```

### 3.2 I-2 `panels.py` 常量（D14）

- 锚点：[panels.py L33](../../backtest/execution/shell/panels.py#L33) `FEE_BPS` 旁；`__all__` 追加 3 常量 + 2 纯函数。
- 注释互指（DESIGN R-3）：三常量注释注明「与 FEE_BPS 构成 INV-1 恒等，测试锁定 T046-7」。

```python
COMMISSION_BPS = 2.5           # 佣金 bps/边（典型协商费率万2.5；RESEARCH §3.5 R-4）
STAMP_BPS = 5.0                # 印花税 bps，卖出单边（公告2023年第39号，2023-08-28 起；
                               #  本仓用等价对称口径 stamp_symmetric=STAMP_BPS/2 每边，R-1）
TRANSFER_BPS = 0.1             # 过户费 bps/边（中国结算 2022-04-29 起 0.01‰ 双向）
```

### 3.3 I-3 `panels.py` 纯函数（D2/D9，模块级，无 IO）

```python
def daily_sigma(price, open_, window=21):
    """日内收益（price/open-1）的滚动 std（D2：与标定 ret_day=close/open-1 同源）。

    min_periods=max(1, window//2)：window=21 → 10，与脚本现行 rolling(21, min_periods=10) 一致。
    """
    ret = price / open_ - 1.0
    return ret.rolling(int(window), min_periods=max(1, int(window) // 2)).std()


def rolling_adv(amount, window=21):
    """ADV 滚动均额（D9：窗口由 cfg.adv_window_days 接线；默认 21 逐位不变）。"""
    return amount.where(amount > 0).rolling(
        int(window), min_periods=max(1, int(window) // 2)).mean()
```

签名一致性：DESIGN §4.7 ✅（`window` 形参为实施细化，默认值与 DESIGN 一致）。

### 3.4 I-4 `panels.py` `_predict_bps` 抽取（既有逻辑收敛）

- 锚点：[panels.py L806-816](../../backtest/execution/shell/panels.py#L806-L816) 的 predict→finite→abs×1e4 段抽为模块级纯函数（p95/median 两次调用共用，消除重复）。

```python
def _predict_bps(model, params, p, sigma):
    """单点冲击预测 → bps；异常/非有限回退 0.0（与旧实现逐位一致）。"""
    try:
        prediction = model.predict(np.array([float(p)]), float(sigma), params)
        value = float(np.asarray(prediction, dtype=float).ravel()[0])
    except (ValueError, TypeError, IndexError):
        return 0.0
    return abs(value) * 1e4 if np.isfinite(value) else 0.0
```

### 3.5 I-5 `panels.py::build_daily_panels` 成本装配改造（D1/D3/D4/D5/D10/F-1/F-4）

- 锚点：[panels.py L691](../../backtest/execution/shell/panels.py#L691) 签名追加可选参 `impact_samples=None`（`daily` 参数现状未消费——v3.8.1 wiring R10；标定分位经新参注入，脚本 L818 调用处同步）；[L780-829](../../backtest/execution/shell/panels.py#L780-L829) 成本段重写。
- **签名扩展披露**：DESIGN §4.3 未列 `impact_samples` 形参——已登记 §9 自查 SN-3，待 Step 6 裁决回填。

```python
def build_daily_panels(cfg, daily, portfolio, impact_fit=None,
                       impact_samples=None):
    """日频层统计映射（E1）：temporary / rho / alpha0 / cost(h) / plateau_sd。

    v3.14.0：成本分位/执行天数/费率分项/支撑域标记（DESIGN D1/D3/D4/D5/D10）。
    """
    out = {"evidence_warnings": []}
    # ......（L693-778 段零改动：temporary/rho/alpha0/a_by_period/turnover/regime）......

    q = str(getattr(cfg, "cost_quantile", "p95"))
    if q not in ("p95", "median"):
        raise ValueError("cost_quantile 仅支持 'p95' | 'median'")
    exec_days = int(getattr(cfg, "execution_days", 1))
    if exec_days < 1:
        raise ValueError("execution_days 必须 >= 1")

    def _pick(primary, fallback):
        for key in (primary, fallback):          # F-4 回退链：新键 → 旧键
            try:
                v = float(portfolio.get(key))
            except (TypeError, ValueError):
                continue
            if np.isfinite(v) and v > 0:
                return float(v)
        return None

    p_sel = _pick("p_cost_p95" if q == "p95" else "p_cost_median", "p_cost")
    s_sel = _pick("sigma_p95" if q == "p95" else "sigma_median", "sigma_port")
    p_med = _pick("p_cost_median", "p_cost")
    s_med = _pick("sigma_median", "sigma_port")
    if p_sel is None:
        p_sel, p_med = 0.01, 0.01
        out["evidence_warnings"].append("cost_input_fallback: p")
    if s_sel is None:
        s_sel, s_med = 0.02, 0.02
        out["evidence_warnings"].append("cost_input_fallback: sigma")

    impact_bps = 0.0
    impact_bps_median = 0.0
    out["impact_bps_source"] = "calibrated"
    params = impact_fit.get("params") if impact_fit else None
    primary = impact_fit.get("primary") if impact_fit else None
    if params and primary == "sqrt" and not impact_fit.get("identifiable",
                                                           True):
        out["impact_bps_source"] = "default_fallback"
        out["evidence_warnings"].append(
            "c 不可识别（r2<%.2f 或超出 %s），成本回退 c=0.5"
            % (C_R2_MIN, C_RANGE))
        params = {"c": 0.5}
    if params:
        model = dict((m.name, m) for m in MODELS).get(primary)
        if model is not None:
            p_exec = p_sel / float(exec_days)          # D1 应用侧折算
            s_exec = s_sel
            p_exec_med = p_med / float(exec_days)
            impact_bps = _predict_bps(model, params, p_exec, s_exec)
            impact_bps_median = _predict_bps(model, params,
                                             p_exec_med, s_med)
    else:
        out["impact_bps_source"] = "unavailable"
        out["evidence_warnings"].append("cost_impact_unavailable")

    stamp_symmetric = STAMP_BPS / 2.0
    out["cost_breakdown_bps"] = {
        "commission": COMMISSION_BPS,
        "stamp_symmetric": stamp_symmetric,
        "transfer": TRANSFER_BPS,
        "spread_buffer": FEE_BPS - (COMMISSION_BPS + stamp_symmetric
                                    + TRANSFER_BPS),   # 4.9（INV-1）
        "impact": float(impact_bps),
    }
    out["cost_per_side_bps"] = float(FEE_BPS + impact_bps)
    out["cost_quantile"] = q
    out["cost_saturated"] = bool(p_sel > 1.0)
    if p_sel > 1.0:
        out["evidence_warnings"].append("cost_p_saturated")
    out["spread_included"] = False
    out["limit_lock_excluded"] = False
    out["evidence_warnings"].append("limit_lock_not_excluded")

    # F-1：标定支撑分位从 impact_samples["p"] 现算（builder 不加键）
    p_support = None
    if impact_samples is not None:
        arr = np.asarray(impact_samples.get("p", []), dtype=float)
        arr = arr[np.isfinite(arr) & (arr > 0.0)]
        if arr.size >= 3:
            p99 = float(np.percentile(arr, 99))
            # ratio 与成本同口径：用折算后 p_exec（exec_days>1 时与 DESIGN §4.3 一致）
            ratio = (float(p_exec) / p99) if p99 > 0.0 else None
            p_support = {"p50": float(np.percentile(arr, 50)),
                         "p95": float(np.percentile(arr, 95)),
                         "p99": p99, "ratio": ratio,
                         "extrapolated": bool(ratio is not None
                                              and ratio > 3.0)}
            if p_support["extrapolated"]:
                out["evidence_warnings"].append("p_support_extrapolated")
    out["p_support"] = p_support

    cost_by_h, cost_by_h_median = {}, {}
    for h in COST_HORIZONS:
        base = (20.0 / float(h)) * aum_ref * turnover_m * 2.0 / 1e4
        cost_by_h[int(h)] = float(base * (FEE_BPS + impact_bps))
        cost_by_h_median[int(h)] = float(base * (FEE_BPS + impact_bps_median))
    out["cost_by_h"] = cost_by_h
    out["cost_by_h_median"] = cost_by_h_median
    # ......（plateau_sd / return 段零改动）......
```

**INV-3 逐位等价论证**：median 路径 `p_med/p_cost`、`s_med/sigma_port` 取值与旧 L787-793 回退链同值；`impact_bps` 经 `_predict_bps` 与旧 L806-816 同序（identifiable 回退 → predict → finite → abs×1e4）；公式重排 `base×(FEE_BPS+impact)` 与旧 `(20/h)·aum·turn·2·(FEE_BPS+impact)/1e4` 数学恒等（浮点顺序：旧式乘法链 `(20.0/h)*aum*turn*2.0*(fee+imp)/1e4` 逐位一致起见，实施时**保留旧式完整表达式**两次展开，不做 base 提取——若 Step 7 实测回归出现 1ulp 差，以此为准）。**实施裁决：保留旧表达式逐字**，即 `cost_by_h[int(h)] = float((20.0 / float(h)) * aum_ref * turnover_m * 2.0 * (FEE_BPS + impact_bps) / 1e4)`，median 版同构。

### 3.6 I-6 `runner.py::run_calibration` 样本守卫（D6/F-2/R-8）

- 锚点：[runner.py L525-612](../../backtest/execution/shell/runner.py#L525-L612)。原 `if samples:` 改为机械可用性判定 + try/except；原拟合段（L530-612）整体缩进 +1 层进 `if samples_usable:` → `try:`。

```python
    samples = panels.get("impact_samples") or {}
    p_arr = np.asarray(samples.get("p", []), dtype=float)
    impact_arr = np.asarray(samples.get("impact", []), dtype=float)
    sigma_arr = np.asarray(samples.get("sigma", []), dtype=float)
    samples_usable = bool(
        p_arr.size >= 3
        and impact_arr.size == p_arr.size
        and sigma_arr.size == p_arr.size
        and np.all(np.isfinite(p_arr))
        and float(np.ptp(impact_arr)) > 0.0)
    if samples_usable:
        try:
            p = p_arr
            impact = impact_arr
            sigma = sigma_arr
            # ......原 L530-612：四模型拟合 / CV / 选型 / bootstrap CI / c 三档......
        except ValueError as exc:
            warnings.append("impact_fit_unavailable: %s" % exc)
    else:
        warnings.append(
            "impact_samples 不可用（n=%d），c 按默认 0.5" % int(p_arr.size))
```

降级路径不变式：`c_info` 保持初始值（`c_default=0.5`、`c_calib_stress=0.5`），`selection={"primary": None, "tied": []}`；降级无 `c_effective` 键（F-2）。

### 3.7 I-7 `runner.py` 三分速率 + capacity_constrained（D12/D4/F-3）

- 锚点：[runner.py L679-690](../../backtest/execution/shell/runner.py#L679-L690) exec_info 段；[L715-724](../../backtest/execution/shell/runner.py#L715-L724) `result["capacity"]`。

```python
    exec_info = None
    if panels.get("notional") is not None and panels.get("adv") is not None:
        n_arr = np.asarray(panels["notional"], dtype=float)
        a_arr = np.asarray(panels["adv"], dtype=float)
        days = execution_days(n_arr, a_arr, p_cap=cfg.p_cap, d_max=cfg.d_max)
        masked = (~np.isfinite(n_arr) | ~np.isfinite(a_arr) | (a_arr <= 0.0))
        with np.errstate(divide="ignore", invalid="ignore"):
            raw = np.where(masked, np.nan,
                           n_arr / (float(cfg.p_cap) * a_arr))
        exec_info = {
            "days": [None if not np.isfinite(v) else float(v) for v in days],
            "d_max": cfg.d_max,
            "p_cap": cfg.p_cap,
            "trigger_rate": float(np.mean(np.isfinite(raw)
                                          & (raw > float(cfg.d_max)))),
            "unavailable_rate": float(np.mean(masked)),
            "valid_rate": float(np.mean(np.isfinite(raw)
                                        & (raw <= float(cfg.d_max)))),
            "n": int(n_arr.size),
        }
```

`days` 数组保留旧语义（`execution_days()`：notional=0 → NaN），仅速率口径改三分（F-3：notional=0 → `raw=0` → valid）。`result["capacity"]` 内 `"regimes"` 键前追加：

```python
            "capacity_constrained": bool(bool(regime_p95) and any(
                float(v) > 1.0 for v in regime_p95.values())),
```

### 3.8 I-8 `runner.py` decay 覆盖键（D11）

- 锚点：[runner.py L691-699](../../backtest/execution/shell/runner.py#L691-L699) `decay_out` 组装尾部追加：

```python
    decay_out["net_horizons"] = sorted(int(h) for h in net)
    decay_out["cost_horizons"] = sorted(int(h) for h in
                                        (panels.get("cost_by_h") or {}))
    decay_out["cost_quantile"] = panels.get("cost_quantile")   # I-11 md 标注依赖
```

### 3.9 I-9 `spread.py` align 参数（D7）

- 锚点：[spread.py L36-68](../../backtest/execution/core/spread.py#L36-L68) CS、[L76-91](../../backtest/execution/core/spread.py#L76-L91) AR。签名 `estimate(self, high, low, close, align="same")`；非法值抛 `ValueError("align 仅支持 'same' | 'lagged'")`。docstring 披露「same：out[t] 含 t+1 高低价（as-of 聚合量按日对齐，RESEARCH R-3）；lagged：out[t] 仅用 t−1,t」。

```python
        # CS：spread[k] 用 (h[k],l[k],h[k+1],l[k+1])（k=0..n-2）
        if align == "lagged":
            out = np.full(n, np.nan)
            out[1:] = spread[:-1]           # out[t] 仅用 t-1,t；out[0]=NaN
            return out
        out = np.empty(n, dtype=float)
        out[:-1] = spread
        out[-1] = spread[-1]
        return out
```

```python
        # AR：vals[t] = sqrt(max(4·(lc[t]-eta[t])·(lc[t]-eta[t+1]), 0))（t=0..n-2）
        if align == "lagged":
            out = np.full(n, np.nan)
            out[1:] = vals                  # out[t] 仅用 t-1,t；out[0]=NaN
            return out
        out = np.empty(n, dtype=float)
        out[:-1] = vals
        out[-1] = np.nan
        return out
```

`Amihud` 不变。`align` 校验放两估计器 `estimate` 入口（`if align not in ("same", "lagged"): raise ValueError(...)`）。

### 3.10 I-10 `alignment.py` 守卫前置（D8）

- 锚点：[alignment.py L78-89](../../backtest/execution/shell/alignment.py#L78-L89) `_identity_failed` 后新增纯函数；[L207-235](../../backtest/execution/shell/alignment.py#L207-L235) `return {…}` 改赋值 + 守卫 + 返回，**删除 L233-235 死代码**。

```python
def _apply_identity_guard(payload, totals):
    """恒等式失败时注入 alignment_identity_failed（D-398 系守卫接线；纯函数）。"""
    if _identity_failed(totals):
        payload["alignment_identity_failed"] = True
    return payload
```

`audit_alignment` 尾部：`payload = {...}`（原 return 字面量）→ `payload = _apply_identity_guard(payload, totals)` → `return payload`。

### 3.11 I-11 `report.py` 标注（D11）

- 锚点：[report.py L171-175](../../backtest/execution/shell/report.py#L171-L175) 持有期净收益表后追加两行；`cost_quantile` 经 `decay.setdefault("cost_quantile", daily_panels.get("cost_quantile"))` 注入（I-12c）。

```python
        lines += ["", "- cost/net 覆盖持有期: %s"
                  % (decay.get("cost_horizons")
                     or sorted(int(h) for h in cost)),
                  "- 成本口径: %s" % (decay.get("cost_quantile") or "-"),
                  "- 价差分项: 未接入（spread_buffer 为 FEE_BPS 残差）"]
```

### 3.12 I-12 `scripts/verify_capacity_impact.py`（D1/D2/D9/新键）

- **I-12a ADV 接线（D9）**：[L87](../../scripts/verify_capacity_impact.py#L87) 签名 `def build_panels(root, adv_window=21)`；[L121](../../scripts/verify_capacity_impact.py#L121) `amt_daily = rolling_adv(amount, adv_window)`（`from backtest.execution.shell.panels import daily_sigma, rolling_adv`，import 区在 `sys.path.insert` 之后）；调用点 [L742](../../scripts/verify_capacity_impact.py#L742)/[L793](../../scripts/verify_capacity_impact.py#L793) 传 `adv_window=cfg.adv_window_days`，[L860](../../scripts/verify_capacity_impact.py#L860) 保持默认 21（脚本独立路径，F-6 边界）。
- **I-12b σ 同源（D2）**：[L114-116](../../scripts/verify_capacity_impact.py#L114-L116) `open_raw` 已加载；[L126-128](../../scripts/verify_capacity_impact.py#L126-L128) 改：

```python
    # 日收益波动（冲击模型价格尺度）：日内 close/open-1 的 21 日 std（D2 与标定 ret_day 同源）
    sig_daily = daily_sigma(adj_price, open_raw * adj, window=21)
    sig_m = month_end(sig_daily).reindex(index=fidx, columns=fcols)
    sig_m = sig_m.clip(lower=0.005, upper=0.20)          # clip/fillna 段零改动
    sig_m = sig_m.fillna(sig_m.median(axis=1), axis=0).fillna(0.02)
```

（`adj_price/(open·adj) ≡ close/open`——同日复权因子相消，与 C2 勘误 E-3 同一恒等式。）
- **I-12c portfolio 新键**：[L400-401](../../scripts/verify_capacity_impact.py#L400-L401) 旁追加（`p_all`/`sigma_v` 未截断原数组）：

```python
        'p_cost_p95': (float(np.percentile(p_all, 95)) if p_all.size else None),
        'p_cost_median': (float(np.median(p_all)) if p_all.size else None),
        'sigma_p95': (float(np.percentile(sigma_v, 95)) if sigma_v.size else None),
        'sigma_median': (float(np.median(sigma_v)) if sigma_v.size else None),
        'limit_lock_excluded': False,
```

（保留 `'p_cost'`/`'sigma_port'` 两键原样 = F-4 回退链的旧键。）
- **I-12d attach 注入**：`attach_panel_meta` 内 decay setdefault 区（现行 `alpha0`/`cost_by_h` 两键旁）追加 `decay.setdefault("cost_quantile", daily_panels.get("cost_quantile"))`；`build_daily_panels` 调用（L818）传 `impact_samples=minute.get("impact_samples")`。

## 4. 兼容性

| 项 | 兼容性 | 说明 |
|---|---|---|
| median 回退 | ✅ 逐位 | INV-3：`cost_quantile="median"` + `execution_days=1` + 同 impact_fit → `cost_by_h` 与旧实现逐位一致（表达式逐字保留，§3.5 实施裁决） |
| `execution_days` 默认 | ✅ | 1 → `p_sel/1` 数值不变 |
| `adv_window_days=21` | ✅ | `rolling_adv` 与现行表达式逐位一致；`panel_hash` payload 不动（R-2 字段保留）；`config_hash` 变（新字段）→ 分钟缓存一次性重算（DESIGN SN-6/R-6） |
| 脚本独立路径 | ✅ | L860 默认 21；自有 `FEE_BPS=10` 成本模型不动（F-6） |
| 既有测试 | ✅ | `_panel_portfolio` 无新键 → F-4 回退链兜底；`test_runner_reports_c_gate` 等既有断言不触碰新键 |
| 签名扩展 | ⚠️ 披露 | `build_daily_panels(+impact_samples=None)` 可选参，既有 **11 处**调用不破坏（脚本 1 + 测试 10；Step 8 H-3 实点修正）；DESIGN §4.3 未列——SN-3 待 Step 6 裁决 |

## 5. 错误处理实施（映射 DESIGN §7）

| 场景 | 实施位置 | 异常/行为 | 测试 |
|---|---|---|---|
| 空/`n<3` 样本 | runner I-6 | 不拟合，warning | T046-9 |
| 常数冲击 | runner I-6（`ptp>0` 判定） | 同上 | T046-10 |
| CV 全非有限 | runner I-6 except | warning `impact_fit_unavailable` | T046-10 旁支 |
| `p_cost`/σ 缺失 | panels I-5 `_pick` | 常数回退 + `cost_input_fallback` | T046-5 前置 |
| `p>1` | panels I-5 | `cost_saturated` + warning | T046-6 |
| p 超标定 p99>3× | panels I-5 | `extrapolated` + warning，不改数 | T046-2 |
| 非法 `cost_quantile`/`execution_days` | panels I-5 入口 | `ValueError` | T046-5 旁支 |
| 非法 `align` | spread I-9 | `ValueError` | T046-11/12 旁支 |
| 恒等式失败 | alignment I-10 | payload 注入键（脚本既有 exit 2） | T046-13 |
| 涨跌停未剔除 | panels I-5 | `limit_lock_excluded=False` + warning | T046-16 |

## 6. 不变式实施映射（INV-1~12）

| INV | 实施位置 | 验证 |
|---|---|---|
| 1 分项恒等 | panels I-5 breakdown | T046-7 |
| 2 合计守恒 | panels I-5 cost_by_h（表达式逐字） | T046-5 |
| 3 回退等价 | panels I-5 median 路径 | T046-5 |
| 4 分位单调 | I-5 p95≥median + √ 凸性 | T046-4 |
| 5 执行天数 | I-5 `p_sel/exec_days` | T046-1 |
| 6 spread 默认 | I-9 same 分支 | T046-11/12 |
| 7 ADV 接线 | I-3/I-12a 默认 21 | T046-14 |
| 8 降级不崩溃 | I-6 守卫 | T046-9/10 |
| 9 守卫可达 | I-10 | T046-13 |
| 10 速率完备 | I-7 三键 | T046-17 |
| 11 零依赖 | 全局 | Step 9 全量回归 |
| 12 版本一致 | I-13 八锚点 | Step 7 盘点 |

## 7. 测试策略（T046-1~17 全文）

> 红 = 旧实现失败（TypeError / KeyError / 断言不等）；全部合成数据，无 `E:\Ashare_data` 依赖。

### 7.1 `tests/test_minute_panels.py` 追加（T046-1/2/4/5/7/8/16）

```python
# ---------------------------------------------------------------- v3.14.0 P-046
def _fit_ok():
    return {"primary": "sqrt", "params": {"c": 0.5}, "identifiable": True,
            "cv_rmse": {}, "tied": ["sqrt"]}


def _port46(**kw):
    base = _panel_portfolio([0.01, -0.01] * 50)      # p_cost=0.01, sigma_port=0.02
    base.update({"p_cost_p95": 0.02, "p_cost_median": 0.01,
                 "sigma_p95": 0.02, "sigma_median": 0.02})
    base.update(kw)
    return base


def test_T046_1_execution_days_divides_p(cfg):
    """T046-1: execution_days 折算应用参与率；默认 1 逐位不变。"""
    import dataclasses
    from backtest.execution.shell.panels import build_daily_panels
    d1 = build_daily_panels(cfg, None, _port46(), impact_fit=_fit_ok())
    cfg5 = dataclasses.replace(cfg, execution_days=5)
    d5 = build_daily_panels(cfg5, None, _port46(), impact_fit=_fit_ok())
    expect = d1["cost_breakdown_bps"]["impact"] / (5 ** 0.5)   # sqrt: c·σ·√(p/5)
    assert d5["cost_breakdown_bps"]["impact"] == pytest.approx(expect)


def test_T046_2_p_support_extrapolated(cfg):
    """T046-2: 应用 p95 / 标定 p99 > 3× → extrapolated + warning（不改数）。"""
    from backtest.execution.shell.panels import build_daily_panels
    samples = {"p": np.full(20, 0.01), "impact": np.linspace(0.001, 0.002, 20),
               "sigma": np.full(20, 0.02)}
    daily = build_daily_panels(cfg, None, _port46(p_cost_p95=0.05),
                               impact_fit=_fit_ok(), impact_samples=samples)
    ps = daily["p_support"]
    assert ps["p99"] == pytest.approx(0.01)
    assert ps["ratio"] == pytest.approx(5.0)
    assert ps["extrapolated"] is True
    assert any("p_support_extrapolated" in w
               for w in daily["evidence_warnings"])
    daily2 = build_daily_panels(cfg, None, _port46(), impact_fit=_fit_ok(),
                                impact_samples=samples)
    assert daily2["p_support"]["extrapolated"] is False   # 0.02/0.01=2 ≤ 3


def test_T046_4_p95_above_median(cfg):
    """T046-4: 重尾下 p95 成本 > median 成本（同 h）。"""
    from backtest.execution.shell.panels import build_daily_panels
    daily = build_daily_panels(cfg, None, _port46(), impact_fit=_fit_ok())
    for h in (5, 10, 20):
        assert daily["cost_by_h"][h] > daily["cost_by_h_median"][h]


def test_T046_5_median_fallback_bitwise(cfg):
    """T046-5: median 回退与旧公式逐位一致（INV-3）。"""
    import dataclasses
    from backtest.execution.shell.panels import build_daily_panels
    cfgm = dataclasses.replace(cfg, cost_quantile="median")
    daily = build_daily_panels(cfgm, None, _port46(), impact_fit=_fit_ok())
    # 旧公式：impact = 0.5·0.02·√0.01·1e4 = 10 bps；cost(20)=(1)·1e10·0.2·2·20/1e4
    assert daily["cost_by_h"][20] == pytest.approx(8e6)
    assert daily["cost_by_h"] == daily["cost_by_h_median"]   # p95=median 输入退化
    with pytest.raises(ValueError):
        build_daily_panels(dataclasses.replace(cfg, cost_quantile="p99"),
                           None, _port46(), impact_fit=_fit_ok())


def test_T046_7_breakdown_identity(cfg):
    """T046-7: 五分项齐全；分项和 == FEE_BPS（INV-1）；stamp 等价对称。"""
    from backtest.execution.shell.panels import (COMMISSION_BPS, FEE_BPS,
                                                 STAMP_BPS, TRANSFER_BPS,
                                                 build_daily_panels)
    daily = build_daily_panels(cfg, None, _port46(), impact_fit=_fit_ok())
    bd = daily["cost_breakdown_bps"]
    assert set(bd) == {"commission", "stamp_symmetric", "transfer",
                       "spread_buffer", "impact"}
    assert bd["stamp_symmetric"] == pytest.approx(STAMP_BPS / 2.0)
    total = (bd["commission"] + bd["stamp_symmetric"] + bd["transfer"]
             + bd["spread_buffer"])
    assert total == pytest.approx(FEE_BPS)
    assert (COMMISSION_BPS, STAMP_BPS, TRANSFER_BPS) == (2.5, 5.0, 0.1)


def test_T046_8_spread_disclosed(cfg):
    """T046-8: 价差显式排除；残差缓冲 4.9；cost_per_side = FEE_BPS+impact。"""
    from backtest.execution.shell.panels import FEE_BPS, build_daily_panels
    daily = build_daily_panels(cfg, None, _port46(), impact_fit=_fit_ok())
    assert daily["spread_included"] is False
    assert daily["cost_breakdown_bps"]["spread_buffer"] == pytest.approx(4.9)
    assert daily["cost_per_side_bps"] == pytest.approx(
        FEE_BPS + daily["cost_breakdown_bps"]["impact"])


def test_T046_16_limit_lock_disclosed(cfg):
    """T046-16: 涨跌停未剔除显式披露（N-2）。"""
    from backtest.execution.shell.panels import build_daily_panels
    daily = build_daily_panels(cfg, None, _port46(), impact_fit=_fit_ok())
    assert daily["limit_lock_excluded"] is False
    assert "limit_lock_not_excluded" in daily["evidence_warnings"]
```

### 7.2 `tests/test_execution_capacity.py` 追加（T046-3/6/9/10/14/17）

```python
# ---------------------------------------------------------------- v3.14.0 P-046
def test_T046_3_daily_sigma_intraday_only():
    """T046-3: daily_sigma 对隔夜跳空不敏感；同输入同值（F-5）。"""
    from backtest.execution.shell.panels import daily_sigma
    idx = pd.date_range("2023-01-02", periods=40, freq="B")
    ret = np.tile(np.array([0.01, -0.005, 0.02, 0.0, -0.01]), 8)
    open_ = pd.DataFrame(np.linspace(10.0, 12.0, 40)[:, None],
                         index=idx)
    close = open_ * (1.0 + ret[:, None])
    sig = daily_sigma(close, open_)
    expect = float(np.std(ret[-21:], ddof=1))
    assert float(sig.iloc[-1, 0]) == pytest.approx(expect)   # 同值锚定
    gap = daily_sigma(close * 2.0, open_ * 2.0)              # 整体跳空：日内比率不变
    assert np.allclose(sig.to_numpy(dtype=float),
                       gap.to_numpy(dtype=float), equal_nan=True)
    cc = close.pct_change().rolling(21, min_periods=10).std()  # close-to-close 对照
    assert float(cc.iloc[-1, 0]) != pytest.approx(expect)


def test_T046_6_saturation_flags(cfg):
    """T046-6: p>1 成本饱和但标记；regime p95>1 → capacity_constrained。"""
    from backtest.execution.shell.panels import build_daily_panels
    from backtest.execution.shell.runner import run_calibration
    daily = build_daily_panels(cfg, None, _port46b(p_cost_p95=2.0),
                               impact_fit=_fit_ok46())
    d1 = build_daily_panels(cfg, None, _port46b(p_cost_p95=1.0),
                            impact_fit=_fit_ok46())
    assert daily["cost_saturated"] is True
    assert (daily["cost_breakdown_bps"]["impact"]
            == d1["cost_breakdown_bps"]["impact"])           # √ 截断后同值
    panels = _panels()
    panels["regime_p95"] = {"calm": 1.5, "vol": 0.8}
    out = run_calibration(cfg, panels=panels)
    assert out["capacity"]["capacity_constrained"] is True
    out2 = run_calibration(cfg, panels=_panels())
    assert out2["capacity"]["capacity_constrained"] is False


def _fit_ok46():
    return {"primary": "sqrt", "params": {"c": 0.5}, "identifiable": True,
            "cv_rmse": {}, "tied": ["sqrt"]}


def _port46b(**kw):
    base = {"aum_ref": 1e10,
            "excess_m": pd.Series([0.01, 0.02, 0.015]),
            "excess_d": pd.Series([0.01, -0.01] * 50),
            "turnover_m": pd.Series([0.2, 0.2, 0.2]),
            "p_cost_p95": 0.02, "p_cost_median": 0.01,
            "sigma_p95": 0.02, "sigma_median": 0.02}
    base.update(kw)
    return base


def test_T046_9_empty_samples_degrade(cfg):
    """T046-9: 空 impact_samples → 不抛错（E-6；F-2 断言键）。"""
    from backtest.execution.shell.runner import run_calibration
    panels = _panels()
    panels["impact_samples"] = {"p": np.array([]), "impact": np.array([]),
                                "sigma": np.array([])}
    out = run_calibration(cfg, panels=panels)                # 旧实现抛 ValueError
    assert out["c"]["c_default"] == 0.5
    assert any("impact_samples 不可用" in w
               for w in out["evidence_warnings"])


def test_T046_10_constant_samples_degrade(cfg):
    """T046-10: 常数冲击 → 同 T046-9（ptp==0 判定）。"""
    from backtest.execution.shell.runner import run_calibration
    panels = _panels()
    n = 20
    panels["impact_samples"] = {"p": np.linspace(0.001, 0.05, n),
                                "impact": np.full(n, 0.01),
                                "sigma": np.full(n, 0.02)}
    out = run_calibration(cfg, panels=panels)
    assert out["c"]["c_default"] == 0.5
    assert any("impact_samples 不可用" in w
               for w in out["evidence_warnings"])


def test_T046_14_rolling_adv_wiring():
    """T046-14: rolling_adv 窗口生效；默认 21 与旧表达式逐位一致（INV-7）。"""
    from backtest.execution.shell.panels import rolling_adv
    idx = pd.date_range("2023-01-02", periods=30, freq="B")
    amount = pd.DataFrame(np.linspace(1e8, 2e8, 30)[:, None].repeat(2, 1),
                          index=idx)
    a10 = rolling_adv(amount, window=10)
    a21 = rolling_adv(amount, window=21)
    assert not np.allclose(a10.to_numpy(dtype=float),
                           a21.to_numpy(dtype=float), equal_nan=True)
    legacy = amount.where(amount > 0).rolling(21, min_periods=10).mean()
    assert np.allclose(a21.to_numpy(dtype=float),
                       legacy.to_numpy(dtype=float), equal_nan=True)


def test_T046_17_trigger_unavailable_split(cfg):
    """T046-17: 三分速率分离且和 == 1（N-4；F-3）。"""
    from backtest.execution.shell.runner import run_calibration
    panels = _panels()
    panels["notional"] = np.array([1e9, 6e9, np.nan])   # raw=[1, 6, nan]
    panels["adv"] = np.array([1e10, 1e10, 1e10])        # p_cap=0.10 → /1e9
    out = run_calibration(cfg, panels=panels)
    ex = out["decay"]["execution"]
    assert ex["trigger_rate"] == pytest.approx(1.0 / 3.0)      # 6 > d_max=5
    assert ex["unavailable_rate"] == pytest.approx(1.0 / 3.0)
    assert ex["valid_rate"] == pytest.approx(1.0 / 3.0)
    assert (ex["trigger_rate"] + ex["unavailable_rate"]
            + ex["valid_rate"]) == pytest.approx(1.0)
```

### 7.3 `tests/test_execution_spread.py` 追加（T046-11/12）

```python
# ---------------------------------------------------------------- v3.14.0 P-046
def test_T046_11_cs_align_same_lagged():
    """T046-11: same 逐位不变；lagged 不含 t+1 且 out[0]=NaN（D7）。

    用 _bounce_ohlc（常数买卖价差）而非 _ohlc：后者 CS 可能被 max(·,0)
    压成 0，导致「t+1 敏感」断言不稳（Step 6 G-3）。
    """
    from backtest.execution.core.spread import CorwinSchultz
    high, low, close = _bounce_ohlc(n=120)
    est = CorwinSchultz()
    same = est.estimate(high, low, close, align="same")
    assert np.array_equal(same, est.estimate(high, low, close))   # 默认即 same
    lagged = est.estimate(high, low, close, align="lagged")
    assert np.isnan(lagged[0])
    h2 = high.copy()
    h2[2] *= 1.2                                          # t=2 是 out[1] 的 t+1
    same2 = est.estimate(h2, low, close, align="same")
    lag2 = est.estimate(h2, low, close, align="lagged")
    assert not np.isclose(same2[1], same[1])              # same 含 t+1（现状锁定）
    assert lag2[1] == lagged[1]                           # lagged 不含 t+1
    with pytest.raises(ValueError):
        est.estimate(high, low, close, align="middle")


def test_T046_12_ar_align_lagged():
    """T046-12: AR lagged = vals 右移一位；out[0]=NaN；非法 align 抛错。"""
    from backtest.execution.core.spread import AbdiRanaldo
    high, low, close = _bounce_ohlc()
    est = AbdiRanaldo()
    same = est.estimate(high, low, close)
    lagged = est.estimate(high, low, close, align="lagged")
    assert np.isnan(lagged[0])
    assert np.array_equal(lagged[1:], same[:-1])
    with pytest.raises(ValueError):
        est.estimate(high, low, close, align="middle")
```

### 7.4 `tests/test_data_alignment.py` 追加（T046-13）

```python
# ---------------------------------------------------------------- v3.14.0 P-046
def test_T046_13_identity_guard_injected():
    """T046-13: _apply_identity_guard 注入/不注入；audit_alignment 已接线。"""
    from pathlib import Path
    from backtest.execution.shell import alignment as al
    good = {"A_matched": 3, "C": 0, "D": 3, "minute_only": 1,
            "A_full": 4, "daily_matched": 10, "daily_full": 14, "minute": 8}
    clean = al._apply_identity_guard({"identity": {}}, good)
    assert "alignment_identity_failed" not in clean
    bad = al._apply_identity_guard({"identity": {}}, dict(good, daily_matched=11))
    assert bad["alignment_identity_failed"] is True
    src = Path(al.__file__).read_text(encoding="utf-8")
    assert "payload = _apply_identity_guard(payload, totals)" in src
    assert "payload[\"alignment_identity_failed\"] = True" in src   # 死代码已除
```

### 7.5 `tests/test_execution_decay.py` 追加（T046-15）

```python
# ---------------------------------------------------------------- v3.14.0 P-046
def test_T046_15_net_horizons_disclosed(cfg):
    """T046-15: decay 含 net_horizons/cost_horizons；md 含覆盖期与成本口径。"""
    from backtest.execution.shell.report import render_markdown
    from backtest.execution.shell.runner import run_calibration
    panels = {"regime_p95": {}, "aum_ref": 1e10, "cap": 0.10,
              "cost_by_h": {5: 1e6, 10: 2e6, 20: 4e6},
              "alpha0": 0.002, "rho_series": [0.01, 0.02, 0.015],
              "p_cost": 0.01, "sigma_port": 0.02,
              "cost_quantile": "p95",
              "impact_samples": None}
    out = run_calibration(cfg, panels=panels)
    assert out["decay"]["net_horizons"] == [5, 10, 20]
    assert out["decay"]["cost_horizons"] == [5, 10, 20]
    # report 的持有期块仅在 decay 同时含 cost_by_h + alpha0 时渲染（G-1）：
    # 生产路径由 attach_panel_meta 注入（脚本 L440-441），runner 结果需显式补齐
    payload = dict(out)
    payload["decay"] = dict(out["decay"],
                            cost_by_h={5: 1e6, 10: 2e6, 20: 4e6},
                            alpha0=0.002, cost_quantile="p95")
    md = render_markdown(payload)
    assert "覆盖持有期" in md
    assert "成本口径" in md and "p95" in md
```

## 8. 实施步骤与回退点

| 步 | 文件 | 内容 | 回退点 |
|---|---|---|---|
| 1 | config.py | I-1 两字段 | 删字段即回退（config_hash 变化可接受） |
| 2 | panels.py | I-2 常量 + I-3 纯函数 + I-4 `_predict_bps` | 纯追加，零风险 |
| 3 | panels.py | I-5 成本装配改造 | 旧段 L780-829 整体还原 |
| 4 | runner.py | I-6 守卫 + I-7 三分 + I-8 覆盖键 | 三段独立，逐段还原 |
| 5 | spread.py / alignment.py | I-9 / I-10 | same 默认零数值变更；I-10 删死代码 |
| 6 | report.py + 脚本 | I-11 + I-12a-d | md 两行 / 脚本四处独立 |
| 7 | tests 五文件 | T046-1~17 追加 | 追加型，删块即回退 |
| 8 | 八锚点 + CHANGELOG | 3.14.0 + before/after 表 | git revert 单提交 |

**低效排除**：`_predict_bps` 消除 predict 段两份重复；`p_support` 现算 O(n)（`np.percentile` 单次三调用）；`masked/raw` 向量化一次完成，无循环；`_pick` 仅 O(1) 字典访问。无 I/O 新增、无 O(n²)。

## 9. 幻觉抑制自查（Step 5，PASS_WITH_NOTES 4×P3）

- [x] 零新依赖；无虚构库/函数（`np.percentile`/`rolling`/`errstate` 均既有用法）
- [x] 接口签名与 DESIGN §4 对齐（`daily_sigma`/`rolling_adv`/`_apply_identity_guard`/`align`）；`build_daily_panels` 签名扩展见 SN-3
- [x] 每模块对应 DESIGN §3.2 一行；测试对应 DESIGN §12 逐例
- [x] 低效排除表如上

| # | 级别 | 备注 | 处置 |
|---|---|---|---|
| SN-1 | P3 | INV-3 浮点逐位：成本公式重排（base 提取）可能引入 1ulp 差 | **实施裁决：保留旧表达式逐字**（§3.5 已写明），T046-5 以 `approx(8e6)`+旧值对照双保险 |
| SN-2 | P3 | T046-17 依赖 `cfg.p_cap=0.10`（fixture 默认）；`panels["cap"]` 与 `cfg.p_cap` 语义分离（容量 fn 用前者，exec 用后者） | 断言按 `cfg.p_cap` 计算并注释 |
| SN-3 | P3 | `build_daily_panels(+impact_samples=None)` 签名扩展，DESIGN §4.3 未列 | 待 Step 6 裁决是否回填 DESIGN §4.3 |
| SN-4 | P3 | `render_markdown` 读 `decay["cost_quantile"]`；`--no-minute` 路径 `daily_panels` 缺该键 → md 显示 "-" | Step 6 G-2 收敛：由 runner I-8 写 `decay_out["cost_quantile"]`（不依赖 attach）；I-12d setdefault 保留为冗余兜底 |

### 9.1 Step 6 异构复核记录（2026-12-06，DeepSeek-V4.1-Flash）

- **异构声明**：Step 5 实施蓝图 GLM-5.3-Flash → 本步复核 DeepSeek-V4.1-Flash（RULE-5 成立）。
- **复核方法**：① 逐条回读锚点（config L18-40、panels L33/L691/L780-829/L806-816、runner L508/L625-730、alignment L78-89/L207-235、report L158-177、spread、脚本 L87-136/L384-387/L400-401/L411-441/L816-828）；② 5 个测试文件既有 fixture/helper 实读（`cfg`、`_panels`、`_panel_portfolio`、`_ohlc`、`_bounce_ohlc`、`_identity_failed` 口径）；③ T046-1~17 逐例算术复算与红态复核；④ INV-1~12 可测性复核；⑤ 费率/分位/掩码语义复核。

#### 9.1.1 发现与处置（0×P1 / 2×P2 / 4×P3，全部就地修复）

| # | 级别 | 发现 | 处置 |
|---|---|---|---|
| G-1 | **P2** | T046-15 的 md 断言不可达：`render_markdown` 仅在 `decay` 同时含 `cost_by_h` + `alpha0` 时渲染持有期块（[report.py L158-177](../../backtest/execution/shell/report.py#L158-L177)），runner 结果里这两键由脚本 `attach_panel_meta` 注入，测试直调 `run_calibration` 必无 → 无论实现与否该断言恒红 | 测试改为构造 `payload = {**out, "decay": {**decay, cost_by_h, alpha0, cost_quantile}}` 再渲染 |
| G-2 | **P2** | I-8 未向 `decay` 写 `cost_quantile`，md「成本口径: p95」断言必失败（原依赖 I-12d setdefault，但 `--no-minute`/测试路径不经 attach） | I-8 增 `decay_out["cost_quantile"] = panels.get("cost_quantile")`；SN-4 同步更新 |
| G-3 | P3 | T046-11 用 `_ohlc(60)`：随机宽度下 CS 可能被 `max(·,0)` 压成 0，`same2[1] != same[1]` 断言不稳 | 改用 `_bounce_ohlc(n=120)`（常数正价差）+ `not np.isclose` |
| G-4 | P3 | I-6 守卫只校验 p/impact 长度，`sigma` 空数组会在后续 `cross_val_rmse` 抛 IndexError（非 ValueError，except 兜不住） | 守卫增加 `sigma_arr.size == p_arr.size`；try 内改用预转 `sigma_arr` |
| G-5 | P3 | I-5 的 `p_support.ratio` 用 `p_sel`，与 DESIGN §4.3「ratio = p_sel/p99」在 `exec_days>1` 时与成本口径不一致（成本用 `p_exec`） | ratio 改用 `p_exec`（默认 1 时与 DESIGN 等价），DESIGN §4.3 补注 |
| G-6 | P3 | T046-15 `net_horizons` 断言依赖 `alpha0` + `cost_by_h` 同给（测试已给），但 md 块还需 `decay.alpha0`——与 G-1 同一根因，已在断言注释写明 | 随 G-1 修复，无额外改动 |

#### 9.1.2 核验通过项

- **算术复核**：T046-5 `cost(20)=(20/20)·1e10·0.2·2·20/1e4=8e6` ✓；T046-1 `impact(p/5)=impact(p)/√5` ✓（`SqrtImpact.predict=c·σ·√p`，[impact.py L71-76](../../backtest/execution/core/impact.py#L71-L76)）；T046-4 14.14 > 10 bps ✓；T046-6 `_clip_p` 到 1.0 后同值 ✓（[impact.py L62-63](../../backtest/execution/core/impact.py#L62-L63)）；T046-17 `raw=[1,6,nan]`（`p_cap=0.10`、`d_max=5`）→ 三分各 1/3 ✓（[config.py L34-35](../../backtest/execution/config.py#L34-L35)）。
- **fixture 实读**：`_identity_failed` 口径与 T046-13 的 `good` 六键完全自洽（residual_matched=3+0−1−(10−8)=0；residual_full=4+0+3−1−(14−8)=0）✓（[alignment.py L83-89](../../backtest/execution/shell/alignment.py#L83-L89)）；`regime_capacity({})`/`average_capacity([])` 空输入均有兜底 → T046-15 不 KeyError ✓；`run_calibration(cfg, capacity_fn=None, breakeven_fn=None, panels=None)` 签名与测试调用一致 ✓（[runner.py L508](../../backtest/execution/shell/runner.py#L508)）。
- **语义复核**：`execution_days()` 对 `notional<=0` 返 NaN（[decay.py L65-78](../../backtest/execution/core/decay.py#L65-L78)）→ F-3 三分修正成立（`notional=0` 旧计 trigger、新归 valid）；`_panel_portfolio` 只有 `p_cost`/`sigma_port` → F-4 回退链必要 ✓；D2 换算式 `adj_price/(open_raw·adj) ≡ close/open` 与脚本 L89/L136 实读一致 ✓；`build_daily_panels(cfg, market, portfolio, impact_fit=...)` 第二参 `daily` 确未消费（[panels.py L691](../../backtest/execution/shell/panels.py#L691)）→ `impact_samples` 注入设计成立 ✓。
- **映射/覆盖**：I-1~I-12 ↔ D1-D14 全覆盖；T046-1~17 ↔ DESIGN §12 逐例一致；INV-1~12 均有对应测试或步骤门禁。

#### 9.1.3 结论

**PASS_WITH_FIXES**（0×P1 / 2×P2 / 4×P3，全部就地修复）→ **IMPLEMENTATION v1.1 verified**。可进入 Step 7（CHECKLIST）。

### 9.2 Step 8 复核回填（2026-12-06，DeepSeek-V4.1-Flash）

| # | 级别 | 发现 | 处置 |
|---|---|---|---|
| H-1 | P2 | DESIGN §7 要求「价差未接入 → 报告脚注」，I-11 仅实现覆盖期/成本口径两行，披露缺失 | I-11 增第三行「价差分项: 未接入（spread_buffer 为 FEE_BPS 残差）」；v1.2 |
| H-3 | P3 | 调用点数事实错误（「12 处」实为 11：脚本 1 + 测试 10） | §4 兼容性表已修正 |

→ **IMPLEMENTATION v1.2 verified**（仅 I-11 与勘误，I-1~I-12 其余不变）。

### 9.3 Step 9 实施回填（2026-12-06）

- **落地差异（相对 §3 蓝图）**：
  1. `CorwinSchultz` lagged 赋值为 `out[1:] = spread`（蓝图写 `spread[:-1]`，长度 n−1 对 n−1 切片会广播失败；语义 `out[t]=spread[t-1]` 不变）。
  2. `cost_saturated` 判定改用 `p_exec=p_sel/execution_days`（模型按折算后参与率截断；默认 1 时与 §3 的 `p_sel` 等价）。
  3. runner CV `ValueError` 捕获后置 `cv={}`，并给 `select_models` 空字典分支（`primary=None`），避免二次异常。
- **测试适配**：脚本 2 处 monkeypatch `lambda root: ...` → `lambda root, adv_window=21: ...`（I-12a 签名扩展）。
- **读数**：17F → 17P；5 文件 133 passed；八锚点 8/8 = 3.14.0；全量回归见 CHECKLIST §13.2。
- **V-57 真实数据（2026-12-06 补）**：分钟层实存于 `E:\Level 1 Data`；旧树 `418952b` / 新 median / 新 p95 三臂——`cost_by_h`（h=20）3,891,383.10 → 3,895,807.25 → 20,996,114.96；median 回退在输入对齐（旧 σ）后与归档 `out/capacity_calibration.json` 逐位一致；详见 CHECKLIST §13.4。

## 10. 红态推演摘要

17 例红态路径：T046-1/2/4/5/7/8/16（旧版无新键 → KeyError / `dataclasses.replace` 未知字段 TypeError）；T046-3/14（无纯函数 → ImportError）；T046-6/17（无标记键 KeyError / 旧 trigger_rate 数值不等）；T046-9/10（旧实现 `ValueError` 未捕获 → 测试 error）；T046-11/12（旧签名无 `align` → TypeError）；T046-13（无 `_apply_identity_guard` → AttributeError）；T046-15（旧 decay 无覆盖键 → KeyError）。全部不依赖真实数据。

---

**Review 签字**: DeepSeek-V4.1-Flash（Step 6 异构复核 PASS_WITH_FIXES，0×P1/2×P2/4×P3） 日期: 2026-12-06
