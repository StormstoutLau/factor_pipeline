# 调研文档：P-029 反向因果诊断（lead-lag / pre-trend / PIT 审计）

---

id: p029-reverse-causality-diagnostics-RESEARCH
type: design
version: 1.1
status: verified
date: 2026-12-08
depends: [p028-eiv-applicability-audit-SESSION, p044-signal-return-alignment-DESIGN]
upstream: null
---

> **Feature**：反向因果诊断（Wave 1 低风险可选模块）——① lead-lag 双侧读数；② pre-trend 漂移读数；③ PIT 审计；仅诊断、不构成因果识别、独立入口、默认关、零新增运行时依赖。
> **状态**：verified（v1.1，2026-12-08：Step 2 独立复核 PASS_WITH_FIXES——0×P1 / 2×P2 / 2×P3，S2-1~S2-4 已订正，记录 §9；v1.0 为 Step 1 调研）
> **Spec 步骤**：Step 1-2
> **批次档位**：**T1**（新增 `scripts/` + `tests/`，属 Layer-1；依据 `spec/SPEC_PROCESS.md` §批次档位与裁剪理由）
> **基线**：v3.17.1，全量 **2538 passed / 36 skipped / 0 failed**（`out/p037_step9_full.log`）
> **输入依据**：[内生性治理分析 §12](../../docs/analysis/ENDOGENEITY_PREMIUM_GOVERNANCE_ANALYSIS.md#L455-L564)（P-028 审计结论 + 三波顺序）；`docs/PROGRESS.md` P-029 行

---

## 1. 调研目标

**核心问题**：

1. 在当前仓库与数据条件下，lead-lag、pre-trend、PIT 三项诊断分别能回答什么、不能回答什么？哪些已有实现可复用？
2. PIT 审计的证据边界在哪里——现有 PIT 契约、数据加载 API、构造输入元数据分别缺什么？
3. 独立只读诊断的最小实现形态（脚本 / 测试 / 输出 / 默认关）与「支持 / 不支持 / 不可判定」三态判定应如何约束，才能不重蹈 E5「启发式冒充识别」？

**范围**：只读诊断脚本 + 单元测试 + 证据工件；不修改 `fit/transform`、不新增 τ 消费者、不接生产编排、不新增依赖。

## 2. 调研方法

### 2.1 工具与通道

| 通道 | 用途 | 查询 / 读取 |
|---|---|---|
| 本仓检索（Grep / Read / Glob） | 代码事实、数据路径、已有诊断 | `lead_lag` / `Granger` / `pre_trend` / `point_in_time` / `as_of` / `loaded_at` |
| Crossref（`mcp_paper-search`） | DOI 元数据 | Granger 1969、Banz-Breen 1986 |
| WebSearch | DOI 元数据降级通道 | Toda-Yamamoto 1995、Freyaldenhoven et al. 2019、Lo-MacKinlay 1990、Newey-West 1987、Künsch 1989 |
| 本仓 E1 探针 | 数据面 / PIT 时滞 / lead-lag / pre-trend | `out/p029_probe.py`、`out/p029_probe2.py`、`out/p029_probe.json`、`out/p029_readings.json` |

**降级链（F3）**：
- Step 1 记录：Crossref 标题检索对 Toda-Yamamoto 1995、Freyaldenhoven et al. 2019、Lo-MacKinlay 1990 返回空 → 降级 WebSearch；三条均命中出版社 / RePEc / AEA 页面并取得 DOI。
- **Step 2 复测订正（S2-2）**：以相同标题查询词重跑 Crossref，Toda-Yamamoto 1995 与 Lo-MacKinlay 1990 均可直接命中（Step 1 的「返回空」为通道瞬时偏差，非事实）；Freyaldenhoven et al. 2019 复测 Crossref 仍空，WebSearch（AEA 官方页）为最终通道。最终口径：**7/7 条均经 Crossref 或官方页可解析**。
- Crossref 对 Granger 1969、Banz-Breen 1986 直接命中（Step 1 与 Step 2 一致）。
- 未出现「工具失败静默跳过」；无未取证条目。

### 2.2 调研范围与排除

- 代码基线：`196f18d`（v3.17.1，P-037 收口后）；读取日 **2026-12-08**。
- 外部文献：只收方法学一手来源（T1）；不引用二手综述转述数字。
- 排除：因果识别/IV 有效性检验（P-028 已裁决外部 IV 不可得；P-029 仅诊断）；IPCA/DML/贝叶斯收缩（P-030）；外部因子构造算法本身的代码审计（职责外，见 §6.2）。

## 3. 调研发现

### 3.1 本仓代码事实（F-1~F-11）

| # | 事实 | 证据（文件:行） |
|---|---|---|
| F-1 | 已有 E4 Granger 诊断：`TodaYamamotoGrangerTester` 做 ADF→VAR(p+d)→双向 Wald；定位「伪回归初筛」 | [toda_yamamoto.py](../../backtest/granger_attribution/toda_yamamoto.py#L21-L45)、[#L47-L126](../../backtest/granger_attribution/toda_yamamoto.py#L47-L126) |
| F-2 | E4 默认关：`PipelineV2Config.enable_granger_attribution=False`；`check_granger_causality` 关闭时返回 `None`；生产编排无调用（仅方法定义 + 测试） | [pipelines_v2.py](../../pipelines_v2.py#L558-L562)、[#L2006-L2054](../../pipelines_v2.py#L2006-L2054)、[test_granger_attribution.py](../../tests/test_backtest/test_granger_attribution.py#L195-L242) |
| F-3 | E4 的方法边界：`contemporaneous_causality='unidentified'`；短样本 T<20 返回 NaN；bootstrap 用全局 `np.random.choice`（未固定 seed，复现性弱） | [toda_yamamoto.py](../../backtest/granger_attribution/toda_yamamoto.py#L64-L78)、[#L173-L219](../../backtest/granger_attribution/toda_yamamoto.py#L173-L219)、[#L233](../../backtest/granger_attribution/toda_yamamoto.py#L233) |
| F-4 | E4 只给「前 p 阶联合 Wald」读数，**无逐 lag 的 lead-lag 剖面**、无 HAC/区块 bootstrap 置信区间、无 horizon 对齐口径 | `toda_yamamoto.py` 全文；无 `lead_lag` / `corr` 诊断 |
| F-5 | **无 pre-trend 实现**：全仓 `pre_trend` / `pretrend` 0 命中；E4 也不做构造窗口漂移 | Grep 结果（2026-12-08） |
| F-6 | 执行层 PIT 契约存在但不覆盖构造输入：`validate_pit` 只校验「声明 + 执行时点」；`data_contract._pit_checks` 只校验首个非空日 ≥ `list_date`；`factor_availability` 只写入 alignment 元数据 | [alignment.py](../../backtest/alignment.py#L197-L222)、[data_contract.py](../../backtest/data_contract.py#L591-L624)、[engine.py](../../backtest/engine.py#L95-L119) |
| F-7 | 因子加载 **无 `as_of`**：`FactorPivotAdapter.get_pivoted` / `CachedDataLoader.get_pivoted_factors` 签名无 `as_of`；长表 PIVOT 取 `MAX(loaded_at)`（最新修订，不按决策时点截断）；宽表路径完全忽略 `loaded_at` | [factor_pivot.py](../../backtest/factor_pivot.py#L50-L76)、[#L178-L219](../../backtest/factor_pivot.py#L178-L219)、[cached_data_loader.py](../../backtest/cached_data_loader.py#L128-L151) |
| F-8 | 价格加载 **有 `as_of`**：`get_price_matrix(..., as_of=None)`；因子缓存 `db_loaded_at_max` 在 adapter 不支持时回退 `"unknown"` | [cached_data_loader.py](../../backtest/cached_data_loader.py#L153-L181)、[factor_cache.py](../../backtest/factor_cache.py#L221-L230) |
| F-9 | 构造输入/原始财务是「已对齐交易日」的宽面板，**无公告日/修订日字段**；`raw_fundamentals` 120 个 pkl 全量扫描 120/120 可读、**0 个** announce/publish/report/notice/update 类列名；旧 pandas `StringDtype` pickle 不能直接读，已有转换脚本产出 parquet | `E:\Ashare_data\raw_fundamentals\**`；`out/p029_raw_scan.json`；[convert_legacy_pickles.py](../../scripts/convert_legacy_pickles.py#L2-L35) |
| F-10 | 时序约定：`compute_ic_series` 用 `factor[:, t]` 对 `returns[:, t+1]`；P-044 明示 `same_close/next_open/next_close` 三口径与 `signal t → 执行 → 收益窗口` | [factor_metrics.py](../../backtest/factor_metrics.py#L109-L180)、[alignment.py](../../backtest/alignment.py#L1-L14) |
| F-11 | 无新增依赖压力：E4 已用 `statsmodels`（VAR/adfuller）；HAC 可用 `statsmodels`，区块 bootstrap 可用 numpy 自实现 | `toda_yamamoto.py` import 段；`requirements.lock` |

### 3.2 数据面事实（D-1~D-6，E1 实测）

| # | 事实 | 读数 |
|---|---|---|
| D-1 | L2 缓存（2023 全年）：`LT_debt_ratio` 5589×242（2023-01-03~12-29）；`UTR_turnover` 5659×12（月末）；`close` 242×5381 | `out/p029_probe.json` |
| D-2 | 转换后构造因子（2020-2026）：`LT_debt_ratio` / `debt_ratio` / `current_ratio` 均 1464×6231（2020-01-02~2026-01-15）；`ocf_yoy_processed` 1190×6507（~2025-12-22）；`UTR_turnover` 72×5659（2020-02-29~2026-01-31） | `out/p029_probe.json` |
| D-3 | 市场数据：`market_value.csv` 1470×5684（2020-01-02~**2026-01-23**）；`stock_close.pkl` 1475×5688（~2026-01-30）；`stock_ind.pkl` 3510×5344（2009-01-05~**2023-06-13**，行业名）；`barra_df_tl.pkl` 为 173 个日期的 Series（2009-01-23~**2023-05-31**） | `out/p029_probe.json` |
| D-4 | P-026 的「数据止点」判断被实测证实：市值止于 2026-01-23、barra 止于 2023-05-31、行业止于 2023-06-13 → 2023-07 之后行业控制不可用 | 同上；`docs/PROGRESS.md` P-026 行 |
| D-5 | 旧 pickle 兼容性：`pd.read_pickle` 对 `construction_factors/*.pkl` 抛 `TypeError`（旧 `StringDtype` 三参构造）；转换脚本可用兼容 Unpickler 读出 1464×6231 面板；`raw_fundamentals` 120 文件全量扫描 0 个公告/发布类列名 | `out/p029_probe.json`；`out/p029_raw_scan.json`；`scripts/convert_legacy_pickles.py` |
| D-6 | 2023 缓存窗口内公共股票 5381 只；因子 NaN 5.12%、价格 NaN 3.34% | `out/p029_readings.json` |

### 3.3 外部方法学锚点（E-1~E-7）

| # | 文献 | 年份 / 出处 | ID | 关键结论 / 对本批用途 | 状态 |
|---|---|---|---|---|---|
| E-1 | Granger, C. W. J. *Investigating Causal Relations by Econometric Models and Cross-spectral Methods* | 1969, Econometrica 37(3), 424-438 | DOI 10.2307/1912791 | Granger 因果的原始定义；仅预测性领先，不等于结构因果 | Crossref 命中（T1） |
| E-2 | Toda, H. Y. & Yamamoto, T. *Statistical inference in vector autoregressions with possibly integrated processes* | 1995, Journal of Econometrics 66(1-2), 225-250 | DOI 10.1016/0304-4076(94)01616-8 | 已有 E4 的方法来源；VAR(p+d) 避免单位根伪回归 | WebSearch 命中（T1；Crossref 标题检索空） |
| E-3 | Lo, A. W. & MacKinlay, A. C. *When Are Contrarian Profits Due to Stock Market Overreaction?* | 1990, Review of Financial Studies 3(2), 175-205 | DOI 10.1093/rfs/3.2.175 | 横截面 lead-lag / 交叉自协方差可使组合策略获利；lead-lag 剖面需区分自身与交叉效应 | WebSearch 命中（T1） |
| E-4 | Freyaldenhoven, S., Hansen, C. & Shapiro, J. M. *Pre-event Trends in the Panel Event-Study Design* | 2019, American Economic Review 109(9), 3307-3338 | DOI 10.1257/aer.20180609 | pre-trend 会破坏事件研究解释；pre-trend 本身不能作为因果识别 | WebSearch 命中（T1） |
| E-5 | Banz, R. W. & Breen, W. J. *Sample-Dependent Results Using Accounting and Market Data: Some Evidence* | 1986, Journal of Finance 41(4), 779-793 | DOI 10.1111/j.1540-6261.1986.tb04548.x（JSTOR 10.2307/2328228） | 会计数据回填造成 look-ahead bias 与事后选择偏差，直接改变结论 → PIT 审计的必要性 | Crossref 命中 + 摘要（T1） |
| E-6 | Newey, W. K. & West, K. D. *A Simple, Positive Semi-Definite, Heteroskedasticity and Autocorrelation Consistent Covariance Matrix* | 1987, Econometrica 55(3), 703-708 | DOI 10.2307/1913610 | lead-lag 相关/回归的 HAC 标准误 | WebSearch 命中（T1） |
| E-7 | Künsch, H. R. *The Jackknife and the Bootstrap for General Stationary Observations* | 1989, Annals of Statistics 17(3), 1217-1241 | DOI 10.1214/aos/1176347265 | 区块 bootstrap 处理时序相关；用于 lead-lag CI 的稳健替代 | WebSearch 命中（T1） |

### 3.4 E1 探针读数（2026-12-08，只读）

> 探针为**单因子描述性读数**，不是确认性检验；不外推到全因子池，也不构成因果结论。

| # | 读数 | 值 | 工件 |
|---|---|---|---|
| R-1 | PIT 变更时滞（`LT_debt_ratio`，相对上一季度末） | 中位 **31 d**，p10 22 d，p90 62 d；≤5 d **1.05%**，≤15 d **4.32%**，≥45 d **40.5%**；5689 只 / 81373 次变更 | `out/p029_readings.json` |
| R-2 | PIT 变更时滞（原始 `accounts_receiv`，**前 500 列子样本**，482 只） | 中位 **31 d**，p10 22 d，p90 63 d；≤5 d **1.43%**，≤15 d **4.86%**，≥45 d **42.5%** | 同上 |
| R-3 | `UTR_turnover` 月末更新滞后 | 28–31 d（相对上一个月末），无「当月内提前」迹象 | 同上 |
| R-4 | 日频 lead-lag（`LT_debt_ratio` 均值 vs 等权市场收益，k=−10..+10） | 最大 \|corr\| **0.046**（k=0）；k=+1..+10 区间 **0.0212–0.0385**；k=−1..−10 区间 0.0074–0.0416；n≈231–241 | 同上 |
| R-5 | 月频 lead-lag（`UTR_turnover` 均值 vs 等权市场收益，k=−3..+3） | k=−3 **−0.094**、k=0 **−0.233**、k=+1 **+0.190**、k=+3 **−0.219**；n=69–72；符号交替，未做 HAC/ bootstrap | 同上 |
| R-6 | pre-trend：因子暴露均值（60 d 滚动线性趋势 R²） | 中位 **0.619**；**60.7%** 窗口 R²>0.5（183 窗） | 同上 |
| R-7 | pre-trend：多空收益（60 d 滚动线性趋势 R²） | 中位 **0.008**；0% 窗口 R²>0.5（182 窗） | 同上 |

**解读边界**：
- R-1/R-2 的「季度末」是公告滞后代理，不是真实公告日；≤5 d 的 1.05%/1.43% 需逐案核查，不能直接判 look-ahead。
- R-5 的符号交替可能来自月度季节性/均值回复；n≈70，未做 HAC，不得据此宣称反向因果。
- R-6 的强暴露漂移与 R-7 的弱溢价漂移并存：更像会计比率的水平漂移，而非「溢价可预测性」。

## 4. 综合分析

### 4.1 关键发现总结

1. **E4 可复用但不足以覆盖 P-029**：它提供双向 Granger Wald，但无逐 lag 剖面、无 HAC/区块 bootstrap、无 horizon 口径，也不做 pre-trend/PIT。 [置信度 ★★★★★]
2. **PIT 缺口是结构性的**：因子加载 API 无 `as_of`，缓存来源 `db_loaded_at_max` 为 unknown，长表取最新 `loaded_at`、宽表忽略修订；构造输入无公告日字段。 → PIT 审计的诚实结论应允许「不可判定」。 [★★★★★]
3. **数据足以做 2020-2026 诊断**：转换后构造因子与价格覆盖 2020-2026；但行业/ barra 止于 2023-06，2023-07 之后只能做无行业控制或披露受限。 [★★★★★]
4. **单因子 E1 读数**：暴露漂移强（R² 0.619）、溢价漂移弱（0.008）；日频 lead-lag 相关 ≤0.046；月频 UTR 有交替符号（−0.233/+0.190），但样本仅约 70 个月，需稳健 CI。 [★★★★☆]
5. **PIT 时滞总体接近公告节奏**（中位 31 d），但 1–5% 的早变更与缺失公告字段使「支持 PIT」不可证；结论倾向「不可判定 + 可疑清单」。 [★★★★☆]

### 4.2 技术 landscape（现有 vs 本批需要）

| 能力 | 现有 | P-029 需要 | 结论 |
|---|---|---|---|
| 双向 Granger（VAR/Wald） | E4 `TodaYamamotoGrangerTester` | 可复用为「联合检验」读数 | **复用**，不重写 |
| 逐 lag / horizon lead-lag | 无 | corr(f_t, r_{t+k}) 与 corr(r_t, f_{t+k})，含 HAC / 区块 bootstrap | 新增纯函数 |
| Pre-trend | 无 | 滚动趋势 R² / 斜率 + 事件窗口描述 | 新增纯函数 |
| PIT 执行契约 | `validate_pit` / `data_contract` / alignment | 保留 | **不改** |
| PIT 构造审计 | 无 | API 静态审计 + 变更时滞 + 首日 vs list_date | 新增只读审计 |
| 真实数据入口 | L2 缓存仅 2023；转换 parquet 2020-2026 | 独立脚本读取转换 parquet / Ashare | 新增脚本 |

### 4.3 研究空白

- 仓库没有「因子构造输入是否 point-in-time」的可重放审计；现有 PIT 只覆盖执行层声明与上市日。
- 没有 lead-lag 的稳健推断层（HAC/区块 bootstrap），E4 的 Wald p 值不足以描述逐 lag 形态。
- 没有 pre-trend 的操作化定义（暴露漂移 vs 溢价漂移 vs 事件窗口）。

## 5. 幻觉抑制审查（Step 2 待执行）

### 5.1 文献验证（读取日 2026-12-08；Step 1 解析 + Step 2 独立复核）

| 引用 | DOI | 验证方式（Step 1 / Step 2 复测） | 状态 |
|---|---|---|---|
| Granger 1969 | 10.2307/1912791 | Crossref 标题检索命中（Econometrica 37(3), 424；Step 1/2 一致） | ✅ 已验证（T1） |
| Toda-Yamamoto 1995 | 10.1016/0304-4076(94)01616-8 | Step 1 记录 Crossref 空 → WebSearch（RePEc）；**Step 2 复测同词 Crossref 命中第 1 条**（JoE 66(1-2), 225-250，4335 引用）——Step 1 记录为通道瞬时偏差（S2-2） | ✅ 已验证（T1） |
| Lo-MacKinlay 1990 | 10.1093/rfs/3.2.175 | Step 1 记录 Crossref 空 → WebSearch（RFS 3(2), 175-205）；**Step 2 复测同词 Crossref 命中**（含 NBER WP 10.3386/w2977）——同上（S2-2） | ✅ 已验证（T1） |
| Freyaldenhoven et al. 2019 | 10.1257/aer.20180609 | Crossref 空（Step 1/2 复测一致）→ WebSearch（AEA 官方页，AER 109(9), 3307-3338） | ✅ 已验证（T1） |
| Banz-Breen 1986 | 10.1111/j.1540-6261.1986.tb04548.x | Crossref 命中（JF 41(4), 779；JSTOR 双 DOI 10.2307/2328228；Step 1/2 一致） | ✅ 已验证（T1） |
| Newey-West 1987 | 10.2307/1913610 | 全标题 Crossref 查询返回空（Step 1；主代理 Step 2 复测同词仍空；复核员声明其查询词可命中但未提供查询词，**分歧保守记录**）→ DOI 经 WebSearch（Stata 官方手册引用页：Econometrica 55(3), 703-708）解析 | ✅ 已验证（T1，通道=官方手册引用） |
| Künsch 1989 | 10.1214/aos/1176347265 | Step 1 经 WebSearch（Project Euclid）；Step 2 复测 Crossref 命中（Ann. Statist. 17(3), 1217-1241，含摘要） | ✅ 已验证（T1） |

### 5.2 技术声明验证

| 声明 | 来源 | 状态 |
|---|---|---|
| 因子加载无 `as_of`、价格加载有 `as_of` | 本仓签名（E1 静态） | ✅ 已读码 |
| 长表 PIVOT 取 `MAX(loaded_at)`、宽表忽略修订 | `factor_pivot.py` L178-219 / L128-176 | ✅ 已读码 |
| 构造输入无公告日字段 | `raw_fundamentals` 120 文件全量扫描（`out/p029_raw_scan.json`：120/120 可读，0 个 announce 类列） | ✅ 已读（120/120） |
| 行业/ barra 止点 | `out/p029_probe.json` 实测 | ✅ 已实测 |
| PIT 变更时滞读数 | `out/p029_readings.json`（可重放脚本） | ✅ 已实测（描述性） |
| lead-lag / pre-trend 读数 | 同上 | ✅ 已实测（单因子、非确认性） |

### 5.3 待修正项

- [x] Step 2 独立复核 DOI 元数据（作者/年份/卷期/页码至少两项一致）——7/7 通过（§9）。
- [x] Step 2 复核 R-1/R-2 的「季度末代理」是否被误写为真实公告日——未误写（复核口径 ② 通过）；R-2 已补子样本注记。
- [x] Step 2 复核「120 文件无公告字段」是否覆盖所有子目录——独立 Glob 计数 120 与 scan JSON 一致。

## 6. 对设计的输入

### 6.1 可用技术方案

| 方案 | 形态 | 优点 | 代价 / 风险 | 裁决倾向 |
|---|---|---|---|---|
| **A. 独立只读脚本 + 纯函数 + 单测** | `scripts/p029_reverse_causality.py`（CLI）+ `tests/test_backtest/test_p029_reverse_causality.py` | 满足「独立入口 + 默认关 + 零依赖」；可重放 JSON/MD；不碰生产 | 需维护一个脚本入口 | **推荐** |
| B. 扩展 E4 类 | 在 `TodaYamamotoGrangerTester` 加 lead-lag 剖面 | 复用现有类 | 改变 E4 公开契约；把 PIT/pre-trend 塞进 Granger 类，职责混杂 | 否决（可复用 E4 做联合读数，不扩契约） |
| C. 新建 `backtest/` 诊断模块 + 配置开关 | 与 pipeline 同级 | 未来可接线 | 触碰生产包与配置面，违反 Wave 1「独立入口、默认关」最小化 | 否决（留待独立立项） |
| D. 纯研究备忘录 | 无代码 | 成本最低 | 无法给出可重放读数，不满足验收②③④ | 否决 |

### 6.2 关键约束

1. **时序口径**：lead-lag 的 k 必须显式定义（k>0 = 因子领先收益；k<0 = 收益领先因子）；收益使用 P-044 的 `factor[t] → returns[t+1]` 起点，禁止用同期收益冒充预测。
2. **职责边界**：外部 `Factor_Trading` 的构造算法与公告日对齐不在本仓可改范围（职责外）；本仓只能审计「拿到的输入 + 加载 API + 缓存来源」，因此 PIT 结论允许「不可判定」。
3. **能力边界**：数据中没有公告日/修订日字段，不能用现有文件证明 PIT；只能做时滞分布 + 可疑清单 + provenance 审计。
4. **默认关**：脚本不被 `fit/transform`、pipeline、τ 融合调用；无配置开关新增。
5. **零新增依赖**：`statsmodels` / `scipy` / numpy / pandas 已存在；区块 bootstrap 用 numpy 实现。
6. **结论三态**：每项诊断输出 `supported / not_supported / undetermined` + 证据字段；禁止把「不显著」写成「无反向因果」。
7. **不做多重检验救赎**：多因子扫描需预注册 lag/factor 集；本批不宣称全因子显著性。

### 6.3 风险

| # | 风险 | 缓解 |
|---|---|---|
| RK-1 | 重叠 horizon / 自相关导致伪显著 | HAC（Newey-West）或区块 bootstrap（Künsch）；报告 CI 与有效样本 |
| RK-2 | 月频样本短（n≈70）功效低 | 只报点估计 + CI；结论允许「不可判定」 |
| RK-3 | 「季度末代理」把合法早公告误判为 look-ahead | 输出可疑清单，逐案核查；不在脚本内自动定罪 |
| RK-4 | 因子暴露漂移是会计比率水平变化，不是因果 | pre-trend 只做描述；与溢价漂移分列 |
| RK-5 | 旧 pickle 兼容性 | 只读转换后 parquet，不改源文件 |
| RK-6 | 行业控制 2023-07 后缺失 | 披露控制可用窗口；不把无控制结果当因果 |

### 6.4 未决项登记（四元块）

| # | 未决项 | 判据 | 触发条件 | 当前倾向 | 证据等级 |
|---|---|---|---|---|---|
| U-1 | pre-trend 的操作化定义 | DESIGN 写明「暴露漂移 + 溢价漂移 + 事件窗口」三读数或明确裁剪 | Step 3 决策表定稿 | 三读数并列，事件窗口可选；不做因果解释 | E1（探针）+ 判断 |
| U-2 | PIT 早变更（≤5 d）是否定罪 | 逐案核查公告日；无公告字段则只能标记 suspicious | 用户要求 PIT 确定结论时 | 结论 `undetermined` + 可疑清单；不定罪 | E1（R-1/R-2） |
| U-3 | 因子序列口径 | 明确「暴露均值」与「多空收益」两口径并分别报告 | Step 3 | 两口径并列；不混用 | E1（R-4~R-7） |
| U-4 | HAC vs 区块 bootstrap | DESIGN 给出默认与可选；性能预算可接受 | Step 3-4 | 默认 HAC，bootstrap 可选；seed 固定 | 待核 |
| U-5 | UTR 月频 lead-lag 的显著性 | 加 HAC/ bootstrap 后 CI 是否含 0 | Step 9 实测 | 当前符号交替，倾向「不宣称显著」 | E1（R-5） |
| U-6 | 行业/barra 止点导致的控制缺失 | 诊断窗口 ≤2023-06 或显式披露无控制 | Step 3 | 2023 H1 有控制；之后披露受限 | E1（D-3/D-4） |
| U-7 | 数据源选择（缓存 vs 转换 parquet） | 脚本读取路径固定且可重放 | Step 3 | 用 `_converted` parquet + `stock_close.pkl`；缓存仅 2023 | E1（D-1/D-2） |
| U-8 | 三态判定规则 | DESIGN 写死阈值（如 CI 含 0 → not_supported；数据缺失 → undetermined） | Step 3 | 判定规则与字段先冻结，再看读数 | 判断 |

## 7. 参考文献

- Banz, R. W. & Breen, W. J. (1986). Sample-Dependent Results Using Accounting and Market Data: Some Evidence. *Journal of Finance*, 41(4), 779-793. DOI: 10.1111/j.1540-6261.1986.tb04548.x.
- Freyaldenhoven, S., Hansen, C. & Shapiro, J. M. (2019). Pre-event Trends in the Panel Event-Study Design. *American Economic Review*, 109(9), 3307-3338. DOI: 10.1257/aer.20180609.
- Granger, C. W. J. (1969). Investigating Causal Relations by Econometric Models and Cross-spectral Methods. *Econometrica*, 37(3), 424-438. DOI: 10.2307/1912791.
- Künsch, H. R. (1989). The Jackknife and the Bootstrap for General Stationary Observations. *Annals of Statistics*, 17(3), 1217-1241. DOI: 10.1214/aos/1176347265.
- Lo, A. W. & MacKinlay, A. C. (1990). When Are Contrarian Profits Due to Stock Market Overreaction? *Review of Financial Studies*, 3(2), 175-205. DOI: 10.1093/rfs/3.2.175.
- Newey, W. K. & West, K. D. (1987). A Simple, Positive Semi-Definite, Heteroskedasticity and Autocorrelation Consistent Covariance Matrix. *Econometrica*, 55(3), 703-708. DOI: 10.2307/1913610.
- Toda, H. Y. & Yamamoto, T. (1995). Statistical inference in vector autoregressions with possibly integrated processes. *Journal of Econometrics*, 66(1-2), 225-250. DOI: 10.1016/0304-4076(94)01616-8.

## 8. Step 1 调研记录（2026-12-08）

- **代码读取**：`pipelines_v2.py` L558-562 / L2006-2054；`backtest/granger_attribution/toda_yamamoto.py` 全文；`backtest/alignment.py` L1-14 / L197-222；`backtest/data_contract.py` L591-624；`backtest/factor_pivot.py` L50-76 / L128-219；`backtest/factor_cache.py` L73-151 / L221-230；`backtest/cached_data_loader.py` L128-181；`backtest/engine.py` L95-119；`backtest/factor_metrics.py` L109-180 / L306-371；`scripts/convert_legacy_pickles.py` L1-35。
- **E1 探针**：`out/p029_probe.py` → `out/p029_probe.json`（数据面/API 签名）；`out/p029_probe2.py` → `out/p029_readings.json`（PIT 时滞 / lead-lag / pre-trend）；`out/p029_raw_scan.py` → `out/p029_raw_scan.json`（120 个原始财务文件列名扫描）。
- **降级链**：Step 1 记录 3 条 Crossref 空 → WebSearch 命中；Step 2 复测订正（S2-2）：同词重跑 TY/LM/Künsch 可命中，NW 全标题仍空（经官方手册引用页解析）、FHS 仍空（AEA 页）——最终 7/7 可解析，无静默跳过。
- **FALSIFIED**：无（Step 1 未发现既有结论被证伪；Step 2 复核后如有，记入修订记录）。
- **下一步**：~~Step 2 独立只读子代理复核~~ → **Step 2 已完成**（见 §9）；Step 3 DESIGN 待启动。

## 9. Step 2 独立复核记录（2026-12-08）

**方式**：独立只读子代理（general-purpose，未参与撰写、未改写文件）执行 DOI 元数据独立重解（7/7）、代码锚点回源（11/11 + 附加锚点）、探针读数逐值比对（26 项）、方法口径 4 项、120 文件独立 Glob 计数、方案/U 四元块/F1-F3 形态与链接抽查。**判定 PASS_WITH_FIXES（0×P1 / 2×P2 / 2×P3）**，主代理逐条回源核验后全部采信并订正。

| 编号 | 等级 | 发现（证据） | 处置 |
|---|---|---|---|
| S2-1 | **P2** | R-4 正向区间写 0.0277–0.0385，与 `out/p029_readings.json` 不符（k=7/8/9 = 0.0224/0.0212/0.0241 均低于下界）；n≈232–241 实为 231–241（k=−10 n=231） | 订正为 **0.0212–0.0385**、n≈231–241；方向性结论（\|corr\|≤0.046）不变 |
| S2-2 | **P2** | 降级链声明与复测不符：复核员以标题原文重测，TY 1995 / Lo-MacKinlay 1990 Crossref 均直接命中（Step 1 记录为空）；NW/Künsch 未声明 Crossref 尝试结果；仅 FHS「Crossref 空」复测成立 | 主代理同词复测证实 TY/LM/Künsch 命中、NW 全标题仍空（复核员查询词未提供，**分歧保守记录**）；§2.1/§5.1/§8 三处降级链如实订正，7/7 状态升「已验证（T1）」 |
| S2-3 | P3 | R-2 基于 `raw.iloc[:, :500]` 前 500 列子样本（probe2.py L179-180），RESEARCH 仅写「482 只样本」未注明截断 | R-2 加「前 500 列子样本」注记 |
| S2-4 | P3 | §5.1 表行级无读取日期（F1 形态） | 表头加注「读取日 2026-12-08」 |

**核验读数（复核员）**：DOI 解析 7/7 元数据多项一致；代码锚点 11/11 + 附加锚点全命中；两条 Grep 断言成立（`check_granger_causality` 生产编排 0 调用；`get_pivoted`/`get_pivoted_factors` 无 `as_of`、`get_price_matrix` 有）；JSON 比对 26 项 25 一致（1 项即 S2-1）；`raw_fundamentals` Glob 计数 120 与 scan JSON 一致；方法口径 4/4 通过（方向约定、代理措辞、pretrend 描述性、月频无 HAC 已声明）；方案 A-D 与 U-1~U-8 结构完整；链接抽查无悬空。

**主代理回源补验**：S2-2 的 TY/LM/Künsch/NW 四条 Crossref 重跑实测（TY 第 1 条命中 JoE 66(1-2):225-250；LM 命中 10.1093/rfs/3.2.175；Künsch 命中 Ann. Statist. 17(3):1217-1241；NW 全标题空）。

**判定 PASS_WITH_FIXES（2×P2 修复 / 2×P3 修复，就地订正）→ RESEARCH v1.1 verified，Step 2 门禁四条全过（无 FALSIFIED、无 CONFLICT、阻断断言双源、假设区四元携带），可进 Step 3。**
