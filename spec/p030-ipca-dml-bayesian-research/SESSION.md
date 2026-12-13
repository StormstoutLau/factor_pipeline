# 批次 Session：IPCA / DML / 贝叶斯收缩研究分支（P-030 / Wave 2）

---

id: p030-ipca-dml-bayesian-research-SESSION
type: session
version: 1.6
status: draft
date: 2026-12-08
depends: [p028-eiv-applicability-audit-SESSION]
upstream: null
---

> **批次**：P-030 IPCA / DML / 贝叶斯收缩研究分支（Wave 2）
> **档位**：**T3**（调研阶段：Layer-0 研究 / 文档，零代码）；若 Stage A 裁决进入实施 → 另按 **T1** 扩档（独立 `scripts/` + `tests/`），在 Step 1 裁决后登记。
> **判档依据**（SPEC_PROCESS 判档规则 1）：本阶段改动路径 = `docs/PROGRESS.md` / `spec/p030-ipca-dml-bayesian-research/`，与 `{scripts/, tests/, tools/, .pre-commit-config.yaml, .github/workflows/}` 交集为 **∅** → Layer-0 → T3。
> **裁剪理由**：本批只做**三方法的数据 / 依赖 / 可识别性评估与裁决**；不接生产、不改 `fit/transform`、不新增 τ 消费者、默认零变更。任何方法实施（若裁决通过）另立 T1 子批次。
> **Spec 步骤**：T3 五步决策流（判档 → 事实核对 → 裁决 → 实施 → 验收）；立项、Step 1 调研、Step 2 复核、Step 3-4 裁决、Stage B（T1）Step 5-10 全部完成（全量 2569/36/0；CHECKLIST v1.2 final 40/40）。
> **回退点**：Stage B 回退 = 删除 `scripts/p030_ipca_bayes_research.py`、`tests/test_backtest/test_p030_ipca_bayes_research.py` 与 4 份 spec 文档；生产代码零改动。

---

## 0. 决策流（五步）

| 步 | 动作 | 结论 | 证据出口 |
|---|---|---|---|
| 1 | 判档与登记 | **已完成（2026-12-08）**：T3 调研阶段；PROGRESS P-030 → in-progress | `docs/PROGRESS.md` P-030 行 |
| 2 | 事实核对（Step 1） | **已完成（2026-12-08）**：F-1~F-10 代码事实 + D-1~D-6 数据面 + P-1~P-3 依赖面 + E-1~E-7 DOI 解析 + R-1~R-6 静态可识别性推演；探针未执行（untrusted）已披露；**Step 2 独立复核完成（PASS_WITH_FIXES，0×P1/1×P2/4×P3，S2-1~S2-5 已订正）→ RESEARCH v1.1 verified** | [RESEARCH.md](RESEARCH.md) §3 / §7 / §10 |
| 3 | 裁决（Step 3-4） | **已完成（2026-12-09）**：DML 关闭（不进入 Stage B）；IPCA 进入 Stage B（K∈{1,2,3} 预注册 + PCA 对照 + FS-A/FS-B）；贝叶斯仅最小先验敏感性；DESIGN v1.1 verified（Step 4 独立复核 0×P1/5×P2/7×P3 已订正） | [DESIGN.md](DESIGN.md) §2 / §7 |
| 4 | 实施 | **已完成（2026-12-09）**：Stage B（T1）`scripts/p030_ipca_bayes_research.py`（896 行）+ `tests/test_backtest/test_p030_ipca_bayes_research.py`（374 行，15 例）；定向 15 passed；Step 6 复核（0×P1/6×P2/8×P3）、Step 8 一致性（0×P1/5×P2/5×P3）、Step 10 ADD（0×P1/2×P2/4×P3）均已订正；不接生产、零新增依赖、不升版本 | IMPLEMENTATION.md v1.2 / CHECKLIST.md v1.2 |
| 5 | 验收 | **已完成（2026-12-09）**：全量 **2569 passed / 36 skipped / 0 failed**（1080.81 s，`out/p030_full_regression.log`）；CHECKLIST v1.2 final **40/40**；Step 10 ADD 复核 PASS 4.5/5；PROGRESS P-030 → done | SESSION §6 / PROGRESS L43 |

---

## 1. 立项信息与范围

### 1.1 用户批准

- **批准日期**：2026-12-08（用户指令「启动 P-030 立项」）。
- **前置**：Wave 0 适用性审计（P-028 done）+ Wave 1 低风险模块（P-027/P-028/P-029 全部 done）→ Wave 2 唯一未启动项。

### 1.2 范围

1. **IPCA**（Kelly, Pruitt & Su 2019）：以特征为载荷的潜在因子模型；评估当前面板（2020-2026、约 5684 股 × 1464 日、真实因子 6 个）下的 K 选择、收敛性、可识别性。
2. **DML**（Chernozhukov et al. 2018）：双重机器学习 / cross-fitting；评估本场景的 treatment / outcome / nuisance 定义是否成立（因子暴露→未来收益的映射并非天然因果结构）。
3. **贝叶斯收缩**（Kozak, Nagel & Santosh 2020；Feng-Giglio-Xiu 2020；Giglio-Liao-Xiu 2021）：因子定价的稀疏/收缩先验；评估当前因子池规模与先验设定空间。

### 1.3 非目标（职责边界）

- 不接 `fit/transform` / `pipelines_v2`；不新增 pipeline 开关；不新增 τ 消费者（E3/E5/Layer 3 零引用）。
- 不替代 P-028 的「披露 + 构造敏感性」结论；不宣称结构因果识别。
- 不修复数据缺陷（PIT 上市前记录见 P-029 G-5；barra/行业 2023-06 后缺失见 P-026 blocked）。
- 不新增运行时依赖；若评估发现必须新增，仅以 extra 形式单独立项并披露。

---

## 2. 三方法候选与评估维度

| 方法 | 核心文献 | 数据要求 | 依赖路径 | 主要风险 |
|---|---|---|---|---|
| IPCA | Kelly, Pruitt & Su (2019) JFE 134(3):501-524 | 特征面板 `X_{i,t}` + 收益 `r_{i,t+1}`；需较大 N、K 小 | numpy 交替最小二乘（ALS）自实现；无需新依赖 | K 选择无监督信号；因子数少（6）时 IPCA 退化为近似 PCA；缺失/停牌处理 |
| DML | Chernozhukov et al. (2018) Econometrics J. 21(1):C1-C68 | 明确 treatment `D`、outcome `Y`、控制 `X`；需 cross-fitting 折数 | scikit-learn（既有依赖）做 nuisance + 自实现 cross-fitting | **本场景无天然 treatment 定义**（因子暴露是连续特征而非干预）；正交化只消除 nuisance 偏差，不解决混杂 |
| 贝叶斯收缩 | Kozak, Nagel & Santosh (2020) JFE 135(2):271-292；Feng-Giglio-Xiu (2020) JF 75(3):1327-1370；Giglio-Liao-Xiu (2021) RFS 34(7):3456-3496 | 因子池（K 个因子）的溢价估计与协方差；先验需可辩护 | numpy/scipy 共轭先验或 MCMC（小 K 可用网格/Laplace） | 当前真实因子仅 6 个 → 收缩空间有限；先验选择的事后调参风险 |

> 依赖核验（立项目前事实）：`pyproject.toml` 核心依赖已含 `numpy/pandas/scipy/statsmodels/scikit-learn`（L25-34）→ 三方法均具备零新增依赖路径。

---

## 3. 前置约束与边界

1. **P-028 边界**：外部 IV 不可得、Shanken 不适用、衰减不可识别 → Wave 2 方法只能作为**研究性估计**，不得替代披露结论，不得成为 τ 决策依据。
2. **固定口径**：所有对照须固定 `construction_id` / `premium_stage`（P-028 EIV 敏感性：4/4 构造敏感，rank→normal +124%~+244%）。
3. **数据窗口**：因子 2020-01-02~2026-01-15（1464×6231）、价格 2020-01-02~2026-01-30（1475×5688）；行业/barra 止于 2023-06 → 不做行业/风格控制，需在工件 `meta.disclosure` 披露。
4. **可识别性诚实**：若某方法在本数据下不可识别（如 DML 无 treatment），结论必须是「不可行 / 不可判定」，不得用代理口径强行实现。

---

## 4. 分阶段计划

| 阶段 | 内容 | 档位 | 出口 |
|---|---|---|---|
| **Stage A 调研** | Step 1 调研：本仓事实（数据/依赖/既有模块）+ 三方法文献锚点 + 可识别性静态推演；RESEARCH.md | T3 | ✅ RESEARCH v1.1 verified |
| **Stage A 裁决** | Step 2-4：逐方法「可行 / 有条件可行 / 不可行」；决定是否进入 Stage B | T3 | ✅ [DESIGN.md](DESIGN.md) v1.1 verified（DML 关闭 / IPCA + 贝叶斯进入 Stage B） |
| **Stage B 实施**（仅裁决通过的方法） | 独立 research 脚本 + 测试（T1）；默认零变更、零新增依赖 | T1 | ✅ 实施完成（896 行；P-049 修复后 **974 行**；T030 15 例；Step 6/8/10 复核已订正；Step 10 已完成，全量 2569/36/0）；**P-049 修复**：判据/清洗/守卫 18 项代码修订 + 文档订正（v1.4 DESIGN / v1.3 IMPL） |

---

## 5. Step 1 调研计划

### 5.1 本仓事实（F 类）

- 数据面：因子/价格/收益面板形状、缺失率、因子清单（6 个真实因子）、`construction_id` / `premium_stage` 现值。
- 既有模块：`PremiumEstimator`（单遍截面回归 + 核平滑）、`FactorHealthDiagnoser`、`endogeneity_estimators`（DOLS/IFE/Lewbel）、`StatisticalClassifier`——确认 IPCA/DML/贝叶斯是否已有部分实现可复用（初步 grep：`ipca` / `dml` / `bayes` / `shrink`）。
- 依赖面：`pyproject.toml` 核心依赖 + extras；确认 sklearn 版本与 cross-fitting 可用性。

### 5.2 外部文献锚点（初始清单，Step 1 逐条解析 DOI）

| # | 文献 | 用途 |
|---|---|---|
| E-1 | Kelly, Pruitt & Su (2019), JFE 134(3):501-524 | IPCA 定义与估计 |
| E-2 | Chernozhukov et al. (2018), Econometrics Journal 21(1):C1-C68 | DML / cross-fitting |
| E-3 | Kozak, Nagel & Santosh (2020), JFE 135(2):271-292 | 贝叶斯收缩 / 稀疏定价 |
| E-4 | Feng, Giglio & Xiu (2020), JF 75(3):1327-1370 | 因子动物园收缩 |
| E-5 | Giglio, Liao & Xiu (2021), RFS 34(7):3456-3496 | 多重检验与收缩 |
| E-6 | Gu, Kelly & Xiu (2020), RFS 33(5):2223-2273 | ML 资产定价基准 |
| E-7 | Harvey & Liu (2021), JFE 141(2):413-435 | 因子选择与 lucky factors |

### 5.3 可识别性探针（静态/小样本）

> **注（Step 2 S2-5）**：本节为 Step 1 计划；探针**未执行**（工作区 untrusted），已登记为 Stage B 前置（RESEARCH §6 U-8 / §7.4）。

- IPCA：K=1..3 的 ALS 收敛与解释力（合成 + 真实小面板）；因子数不足时的退化行为。
- DML：treatment 定义可行性推演（若无 → 直接判不可行，不做实现）。
- 贝叶斯：K=6 时先验敏感性（合成）；是否具备可辩护的先验来源。

### 5.4 U 未决项（Step 1 登记）

- U-1：DML 的 treatment/outcome 在本场景是否有可辩护定义。
- U-2：IPCA 的 K 选择规则（信息准则 / 交叉验证 / 预注册固定）。
- U-3：贝叶斯先验（无信息 / 经济先验）与事后调参边界。
- U-4：是否允许新增 extra 依赖（当前判断：不需要）。
- U-5：Stage B 是否单独立 T1 批次（建议：是）。

---

## 6. 验收标准映射（PROGRESS P-030 ①~⑥）

| # | 验收标准 | 本阶段落点 |
|---|---|---|
| ① | 三方法数据/依赖/可识别性评估表 | Stage A RESEARCH.md §评估表 |
| ② | 独立 research 脚本（不接 `fit/transform`） | Stage B（T1，仅裁决通过的方法） |
| ③ | 新依赖仅 extra 且默认零新增 | 立项已核：核心依赖可覆盖；Stage A 复核 |
| ④ | 与 P-028 披露结论边界 | SESSION §3 约束 + RESEARCH 边界节 |
| ⑤ | 需用户批准立项后实施 | ✅ 2026-12-08 已批准 |
| ⑥ | 结论 + 重访条件落文档 | Stage A 裁决节 + §7 |

---

## 7. 风险与重访条件

| # | 风险 | 缓解 | 重访条件 |
|---|---|---|---|
| R-1 | DML 无天然 treatment → 方法不可行 | Step 1 直接判「不可行」，不做代理实现 | 若未来出现干预型场景（如政策冲击） |
| R-2 | IPCA 在 6 因子 / K 小面板退化 | 预注册 K 选择规则 + 合成对照 | 因子池扩展或面板延长 |
| R-3 | 贝叶斯收缩空间有限（K=6） | 仅做先验敏感性研究，不宣称定价改进 | 因子池显著扩展 |
| R-4 | 行业/barra 数据止于 2023-06 | 不做行业/风格控制，工件披露 | P-026 数据交付 |
| R-5 | 与 τ / 生产路径耦合 | 独立 research 脚本 + 默认关 + 0 引用守卫 | 若被提示接入生产 → 另立批次 |

---

## 8. 变更记录

| 版本 | 日期 | 变更 |
|---|---|---|
| 1.0 | 2026-12-08 | 立项：用户批准；T3 调研阶段；范围/非目标/三方法评估维度/分阶段计划/Step 1 计划落档 |
| 1.1 | 2026-12-08 | Step 1 调研完成：新增 [RESEARCH.md](RESEARCH.md) v1.0 draft（F/D/P/E/R 事实 + 三方法评估表 + U-1~U-9）；探针未执行（工作区 untrusted）已披露；Step 2 待启动 |
| 1.2 | 2026-12-08 | Step 2 独立复核完成（PASS_WITH_FIXES，0×P1/1×P2/4×P3）：RESEARCH 升 **v1.1 verified**——S2-1 F-5/R-3 补 [factor_significance.py](../../backtest/factor_significance.py#L62-L175) 双重 Lasso treatment 轮询披露（P2，DML 不可行结论不变）/ S2-2 R-1 参数计数控释注 / S2-3 §2.2 通道时点注 / S2-4 D-3 引用订正 / S2-5 本文件 §5.3 就地注记；§0 决策流同步；下一步 Step 3-4 裁决 |
| 1.3 | 2026-12-09 | Step 3-4 裁决完成：新增 [DESIGN.md](DESIGN.md) **v1.1 verified**——D1 DML 关闭 / D2 IPCA 进入 Stage B（K 预注册 + PCA 对照 + FS-A/FS-B）/ D3 贝叶斯最小先验敏感性 / D4 T1 脚本契约（含 adj/amount 输入）/ D5 月频与缺失口径 / D6 披露模板 / D7 PIT 门控 / D8 T030-1~13；Step 4 独立复核 0×P1/5×P2/7×P3 已订正；Stage B 待启动 |
| 1.4 | 2026-12-09 | Stage B（T1）实施 + Step 5-8：新增 `scripts/p030_ipca_bayes_research.py`（877 行）+ 测试（336 行，14 例）+ [IMPLEMENTATION.md](IMPLEMENTATION.md) v1.1 verified + [CHECKLIST.md](CHECKLIST.md) v1.0 draft；DESIGN v1.2（Step 6/8 订正）、RESEARCH v1.2（互链）；定向 14 passed；全量/Step 10 待收口 |
| 1.5 | 2026-12-09 | Step 9-10 收口：全量 **2569/36/0**（1080.81 s）；Step 10 ADD 0×P1/2×P2/4×P3 已订正并复核 PASS 4.5/5；脚本 896 行、测试 374 行/15 例；CHECKLIST v1.2 final 40/40；PROGRESS P-030 → done |
| 1.6 | 2026-12-09 | P-030 审计遗留修复（P-049）落地：§4 L84 行数/用例/收口状态订正为 896 行 + 15 例、Step 10 已完成；DESIGN v1.4（D-1~D-5）、IMPLEMENTATION v1.3（D-6）同步 |
