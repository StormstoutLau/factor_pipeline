# 调研：ρ_step 数据完整性（U-14，P-051）

---
id: p051-rho-step-integrity-RESEARCH
type: research
version: 1.0
status: draft
date: 2026-12-15
depends: [p018-factor-pipeline-streaming-DESIGN]
upstream: null
---

> **批次**：P-051 ρ_step 数据完整性修复（P-018 登记的 U-14 独立缺陷批次）
> **档位**：**T1**（Layer-1：`backtest/ablation_runner.py` + `tests/`；诊断输出契约变更）
> **Spec 步骤**：Step 1-2（本文件）；Step 3-4 DESIGN 待批准
> **判据纪律**：本批**不修改** `pipelines_v2.py` 的中间数据写入语义（P-018 已冻结）；全部改动限于诊断侧

---

## 1. 问题陈述（RQ）

| # | 问题 |
|---|---|
| RQ-1 | `_collect_rho_steps` 为何在 unified/static 臂上使 5 个模块的 ρ_step 全部等于 1.0？ |
| RQ-2 | ρ_step 的**轴向**口径应是什么？现行实现对真实面板计算的是什么？ |
| RQ-3 | 「模块未启用」与「不可测」如何区分？不可测应如何表达且不破坏报告/序列化/下游比较？ |
| RQ-4 | 正交化（`post_transform_hooks`）的前/后数据如何取得？取不到时应如何登记？ |

---

## 2. 事实核对（E1/E3，全部仓内）

| # | 事实 | 读数 / 证据 |
|---|---|---|
| F-1 | `L1_MODULES = ['imputer','winsorizer','scaler','neutralizer','orthogonalizer']`；B0 臂直接置 5 键 = 1.0 | `backtest/ablation_runner.py#L459-L460`、`#L513-L517`（B0 = 原值 dropna，恒等语义，1.0 正确） |
| F-2 | `_collect_rho_steps` 查询的中间键为 `imputation` / `outlier` / `standardization` / `neutralization` | `ablation_runner.py#L757-L777` |
| F-3 | Static 管线实际写入键 = **step 名**：`imputer` / `outlier` / `neutralize` / `transform` / `standardize`（可选 `garch_whiten`） | `pipelines_v2.py#L743-L767`（steps 定义）、`#L769-L779`（`_intermediate_data[name] = X.copy()`） |
| F-4 | Dynamic 管线实际键 = `imputation` / `decoupling` | `pipelines_v2.py#L835-L878` |
| F-5 | Mixed 管线实际键 = `imputation` / `outlier` / `neutralize` / `transform` | `pipelines_v2.py#L943-L986` |
| F-6 | 因 F-2 与 F-3 不匹配：unified/static 臂 5 个模块全部走回落 → 1.0；dynamic 仅 `imputer`（`imputation` 命中）与 `decoupler`（`imputation`/`decoupling` 命中）可能有效；mixed 仅 `imputer`/`winsorizer` 可能有效 | F-2~F-5 交叉核对 |
| F-7 | 静默回落共 **7 条路径**：`imputer` after 缺键回退 before（自比）、`scaler` after 缺键回退 before（自比）、`neutralizer` before/after 缺键、未知 step、`compute_rho_step` 返回 NaN → 1.0、before/after 为 None → 1.0、`except Exception` → 1.0 | `ablation_runner.py#L757`、`#L763`、`#L765-L766`、`#L779`、`#L784`、`#L786`、`#L787-L788` |
| F-8 | **轴向缺陷**：`compute_rho_step` 遍历 `columns` 做 Spearman，注释称「每列 = 截面」，但真实面板为 `dates × stocks`（index=日期、columns=股票） → 实际计算的是**逐股票时序秩相关**，与设计「逐日截面」相反 | `ablation_runner.py#L306-L338`；`tests/test_backtest/test_ablation_runner.py#L41-L52`（`_make_factor_data` 为 dates×stocks） |
| F-9 | 既有 P1-8 用例以 `stocks × periods` 构造 + mock 键 `neutralization`，掩盖了 F-8 与 F-6（真实管线不产生 `neutralization`） | `tests/test_backtest/test_ablation_runner.py#L706-L760` |
| F-10 | 正交化在 `post_transform_hooks` 中于 per-factor `transform` 之后执行；子管线 `_intermediate_data` 不含 hook 前后 | `pipelines_v2.py#L1392-L1400`；`#L1107-L1113`（hook 构造） |
| F-11 | 消费面：报告用 `rho.get(step, nan)` + `_fmt`（NaN → `N/A`），NaN 安全；B0/L1 测试只断言键集合与 B0=1.0 | `ablation_runner.py#L1635-L1652`、`#L1563-L1573`；`test_ablation_runner.py#L647-L654`、`#L678-L690` |
| F-12 | ρ_step 仅用于消融诊断，不进入 `fit/transform` 生产数值路径；P-018 已确认「无对外结论引用 ρ_step」 | `ablation_runner.py` 调用点 `#L632`；P-018 T2.5 引用门检查 |

---

## 3. 缺陷清单

- **D-1（键映射，主缺陷）**：逻辑模块名 ↔ 管线中间键无显式映射，static 5 个模块全回落 1.0。
- **D-2（轴向）**：`compute_rho_step` 计算逐股票时序相关，而指标定义为逐日截面排序保持性；两者在不同数据上不等价。
- **D-3（不可测 vs 未启用未区分）**：键缺失、异常、NaN 一律写 1.0，制造「模块无影响」的假读数。
- **D-4（正交化不可测）**：`neutralization` 键不存在于任何真实管线；hook 前后数据未保留。
- **D-5（测试失真）**：P1-8 用例以虚构键与转置数据通过，不能防止 D-1/D-2 回归。

---

## 4. 影响面

| 面 | 影响 |
|---|---|
| unified/static 消融臂 | 5 个 ρ_step 全为 1.0（报告显示「处理未改变排序」） |
| dynamic 臂 | `imputer`、`decoupler` 可能有效；其余 1.0 |
| 报告/比较 | `_fmt` 将 NaN 显示为 `N/A`，无格式破坏；但当前恒定值误导读者 |
| 生产数值路径 | 零影响（诊断侧） |
| 缓存/版本 | 无接口/缓存键变更；建议 patch 版本 |

---

## 5. 方案草案（供 Step 3-4 裁决）

| 方案 | 内容 | 优点 | 代价 | 状态 |
|---|---|---|---|---|
| **A（倾向）** | ① 建立「逻辑模块 → (before_key, after_key)」三型映射（static/dynamic/mixed）；② `compute_rho_step` 改为**逐日截面**（按 index 日期分组，对每行股票做 Spearman，再对日期平均）；③ 不可测 → `NaN`（保留键，报告显示 `N/A`）；④ 正交化：无 hook → 1.0；有 hook → 诊断侧单独跑一次「关闭 hooks」的 transform 取前值（仅诊断、仅 hook 存在时） | 修复全部 5 模块；口径与设计一致；不伪造 1.0 | 需改 `compute_rho_step` 语义（读数全变）；正交化多一次 transform | 待裁决 |
| B | 仅修键映射，轴向与 NaN 语义不动 | 改动最小 | 仍计算错误口径；不可测仍伪 1.0 | 否决（不解决 D-2/D-3） |
| C | 撤销 ρ_step 输出，只保留 ortho_diagnostics | 诚实 | 丢失诊断能力；报告/比较列断裂 | 否决 |

---

## 6. 未决问题（供 DESIGN 裁决）

| # | 问题 | 选项 |
|---|---|---|
| U-1 | 不可测的模块：`NaN` 保留键，还是删除键？ | A. NaN 保留键（报告 `N/A`，比较逻辑用 `pandas.isna`）／B. 删除键（键集合随数据变化）／C. `1.0` + 并行 `rho_step_status` |
| U-2 | 轴向：改为逐日截面（行内 Spearman）是否接受读数全变？ | A. 改（与指标定义一致）／B. 保留时序口径并改名/改文档 |
| U-3 | 正交化：有 hook 时是否值得多跑一次「关闭 hooks」的 transform？ | A. 是（仅诊断、仅 hook 存在）／B. 否，直接 NaN（诚实但失去度量） |
| U-4 | 版本：patch（3.18.1）还是 minor？ | A. patch（诊断侧）／B. 不升版本（纯诊断） |

---

## 7. 外部调研（Step 2 补研，2026-12-15）

> **口径**：外部来源按 SPEC_PROCESS §取证分层标注；访问日期均为 2026-12-15。关键结论均满足「≥2 独立来源且 ≥1 个 T1」。

| # | Layer | 来源 | 关键读数 |
|---|---|---|---|
| S1 | T1 标准 | [RFC 8259 §6](https://www.rfc-editor.org/rfc/rfc8259)（IETF, 2017） | 「Infinity 与 NaN 不允许出现在 JSON 数字中」→ 若落 JSON 须用 `null` |
| S2 | T1 官方文档 | [scipy.stats.spearmanr](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.spearmanr.html)（SciPy 1.18 Manual） | `axis=0`（默认）「每列一个变量、观测在行」；`axis=1` 转置；`nan_policy='propagate'` 默认返回 NaN |
| S3 | T1 官方文档 | [pandas: Working with missing data](https://pandas.pydata.org/docs/user_guide/missing_data.html)（pandas 2.x） | NumPy dtype 的缺失哨兵为 `np.nan`；用 `isna()/notna()` 判定 |
| S4 | T1 官方文档 | [Alphalens API](https://quantopian.github.io/alphalens/alphalens.html)（0.2.1+） | `factor_information_coefficient` = 因子值与 N 期前向收益的 **Spearman Rank IC**，**逐期**计算（每期一个截面） |
| S5 | T1 学术 | [arXiv:2610.29663](https://arxiv.org/html/2610.29663)（2026） | 定义日频**横截面** Spearman IC，报告值为「日频 IC 的时间均值」 |
| S6 | T1 学术 | [arXiv:2606.20625v1](https://arxiv.org/html/2606.20625v1)（2026） | `RankIC_t = corr(rank(f_{i,t}), rank(r_{i,t+h}))`，对股票 `i` 做**横截面**秩化 |
| S7 | T1 学术 | [Meyes et al., *Ablation Studies in ANNs*, arXiv:1901.08644](https://arxiv.org/pdf/1901.08644.pdf)（2019） | 消融 = 移除组件并测量输出变化（反事实重跑）是评估组件贡献的标准做法 |
| S8 | T1 教学/官方 | [Gram-Schmidt Orthogonalization and Regression（Univ. of Bristol, matlib vignette）](https://www.stats.bris.ac.uk/R/web/packages/matlib/vignettes/aA-gramreg.html) | 正交化等价于「对既有变量回归取残差」；度量影响需要前/后两组值 |
| S9 | T3 社区 | [Qlib ScoreIC 工作流解读](https://www.vadim.blog/qlib-ai-quant-workflow-scoreic/) | 工程实现为 `groupby(datetime)` 后逐期 `corr(method='spearman')`（仅作旁证） |

### 7.1 调研结论

- **U-1（不可测表达）**：数值诊断容器以 `NaN` 表示「未定义/不可测」是生态惯例（S2/S3）；若需落 JSON，按 S1 转 `null`。NaN 与真实读数 `1.0`（恒等）语义不同，必须区分。
- **U-2（轴向）**：标准 Rank IC 是**逐期横截面**（S4/S5/S6）；`scipy.spearmanr` 的默认 `axis=0` 把「列」当变量——对 `dates × stocks` 面板必须在**行方向**（`axis=1` 或转置）计算，否则得到逐股票时序相关。
- **U-3（正交化）**：前/后值无法从中间数据取得（F-10）；消融方法学（S7）支持「关闭组件重跑取反事实」，正交化本身是回归残差（S8）——诊断侧关闭 hooks 重跑一次是合法且最小的测量方式。
- **U-4（版本）**：用户已裁决 **patch 3.18.1**。

---

## 8. 下一步

1. Step 3-4：按 §7.1 结论落 DESIGN（键映射表 + 新轴向 + NaN 契约 + 正交化反事实 + INV + 用例）。
2. Step 5-6：IMPLEMENTATION（落点 + 红→绿计划）。
3. Step 7-10：CHECKLIST + TDD + 全量回归 + ADD 审计。
