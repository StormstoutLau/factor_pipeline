# P-032 调研 — Premium health 口径校准（评审 3.1 + 3.2）

---
id: p032-premium-health-calibration-RESEARCH
type: design
version: 1.1
status: verified
date: 2026-12-01
depends: []
upstream: docs/private/REVIEW_V3.3.0_STRICT.md §3.1 / §3.2
---

> **Feature**: Layer 3 `FactorHealthDiagnoser` 的衰减检测（TD）与溢价显著性分档（stable / suspect / insignificant）口径校准
> **创建日期**: 2026-12-01
> **批次档位**: **T1**（命中 `modules/` + `tests/`；见 `SPEC_PROCESS.md`「批次档位」）
> **对应待办**: [PROGRESS.md P-032](../../docs/PROGRESS.md)（P1）
> **上游评审**: [REVIEW_V3.3.0_STRICT.md](../../docs/private/REVIEW_V3.3.0_STRICT.md) §3.1（衰减检测输入/符号/HAC）、§3.2（FM t 的 T_eff）
> **范围**: 只回答「衰减检测应以什么序列为输入、符号翻转如何处理、HAC 滞后如何选、FM t 的有效样本与阈值如何定义」；**Step 1 不改代码、不重跑真实数据**
> **执行限制**: 工作区为 untrusted；本步只做静态读码 + 公开文献/文档检索；仓内事实以工作区快照为准

---

## 1. 调研目标

| # | 问题 | 结论落点 |
|---|------|---------|
| RQ1 | 衰减检测应使用 **raw β_t** 还是 **核平滑 λ̂**？平滑是否引入伪趋势/伪显著性？ | §3.2 / §4.1 / §5 D1 |
| RQ2 | `np.abs(λ̂)` 折叠符号后，「衰减」的经济含义是否仍成立？符号翻转序列应如何处置？ | §3.3 / §4.2 / §5 D2 |
| RQ3 | `max_lag=min(4, n//4)` 与 h=24 核带宽不匹配；HAC 滞后应如何选？ | §3.2 / §4.3 / §5 D3 |
| RQ4 | stable/suspect 的 FM t 中 `T_eff=非 NaN 个数` 是否成立？应改用 raw β_t、HAC 均值 SE，还是核有效样本量？ | §3.3 / §4.4 / §5 D4 |
| RQ5 | 阈值 2.0 / 1.0 与标签词表（stable/suspect/insignificant）应否调整？符号不稳定如何披露而不破坏消费面？ | §3.4 / §4.5 / §5 D5-D6 |

**验收对齐（P-032 行）**：① Step 1 产出可核验的代码事实 + 学术/社区锚点；② Step 2 复核证据；③ Step 3-4 将 D1-D6 写死为 DESIGN；④ Step 5-10 实施并给出真实 4+ 因子标签前后 diff + 全量回归。

---

## 2. 调研方法

### 2.1 工具、查询与结果

| 工具 | 用途 | 查询 / 对象 | 结果 |
|------|------|-------------|------|
| Read / Grep | 仓内代码事实（E3） | `_detect_decay` / `_classify_premium_health` / `_smooth_betas` / `_beta_raw` / `estimate_with_errors` / `premium_health` / 测试断言 | 命中，见 §3 |
| WebSearch | 学术与社区检索 | `Newey West automatic lag selection Bartlett kernel 4(T/100)^(2/9)` | 命中 NW 1994 原文 PDF 片段、statsmodels/ivreg2 文档 |
| WebSearch | 学术与社区检索 | `kernel smoother effective sample size (sum weights)^2 / sum weights squared` | 命中 scipy / GetDist / ESS 公式 |
| WebSearch | 学术与社区检索 | `Fama-MacBeth standard errors autocorrelation Newey-West Petersen 2009` | 命中 Petersen (2009)、FM HAC 实现 |
| WebSearch | 学术与社区检索 | `Harvey Liu Zhu 2016 t-statistic 3.0 cross-section of expected returns` | 命中 HLZ (2016) 与 t=3 讨论 |
| WebSearch | 学术与社区检索 | `anomaly decay half-life estimation factor returns post-publication decline` | 命中 Pénasse (2022)、Falck 等 (2021)、McLean-Pontiff (2016) 线索 |
| WebSearch | 学术与社区检索 | `local constant kernel regression boundary bias Fan Gijbels local polynomial` | 命中 Fan-Gijbels 边界偏倚结论（O(h) vs O(h²)） |
| WebSearch | 学术与社区检索 | `statsmodels OLS HAC maxlags Newey-West rule of thumb` | 命中 statsmodels `cov_hac` 默认 `floor[4(T/100)^(2/9)]` |
| WebSearch | 学术与社区检索 | `Stata newey lag selection default rule Newey-West 1994` | 命中 Stata `newey` 手册与 ivreg2 自动带宽 |
| WebFetch (Crossref) | 元数据核验（T1） | `10.1086/260061` / `10.2307/1913610` / `10.2307/2297912` / `10.2307/2938229` / `10.1093/rfs/hhn053` / `10.1093/rfs/hhv059` / `10.1287/mnsc.2022.4353` / `10.1201/9780203748725` | 8/8 命中，标题/作者/卷期/日期一致；NW 1987 与 Andrews 1991 的记录仅存首页（703/817），末页 708/858 为标准引用但未被本轮解析证实（§11 V-1） |
| mcp_paper-search（arXiv） | 学术检索 | `alpha decay factor premium half-life estimation` | **失败/噪声**：返回核物理 alpha 衰变（如 2407.18025），无金融相关结果；不使用 |

### 2.2 证据分层

| 级别 | 含义 | 本档使用 |
|------|------|---------|
| E1 | 本仓实测工件 | 无新增（Step 1 未跑数据）；引用 v3.9.3 / P-027 既有读数仅作背景 |
| E3 | 本仓代码事实（文件 + 行号） | §3 全部 |
| E4 | 方法判断（无外部一手来源，需预注册） | 符号不稳定阈值、标签映射 |
| T1 | 一手学术（期刊/专著/预印本） | §4 的 DOI/摘要级来源 |
| T3 | 社区/官方实现文档 | statsmodels / Stata 手册（仅作公式与工程惯例佐证） |
| T4 | 转述/行业口径 | 不使用 |

> **引用纪律**：只有「ID + 摘要级已读」的来源可承载阻断性断言；仅元数据命中的来源只作线索。PDF 全文一律不标「已验证」。

---

## 3. 调研发现

### 3.0 发现总表

| # | 发现 | 主要来源 | 置信度 |
|---|------|---------|--------|
| F-1 | 衰减检测的输入是**核平滑后的 λ̂**，而断点检测已使用 **raw β_t**；同一诊断链内部口径不一致 | 代码 [__init__.py L844-L854](../../modules/factor_health/__init__.py#L844-L854) | ★★★★★ |
| F-2 | `_detect_decay` 对 `|λ̂|` 做 log 线性拟合；符号翻转被折叠，零均值 + 噪声方差下降会产生**伪衰减** | 代码 [L1151-L1201](../../modules/factor_health/__init__.py#L1151-L1201) + 代数（E3） | ★★★★★ |
| F-3 | 衰减的 HAC 滞后固定为 `min(4, n//4)`；而同模块 `estimate_with_errors` 已使用 NW 1994 自动滞后 `floor(4(n/100)^(2/9))` | 代码 [L1187](../../modules/factor_health/__init__.py#L1187) vs [L100-L103](../../modules/factor_health/__init__.py#L100-L103) | ★★★★★ |
| F-4 | 核平滑 h=24 使相邻 λ̂ 共享最多 48 个观测（2h），诱导 MA(2h)=MA(48) 级相关；在平滑序列上做推断时 lag≤4 严重不足 | 代码 [L160-L176](../../modules/factor_health/__init__.py#L160-L176) + 代数（E3） | ★★★★★ |
| F-5 | stable/suspect 的 FM t 使用 `T_eff = 非 NaN 个数`，未按核权重折算；h=24 时单点核 ESS 约 40，而 T 可达 72~250 | 代码 [L1140-L1148](../../modules/factor_health/__init__.py#L1140-L1148) + 代数（E3） | ★★★★★ |
| F-6 | 局部常数核在样本端点有 O(h) 边界偏倚（内部 O(h²)）；衰减检验恰好看端点趋势，平滑值不能与内部值同口径比较 | Fan & Gijbels (1996), T1；代码 [L165-L174](../../modules/factor_health/__init__.py#L165-L174) | ★★★★☆ |
| F-7 | `premium_health` 的消费面很窄：`backtest/governance.py` 仅声明 `Optional[float]` 字段；未发现赋值/强消费，主要使用在诊断输出与测试断言 | 代码 [governance.py L397](../../backtest/governance.py#L397) + 测试 | ★★★★☆ |
| F-8 | P-031 只改了本模块的两处 docstring（FM t 口径说明），未改 decay/classification 行为；P-032 可独立实施 | `git diff modules/factor_health/__init__.py` | ★★★★★ |

### 3.1 当前诊断链

```
FactorProcessingPipeline / diagnose(factor, forward_returns)
  └─ PremiumEstimator.estimate
       ├─ _cross_sectional_betas_and_se  → β_t（逐期 OLS，L182-L220）
       ├─ self._beta_raw = β_t.copy()     （L62）
       └─ _smooth_betas(β_t) → λ̂_t        （L160-L176，Epanechnikov h=24）
  ├─ Step 2 断点：_resolve_breakpoints(beta_raw)   （L847-L848）
  ├─ Step 3 衰减：_detect_decay(lambda_hat)        （L850-L851）
  └─ Step 4 分档：_classify_premium_health(lambda_hat, bp, td)（L854）
```

**F-1（代码事实）**：断点检测显式使用 raw β_t（注释「not kernel-smoothed」[L847](../../modules/factor_health/__init__.py#L847)），而衰减检测仍用平滑 λ̂ [L850-L851](../../modules/factor_health/__init__.py#L850-L851)。仓内设计文档已裁决「kernel 平滑会人为降低方差，导致 F 统计量膨胀」[DESIGN_DISCUSSION_V3.3.0.md §3.2](../../docs/private/DESIGN_DISCUSSION_V3.3.0.md#L118-L120)，该理由对衰减 t 检验同样成立。

### 3.2 衰减检测实现

| 环节 | 位置 | 事实 |
|------|------|------|
| 输入 | [L1151](../../modules/factor_health/__init__.py#L1151) | `_detect_decay(lambda_hat)`，入参是平滑值 |
| 折叠 | [L1165](../../modules/factor_health/__init__.py#L1165) | `y = np.abs(lambda_hat[valid])` |
| 时间轴 | [L1169](../../modules/factor_health/__init__.py#L1169) | NaN 被压缩后 `t = arange(len(y))`（等价于等间隔有效观测） |
| 拟合 | [L1174-L1182](../../modules/factor_health/__init__.py#L1174-L1182) | `log|λ̂| = a + β·t`，OLS 斜率 β（只保留 `|λ̂|>1e-12`） |
| 显著性 | [L1184-L1190](../../modules/factor_health/__init__.py#L1184-L1190) | 仅当 β<0；Bartlett HAC SE，`max_lag=min(4, n//4)`；单侧 p=`t.sf(|t|, df=n−2)` |
| 半衰期 | [L1192-L1197](../../modules/factor_health/__init__.py#L1192-L1197) | `τ=−1/β`，`half_life=τ·ln2` |
| 判定 | [L1199](../../modules/factor_health/__init__.py#L1199) | `has_decay = p<0.05 and half_life<60`（月） |

**F-3（代码事实）**：`estimate_with_errors` 的全局 HAC 滞后为 `max(1, floor(4·(n_valid/100)^(2/9)))` [L100-L103](../../modules/factor_health/__init__.py#L100-L103)，并把 `hac_lag` 作为输出键 [L156](../../modules/factor_health/__init__.py#L156)；`_detect_decay` 却硬编码 `min(4, n//4)`。同一模块两套口径。

**F-4（E3 代数）**：Epanechnikov 核半宽 h=24 时，窗口长度为 `2h+1=49`；λ̂_t 与 λ̂_{t+1} 的窗口重叠 `2h=48` 个样本，故平滑序列的非零自协方差延伸到 lag=2h，至少是 MA(2h)=MA(48) 量级；在平滑序列上做 NW 推断，滞后应 ~2h 或直接使用核 ESS，而 4 远小于 48。

### 3.3 分档实现

| 环节 | 位置 | 事实 |
|------|------|------|
| 前置分支 | [L1114-L1126](../../modules/factor_health/__init__.py#L1114-L1126) | ES/ES+TD 优先；TD 次之；gap risk / 未确认断点 → suspect |
| 样本守卫 | [L1128-L1130](../../modules/factor_health/__init__.py#L1128-L1130) | 有效点 <10 → suspect |
| 均值/标准差 | [L1132-L1135](../../modules/factor_health/__init__.py#L1132-L1135) | `mean_abs=abs(mean(λ̂))`；`std=std(λ̂)`；`std<1e-12` → stable/suspect |
| FM t | [L1137-L1142](../../modules/factor_health/__init__.py#L1137-L1142) | `T_eff=sum(~isnan(λ̂))`；`fm_t=mean_abs/(std/√T_eff)` |
| 阈值 | [L1143-L1148](../../modules/factor_health/__init__.py#L1143-L1148) | `|t|>2.0` → stable；`1.0<|t|≤2.0` → suspect；`≤1.0` → insignificant |

**F-5（E3 代数）**：h=24 的 Epanechnikov 核在内部窗口的权重满足 `ΣK≈h`、`ΣK²≈0.6h`，故单点核 ESS `(ΣK)²/ΣK²≈40`。若把 T=72~250 当作独立样本，`|t|` 会被系统性放大（量级 `√(T/40)`）。正确做法不是简单替换 T_eff，而是**回到 raw β_t** 并用 HAC 均值 SE（见 D4）。

### 3.4 消费面与测试

| 对象 | 位置 | 事实 / 影响 |
|------|------|-------------|
| 治理数据类 | [governance.py L397](../../backtest/governance.py#L397) | `premium_health: Optional[float]`，仅字段声明；未发现赋值/强消费 |
| 诊断输出 | [__init__.py L890](../../modules/factor_health/__init__.py#L890) | `diagnose` 返回 `lambda_hat` 原数组（展示/下游） |
| 组合标签 | [L1239-L1255](../../modules/factor_health/__init__.py#L1239-L1255) | stable→pricing；TD→review；ES/ES+TD→recalibrate/monitor/review；其余→suspect |
| 单测 | [test_layer3_factor_health.py L202](../../tests/unit/test_layer3_factor_health.py#L202) | 词表断言 `in ('stable','suspect','insignificant')` |
| 单测 | [L693](../../tests/unit/test_layer3_factor_health.py#L693) / [L707](../../tests/unit/test_layer3_factor_health.py#L707) | 断点因子必须 `in ('ES','ES+TD')` |
| 单测 | [L715](../../tests/unit/test_layer3_factor_health.py#L715) | 纯噪声不得 ES |
| 单测 | [L882](../../tests/unit/test_layer3_factor_health.py#L882) | gap_risk → suspect |

**F-7（代码事实）**：词表被测试固定，新增词（如 `sign_unstable`）会破坏下游；应保持词表不变、增加披露键。

### 3.5 P-031 边界

`git diff modules/factor_health/__init__.py` 显示 P-031 仅改两处 docstring：

- [L734-L748](../../modules/factor_health/__init__.py#L734-L748)：`stable/suspect/insignificant` 的旧 0.5σ/1σ 描述改为 FM t 描述；
- [L1104-L1112](../../modules/factor_health/__init__.py#L1104-L1112)：`_classify_premium_health` 决策树注释改为 `|FM t|` 分档。

**F-8**：行为未变；P-032 的代码改动与 P-031 提交面不冲突。

### 3.6 反例与量级（E3 代数）

**(a) 零均值 + 噪声方差下降 → 伪衰减**

设真实溢价 μ=0，逐期估计 `β_t = σ_t·ε_t`，`ε_t` 零均值单位方差，`σ_t` 随样本后期股票数增加而下降。则 `|β_t|` 的期望约 `0.798·σ_t`；若 `σ_t` 线性下降，`log|β_t|` 出现负斜率，HAC t 可能显著，半衰期有限 → 被标为 TD，尽管 `E[β_t]=0`。这是「绝对值和」口径的**结构性假阳性**，不是数据偶然。

**(b) 符号翻转 → 半衰期无定义**

若 β_t 前半段为正、后半段为负（或频繁穿越 0），`|β_t|` 可以很大且平稳，但「溢价衰减到 0」的经济对象不存在；此时半衰期没有可解释含义。Pénasse (2022) 将 alpha decay 定义为「异常预期收益的减少」[T1 摘要]，符号翻转时该定义不适用。

**(c) 核 ESS 量级**

Epanechnikov `K(u)=0.75(1−u²)`，h=24：

- `ΣK ≈ h = 24`；
- `ΣK² ≈ 0.6h = 14.4`；
- `ESS=(ΣK)²/ΣK² ≈ 40`。

因此「T_eff=非 NaN 个数（72~250）」与「单点核 ESS≈40」相差 1.8~6.3 倍；`|t|` 的量级偏差为 `√(T/40)≈1.3~2.5` 倍。该数字仅用于说明量级，不作为精确修正公式。

---

## 4. 外部证据

### 4.1 衰减的输入与对象

**E-1｜Pénasse (2022), *Understanding Alpha Decay***

- **出处**: *Management Science* 68(5): 3966-3973；DOI `10.1287/mnsc.2022.4353`
- **Layer / 日期**: T1 / 2022-05（Crossref 解析命中，摘要逐字读，读取日 2026-12-01）
- **要点（摘要逐字）**: alpha decay 指「anomaly 被市场广泛知晓后，异常预期收益的减少」；alpha decay 通常是**非平稳**现象，强行施加平稳性的资产定价检验会产生偏误；作者给出约 **1.4%/年** 的测量偏差与修正公式。
- **相关性**: ① 衰减的对象是**预期异常收益的水平**，不是「平滑后绝对值的斜率」；② 非平稳性意味着固定半衰期只是近似，必须披露；③ 符号翻转时「水平向 0 收缩」的方向不唯一。

**E-2｜Fan & Gijbels (1996), *Local Polynomial Modelling and Its Applications***

- **出处**: Chapman & Hall/CRC；DOI `10.1201/9780203748725`（2018 重印版；原版 1996）
- **Layer / 日期**: T1（专著）/ Crossref 元数据命中；边界偏倚结论由公开讲义交叉确认
- **要点**: 局部常数（Nadaraya-Watson）核估计在内部偏倚 O(h²)、在边界 O(h)；局部线性在边界仍为 O(h²)。边界区域常占样本 20% 以上。
- **相关性**: λ̂ 的两端（尤其样本末端）不能与内部同口径解释；在平滑序列端点拟合趋势会把**边界偏倚**混入「衰减」。

### 4.2 符号与不确定性

**E-3｜Fama & MacBeth (1973), *Risk, Return, and Equilibrium: Empirical Tests***

- **出处**: *Journal of Political Economy* 81(3): 607-636；DOI `10.1086/260061`
- **Layer / 日期**: T1 / 1973-05（Crossref 命中，读取日 2026-12-01）
- **要点**: 逐期横截面回归得到溢价序列，再用其时间序列均值与标准误做推断。
- **相关性**: FM t 的定义对象是**逐期 β_t**，不是平滑后的 λ̂；这为 D4「回到 raw β_t」提供一手依据。

**E-4｜Petersen (2009), *Estimating Standard Errors in Finance Panel Data Sets: Comparing Approaches***

- **出处**: *Review of Financial Studies* 22(1): 435-480；DOI `10.1093/rfs/hhn053`
- **Layer / 日期**: T1 / 2009-01（Crossref 命中，读取日 2026-12-01）
- **要点**: 资产定价中的 Fama-MacBeth 标准误处理时间序列相关；当残差存在序列相关时需 HAC/聚类修正。
- **相关性**: 支持「raw β_t + HAC 均值 SE」的 FM t 口径，而非把平滑值当独立样本。

### 4.3 HAC 滞后与带宽

**E-5｜Newey & West (1987), *A Simple, Positive Semi-Definite, HAC Covariance Matrix***

- **出处**: *Econometrica* 55(3): 703-708；DOI `10.2307/1913610`
- **Layer / 日期**: T1 / 1987-05（Crossref 命中）
- **要点**: Bartlett 核 HAC 估计量；滞后截断需覆盖自相关结构。

**E-6｜Newey & West (1994), *Automatic Lag Selection in Covariance Matrix Estimation***

- **出处**: *Review of Economic Studies* 61(4): 631-653；DOI `10.2307/2297912`
- **Layer / 日期**: T1 / 1994-10（Crossref 命中；原文 PDF 片段读到带宽一致性讨论）
- **要点**: 数据依赖的自动滞后；Bartlett 核常用规则 `L = floor(4·(T/100)^(2/9))`。
- **交叉确认**: statsmodels `cov_hac` 文档默认 `nlags = floor[4(T/100)^(2/9)]`（T3）；Stata `ivreg2` 自动带宽同源（T3）。
- **相关性**: 仓内 `estimate_with_errors` 已采用该规则；`_detect_decay` 的 `min(4,n//4)` 应统一到该口径。

**E-7｜Andrews (1991), *Heteroskedasticity and Autocorrelation Consistent Covariance Matrix Estimation***

- **出处**: *Econometrica* 59(3): 817-858；DOI `10.2307/2938229`
- **Layer / 日期**: T1 / 1991-05（Crossref 命中；摘要文本经公开托管的 PDF 片段确认；⚠️ Crossref 仅存首页 817，见 §11 V-1）
- **要点**: 带宽/滞后应随样本量与自相关结构数据依赖地选择；一致性要求 `m→∞`。
- **相关性**: 固定 lag=4 不随 T 变化，缺乏方法学依据。

### 4.4 阈值与多重检验

**E-8｜Harvey, Liu & Zhu (2016), *… and the Cross-Section of Expected Returns***

- **出处**: *Review of Financial Studies* 29(1): 5-68；DOI `10.1093/rfs/hhv059`
- **Layer / 日期**: T1 / 2016-01（Crossref 元数据命中，读取日 2026-12-01；「t>3.0」内容要点由二手多源确认（AEA 会议页 / Foxholm 摘要页），非 RFS 摘要直读——见 §11 V-2）
- **要点**: `|t|>2` 是**单检验** 5% 门槛；考虑多重检验与设定搜索后，新因子的可信门槛约为 `|t|>3`。
- **相关性**: 本处 `stable/suspect` 是**描述性健康分档**，不是「新因子发现」；保留 2.0 并文档化其含义是合理的，不应直接改用 3.0（否则绝大多数因子被降档，改变治理语义）。

### 4.5 有效样本量

**E-9｜Kish (1965), *Survey Sampling***

- **出处**: Wiley（专著，无 DOI）
- **Layer / 日期**: T1（经典教材）；公式由 scipy `gaussian_kde` 文档与 GetDist 论文交叉确认（T3）
- **要点**: 加权样本的有效样本量 `ESS=(Σw)²/Σw²`；等权时退化为 n。
- **相关性**: 若必须报告平滑 λ̂ 的 t，应使用核 ESS（或直接用 HAC），不能把 T 当独立样本。

---

## 5. 决策锚点（D1-D6）

> 以下为 Step 1 建议；最终由 Step 3-4 DESIGN 写死。每项均给出「决策 / 理由 / 证据 / 影响面 / 回退」。

### D1｜衰减检测输入：raw β_t 为主，平滑 λ̂ 仅展示/敏感性

- **决策**: `_detect_decay` 的主输入改为 `self._beta_raw`（raw β_t）；`lambda_hat` 继续用于展示与 `diagnose` 输出，但不再决定 `has_decay`/`half_life`。保留一个显式的 `decay_basis` 披露键（`'raw'` 默认；`'smoothed_sensitivity'` 仅诊断）。
- **理由**:
  1. 仓内先例：断点检测已因「核平滑降低方差 → F 膨胀」而使用 raw β_t（[DESIGN_DISCUSSION_V3.3.0 §3.2](../../docs/private/DESIGN_DISCUSSION_V3.3.0.md#L118-L120)）；衰减 t 检验是同一类推断，没有理由保留相反口径。
  2. 边界偏倚：局部常数核在端点 O(h)，样本末端正是「是否正在衰减」的关键区域（E-2）。
  3. 核相关：h=24 诱导 MA(48) 级相关，固定 lag≤4 的 HAC 不足（F-4）。
  4. 计算成本不变：`_beta_raw` 已保存（L62/L92），无新增估计。
- **证据**: E3（F-1/F-4/F-6）+ T1（E-2）。
- **影响面**: `half_life` / `has_decay` / TD 标签；`lambda_hat` 输出不变。
- **回退**: 通过 `decay_basis='smoothed_sensitivity'` 保留旧口径读数，便于前后对比。

### D2｜符号处理：锚定符号 + 符号稳定性门，不做默认 `abs` 折叠

- **决策**:
  - 计算锚定符号 `s = sign(median(β_t))`（中位数对离群不敏感；若为 0 则 `s=+1`）。
  - 定义 `y_t = s·β_t`；仅 `y_t>0` 的观测进入 log 拟合（与现行 `>1e-12` 守卫同构）。
  - 披露 `sign_flip_rate`（相邻非 NaN β_t 的符号翻转比例）与 `nonpositive_share`（`y_t≤0` 占比）。
  - 若 `nonpositive_share > 0.25` 或 `sign_flip_rate > 0.30` → `decay_sign_unstable=True`，`has_decay=False`，`half_life=None`，并在标签层降级（见 D6）。
  - 可选的 `abs` 口径只作为敏感性输出（`decay_basis='abs_sensitivity'`），不参与标签。
- **理由**:
  1. 衰减的经济对象是「异常预期收益向 0 收缩」；正溢价下降与负溢价上升都算衰减，但符号翻转时半衰期无定义（E-1）。
  2. `abs` 折叠会把「零均值 + 噪声方差下降」误判为衰减（§3.6(a)）。
  3. 阈值 0.25/0.30 属 E4 方法判断，无一手来源；必须在 DESIGN 预注册，不得在看到真实标签后再调。
- **证据**: E3（§3.6）+ T1（E-1）。
- **影响面**: TD/ES+TD 的触发；`half_life` 为 None 的情形增加（需披露）。
- **回退**: 保留 `has_decay_abs_sensitivity` 字段供研究对比。

### D3｜HAC 滞后：NW 1994 自动规则，与 `estimate_with_errors` 统一

- **决策**: `_detect_decay` 的 HAC 滞后改为
  `q = max(1, floor(4·(n_used/100)^(2/9)))`，
  其中 `n_used` 是进入 log 拟合的有效点数；同时输出 `decay_hac_lag=q`。
  若未来对平滑 λ̂ 做敏感性，滞后至少 `2h`，或改用核 ESS（D4）。
- **理由**: 现行 `min(4, n//4)` 无方法学来源；NW 1994 自动规则是本仓 `estimate_with_errors` 的既有口径（L100-L103），也是 statsmodels/ivreg2 的默认（E-6/E-7，T3）。
- **证据**: E3（F-3）+ T1（E-5/E-6/E-7）+ T3（statsmodels/Stata）。
- **影响面**: 衰减 p 值；T=72 时 q=3，T=120~250 时 q=4，T=500 时 q=5，变化幅度有限但可审计。
- **回退**: 保留 `max_lag` 显式覆盖参数（测试与敏感性用）。

### D4｜FM t：raw β_t + HAC 均值 SE；T_eff 仅作披露

- **决策**:
  - `_classify_premium_health` 的 FM t 改用 raw β_t：
    `fm_t = mean(β_t) / se_hac(mean)`，其中 `se_hac(mean)=sqrt(Ω_β/n_valid)`，`Ω_β` 由 `_hac_long_run_variance(β_valid, q)` 计算（复用 `estimate_with_errors` L131-L138 的实现）。
  - `T_eff` 不再作为 t 的分母；仅披露 `fm_t_n_valid` 与 `fm_t_hac_lag`。
  - 若必须报告平滑 λ̂ 的 t（兼容旧报告），使用核 ESS `(Σw)²/Σw²` 或 `estimate_with_errors` 的 `premium_mean_se`，并标 `fm_t_basis='smoothed'`。
- **理由**:
  1. FM t 的定义对象是逐期 β_t（E-3）；HAC 均值 SE 已处理时间序列相关（E-4）。
  2. `T_eff=非 NaN 个数` 把平滑值当独立样本，与 F-5 的 ESS≈40 矛盾。
  3. 复用现有 `_hac_long_run_variance`，零新增依赖、零新算法。
- **证据**: E3（F-5）+ T1（E-3/E-4）+ E3 代数（§3.6(c)）。
- **影响面**: stable/suspect/insignificant 标签；`premium_mean` 的展示口径可保持不变（见 U-3）。
- **回退**: 新旧 t 并列披露（`fm_t_raw` / `fm_t_smoothed`），标签只取 raw。

### D5｜阈值：保留 2.0 / 1.0，文档化其含义；不采用 HLZ 3.0

- **决策**: 默认阈值保持 `>2.0 → stable`、`1.0<|t|≤2.0 → suspect`、`≤1.0 → insignificant`。在 docstring/输出中注明：2.0≈1.96（双侧 5% 的单检验门槛）；1.0 是描述性缓冲；3.0 属「新因子发现」的多重检验门槛，不适用于健康分档。**本次不改阈值。**
- **理由**:
  1. 评审 3.2 的问题是 T_eff，不是阈值；改阈值会叠加两类变化，难以归因。
  2. HLZ 3.0 会使大量因子降档，改变治理语义，且本标签不声称发现。
  3. 保持默认值可让「标签 diff」主要归因于 D1/D2/D4。
- **证据**: T1（E-8）+ E3（阈值是常量）。
- **影响面**: 无默认变化；仅在文档中明确语义。
- **回退**: 若 Step 2 复核认为 1.0 无依据，可在 DESIGN 中登记为 U-2 并单独裁决。

### D6｜标签映射：词表不变，新增披露键；符号不稳定 → suspect

- **决策**:
  - 词表保持 `stable / suspect / insignificant / TD / ES / ES+TD` 不变；不新增 `sign_unstable` 词。
  - `_detect_decay` 在 `decay_sign_unstable=True` 时强制 `has_decay=False`（D2），因此 TD 不会被误触发。
  - `_classify_premium_health` 增加符号稳定性门：若 `sign_flip_rate > 0.30` 或 `nonpositive_share > 0.25`，则 `|t|>2` 也只能返回 `suspect`（不得 stable）；`|t|≤1` 返回 `insignificant`；中间档仍 `suspect`。
  - 新增披露键（`diagnose` 输出）：
    `decay_basis='raw'`、`decay_sign_anchor`、`decay_sign_flip_rate`、`decay_nonpositive_share`、`decay_sign_unstable`、`decay_hac_lag`、`fm_t_stat`、`fm_t_basis='raw'`、`fm_t_n_valid`、`fm_t_hac_lag`、`premium_sign_flip_rate`。
- **理由**: 词表被测试与下游固定（F-7）；新词破坏兼容。符号不稳定的风险应披露、降档，而不是静默返回 stable。
- **证据**: E3（F-7）+ E4（阈值）+ T1（E-1 的经济定义）。
- **影响面**: 新增键向后兼容；标签变化可由披露键解释。
- **回退**: 披露键均为新增，不删除既有键；若下游不需要可忽略。

---

## 6. 备选方案与被拒理由

| 方案 | 内容 | 判定 | 理由 |
|------|------|------|------|
| A | 保持现状（平滑 λ̂ + abs + lag 4 + T_eff=非 NaN） | **淘汰** | 伪衰减、伪显著、边界偏倚、HAC 不足（F-1~F-6） |
| B | 仅把 `T_eff` 改为核 ESS，其他不变 | **部分采纳**（仅作为平滑敏感性） | 治标不治本：输入仍是平滑值，边界偏倚与 abs 折叠仍在；ESS 只修正方差量级 |
| C | 全部改用 raw β_t + 锚定符号 + NW1994 + HAC 均值 SE（D1-D4） | **主方案** | 与仓内断点先例一致；复用既有 HAC 实现；可解释 |
| D | 改用结构断点/regime 模型替代衰减检测 | **不做** | 超出评审 3.1/3.2 范围；断点已有独立路径；会扩大改动面 |
| E | 阈值改为 HLZ 3.0 | **拒绝** | 目标不同（发现 vs 健康分档）；会造成大规模降档，且与 T_eff 修复混在一起难以归因 |
| F | 新增 `sign_unstable` 标签词 | **拒绝** | 破坏词表与测试/下游；改用披露键 + suspect 降档 |
| G | 在平滑 λ̂ 上把 HAC lag 提到 2h | **仅敏感性** | 方向正确，但仍未解决 abs/边界问题；不作为主口径 |
| H | 用 `statsmodels` HAC 替代自实现 | **拒绝** | 零新增依赖约束；自实现已与 Stata 对拍（v3.4.12）；只需统一 lag 规则 |

---

## 7. 验证计划（Step 5-10 实施）

### 7.1 合成单测（确定性种子）

| ID | 构造 | 期望 |
|----|------|------|
| P032-T01 | 常数正溢价 β_t = 0.05 + 小噪声 | `has_decay=False`，`premium_health='stable'`（t 足够大） |
| P032-T02 | 正溢价指数衰减 β_t = 0.05·0.97^t + 噪声 | `has_decay=True`，`half_life≈ln2/(−ln0.97)≈22.8` 期（容差） |
| P032-T03 | 负溢价向 0 衰减 β_t = −0.05·0.97^t + 噪声 | `has_decay=True`（`sign_anchor=−1`），`half_life≈22.8` |
| P032-T04 | μ=0，σ_t 从 0.08 线性降到 0.01 | 旧口径（平滑+abs）易判 TD；新口径 `has_decay=False`、`decay_sign_unstable=True` |
| P032-T05 | 前半 +0.03、后半 −0.03（符号 regime 翻转） | `decay_sign_unstable=True`、`has_decay=False`、标签不 stable |
| P032-T06 | 含连续 NaN 块 | 不崩溃；`n_used` 与 gap 处理正确；披露键有限 |
| P032-T07 | n=72/120/250 | `decay_hac_lag == max(1, floor(4(n/100)^(2/9)))` |
| P032-T08 | raw vs smoothed 同数据 | `fm_t_basis='raw'`；raw 的 `fm_t_n_valid` 与平滑 ESS 披露分离；标签由 raw 决定 |
| P032-T09 | 输出键集合 | 原键不变 + 新键齐全；词表不变 |

### 7.2 真实数据标签 diff（E1）

- **数据**: `E:\Ashare_data`，2020-01-02 → 2026-01-30；月末 FM + 下月前瞻收益。
- **因子**: `momentum_1m` / `reversal_1w` / `volatility_1m` / `amihud_1m`（与 [verify_layer3_hac_real.py L52-L61](../../scripts/verify_layer3_hac_real.py#L52-L61) 同口径）；至少 4 个，建议再加 `high_52w` / `turnover_1m` 做 6 因子复核。
- **记录**: 因子 × `premium_health` 前后、`half_life` 前后、`fm_t` 前后、`sign_flip_rate`、`nonpositive_share`、`decay_hac_lag`。
- **判据**: 每一处标签变化必须能归因到 D1（输入）、D2（符号）、D3（lag）或 D4（t 口径）之一；不能解释的变化必须回退并登记。**不要求标签零变化**。
- **工件**: `out/p032_label_diff.json` / `.md`（Step 9 产出）。

### 7.3 回归护栏

- 定向: `tests/unit/test_layer3_factor_health.py`（Layer 3）+ P-032 新增用例。
- 全量: `pytest -q`；接受线 = **0 failed**（当前基线 **2286 passed / 36 skipped / 0 failed**，1075.13 s）。
- **首跑 2 failed 已闭环（2026-12-01）**：`test_health_bridge.py::test_12` 硬编码外部 `F:/Coding/Factor_Fingerprint/core/health.py`，外部 v1.1.0（commit `5d1e715`）已移除 `volume_data`；断言失败早于 `sys.modules['core']` 清理，级联污染 `test_fix7_import_order.py::test_core_not_pointing...`。已将 test_12 改为校验内部化生产模块签名/函数对象不变；两文件 **27 passed / 1 skipped**，全量复跑 **0 failed**。
- 默认路径: `factor_health` 不在默认 `run` 主链；无需 SHA 等价，但需确认 `diagnose` 输出键向后兼容。

### 7.4 预注册（防 criteria gaming）

在观测真实标签前，DESIGN 必须写死：

1. 输入（raw β_t）、符号锚（median）、不稳定阈值（0.25 / 0.30）、HAC 规则（NW1994）、t 口径（HAC 均值 SE）、阈值（2.0 / 1.0）、标签映射（D6）。
2. 标签 diff 的归因要求。
3. 合成用例的通过判据。
4. 若实施中修改任一项，登记 deviation 并重跑全部读数。

---

## 8. 开放问题（四元块）

- **U-1 符号锚与不稳定阈值**
  - **判据**: DESIGN 写死 `s=sign(median β_t)`、`nonpositive_share>0.25`、`sign_flip_rate>0.30`；合成 T04/T05 与真实 diff 支持该阈值。
  - **触发条件**: Step 3 写接口前。
  - **当前倾向**: 上述阈值；若真实数据触发过多，先记录分布再裁决（不得先改阈值后看标签）。
  - **证据等级**: E3（§3.6）+ T1（E-1）+ E4（阈值）。

- **U-2 阈值 2.0/1.0 是否保留**
  - **判据**: DESIGN 明确「保留」或「改 1.96/1.645」；若改，须单独给出标签 diff 与理由。
  - **触发条件**: Step 3；与 D4 分开裁决。
  - **当前倾向**: 保留 2.0/1.0，文档化 2.0≈1.96；不采用 HLZ 3.0。
  - **证据等级**: T1（E-8）+ E4。

- **U-3 `premium_mean` / `premium_std` 的展示口径**
  - **判据**: DESIGN 决定是否保留平滑口径作为展示、新增 `premium_mean_raw`；下游键不删除。
  - **触发条件**: Step 3 接口设计。
  - **当前倾向**: `premium_mean`/`premium_std` 保持现有平滑口径（展示）；新增 `premium_mean_raw` / `premium_std_raw` 供审计；标签只用 raw t。
  - **证据等级**: E3（F-7）+ E4。

- **U-4 `half_life` 在符号不稳定时的语义**
  - **判据**: 统一返回 `None`（而非 0 或旧值），并在 `diagnose` 输出 `decay_sign_unstable=True`；文档写明「None = 不可定义，不等于无衰减」。
  - **触发条件**: Step 3 接口设计 + Step 5 测试。
  - **当前倾向**: `None` + 披露键；禁止用 0 代替。
  - **证据等级**: E3 + T1（E-1）。

- **U-5 真实标签 diff 的接受范围**
  - **判据**: 所有变化可归因；若出现「无法归因」的变化，回退该项改动并登记。
  - **触发条件**: Step 9 实测后。
  - **当前倾向**: 不以「标签不变」为目标；以「变化可解释」为目标。
  - **证据等级**: E4（预注册）。

---

## 9. 风险

| 风险 | 说明 | 缓解 |
|------|------|------|
| 标签大面积变化 | raw t 与平滑 t 可能差 1.3~2.5 倍，部分 stable→suspect | 预注册归因表；披露新旧 t；分因子解释 |
| 符号锚不稳 | median 在 50/50 混合时接近 0，锚定符号噪声大 | `nonpositive_share` 门先行；锚为 0 时直接 sign_unstable |
| 小样本 | T=72 时 NW lag=3，半衰期分辨率有限 | 报告 `decay_hac_lag` 与 `n_used`；不把不显著写成无衰减 |
| 半衰期外推 | 半衰期 > 样本长度时不可识别 | 仅当 `half_life < T/2` 时标 TD；否则披露 `half_life_censored`（DESIGN 裁决） |
| 文档漂移 | P-031 已修 docstring；P-032 再改口径需同步 | Step 10 审计核对 docstring/测试/CHANGELOG |
| 环境失败混淆 | 2 个外部模块失败可能被误认为 P-032 回归失败 | §7.3 单列 triage；Step 9 前确认基线 |

---

## 10. 参考文献

1. Fama, E. F., & MacBeth, J. D. (1973). Risk, Return, and Equilibrium: Empirical Tests. *Journal of Political Economy*, 81(3), 607-636. DOI: 10.1086/260061. ✅ Crossref（标题/作者/卷期/页码）
2. Newey, W. K., & West, K. D. (1987). A Simple, Positive Semi-Definite, Heteroskedasticity and Autocorrelation Consistent Covariance Matrix. *Econometrica*, 55(3), 703-708. DOI: 10.2307/1913610. ✅ Crossref（仅存首页 703；末页 708 为标准引用，见 §11 V-1）
3. Newey, W. K., & West, K. D. (1994). Automatic Lag Selection in Covariance Matrix Estimation. *Review of Economic Studies*, 61(4), 631-653. DOI: 10.2307/2297912. ✅ Crossref；自动滞后公式经 statsmodels/ivreg2 文档交叉确认
4. Andrews, D. W. K. (1991). Heteroskedasticity and Autocorrelation Consistent Covariance Matrix Estimation. *Econometrica*, 59(3), 817-858. DOI: 10.2307/2938229. ✅ Crossref（摘要级；仅存首页 817，末页 858 为标准引用，见 §11 V-1）
5. Petersen, M. A. (2009). Estimating Standard Errors in Finance Panel Data Sets: Comparing Approaches. *Review of Financial Studies*, 22(1), 435-480. DOI: 10.1093/rfs/hhn053. ✅ Crossref
6. Harvey, C. R., Liu, Y., & Zhu, H. (2016). … and the Cross-Section of Expected Returns. *Review of Financial Studies*, 29(1), 5-68. DOI: 10.1093/rfs/hhv059. ✅ Crossref
7. Pénasse, J. (2022). Understanding Alpha Decay. *Management Science*, 68(5), 3966-3973. DOI: 10.1287/mnsc.2022.4353. ✅ Crossref + 摘要逐字读
8. Fan, J., & Gijbels, I. (1996). *Local Polynomial Modelling and Its Applications*. Chapman & Hall/CRC（2018 重印）. DOI: 10.1201/9780203748725. ✅ Crossref（重印版）；边界偏倚结论由公开讲义交叉确认
9. Kish, L. (1965). *Survey Sampling*. Wiley. ⚠️ 专著无 DOI；ESS 公式由 scipy/GetDist 文档交叉确认（T3）
10. statsmodels. `statsmodels.stats.sandwich_covariance.cov_hac` 文档（T3，默认 `nlags=floor[4(T/100)^(2/9)]`）：https://www.statsmodels.org/devel/generated/statsmodels.stats.sandwich_covariance.cov_hac.html
11. Stata. `newey` 手册（T3，显式 lag；ivreg2 自动带宽 NW1994）：https://www.stata.com/manuals16/tsnewey.pdf

---

## 11. Step 2 复审记录（v1.0 → v1.1，2026-12-01）

> **异构声明**：本 pass 由与 §1-§10 撰写会话**不同的模型基座**执行（会话内模型切换；复审方依会话记录声明基座差异，不自证撰写方基座）→ 构成 RULE-5 意义上的异构复审。
> **复审对象**：RESEARCH v1.0 全文（§1-§10）。
> **复审方式**：① 仓内锚点以 `grep -n` 全量重定位；② 8 条 DOI 经 Crossref REST **独立重解**（本轮 fetch 链独立于 Step 1）；③ §3.6 代数以 Python 浮点独立复算；④ D1-D6 与 U-1~U-5 逐条检查证据/回退/触发条件；⑤ 消费面以全仓 grep 复核。
> **结论：PASS_WITH_FIXES**——0×P1 / 0×P2 / 2×P3（V-1/V-2），已最小修复；无 FALSIFIED / CONFLICT / STEP_GAP_OPEN。

### 11.1 视角 × 探针矩阵

| 视角 | 探针 | 结果 |
|------|------|------|
| V1 代码锚点 | `grep -n` 重定位约 26 处锚点：`_beta_raw` L62/L92、NW 自动滞后 L103、`hac_lag` L156、`_smooth_betas` L160、断点 raw 注释 L847-L848、decay 入参 L851、分类 L854、`lambda_hat` 输出 L890、`T_eff` L1140、`fm_t_stat` L1142、`_detect_decay` L1151、`abs` L1165、`arange` L1169、`min(4, n//4)` L1187、`has_decay` 判定 L1199、`_combine_label` L1239/L1255、governance L397、测试 L202/L693/L707/L715/L882 | PASS（行号无漂移） |
| V2 引用出处 | 8 条 DOI Crossref 独立重解：Fama-MacBeth JPE 81(3):607-636 / NW 1987 Econometrica 55(3):703-* / NW 1994 REStud 61(4):631-653 / Andrews Econometrica 59(3):817-* / Petersen RFS 22(1):435-480 / HLZ RFS 29(1):5-68 / Pénasse MS 68(5):3966-3973（含存档摘要，1.4%/年、非平稳表述逐字核对）/ Fan-Gijbels monograph | PASS（2 处首页级登记 → V-1） |
| V3 代数复算 | 独立 Python 执行 | PASS：ΣK=**23.99**（≈h=24）、ΣK²=**14.40**（=0.6h）、ESS=**39.97**（≈40）、窗口长度 **49**、相邻重叠 **48**、NW1994 lag T=72→**3** / 120→**4** / 250→**4** / 500→**5**、√(T/40)=**1.342~2.500**、T/ESS=**1.80~6.26**、E\|N(0,1)\|=**0.7979**（≈0.798）、0.97^t 半衰期=**22.76**（≈22.8）——与 §3.6 / D3 / P032-T02 全部一致 |
| V4 决策完备性 | D1-D6 逐条检查 | PASS（每条含决策/理由/证据/影响面/回退；U-1~U-5 均带判据+触发条件+倾向+证据等级） |
| V5 消费面 | 全仓 grep `premium_health` | PASS（消费 = notebook/verify 脚本展示 + governance 字段声明 + 测试断言；无决策逻辑强消费 → F-7 成立，词表由测试钉死） |

### 11.2 发现清单

| ID | 级别 | 位置 | 缺陷 | 处置 |
|----|------|------|------|------|
| V-1 | P3 | §2.1 / §4.3 / §10 | 「页码一致」过强：NW 1987（10.2307/1913610）与 Andrews 1991（10.2307/2938229）的 Crossref 记录仅存首页（703/817），末页 708/858 为标准引用但未被本轮解析证实 | 已修复：§2.1 / §4.3 / §10 措辞收紧为「首页一致」并标注 |
| V-2 | P3 | §4.4 | E-8 的「t>3.0」内容要点由二手多源（AEA 会议页、Foxholm 摘要页）确认，非 RFS 摘要直读；原「Crossref 命中」未区分元数据与内容证据层级 | 已修复：E-8 标注内容证据为二手多源；D5 为保守方向（不改阈值），不受影响 |

### 11.3 复审边界

- 未读任何 PDF 全文（沿本档引用纪律）；Pénasse 摘要为 Crossref 存档摘要逐字核对；
- 代数复算为浮点独立执行，未重放 Step 1 的计算过程；
- §3.6(c) 的「1.8~6.3 倍」全精度为 1.80~6.26（T=72~250），自洽，不修正；
- §3.5 锚点区间 L734-L748 / L1104-L1112 为粗区间，实际变更行 L736-L743 / L1110-L1112 均在区间内（登记，不修正）；
- arXiv 检索（Step 1）返回核物理噪声已如实登记为失败，本轮不再重试。

### 11.4 复审结论

**PASS_WITH_FIXES（已闭环）**：v1.0 → **v1.1**，`status: verified`。§3 代码事实、§4 外部证据、§5 D1-D6 决策锚点、§7 验证计划与 U-1~U-5 全部维持不变。可进入 **Step 3-4 DESIGN**（将 D1-D6 写死为设计裁决 + INV + 测试矩阵）。
