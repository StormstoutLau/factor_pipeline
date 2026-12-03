# P-033 调研 — U-1 符号门噪声稳健化裁决

---
id: p033-sign-gate-robustness-RESEARCH
type: design
version: 1.1
status: verified
date: 2026-12-01
depends: []
upstream: docs/PROGRESS.md P-033；spec/p032-premium-health-calibration/{RESEARCH,DESIGN,CHECKLIST}.md；out/p032_label_diff.md
---

> **Feature**: `modules/factor_health/__init__.py` 的 Premium 符号稳定性门——P-032 D2 预注册阈值在真实 6 因子上恒触发，需裁决「符号门应检验什么统计对象、用什么外部锚点与预注册规则」。
> **创建日期**: 2026-12-01
> **批次档位**: **T1**（命中 `modules/factor_health/` 运行时 + `tests/`）
> **对应待办**: [PROGRESS.md P-033](../../docs/PROGRESS.md)（P2）
> **上游遗留**: P-032 [CHECKLIST.md](../p032-premium-health-calibration/CHECKLIST.md) §12.1 #1；[RESEARCH.md](../p032-premium-health-calibration/RESEARCH.md) U-1；[p032_label_diff.md](../../out/p032_label_diff.md)「U-1 登记」
> **范围**: 只回答「符号门检验对象 / 外部统计锚点 / 四候选裁决 / 阈值与前视如何预注册」；**本步不改生产代码、不放宽 P-032 阈值、不据标签选口径**
> **执行限制**: Step 1 只做静态读码 + 公开文献 / DOI 检索 + 只读探针；探针脚本在 `out/p033_*.py`，只读真实数据、不写生产工件

---

## 1. 调研目标

| # | 问题 | 结论落点 |
|---|------|---------|
| RQ1 | 「符号稳定性」应检验哪个统计对象——逐月**实现值** β_t 的符号，还是潜在溢价路径 μ_t（或其平滑估计 λ̂）的符号？ | §3.4 / §4.1 / U-1 |
| RQ2 | 学术与工程上检验「符号 / 参数稳定性」的标准工具是什么？各自的零假设、尺寸控制与适用对象是什么？ | §3.3 / §4.2 |
| RQ3 | P-033 台账列出的四候选（λ̂ 门 / AND / SE 加权 / 阈值提高）各自的外部锚点、可预注册性与代价？ | §3.5 / §4.5 / §4.6 |
| RQ4 | 若采用平滑 λ̂ 做门：中心核前视、带宽敏感性、0.25/0.30 阈值迁移如何裁决与披露？ | §3.2 / §4.7 / U-2~U-5 |
| RQ5 | 诊断键、测试与版本约束是什么？最小改动路径是否存在？ | §3.6 / §6.2 |

**验收对齐（P-033 行）**：① 四候选预注册对比（冻结判据 + `stable` 可达性指标）；② 6 因子真实面板 before/after 标签 diff + 归因；③ 若改口径：`diagnose` 既有键/词表不变、零新增依赖、版本 patch；④ 定向 + 全量回归 0 新增失败；⑤ E-TODO 门禁闭环。

> **本步只完成 ① 的调研部分**：给出候选的外部锚点、冻结判据与推荐路径；②③④⑤ 留给 Step 3-10。

---

## 2. 调研方法

### 2.1 工具、查询与结果

| 工具 | 用途 | 查询 / 对象 | 结果 |
|------|------|-------------|------|
| Read / Grep | 仓内代码事实（E3） | `_premium_sign_stats` / `_detect_decay` / `_classify_premium_health` / `diagnose` / `_smooth_betas` / P-032 测试 | 命中，见 §3.1 / §3.6 |
| Crossref（`search_crossref` / `get_crossref_paper_by_doi`） | DOI 元数据核验（T1） | Nyblom 1989 / Brown-Durbin-Evans 1975 / Hansen 1992 / Andrews 1993 / Bai-Perron 1998 / Wald-Wolfowitz 1940 / Mood 1940 / Dixon-Mood 1946 / Paye-Timmermann 2006 / Pesaran-Timmermann 2002 / Inoue-Jin-Rossi 2017 / Orphanides 2001 / Hamilton 1989 / Durbin-Koopman 2012 / Zeileis 2002 | **15/15 元数据命中**（标题 / 作者 / 卷期 / 页码一致），见 §5.1 |
| WebFetch（Taylor & Francis） | 摘要级阅读（T1） | `https://www.tandfonline.com/doi/abs/10.1080/01621459.1989.10478759` | Nyblom (1989) 摘要全文读取：martingale 备择、累积得分和、局部最优、极限零分布 |
| WebFetch（statsmodels） | 社区实现锚点（T1-code） | `statsmodels.tsa.statespace.structural.UnobservedComponents` | 本地水平 / 结构时序模型文档命中 |
| 本地 Python（statsmodels 0.14.4） | 实现可用性（E1） | `breaks_cusumolsresid` / `breaks_hansen` | 两函数均可用 → 零新增依赖 |
| 本地只读探针（E1） | 真实 6 因子读数 | `out/p033_candidate_probe.py` / `p033_bandwidth_probe.py` / `p033_ci_probe.py` | 见 §3.2；输出 JSON 留档 |
| mcp_english-search | 网络检索 | `runs test null distribution sign sequence` | **HTTP 522 失败** → 降级 WebSearch / Crossref |
| mcp_paper-search（semantic） | 学术检索 | Nyblom / Andrews / Durbin-Koopman / Inoue-Jin-Rossi 精确标题 | **4/4 返回 0 条** → 降级 Crossref / OpenAlex / WebFetch |
| WebFetch（OUP / Cambridge） | 教材摘要 | Durbin-Koopman 章节 / Harvey 1989 书 | **反爬安全验证** → 标「元数据级 / ID 未解析」，不承载阻断断言 |

> **降级链声明**：`mcp_english-search`（HTTP 522）→ `WebSearch` / Crossref；`mcp_paper-search semantic`（0 条）→ Crossref / OpenAlex / WebFetch；OUP / Cambridge（反爬）→ 元数据级引用，不作阻断依据。未出现「工具失败静默跳过」。

### 2.2 证据分层

| 级别 | 含义 | 本档使用 |
|------|------|---------|
| E1 | 本仓实测 / 只读探针 | §3.2 的 raw / λ̂ / SE 加权 / CI / 带宽读数（2026-12-01，`out/p033_*.json`） |
| E3 | 本仓代码事实（文件 + 行号） | §3.1 / §3.6 全部 |
| E4 | 方法判断（无一手来源，需预注册） | 带宽 12、键语义、阈值迁移路线 |
| T1 | 一手学术（DOI 已核 + 摘要级已读） | Nyblom 1989、Brown-Durbin-Evans 1975、Hansen 1992、Paye-Timmermann 2006、Orphanides 2001、Ferson-Harvey 1991 |
| T3 | 教科书 / 元数据级 / 社区文档 | Wald-Wolfowitz、Mood、Dixon-Mood、Andrews、Bai-Perron、Hamilton、Durbin-Koopman、Inoue-Jin-Rossi、Pesaran-Timmermann、strucchange、statsmodels |

> **引用纪律**（沿用 P-035 §2.2）：只有「DOI 已解析 + 摘要级已读」的来源可承载阻断性断言；仅元数据命中的来源只作方法线索，不单独支撑裁决。

### 2.3 调研范围

- **时间范围**: 1940-2026（符号 / 游程检验 → 参数恒定性 → 时序状态空间 → 预测不稳定性）。
- **领域**: 金融计量（时变风险溢价、预测不稳定性）、结构变化检验、非参数符号检验、状态空间信号提取。
- **排除**: 无 DOI / 无法解析 ID 的二手博客；未读摘要的论文不作阻断依据。

---

## 3. 调研发现

### 3.0 发现总表

| # | 发现 | 主要来源 | 置信度 |
|---|------|---------|--------|
| F-1 | 现行符号门在 **raw β_t 的实现符号**上统计：`nonpositive_share` 与相邻月 `sign_flip_rate`，任一越 0.25 / 0.30 即 `sign_unstable`，随后 raw 衰减早退、`stable` 降档 | 代码 [L43-L71](../../modules/factor_health/__init__.py#L43-L71) / [L1305-L1306](../../modules/factor_health/__init__.py#L1305-L1306) / [L1267-L1268](../../modules/factor_health/__init__.py#L1267-L1268) | ★★★★★ |
| F-2 | 真实 6 因子 `sign_flip_rate ∈ [0.4328, 0.5373]`、`nonpositive_share ∈ [0.3571, 0.4839]` → **6/6 恒触发**；`stable` 不可达 | [p032_label_diff.md](../../out/p032_label_diff.md)「U-1 登记」/ E1 | ★★★★★ |
| F-3 | 按 β_t 估计 SE 加权后仍无效：`|t|≥1.96` 的显著月份 49-57 个，符号翻转率仍 **0.4359-0.6000**、非正占比 **0.3673-0.5400** → 实现符号的高频交替不是抽样噪声 | E1 `p033_candidate_probe.json` | ★★★★★ |
| F-4 | 改在平滑 λ̂ 上统计后：`sign_flip_rate ∈ [0.0139, 0.0556]`、`nonpositive_share ∈ [0.0411, 0.3973]`；bw=12 时仅 high_52w 触发（λ̂ 在 0 附近摆动） | E1 `p033_candidate_probe.json` | ★★★★★ |
| F-5 | λ̂ 门的标签对带宽 6/12/24 稳健（分布均为 stable×3 + TD×1 + suspect×1 + insignificant×1），但**门状态本身随带宽变化**（momentum_1m nonpos 0.3014 / 0.1233 / 0.0000；high_52w 0.4328 / 0.3973 / 0.1644） | E1 `p033_bandwidth_probe.json` | ★★★★☆ |
| F-6 | 严格「无零穿越 / 95% CI 全程排除 0」不可用：6/6 因子 λ̂ 均有 1-4 次零穿越；CI 排除 0 的月份仅 21%-44%，无一因子全程同号 | E1 `p033_ci_probe.json` | ★★★★☆ |
| F-7 | 两门槛改 AND 在当前数据上**与 OR 同真**（6/6 两个阈值都越线）→ 纯逻辑改动无效果 | E1 + [p032_label_diff.md](../../out/p032_label_diff.md) | ★★★★★ |
| F-8 | 参数恒定性检验族（Nyblom / Hansen / CUSUM）是尺寸可控、无需预设断点的标准工具，但检验对象是**参数 / 均值恒定性**，不直接输出符号 | Nyblom 1989（摘要）/ Hansen 1992（摘要）/ Brown-Durbin-Evans 1975（摘要） | ★★★★★ |
| F-9 | 分布无关的符号 / 游程检验（Wald-Wolfowitz / Mood / Dixon-Mood）检验的是**实现序列的边际符号平衡与 iid 随机性**，且假设 iid——与「潜在均值方向」和 HAC 依赖均不匹配 | 方法定义（T3）+ E1 F-3 | ★★★★☆ |
| F-10 | 诊断键 41 个被 `test_p032_premium_health.py` 钉死；`sign_unstable` 同时驱动降档与衰减早退；生产调用点仅 `diagnose` 一处 | 代码 [L954-L956](../../modules/factor_health/__init__.py#L954-L956) / 测试 [L26-L39](../../tests/test_p032_premium_health.py#L26-L39) / Grep | ★★★★★ |

### 3.1 代码事实

#### 现行符号门

- 统计量：`sign_anchor = sign(median β_valid)`；`nonpositive_share = mean(anchor·β ≤ 0)`；`sign_flip_rate` 只统计两端均非零的相邻对；`unstable = nonpositive_share > 0.25 or sign_flip_rate > 0.30`（[_premium_sign_stats L43-L71](../../modules/factor_health/__init__.py#L43-L71)）。
- 阈值常量：`SIGN_NONPOSITIVE_MAX = 0.25` / `SIGN_FLIP_MAX = 0.30`（[L33-L34](../../modules/factor_health/__init__.py#L33-L34)），P-032 D2 / E4 预注册，**本批不得回改**。
- 门的两个消费点：
  1. `_detect_decay`：`sign_unstable=True` → 立即返回 `has_decay=False`、`half_life=None`（[L1298-L1306](../../modules/factor_health/__init__.py#L1298-L1306)）；
  2. `_classify_premium_health`：`stable + sign_unstable` → `suspect`（[L1267-L1268](../../modules/factor_health/__init__.py#L1267-L1268)）。
- 披露键：`premium_sign_flip_rate` / `premium_nonpositive_share` / `premium_sign_unstable`（[L954-L956](../../modules/factor_health/__init__.py#L954-L956)）；`_detect_decay` 另有 `decay_sign_*` 12 键中的 4 键。

#### 平滑器

- `lambda_hat` 为 **中心 Epanechnikov 核**平滑：窗口 `[t−h, t+h]`，`h=bandwidth`（默认 12），边缘退化为单边窗口；窗口内有效点 ≥3 才输出（[_smooth_betas L204-L220](../../modules/factor_health/__init__.py#L204-L220)）。
- 因此 λ̂ 是 **smoothed state**（使用两侧信息），且有效点（73）多于 raw β_t（62-70）；这一点决定 §4.7 的前视披露与 §3.2 的 n 差异。

#### 消费面与测试

- 生产调用点：`diagnose` 一处（[L900-L909](../../modules/factor_health/__init__.py#L900-L909)）；`_detect_decay` 无其他**运行时**调用（快照脚本 [p032_label_snapshot.py L105-L108](../../scripts/p032_label_snapshot.py#L105-L108) 亦直接调用，属诊断工件非运行时链路——V-5 补注）。
- 测试直接调用 `_detect_decay(y)` 的用例包括 P-032 T03-T08 / T13（如 [T06 L164-L173](../../tests/test_p032_premium_health.py#L164-L173)、[T07 L177-L186](../../tests/test_p032_premium_health.py#L177-L186)），均为 1-D `y`，无 λ̂ 参数。
- 诊断键共 41 个，由 `NEW_KEYS + OLD_KEYS` 钉死（[测试 L26-L39](../../tests/test_p032_premium_health.py#L26-L39)）；词表 `ES/TD/ES+TD/stable/suspect/insignificant` 由测试与下游固定。

### 3.2 真实 6 因子 E1 读数

> 数据：`E:\Ashare_data`（月末 FM + 下月前瞻收益，上市满 250 交易日，winsorize 1/99 + z-score）；因子与 P-032 快照同口径 `momentum_1m / reversal_1w / volatility_1m / amihud_1m / momentum_3m / high_52w`；`bandwidth=12`。
> **性质**：探索性只读探针，**不作为口径选择依据**（选择依据见 §4.5 J1-J6）；标签读数只用于可行性披露。

#### 3.2.1 四候选主读数（bw=12）

| 候选 | 统计量读数（6 因子范围） | 标签结果 | 备注 |
|------|--------------------------|---------|------|
| 基线（raw 门） | flip 0.4328-0.5373；nonpos 0.3571-0.4839 | suspect×5 + insignificant×1；stable **0/6** | F-2 |
| C1（λ̂ 门） | flip 0.0139-0.0556；nonpos 0.0411-0.3973；仅 high_52w 触发 | stable×3 + TD×1 + suspect×1 + insignificant×1 | volatility TD 恢复（raw 衰减 p=0.0443、half_life 49.85 < 60）。**基准混合语义**：gate/anchor 取 λ̂ 统计、衰减拟合序列仍为 `λ̂ 锚号 × raw β_t`（探针注入实现所致，见 V-3）；DESIGN 须显式裁决三基准 |
| C2（AND） | 两阈值 6/6 同时越线 | 与基线完全相同 | F-7：AND 与 OR 同真 |
| C3（SE 加权，\|t\|≥1） | 显著月 56-65；flip 0.4483-0.5926；nonpos 0.3538-0.4737 | 6/6 仍 unstable，标签不变 | \|t\|≥1.96：显著月 49-57；flip 0.4359-0.6000；nonpos 0.3673-0.5400 |
| C4（阈值示意：flip>0.55 或 nonpos>0.50） | 6/6 放行（门等同关闭） | 与 C1 标签相同 | 需独立预注册标定；当前数据上等于关闭门 |

#### 3.2.2 带宽敏感性（C1）

| 因子 | λ̂ nonpos（bw=6/12/24） | 门状态（6/12/24） | 标签（6/12/24） |
|------|------------------------|------------------|-----------------|
| momentum_1m | 0.3014 / 0.1233 / 0.0000 | on / off / off | suspect / suspect / suspect |
| reversal_1w | 0.1233 / 0.0411 / 0.0000 | off / off / off | stable / stable / stable |
| volatility_1m | 0.1507 / 0.1644 / 0.0000 | off / off / off | TD / TD / TD |
| amihud_1m | 0.2192 / 0.0411 / 0.0000 | off / off / off | stable / stable / stable |
| momentum_3m | 0.2192 / 0.1644 / 0.0685 | off / off / off | stable / stable / stable |
| high_52w | 0.4328 / 0.3973 / 0.1644 | on / on / off | insignificant ×3 |

> **读数**：标签对带宽稳健；门状态不稳健。不得用标签反推带宽。**带宽口径（V-4 修正）**：类默认为 `bandwidth=24`（[factor_health L88/L823](../../modules/factor_health/__init__.py#L823)）；**12 是 P-032 证据链运行值**（快照脚本 `--bandwidth` default=12 [L210](../../scripts/p032_label_snapshot.py#L210) + 测试 fixture [L49](../../tests/test_p032_premium_health.py#L49)），P-033 探针沿用 12 与证据链一致；DESIGN 须显式冻结「bw=12（证据链口径）」并注明类默认仍为 24。

#### 3.2.3 严格规则可行性（E1）

| 规则 | 读数 | 结论 |
|------|------|------|
| λ̂ 无零穿越 | 6/6 因子有 1-4 次零穿越（3/1/2/1/1/4） | 过严，全部判 unstable |
| λ̂ 95% CI 全程排除 0 | CI 排除 0 月份占比 21% / 34% / 44% / 29% / 40% / 0%；无一因子全程同号 | 过严，不可用 |
| λ̂ 非正占比 ≤ 0.25（P-032 阈值迁移） | 5/6 通过，high_52w 0.3973 触发 | 唯一可行且无需新调参的规则（见 §4.5） |

### 3.3 学术锚点

#### E-1 参数恒定性 / 结构变化检验（T1）

- **Brown, Durbin & Evans (1975)**：递归残差 + CUSUM / CUSUM-SQ，检验回归关系随时间的恒定性；摘要明确「recursive residuals … tests based on the cusum and cusum of squares」[DOI 10.1111/j.2517-6161.1975.tb01532.x]。
- **Nyblom (1989)**：对参数恒定性提出检验，备择为 martingale 型参数过程（单点跳跃或随机游走）；统计量基于**累积得分和**，对 martingale 备择局部最优，零分布为大样本极限分布（摘要已读，[DOI 10.1080/01621459.1989.10478759]）。
- **Hansen (1992)**：简单参数不稳定性检验，具备局部最优功效，**不需要预设断点**；摘要明确「do not require a priori knowledge of 'the breakpoint'」（[DOI 10.1016/0161-8938(92)90019-9]；**引语出处为同题 OUP 书章节版** [DOI 10.1093/oso/9780198774013.003.0015]——期刊版 Crossref 记录无摘要字段，Step 2 REST 重取确认）。
- **Andrews (1993)** / **Bai & Perron (1998)**：未知断点 sup 检验 / 多结构变化（元数据级线索）。
- **实现锚点**：R `strucchange`（[DOI 10.18637/jss.v007.i02]）；本仓 statsmodels 0.14.4 已具备 `breaks_cusumolsresid` / `breaks_hansen`（E1，零新增依赖）。

> **对 P-033 的含义**：若目标是「均值是否恒定 / 是否发生结构变化」，有一整套尺寸可控、可预注册 5% 显著水平的工具；但它们**不直接回答符号**（均值恒定为 +0.001 与 −0.001 都通过恒定性检验）。

#### E-2 分布无关符号 / 游程检验（T3，方法定义）

- **Wald & Wolfowitz (1940)** 游程检验、**Mood (1940)** 游程分布、**Dixon & Mood (1946)** 符号检验：用于检验两样本同分布 / 序列随机性 / 中位数符号平衡。
- 共同前提：样本 iid（或至少可交换）、观测独立；检验对象是**实现序列**。
- **对 P-033 的含义**：月度 β_t 存在 HAC 依赖、且我们关心的是潜在均值而非实现值 → 这些检验**不能直接作为符号门的锚点**；它们解释了为什么 C2/C3（仍停留在实现符号）缺乏理论支撑。

#### E-3 潜在状态 / 局部水平模型（T3，教科书 / 元数据级）

- **Durbin & Koopman (2012)** 第 2 章「Local level model」：`y_t = μ_t + ε_t`，`μ_t = μ_{t−1} + η_t`；μ_t 为不可观测状态；**smoothed state** 使用全样本信息，**filtered state** 只使用截至 t 的信息（章节元数据已核，[DOI 10.1093/acprof:oso/9780199641178.003.0002]；正文因 OUP 反爬未读，按 T3 使用）。
- **Harvey (1989)** 结构时序 / Kalman 滤波教材（ID 未解析，仅背景）。
- **对 P-033 的含义**：λ̂ 在概念上就是 μ_t 的 smoothed estimate；「溢价方向是否稳定」应对 μ_t / λ̂ 评估，而不是对逐月实现值 β_t 评估。这是 C1 的概念锚点。

#### E-4 预测 / 参数不稳定性与窗口 snooping（T1/T3）

- **Paye & Timmermann (2006)**：股票收益预测模型普遍存在参数不稳定性与结构断点（摘要已读；**引语出处为 SSRN 预印本** [DOI 10.2139/ssrn.730844]，期刊版 [DOI 10.1016/j.jempfin.2005.11.001] Crossref 记录无摘要字段）。
- **Pesaran & Timmermann (2002)**：模型不稳定性下的市场择时与收益预测（元数据级）。
- **Inoue, Jin & Rossi (2017)**：时变参数下的滚动窗口选择；窗口 / 样本反复尝试会引入 data snooping（元数据级，[DOI 10.1016/j.jeconom.2016.03.006]）。
- **对 P-033 的含义**：阈值 / 窗口 / 带宽若在多组试验后按标签挑选，等价于对诊断规则做 data snooping；必须预注册并冻结。

#### E-5 实时 vs 修订信息（T1）

- **Orphanides (2001)**：实时数据与事后修订数据会给出显著不同的政策规则结论（摘要已读，[DOI 10.1257/aer.91.4.964]）。
- **对 P-033 的含义（V-2 修正：类比性质声明）**：Orphanides 讨论的是**数据修订**（real-time vs ex-post revised data），并非平滑器前视本身；此处仅作「信息时点影响结论」的**类比线索**，不构成 smoothed vs filtered 区分的一手依据。中心核 λ̂ 使用未来样本属「修订后 / 全样本」信息；若 `premium_health` 仅作诊断展示（P-032 RESEARCH V5：无决策逻辑强消费），可接受并披露；若未来进入决策链，应改用单边滤波（C1b）。smoothed / filtered 的概念区分以 Durbin-Koopman（E-3，T3）为准。

#### E-6 条件溢价与状态依赖（T1）

- **Ferson & Harvey (1991)**：条件风险溢价随经济状态变化（P-035 已核，[DOI 10.1086/261755]）。
- **对 P-033 的含义**：溢价时变是经济事实，不是数据缺陷；门的目标不是消除时变，而是区分「有方向的时变」与「无方向的符号噪声」。

### 3.4 概念错配：实现符号 ≠ 均值符号

设月度溢价估计 `β_t = μ_t + ε_t`，`ε_t ~ (0, σ²)`，`μ_t` 为潜在方向。即使 `μ_t ≡ μ > 0` 恒定：

```
P(β_t < 0) = Φ(−μ/σ) → 0.5  （当 μ/σ → 0）
E[β_t] = μ > 0              （均值方向不变）
```

- 当月度信噪比 `μ/σ` 较低时，**实现符号以接近 50% 的概率翻转，但均值方向完全稳定**。
- 因此 `sign_flip_rate ≈ 0.5` 不是「溢价方向不稳定」的证据，而是「月度信噪比低」的证据。
- E1 的 F-3 给出直接支持：即使只保留 `|t| ≥ 1.96` 的显著月份，翻转率仍 0.4359-0.6000——说明实现符号的高频交替不是估计噪声造成的「伪翻转」，而是月度真实波动本身；这更加说明**实现符号不是方向稳定性的充分统计量**。
- 正确对象是 `μ_t`（或它的估计 λ̂）；λ̂ 的符号翻转率 0.0139-0.0556，与实现符号的 0.43-0.54 形成鲜明对比（F-4）。

> 这一条是 RQ1 的答案，也是 P-032 U-1 在调研层面的关闭依据（U-1，§6.4）。

### 3.5 候选-锚点映射

| 候选 | 统计对象 | 外部锚点 | 可预注册性 | 裁决（J1-J6 见 §4.5） |
|------|---------|---------|-----------|----------------------|
| **C1** λ̂ 符号门 | 潜在均值路径（smoothed state） | E-3（局部水平 / 状态空间）+ E-6（条件溢价时变） | 强：统计量固定，阈值可继承或按 J2/J3 标定 | **推荐**（J1 通过、J4 最小改动、J6 可披露） |
| **C1b** 单边滚动均值门 | filtered state（无前视） | E-3（E-5 仅类比线索，见 §3.3 E-5） | 强：需预注册窗口 W | 备选（若要求无前视） |
| **C2** 两门槛 AND | 实现符号 | 无（仅逻辑组合） | 弱：阈值不变但语义改变 | **否决**（J1 不通过；E1 显示 no-op） |
| **C3** SE 显著性加权 | 实现符号（精度加权） | E-2（仍属实现序列检验，且 iid 假设不成立） | 弱：需新增 t_min 参数 | **否决**（J1 不通过；E1 6/6 仍 unstable） |
| **C4** 阈值提高 | 实现符号 | 无；E-4 警示事后调参 | 弱：阈值由标签反推 | **否决**（J1/J2 不通过；等同关闭门） |
| **C5** 形式化恒定性检验（Nyblom / Hansen / CUSUM） | 均值 / 参数恒定性 | E-1（T1，尺寸可控） | 强，但不直接输出符号 | 登记 **U-4**（升级路径） |
| **C6** 区制转换（Hamilton 1989） | 潜在正 / 负区制 | E-1 + E-3 | 强，但实现重 | 登记 **U-4**（升级路径） |

### 3.6 阈值来源与预注册

P-032 的 0.25 / 0.30 是 **E4 预注册**给 raw β_t 的；迁移到 λ̂ 有两类合规路线：

| 路线 | 做法 | 优点 | 风险 |
|------|------|------|------|
| **T1 继承** | 原值 0.25 / 0.30 直接用于 λ̂ 统计 | 不新增调参；尊重 P-032 E4；改动最小 | 阈值原本不是为 λ̂ 标定的，有效严格度变化 |
| **T2 模拟标定** | 预注册零假设（稳定符号 + 噪声 DGP）与备择（符号切换），按 size=5%、power≥80% 标定 λ̂ 阈值；**冻结后**再看真实标签。**不修改 P-032 的 raw 常量**，如需新增 λ̂ 专用阈值常量单独命名并保留 raw 常量用于 legacy / 归因 | 尺寸 / 功效可控，统计上最严谨 | 需新增蒙特卡洛脚本与 DGP 假设；工作量上升 |
| **T3 无阈值规则** | 零穿越 / CI 全程排除 0 | 无阈值 | **E1 F-6 证明不可行**（6/6 有穿越；CI 太宽） |

> **本调研倾向 T1**：在「四候选预注册对比」框架内，继承既有阈值是最小改动且不构成新调参；T2 作为 DESIGN 的备选（若认为阈值迁移不可接受）。**无论选哪条，都必须在 Step 3 冻结后才看真实标签；E1 探针的标签读数不得用于挑选阈值。**

### 3.7 代码 / 测试 / 版本约束

- `_detect_decay(y, mode='raw')` 生产仅 `diagnose` 一处调用；直接调用集中在测试。建议增加可选 `gate_series`（默认 `None` → 对 `y` 统计，保持直接调用语义），由 `diagnose` 传入 `lambda_hat`。
- `_classify_premium_health` 的 `sign_stats` 已可注入，天然支持候选统计；`sign_stats=None` 的回退仍为 raw。
- 诊断键 41 个；若 3 个既有键改报 λ̂ 口径，**键名 / 词表不变**（P-033 DoD ③），只改数值含义并在 docstring / CHANGELOG 披露。
- 零新增运行时依赖：numpy / pandas / scipy / statsmodels 均为现有。
- 版本：3.11.5 → **3.11.6**（patch，行为变更留痕）。
- 基线：全量 **2327 passed / 36 skipped / 0 failed**（2026-12-01，v3.11.5）。

---

## 4. 综合分析

### 4.1 关键发现总结

1. **现行门检验的对象错了**：它在逐月实现符号上计翻转率，而实现符号在低信噪比下天然≈50% 翻转；`sign_flip_rate ≈ 0.5` 不蕴含方向不稳定（E3 代数 + E1 F-3）。[置信度 ★★★★★]
2. **SE 加权不能修复对象错配**：只保留显著月份后翻转率仍 0.44-0.60；实现符号的高频交替是月度真实波动，不是估计噪声（E1 F-3）。[★★★★★]
3. **λ̂ 门是唯一与状态空间文献对齐的候选**：λ̂ 是 μ_t 的 smoothed estimate；其符号统计 flip 0.014-0.056、nonpos 0.041-0.397，仅 high_52w 在 0 附近触发（E1 F-4；E-3）。[★★★★☆]
4. **严格规则不可用，带容忍度的 λ̂ 占比是必要形态**：零穿越 1-4 次/因子、CI 排除 0 仅 21%-44% → 「无穿越 / CI 全程排除 0」过严（E1 F-6）。[★★★★☆]
5. **C2/C3/C4 均无外部锚点**：C2 是逻辑组合、C3 仍检验实现符号、C4 是事后调阈值；E-1/E-2/E-4 分别说明为什么这些做法不可预注册或不可识别。[★★★★★]
6. **形式化恒定性检验是升级路径而非本批方案**：Nyblom / Hansen / CUSUM 尺寸可控，但检验均值恒定性、不直接输出符号；实现成本与符号语义之间需要额外裁决（E-1）。[★★★★☆]

### 4.2 技术 landscape

| 方案族 | 代表 | 检验对象 | 零分布 / 尺寸 | 输出符号 | 本批适用 |
|--------|------|---------|---------------|---------|---------|
| 实现符号 / 游程 | Wald-Wolfowitz 1940；Mood 1940；Dixon-Mood 1946 | 实现值序列 | 有（iid 假设） | 间接 | 否（对象错配） |
| 参数恒定性 | Brown-Durbin-Evans 1975；Nyblom 1989；Hansen 1992；Andrews 1993；Bai-Perron 1998 | 参数 / 均值 | 有（极限分布） | 否 | 升级路径（U-4） |
| 状态空间 / 局部水平 | Durbin-Koopman 2012；Harvey 1989 | 潜在状态 μ_t | 滤波 / 平滑分布 | 是（状态符号） | **是（C1 / C1b）** |
| 区制转换 | Hamilton 1989 | 潜在区制 | 后验概率 | 是 | 升级路径（U-4） |
| 事后阈值调参 | — | 实现值 | 无 | 无 | 否（data snooping） |

### 4.3 研究空白

- 本仓没有「潜在均值符号稳定性」的诊断记录：`premium_mean/std` 用 λ̂，但符号门仍停留在 raw β_t，口径不自洽。
- 本仓没有阈值标定记录：0.25 / 0.30 为工程预注册，缺少 size / power 读数。
- 本仓没有前视披露：λ̂ 的中心核使用未来样本，但 `premium_health` 的消费面目前是展示 / 测试，未显式声明。

### 4.4 推荐方案与理由

**推荐 C1（λ̂ 符号门）+ T1（继承 0.25 / 0.30）作为本批最小改动方案**：

- **J1 对象正确性**：λ̂ 是 μ_t 的平滑估计；门的语义从「实现符号随机性」改为「潜在溢价路径的符号一致性」，与 E-3 对齐。
- **J4 契约 / 依赖**：键名 / 词表不变；零新增依赖；生产调用点仅 `diagnose` 一处；`_detect_decay` 加可选 `gate_series` 即可。
- **J6 前视披露**：λ̂ 已用于 `premium_mean/std`；本批在 docstring / CHANGELOG 显式披露门基准为 λ̂（smoothed state），并登记 U-5（若进入决策链改 C1b）。
- **J5 可达性**：E1 显示 stable 3/6、TD 1/6、suspect 1/6、insignificant 1/6；这是**报告指标**，不是阈值选择依据。

**不推荐**：

- C2：E1 证明与 OR 同真，且无外部锚点；
- C3：E1 证明 6/6 仍 unstable，且仍检验实现符号；
- C4：阈值由标签反推，违反 E-4 的预注册纪律。

**升级路径**：C5（Nyblom / Hansen）与 C6（Hamilton 区制转换）登记 U-4；触发条件为「C1 在合成符号切换用例上误判」或「下游要求尺寸可控的符号检验」。

> **证据纪律说明**：C1 的选择是**设计判断（E4）**——其统计对象由 §3.4 的代数（E3）+ 参数恒定性文献（T1：Nyblom 1989 / Hansen 1992 把检验放在参数而非实现值上）支撑；λ̂ 作为潜在状态估计的语义引用 Durbin-Koopman（T3），**不单独承载阻断性断言**。若 Step 2 复核认为 T3 不足以支撑「λ̂ = μ_t 估计」的表述，可降级为「λ̂ 是既有平滑口径下最接近潜在均值的一致对象」，不影响 J1 的对象裁决。

### 4.5 预注册对比方案（冻结判据，Step 3 前不得修改）

| # | 判据 | 通过条件 | 适用候选 | 证据出口 |
|---|------|---------|---------|---------|
| J1 | 对象正确性 | 检验潜在均值 / 状态符号，而非逐月实现符号 | 全部 | 本文件 §3.3 / §3.5 |
| J2 | 尺寸控制 | 稳定符号零假设下 false unstable ≤ 5%（预注册 DGP + 蒙特卡洛 ≥ 2000 次；T1 路线以「继承阈值」视为已冻结，不重标定） | C1 / C1b / C5 / C6 | Step 3 标定脚本（若走 T2） |
| J3 | 功效 | 符号切换备择下 power ≥ 80% | 同上 | 同上 |
| J4 | 契约 / 依赖 | 诊断键名 / 词表不变；零新增运行时依赖；生产调用点 ≤ 1 处新增参数 | 全部 | 代码 diff + 测试 |
| J5 | 可达性 / 标签 diff | 报告 stable 可达性与 6 因子 before/after 标签 diff；**不得以最大化 stable 为目标调参** | C1 / C1b | Step 9 快照 |
| J6 | 前视披露 | 若用中心平滑 λ̂，必须在 docstring / CHANGELOG 披露 smoothed vs filtered；若进入决策链则改用 C1b | C1 / C1b | 文档 + 审查 |

**决策规则**：

1. J1 / J4 / J6 为**硬门**：任一不通过 → 排除该候选；
2. 通过硬门的候选再比较 J2 / J3；T1 路线下 J2 视为「继承既有预注册阈值」，不重新标定；
3. 若 C1 与 C1b 均通过，选契约改动更小的 C1；若要求无前视，选 C1b；
4. 若 C1 / C1b 均不能通过 J2 / J3（且设计不接受 T1 继承），则保持现状 + 文档裁决，或转入 C5 独立批次；
5. **禁止**：看真实标签后调整阈值 / 带宽 / 窗口；E1 探针的标签读数不得进入任何选择规则。

### 4.6 不建议的做法

| 做法 | 为什么不做 | 证据 |
|------|-----------|------|
| C2 两门槛 AND | 当前 6/6 两个阈值同时越线，AND 与 OR 同真；无统计锚点 | E1 F-7 |
| C3 SE 加权 | 显著月份仍 0.44-0.60 翻转；对象仍是实现符号 | E1 F-3 |
| C4 阈值提高 | 阈值由标签反推；等于在当前数据上关闭门；E-4 警示 | E1 + E-4 |
| 用零穿越 / CI 替代 | 6/6 有穿越；CI 排除 0 仅 21%-44% | E1 F-6 |

### 4.7 诊断键、前视与版本

- **键语义（建议）**：`premium_sign_flip_rate` / `premium_nonpositive_share` / `premium_sign_unstable` 及 `decay_sign_*` 改报 **λ̂ 门统计**，键名 / 词表不变；docstring 与 CHANGELOG 披露「sign gate basis = smoothed λ̂」。
- **替代方案**：既有 3 键保持 raw，新增 `sign_gate_basis` / `sign_gate_unstable`（41→42+）；透明度更高但改契约与测试，登记 U-3。
- **前视**：λ̂ 中心核使用未来样本；当前 `premium_health` 消费面为展示 / 测试（P-032 RESEARCH V5），可接受并披露；若进入决策链，改用 C1b（单边 rolling；**窗口 W 为新增参数，若走 C1b 须在 DESIGN 预注册冻结**——V-7 修正，文中 W=12 仅为示意）。
- **版本**：3.11.5 → 3.11.6；CHANGELOG 记录「默认符号门基准由 raw β_t 改为 λ̂」的行为变更。

### 4.8 风险与回退

| 风险 | 触发条件 | 缓解 |
|------|---------|------|
| 带宽敏感 | 换 bandwidth 后门状态翻转 | 预注册 bw=12；标签 diff 报告；不得按标签换带宽 |
| 前视 | 下游将 `premium_health` 用于决策 | 披露 + U-5（C1b） |
| 阈值迁移争议 | DESIGN 认为 0.25/0.30 不适用于 λ̂ | U-2：T2 蒙特卡洛标定（冻结后执行） |
| 测试迁移 | T06/T07 直接调用 `_detect_decay(y)` 语义变化 | 可选 `gate_series`；默认 None 保持 raw；新增 λ̂ 负例 |
| 键语义争议 | 下游依赖 raw flip 读数 | U-3：raw + 新键方案（41→42+） |
| 误判符号切换 | C1 对真实符号切换不敏感 | U-4：Nyblom / Hansen / 区制转换升级 |

---

## 5. 幻觉抑制审查（Step 2 已完成）

### 5.1 文献验证

| 引用 | DOI | 验证方式 | 状态 |
|------|-----|---------|------|
| Nyblom (1989) | 10.1080/01621459.1989.10478759 | Crossref 元数据 + T&F 摘要全文 | ✅ 已验证（摘要已读） |
| Brown, Durbin & Evans (1975) | 10.1111/j.2517-6161.1975.tb01532.x | Crossref 元数据 + 摘要 | ✅ 已验证（摘要已读） |
| Hansen (1992) | 10.1016/0161-8938(92)90019-9 | Crossref 元数据 +摘要（OUP 章节同题摘要） | ✅ 已验证（摘要已读） |
| Paye & Timmermann (2006) | 10.1016/j.jempfin.2005.11.001 | Crossref 元数据 + SSRN 摘要 | ✅ 已验证（摘要已读） |
| Orphanides (2001) | 10.1257/aer.91.4.964 | Crossref 元数据 + 摘要 | ✅ 已验证（摘要已读） |
| Andrews (1993) | 10.2307/2951764 | Crossref 元数据 | ✅ ID 已验证；摘要未读（线索级） |
| Bai & Perron (1998) | 10.2307/2998540 | Crossref 元数据 | ✅ ID 已验证；摘要未读（线索级） |
| Wald & Wolfowitz (1940) | 10.1214/aoms/1177731909 | Crossref 元数据 | ✅ ID 已验证；摘要未读（线索级） |
| Mood (1940) | 10.1214/aoms/1177731825 | Crossref 元数据 | ✅ ID 已验证；摘要未读（线索级） |
| Dixon & Mood (1946) | 10.1080/01621459.1946.10501898 | Crossref 元数据 | ✅ ID 已验证；摘要未读（线索级） |
| Hamilton (1989) | 10.2307/1912559 | Crossref 元数据 | ✅ ID 已验证；摘要未读（线索级） |
| Durbin & Koopman (2012) | 10.1093/acprof:oso/9780199641178.003.0002 | Crossref 元数据 | ⚠️ ID 已验证；正文反爬未读（T3） |
| Harvey (1989) | 10.1017/CBO9780511599286 | 未解析（Cambridge 反爬） | ⚠️ 未验证（仅背景，不承载断言） |
| Inoue, Jin & Rossi (2017) | 10.1016/j.jeconom.2016.03.006 | Crossref 元数据 | ✅ ID 已验证；摘要未读（线索级） |
| Pesaran & Timmermann (2002) | 10.1016/S0927-5398(02)00007-5 | Crossref 元数据 | ✅ ID 已验证；摘要未读（线索级） |
| Pesaran & Timmermann (1992) | 10.1080/07350015.1992.10509922 | Crossref 元数据 | ✅ ID 已验证；摘要未读（线索级） |
| Zeileis et al. (2002) | 10.18637/jss.v007.i02 | Crossref 元数据 | ✅ ID 已验证；摘要未读（线索级） |
| Ferson & Harvey (1991) | 10.1086/261755 | P-035 已核（Crossref） | ✅ 已验证 |

### 5.2 技术声明验证

| 声明 | 来源 | 验证状态 |
|------|------|---------|
| 现行门统计量 / 阈值 / 两个消费点 | E3 代码 [L43-L71 / L1305-L1306 / L1267-L1268] | ✅ 已读 |
| 真实 6 因子 flip / nonpos / 标签 | E1 `p033_candidate_probe.json` + `out/p032_label_diff.md` | ✅ 可复跑 |
| SE 加权后仍 6/6 unstable | E1 `p033_candidate_probe.json` | ✅ 可复跑 |
| λ̂ 门 flip / nonpos / 标签 | E1 `p033_candidate_probe.json` | ✅ 可复跑 |
| 带宽 6/12/24 标签分布一致 | E1 `p033_bandwidth_probe.json` | ✅ 可复跑 |
| CI 排除 0 占比 21%-44% | E1 `p033_ci_probe.json` | ✅ 可复跑 |
| 参数恒定性检验尺寸可控、无需预设断点 | Nyblom 1989 摘要 / Hansen 1992 摘要 | ✅ 摘要级 |
| 符号 / 游程检验假设 iid | 方法定义（T3） | ✅ 定义级 |
| 局部水平 smoothed vs filtered | Durbin-Koopman 2012（T3） | ⚠️ 正文未读 |
| statsmodels 具备 CUSUM / Hansen 检验 | 本地 0.14.4 导入实测 | ✅ 已实测 |

### 5.3 待修正项

- [x] Step 2 异构复核：对 §3.3 摘要级断言逐条回读；对元数据级线索不作升级。（完成；V-1 发现 Hansen / Paye 摘要版本归属需补注，已修）
- [x] Step 2 复核：确认 E1 探针脚本与 JSON 可重放（脚本保留在 `out/`）。（完成：JSON 逐字段复算 12/12 吻合；探针脚本只读、不改生产代码）
- [x] Step 2 复核：确认 J1-J6 判据在 Step 3 前不再修改（预注册冻结声明）。（完成：§4.5 标题保留冻结声明；本轮仅修正证据标注未动判据）
- [x] Step 2 复核：核对 P-033 台账「四候选」与本文件候选编号一一对应（C1/C2/C3/C4 + C1b/C5/C6 扩展）。（完成：台账 ①λ̂门→C1、②AND→C2、③SE加权→C3、④阈值提高→C4；C1b/C5/C6 为调研扩展并登记 U）

### 5.4 异构复核记录（Step 2，2026-12-01，换模型 pass）

> **异构声明**：RESEARCH 撰写为 DeepSeek 会话（Step 1）；本复核为 GLM 会话（Step 2）→ RULE-5。
> **结论：PASS_WITH_FIXES**——0×P1 / 0×P2 / **8×P3（V-1~V-8），全部就地修复**；v1.0 draft → **v1.1 verified**，可进入 Step 3。

**复核方式**：① 代码锚点 `grep -n` 全量重定位；② E1 声明读数对三份 JSON 逐字段复算；③ DOI 独立重取（本轮 fetch 链独立于 Step 1）；④ 四元块 / 预注册判据 / 降级链 / F1-F3 形态逐条检查；⑤ 探针脚本只读性质确认。

**机械读数**：

| 项 | 结果 |
|----|------|
| 代码锚点 | 10/10 命中（L33/L34/L43/L204/L824/L845/L901/L1196/L1267/L1271） |
| E1 复算 | raw flip [0.4328, 0.5373] / nonpos [0.3571, 0.4839]；λ̂ flip [0.0139, 0.0556] / nonpos [0.0411, 0.3973]；sig1 n [56,65]、flip [0.4483, 0.5926]、nonpos [0.3538, 0.4737]；sig1.96 n [49,57]、flip [0.4359, 0.6000]、nonpos [0.3673, 0.5400]；crossings [3,1,2,1,1,4]；CI 排除 0 [0.21,0.34,0.44,0.29,0.40,0.00]；raw n 62-70、λ̂ n 73——**12/12 与正文吻合** |
| F-7 复算 | AND==OR 6/6 True；C4 gate-off 6/6 True（Step 1 自修「5/6→6/6」经复核确认正确：flip max 0.5373 < 0.55 且 nonpos max 0.4839 < 0.50） |
| 带宽敏感性 | 标签分布 bw=6/12/24 三组完全一致（stable×3 + TD×1 + suspect×1 + insignificant×1）；门状态 on/off 变化与 F-5 吻合 |
| volatility TD 恢复 | td_C1: has_decay=True、p=0.04433、half_life=49.85、n_used=42（< 60 阈值） |
| DOI 重取 | BDE 1975 重取成功（摘要吻合）；Hansen JPM REST 重取成功（**无 abstract 字段** → V-1 证据）；Nyblom JASA REST 重取成功（84(405) 223-230）；Paye JEF 直查/REST 瞬时返回空 → 降级链：Step 1 持久化工具响应留档（JEF 元数据无摘要 + SSRN 摘要） |
| 带宽默认值 | 类默认 `bandwidth=24`（L88/L823）；12 为 P-032 证据链运行值（快照脚本 L210 + 测试 L49/L275）→ V-4 |
| 降级链 | 本轮 `get_crossref_paper_by_doi` 3/4 返回空（瞬时）→ Crossref REST（2 成功 / 1 空）→ Step 1 留档；未静默跳过 |
| 禁用词 | 「近期 / 最新」「待核」0 命中；引用状态无无证据 ✅ |

**发现清单（8×P3，全部就地修复）**：

| ID | 级别 | 位置 | 缺陷 | 处置 |
|----|------|------|------|------|
| V-1 | P3 | §3.3 E-1 / E-4 | Hansen (1992) 与 Paye-Timmermann (2006) 的「摘要已读」引语标注期刊 DOI，但两期刊版 Crossref 记录均**无 abstract 字段**；实际摘要分别来自同题 OUP 书章节（10.1093/oso/9780198774013.003.0015）与 SSRN 预印本（10.2139/ssrn.730844） | 已修：§3.3 两处补「引语出处」注；§5.1 原有披露保留 |
| V-2 | P3 | §3.3 E-5 / §6.4 U-2 | Orphanides (2001) 主题为数据修订（real-time vs revised），被用作 smoothed/filtered 的一手依据属类比迁移，证据等级标 T1 过高 | 已修：E-5 与 U-2 改为「类比线索」，smoothed/filtered 概念以 Durbin-Koopman（T3）为准 |
| V-3 | P3 | §3.2.1 C1 行 | 探针的 gate/anchor/fit 三基准混合语义未显式声明——注入 λ̂ 统计后衰减拟合序列 = `λ̂ 锚号 × raw β_t`（`_detect_decay` L1309 `series = stats_sign['sign_anchor'] * arr[valid]`），TD 恢复读数依赖该混合 | 已修：C1 行补基准混合声明；DESIGN 须显式裁决三基准，合成负例覆盖锚定不一致 |
| V-4 | P3 | §3.2.2 | 「带宽 12 为既有预注册默认」表述错误——类默认 `bandwidth=24`；12 是 P-032 证据链（快照脚本 + 测试 fixture）运行值 | 已修：改为「12 = 证据链运行值、类默认 24」，DESIGN 须显式冻结 bw=12（证据链口径） |
| V-5 | P3 | §3.7 / §6.2 / §6.3 | 两处口径精度：生产调用点漏注 `p032_label_snapshot.py` 直接调用（诊断工件非运行时）；「n_valid 62-73」混用 raw（62-70）与 λ̂（73） | 已修：三处分别补注 / 拆分 |
| V-6 | P3 | §6.5 | 「保持现状」路径标「3.11.6（仅文档）」——纯文档裁决按 P-028 T3 先例可不 bump，版本语义应由 DESIGN 裁决 | 已修：改为「版本处置由 DESIGN 裁决」 |
| V-7 | P3 | §4.7 / §6.1 / §6.4 U-2 | C1b 的 W=12 被当作既有参数表述，实为若走 C1b 需新增并预注册冻结的窗口参数 | 已修：三处改「W 须 DESIGN 预注册冻结；文中数值仅示意」 |
| V-8 | P3 | §7 | 参考文献未按 F1 标注读取日（SPEC_PROCESS F1：每行含 ISO 日期并注明读取/发布） | 已修：节头补 F1 口径声明（全部 2026-12-01 读取 + 分级计数） |

**未升级 / 维持原判的项**：E-2 iid 前提（T3 定义级）不承载阻断断言——C3 的否决由 E1 F-3 独立支撑；Durbin-Koopman 正文未读维持 ⚠️；Harvey (1989) ID 未解析维持「仅背景」；J1-J6 判据零改动（冻结有效）。


---

## 6. 对设计的输入

### 6.1 可用技术方案

| 方案 | 接口形态 | 改动面 | 前置条件 |
|------|---------|--------|---------|
| **C1** λ̂ 门 | `diagnose` 计算 λ̂ → 传给 `_detect_decay(beta, gate_series=λ̂)` → `_premium_sign_stats(λ̂)`；`_classify_premium_health` 注入 λ̂ 统计 | `_detect_decay` 加可选参数；`diagnose` 传参；3 键语义披露 | 接受中心平滑（披露）；阈值 T1/T2 裁决 |
| **C1b** 单边滚动门 | 新增 trailing rolling mean（窗口 W 须 DESIGN 预注册冻结；文中 W=12 仅示意）→ 同 C1 | 新增窗口参数 / 计算 | 下游要求无前视 |
| **C5** 恒定性检验 | `breaks_cusumolsresid` / `breaks_hansen` 或自实现 Nyblom L 统计量 → 与 |FM t| 组合 | 新增诊断键 / 判定规则 | 尺寸 / 功效标定；语义扩展 |
| **C6** 区制转换 | 2 状态 Markov switching（statsmodels） | 新增模型 / 键 / 测试 | 依赖与性能评估 |

### 6.2 关键约束

- P-032 阈值 0.25 / 0.30 **不得回改**；本批只裁决「统计对象 / 阈值来源 / 键语义」。
- 诊断键名 / 词表不变（P-033 DoD ③）；若新增键需显式裁决并更新测试契约。
- 零新增运行时依赖；Python 3.9 语法（`Optional[...]`，无 PEP 604 / `match`）。
- **生产调用点仅 `diagnose`**（`_detect_decay` 直接调用集中在测试与快照脚本，需兼容）。
- 版本 patch 3.11.5 → 3.11.6；CHANGELOG + 6 锚点。

### 6.3 风险

- **带宽敏感**：门状态随 bw 变化（F-5）；标签在本面板稳健，但不得据此选带宽。
- **前视**：中心核 λ̂ 使用未来样本（E-5 类比）；需披露或 C1b。
- **阈值迁移**：0.25/0.30 原为 raw 预注册（§3.6）；T1 继承需在 DESIGN 显式声明为「统计量替换、阈值继承」，T2 标定需冻结 DGP。
- **测试迁移**：T06/T07 等直接调用 `_detect_decay(y)`；默认 `gate_series=None` 可保持旧语义，但生产路径需新增 λ̂ 负例。
- **样本量**：真实面板 raw β_t 有效点 62-70、λ̂ 有效点 73（V-5 修正原「62-73」混用）；小样本极限分布需谨慎。

### 6.4 未决项登记（四元块）

- **U-0 P-032 遗留：符号门统计对象**（**本轮调研关闭**）
  - **判据**：明确「实现符号 vs 潜在均值符号」的对象裁决，并给出代数 / 实证依据。
  - **触发条件**：无（已关闭）；若未来下游要求「逐月符号可预测性」诊断，另立新项（与方向稳定性不同问题）。
  - **当前倾向**：潜在均值 μ_t（平滑估计 λ̂）；实现符号只作描述性读数。
  - **证据等级**：E3（代数）+ E1（F-3/F-4）+ T1（Nyblom/Hansen 的参数恒定性框架）。

- **U-1 阈值来源：继承 0.25/0.30 vs 预注册模拟标定**
  - **判据**：J2（size ≤5%）/ J3（power ≥80%）达标；或 DESIGN 明确接受 T1 继承并披露。
  - **触发条件**：Step 3 DESIGN 启动前。
  - **当前倾向**：T1 继承（最小改动、不新增调参）；若 DESIGN 认为迁移不可接受，转 T2。
  - **证据等级**：E4（预注册）+ E1（F-4/F-5）。

- **U-2 平滑器：中心 λ̂ vs 单边 rolling**
  - **判据**：`premium_health` 是否进入决策链；若否，中心 λ̂ 可接受。
  - **触发条件**：下游把 `premium_health` 用于选因子 / 仓位 / 门禁。
  - **当前倾向**：中心 λ̂（与 `premium_mean/std` 同源）+ 披露；触发时转 C1b。
  - **证据等级**：E4 + T3（Durbin-Koopman smoothed / filtered 概念，§3.3 E-3）；Orphanides 仅作「信息时点影响结论」的类比线索（V-2 修正：其主题为数据修订，非平滑器前视）。

- **U-3 键语义：3 键改 λ̂ vs raw + 新键**
  - **判据**：键名 / 词表不变；披露与判定一致；测试契约可控。
  - **触发条件**：Step 3 DESIGN 写接口前。
  - **当前倾向**：3 键改报 λ̂ 口径 + docstring 披露；若下游依赖 raw flip，新增 `sign_gate_basis` / `sign_gate_unstable`。
  - **证据等级**：E3 + E4。

- **U-4 形式化升级：Nyblom / Hansen / 区制转换**
  - **判据**：C1 在合成符号切换用例上误判，或下游要求尺寸可控的符号检验。
  - **触发条件**：Step 9 合成负例失败，或新增决策消费。
  - **当前倾向**：本批不实现，登记为后续独立批次。
  - **证据等级**：T1（Nyblom/Hansen）+ T3（Hamilton）。

- **U-5 带宽 / 前视披露**
  - **判据**：bw=12 预注册；docstring / CHANGELOG 显式披露 smoothed state；标签 diff 报告。
  - **触发条件**：换带宽、或 `premium_health` 进入决策链。
  - **当前倾向**：冻结 bw=12 + 披露；不按标签选带宽。
  - **证据等级**：E1（F-5）+ E4。

> **净进展**：本轮关闭 P-032 遗留 U-1（对象裁决），新开 U-1~U-5（均带可机械识别的触发条件），满足「关闭 ≥1 或新开 ≥1 且带触发条件」。

### 6.5 决策矩阵（供 Step 3）

| 若 DESIGN 选择 | 需要写死 | 需要新增测试 | 版本 |
|----------------|---------|-------------|------|
| C1 + T1 | `gate_series` 参数；λ̂ 统计；3 键语义；bw=12；披露 | T13-T18 类：λ̂ 门稳定 / 切换 / 键语义 / 直接调用兼容 | 3.11.6 |
| C1 + T2 | 同上 + 标定脚本 / 冻结阈值 | 同上 + size/power 读数 | 3.11.6 |
| C1b | 单边窗口 W；无前视证明 | 同上 + 前视负例 | 3.11.6 |
| C5 | Nyblom / CUSUM 统计量；判定规则；新键 | 尺寸 / 功效 / 与 FM t 组合 | 3.11.6+ |
| 保持现状 | 文档裁决「stable 在 raw 月频不可达」；raw 衰减降级 | 无 | 版本处置由 DESIGN 裁决（P-028 T3 先例：纯文档裁决可不 bump；若随本批其他代码改动落地则随批 patch） |

---

## 7. 参考文献

> **F1 口径（V-8 补）**：下列条目全部于 **2026-12-01 读取**（读取日）；括注内年份为**发布日**。验证深度分级：8 条摘要级已读（T1 标注「摘要已读」）、其余为元数据级线索（T3）。

1. Andrews, D. W. K. (1993). Tests for Parameter Instability and Structural Change With Unknown Change Point. *Econometrica*, 61(4), 821-856. DOI: [10.2307/2951764](https://doi.org/10.2307/2951764).（T3 线索；元数据已核）
2. Bai, J., & Perron, P. (1998). Estimating and Testing Linear Models with Multiple Structural Changes. *Econometrica*, 66(1), 47-78. DOI: [10.2307/2998540](https://doi.org/10.2307/2998540).（T3 线索；元数据已核）
3. Brown, R. L., Durbin, J., & Evans, J. M. (1975). Techniques for Testing the Constancy of Regression Relationships Over Time. *Journal of the Royal Statistical Society: Series B*, 37(2), 149-163. DOI: [10.1111/j.2517-6161.1975.tb01532.x](https://doi.org/10.1111/j.2517-6161.1975.tb01532.x).（T1；摘要已读）
4. Dixon, W. J., & Mood, A. M. (1946). The Statistical Sign Test. *Journal of the American Statistical Association*, 41(236), 557-566. DOI: [10.1080/01621459.1946.10501898](https://doi.org/10.1080/01621459.1946.10501898).（T3 线索；元数据已核）
5. Durbin, J., & Koopman, S. J. (2012). Local level model. In *Time Series Analysis by State Space Methods* (pp. 9-42). Oxford University Press. DOI: [10.1093/acprof:oso/9780199641178.003.0002](https://doi.org/10.1093/acprof:oso/9780199641178.003.0002).（T3；正文未读）
6. Ferson, W. E., & Harvey, C. R. (1991). The Variation of Economic Risk Premiums. *Journal of Political Economy*, 99(2), 385-415. DOI: [10.1086/261755](https://doi.org/10.1086/261755).（T1；P-035 已核）
7. Hamilton, J. D. (1989). A New Approach to the Economic Analysis of Nonstationary Time Series and the Business Cycle. *Econometrica*, 57(2), 357-384. DOI: [10.2307/1912559](https://doi.org/10.2307/1912559).（T3 线索；元数据已核）
8. Hansen, B. E. (1992). Testing for parameter instability in linear models. *Journal of Policy Modeling*, 14(4), 517-533. DOI: [10.1016/0161-8938(92)90019-9](https://doi.org/10.1016/0161-8938(92)90019-9).（T1；摘要已读）
9. Harvey, A. C. (1989). *Forecasting, Structural Time Series Models and the Kalman Filter*. Cambridge University Press. ISBN 9780521321969. DOI: [10.1017/CBO9780511599286](https://doi.org/10.1017/CBO9780511599286).（ID 未解析；背景，不承载断言）
10. Inoue, A., Jin, L., & Rossi, B. (2017). Rolling window selection for out-of-sample forecasting with time-varying parameters. *Journal of Econometrics*, 196(1), 55-67. DOI: [10.1016/j.jeconom.2016.03.006](https://doi.org/10.1016/j.jeconom.2016.03.006).（T3 线索；元数据已核）
11. Mood, A. M. (1940). The Distribution Theory of Runs. *The Annals of Mathematical Statistics*, 11(4), 367-392. DOI: [10.1214/aoms/1177731825](https://doi.org/10.1214/aoms/1177731825).（T3 线索；元数据已核）
12. Nyblom, J. (1989). Testing for the Constancy of Parameters over Time. *Journal of the American Statistical Association*, 84(405), 223-230. DOI: [10.1080/01621459.1989.10478759](https://doi.org/10.1080/01621459.1989.10478759).（T1；摘要已读）
13. Orphanides, A. (2001). Monetary Policy Rules Based on Real-Time Data. *American Economic Review*, 91(4), 964-985. DOI: [10.1257/aer.91.4.964](https://doi.org/10.1257/aer.91.4.964).（T1；摘要已读）
14. Paye, B. S., & Timmermann, A. (2006). Instability of return prediction models. *Journal of Empirical Finance*, 13(3), 274-315. DOI: [10.1016/j.jempfin.2005.11.001](https://doi.org/10.1016/j.jempfin.2005.11.001).（T1；摘要已读）
15. Pesaran, M. H., & Timmermann, A. (1992). A Simple Nonparametric Test of Predictive Performance. *Journal of Business & Economic Statistics*, 10(4), 461-465. DOI: [10.1080/07350015.1992.10509922](https://doi.org/10.1080/07350015.1992.10509922).（T3 线索；元数据已核）
16. Pesaran, M. H., & Timmermann, A. (2002). Market timing and return prediction under model instability. *Journal of Empirical Finance*, 9(5), 495-510. DOI: [10.1016/S0927-5398(02)00007-5](https://doi.org/10.1016/S0927-5398(02)00007-5).（T3 线索；元数据已核）
17. Wald, A., & Wolfowitz, J. (1940). On a Test Whether Two Samples are from the Same Population. *The Annals of Mathematical Statistics*, 11(2), 147-162. DOI: [10.1214/aoms/1177731909](https://doi.org/10.1214/aoms/1177731909).（T3 线索；元数据已核）
18. Zeileis, A., Leisch, F., Hornik, K., & Kleiber, C. (2002). strucchange: An R Package for Testing for Structural Change in Linear Regression Models. *Journal of Statistical Software*, 7(2). DOI: [10.18637/jss.v007.i02](https://doi.org/10.18637/jss.v007.i02).（T3 线索；元数据已核）

---

**Review 签字**: _________ 日期: _________
