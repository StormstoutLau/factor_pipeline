# 设计文档：P-046 execution 容量/成本口径一致性

---
id: p046-execution-capacity-caliber-DESIGN
type: design
version: 1.1
status: verified
date: 2026-12-05
depends: [p046-execution-capacity-caliber-RESEARCH]
upstream: null
---

> **Feature**: 收口 `backtest/execution` 容量与成本口径的 8 项缺陷（E-1~E-8）与 4 项残余观察（N-1~N-4）：统一参与率/波动尺度、成本分位与分项、样本降级与守卫接线，并显式裁决默认读数变更与版本位。
> **创建日期**: 2026-12-05
> **状态**: **verified**（Step 3 自查 PASS_WITH_NOTES 6×P3；Step 4 异构复核 **PASS_WITH_FIXES**：0×P1/0×P2/6×P3 就地修复，记录 §9.5）
> **Spec 步骤**: Step 3-4
> **基于调研**: [RESEARCH.md](./RESEARCH.md)（v1.1 verified）

---

## 1. 设计目标

1. **口径同源**：标定与应用的参与率期限、波动定义一致；成本与容量在分位口径上对称（E-1/E-2/E-3）。
2. **可审计**：成本拆成可核对的费率分项，合计与既有 `cost_by_h` 逐位恒等（E-5）。
3. **不崩溃、不静默**：空/常数样本降级为 `unavailable`；守卫可达；死配置接线（E-6/E-8/N-1）。
4. **零发散披露**：`p>1`、涨跌停未剔除、net 覆盖不全、触发率混口径，均以显式键/警告呈现（E-4/E-7/N-2/N-3/N-4）。

## 2. 设计依据

### 2.1 调研结论 → 设计决策

| 调研发现 | 设计决策 | 引用 |
|---|---|---|
| E-1 标定日频 p、应用月频 p，支撑域外推 | **D1**：新增 `execution_days`（默认 1）+ 标定 `p_support` 分位 + `p_support_extrapolated`（比值 >3× 判定）；不静默改数 | RESEARCH §3.1 / §6.4 U-1 |
| E-2 标定 σ 日内 vs 应用 21 日含隔夜 | **D2**：应用侧 σ 改「日内 close/open−1 的 21 日 std」，与标定 `ret_day` 同源 | RESEARCH §3.2 / §6.4 U-2 |
| E-3 成本 median 点、容量 p95 | **D3**：成本默认 p95（p 与 σ 同步），保留 `cost_by_h_median` 参考；`cost_quantile` 可回退 | RESEARCH §3.3 / §6.4 U-3 |
| E-4 成本截断、容量不截断 | **D4**：`cost_saturated`（原始 p>1）+ `capacity_constrained`（regime p95>1）；模型域截断保留 | RESEARCH §3.4 / §6.4 U-4 |
| E-5 分项缺失、CS/AR 零消费 | **D5**：`cost_breakdown_bps` 五分项 + 合计恒等 `FEE_BPS`；价差以**残差缓冲**显式披露，CS/AR 不接入（另立项） | RESEARCH §3.5 / §6.4 U-5 |
| E-6 空/常数样本崩溃 | **D6**：runner 侧 `p.size>=3 且 ptp>0` 守卫 + CV 异常捕获 → 降级不抛错 | RESEARCH §3.6 / §6.4 U-6 |
| E-7 CS/AR 按日对齐含 t+1 | **D7**：新增 `align` 参数（`same` 默认 / `lagged`），默认零数值变更 + docstring 披露 | RESEARCH §3.7 / §6.4 U-7 |
| E-8 守卫不可达 + `payload` 未定义 | **D8**：抽 `_apply_identity_guard(payload, totals)`，`return` 前调用 | RESEARCH §3.8 / §6.4 U-8 |
| N-1 `adv_window_days` 死配置 | **D9**：接线到脚本 ADV 滚动窗（默认 21，零数值变更） | RESEARCH §3.9 |
| N-2 涨跌停未剔除 | **D10**：本批不剔除，输出 `limit_lock_excluded=False` + warning | RESEARCH §3.10 |
| N-3 net(h) 覆盖不全 | **D11**：`net_horizons`/`cost_horizons` + 报告标注 | RESEARCH §3.11 |
| N-4 触发率混入不可用 | **D12**：`trigger_rate` 改「容量超限率」，新增 `unavailable_rate` | RESEARCH §3.12 |
| 版本位裁决 | **D13**：**3.14.0（minor）**；CHANGELOG 列 before/after 与回退方式 | RESEARCH §4.3 / §6.4 U-9 |
| 费率权威源 | **D14**：`COMMISSION_BPS=2.5` / `STAMP_BPS=5.0`（单边卖出）/ `TRANSFER_BPS=0.1`（双边）/ 残差缓冲 | RESEARCH §3.5（R-4） |

### 2.2 相关 ADR

| ADR | 决策 | 对本设计的影响 |
|---|---|---|
| （无直接相关 ADR） | — | 沿用 DC1 文档契约；默认变更的版本位沿用 P-044（v3.12.0）先例 |

### 2.3 职责边界

- **职责内**：`backtest/execution`（panels / runner / spread / alignment / config / report）与 `scripts/verify_capacity_impact.py` 的口径、分项、披露、降级。
- **职责外**：因子收益与成交时点口径（P-044，已 done）；工程基线/CI（P-042）；真实数据运行时与内存基线（P-047）；**新建日频价差面板并接入成本**（需独立批次，含 CS/AR 月度聚合与有效性检验）；涨跌停剔除的样本构造（N-2 本批仅披露）；**脚本独立容量路径**（`verify_capacity_impact.py` L860 起的自有 `FEE_BPS=10` 成本模型，Step 4 F-6 划出，本批不改）。

## 3. 架构设计

### 3.1 落点总览

```
scripts/verify_capacity_impact.py            backtest/execution/
  build_panels(root, adv_window)  ──ADV/σ──▶  shell/panels.py
    p_all → p_cost_p95 / p_cost_median         build_daily_panels:
    sigma_v → sigma_p95 / sigma_median           ├─ _impact_value(p, sigma)
  build_portfolio_panels                       ├─ cost_breakdown_bps
    turnover_m / regime_p95 /                 └─ cost_by_h / cost_by_h_median
    window_capacity / sig_m
                                             shell/runner.py
                                               ├─ 样本守卫（D6）
                                               ├─ trigger/unavailable（D12）
                                               └─ net_horizons（D11）
                                             core/spread.py（D7 align）
                                             shell/alignment.py（D8 守卫）
                                             shell/report.py（D11 标注）
                                             config.py（D1/D3 字段）
```

### 3.2 模块划分

| 模块 | 职责 | 输入 | 输出 | 依赖 |
|---|---|---|---|---|
| `config.py` | 新增 `execution_days`、`cost_quantile`；`adv_window_days` 转为生效配置 | — | frozen dataclass | 无 |
| `panels.py` | 成本装配、分项、分位选择、支撑域标记；新增 `daily_sigma` / `rolling_adv` 纯函数 | `portfolio` 字典 + `impact_fit` | `cost_by_h` / `cost_by_h_median` / `cost_breakdown_bps` / 标记键 | `impact.py`、`decay.py` |
| `runner.py` | 样本守卫、CV 降级、触发率拆分、net 覆盖键 | `panels` | `result` 新键 | `impact.py`、`decay.py` |
| `spread.py` | `align` 参数与 as-of 文档化 | high/low/close | 同形数组 | numpy |
| `alignment.py` | 恒等式守卫前置接线 | totals | payload 含 `alignment_identity_failed` | 无 |
| `report.py` | net 覆盖期标注 | decay | md 行 | 无 |
| `scripts/verify_capacity_impact.py` | ADV 窗接线、σ 改日内、p/σ 双分位输出 | 日频面板 | `portfolio` 新键 | `panels.rolling_adv` / `panels.daily_sigma` |

### 3.3 数据流

1. **日频层**：`build_panels(root, adv_window)` 产出 `amt_m`（ADV）、`sig_m`（D2 改日内）、`p_all`→`p_cost_p95`/`p_cost_median`，经 `build_portfolio_panels` 汇入 `portfolio`。
2. **分钟层**：`MinutePanelBuilder.build()` 产出 `impact_samples`（p/impact/sigma，日频粒度）；标定支撑分位 p50/p95/p99 由 `build_daily_panels` 从 `impact_samples["p"]` **直接现算**（Step 4 F-1：不在 builder 侧新增 meta 键，避免双处口径分叉）。
3. **成本装配**：`build_daily_panels(cfg, daily, portfolio, impact_fit)` 按 `cfg.cost_quantile` 选输入 → 计算 `impact_bps` 与 `impact_bps_median` → 分项 → `cost_by_h` / `cost_by_h_median`。
4. **编排**：`run_calibration` 守卫样本 → 拟合/选型 → 容量/触发率 → net(h) 覆盖键。

### 3.4 控制流

- 标定：`--calibrate` → builder（分钟层）→ `run_calibration`（D6 守卫）→ `build_daily_panels`（D3/D5）→ report。
- 容量：脚本独立路径 → `build_portfolio_panels`（D1/D2/D12 输入）→ 打印/JSON。
- 对齐审计：`--alignment-audit` → `audit_alignment`（D8 守卫前置）→ `write_alignment_report`。

## 4. 接口定义

### 4.1 `CalibrationConfig` 新增字段

```python
execution_days: int = 1          # D1：参与率折算的执行天数（1 = 单日成交）
cost_quantile: str = "p95"       # D3：p95 | median（median = 旧口径回退）
```

约束：`execution_days >= 1`、`cost_quantile in {"p95","median"}`，非法值在 `build_daily_panels` 入口抛 `ValueError`（不改 frozen dataclass 语义）。

### 4.2 `build_panels(root, adv_window=21)` 与 `build_portfolio_panels`

```python
def build_panels(root, adv_window=21):
    """adv_window 由 CalibrationConfig.adv_window_days 传入（D9）。"""
    ...
    amt_daily = amount.where(amount > 0).rolling(
        int(adv_window), min_periods=max(1, int(adv_window) // 2)).mean()
    sig_daily = daily_sigma(adj_price, open_adj, window=21)   # D2
    ...
```

`build_portfolio_panels` 返回新增键：

| 键 | 语义 |
|---|---|
| `p_cost_p95` | 月度参与率截面 p95（容量同源；未截断） |
| `p_cost_median` | 月度参与率截面 median（旧口径） |
| `sigma_p95` / `sigma_median` | `sig_m` 分位（与 p 同步） |
| `limit_lock_excluded` | 常量 `False`（D10 披露） |

保留 `p_cost`（= median）与 `sigma_port`（= median）作向后兼容回退。

### 4.3 `build_daily_panels` 成本装配（伪代码）

```python
q = cfg.cost_quantile                      # "p95" | "median"
p_sel = portfolio.get("p_cost_p95" if q == "p95" else "p_cost_median")
s_sel = portfolio.get("sigma_p95" if q == "p95" else "sigma_median")
p_med = portfolio.get("p_cost_median")
s_med = portfolio.get("sigma_median")

impact_bps = _impact_value(impact_fit, p_sel / cfg.execution_days, s_sel)
impact_bps_median = _impact_value(impact_fit, p_med / cfg.execution_days, s_med)

breakdown = {
    "commission": COMMISSION_BPS,        # 2.5 /边
    "stamp_symmetric": STAMP_BPS / 2.0,  # 5.0 单边卖出 → 等价 2.5/边
    "transfer": TRANSFER_BPS,            # 0.1 /边
    "spread_buffer": FEE_BPS - (COMMISSION_BPS + STAMP_BPS / 2.0
                                + TRANSFER_BPS),   # 4.9 残差（价差未建模）
    "impact": impact_bps,
}
cost_by_h[h] = (20.0 / h) * aum_ref * turnover_m * 2.0 \
               * (FEE_BPS + impact_bps) / 1e4
cost_by_h_median[h] = (20.0 / h) * aum_ref * turnover_m * 2.0 \
               * (FEE_BPS + impact_bps_median) / 1e4
```

输出新增键：`cost_breakdown_bps`、`cost_per_side_bps`（= FEE_BPS + impact）、`cost_by_h_median`、`cost_quantile`、`cost_saturated`（`p_sel > 1.0`）、`p_support`（`p50`/`p95`/`p99`/`ratio`/`extrapolated`；`ratio = p_exec / 标定 p99`，其中 `p_exec = p_sel / execution_days`（默认 1 时等于 `p_sel`，Step 6 G-5 与成本口径统一），>3 判 `extrapolated`；样本 <3 时分位置 None 且不判外推）、`spread_included=False`。

读键回退链（Step 4 F-4）：`p_cost_median` 缺失 → 回退 `p_cost`；`sigma_median` 缺失 → 回退 `sigma_port`；均缺失 → 常数回退 `0.01`/`0.02` + warning `cost_input_fallback`（兼容既有合成面板与旧工件，保 INV-3）。

### 4.4 `spread.py`（D7）

```python
class CorwinSchultz:
    def estimate(self, high, low, close, align="same"):
        """align="same"（默认）：out[t] 含 t+1 高低价（现状，逐位不变）。
        align="lagged"：out[t] 仅用 t-1,t；out[0]=NaN。"""
```

`AbdiRanaldo.estimate` 同签名；`lagged` 时 `out[1:] = vals[:-1]`、`out[0] = NaN`。`Amihud` 不变。

### 4.5 `alignment.audit_alignment`（D8）

```python
payload = {...}                       # 原 return 的字典
payload = _apply_identity_guard(payload, totals)
return payload

def _apply_identity_guard(payload, totals):
    """纯函数：恒等式失败时注入 alignment_identity_failed（可独立测试）。"""
    if _identity_failed(totals):
        payload["alignment_identity_failed"] = True
    return payload
```

### 4.6 `runner.run_calibration`（D6/D11/D12）

```python
samples = panels.get("impact_samples") or {}
p = np.asarray(samples.get("p", []), dtype=float)
...
if p.size >= 3 and float(np.ptp(impact)) > 0.0:
    try:
        ...  # 原拟合 + CV + 选型 + c
    except ValueError as exc:
        warnings.append("impact_fit_unavailable: %s" % exc)
else:
    warnings.append("impact_samples 不可用（n=%d），c 按默认 0.5" % p.size)

decay_out["net_horizons"] = sorted(net)
decay_out["cost_horizons"] = sorted(cost_by_h)

raw = notional / (p_cap * adv)
masked = ~isfinite(notional) | ~isfinite(adv) | (adv <= 0)   # 不可估
raw_m = np.where(masked, np.nan, raw)
exec_info["trigger_rate"]     = mean(isfinite(raw_m) & (raw_m > d_max))
exec_info["unavailable_rate"] = mean(masked)
exec_info["valid_rate"]       = mean(isfinite(raw_m) & (raw_m <= d_max))
```

掩码语义（Step 4 F-3）：`notional=0` 在旧实现落 NaN 被计入 trigger（`ok` 要求 `n>0`），新口径归 **valid**（无需成交）——属 N-4 修正本体，CHANGELOG 披露；三键之和恒为 1（INV-10）。

`capacity_constrained = any(v > 1.0 for v in regime_p95.values())` 一并写入容量段。

### 4.7 纯函数（可单测，避免真实数据）

| 函数 | 位置 | 语义 |
|---|---|---|
| `daily_sigma(price, open_, window=21)` | `panels.py` | `std(price/open_ - 1, window)`，`min_periods=window//2` |
| `rolling_adv(amount, window=21)` | `panels.py` | `amount.where(>0).rolling(window).mean()` |
| `_impact_value(impact_fit, p, sigma)` | `panels.py` | 统一 predict + 有限性 + `abs()*1e4` |
| `_apply_identity_guard(payload, totals)` | `alignment.py` | 见 4.5 |

## 5. 替代方案

### 5.1 方案 A：全改默认 + 重标定 E-1（否决）

- 描述：把标定样本改为月度换手/ADV，一次性完成 E-1~E-5。
- 优点：口径一次到位。
- 缺点：月度 `y`（冲击代理）在分钟层不可得，需新增跨月聚合与口径重定义；c 全部重估，无法与历史读数对账；真实数据未验证前属高风险假设。
- 否决理由：违反「不先验判定方向」原则；与 RESEARCH §2.3 降级链冲突。

### 5.2 方案 B：全 opt-in（否决）

- 描述：所有修正加开关，默认保持旧口径。
- 缺点：默认读数仍失真，违背本批「口径一致性」目标。
- 否决理由：RESEARCH §4.2 已裁不推荐。

### 5.3 方案 C：分类裁决 + 最小破坏（选择）

- 描述：口径错误改默认（D2/D3）、健壮性直接修（D6/D8）、其余显式披露/标记（D1/D4/D5/D7/D10/D11/D12）、配置接线（D9）。
- 优点：默认口径可信；单点改动可回退（`cost_quantile`）；无新增外部依赖。
- 缺点：默认成本读数变化，需 minor bump 与 before/after。
- 选择理由：与 RESEARCH §4.2 一致，风险与收益平衡。

### 5.4 D2 子方案（E-2 σ 同源）

| 子方案 | 内容 | 裁决 |
|---|---|---|
| **② 应用侧改日内**（选择） | `sig_m` 由 `close/open−1` 的 21 日 std 快照 | 与标定 `ret_day` 定义逐字一致；只改脚本，无 loader 手术 |
| ① 标定侧改 close-to-close（否决） | minute 层新增跨日 `ret_cc` | 需 loader/builder 跨月状态，c 全量重估；收益不抵成本 |
| ③ 双口径并列（否决为默认） | 同时输出两个 σ 与两套成本 | 报告歧义；仅在 `cost_quantile`/字段层保留参考值 |

### 5.5 D5 子方案（E-5 分项）

| 子方案 | 内容 | 裁决 |
|---|---|---|
| **A 分项 + 残差缓冲**（选择） | commission 2.5 / stamp 2.5（对称等价）/ transfer 0.1 / spread_buffer 4.9；合计 == `FEE_BPS` | 零数值漂移；分项可审计；价差缺口显式化 |
| B 显式费率替换 `FEE_BPS`（否决） | 用 5.1 bps/边 替换 10 bps/边 | 成本约降 2×，同时缺价差 → 方向性偏乐观，与「最差情形优先」冲突 |
| C CS/AR 接入价差（另立项） | 新建日频价差面板 → 月聚合 → 成本项 | 需有效性检验与面板落盘，超出本批范围 |

### 5.6 D9 子方案（N-1）

| 子方案 | 内容 | 裁决 |
|---|---|---|
| **接线**（选择） | `build_panels(root, cfg.adv_window_days)` | 默认 21 时逐位不变；`panel_hash` 不变（字段仍在 payload） |
| 删除字段（否决） | 移除配置 + `_panel_hash` 字段 | `panel_hash` 变更，破坏「同数据同 hash」对账 |

## 6. 数据结构

```python
cost_breakdown_bps = {
    "commission": 2.5,        # 佣金 /边
    "stamp_symmetric": 2.5,   # 印花税等价对称（5.0 单边卖出 ÷ 2）
    "transfer": 0.1,          # 过户费 /边
    "spread_buffer": 4.9,     # FEE_BPS 残差（价差/滑点未单独建模）
    "impact": 0.0,            # 由 impact_fit 与 p/σ 决定
}

p_support = {"p50": float, "p95": float, "p99": float,
             "ratio": float | None, "extrapolated": bool}

decay = {..., "net_horizons": [5, 10, 20], "cost_horizons": [5, 10, 20],
         "execution": {..., "trigger_rate": float, "unavailable_rate": float}}

capacity = {..., "capacity_constrained": bool}
cost = {"cost_by_h": {...}, "cost_by_h_median": {...},
        "cost_quantile": "p95", "cost_saturated": bool,
        "spread_included": False, "p_support": p_support}
```

## 7. 错误处理

| 场景 | 处理 | 用户可见 |
|---|---|---|
| `impact_samples` 空/`n<3` | 跳过拟合，`c=0.5`，不抛错 | warning `impact_samples 不可用（n=…）` |
| 冲击为常数（`ptp==0`） | 同上 | 同 warning |
| CV 全非有限 | `try/except ValueError` → `primary=None` | warning `impact_fit_unavailable: …` |
| `p_cost`/`sigma` 缺失或非正 | 沿用回退 `0.01`/`0.02` | 新增 warning `cost_input_fallback` |
| `p>1`（原始） | 成本侧截断保留 + `cost_saturated=True` | 键 + warning `cost_p_saturated` |
| 应用 p 超标定 p99 且比值 >3 | 不改数，仅标记 | `p_support_extrapolated=True` + warning |
| 价差未接入 | `spread_included=False`、`spread_buffer` 残差 | CHANGELOG + 报告脚注 |
| 恒等式失败 | payload 注入 `alignment_identity_failed` | md 顶部警示 / exit 2（脚本既有） |
| `execution_days<1` 或非法 `cost_quantile` | `ValueError`（配置边界） | 异常信息指明合法值 |
| 涨跌停未剔除 | 不改样本 | `limit_lock_excluded=False` + warning |

## 8. 不变式（Invariants）

1. **INV-1 分项恒等**：`commission + stamp_symmetric + transfer + spread_buffer == FEE_BPS`（容差 1e-12）。
2. **INV-2 合计守恒**：`cost_by_h[h] == (20/h)·aum_ref·turnover_m·2·(FEE_BPS + impact_bps)/1e4`（与改前公式逐位同形）。
3. **INV-3 回退等价**：`cost_quantile="median"` 且 `execution_days=1` 时，`cost_by_h` 与改前逐位一致（同一 `impact_fit` 下）。
4. **INV-4 分位单调**：同一输入下 `cost_by_h_median[h] <= cost_by_h[h]`（重尾时严格）。
5. **INV-5 执行天数**：`execution_days=1` → `p_exec == p_cost_*` 逐位；样本与拟合零变化。
6. **INV-6 spread 默认不变**：`align="same"` 输出与改前逐位一致；`lagged` 时 `out[0]=NaN` 且 `out[t]` 对 t+1 不敏感。
7. **INV-7 ADV 接线**：`adv_window_days=21` 时 `amt_m`、成本、容量、`panel_hash` 逐位不变（`panel_hash` payload 字段保留）。
8. **INV-8 降级不崩溃**：空/常数样本下 `run_calibration` 正常返回（不抛错），`c["c_default"]==0.5`（降级路径无 `c_effective` 键，Step 4 F-2）；`build_daily_panels(impact_fit=None)` 下 `impact_bps_source=="unavailable"`。
9. **INV-9 守卫可达**：恒等式失败时 payload 含 `alignment_identity_failed`；成功路径不含该键。
10. **INV-10 触发率完备**：`trigger_rate + unavailable_rate + valid_rate == 1`（容差 1e-12）。
11. **INV-11 零依赖**：不新增第三方依赖；不改 `impact.py` 数学域。
12. **INV-12 版本一致**：包版本 `3.14.0` 八锚点一致；CHANGELOG 列 before/after 与回退方式。

## 9. 幻觉抑制审查（Step 3 自查 + Step 4 复核完成）

### 9.1 设计基于已验证的调研结论

- [x] 所有 D 决策可追溯到 RESEARCH §3/§6（§2.1 映射表逐行）
- [x] 无未经验证假设：费率锚定见 RESEARCH §3.5（R-4）；`p>1`/空样本机制有探针（`out/p046_probe.json`）
- [x] 无归因扭曲：E-1 不采信「20× 低估」，仅「口径不同源 + 支撑域标记」

### 9.2 替代方案审查

- [x] A/B 方案与子方案（D2/D5/D9）均列否决理由
- [x] 每个否决均给出可核对的代价（重标定 / 成本方向 / hash 变更）

### 9.3 职责边界审查

- [x] 价差面板新建明确划出（另立项）；N-2 仅披露
- [x] 不触碰 P-044 的收益配对口径

### 9.4 Step 3 自查记录（PASS_WITH_NOTES，6×P3）

| # | 备注 | 处置 |
|---|---|---|
| SN-1 | T046-3/T046-14 需纯函数才能脱离真实数据 | 已抽 `daily_sigma` / `rolling_adv`（§4.7） |
| SN-2 | T046-13 需可注入守卫 | 已抽 `_apply_identity_guard`（§4.5） |
| SN-3 | RESEARCH T046-8「spread 接入后合计恒等」与 D5 排除价差冲突 | 改写为「残差恒等 + `spread_included=False`」 |
| SN-4 | 脚本 `build_panels` 签名变更涉及 3 处调用 | L742/L793 传 `cfg.adv_window_days`；L860 用默认 21 |
| SN-5 | D2 与 RESEARCH U-2 倾向（标定侧）相反 | 理由：避免 loader 跨月手术；定义一致性以脚本侧达成（§5.4） |
| SN-6 | 新增 config 字段改变 `config_hash` → 分钟缓存一次性失效 | 记录于 §10，Step 9 复跑接受重算 |

### 9.5 Step 4 异构复核记录（2026-12-05，GLM-5.3-Flash）

- **异构声明**：Step 3 设计 DeepSeek-V4.1-Flash → 本步复核 GLM-5.3-Flash（RULE-5 成立）。
- **复核方法**：① D1-D14 逐项回读代码锚点（panels.py L33/L640-651/L780-829、runner.py L525-543/L546-603/L668-690、alignment.py L78-89/L207-235、spread.py、config.py L37-39、脚本 L114-130/L146-149/L353-401/L741-860）；② 子方案否决理由审查（A/B/D2/D5/D9）；③ INV-1~12 可测试性与恒真排查；④ T046-1~17 红态推演（旧实现下逐例判定失败方式）；⑤ RESEARCH U-1~U-9 / T046-1~15 映射核对；⑥ 费率算术复核。

### 9.5.1 复核发现与处置（0×P1 / 0×P2 / 6×P3，全部就地修复）

| # | 级别 | 发现 | 处置 |
|---|---|---|---|
| F-1 | P3 | p_support 双处来源（§3.3 拟由 builder 出 meta 键 vs 装配侧计算）→ 口径分叉风险 | 统一：由 `build_daily_panels` 从 `impact_samples["p"]` 现算，builder 不新增键 |
| F-2 | P3 | T046-9/10 与 INV-8 断言 `c_effective==0.5` 不可达：该键仅在 sqrt 拟合成功分支写入（[runner.py L573-574](../../backtest/execution/shell/runner.py#L573-L574)），降级路径只有 `c_default`；`impact_bps_source` 属 `build_daily_panels` 输出而非 runner result | 断言改为 `c["c_default"]==0.5` + 不抛错；`unavailable` 断言归属 `build_daily_panels(impact_fit=None)` |
| F-3 | P3 | N-4 掩码语义未显式：旧实现 `ok` 要求 `notional>0`（[decay.py L74](../../backtest/execution/core/decay.py#L74)），`notional=0` → NaN → 旧 trigger 误计；`valid_rate` 键未声明但 INV-10/T046-17 依赖 | §4.6 显式三分掩码 + 新增 `valid_rate`；notional=0 → valid 属修正本体，CHANGELOG 披露 |
| F-4 | P3 | median 读键回退链缺失：既有合成面板/旧工件只有 `p_cost`/`sigma_port`，新键缺失时直接落 0.01/0.02 会误伤 INV-3 回退等价 | §4.3 补读键回退链（新键 → 旧键 → 常数） |
| F-5 | P3 | 测试矩阵三处精化：T046-3 缺「同输入同值」锚定；T046-11/12 红态实为 `lagged` 分支（旧签名 TypeError）而默认路径是守护；「17 红」表述过强 | §12 断言与红/绿预期改写 |
| F-6 | P3 | 脚本独立容量路径（L860 起自有 `FEE_BPS=10` 成本模型）未划出边界 | §2.3 职责外补注记 |

### 9.5.2 锚点核验与映射核对

- **锚点核验通过**：费率算术 2.5+2.5+0.1+4.9=10.0/边 == `FEE_BPS`，双边 stamp 2.5×2=5 等价卖出单边 5 bps（R-1 等价对称口径）；`daily_sigma(adj_price, open_adj)` 可行——`open_raw` 已在脚本 `build_panels` 加载（L114），且 `adj_price/open_adj = close/open` 同日复权因子相消；D9 默认 21 时 `min_periods=max(1,21//2)=10` 与现行 `rolling(21, min_periods=10)` 逐位一致（INV-7 成立）；SN-4 的三处调用点行号（L742/L793/L860）与实际一致。
- **映射核对**：RESEARCH U-1~U-9 → D1/D2/D3/D4/D5/D6/D7/D8/D13 全覆盖；T046-1~15 → DESIGN T046-1~17（N-1/N-4 拆分为 T046-14/T046-17；N-2 依 D10 登记 T046-16；T046-8 改残差恒等对应 SN-3）；E-5 走 RESEARCH §4.2「价差接入/显式排除」的**显式排除**分支，与 U-5 不冲突。
- **结论**：**PASS_WITH_FIXES**（0×P1 / 0×P2 / 6×P3，全部就地修复）→ **DESIGN v1.1 verified**。可进入 Step 5（IMPLEMENTATION）。

## 10. 对实施的输入

### 10.1 关键工程约束

- **零新依赖**；`impact.py` 数学域不动（`_clip_p` 保留）。
- **纯函数优先**：`daily_sigma` / `rolling_adv` / `_impact_value` / `_apply_identity_guard` 均无 IO，供单测直接调用。
- **默认路径**：`cost_quantile="p95"`、`execution_days=1`、`adv_window_days=21`、`align="same"`；`median` 回退必须逐位复现旧值。
- **测试**：全部可用合成 `portfolio` 字典与 numpy 数组完成；不依赖 `E:\Ashare_data`（真实读数留 Step 9）。
- **配置校验**：非法值在装配入口抛 `ValueError`，不静默回退。
- **报告**：md 中标注成本口径（p95/median）与 net 覆盖 h 集合。

### 10.2 风险与缓解

| 风险 | 缓解 |
|---|---|
| R-1 p95 使成本显著上升、既有结论翻转 | before/after 双读数（`cost_by_h` vs `cost_by_h_median`）+ `cost_quantile` 回退 + CHANGELOG |
| R-2 D2 降 σ 与 D3 升分位方向相反，净效应不定 | Step 9 真实读数；不先验承诺方向 |
| R-3 分项常量与脚本 `FEE_BPS` 漂移 | INV-1 单测锁定；两处常量注释互指 |
| R-4 N-1 接线改变旧脚本行为 | 默认 21 逐位不变（INV-7）；签名默认值保持 21 |
| R-5 `align="lagged"` 误用改变外部语义 | 默认 same；lagged 仅显式传参 |
| R-6 `config_hash` 变化致分钟缓存失效 | 预期行为，Step 9 首跑重算；不影响 `panel_hash`（显式 payload） |

## 11. 未决项登记（四元块）

- **U-1 真实数据阈值判定（保留）**
  - **判据**：应用 p95 / 标定 p99 > 3× → `extrapolated=True`
  - **触发条件**：Step 9 真实面板
  - **当前倾向**：仅标记，不改数
  - **证据等级**：待真实（E1 合成仅证机制）
- **U-2 价差面板接入（划出）**
  - **判据**：CS/AR 月聚合价差通过有效性检验（与成交价差相关性）
  - **触发条件**：独立批次立项
  - **当前倾向**：本批以残差缓冲披露
  - **证据等级**：T1（零消费已证实）
- **U-3 涨跌停剔除（延后）**
  - **判据**：剔除后容量/成本变化幅度与样本损失
  - **触发条件**：用户/设计裁决
  - **当前倾向**：本批不剔除，`limit_lock_excluded=False`
  - **证据等级**：T1
- **U-4 `FEE_BPS` 构成最终拆分（本批已裁）**
  - **判据**：分项和 == 10 bps
  - **决策**：commission 2.5 / stamp 2.5 / transfer 0.1 / buffer 4.9
  - **证据等级**：T1-静态 + T2（费率锚定）

（其余 U-1~U-9 见 RESEARCH §6.4，本设计已全部裁决并映射至 D1~D13。）

## 12. 测试矩阵（Step 9 红→绿）

> 「红」= 旧实现下必失败（缺键/缺参数/抛错/数值不同）；「守护」= 旧实现已通过，用于防回归。

| 用例 | 覆盖 | 类型 | 达标断言 | 主测试文件 |
|---|---|---|---|---|
| T046-1 | E-1 执行天数 | 红 | 默认 1 → `p_exec == p_cost_*`；`execution_days=5` → `/5` | `test_minute_panels.py` |
| T046-2 | E-1 支撑域 | 红 | p99=0.01、p_cost=0.05 → `ratio≈5`、`extrapolated=True` + warning | `test_minute_panels.py` |
| T046-3 | E-2 日内 σ | 红 | `daily_sigma` 对隔夜跳空不敏感；同输入下窗末值 == `np.std(intraday_rets)`（逐位，F-5） | `test_execution_capacity.py` |
| T046-4 | E-3 默认 p95 | 红 | 重尾 p/σ → `cost_by_h > cost_by_h_median`（同 h） | `test_minute_panels.py` |
| T046-5 | E-3 回退 | 红 | `cost_quantile="median"` → 与旧公式逐位一致 | `test_minute_panels.py` |
| T046-6 | E-4 截断标记 | 红 | `p=2` 与 `p=1` 同成本且 `cost_saturated=True`；regime p95>1 → `capacity_constrained=True` | `test_execution_capacity.py` |
| T046-7 | E-5 分项恒等 | 红 | 五键齐全；`commission+stamp+transfer+buffer == FEE_BPS`；`stamp_symmetric==STAMP_BPS/2` | `test_minute_panels.py` |
| T046-8 | E-5 价差披露 | 红 | `spread_included=False`；`spread_buffer==4.9`；`cost_per_side_bps==FEE_BPS+impact` | `test_minute_panels.py` |
| T046-9 | E-6 空样本 | 红 | 空 `impact_samples` → `run_calibration` 不抛错且 `c["c_default"]==0.5`（F-2：降级路径无 `c_effective` 键）；`build_daily_panels(impact_fit=None)` → `impact_bps_source=="unavailable"` | `test_execution_capacity.py` |
| T046-10 | E-6 常数样本 | 红 | `ptp==0` → 同 T046-9 + warning 指向样本不足 | `test_execution_capacity.py` |
| T046-11 | E-7 CS | 红 | 默认 `same` 逐位不变；`lagged` → `out[0]=NaN` 且改 t+1 不敏感 | `test_execution_spread.py` |
| T046-12 | E-7 AR | 红 | 同 T046-11 | `test_execution_spread.py` |
| T046-13 | E-8 守卫 | 红 | `_apply_identity_guard` 注入键；成功路径无该键 | `test_data_alignment.py` |
| T046-14 | N-1 ADV 接线 | 红 | `rolling_adv(window=10)` ≠ `window=21`；`adv_window_days=21` 时面板/成本/`panel_hash` 逐位不变 | `test_execution_capacity.py` |
| T046-15 | N-3 覆盖标注 | 红 | `decay` 含 `net_horizons`/`cost_horizons`；md 含覆盖期标注 | `test_execution_decay.py` |
| T046-16 | N-2 披露 | 红 | `limit_lock_excluded is False` + warning `limit_lock_not_excluded` | `test_minute_panels.py` |
| T046-17 | N-4 触发率 | 红 | `trigger_rate`（可估且 >d_max）/ `unavailable_rate`（不可估）/ `valid_rate`（含 notional=0）三键分离且和 == 1（F-3） | `test_execution_capacity.py` |

**红/绿预期**（Step 4 F-5 精化）：17 例均含红态断言——新增键缺失 / 新参数 TypeError / 旧口径数值不符；其中 T046-11/12 的默认 `same` 路径与 T046-5 的回退等价断言兼作守护（旧实现已绿），红态分别来自 `lagged` 分支（旧签名 TypeError）与 p95 默认。守护类由既有套件承担（`test_minute_panels.py` 既有 20+ 例、`test_execution_*` 全量）。

---

**Review 签字**: GLM-5.3-Flash（Step 4 异构复核 PASS_WITH_FIXES，0×P1/0×P2/6×P3） 日期: 2026-12-05
