# P-030 Stage B — 异构独立复审报告（Step 10 之后补充审计）

---
id: p030-ipca-dml-bayesian-research-AUDIT
type: design
version: 1.1
status: verified
date: 2026-12-09
depends: [p030-ipca-dml-bayesian-research-CHECKLIST, p030-ipca-dml-bayesian-research-IMPLEMENTATION, p030-ipca-dml-bayesian-research-DESIGN]
upstream: null
---

> **审计日期**: 2026-12-09　**审计方法**: 独立只读复审 + 独立数值探针（SPEC_PROCESS RULE-5 / RULE-6）
> **异构性声明（RULE-5）**: 实施由 **DeepSeek-V4.1-Flash** 完成，本复审由 **MiniMax-M4** 执行，**基座异构成立**，无需「同基座降级」标注；复审上下文不含实施会话判断，结论全部由 E1/E2/E3/E4 重建，E5（推测）不支撑任何判定。
> **审计纪律（SPEC_COMPLIANCE D-002 / §6.3）**: 本审计**不修改任何代码 / 测试 / 设计 / 验收文档**；发现以「问题 + 复现命令」列出，修复另立 REWORK 或新 P 行。
> **v1.1 复核声明（2026-12-09）**: 本报告经**审计复核**（§9）。复核方为 **DeepSeek-V4.1-Flash**，即 P-030 Stage B 的实施方，**存在利益相关冲突**，不构成独立复核；复核只做「审计断言是否成立」的机械回源与独立探针，不以立场采信。复核结论：**总结论成立**（0×P1 / 5×P2 方向全部成立，无 P1 遗漏）；订正 4 项（C-1~C-4）、补充 4 项 P3（R-1~R-4）；复核后计数 **0×P1 / 5×P2 / 15×P3**。
> **审计对象**: `scripts/p030_ipca_bayes_research.py`（896 行）+ `tests/test_backtest/test_p030_ipca_bayes_research.py`（374 行 / 15 例）+ RESEARCH v1.2 / DESIGN v1.3 / IMPLEMENTATION v1.2 / CHECKLIST v1.2 final / SESSION v1.5
> **结论**: **PASS_WITH_FIXES** — **0×P1 / 5×P2 / 11×P3**（v1.0 原文；v1.1 复核后 **0×P1 / 5×P2 / 15×P3**，见 §9）；核心数学与工程边界全部独立复核通过；5 项 P2 集中在**度量口径与设计文档的一致性**（退化判据、收益清洗、截面变换、贝叶斯特征数、exit 3 分支可达性），均不涉及生产路径、依赖或版本。

---

## §1 审计范围与方法

1. **通读**：`scripts/p030_ipca_bayes_research.py` 全文（I/O、月频/掩码/窗口、截面与面板、共线、IPCA ALS、PCA、稳定性、贝叶斯、披露、JSON/Markdown、CLI）+ 测试文件 15 例 + 四份 spec 文档。
2. **独立数值探针**（脚本置于工作区外临时目录，不写工作区）：`_normalize` 不变式、`_procrustes` / `subspace_angles` 对 scipy、ALS Γ 步 kron+reshape 对暴力解、ALS EV 单调性、冻结月边界、贝叶斯闭式对独立复算、价格因子与月末口径对 P-028 参考实现、截面变换对 P-028、收益极端值守卫、PCA complete-case 覆盖率、退出码与 `main` 端到端、JSON 序列化边界、真实规模耗时。
3. **独立门禁复跑**：全量 `python -m pytest -q`、`ruff check` 两文件、`git status` 生产零改动核对。
4. **RULE-6 取证矩阵**：E1 = 可重放命令 / 工件读数；E2 = 独立复算；E3 = 静态读码；E4 = 文档比对；**E5 推测不入结论**。

## §2 门禁独立复验（审计独立读数）

| 门禁 | 审计读数 | 判定 |
|------|---------|------|
| G1 全量回归（独立复跑） | `python -m pytest -q` → **2569 passed / 36 skipped / 0 failed**（1173.50 s / 0:19:33，100 warnings）；与实施方 1080.81 s 读数**计数一致** | 通过 |
| G2 静态门禁（独立复跑） | `ruff check scripts/p030_ipca_bayes_research.py tests/test_backtest/test_p030_ipca_bayes_research.py` → **All checks passed!** | 通过 |
| G3 生产零改动 | `git status --short`（HEAD `5877094`）：仅 `docs/PROGRESS.md` / `docs/PROJECT_STATUS.md` / `docs/SPEC_COMPLIANCE.md` / `spec/p029-.../CHECKLIST.md` 为 M；新增 `scripts/p030_*.py` / `tests/test_backtest/test_p030_*.py` / `spec/p030-*` / `spec/p048-*`；`pyproject.toml` 与 `backtest/` 零改动 | 通过（INV-1 / K-01） |
| G4 零耦合 | 读码 + T030-8/T030-13：无 `factor_pipeline` 导入、无 `def fit` / `def transform`、无 `tau_stage` / `residual_threat_tau` / `effective_weights` / `estimate_with_errors`、无 `dml` / `double_ml` / `treatment` | 通过（INV-1/INV-3） |
| G5 CLI 端到端（审计自建 fixture） | `main([...])` → **exit 0**（0.89 s）；JSON 七顶层键 `meta/ipca/pca/bayes/disclosure/warnings/available_windows`；Markdown 含「退化标记」列与贝叶斯表（31 行）；`warnings=["FS-B: months=24 < 36 -> skipped"]` | 通过（F-11 / T-09） |
| G6 确定性（INV-10） | T030-9 同 seed 两次运行除 `generated_at` 外逐位一致（测试断言，审计未复跑该断言外的路径） | 通过 |

## §3 独立探针读数（数学 / 口径 / 边界）

| # | 探针 | 审计读数 | 判定 |
|---|------|---------|------|
| A-1 | `_normalize` 不变式（K=1,2,3） | 预测保持 `f@Γ'` 逐位一致、Γ 列单位范数、f 列正交、首有效月符号为正 —— 4 项 × 3 档全 true | 通过（S6-1 / S10-1 订正确认） |
| A-2 | `_procrustes` vs `scipy.linalg.orthogonal_procrustes(b, a)` | 3/3 旋转矩阵逐位相同；对齐误差 2.7596 / 2.7394 / 3.2659 与 scipy 完全一致 | 通过 |
| A-3 | `subspace_angles` vs `scipy.linalg.subspace_angles` | 3/3 逐值一致（≤1e-6） | 通过 |
| A-4 | ALS Γ 步 `Σ kron(z'z, ff')` + `reshape(P,K)` vs 暴力逐观测解 | max abs diff **1.11e-16**（行主序 p→k 确认） | 通过 |
| A-5 | ALS 目标单调性（max_iter ∈ {1,2,3,5,10,20,60}） | EV = 0.97696199 → 0.9999454 → 0.999948 → 持平，**单调不降** | 通过 |
| A-6 | 冻结月边界（某月有效股票 2 < K+1） | 不崩；EV=0.999947 有限；`n_iter=4` | 通过 |
| A-7 | 贝叶斯闭式 vs 独立复算（去均值 OLS + plug-in σ̂² + 共轭后验） | `ols_mean` 1.03e-14；τ=0.1 0.0；τ=1 7.8e-18 | 通过（C-3 订正确认） |
| A-8 | 价格因子 vs P-028 `verify_layer3_hac_real.build_factors` | momentum_1m / reversal_1w / volatility_1m / amihud_1m **max abs diff = 0.0**（4/4 逐位一致） | 通过（F-02 / D-030-5） |
| A-9 | 月末口径 vs P-028 `month_end` | 取值一致（3.0 vs 3.0）；p030 额外 `dropna(how="all")` + `to_period("M")`；非单调索引输入仍返回正确值 | 通过（S6-5） |
| A-10 | 截面变换 vs P-028 `cross_section_prep` | **不等价**：p030 `winsor_rank_z` vs P-028 缩尾+z → max abs diff **3.23~3.54**，corr **0.73~0.78** | **见 H-5** |
| A-11 | 收益极端值守卫 | p030 `prepare_panel` **无** `|r|>1` 过滤；含 `|r|=5.0 / 3.0` 的月被保留；按 P-028 口径屏蔽后 IPCA EV 0.006568 → 0.002559（相对 61%） | **见 H-2** |
| A-12 | PCA complete-case 覆盖率门槛 | 晚上市占比 35% → coverage **0.65**（<0.8 → 退化标记恒 `None`）；15% → 0.85（过门槛） | **见 H-1** |
| A-13 | 退化判据在纯噪声面板 | K=1：IPCA 0.0045 / PCA 0.0340 → `|Δ|=0.0295 < 0.05` → **flag=True**；K=2 0.0082/0.0668、K=3 0.0114/0.0981 → False | **见 H-1** |
| A-14 | 退化判据在有信号面板 | K=1 0.5959/0.0940；K=2 0.9999/0.1490；K=3 0.9999/0.1988 → 全 False | **见 H-1** |
| A-15 | 解释方差可为负 | 收益整体平移 +5.0 后 IPCA EV = **−24.64**（无截距 + 全局均值 SST） | **见 H-1** |
| A-16 | `run` 的 `avg_stocks < MIN_STOCKS` 守卫 | `prepare_panel` 默认 `min_stocks=300`；保留月最小股票数 = 300；299 股输入 → 0 条记录（全 `thin_month`）→ **守卫不可达** | **见 H-3** |
| A-17 | 贝叶斯特征数 | 含完全共线列时 `check_collinearity` 剔除 1 列 → `bayes.n_features=5` ≠ DESIGN D3 的 6 | **见 H-4** |
| A-18 | FS-B 月集合 vs FS-A | 仅价格因子缺 1 月 → FS-A 10 月 / FS-B 9 月（FS-B ⊆ FS-A 成立） | 观察项 O-1 |
| A-19 | 稳定性 `n_restarts` 敏感性 | 模块（`n_restarts=1`）主角度 0.0301°；restarts=3/5 均为 0.0303°（Δ 0.0002°） | 观察项 O-2（无实质影响） |
| A-20 | 真实规模耗时（T=70 / N=4000 / P=10） | `explained_variance` 0.0364 s/次；ALS 0.0345 s/迭代 → 每特征集 2400 迭代 ≈ 82.7 s，两特征集 ≈ **165.5 s（外推，未端到端实测）** | **见 H-12** |
| A-21 | `winsor_rank_z` 返回类型 | 正常路径 `ndarray`（注解 `-> pd.Series`）；退化分支 `Series`；混装 `pd.DataFrame` → shape (400,2)、0 NaN（当前不致错） | **见 H-6** |
| A-22 | `_jsonable` 边界 | `np.bool_(True)` → `json.dumps` **TypeError** | **见 H-8** |
| A-23 | `check_collinearity` 键集 | `insufficient` 分支键 = `condition_number/correlation/dropped/keep/rank/status`（**无 `kept_features`**） | **见 H-7** |

## §4 发现清单

### 4.1 P2（应修，5 项）

| # | 等级 | 发现 | 证据 | 建议动作（不代修） |
|---|---|---|---|---|
| H-1 | **P2** | `ipca_degenerates_to_pca` 比较**两种不可比的「解释方差」**：IPCA EV = 无截距模型的 `1−SSR/SST`（SST 用**全局均值**），PCA EV = 逐股去均值收益面板的**方差份额**；`|Δ|<0.05` 阈值因此由 K 与面板维度决定而非退化本身。纯噪声面板 K=1 触发 True（A-13），合成 fixture 上 `FS-A:K1` 亦为 True（G5）。另：EV 口径未在 DESIGN/IMPL 定义，且可为负（A-15）。**复核订正 C-1/C-2**：①「真实面板覆盖率 <0.8 → 恒为 None → R-1 缓解失效」原为 E5 推测，降级为待实测；②「误判」改为「**判据不可辨识**」——解析验证表明真退化时判据正确触发（完全退化 diff≈0.005 < 0.05），问题是无信号面板同样触发 | E1 A-12/A-13/A-14/A-15 + G5 + 复核 §9 E-5 | 明确 EV 口径定义并登记；退化判据改为同口径（如 IPCA 预测对 PCA 因子回归的增量解释力）或降级为「仅报两读数、不做判定」；真实覆盖率留受控环境实测 |
| H-2 | **P2** | **收益极端值守卫缺失**：P-028 参考实现 `cross_section_prep` 有 `r.mask(r.abs() > 1.0)`，P-030 `prepare_panel` 仅 `dropna()`；`|r|=5.0 / 3.0` 的月被保留。DESIGN D5 / IMPL §2 均未披露该差异。**复核注**：EV 0.006568 → 0.002559 的「相对 61%」系**合成噪声面板 + 人工注入**，绝对变化仅 0.004，真实影响待实测；P2 等级依据为「清洗缺失且未披露」而非该读数 | E1 A-11 + E3 读码（`scripts/verify_layer3_hac_real.py:83`） | 补 `|r|>1` 屏蔽并计数披露，或在 DESIGN D5 显式登记「不做收益极值屏蔽」及其理由 |
| H-3 | **P2** | DESIGN D4 / D8 T030-11 的「**月均股票 <300 → exit 3**」在 `run` 中**不可达**：`prepare_panel` 已按月 ≥300 过滤（保留月最小 300），`run` 的 `avg_stocks < MIN_STOCKS` 为死代码；T030-9 的 thin 用例（100 股 × 40 月）实际走的是 `thin_month → 月数 <36 → exit 3`，测试注释「月数足够但月均股票 <300」与实际机制不符 | E1 A-16 + E3 读码（`run` L766-L771） | 删除死代码或改为「单月股票数门槛」表述；订正 T030-9 注释与 CHECKLIST F-11/T-09 证据描述 |
| H-4 | **P2** | 贝叶斯臂实际使用**共线剔除后的特征集**（`n_features` 可 < 6），与 DESIGN D3「特征集：仅 FS-A（P=6）」不一致；`construction_id` 侧的同类偏差已由 D-030-3 登记，贝叶斯臂未登记。**复核注**：剔除本身是 D5 前置约束的强制执行，且 `bayes.n_features` 已输出可追溯；本项属**文档未载明条款交互**，等级偏严（P2→P3 可商榷），维持 P2 因 P=6 是预注册声明 | E1 A-17 | 在 DESIGN D3 / IMPL §6 登记「贝叶斯沿用共线剔除后特征集」，或改为固定 6 特征（剔除前）并单独披露 |
| H-5 | **P2** | DESIGN D5 称 `winsor_rank_z`「沿 P-027 Stage 1 / **P-028 固定口径**」，但 P-028 的「当前预处理口径」是 `winsor_z`（缩尾+均值/标准差 z），两者**不等价**（max abs diff 3.23~3.54，corr 0.73~0.78）；DESIGN 同时把 `winsor_z` 列为「敏感性对照」，Stage B 未实现该对照。**复核订正 C-3**：P-028 EIV 报告**确实含** `winsor_rank_z` 变体（`EIV_SENSITIVITY_P028.md` L31/L44），故「沿 P-028」非完全无据——问题是它不是 P-028 的「固定/当前」口径；「可比性声明不成立」收紧为「引用不准确 + 敏感性臂未实现」 | E1 A-10 + E4 文档比对（`docs/analysis/EIV_SENSITIVITY_P028.md` L31/L44；`scripts/verify_layer3_hac_real.py` L84-L89） | 订正 DESIGN D5 引用为「沿 P-027 Stage 1（`winsor_rank_z`）；P-028 当前口径为 `winsor_z`，本批未做该敏感性臂」 |

### 4.2 P3（提示，v1.0 原文 11 项；v1.1 复核后 15 项 = H-6~H-16 + R-1~R-4）

| # | 发现 | 证据 |
|---|---|---|
| H-6 | `winsor_rank_z` 正常路径返回 `np.ndarray`，与注解 `-> pd.Series` 不符（退化分支返回 `Series`）；当前 `pd.DataFrame(z_cols)` 按位置对齐不致错（shape (400,2)、0 NaN），但下游若改为按索引对齐会静默错位 | E1 A-21 |
| H-7 | `check_collinearity` 的 `insufficient` 分支缺 `kept_features`（键集与 `ok` 分支不一致）；`run` 中不可达（flat 行 ≥ 36×300） | E1 A-23 |
| H-8 | `_jsonable` 不处理 `np.bool_` → `json.dumps` TypeError；当前输出无触发点，属潜在缺口 | E1 A-22 |
| H-9 | `als_ipca` 不输出 `converged` 布尔字段；`n_iter == max_iter(200)` 需读者自行推断未收敛 | E3 读码 |
| H-10 | `load_market` 仅 `reindex`，无 adj/amount 列对齐守卫；列名不匹配 → `adj_price` 全 NaN → 收益全 NaN → exit 3 且无根因提示 | E3 读码 |
| H-11 | 上市掩码口径与 P-028 `build_eligible`（`list_date + 365 天` 成熟期）不同（P-030 仅 `date < list_date`），差异未在 DESIGN D7 / IMPL 登记 | E3 + E4 |
| H-12 | 性能预算证据与真实配置不匹配：T030-10 测 72×600×6 / `max_iter=60` / `n_restarts=1` / 无稳定性 / 无 FS-B；真实为 70×4000×10、每特征集 2400 迭代。实测 0.0345 s/迭代 → 外推两特征集 ≈165.5 s（未端到端实测） | E1 A-20 |
| H-13 | 失败路径（exit 2/3）JSON 无七顶层键；`main` 会用错误载荷覆盖同名 `--output-json`（上一次成功输出被覆盖） | E3 读码 |
| H-14 | `available_windows` 在 `--mask-pre-listing` 之后计算（post-mask 口径），IMPL §3 未说明 | E3 读码 |
| H-15 | 文档漂移（**复核订正 C-4**）：成立部分——IMPLEMENTATION L16「基于设计 DESIGN v1.2」（实为 v1.3）；L75 `resample("ME")`（实为 `pd.offsets.MonthEnd()`，行为等价但表述不一致）；P-030 SESSION §4 表「877 行 + 14 例；全量/Step 10 收口中」（实为 896 行 / 15 例 / Step 10 已完成）。**撤回部分**——SESSION §0 步 3「DESIGN v1.1」是 Step 3-4 完成时的**历史记录**，非当前版本引用，不属漂移 | E4 文档比对（`IMPLEMENTATION.md` L16 / L75；`SESSION.md` L84） |
| H-16 | TDD 红阶段未前置（IMPL §5 已如实披露「先实现、后测试」）——流程偏差已披露，登记为观察项 | E4 |
| **R-1** | **复核补充（P3）**：`render_markdown` 对 `bayes.tau_*` 的 `l2_distance_to_ols` / `sign_stability` 直接 f-string 格式化，非有限值输出 `nan` / `inf`（`_fmt` 只用于 EV 与 `l2_ratio_to_ols`） | 复核 §9 E-1：`\| 0.1 \| nan \| - \| inf \|` |
| **R-2** | **复核补充（P3）**：`available_windows.monthly_nan_ratio` 是「**日度**缺失率按月平均」，而 IMPL §3 写「逐月缺失率」（易读作月频面板缺失率）；两者语义不同（月末有值但月内缺失 → 0.95 vs 0.0） | 复核 §9 E-2 |
| **R-3** | **复核补充（P3）**：`--k-max` 无正数校验，`0` / `-2` 均被接受 → `range(1, ...)` 为空，`ipca` 为空但 `exit 0` | 复核 §9 E-3 |
| **R-4** | **复核补充（P3）**：`build_disclosure` 的 `n_stocks` 用 `int(avg_stocks)` 截断（300.9 → 300） | 复核 §9 E-4 |

### 4.3 观察项（已核实，非缺陷）

- **O-1**：FS-B 月集合 ⊆ FS-A（E1 A-18），故 DESIGN D4「FS-A 与 FS-B 均不足才 exit 3」在实现上等价于「FS-A 不足」；`bayes={}` 且 exit 0 的组合**不可达**（此前遗留疑问关闭）。
- **O-2**：前后半样本稳定性使用 `n_restarts=1` 与 `3/5` 的主角度差异 0.0002°（E1 A-19），不构成优化器噪声污染。
- **O-3**：`month_end_last` 对非单调索引仍返回正确月末值（A-9）。

## §5 复现命令（cwd = 仓库根，PowerShell）

```powershell
# G1 全量 / G2 静态
python -m pytest -q
& "C:\Users\Peng\AppData\Local\Programs\Python\Python312\Scripts\ruff.exe" check scripts/p030_ipca_bayes_research.py tests/test_backtest/test_p030_ipca_bayes_research.py

# H-1 退化判据在纯噪声面板误触发 + EV 可为负
python -c "import importlib.util,numpy as np;from pathlib import Path;p=importlib.util.spec_from_file_location('m','scripts/p030_ipca_bayes_research.py');m=importlib.util.module_from_spec(p);p.loader.exec_module(m);g=np.random.default_rng(7);z=g.normal(size=(60,300,6));r=g.normal(size=(60,300));print([(k,round((ip:=m.als_ipca(z,r,k,seed=7))['explained_variance'],4),round((pc:=m.pca_baseline(r,k))['explained_variance'],4),abs(ip['explained_variance']-pc['explained_variance'])<0.05) for k in (1,2,3)]);print('EV_neg',round(m.als_ipca(z,r+5.0,2,seed=7,n_restarts=1)['explained_variance'],4))"

# H-2 收益极端值守卫缺失
python -c "import importlib.util,inspect,numpy as np,pandas as pd;from pathlib import Path;p=importlib.util.spec_from_file_location('m','scripts/p030_ipca_bayes_research.py');m=importlib.util.module_from_spec(p);p.loader.exec_module(m);per=pd.period_range('2021-01',periods=4,freq='M');st=pd.Index([f'S{i:03d}' for i in range(320)]);f={'a':pd.DataFrame(np.random.default_rng(1).normal(size=(4,320)),index=per,columns=st)};r=pd.DataFrame(np.random.default_rng(2).normal(scale=0.05,size=(4,320)),index=per,columns=st);r.iloc[1,7]=5.0;recs,w,d=m.prepare_panel(f,r,['a']);print('max_abs_ret_per_month',[round(float(np.abs(rec[3]).max()),3) for rec in recs]);print('has_abs_filter','abs(' in inspect.getsource(m.prepare_panel))"

# H-3 avg_stocks 守卫不可达
python -c "import importlib.util,inspect,numpy as np,pandas as pd;from pathlib import Path;p=importlib.util.spec_from_file_location('m','scripts/p030_ipca_bayes_research.py');m=importlib.util.module_from_spec(p);p.loader.exec_module(m);per=pd.period_range('2021-01',periods=6,freq='M');st=pd.Index([f'S{i:03d}' for i in range(299)]);f={'a':pd.DataFrame(1.0,index=per,columns=st)};r=pd.DataFrame(0.0,index=per,columns=st);recs,w,d=m.prepare_panel(f,r,['a']);print('retained',len(recs),'min_stocks_default',inspect.signature(m.prepare_panel).parameters['min_stocks'].default,'dropped',[x['reason'] for x in d])"

# H-4 贝叶斯特征数偏离 DESIGN D3
python -c "import importlib.util,numpy as np;from pathlib import Path;p=importlib.util.spec_from_file_location('m','scripts/p030_ipca_bayes_research.py');m=importlib.util.module_from_spec(p);p.loader.exec_module(m);g=np.random.default_rng(5);x=g.normal(size=(40,310,6));x[:,:,5]=x[:,:,0];c=m.check_collinearity(x,list('abcdef'));xk=x[:,:,c['keep']];r=xk@g.normal(size=xk.shape[2])+g.normal(scale=0.1,size=(40,310));b=m.bayes_prior_sensitivity(xk,r);print('kept',c['kept_features'],'bayes_n_features',b['n_features'],'design_D3',6)"

# H-5 截面变换与 P-028 不等价（对照 P-028 缩尾+z 公式）
python -c "import importlib.util,numpy as np,pandas as pd;from pathlib import Path;p=importlib.util.spec_from_file_location('m','scripts/p030_ipca_bayes_research.py');m=importlib.util.module_from_spec(p);p.loader.exec_module(m);g=np.random.default_rng(2026);s=pd.Series(g.lognormal(0,1.2,400));s.iloc[0]=500.0;a=np.asarray(m.winsor_rank_z(s),float);lo,hi=s.quantile([0.01,0.99]);c=s.clip(lo,hi);b=((c-c.mean())/c.std()).to_numpy();print('max_abs_diff',round(float(np.abs(a-b).max()),4),'corr',round(float(np.corrcoef(a,b)[0,1]),4))"

# H-6 / H-7 / H-8 返回类型、键集、np.bool_
python -c "import importlib.util,numpy as np,pandas as pd;from pathlib import Path;p=importlib.util.spec_from_file_location('m','scripts/p030_ipca_bayes_research.py');m=importlib.util.module_from_spec(p);p.loader.exec_module(m);s=pd.Series(np.random.default_rng(1).normal(size=50));print('normal',type(m.winsor_rank_z(s)).__name__,'degenerate',type(m.winsor_rank_z(pd.Series(1.0,index=s.index))).__name__)"
python -c "import importlib.util,numpy as np;from pathlib import Path;p=importlib.util.spec_from_file_location('m','scripts/p030_ipca_bayes_research.py');m=importlib.util.module_from_spec(p);p.loader.exec_module(m);print('insufficient_keys',sorted(m.check_collinearity(np.random.default_rng(3).normal(size=(2,3,4)),list('abcd')).keys()))"
python -c "import importlib.util,json,numpy as np;from pathlib import Path;p=importlib.util.spec_from_file_location('m','scripts/p030_ipca_bayes_research.py');m=importlib.util.module_from_spec(p);p.loader.exec_module(m);print(json.dumps(m._jsonable({'f':np.bool_(True)})))"
```

## §6 范围限制与未取证项

1. **真实数据未运行**：工作区 untrusted，`E:\Ashare_data` 端到端运行未执行；所有「真实面板」相关判断（A-12 覆盖率、A-20 耗时）均为**合成面板实测 + 结构性外推**，已按 E5 纪律标注，不作为「通过/失败」判定依据。
2. **A-20 耗时为外推**：基于实测 0.0345 s/迭代 × 2400 迭代/特征集；未端到端实测全流程（含 I/O、PCA、共线、稳定性）。
3. 未复核 `out/p030_full_regression.log` 之外的 CI 配置（`.github/workflows`）——本批未改 CI。

## §7 处置建议（审计不修复）

- 建议将 H-1~H-5（5×P2）登记为**独立 REWORK 批次 / 新 P 行**（编号由 `docs/PROGRESS.md` 分配），修复后按 RULE-5 再次异构复核；H-6~H-16（11×P3）可并入同一 REWORK 的文档与守卫清理。
- 在 REWORK 落地前，**CHECKLIST v1.2 final（40/40）与 PROGRESS「P-030 → done」不应被解读为「口径无遗留」**：本审计的 5 项 P2 全部位于**度量口径 / 设计文档一致性**层，不影响生产路径、依赖与版本，但影响 R-1（退化检测）与跨批次构造口径可比性。
- 本审计**未修改**任何代码、测试或既有 spec 文档（SPEC_COMPLIANCE §6.3）。

## §8 变更记录

| 版本 | 日期 | 变更 |
|---|---|---|
| 1.0 | 2026-12-09 | 异构独立复审（MiniMax-M4 复审 DeepSeek-V4.1-Flash 实施）：独立全量 2569/36/0（1173.50 s）+ ruff 绿 + 生产零改动；23 项独立探针；结论 PASS_WITH_FIXES（0×P1 / 5×P2 / 11×P3）+ 3 观察项；只取证不修复 |
| 1.1 | 2026-12-09 | **审计复核**（DeepSeek-V4.1-Flash 复核 MiniMax-M4 审计报告；复核方=实施方，利益冲突已声明，不构成独立复核）：总结论成立（0×P1 / 5×P2 方向全部成立，无 P1 遗漏）；订正 C-1~C-4（H-1 的 E5 降级与「不可辨识」定性、H-2 证据强度标注、H-4 等级商榷、H-5 补充 P-028 EIV 变体事实、H-15 部分撤回）；补充 R-1~R-4（P3）；复核后计数 **0×P1 / 5×P2 / 15×P3**；§9 记录 |

## §9 审计复核记录（2026-12-09）

**方式**：复核方 **DeepSeek-V4.1-Flash**（P-030 Stage B 实施方）对 §1-§7 的审计断言逐条回源 + 4 项独立探针（`render_markdown` 非有限值、`monthly_nan_ratio` 语义、`--k-max` 校验、`n_stocks` 截断）+ 1 项 EV 口径解析验证。**利益冲突披露**：复核方即被审计实施方，**不是独立复核**；结论仅以可重放证据为准，不采信立场性判断。

### 9.1 复核结论

| 项 | 结论 |
|---|---|
| 审计总结论 | **成立**：PASS_WITH_FIXES；0×P1 / 5×P2 方向全部成立；核心数学复核（A-1~A-9：`_normalize` / Procrustes / 子空间角 / ALS Γ 步 / EV 单调 / 冻结月 / 贝叶斯闭式 / 价格因子逐位 / 月末口径）**全部正确** |
| P1 遗漏 | **无** |
| 复核后计数 | **0×P1 / 5×P2 / 15×P3**（11 项原 P3 + 4 项补充） |
| 处置建议 | 维持 §7：5×P2 登记 REWORK；15×P3 并入同一 REWORK |

### 9.2 订正项（C-1~C-4）

| # | 等级 | 订正内容 | 证据 |
|---|---|---|---|
| C-1 | **P2（审计取证纪律）** | H-1 原用「真实面板覆盖率 <0.8 大概率恒为 None → R-1 缓解实际失效」支撑结论，属 **E5 推测**，违反审计 §1.4「E5 不入结论」；已降级为「待受控环境实测」 | H-1 原文 vs §1.4；真实覆盖率未实测 |
| C-2 | P3（定性） | H-1「纯噪声面板误判」改为「**判据不可辨识**」：解析验证显示完全退化时 IPCA-style EV=0.392665 vs PCA-style EV=0.397841（diff 0.0052），判据**正确触发**；问题是无信号面板（IPCA≈0 / PCA=0.034，diff 0.0295）同样触发 → 无法区分「真退化」与「无信号」 | 复核探针 `ev_caliber_gap`；A-13/A-14 |
| C-3 | P3（事实补充） | H-5 补充：P-028 EIV 报告**含** `winsor_rank_z` 变体（`EIV_SENSITIVITY_P028.md` L31/L44），只是「当前预处理口径」为 `winsor_z`；「可比性声明不成立」收紧为「引用不准确 + 敏感性臂未实现」 | E4 文档比对 |
| C-4 | P3（事实订正） | H-15 **撤回**「SESSION §0 步 3『DESIGN v1.1』」——该处为 Step 3-4 完成时的历史记录，非当前版本引用；保留 IMPL L16 / L75 与 SESSION §4「877 行 + 14 例」三项 | E4 |

### 9.3 补充项（R-1~R-4，P3）

| # | 探针读数 | 判定 |
|---|---|---|
| E-1 | `render_markdown` 在 `l2_distance_to_ols=nan` / `sign_stability=inf` 下输出 `\| 0.1 \| nan \| - \| inf \|`；`_fmt` 未覆盖这两列 | **R-1** 成立（P3） |
| E-2 | 1 月仅月末最后 1 日有值：`monthly_nan_ratio["2021-01"]=0.95`，而月末面板缺失率 = `0.0` | **R-2** 成立（P3，口径需在 IMPL §3 写明「日度月均」） |
| E-3 | `build_parser().parse_args(["--k-max","0"])` → `0`；`["--k-max","-2"]` → `-2`，均无拒绝 | **R-3** 成立（P3，空 `ipca` + exit 0） |
| E-4 | `build_disclosure(..., n_stocks=300.9, ...)` → `data_window.n_stocks=300` | **R-4** 成立（P3） |
| E-5 | EV 口径解析：完全退化（PCA 第 1 主成分作 IPCA 预测）时两 EV 差 0.0052；月度均值占 SST 1.15% | 支撑 C-2；H-1 的「口径不可比」成立 |

### 9.4 等级商榷（不改计数）

- **H-4**（贝叶斯特征数）：共线剔除是 D5 前置约束的强制执行，`bayes.n_features` 已输出；本项属「文档未载明条款交互」，**P2→P3 可商榷**，维持 P2 因 P=6 是预注册声明。
- **H-2**（收益极值守卫）：代码事实与披露缺失成立；但「相对 61%」的证据为合成噪声面板（绝对变化 0.004），不足以单独支撑 P2 → P2 依据改为「清洗缺失且未披露」。

### 9.5 复核用探针复现命令

```powershell
# E-1 render_markdown 非有限值
python -c "import importlib.util;from pathlib import Path;p=importlib.util.spec_from_file_location('m','scripts/p030_ipca_bayes_research.py');m=importlib.util.module_from_spec(p);p.loader.exec_module(m);print([l for l in m.render_markdown({'meta':{'generated_at':'x','start':'a','end':'b'},'ipca':{},'pca':{},'bayes':{'tau_grid':[0.1],'tau_0.1':{'l2_distance_to_ols':float('nan'),'l2_ratio_to_ols':None,'sign_stability':float('inf')}},'disclosure':{'text':'t','construction_id':'c','pit_status':'n'},'warnings':[]}).splitlines() if '| 0.1 |' in l])"

# E-2 monthly_nan_ratio 语义
python -c "import importlib.util,numpy as np,pandas as pd;from pathlib import Path;p=importlib.util.spec_from_file_location('m','scripts/p030_ipca_bayes_research.py');m=importlib.util.module_from_spec(p);p.loader.exec_module(m);d=pd.bdate_range('2021-01-04','2021-02-26');f=pd.DataFrame(1.0,index=d,columns=[f'S{i}' for i in range(10)]);jan=d[d.month==1];f.loc[jan[:-1]]=np.nan;w=m.available_windows({'f':f})['f']['monthly_nan_ratio'];mm=m.month_end_last(f);print({k:round(v,4) for k,v in w.items()}, {str(k):round(float(v),4) for k,v in (1.0-mm.notna().mean(axis=1)).items()})"

# E-3 --k-max 无校验
python -c "import importlib.util;from pathlib import Path;p=importlib.util.spec_from_file_location('m','scripts/p030_ipca_bayes_research.py');m=importlib.util.module_from_spec(p);p.loader.exec_module(m);print([m.build_parser().parse_args(['--k-max',v]).k_max for v in ('0','-2')])"

# E-4 n_stocks 截断
python -c "import importlib.util;from pathlib import Path;p=importlib.util.spec_from_file_location('m','scripts/p030_ipca_bayes_research.py');m=importlib.util.module_from_spec(p);p.loader.exec_module(m);print(m.build_disclosure('c',10,300.9,'a','b',False,None)['data_window']['n_stocks'])"
```

### 9.6 复核范围限制

- 复核方**未重跑**全量回归（沿用 v1.0 的 1173.50 s 读数）；未访问 `E:\Ashare_data`（untrusted）→ H-1 的真实覆盖率、H-2 的真实收益极值影响仍为**未取证实测**。
- 复核**未修改**任何代码 / 测试 / 既有 spec 文档；本节只订正审计报告自身。
