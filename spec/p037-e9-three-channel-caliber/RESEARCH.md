# 调研文档：P-037 E9 三通道分解检验口径与滚动窗口

---
id: p037-e9-three-channel-caliber-RESEARCH
type: design
version: 1.1
status: verified
date: 2026-12-08
depends: [p042d-ruff-wide-rules-CHECKLIST]
upstream: null
---

> **Feature**：修正 `ThreeChannelDecomposition` 的异方差检验口径（当前实为「残差平方对时间趋势」的 BP 型检验，却始终报告 `test='white'`），接通 `heteroskedasticity_test` / `min_observations` 两个死参数，并补齐滚动窗口分解；默认数值路径（生产编排）零变更。
> **创建日期**: 2026-12-08
> **状态**: **verified**（v1.1，2026-12-08：Step 2 独立只读复核 PASS_WITH_FIXES——0×P1 / 2×P2 / 3×P3，R-1~R-5 已订正，记录 §9；E1 探针 `out/p037_probe.{py,json}` 已刷新）
> **Spec 步骤**: Step 1-2
> **来源**: [PROGRESS.md](../../docs/PROGRESS.md) P-037 行｜[REVIEW_V3.3.0_STRICT.md](../../docs/private/REVIEW_V3.3.0_STRICT.md) §3.4 / §3.5｜[three_channel_decomposition.py](../../backtest/three_channel_decomposition.py)（HEAD `fa42c4f`，v3.17.0）｜E1 探针 `out/p037_probe.{py,json}`

---

## 1. 调研目标

**核心问题**：

1. **缺陷的准确口径**：评审 §3.4 称「残差水平值对时间趋势回归」，而现码（自 `e6eddf1`，2026-07-26）已改为 `residual_sq`。当前检验到底是什么？「White (1980)」标签错在哪里？哪些是真实缺陷、哪些是评审快照过期？
2. **死参数与滚动窗口的语义**：`heteroskedasticity_test` 与 `min_observations` 均未接线（`_trend` 硬编码 10），且无窗口/重叠参数。接通后应保留何种默认行为？滚动窗口的输出形态、最小样本语义、与既有 9 序列契约如何兼容？
3. **影响面与发布口径**：E9 是否有生产调用方？默认检验结果变化会影响哪些工件/测试？版本应为 patch 还是 minor？

## 2. 调研方法

### 2.1 使用的工具

| 工具 | 用途 | 查询 / 对象 |
|------|------|-------------|
| Read | 源码直读（T1） | `backtest/three_channel_decomposition.py`（全文 389 行）、`tests/test_backtest/test_three_channel_decomposition.py`（全文 257 行）、`notebooks/demo_v3_3_0.py` L729-782 |
| Grep | 调用面与参数消费面（T1） | `ThreeChannelDecomposition`、`test_heteroskedasticity`、`min_observations`、`heteroskedasticity_test` |
| Git | 代码溯源（T1） | `git blame -L 342,356`、`git log -S "residual_sq"`（确认 `e6eddf1`，2026-07-26） |
| Shell（只读探针） | E1 口径/参数实测 | `python out/p037_probe.py` → `out/p037_probe.json`（seed=42，T=200，Python 3.13.5，statsmodels 0.14.4） |
| Crossref REST / MCP | DOI 元数据解析（T1） | `https://api.crossref.org/works/<doi>` 直读三 DOI；MCP 对两 JSTOR DOI 二次复核返回空（降级见 §2.3） |
| WebFetch | 官方文档直读（T1） | statsmodels 0.14.6 `het_white`、stable `het_breuschpagan`、stable `RollingOLS` |
| Shell（只读） | 依赖版本核验（T1） | `requirements.lock` L1334 `statsmodels==0.14.6`；本地 Anaconda `statsmodels 0.14.4` |

### 2.2 调研范围

- **时间范围**：外部文献 1979-1981；仓内以当前工作树 HEAD `fa42c4f`（v3.17.0，2026-12-08）为准。
- **领域**：异方差检验（White / Breusch-Pagan / Koenker）、滚动窗口估计语义、E9 三通道分解诊断。
- **排除**：不改三通道恒等式的经济学解释与 A-E 模式词表；不改 `_compute_channel_series` 的 R/IC/σ 定义；不把 E9 接入生产编排；不处置 P-046/P-047 的执行层问题。

### 2.3 降级链（检索失败/不可直读的处置）

| 目标通道 | 实际通道 | 读到的事实 / 未取证 |
|---|---|---|
| White (1980) 原文全文 | Crossref REST 元数据（`api.crossref.org`）+ statsmodels 官方实现/文档（T1） | 标题/作者/卷期/DOI 已解析（Econometrica 48(4)，起始页 817）；终止页 838 来自检索结果引用，Crossref 未返回；「ê² 对回归元 + 平方 + 交叉项辅助回归」由 statsmodels 官方文档与源码直接读到；**原文 PDF 未直读** |
| Breusch-Pagan (1979) 原文全文 | Crossref REST 元数据 + statsmodels `het_breuschpagan` 文档（T1） | 标题/作者/卷期/DOI 已解析（Econometrica 47(5)，起始页 1287）；终止页 1294 来自检索结果引用；检验形式由官方文档直接读到；原文未直读 |
| Koenker (1981) 原文全文 | Crossref REST 元数据 + statsmodels 文档（T1） | 标题/作者/卷期/页码/DOI 已解析（J. Econometrics 17(1):107-112）；studentized 版本语义由官方文档直接读到；原文未直读 |
| statsmodels 0.14.6 文档 | 官方 v0.14.6 页面（T1） | `het_white(resid, exog)` 两参数；无 `interaction_terms` 参数；本机 0.14.4 源码同形。stable 文档（当前版本）含 `interaction_terms`，**不作为本批 API 约束** |
| 滚动窗口方法学文献 | 官方 `RollingOLS` 文档（T1，工程语义） | `window` / `min_nobs` / `expanding` 的官方语义；**未找到专门针对「三通道分解滚动窗口」的论文**，本批按诊断工具处理，不宣称方法学创新 |

## 3. 调研发现

### 3.1 现码事实（T1）

#### F-1 当前检验实现：`ê²` 对时间趋势 `(x, x²)`，不是 White

- **位置**：[three_channel_decomposition.py](../../backtest/three_channel_decomposition.py#L342-L367)。
- **实现**：`residual_sq = residual.values ** 2`（L346）→ `X = add_constant([x, x²])`（L348）→ `OLS(residual_sq, X)`（L352）→ `white_stat = n * r_squared`（L355）→ `chi2.sf(stat, df=2)`（L356）。
- **性质**：这是以时间趋势 `z=(t, t²)` 为异方差解释变量的 **BP/Koenker 型辅助回归**，检验「残差方差是否随时间趋势变化」；不是 White (1980) 的「ê² 对原回归元、平方与交叉项」辅助回归。`df=2` 固定，与三通道无关。
- **评审快照差异**：REVIEW §3.4 引用的 `sm.OLS(residual.values, X)`（残差水平值）为过期快照；`git blame` 显示 `residual_sq` 自 `e6eddf1`（2026-07-26）已存在。评审的真实命中点是「检验对象/标签不是 White」，而非「忘记平方」。

#### F-2 `heteroskedasticity_test` 完全未生效

- **位置**：构造器 L68-73 保存参数；`test_heteroskedasticity` L312-367 从未读取 `self.heteroskedasticity_test`。
- **实测**（`out/p037_probe.json`）：以同一数据分别构造 `heteroskedasticity_test='white' / 'bp' / 'none'`，三者 `white_statistic`、`white_pvalue`、`is_heteroskedastic`、`test` **逐位相同**（全部返回 `test='white'`）。
- **含义**：参数是纯装饰；既不能切换方法，也不能关闭检验。

#### F-3 `min_observations` 完全未生效，`_trend` 硬编码 10

- **位置**：构造器 L69 保存 `min_observations=60`；`classify_divergence_pattern._trend` L249 用 `if len(s) < 10: return 0.0`。
- **实测**（`out/p037_probe.json`）：9 点含噪序列在 `min_observations=5/60/1000` 下 `trend` 均为 0（长度 <10 早退）；12 点含噪序列在三种取值下 `trend` 均为 **4.1855**（未被 `min_observations` 截断）。`min_observations` 仅在 `get_diagnostics` 回显（L387），`_trend` 只看硬编码 10。
- **两种早退需区分**：长度 <10（L249）与去趋势残差 std <1e-10（L255-256）都会返回 0；Step 2 复核指出旧探针的 12 点线性序列属后者，已改用含噪序列重测（R-1）。
- **含义**：文档声明的 60 观测门槛从未执行；短样本被静默判为「无趋势」。

#### F-4 无滚动/扩展窗口能力

- **位置**：`__init__` L65-70、`decompose` L165-209 均为全样本；全仓无 `window` / `rolling` 参数。
- **实测**：`has_rolling_decompose=False`、`init_has_window=False`、`decompose_has_window=False`。
- **含义**：E9 只能给全样本一个模式标签，无法观察模式随时间的变化；评审 §3.5 的「实现滚动窗口分解」未兑现。

#### F-5 `log_sigma_factor` / `log_sigma_R` 未取绝对值，负 σ 输入产生全 NaN

- **位置**：L188-191：`log_r = log(abs(r)+eps)`、`log_ic = log(abs(ic)+eps)`，但 `log_sf = log(sf+eps)`、`log_sr = log(sr+eps)`。
- **实测**：注入负 σ 序列（T=200）→ `log_sigma_factor`、`log_sigma_R`、`log_residual` **各 200/200 NaN**，并触发 `RuntimeWarning: invalid value encountered in log`；既有 `test_08_classify_pattern_D` 已实际触发该 warning（12 passed / 1 warning）。
- **含义**：σ 理论上非负，但模块对异常输入的处理与 R/IC 不一致；属同批可顺手修正的健壮性缺口（是否需要纳入见 U-4）。

#### F-6 异常回退与元数据缺口

- `try/except` 捕获后仅 `logger.warning` 并令 `white_pvalue=1.0`（L357-359），不区分「检验失败」与「同方差」；结果无 `n_obs` / `df` / `method` / `status` 元数据。
- `df=2` 为字面量；若以后扩展辅助回归，df 必须按辅助回归秩计算（statsmodels `het_white` 使用 `res_model.df_model`）。
- 仅使用 χ² 近似；statsmodels 官方文档明确提示小/中样本下 χ² 会夸大显著性，F 统计量更可取（见 3.3 W-4）。

#### F-7 调用面：无生产编排，仅 demo + 测试

| 消费方 | 位置 | 触发面 |
|---|---|---|
| demo notebook | `notebooks/demo_v3_3_0.py` L741-781 | 手动运行；`min_observations=30` |
| 单元测试 | `tests/test_backtest/test_three_channel_decomposition.py` | 12 例，固定合成数据 T=200 |
| 生产编排 | `pipelines_v2.py` / `backtest/*` | **0 命中**；E9 未接入生产 |

- **含义**：默认检验结果变化不会影响默认数值路径/SHA，但会改变 demo 输出与既有测试的期望；变更需 CHANGELOG 披露，风险面可控。

### 3.2 既有测试覆盖（T1）

- **12 passed / 1 warning**（基线 `python -m pytest tests/test_backtest/test_three_channel_decomposition.py -q`）。
- `test_10` 只断言 `white_pvalue ∈ [0,1]` 与 `is_heteroskedastic` 存在，**不区分方法**；
- `test_11` 只断言 diagnostics 字段存在；
- **无测试**覆盖：`heteroskedasticity_test` 切换、`min_observations` 生效、滚动窗口、纯均值趋势的假阳性、通道型异方差的功效、短样本状态、负 σ 输入。

### 3.3 外部锚点（T1/T2）

#### W-1 White (1980)

- **元数据**：Halbert White, "A Heteroskedasticity-Consistent Covariance Matrix Estimator and a Direct Test for Heteroskedasticity", *Econometrica* 48(4): 817-838, 1980-05. DOI `10.2307/1912934`（Crossref 2026-12-08 解析：标题/作者/卷期/页码命中）。
- **方法学要点**：辅助回归为 `ê²` 对原回归元、其平方与交叉项；`n·R² ~ χ²(df)`，df 为辅助回归中除常数外的回归元个数。statsmodels `het_white(resid, exog)` 官方文档与 0.14.4 源码直接实现该形式（`np.triu_indices` 生成平方/交叉项，`df_model` 按秩计）。
- **与本批相关性**：若保留「White」标签，辅助回归的解释变量应是三通道 `log_IC / log_sigma_factor / log_sigma_R`（及平方/交叉项），而不是时间趋势。

#### W-2 Breusch-Pagan (1979) / Koenker (1981)

- **元数据**：T. S. Breusch & A. R. Pagan, "A Simple Test for Heteroscedasticity and Random Coefficient Variation", *Econometrica* 47(5): 1287-1294, 1979-09, DOI `10.2307/1911963`（Crossref 解析命中）；Roger Koenker, "A note on studentizing a test for heteroscedasticity", *Journal of Econometrics* 17(1): 107-112, 1981-09, DOI `10.1016/0304-4076(81)90062-2`（Crossref 解析命中）。
- **方法学要点**：BP 辅助回归 `ê²` 对指定异方差解释变量 `z`；`n·R² ~ χ²`；Koenker 提供不依赖正态性的 studentized 版本（statsmodels `het_breuschpagan(..., robust=True)` 默认即 Koenker 版）。
- **与本批相关性**：当前 `z=(t, t²)` 的实现可被准确描述为「BP/Koenker 趋势异方差检验」，若保留该路径应改名并从 `'white'` 标签中分离。

#### W-3 statsmodels 版本与 API 约束

- `requirements.lock` L1334 固定 `statsmodels==0.14.6`；本机 Anaconda 为 0.14.4。
- v0.14.6 官方文档签名：`het_white(resid, exog)`（**无** `interaction_terms` 参数）；`het_breuschpagan(resid, exog_het, robust=True)`。
- **约束**：设计只能使用两参数 `het_white`，不得依赖新版本的 `interaction_terms`；两版本行为一致（0.14.4 源码已核对）。

#### W-4 小样本口径

- statsmodels `het_breuschpagan` 官方 Notes：「this test exaggerates the significance of results in small or moderately large samples. In this case the F-statistic is preferable.」
- `het_white` 同时返回 LM（χ²）与 F 统计量及各自 p 值。
- **约束**：结果契约应同时披露 LM 与 F（或至少提供 F），并在 `min_observations` 以下返回显式 `insufficient_data`，避免小样本假阳性。

#### W-5 滚动窗口官方语义

- `statsmodels.regression.rolling.RollingOLS(endog, exog, window=None, *, min_nobs=None, missing='drop', expanding=False)`：`window=None` 为全样本；`min_nobs` 为估计所需最小观测；`expanding=True` 时先用扩展窗填满初始结果，再转为滚动窗。
- **与本批相关性**：可作为 `window` / `min_nobs` / `expanding` 参数语义的工程参照，但 E9 不估计 OLS 系数，只计算窗口内的通道趋势/模式/残差统计，故不直接调用 `RollingOLS`。

### 3.4 E1 探针读数（本轮实测）

`out/p037_probe.py`（T=200，seed=42）注入四类已知残差，比较「当前实现」与 `het_white`（三通道 + 常数）：

| 场景 | 当前实现 p | 当前判定 | `het_white` p（df=9） | White 判定 | 解读 |
|---|---:|---|---:|---|---|
| H 同方差 | 0.9587 | 不拒绝 | 0.1348 | 不拒绝 | 两者均正确 |
| V 方差随时间递增 | **9.42e-9** | 拒绝 | 0.5566 | 不拒绝 | 当前检验对「时间趋势异方差」有功效，但不属 White 备择 |
| M 均值随时间递增（方差不变） | **1.99e-21** | 拒绝 | 0.4499 | 不拒绝 | **当前检验把均值趋势误判为异方差**（评审核心关切成立） |
| C 方差随 `log_IC` 变化 | 0.8489 | 不拒绝 | **6.31e-4** | 拒绝 | **当前检验漏检 White 型（通道型）异方差** |
| 参数 `white` / `bp` / `none` | 三者逐位相同 | — | — | — | `heteroskedasticity_test` 死参数 |
| `min_observations=5/60/1000` | 9 点 trend=0；12 点 trend=4.1855（三者相同） | 相同 | — | — | `min_observations` 死参数；`_trend` 硬编码 10（12 点证明 60/1000 未生效） |
| 滚动 API | `has_rolling_decompose=False` | — | — | — | 无窗口能力 |
| 负 σ 输入 | 三序列 200/200 NaN | — | — | — | `log_sf/log_sr` 未取 abs |

> 说明：df 取辅助回归 `res.df_model`（三通道 + 常数 → **9**，`n_obs=200`），不手算；表中 p 为 LM p 值。JSON 已按此口径刷新（R-2）。

## 4. 综合分析

### 4.1 关键发现总结

1. **真实缺陷是「口径错标 + 参数失效」，不是「忘记平方」**：现码已平方，但辅助回归只用时间趋势，且 `heteroskedasticity_test` / `min_observations` 均未接线。[置信度: ★★★★★，代码 + 探针]
2. **当前检验会同时产生两类错误**：纯均值趋势强拒绝（假阳性），通道型异方差漏检（假阴性）；White 标签不成立。[置信度: ★★★★★，E1 四场景]
3. **滚动窗口完全缺失**，E9 只能给全样本单一标签。[置信度: ★★★★★，代码 + API 探针]
4. **E9 不在生产编排**，默认结果变化只影响 demo/测试，风险面可控。[置信度: ★★★★★，Grep 0 生产命中]
5. **负 σ 日志缺口与异常回退可观测**：既有测试已触发 `RuntimeWarning`，异常时 `p=1.0` 不区分失败与同方差。[置信度: ★★★★☆，E1 + 代码]
6. **外部锚点支持「White = ê² 对原回归元 + 平方/交叉项」与「趋势检验属 BP/Koenker」**；statsmodels 0.14.6 两参数 API 可直接实现。[置信度: ★★★★★，T1 官方文档/源码 + DOI 解析]

### 4.2 技术 landscape

| 方案 | 做法 | 优点 | 缺点 |
|---|---|---|---|
| W-A White 型辅助回归（固定系数残差） | `het_white(resid, add_constant(三通道))`，返回 LM/F/p/df/n | 代码少、口径标准、与 statsmodels 一致 | `resid` 是恒等式残差而非 OLS 拟合残差，属 White 型辅助诊断；p 值与当前趋势检验不同，需披露默认变化与解释边界 |
| W-B 手写 White | 自行构造 ê² 对三通道 + 平方 + 交叉项回归 | 完全可控 | 重复官方实现，增加维护面；无收益 |
| W-C 趋势 BP 保留 | 将当前实现显式命名为 `bp_trend`，与 `white` 并存 | 保留现有读数、可解释 | 不能单独满足「White」标签；需参数接线 |
| R-A 新方法 `rolling_decompose` | 新增方法返回逐窗 DataFrame（窗口末日期、n_obs、四通道均值、残差均值/标准差、pattern、trends） | 不改既有 9 序列契约；天然支持 `window`/`expanding`/`min_nobs` | 新增 API 面；输出形状需设计 |
| R-B 改 `decompose(window=)` | 在既有方法上加窗口参数，返回形状随窗口变化 | 入口统一 | 破坏既有 9 键契约；调用方需分支 |
| R-C 仅全样本 | 只修 White + 接线死参数，不做滚动 | 改动最小 | 不满足评审 §3.5 与 P-037 验收项② |

### 4.3 研究空白

- 未见专门针对「三通道分解滚动窗口」的方法学文献；本批将滚动窗口定位为**描述性诊断**（观察模式随时间的稳定性），不宣称推断性质。
- White 检验在三通道恒等式残差上的解释需谨慎：三通道是近似关系而非估计回归，辅助回归的「原回归元」取三通道水平值是工程选择；需在 DESIGN 明确其零假设与解释边界。

## 5. 幻觉抑制审查（Step 2 Review）

> 本节由 Step 2 独立只读子代理复核后回填；当前为 v1.0 draft 的自查占位。

### 5.1 文献验证（待 Step 2 复核）

| 引用 | DOI / URL | 验证方式 | 状态 |
|---|---|---|---|
| White (1980) | `10.2307/1912934` | Crossref REST 解析（标题/作者/卷期命中；起始页 817） | 已验证（T1 元数据；原文未直读） |
| Breusch & Pagan (1979) | `10.2307/1911963` | Crossref REST 解析（标题/作者/卷期命中；起始页 1287） | 已验证（T1 元数据；原文未直读） |
| Koenker (1981) | `10.1016/0304-4076(81)90062-2` | Crossref REST 解析（标题/作者/卷期/页码 107-112 命中） | 已验证（T1 元数据；原文未直读） |
| statsmodels `het_white` v0.14.6 | https://www.statsmodels.org/v0.14.6/generated/statsmodels.stats.diagnostic.het_white.html | WebFetch 直读（两参数，无 `interaction_terms`） | 已验证（T1 官方文档） |
| statsmodels stable `het_white`（对照） | https://www.statsmodels.org/stable/generated/statsmodels.stats.diagnostic.het_white.html | WebFetch 直读（含 `interaction_terms`；仅对照） | 已验证（T1；不作本批 API） |
| statsmodels `het_breuschpagan` | https://www.statsmodels.org/stable/generated/statsmodels.stats.diagnostic.het_breuschpagan.html | WebFetch 直读 | 已验证（T1 官方文档） |
| statsmodels `RollingOLS` | https://www.statsmodels.org/stable/generated/statsmodels.regression.rolling.RollingOLS.html | WebFetch 直读 | 已验证（T1 官方文档） |

### 5.2 技术声明验证

| 声明 | 来源 | 验证状态 |
|---|---|---|
| 当前检验为 `ê² ~ 1 + t + t²`，df=2 | 源码 L342-356 + E1 探针 | ✅ 已验证 |
| `heteroskedasticity_test` 三取值结果逐位相同 | E1 探针 | ✅ 已验证 |
| `min_observations` 三取值结果相同 | E1 探针 | ✅ 已验证 |
| 纯均值趋势会被当前检验强拒绝（p=1.99e-21） | E1 探针（M 场景） | ✅ 已验证 |
| 通道型异方差被当前检验漏检、被 White 检出 | E1 探针（C 场景） | ✅ 已验证 |
| White 辅助回归含平方/交叉项，df 按秩计 | statsmodels 0.14.6 文档 + 0.14.4 源码 | ✅ 已验证 |
| 小样本 χ² 夸大显著性、F 更可取 | statsmodels `het_breuschpagan` Notes | ✅ 已验证（官方文档转述） |

### 5.3 待修正项

- [x] White/Breusch-Pagan/Koenker 原文未直读：已按 T1 元数据 + statsmodels 官方实现/文档出具，并在 §2.3/§5.1 标注；Step 2 R-3 确认降级链充分。
- [x] `het_white` df：0.14.6 按辅助回归秩计算；探针改用 `res.df_model` 实测 9（R-2）。
- [x] 默认检验切换披露：§6.5 验收映射 + U-1/U-6（R-4）。

## 6. 对设计的输入

### 6.1 可用的技术方案

- **检验口径**：W-A（White 型辅助回归，固定系数残差）+ W-C（显式 `bp_trend`）组合；`heteroskedasticity_test` 取 `'white' | 'bp_trend' | 'none'`，默认值见 U-1。
- **结果契约**：保留 `white_statistic` / `white_pvalue` / `is_heteroskedastic` / `test`，新增 `statistic` / `pvalue` / `f_statistic` / `f_pvalue` / `df` / `n_obs` / `status`（加法键；`test` 承载方法名，D2 否决另设 `method`）。
- **最小样本**：`min_observations` 作为全样本与窗口的统一门槛；不足时返回 `status='insufficient_data'`（`p=NaN`，`is_heteroskedastic=False`），`classify` 返回 `pattern='unclassified'` + `status`。
- **滚动窗口**：R-A（新增 `rolling_decompose`），参数 `window: Optional[int]`、`expanding: bool=False`、`min_observations`；输出逐窗 DataFrame + 汇总。
- **健壮性**：`log_sf/log_sr` 统一取 abs；异常回退返回 `status='error'` 而非静默 `p=1.0`。

### 6.2 关键约束

- 零新增运行时依赖；仅使用现有 `numpy/pandas/scipy/statsmodels`。
- statsmodels 0.14.6 的 `het_white(resid, exog)` 两参数 API；不得使用 `interaction_terms`。
- 公开签名兼容：`__init__` 参数只增不改（`window` / `expanding` 追加在末尾，带默认值）；`decompose` / `classify_divergence_pattern` / `test_heteroskedasticity` 的现有参数名/默认值/顺序不变。
- E9 不入生产编排；默认数值路径（`pipelines_v2.py` / 默认 SHA）零变更。
- 测试入口 `python -m pytest`；Python 3.10 兼容。
- 版本：候选 **3.17.1（patch）**；若 DESIGN 判定默认检验切换属行为变更，按 3.18.0（minor）另行裁决（U-6）。

### 6.3 风险

- **默认 White 切换**会改变 demo/既有测试读数；若用户依赖当前「趋势检验」结果，需提供 `bp_trend` 回退。
- **滚动窗口**输出形状与性能：逐窗计算 `_compute_channel_series` 可能重复计算全序列；应在窗口切片后复用（或先算全序列再切片），避免 O(T×window) 爆炸。
- **小样本**：χ² 夸大显著性；需 `min_observations` + F 统计量 + `insufficient_data`。
- **White 在三通道恒等式上的解释**：辅助回归的解释变量选择（三通道水平值 vs 仅残差）需在 DESIGN 明确零假设，避免过度宣称。
- **负 σ**：abs 处理会改变异常输入的日志读数；需测试锁定。

### 6.4 未决项登记（四元块）

- **U-1 默认 `heteroskedasticity_test` 取值**
  - **判据**：DESIGN 明确默认值并在 CHANGELOG 披露行为变更；既有测试/ demo 期望同步。
  - **触发条件**：Step 3 方案裁决；若用户要求保留现读数则选 `'bp_trend'`。
  - **当前倾向**：`'white'`（修正标签与口径；E9 无生产调用方，风险可控）。
  - **证据等级**：E1（探针四场景 + 调用面 0 生产命中）。

- **U-2 滚动窗口输出形态**
  - **判据**：DESIGN 给出 `rolling_decompose` 的返回契约（逐窗 DataFrame 列集合 + 汇总键），并有测试。
  - **触发条件**：Step 3 方案裁决。
  - **当前倾向**：R-A（新增方法；`decompose` 9 键契约不变）。
  - **证据等级**：E2（官方 `RollingOLS` 语义参照）。

- **U-3 `min_observations` 语义**
  - **判据**：明确作用于全样本与窗口的哪一层；`_trend` 的硬编码 10 改为 `self.min_observations`；不足时的返回值/状态键有测试。
  - **触发条件**：Step 3 方案裁决。
  - **当前倾向**：统一门槛；不足返回 `insufficient_data`（既有 12 例均为 200 点，读数不变）。
  - **证据等级**：E1（9/12 点探针）+ E2（官方 `min_nobs` 语义）。

- **U-4 负 σ 日志处理**
  - **判据**：DESIGN 裁决 abs 修正或显式 NaN 契约，并有测试。
  - **触发条件**：Step 3 方案裁决。
  - **当前倾向**：与 R/IC 一致取 abs，消除 RuntimeWarning；测试锁定。
  - **证据等级**：E1（200/200 NaN）。

- **U-5 滚动窗口内是否逐窗做 White 检验**
  - **判据**：DESIGN 明确逐窗检验的成本/功效取舍。
  - **触发条件**：Step 3 方案裁决。
  - **当前倾向**：逐窗只做趋势/模式/残差统计；White 仅全样本（避免小窗口 df 不足与多重检验）。
  - **证据等级**：E2（`min_nobs` 语义）。

- **U-6 版本口径**
  - **判据**：DESIGN 明确 patch/minor，并同步版本 pin/CHANGELOG。
  - **触发条件**：Step 3 方案裁决。
  - **当前倾向**：3.17.1（patch；诊断模块非生产，行为变更披露）。
  - **证据等级**：E3（仓内版本惯例；待 DESIGN 确认）。

### 6.5 P-037 验收映射

| PROGRESS 验收项 | 本批落点 |
|---|---|
| ① White 改用 `het_white` 或 `ê²` 对三通道项 + 平方项辅助回归，并补已知异方差/同方差负例 | W-A 实现 + 新增 H（同方差）/ V（趋势异方差）/ M（均值趋势假阳性）/ C（通道异方差正例）四类单测 |
| ② 实现滚动窗口分解并启用 `min_observations`（或显式删除死参数并留裁决） | R-A `rolling_decompose` + `min_observations` 接入 `_trend` 与窗口校验；`heteroskedasticity_test` 三取值接线 |
| ③ 定向 + 全量回归 0 新增失败；默认输出变更留痕 | T037-* 定向 + 全量 `python -m pytest`；CHANGELOG「可见变化」披露默认检验切换 |

## 7. 参考文献

1. Breusch, T. S., & Pagan, A. R. (1979). A Simple Test for Heteroscedasticity and Random Coefficient Variation. *Econometrica*, 47(5), 1287-1294. https://doi.org/10.2307/1911963
2. Koenker, R. (1981). A note on studentizing a test for heteroscedasticity. *Journal of Econometrics*, 17(1), 107-112. https://doi.org/10.1016/0304-4076(81)90062-2
3. statsmodels Developers. (2026). statsmodels.stats.diagnostic.het_white (v0.14.6). https://www.statsmodels.org/v0.14.6/generated/statsmodels.stats.diagnostic.het_white.html
4. statsmodels Developers. (2026). statsmodels.stats.diagnostic.het_breuschpagan. https://www.statsmodels.org/stable/generated/statsmodels.stats.diagnostic.het_breuschpagan.html
5. statsmodels Developers. (2026). statsmodels.regression.rolling.RollingOLS. https://www.statsmodels.org/stable/generated/statsmodels.regression.rolling.RollingOLS.html
6. White, H. (1980). A Heteroskedasticity-Consistent Covariance Matrix Estimator and a Direct Test for Heteroskedasticity. *Econometrica*, 48(4), 817-838. https://doi.org/10.2307/1912934

---

## 8. E1 证据附录

- 探针脚本：`out/p037_probe.py`
- 探针读数：`out/p037_probe.json`
- 运行命令：`python out/p037_probe.py`（仓根，Python 3.13.5，statsmodels 0.14.4，seed=42，T=200）
- 关键读数：见 §3.4 表；四场景 p 值、参数一致性、滚动 API、负 σ NaN 计数均已落 JSON。

**Step 1 自查**：核心结论均有代码 + E1 探针或 T1 官方文档支撑；White/BP/Koenker 原文未直读，已按降级链在 §2.3 与 §5.1 标注；未把「滚动窗口」写成方法学创新。Step 2 复核已通过（§9）。

---

## 9. Step 2 独立复核记录（2026-12-08）

**方式**：独立只读子代理（general-purpose，未参与撰写、未改写任何文件）逐条核对代码锚点、探针 JSON 复算、Crossref DOI 与 statsmodels 文档。**判定 PASS_WITH_FIXES（0×P1 / 2×P2 / 3×P3）**，主代理逐条回源核验后全部采信并订正。

| 编号 | 等级 | 发现（证据） | 处置 |
|---|---|---|---|
| R-1 | **P2** | 探针中 `short` 9 点序列定义后未使用，实际注入的是 12 点线性序列；`trend=0` 来自 `residual_std<1e-10`（L255-256），非 `len<10`（L249） | 改用 9 点含噪（长度早退）与 12 点含噪（证明 `min_observations` 未生效）双序列重测；F-3/§3.4 区分两种早退 |
| R-2 | **P2** | JSON 中 `df=12` 为修改公式前旧产物；报告 df=9 正确 | 探针改取 `res.df_model` 并刷新 JSON（四场景均 9 / `n_obs=200`） |
| R-3 | P3 | 验证表把两条 JSTOR DOI 记为 MCP 命中，但 MCP 二次复核返回空；页码只到起始页；「`interaction_terms` 后续版本才出现」为未取证推断 | 验证通道改记 Crossref REST；页码标「起始页命中」；删除版本推断，改记「0.14.6 不含 / stable 含，本批按 0.14.6」 |
| R-4 | P3 | §6 未显式映射 P-037 验收项 ① 负例 ② rolling+`min_observations` ③ 全量回归与留痕 | 新增 §6.5 验收映射；U-3 明确 `_trend` 改用 `min_observations` |
| R-5 | P3 | `het_white` 的 `resid` 是固定系数恒等式残差，非 OLS 拟合残差；称「官方 White」过强 | W-A 改名「White 型辅助回归（固定系数残差）」；解释边界写入 §4.2/§6.3，DESIGN 须明确 H₀ |

**核验读数（吻合）**：12 个 test 函数；statsmodels lock 0.14.6 / 本机 0.14.4；3/3 DOI 命中；探针四场景当前 p 与 White p 复算一致；辅助回归 df=9；`residual_sq` 由 `e6eddf1`（2026-07-26）引入，REVIEW 文件 mtime 2026-07-22 早于该提交——「评审引用过期快照」成立。

**判定 PASS_WITH_FIXES（2×P2 / 3×P3，就地修复）→ RESEARCH v1.1 verified，可进 Step 3。**
