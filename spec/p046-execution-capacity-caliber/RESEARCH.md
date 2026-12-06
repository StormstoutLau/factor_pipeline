# 调研文档：P-046 execution 容量/成本口径一致性

---
id: p046-execution-capacity-caliber-RESEARCH
type: design
version: 1.1
status: verified
date: 2026-12-05
depends: [p044-signal-return-alignment-RESEARCH, p045-modules-statistical-defects-RESEARCH]
upstream: null
---

> **Feature**: 修复/裁决 `backtest/execution` 容量与成本口径的 8 项缺陷（E-1~E-8）与 4 项残余观察（N-1~N-4）；逐项给出「修 / opt-in / 仅披露」裁决、红→绿单测计划、before/after 成本与容量读数；显式裁决默认口径是否变更及对应版本位。
> **创建日期**: 2026-12-05
> **状态**: **verified**（Step 1 调研完成；T1 合成探针 `out/p046_probe.py → out/p046_probe.json`；**Step 2 异构复核 PASS_WITH_FIXES**（0×P1/**1×P2**/7×P3 就地修复，记录 §8：印花税分腿断言不可实现 / 费率权威源锚定 / E-7 文献语义澄清等））
> **Spec 步骤**: Step 1-2
> **来源**: [PROGRESS.md](../../docs/PROGRESS.md) P-046 行｜[REVIEW_ARCH_2026-12-04.md](../../docs/private/REVIEW_ARCH_2026-12-04.md) §9.3 / §9.4 / §9.6 / §10｜[v3.8.0 RESEARCH](../../docs/research/RESEARCH_V3.8.0_EXECUTION_CAPACITY.md)｜[v3.8.0 EXECUTION](../../docs/EXECUTION_V3.8.0_EXECUTION_CAPACITY.md)

---

## 1. 调研目标

1. **逐项回读** E-1~E-8：确认代码位置、静态读数、触发面与影响，区分「口径错误 / 健壮性缺口 / 死代码」。
2. **量化口径差**：参与率期限（日 vs 月）、波动定义（日内 vs 21 日含隔夜）、成本分位（median vs p95）、截断一致性（p>1）。
3. **裁决边界**：哪些必须改默认（结论会失真），哪些可 opt-in 或仅披露；对应版本位（patch vs minor）。
4. **形成设计输入**：候选方案对比、未决项、测试矩阵、before/after 读数计划。

## 2. 调研方法

### 2.1 使用的工具

| 工具 | 用途 | 工件 |
|---|---|---|
| `Read` / `Grep` | 逐行回读 execution 壳层与核心层、脚本装配、配置、测试 | 本文件 §3 行号引用 |
| 静态复算 | 由公式与默认参数推导口径差、边界行为 | §3 各条「静态读数」 |
| T1 合成探针 | 对 E-3/E-4/E-6/E-7 做可复现数值验证 | `out/p046_probe.py` → `out/p046_probe.json` |
| 调用面检索 | `build_pipeline` / `pipeline["spread"]` / `adv_window_days` / `limit_lock` 消费点 | §3.9~§3.12 |

### 2.2 调研范围

| 文件 | 角色 | 关注点 |
|---|---|---|
| [panels.py](../../backtest/execution/shell/panels.py) | 分钟层面板：λ 反解、冲击样本、成本装配 | L435-479 标定样本；L780-793 成本输入；L822-825 成本公式 |
| [script verify_capacity_impact.py](../../scripts/verify_capacity_impact.py) | 日频层装配：ADV、参与率、regime、容量 | L120-130 ADV/σ；L346-408 参与率与分位 |
| [impact.py](../../backtest/execution/core/impact.py) | 冲击模型四族 + 参与率截断 | L62-63 `_clip_p`；L66-88 sqrt |
| [spread.py](../../backtest/execution/core/spread.py) | CS / AR / Amihud 价差估计 | L42-68 CS；L76-91 AR |
| [runner.py](../../backtest/execution/shell/runner.py) | 编排、模型选择、net(h) | L508-545 标定入口；L670-675 net；L688 触发率 |
| [alignment.py](../../backtest/execution/shell/alignment.py) | 分钟/日频恒等式审计 | L207-235 守卫位置 |
| [config.py](../../backtest/execution/config.py) | 标定配置 | L32-38 `windows` / `adv_window_days` |
| [loaders.py](../../backtest/execution/shell/loaders.py) | 分钟聚合行 | L69-75 字段语义 |

### 2.3 降级链（不可直读/未执行的处置）

- **未读真实数据**：`E:\Ashare_data` 为外部目录，本步不执行真实面板；E-1/E-2/E-5 的**生产读数**留 Step 9（与 P-047 共用同一份真实 probe，避免双跑）。
- **未跑既有测试**：Step 1 只做静态与合成探针；定向/全量回归在 Step 9。
- **合成探针的定位**：只证明「机制存在」（凸性、截断、崩溃、前视），**不作为生产数值结论**；生产数值必须由真实数据复测。
- **导入路径注意**：仓根含 `types.py`（P-042 技术债），若把仓根放到 `PYTHONPATH` 最前会在解释器启动期遮蔽 stdlib；探针改为运行时 `sys.path.insert`，避免该问题。

## 3. 调研发现

> 证据等级：**T1** 代码直读；**T1-静态** 公式/默认参数推导；**E1-合成** 探针实测（`out/p046_probe.json`）。

### 3.1 E-1：标定与应用的参与率期限不一致（P2，成立）

- **标定侧**：[panels.py](../../backtest/execution/shell/panels.py#L435-L479) `_month_lambda` 以**股票-日**为单位取样：`x = signed_day / ADV`（L455），`signed_day` 为当日有符号成交额（[loaders.py](../../backtest/execution/shell/loaders.py#L70)），`ADV` 取月端 21 日均额（`_adv_lookup`）。样本标注 `granularity="daily"`（L663-668）。
- **应用侧**：[verify_capacity_impact.py](../../scripts/verify_capacity_impact.py#L355-L357) `part = traded × AUM / amt_m`，`traded` 为**月度**换手、`amt_m` 为月端 21 日 ADV；`p_cost` 取该月度参与率的中位数（L400-401）。
- **静态读数**：若月度换手在单个交易日执行，应用参与率约为标定样本的 **21 倍**（一个月约 21 个交易日）。`c` 在日频参与率（通常 <5%）上拟合，却外推到月度参与率 → **支撑域外推**（具体分位留 Step 9 实测，Step 2 修订 R-7：原「10%~50%+」为无证据推测，已删）；`_month_lambda` 仅对样本 `abs(x)` 截到 1.0（L476），未对应用侧 `p_cost` 做支撑检查。
- **口径澄清**：v3.8.0 research Q3 已披露「默认单日成交」，故本条**不主张**「成本低估 20×」；成立的是**标定样本与执行口径不同源**（日频 vs 月度），其数值后果须由 Step 9 真实数据判定。
- **披露现状**：`impact_samples_meta.granularity="daily"` 已披露采样粒度，但**成本消费端未做任何换算或警示**。
- **触发面**：`run_calibration`（`--calibrate`）+ `assemble_panels` 成本装配；`FEE_BPS`/`p_cost` 默认回退 0.01（L787-793）在缺失时静默。
- **影响**：成本读数对 `c` 的外推敏感；方向取决于真实 `c(p)` 曲率，不能先验判定高估/低估，但**口径不可比**是确定的。
- **证据等级**：T1 + T1-静态。置信度 ★★★★☆（21 倍为量级估计，真实倍数需 Step 9 实测）。

### 3.2 E-2：标定 σ 与成本 σ 定义不一致（P2，成立）

- **标定侧**：[panels.py](../../backtest/execution/shell/panels.py#L471-L474) 对每股取 `sd = std(ret_day)`，而 `ret_day = close_last / open_first − 1`（[loaders.py](../../backtest/execution/shell/loaders.py#L72)）——**日内收益**，剔除隔夜。
- **应用侧**：[verify_capacity_impact.py](../../scripts/verify_capacity_impact.py#L125-L130) `sig_daily = adj_price.pct_change().rolling(21).std()`，月端快照后裁剪到 [0.005, 0.20]——**21 日 close-to-close**，含隔夜。
- **静态读数**：两者同为日频量纲，但一个剔除隔夜、一个是 21 日窗口；A 股隔夜跳空与 21 日平滑均会改变 σ 水平，√ 模型下 `cost ∝ σ`，属**一阶量级差**而非微小修正。
- **触发面**：同上；`sigma_median`（L670）与 `sig_m` 各自独立流通，无一致性断言。
- **影响**：同一策略的成本读数随 σ 口径变化；与 E-1 叠加时无法归因。
- **证据等级**：T1 + T1-静态。置信度 ★★★★★。

### 3.3 E-3：成本使用 median 单点，与最差情形口径不一致（P2，成立）

- **代码**：[verify_capacity_impact.py](../../scripts/verify_capacity_impact.py#L400-L401) `p_cost = median(p_all)`、`sigma_port = median(sigma_v)`；容量侧则用分位：[L367](../../scripts/verify_capacity_impact.py#L367) regime p95、[L377](../../scripts/verify_capacity_impact.py#L377) 窗口 p95。
- **静态读数**：sqrt 成本 `∝ σ·√p` 为凸函数，`E[f(p)] > f(E[p])`；以 median 点代入系统性**低估尾部成本**。合成探针（对数正态 p/σ，2 万样本）：median 点成本 **10.00 bps** vs p95 点成本 **47.76 bps**，比值 **4.78×**（`out/p046_probe.json` E3）。
- **设计口径**：v3.8.0 设计 R7 明确「最差情形优先」（容量主值取 min(regime)）；成本侧未定义分位，现状 median 与该原则**不对称**。
- **触发面**：`build_daily_panels` 成本装配；`net(h)`/plateau 全部继承该成本。
- **影响**：净收益与容量结论同时偏乐观（成本低、容量高）。
- **证据等级**：T1 + T1-静态 + E1-合成。置信度 ★★★★★（机制）；真实倍数待 Step 9。

### 3.4 E-4：参与率截断在成本与容量两侧不自洽（P3，成立）

- **代码**：[impact.py](../../backtest/execution/core/impact.py#L62-L63) `_clip_p = min(p, 1.0)`，四个模型 `predict` 全部先截断；容量侧 [verify_capacity_impact.py](../../scripts/verify_capacity_impact.py#L367) p95 **不截断**。
- **静态读数**：`p=2.0` 与 `p=1.0` 的预测成本相同（探针：均为 `0.01`，`p1_equals_p2=true`）；而容量侧 p95=2.0 会使 `AUM ≤ 0.10/2.0 × ADV` 继续收缩。
- **含义**：同一参与率在「成本」维度饱和、在「容量」维度线性收缩，形成**成本低估 + 容量更保守**的混合信号；且 `p>1` 本身意味着「单日无法成交」，应显式标记而非静默截断。
- **触发面**：成本装配与容量函数共用 `p` 语义但各自处理。
- **证据等级**：T1 + E1-合成。置信度 ★★★★★。

### 3.5 E-5：成本分项缺失/不透明（P2，成立）

- **代码**：[panels.py](../../backtest/execution/shell/panels.py#L822-L825) 成本 = `(20/h)·AUM·turnover_m·2·(FEE_BPS + impact_bps)/1e4`，`FEE_BPS=10`（[L33](../../backtest/execution/shell/panels.py#L33)，注释「双边费率近似（bps/边）」）。
- **缺失分项**：
  1. **印花税**：卖出单边 0.05%（财政部 税务总局公告 2023 年第 39 号，自 2023-08-28 起减半征收；Step 2 权威源验证 ✅），未建模、未披露；
  2. **过户费**：双边 0.001%（中国结算自 2022-04-29 起下调 50% 至成交金额 0.01‰ 双向收取；Step 2 权威源验证 ✅），未建模；
  3. **价差**：`CorwinSchultz` / `AbdiRanaldo` / `Amihud` 在 `build_pipeline` 中装配（[runner.py](../../backtest/execution/shell/runner.py#L39-L48)），但**装配后零消费**（`pipeline["spread"]` 全仓无二次引用；Step 2 复检：全仓命中仅 `spreads[est.name]=est` 装配行与无关的 `avew["spread"]` 窗长漂移 / 回测多空 spread 同名键）→ 成本未含价差。
- **费率量级（Step 2 锚定）**：佣金为协商费率（典型 万 1~万 3，取万 2.5）；典型双边合计 ≈ 2×2.5 + 2×0.1 + 5（印花税单边折半）≈ **10.2 bps**，而 `FEE_BPS=10/边` → 双边 20 bps，费用常数约 **2× 偏保守**；符号上 fee 高估、价差+印花税缺项低估，净方向不可判定。
- **分腿约束（Step 2 修订 R-1）**：`month_trades` 返回 `dw.abs()` **无符号换手**（[脚本 L146-149](../../scripts/verify_capacity_impact.py#L146-L149)），成本公式仅消费总换手 → 买卖腿不可分，印花税「仅卖出腿」的精确建模**在本批数据管道下不可实现**；须用等价对称口径（stamp_bps/2 每边）并披露。
- **静态读数**：`FEE_BPS=10` 是粗口径常数；卖出印花税 5 bps 属**方向性**成本（只卖出腿），用对称常数无法表达。总成本可能高估（fee 常数 ~2×）也可能低估（未含价差与印花税），**不可判定符号**。
- **影响**：成本结论不可分解、不可审计；与 P-040 的 `assumptions` 披露精神不一致。
- **证据等级**：T1 + T1-静态 + T2（费率权威源）。置信度 ★★★★★（缺失）；费率数值已锚定（2023-08-28 / 2022-04-29 规则）。

### 3.6 E-6：空/常数 `impact_samples` 使标定崩溃（P2，成立）

- **代码**：[panels.py](../../backtest/execution/shell/panels.py#L640-L641) 仅**追加 warning**，仍返回空/常数样本；[runner.py](../../backtest/execution/shell/runner.py#L525-L543) `if samples:` 对「键存在但数组为空」为真 → `cross_val_rmse` / `select_models` 抛 `ValueError`，**未捕获**。
- **实测（合成）**：空样本 → `ValueError: 参与率不能为空`；常数冲击 → `ValueError: 无可用模型（CV 全部非有限）`（`out/p046_probe.json` E6）。两者均使整个 `--calibrate` 失败，而非降级为 `unavailable`。
- **触发面**：真实数据中「单月样本全被覆盖度门禁剔除」「全市场冲击近似常数」均可能触发。
- **影响**：可用性缺陷（阻断），且错误信息不指向根因（样本不足）。
- **证据等级**：T1 + E1-合成。置信度 ★★★★★。

### 3.7 E-7：CS/AR 的 t 位置读数使用 t+1 高低价（P3，成立，潜在前视）

- **代码**：[spread.py](../../backtest/execution/core/spread.py#L50-L52) CS 用 `h0=h[:-1], h1=h[1:]`；[L86-L90](../../backtest/execution/core/spread.py#L86-L90) AR 用 `(lc[t]−eta[t])·(lc[t]−eta[t+1])`；输出 `out[t]` 即「t 与 t+1 两日」的估计。
- **实测（合成）**：只改第 1 日（t+1）高低价，`out[0]` 从 `4.48e-05` 变为 `4.53e-03`（CS，敏感=true）；AR 从 `3.63e-03` 变为 `0.0`（敏感=true）（`out/p046_probe.json` E7）。
- **暴露面**：估算器在 `build_pipeline` 装配但**无消费点**（见 E-5），当前不进入成本/容量读数 → 属**潜在**前视；若未来作为日频 as-of 特征接入即成为真实前视。
- **处置边界**：可改为「t 位置用 t−1,t 两日」（滞后一行），或保留数值并在 docstring 明确「as-of t+1」。前者改变 API 语义，后者零数值变更。
- **文献语义澄清（Step 2 R-3）**：CS 的 β_t 与 AR 的 S² 原文均为**聚合两日估计量**——CS 用 (t−1,t) 与 (t,t+1) 两对高低价组合，AR 直接定义 S²=E[(c_t−η_t)(c_t−η_{t+1})]，公式本身即使用相邻两日（T2 公式级核验：实现与原文一致）；**前视风险源于「把聚合量按日对齐到 out[t]（含 t+1 信息）」的实现选择，而非公式错误**。问题框架相应从「时点修正」改为「as-of 语义披露」（见 U-7）。
- **证据等级**：T1 + E1-合成 + T2（公式级）。置信度 ★★★★★。

### 3.8 E-8：`alignment_identity_failed` 守卫不可达（P3，成立）

- **代码**：[alignment.py](../../backtest/execution/shell/alignment.py#L207-L235) `return {…}` 在 L207 已返回，L233-235 的 `if _identity_failed(totals): payload[...] = True` **永不可达**；且该分支引用的 `payload` 在函数内未定义（即使可达也会 `NameError`）。
- **旁证**：现有测试 `test_T398_9_identity_failed_guard_md_exit2` 只直接调用 `_identity_failed` 并手工构造 payload 验证 md/exit 2（[test_data_alignment.py](../../tests/test_data_alignment.py#L133-L176)），**未覆盖生产路径注入**。
- **影响**：恒等式失败在生产 JSON 中不会出现 `alignment_identity_failed`；仅靠脚本侧 `residual != 0` 检查兜底（存在，但非同一守卫）。
- **证据等级**：T1。置信度 ★★★★★。

### 3.9 N-1：`adv_window_days` 为死配置（P3，残留）

- [config.py](../../backtest/execution/config.py#L38) 定义 `adv_window_days=21` 并注释「与脚本 rolling(21) 对齐」，但全仓仅三处出现：doc 注释（L6）、定义（L38）、[panels.py L547-557](../../backtest/execution/shell/panels.py#L547-L557) `_panel_hash` payload；**计算路径从未读取**（Step 2 复检：无 `getattr` 动态读取）。脚本侧滚动窗写死 `21`（[verify_capacity_impact.py L121](../../scripts/verify_capacity_impact.py#L121)）。
- **Step 2 精化（R-2）**：第三处出现并非普通「元数据回显」——`adv_window_days` 进入 `_panel_hash` payload，即**改配置会改变 panel_hash 但不改变任何计算**（hash 与计算脱钩）；若接线到计算，hash 变更属预期并须在 DESIGN 声明。
- 影响：改配置不生效 → 静默误导；且因进 hash，改值还会产生「同数据不同 hash」的假差异。

### 3.10 N-2：涨跌停锁定未从样本剔除（P3，残留）

- [loaders.py](../../backtest/execution/shell/loaders.py#L70-L75) 锁定 bar 的 `signed_day` 记 0、`limit_lock` 保留；`_month_lambda`（L444-457）只用 `signed` 与 `ret_day`，**不读 `limit_lock`**；`limit_lock_ratio` 仅进入 coverage（[panels.py L618-619](../../backtest/execution/shell/panels.py#L618-L619)）。
- 影响：可交易性受限日仍可能进入冲击样本（`signed=0` 的行贡献 `x=0`）；容量侧 `traded` 亦未按锁定日剔除。是否剔除需 DESIGN 裁决。

### 3.11 N-3：`net(h)` 只覆盖提供成本口径的持有期（P3，残留）

- [runner.py L670-L675](../../backtest/execution/shell/runner.py#L670-L675) 仅当 `cost_by_h` 存在时计算 net，并 warning「net(h) 仅含提供成本口径的持有期」。`COST_HORIZONS=(5,10,20)`（[panels.py L34](../../backtest/execution/shell/panels.py#L34)）。
- 影响：alpha 衰减曲线的 net 段与 gross 段覆盖不同 h，报告易被误读为「全 h 净收益」。

### 3.12 N-4：λ 触发率把非有限天数计为触发（P3，残留）

- [runner.py L688](../../backtest/execution/shell/runner.py#L688) `trigger_rate = mean(~isfinite(days))`：ADV 缺失/不可估的样本被计入「触发」。若语义是「参与率超阈值」，应拆分 `unavailable_rate` 与 `trigger_rate`。
- 影响：触发率偏高，口径不可解释。

## 4. 综合分析

### 4.1 关键发现总结

| # | 结论 | 严重度 | 性质 | 默认读数是否变化 |
|---|---|---|---|---|
| E-1 | 标定日频 p、应用月频 p，支撑域外推 | P2 | 口径错误 | 是（若统一） |
| E-2 | 标定 σ 日内、应用 σ 21 日含隔夜 | P2 | 口径错误 | 是（若统一） |
| E-3 | 成本用 median 单点，容量用 p95 | P2 | 口径不对称 | 是（改 p95） |
| E-4 | 成本侧 p 截断、容量侧不截断 | P3 | 不自洽 | 是（>1 时） |
| E-5 | 印花税/过户费/价差缺失或未接入 | P2 | 分项缺失 | 是（若补税项） |
| E-6 | 空/常数样本崩溃而非降级 | P2 | 健壮性 | 否（正常样本） |
| E-7 | CS/AR t 位置含 t+1 | P3 | 潜在前视 | 否（未消费） |
| E-8 | 守卫不可达 | P3 | 死代码 | 否 |
| N-1 | `adv_window_days` 死配置 | P3 | 误导 | 否 |
| N-2 | 涨跌停未剔除 | P3 | 样本污染 | 可能（若剔除） |
| N-3 | net(h) 覆盖不完整 | P3 | 披露 | 否 |
| N-4 | 触发率混入不可用 | P3 | 口径 | 是（若拆分） |

### 4.2 方案对比

| 方案 | 内容 | 优点 | 缺点 | 适用项 |
|---|---|---|---|---|
| **A 全改默认** | E-1~E-5 直接改为一致口径 | 结论立即可信 | 所有历史成本/容量读数变化；需 minor bump；下游需重跑 | E-1/E-2/E-3/E-5 |
| **B 全 opt-in** | 新增开关，默认保持旧口径 | 零破坏 | 默认仍失真，违背「口径一致性」目标 | 不推荐 |
| **C 分类裁决（倾向）** | 口径错误改默认；健壮性/死代码直接修；数值敏感项加开关 | 兼顾可信与可控 | 需逐项定默认 | 全部 |

**倾向 C 的具体分配（供 Step 3 裁决）**：

- **改默认（口径错误）**：E-1（统一到月度执行口径）、E-2（σ 统一为 21 日 close-to-close，或标定改用同源 σ）、E-3（成本默认 p95，保留 median 作参考字段）、E-6（降级不崩溃）、E-8（守卫接线）。
- **改默认但需披露**：E-5（补印花税单边 + 过户费 + 价差接入/显式排除；分项键与合计同时输出）。
- **仅披露/标记**：E-4（`p>1` → `capacity_constrained=True` + 成本侧不静默截断）、E-7（docstring 标注 as-of t+1 或改滞后一行，二选一）、N-1（接线或删除）、N-3（报告标注覆盖期）、N-4（拆分指标）。
- **需用户/设计裁决**：N-2（是否按 `limit_lock` 剔除样本）。

### 4.3 研究空白

1. **真实数据读数缺失**：E-1 的 21 倍、E-2 的 σ 差、E-3 的真实 p95/median 比、E-5 的分项占比，均需 `E:\Ashare_data` 真实面板（Step 9 或与 P-047 合并）。
2. **成本分位未定义**：v3.8.0 设计只定义容量 min(regime)，未定义成本分位；p95 是研究建议，非既有契约。
3. **`FEE_BPS` 构成未知**：注释为「双边费率近似」，无法判断是否已含印花税；Step 2 需按当前交易规则复核并拆分。
4. **默认口径变更的版本位**：若 E-1/E-2/E-3/E-5 改默认，按仓内惯例（P-044 默认变更走 3.12.0）应为 **3.14.0（minor）**；若全部 opt-in 则为 patch。须在 DESIGN 定。
5. **与 P-047 的边界**：P-047 要记录真实成本/容量基准；若 P-046 先改口径，P-047 基线须在 P-046 之后录制，避免双跑。

## 5. 幻觉抑制审查（Step 2 完成）

### 5.1 文献验证（Step 2 完成）

| 声明 | 拟验证来源 | 状态 |
|---|---|---|
| sqrt 冲击 ∝ σ·√(Q/ADV) | Almgren et al. (2005) | ✅ 公式级核验（标准形式，与 `impact.py` sqrt 实现一致；真实拟合数值留 Step 9） |
| CS 价差用相邻两日高低价 | Corwin & Schultz (2012) | ✅ 公式级核验（β_t 为聚合两日对估计量，实现与原文一致，见 R-3） |
| AR 用 t 与 t+1 中点 | Abdi & Ranaldo (2017) | ✅ 公式级核验（S²=E[(c_t−η_t)(c_t−η_{t+1})]，实现与原文一致，见 R-3） |
| 容量凸性（median 低估） | Novy-Marx & Velikov (2016) | ✅ 机制级（E[f(p)]>f(E[p]) 为数学事实 + 探针 4.78×；文献作方向佐证） |
| 印花税 0.05% 卖出单边（2023-08-28 起） | 财政部 税务总局公告 2023 年第 39 号 | ✅ WebSearch 权威源验证（2023-08-28 减半征收） |
| 过户费 0.001% 双边（2022-04-29 起） | 中国结算 | ✅ WebSearch 权威源验证（下调 50% 至成交金额 0.01‰ 双向） |

### 5.2 技术声明验证（Step 2 完成）

- 「日/月参与率约 21 倍」：✅ 维持为**量级上限估计**（月换手在单日执行时的上限 ~21×，取决于月交易日数）；真实分位差留 Step 9（与 R-7 一致，不预设数值）。
- 「`pipeline["spread"]` 零消费」：✅ Step 2 全仓 grep 复跑成立——命中仅装配行（`spreads[est.name]=est`）与无关同名键（`avew["spread"]` 窗长漂移语义、回测 `summary["spread"]` 多空价差）。
- 「L233 守卫不可达」：✅ T1 直读成立——L207 `return {…}` 先返回，L233-235 为死代码，且引用的 `payload` 在函数内未定义（双重不可达）；顺序 return 已是确定性证据，无需 AST 级。
- 「`adv_window_days` 零消费」：✅ 复跑成立——仅 config 定义与 `_panel_hash` payload；无动态 `getattr` 读取路径（精化见 R-2：进 hash 不进计算）。

### 5.3 待修正项（Step 2 处置）

- Step 2 复核产出 8 项发现（R-1~R-8，0×P1 / 1×P2 / 7×P3），**全部就地修复于本文档**（§3.1/§3.5/§3.7/§3.9/§6.1/§6.4/§6.5），无代码变更；明细与处置见 §8。

## 6. 对设计的输入

### 6.1 候选技术方案（逐项落点）

| 项 | 候选方案 | 落点 |
|---|---|---|
| E-1 | ① 标定样本改「月度换手/ADV」；② 应用侧把 p 折算为日频当量；③ 保留但输出 `p_support` 分位与 `extrapolated` 标记 | `panels.py::_month_lambda` / `build_daily_panels` |
| E-2 | ① 标定 σ 改 21 日 close-to-close；② 应用 σ 改日内；③ 双口径并列 + 差值告警 | `panels.py::_month_lambda` / 脚本 `sig_m` |
| E-3 | 成本默认 p95（p 与 σ 同步 p95），并输出 `cost_median_bps` 参考 | `panels.py::build_daily_panels` |
| E-4 | `_clip_p` 保留数学模型域，但在 `p>1` 时输出 `capacity_constrained` + `cost_saturated` | `impact.py` + `panels.py` |
| E-5 | 分项：佣金/印花税/过户费/价差；`cost_breakdown_bps` + `cost_total_bps`；印花税按**等价对称口径** stamp_bps/2 计入每边（R-1：`month_trades` 无符号换手，仅卖出腿建模不可实现，须披露） | `panels.py` + `spread.py` 接线 |
| E-6 | `impact_samples` 标记 `usable`；不可用 → `impact_bps_source="unavailable"` + 成本仅费率项 | `panels.py` + `runner.py` |
| E-7 | ① 估计器改滞后一行；② 保留并 docstring 标注 as-of t+1 | `spread.py` |
| E-8 | 把守卫移到 `return` 前，注入 `alignment_identity_failed` | `alignment.py` L207-235 |
| N-1 | 接线 `adv_window_days` 到脚本滚动窗（需脚本可配）或删除配置并改注释 | `config.py` / 脚本 |
| N-2 | 按 `limit_lock` 剔除样本与容量分母，或显式披露未剔除 | `panels.py` / 脚本 |
| N-3 | 报告层标注 net 覆盖 h 集合 | `report.py` |
| N-4 | 拆分 `trigger_rate` / `unavailable_rate` | `runner.py` L688 |

### 6.2 关键约束

- **默认路径逐位不变**仅在「不改默认」项成立；若 E-1/E-2/E-3/E-5 改默认，必须显式声明**读数会变**并给 before/after。
- **无外部依赖新增**：成本分项只需常数与既有 `spread.py`。
- **测试可合成**：E-3/E-4/E-6/E-7/E-8 全部可用合成面板/数组锁定；E-1/E-2/E-5 需真实数据做数值验证，但可先用合成对照验证「口径键」与「一致性断言」。
- **版本位**：默认口径变更 → `3.14.0`；仅健壮性/披露 → `3.13.4`。

### 6.3 风险

| # | 风险 | 缓解 |
|---|---|---|
| R-1 | 真实数据 probe 依赖 `E:\Ashare_data` 与 2023 年分钟数据完整性 | Step 9 前先跑数据可用性检查；不可用则降级为合成 + 披露 |
| R-2 | 默认改 p95 使成本显著上升，既有结论翻转 | before/after 双读数 + CHANGELOG 显式披露；必要时保留 opt-in 回退 |
| R-3 | 成本分项补印花税后，`net(h)` 与 plateau 全部变化 | 分项键先加、合计默认切换需 DESIGN 明确 |
| R-4 | E-7 改滞后一行可能破坏外部调用方 as-of 语义 | 默认仅文档化，另加 `alignment="t"` 可选参数 |
| R-5 | 与 P-047 重复跑真实 probe | 约定 P-046 Step 9 产出 `out/p046_readings.json`，P-047 复用 |

### 6.4 未决项登记（四元块）

- **U-1 E-1 的统一方向**
  - **判据**：月度执行是生产事实（`next_open` 单日成交）→ 应以月度参与率为标定口径；若未来支持分批执行则需日内口径
  - **触发条件**（Step 2 R-5 机械化）：真实数据上 **应用 p95 / 标定 p99 > 3×** 即判支撑域外推成立，改为「标定月度 + 应用月度」（原「分位重叠度 <10%」因重叠度未定义不可操作，已废）
  - **当前倾向**：标定样本改为月度换手/ADV，保留日频样本作诊断
  - **证据等级**：T1-静态
- **U-2 E-2 的 σ 同源选择**
  - **判据**：冲击模型的价格尺度应与收益预测/执行窗口一致；月度执行窗口为 h 日 → 用 h 日 close-to-close
  - **触发条件**：若日内 σ 与 21 日 σ 中位数差 <10%，可仅披露
  - **当前倾向**：统一为 21 日 close-to-close（与 `sig_m` 同源），标定侧同步
  - **证据等级**：T1-静态
- **U-3 E-3 的成本分位**
  - **判据**：与容量 min(regime) 的「最差情形优先」对齐；是否同时保留 median 参考
  - **触发条件**：p95 成本使净收益转负且策略容量本已受限 → 需与用户确认报告主值
  - **当前倾向**：默认 p95（p 与 σ 同步），`cost_median_bps` 作参考
  - **证据等级**：E1-合成 + 待真实
- **U-4 E-4 p>1 的处置**
  - **判据**：p>1 = 单日不可成交，属容量约束而非成本参数
  - **触发条件**：若真实数据 p95 常 >1，则容量函数应改用「可执行比例」而非线性外推
  - **当前倾向**：成本侧保留截断但输出 `cost_saturated`；容量侧输出 `capacity_constrained`
  - **证据等级**：E1-合成
- **U-5 E-5 分项与合计**
  - **判据**：是否需要与 P-040 assumptions 对齐（逐项披露）
  - **触发条件**：若下游只消费 `cost_by_h` 合计，则分项仅披露
  - **当前倾向**：新增 `cost_breakdown_bps`（commission/stamp/transfer/spread/impact），合计保持 `cost_by_h`；印花税按**等价对称口径 stamp_bps/2 每边**（Step 2 R-1：`month_trades` 返回 `dw.abs()` 无符号换手，买卖腿不可分，「仅卖出腿」精确建模不可实现，须披露近似）
  - **证据等级**：T1-静态 + T2（费率已锚定：印花税 0.05% 卖出单边、过户费 0.001% 双边，Step 2 WebSearch 权威源验证）
- **U-6 E-6 降级语义**
  - **判据**：样本不可用时成本应「仅费率、无冲击」还是「整体不可用」
  - **触发条件**：若 `FEE_BPS` 本身可审计，则保留费率项更有信息量
  - **当前倾向**：`impact_bps_source="unavailable"` + 成本=费率项 + warning；不抛错
  - **落点（Step 2 R-8）**：二选一——① builder 侧（[panels.py L640-641](../../backtest/execution/shell/panels.py#L640-L641) warning 后）标记 `samples_usable=False`；② runner 侧（[runner.py L526](../../backtest/execution/shell/runner.py#L526)）加 `p.size>=3` 守卫并捕获 `ValueError` 降级。**倾向 ②**（单点修复，builder 语义不变）
  - **证据等级**：E1-合成
- **U-7 E-7 as-of 语义披露（Step 2 R-3 改框）**
  - **判据**：CS/AR 公式本身即聚合两日估计量（文献语义澄清），前视风险源于「按日对齐 out[t] 含 t+1」的实现选择，非公式错误 → 框架从「时点修正」改为「**as-of 语义披露**」
  - **触发条件**：若未来作为日频 as-of 特征接入消费点，必须先裁决对齐语义（文档化或滞后一行）
  - **当前倾向**：默认文档化（docstring 标注 out[t] 含 t+1 信息）+ 可选 `shift=1`；不改默认数值
  - **证据等级**：E1-合成 + T2（CS/AR 公式级核验）
- **U-8 E-8 守卫接线**
  - **判据**：恒等式失败是否应阻断落盘（脚本已 exit 2）
  - **触发条件**：无（纯 bug）
  - **当前倾向**：return 前注入 `alignment_identity_failed`，md 顶部警示不变
  - **证据等级**：T1
- **U-9 版本位与默认切换**
  - **判据**：E-1/E-2/E-3/E-5 是否全部默认切换
  - **触发条件**：若任一默认切换 → minor；否则 patch
  - **当前倾向**：**3.14.0（minor）**，CHANGELOG 显式列 before/after 与回退方式
  - **证据等级**：T1

### 6.5 测试矩阵（Step 9 红→绿计划）

| 用例 | 覆盖 | 断言要点 |
|---|---|---|
| T046-1 | E-1 口径 | 标定样本 `horizon` 标记为月度；`p_cost` 与样本同口径（或显式换算比） |
| T046-2 | E-1 支撑域 | 应用 p 超出标定 p 上分位 → `p_support_extrapolated=True` |
| T046-3 | E-2 σ 同源 | 标定 σ 与 `sig_m` 同定义；构造隔夜跳空序列，二者差 <1e-12（同源时） |
| T046-4 | E-3 分位 | 合成重尾 p → `cost_p95_bps > cost_median_bps`；且 p95 用于 `cost_by_h` |
| T046-5 | E-3 凸性 | 单点 median 成本 < p95 点成本（严格） |
| T046-6 | E-4 截断 | `p=1` 与 `p=2` 成本相同但 `cost_saturated=True`；容量侧 `capacity_constrained=True` |
| T046-7 | E-5 分项 | `cost_breakdown_bps` 五键齐全；印花税按等价对称口径每边 stamp_bps/2 >0（Step 2 R-1：无符号换手下「卖出腿>0/买入腿=0」断言不可实现，作废） |
| T046-8 | E-5 价差 | spread 接入后 `cost_total = fee + stamp + transfer + spread + impact`（容差 1e-12） |
| T046-9 | E-6 空样本 | 空 `impact_samples` → 不抛错，`impact_bps_source="unavailable"` |
| T046-10 | E-6 常数样本 | 常数冲击 → 同上 + warning 指向样本不足 |
| T046-11 | E-7 CS | 条件断言（依 U-7 裁决，Step 2 R-6）：默认文档化 → 「默认 out[0] 现状锁定（仍含 t+1）+ `shift=1` 时仅改 t+1 → out[t] 不变」；若改滞后 → 「仅改 t+1 → out[t] 不变；仅改 t → 变」 |
| T046-12 | E-7 AR | 同 T046-11 条件断言 |
| T046-13 | E-8 守卫 | 构造残差 ≠0 的 totals → 生产 payload 含 `alignment_identity_failed`，md 顶部警示 |
| T046-14 | N-1/N-4 | `adv_window_days` 生效（接线）或字段删除（断言随之二选一，依 DESIGN 裁决，Step 2 R-6）；`trigger_rate` 与 `unavailable_rate` 分离 |
| T046-15 | N-3 披露（Step 2 R-6 补归属） | net(h) 输出含覆盖 h 集合标注（如 `net_horizons`），与 `COST_HORIZONS` 及实际成本覆盖一致；N-2 测试随其裁决方向另行登记（本批不预设） |

### 6.6 before/after 读数（当前 = before；after 待 Step 9）

| 项 | before（Step 1 实测/静态） | after（Step 9 计划） | 工件 |
|---|---|---|---|
| E-3 成本低估倍数 | 合成 **4.78×**（p95/median 点成本） | 真实数据 p95/median 比 + `cost_by_h` 变化 | `out/p046_probe.json`；Step 9 `out/p046_readings.json` |
| E-4 截断 | `p=2` 成本 = `p=1` 成本（0.01） | `cost_saturated` / `capacity_constrained` 双标记 | 同上 |
| E-6 空样本 | `ValueError: 参与率不能为空` | 降级为 `unavailable`（不抛错） | 同上 |
| E-6 常数样本 | `ValueError: 无可用模型（CV 全部非有限）` | 降级 + warning | 同上 |
| E-7 CS t0 | `4.48e-05` → 改 t+1 后 `4.53e-03` | 修后 `out[t]` 对 t+1 不敏感 | 同上 |
| E-7 AR t0 | `3.63e-03` → 改 t+1 后 `0.0` | 同上 | 同上 |
| E-8 | 守卫不可达（代码） | 生产 payload 可注入 | 单测 T046-13 |
| E-1/E-2/E-5 | 静态口径差（日/月、日内/21 日、分项缺失） | 真实数据分位与分项占比 | Step 9 |

## 7. 参考文献

1. Almgren, R., Thum, C., Hauptmann, E., Li, H. (2005). Direct Estimation of Equity Market Impact. *Risk*.
2. Corwin, S. A., Schultz, P. (2012). A Simple Way to Estimate Bid-Ask Spreads from Daily High and Low Prices. *Journal of Finance*.
3. Abdi, F., Ranaldo, A. (2017). A Simple Estimation of Bid-Ask Spreads from Daily Close, High, and Low Prices. *Review of Financial Studies*.
4. Amihud, Y. (2002). Illiquidity and Stock Returns. *Journal of Financial Markets*.
5. Novy-Marx, R., Velikov, M. (2016). A Taxonomy of Anomalies and Their Trading Costs. *Review of Financial Studies*.
6. Frazzini, A., Israel, R., Moskowitz, T. (2018). Trading Costs. Working paper.
7. 财政部、税务总局公告 2023 年第 39 号（证券交易印花税减半征收，2023-08-28 起）。
8. 仓内：[v3.8.0 RESEARCH](../../docs/research/RESEARCH_V3.8.0_EXECUTION_CAPACITY.md)、[v3.8.0 EXECUTION](../../docs/EXECUTION_V3.8.0_EXECUTION_CAPACITY.md)、[P-044 RESEARCH](../p044-signal-return-alignment/RESEARCH.md)。

---

## 8. Step 2 异构复核记录（2026-12-05）

- **复核模型**：GLM-5.3-Flash（Step 1 调研：DeepSeek-V4.1-Flash → RULE-5 异构成立）。
- **复核方法**：① E-1~E-8 + N-1~N-4 逐项回读行号与断言（spread.py / panels.py / runner.py / alignment.py / impact.py / 脚本 / config.py）；② `pipeline["spread"]` / `adv_window_days` 全仓 grep 复跑；③ 2 次 WebSearch 权威源验证（印花税公告 2023 年第 39 号、中国结算过户费 2022-04-29）；④ CS/AR/Almgren/NMV 文献语义公式级核验；⑤ 探针读数（`out/p046_probe.json`）复用复核；⑥ R7「min(regime) 最差情形优先」出处证实（v3.8.0 RESEARCH L244）。

### 8.1 复核发现与处置（0×P1 / 1×P2 / 7×P3，全部就地修复，无代码变更）

| # | 级别 | 发现 | 处置 |
|---|---|---|---|
| R-1 | **P2** | E-5/U-5/T046-7 的「印花税仅卖出腿」断言不可实现：`month_trades` 返回 `dw.abs()` 无符号换手（[脚本 L146-149](../../scripts/verify_capacity_impact.py#L146-L149)），成本公式仅消费总换手，买卖腿不可分 | 改为等价对称口径 stamp_bps/2 每边 + 披露；§3.5/§6.1/§6.4/§6.5 同步改写 |
| R-2 | P3 | N-1 精化：`adv_window_days` 第三处出现是 `_panel_hash` payload（[panels.py L547-557](../../backtest/execution/shell/panels.py#L547-L557)），**进 hash 不进计算**——改配置会改变 panel_hash 但不改读数（hash 与计算脱钩） | §3.9 补精化注记 |
| R-3 | P3 | E-7 文献语义澄清：CS β_t 与 AR S² 原文均为聚合两日估计量，公式本身即使用相邻两日；前视风险源于「按日对齐 out[t] 含 t+1」的实现选择，非公式错误 | §3.7 补澄清；U-7 框架改「as-of 语义披露」 |
| R-4 | P3 | E-5 费率锚定：印花税 0.05% 卖出单边（公告 2023 年第 39 号，2023-08-28 减半）✅、过户费 0.001% 双边（中国结算 2022-04-29 下调 50%）✅；典型双边合计 ≈10.2 bps vs `FEE_BPS=10/边`（双边 20 bps）约 2× 偏保守；fee 高估与价差/印花税缺项低估并存，净方向不可判定 | §3.5 费率量级锚定 |
| R-5 | P3 | U-1 判据「分位重叠度 <10%」不可操作（重叠度未定义） | 改机械可算判据：应用 p95 / 标定 p99 > 3× 即判外推 |
| R-6 | P3 | 测试矩阵条件化与盲区：T046-11/12 断言依赖 U-7 方向（默认文档化时「修后不变」恒假）；T046-14 的 N-1 部分依赖接线/删除裁决；N-3 无测试归属 | §6.5 条件注记 + 新增 T046-15 |
| R-7 | P3 | §3.1 E-1 静态读数「（可达 10%~50%+）」为无证据推测（21× 为量级估计，真实分位须 Step 9） | 删推测数值，留实测占位 |
| R-8 | P3 | U-6 降级落点未定（builder 标记 vs runner 守卫二选一未指明） | 补落点：倾向 runner 侧 `p.size>=3` 守卫捕获降级（单点修复） |

### 8.2 声明验证结果（对应 §5.1/§5.2）

- ✅ WebSearch 权威源：印花税（财政部 税务总局公告 2023 年第 39 号）、过户费（中国结算 2022-04-29）。
- ✅ 公式级核验：CS/AR 实现与原文估计量定义一致（R-3）；sqrt 冲击形式与 Almgren et al. (2005) 标准结果一致（数值拟合留 Step 9）。
- ✅ 技术声明复跑：`pipeline["spread"]` 零消费成立（仅装配行 + 无关同名键）；`adv_window_days` 零计算消费成立（进 hash，R-2）；E-8 守卫 return 后死代码 + `payload` 未定义双重不可达成立；E-1「~21×」维持量级上限估计，真实分位留 Step 9。

### 8.3 裁决维持与更新

- **维持**：方案 C 分类裁决；默认切换 → **3.14.0（minor）**；E-6 降级不崩溃（U-6）；E-7 默认文档化 + 可选 `shift=1`（U-7，框架更新为 as-of 语义披露）；E-8 守卫接线（U-8）。
- **更新**：E-5 印花税从「仅卖出腿」改为**等价对称口径 stamp_bps/2 每边**（R-1）；U-1 判据机械化（R-5）；U-6 落点倾向 runner 守卫（R-8）。

### 8.4 结论

**PASS_WITH_FIXES**：0×P1、1×P2（R-1）、7×P3（R-2~R-8），全部就地修复并落本节；RESEARCH 升 **v1.1 verified**。Step 2 完成，可进入 Step 3（DESIGN）。
