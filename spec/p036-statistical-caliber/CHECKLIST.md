# 审查验收 Checklist：P-036 统计口径三缺陷

---
id: p036-statistical-caliber-CHECKLIST
type: design
version: 1.3
status: done
date: 2026-12-02
depends: [p036-statistical-caliber-IMPLEMENTATION, p036-statistical-caliber-DESIGN]
upstream: null
---

> **Feature**: P-036（DF 显式含截距 τ_μ + MacKinnon 2010 响应面；VR Lo-MacKinlay m 修正 + 异方差稳健 z2；Little 精确 EM + 全模式 df + 奇异一致；checker 删除伪 p + `little_mcar_status`）
> **创建日期**: 2026-12-02
> **状态**: **done**（v1.3：Step 7 立项 67 项 → Step 8 异构复核 C-1~C-6 全过（0×P1 / 0×P2 / 4×P3 就地修复 + T036-16 派生回填，见 §1.6）→ **Step 9 TDD 实施完成**：T036 红基线 12 failed / 2 passed → **14 passed**；既有定向 **57 passed**；J2 标定全 PASS；before/after 快照 diff 落盘；版本 **3.11.7** + CHANGELOG；全量回归 **2353 passed / 36 skipped / 0 failed**（968.88 s）→ Step 10 ADD 审计 **4.9/5 档位 A**（2×P3 接受披露/确认记录）+ E-TODO **12/12** 映射闭环 + 定向重放 **80 passed** → **67/67 验收通过**）
> **Spec 步骤**: Step 7-8, 10
> **档位**: **T1** ｜ **包版本**: 3.11.6 → **3.11.7** ｜ **新依赖**: 无
> **基线**: P-033 收口后全量 **2339 passed / 36 skipped / 0 failed**（1068.17 s，2026-12-01）｜ 全量目标 **2353**（基线 2339 + T036-1~13 共 13 + T036-16 派生 1）
> **基于实施**: [IMPLEMENTATION.md](./IMPLEMENTATION.md)（v1.1 verified）
> **基于设计**: [DESIGN.md](./DESIGN.md)（v1.1 verified；D1-D10 / INV-1~12 / T036-1~15）
> **基于调研**: [RESEARCH.md](./RESEARCH.md)（v1.1 verified；F-1~F-15 + E1 探针 + J1-J6）

**DoR 口径**：`S8` = 三对文档一致性通过；`S9` = 代码改动完成且定向测试绿；`S9+Snap` = 另需标定 / before-after 工件；`S10` = 全量回归与版本收口完成。
**证据出口**：测试名 / `out/` 工件 / grep 读数；**禁止无证据的 ✅**（SPEC_PROCESS Step 7）。本文件 Step 7 阶段全部为 ☐，Step 9-10 逐项回填（v1.3 终态：全部回填，无残留 ☐）。

**Step 7 派生声明**：`T036-16`（单模式含缺失）不在 IMPL §4 原测试清单内，为覆盖 DESIGN §7「单模式含缺失 → NaN」而新增；已登记 C-5，**Step 8 须回填 DESIGN §10.3 / IMPL §4**（或显式裁决不新增测试并说明覆盖替代）。**Step 8 已回填**（见 §1.6 R-3）。

---

## 1. 文档一致性验收（Step 8）

| # | 检查对 | DoR | DoD（可观察） | 结果 |
|---|---|---|---|---|
| C-1 | RESEARCH → DESIGN | S8 | D1-D10 每条有 F/E 编号（DESIGN §2.1）；F-1~F-15 无悬空；J1-J6 零改动（RESEARCH §4.5 冻结声明）；U-0 调研层关闭、U-1~U-6 设计层关闭、U-7 开放且带可机械识别触发条件（DESIGN §11.1）；DESIGN 新增外部系数仅 MacKinnon 表与 `arch` 参数化（均经 Step 2/4 复核） | ✅ D1←F-1/F-2/F-3、D2←F-2/F-3/F-4、D3←F-6/F-7、D4←F-6/F-8、D5←F-9、D6←F-10/F-11、D7←F-10/F-11/F-12、D8←F-13、D9←F-9/F-13（披露面）、D10←F-5/F-14/F-15（§2.1 表 15 行全有引用，无悬空）；J1-J6 零改动（RESEARCH §4.5 冻结 ↔ DESIGN §11.1 仅作判据引用，未重定义）；U-0 调研层关闭（RESEARCH §6.4）+ U-1~U-6 设计层关闭、U-7 开放带触发条件（§11.1 净进展声明在位）；外部系数仅 MacKinnon 表 / arch 参数化 |
| C-2 | DESIGN → IMPLEMENTATION | S8 | D1-D10 在 IMPL §1 / §3.1-§3.6 有落点；INV-1~12 在 IMPL §6 全有行；§4.1-§4.8 接口签名与 IMPL 骨架逐字一致；T036-1~15 在 IMPL §4 / §7 有测试或机械校验；DESIGN §7 的 15 行错误场景均有实现要点或测试出口（含单模式含缺失 → E-8 / T036-16） | ✅ D1/D2→§3.1/§3.2、D3/D4/D5→§3.3、D6→§3.4、D7→§3.5、D8/D9→§3.6（D9 = docstring 列表 + §7 CHANGELOG 草稿）、D10→§1 #8-10 + §7；八接口签名逐字一致（VR helper docstring 缺 §4.4 NaN-policy 行 → R-4 已同步）；INV-1~12→§6 矩阵 12/12；T036-1~15→§4（13 pytest + 14/15 机械）+ §7；§7 的 15 行 → E-1~E-11 全有出口（15→11 归并核对）；回填后 T036-16 双源一致 |
| C-3 | IMPLEMENTATION → CHECKLIST | S8 | IMPL §1 的 10 项改动逐一映射：1→F-1/F-4/N-1/E-1、2→F-2/N-2、3→F-5/F-6/I-4/N-4/N-5/E-3/E-4、4→F-6/F-7/N-6/I-1/E-5、5→F-8/I-5/N-7/E-10、6→F-9/F-10/I-6/N-8/N-9/E-6~E-9、7→F-11/I-7/I-8/N-10/E-11、8→F-1~F-11/E-8、9→F-3/F-6/F-12/P-2/P-5/P-6、10→F-13/K-5/K-6；无遗漏功能点 | ✅ 10 项映射核对（R-1 修复后全闭合）：#8 的 E-8 由 T036-16 回填承接；#4 补 N-6/F-6 接线面；无遗漏功能点 |
| C-4 | 术语一致 | S8 | `tau_mu` / `τ_μ`、`levels uncorrelated (VR=1)`、`m correction`、`z2`、`exact EM`、`conditional covariance`、`Σ̃`、`little_mcar_status`、`not_testable`、`singleton`、`valid-pair` 四文档同拼写；变体 `tau-mu` / `RW?`（H₀ 语境）/ `fill-in EM`（作为现值）/ `pseudo p`（作为现值）0 命中 | ✅（grep 读数，四文档合计）tau_mu ×15 / uncorrelated ×32 / little_mcar_status ×30 / not_testable ×24 / singleton ×51 / valid-pair ×12 / Σ̃ ×26 + sigma_tilde ×3 / 精确 EM ×84 / 条件协方差 ×19 同拼写；变体 tau-mu 仅 1 处 = C-4 自身变体清单（非术语使用）；`RW?` 12 处均为「删除 / 不含 / 现状快照」语境（DESIGN D5·INV-6·T036-7 行 / IMPL 基线表 + 断言 / CHECKLIST C-4·F-7·N-6 / RESEARCH F-9·标签修正）；fill-in（12）/ 伪 p（29）均为现行码 / 拒绝方案描述 |
| C-5 | 派生需求登记 | S8 | 4 项派生需求单列并各有验收出口：① **valid-pair 均值**（DESIGN D1 写逐列 nanmean；IMPL 用 valid-pair，差异 5.3e-15）→ F-1；② **`chi2.sf`**（DESIGN 未指定，IMPL V-3 声明）→ F-10/E-9；③ **`np.atleast_2d` N=1 兼容**（DESIGN 未声明）→ E-10；④ **T036-16 单模式含缺失测试**（DESIGN §7 定行为、§10.3 无测试）→ E-8；Step 8 判定是否回填 DESIGN/IMPL | ✅ 4 项派生确认各有出口：①→F-1（Step 6 探针 5.3e-15）；②→F-10/E-9（IMPL V-3 声明）；③→E-10（IMPL §3.4 要点 4）；④→E-8，**Step 8 已回填** DESIGN §10.3 T036-16 行 + IMPL §4 `test_t036_16`（旧码同构造实测 p=1.0 / df=0 / is_mcar=True 伪 MCAR 红 → 新语义 NaN/False 绿） |
| C-6 | 断言延续 + 互链 | S8 | J1-J6 在 DESIGN/IMPL 引用处未升级为 T1 实证；E4 预注册 / E3 读码等级保留；四文档 `depends` 与 `](./` 链接可达；ADR 项 N/A（DESIGN §2.2 声明仓内未建立 ADR 目录） | ✅ J1-J6 引用均为判据映射未升级（DESIGN §11.1 / §5）；E1/E3/E4 证据等级在 §11.1 证据等级行保留；depends 链四文档各 1 处闭合；互链 CHECKLIST ×4 / IMPL ×2 / DESIGN ×1 同目录可达（RESEARCH 0 处同目录链接，改用 `../../` 代码 / 工件链接，合规）；ADR N/A |

### 1.6 Step 8 复审记录（2026-12-02，异构 pass）

> **异构声明**：本 pass 由与四文档撰写会话不同的模型基座执行（RESEARCH / DESIGN / IMPLEMENTATION v1.0-v1.1：DeepSeek 会话；CHECKLIST v1.0：DeepSeek-V4.1-Flash 会话；本复核：GLM-5.3-Flash 会话）→ RULE-5 异构复审。

**复审方式**：① 三对文档逐行比对（RESEARCH↔DESIGN §2.1/§11.1、DESIGN↔IMPL §3/§4/§6/§7/§10.3、IMPL↔CHECKLIST §1-§12）；② 机械校验——版本锚点 grep（6 处现值 `3.11.6` 全命中，四文档目标一致 `3.11.7`）、`requires-python = ">=3.9"`（pyproject.toml L10）、T036 ID 反向索引（DESIGN §10.3 = 15 行 → 回填后 16 行；IMPL §4 = 13 → 14 个 `def test_t036_*`；CHECKLIST 引用全覆盖）、四文档互链与 depends 链、生产模块零改动验证（`git status` 三目标模块不在改动集 + 新符号 `_DF_TAU_MU_COEF` / `_panel_variance_ratio` / `little_mcar_status` / `not_testable` / `sigma_tilde` / `def test_t036` 在 modules/ 与 tests/ **0 命中**）、术语拼写与变体扫描（见 C-4）、PEP 604 / `match`（三模块未改动，基线 v3.11.6 全量回归已验）。

**结论：PASS_WITH_FIXES**——0×P1 / 0×P2 / 4×P3，均就地修复；C-1~C-6 全部通过（6/67）。

| # | 级别 | 发现 | 处置 |
|---|---|---|---|
| R-1 | P3 | C-3 映射串缺口：IMPL §1 #4（classify 接线 + H₀ 文案）未列 N-6（INV-6 文案，T036-7）与 F-6 的 classify-z2 接线面 | 已修：C-3 DoD 映射串补全为 `4→F-6/F-7/N-6/I-1/E-5` |
| R-2 | P3 | DESIGN §10.3 T036-11 断言写「p 有限 / NaN 且不崩」，宽于 Step 6 V-1 修复后的最终断言（p=NaN / df=0，共线构造）——Step 9 双源执行存在歧义 | 已修：DESIGN 行收紧为「p=NaN、df=0（旧码 df=3 / p=1.0）」，与 IMPL T036-11 一致 |
| R-3 | P3 | T036-16 派生回填（Step 7 预告、C-5 DoD 项）：DESIGN §10.3 无行、IMPL §4 无测试体，E-8 无 pytest 出口 | 已回填：DESIGN §10.3 增 T036-16 行（含旧码 p=1.0 伪 MCAR 实测红）+ 脚注计数 13→14；IMPL §4 增 `test_t036_16_single_pattern_missing_not_pseudo_mcar`（断言 p=NaN / df=0 / patterns=1 / is_mcar=False）+ 前导计数更新；DESIGN §9.5 / IMPL §9.2 各补 Step 8 注记 |
| R-4 | P3 | IMPL §3.3 VR helper 骨架 docstring 缺 DESIGN §4.4 的 NaN-policy 行（Step 4 V-3 合并形态未同步到 IMPL）——Step 10 Phase 2 忠实度审计会扫出 | 已修：IMPL §3.3 docstring 补 `NaN policy: nanmean/nansum throughout; ...` 行，删除冗余 Degenerate 行，与 §4.4 合并形态一致 |

**机械读数**：6 版本锚点现值 `3.11.6`（`__init__.py:58` / `config_v2.py:371` / `reporting.py:40` / `pyproject.toml:7` / `test_fix3_version_unification.py:34` / `verify_fix3_manual.py:21`）；`requires-python = ">=3.9"`（pyproject.toml L10）；生产模块零改动（三目标模块不在 `git status` 改动集 + 6 个新符号 modules//tests/ 全 0 命中）；术语计数见 C-4；T036-16 旧码红路径实测（Step 7 探针：20×4 第 4 列全 NaN → `p=1.0 / df=0 / patterns=1 / is_mcar=True`）。

## 2. 功能验收

| # | 项（决策） | DoR | DoD（可观察） | 证据出口 | 结果 |
|---|---|---|---|---|---|
| F-1 | D1 DF 显式含截距 τ_μ | S9 | `_compute_panel_df_tau(arr, demean=True)` 与逐列 `lstsq([1, y_{t−1}], Δy)` 的含截距 t 统计量 `allclose(rtol=1e-10, atol=1e-10)`；残差 df = n_eff−2；valid-pair 均值在位 | T036-1 | ✅ T036-1 passed（200×10 AR(1)=0.8，逐列 OLS t 统计量 allclose；Step 6 预验证 max diff 5.3e-15）；代码含 valid-pair 均值 + `max(n_eff−2,1)` |
| F-2 | D2 MacKinnon 2010 响应面 | S9 | `_df_critical_value(231, 0.05)` ∈ [−2.8791, −2.8691]（−2.8741±0.005）；`intercept=False` == −1.95；`_DF_TAU_MU_COEF` 三档四系数与 `statsmodels.tsa.adfvalues.tau_c_2010[0]` 逐值相等 | T036-2 + statsmodels 对读 | ✅ T036-2 passed（crit(231)=−2.8741；intercept=False=−1.95）；系数与 `tau_c_2010[0]` 三行逐值一致（Step 4 已核） |
| F-3 | D1/D2 DF size（J2） | S9+Snap | T036-3：T=231,N=100,reps=100 拒绝率 ≤0.10；标定脚本 T∈{120,231,500}, reps=500, ρ=1 点估计 ≤0.07 且报二项 95% CI；旧码 ~31% 对照读数入表 | T036-3 + `out/p036_size_calibration.{json,md}` | ✅ T036-3 passed（0.06s）；标定 **4.95% / 5.08% / 5.14%**（T=120/231/500，N=200，500 reps，CI 见 `p036_size_calibration.md`）≤7% PASS；旧码 31.4%（Step 1 探针） |
| F-4 | D1 零均值守卫 | S9 | `demean=False` 与既有零均值参考 `allclose(1e-10)`；`tests/unit/test_fix_p0_df_tau.py` 7 passed | T036-4 + K-1 | ✅ T036-4 passed；`test_fix_p0_df_tau.py` **7 passed**（含 `test_vectorized_matches_reference` / `test_clip_denominator`） |
| F-5 | D3 VR m 无偏修正 | S9 | T036-5：T=231,N=500,reps=100，`abs(mean VR−1)<0.01`；helper 用 `var1` 1/(T−1)、`var_q` 1/m、`q·μ` 中心化（读码 I-4） | T036-5 | ✅ T036-5 passed（1.68s）；标定 mean VR **1.0001–1.0076**（9 组 T×DGP） |
| F-6 | D4 z2 稳健推断 + `classify` 接线 | S9+Snap | T036-6：两段方差 T=231,N=500,reps=300，z2 size ≤0.08；标定 reps=500 点估计 ≤0.07 且 z1 对照（预期 12%-15%）入表；`classify` 的 `p_vr` 由 z2 计算（读码） | T036-6 + 标定脚本 + I-1 读码 | ✅ T036-6 passed（5.92s，300 reps）；标定 z2 **4.99%–5.57%** vs z1 **12.77%–13.93%**（iid/两段/正弦 × 三 T，500 reps）≤7% PASS；`classify` 用 `z2` 计算 `p_vr` |
| F-7 | D5 H₀ 文案 | S9 | `StatisticalClassifier.__doc__` 含 `uncorrelated`、不含 `RW?`；模块 docstring 含「VR 检验水平序列自相关；单位根由 DF τ_μ 检验」；`tests/unit/test_step7_statistical_classifier.py` docstring `RW` → `uncorrelated`（仅文案，4 passed） | T036-7 + K-1 | ✅ T036-7 passed（`__doc__` 含 `uncorrelated` / 无 `RW?`）；模块 docstring 两行在位；`test_step7` docstring 已改，**4 passed** |
| F-8 | D6 Little 精确 EM | S9 | T036-10：T=1000,N=10,10% MCAR，`mean(diag(Σ̂))>0.98`；完整数据下 `_em_estimate` 与 nanmean / MLE 协方差差 <1e-12（Step 9 脚本或读码）；E-step 含 `sum_yy[mis,mis] += n_g·C` | T036-10 | ✅ T036-10 passed（0.04s；旧码 0.9546 红）；标定 `mean(diag Σ̂)=0.9924/0.9919`；代码含条件协方差 `n_g·C`；完整数据路径为 fill=group、一次收敛（读码 + MLE 恒等） |
| F-9 | D7 df=Σp_j−p 全模式（含 singleton） | S9 | seed42 MCAR：`manual_df=462 == res['df']=462`、`patterns=60`、`df>100`；模式表含 **36 个 singleton**（Step 7 实测 patterns=60 / singletons=36 / min_n=1），singleton 未被丢弃（丢弃则 df < manual_df） | T036-9 | ✅ T036-9 passed（旧码 194 → 新码 **462**）；patterns=60；Step 7 实测 singletons=36 |
| F-10 | D7 奇异 Σ_g 从 d²/df 同删 | S9 | 修复后构造（col2=col1 位相同线 + 前 2 行缺第 4 列）→ `p=NaN`、`df=0`；旧码该构造 `df=3 / p=1.0`（红记录）；Step 6 探针 n_singular=2 | T036-11 | ✅ T036-11 passed（p=NaN / df=0）；旧码红基线 `assert np.isnan(1.0)` 失败（df=3）；Step 6 n_singular=2 |
| F-11 | D8 checker 删除伪 p | S9 | N=1 / 30% 缺失：`little_mcar_pvalue` 为 NaN、`little_mcar_status='not_testable'`、`missingness_mechanism != 'MCAR'`；旧码 0.4 → MCAR（红记录）；`diagnose` 返回 7 键 | T036-12 | ✅ T036-12 passed（p=NaN / status not_testable / mechanism MAR）；旧码红基线 `np.isnan(0.4)` 失败；`diagnose` 键集 7（I-7） |
| F-12 | 标定与 before/after 快照 | S9+Snap | `out/p036_size_calibration.json/.md`（DF/VR/Little + CI + J2 判定）；`out/p036_classifier_before.json` / `_after.json` / `_diff.md`（7 面板 × 9 字段；before 在 3.11.6 跑、after 在 3.11.7 跑；差异逐项归因）；脚本只读、不被包导入 | `scripts/p036_size_calibration.py`、`scripts/p036_classifier_snapshot.py` + `out/p036_*` | ✅ 标定 112.91 s（J2 全 PASS）；快照 before=v3.11.6 / after=v3.11.7；diff 7 面板（随机游走 DF 拒绝率 23.3%→6.7%；常数面板 VR 伪拒绝 60→0）；脚本不被包导入 |
| F-13 | D9 文档与披露 | S9 | 三模块 docstring 含各自口径关键词（`tau_mu`/`MacKinnon`、`levels uncorrelated`、`exact EM`/`conditional covariance`、`df = sum_j p_j - p`、`not_testable`/MNAR 启发式注）；CHANGELOG v3.11.7 含概览 / 变更 / 行为影响三段，行为影响覆盖 DF / VR / Little / checker 四类 + `missing_type`/`recommendations` 可能翻转披露 | grep + CHANGELOG v3.11.7 | ✅ 三模块 docstring 关键词在位；CHANGELOG v3.11.7 含概览/变更/行为影响/验证四段，四类行为变更 + `missing_type`/`recommendations` 翻转披露齐备 |

## 3. 接口验收

| # | 接口 | DoR | DoD（可观察） | 证据出口 | 结果 |
|---|---|---|---|---|---|
| I-1 | `StatisticalClassifier.classify` | S9 | 签名 `(self, factor_data: pd.DataFrame) -> str` 不变；词表 `static` / `dynamic` / `mixed` 不变；早退 `T < vr_q*2 or N < 10 → 'static'`；majority vote 规则不变 | `inspect.signature` + T036-13 | ✅ 签名 `(self, factor_data: DataFrame) -> str`；T036-13 step7 static/dynamic passed；早退 E-5 实测 `5×50 → 'static'`；投票规则读码未改 |
| I-2 | `_compute_panel_df_tau` | S9 | 签名 `(arr: np.ndarray, demean: bool = True) -> np.ndarray` 不变；返回 `(N,)`；`demean=True` = τ_μ / `False` = 零均值 τ | `inspect.signature` + T036-1/T036-4 | ✅ 签名 `(arr, demean=True) -> ndarray`；T036-1 τ_μ / T036-4 零均值双绿 |
| I-3 | `_df_critical_value` | S9 | 签名 `(T: int, alpha: float = 0.05, intercept: bool = True) -> float`（`intercept` 为加法参数）；α 分档 ≤0.01 / ≤0.05 / ≤0.10 / else 5%；`intercept=False` 返回 −2.58 / −1.95 / −1.62 | 读码 + T036-2 | ✅ 签名 `(T, alpha=0.05, intercept=True) -> float`；T036-2 passed；α=0.03/0.20/0.05 三值均 −2.8741347（5% 档，E-2 脚本） |
| I-4 | `_panel_variance_ratio` | S9 | 签名 `(arr: np.ndarray, q: int) -> Tuple[np.ndarray, np.ndarray, np.ndarray]`；三数组各 `(N,)`；退化列 → `vr=1, z1=z2=0`；`q<2` / `T<q` / `m≤0` → 全 1/0 且不抛异常 | 读码 + T036-5 | ✅ 签名 `(arr, q) -> Tuple[ndarray, ndarray, ndarray]`；T036-5/6 passed；q=1 与 3×10 短面板 → 全 1/0（E-3 脚本） |
| I-5 | `_em_estimate` | S9 | 签名 `(self, data, max_iter=100, tol=1e-6) -> (mu, sigma)` 不变；`mu (N,)` / `sigma (N,N)`；N=1 经 `np.atleast_2d` 可用 | `inspect.signature` + F-8 读码 | ✅ 签名 `(self, data, max_iter=100, tol=1e-06)`；T036-10 passed；`np.atleast_2d` 在位；max_iter=1 返回有限 mu/sigma（E-10） |
| I-6 | `_little_mcar_test` | S9 | 返回 5 键 `statistic` / `p_value` / `df` / `patterns` / `is_mcar` 逐名不变；`is_mcar` 为 `bool`；`df` 为 `int` | 读码 + T036-9/T036-11 | ✅ 键集 `['df','is_mcar','p_value','patterns','statistic']`（5）；T036-9/11 passed |
| I-7 | `MissingnessMechanismChecker.diagnose` | S9 | 签名不变；返回原 6 键 + `little_mcar_status`（共 7 键）；状态词仅 `'tested'` / `'not_testable'`；不可检验时 `little_mcar_pvalue=NaN` | 读码 + T036-12 | ✅ 签名不变；键集 7（含 `little_mcar_status`）；T036-12 断言 NaN + `not_testable` + mechanism MAR |
| I-8 | `_little_mcar_test_simplified` | S9 | 返回 `Optional[float]`；不可检验返回 `None`（非 NaN、非伪 p）；`np.isfinite` 判据（inf 亦不可检验） | 读码 + T036-12 | ✅ 签名 `-> Optional[float]`；T036-12 走 None → not_testable；monkeypatch diagnoser 抛错实测返回 `None`（E-11） |

## 4. 不变式验收

| # | 不变式（DESIGN §8） | DoR | 验证方法 | 结果 |
|---|---|---|---|---|
| N-1 | INV-1 DF 对象 = 含截距 τ_μ | S9 | T036-1 + 读码（`classify` 默认 `demean=True`） | ✅ T036-1 passed；`classify` L~80 调 `_compute_panel_df_tau(arr)` 默认 τ_μ |
| N-2 | INV-2 临界值 = MacKinnon τ_c / 零均值分支 | S9 | T036-2 | ✅ T036-2 passed（−2.8741 / −1.95） |
| N-3 | INV-3 DF size ≤10%（单测）/ ≤7%（标定） | S9+Snap | T036-3 + F-3 标定 | ✅ T036-3 passed；标定 4.95% / 5.08% / 5.14% ≤7% |
| N-4 | INV-4 VR 点估计 `mean VR≈1` | S9 | T036-5 | ✅ T036-5 passed；标定 mean VR 1.0001–1.0076 |
| N-5 | INV-5 VR 推断用 z2；异方差 size ≤8% | S9+Snap | T036-6 + F-6 标定 + 读码 | ✅ T036-6 passed；标定 z2 4.99%–5.57%；`classify` 用 z2 |
| N-6 | INV-6 VR 文案无 `RW?` | S9 | T036-7 | ✅ T036-7 passed |
| N-7 | INV-7 精确 EM（完整数据 = 样本均值 + MLE 协方差） | S9 | T036-10 + F-8 完整数据检查 | ✅ T036-10 passed（diag 0.9924/0.9919）；完整数据 fill=group、MLE 恒等（读码） |
| N-8 | INV-8 df=Σp_j−p 覆盖全部 p_j>0 | S9 | T036-9（含 36 singleton） | ✅ T036-9 passed（df=462 = manual_df；patterns=60；singletons=36） |
| N-9 | INV-9 奇异 Σ_g 同删 d²/df | S9 | T036-11 | ✅ T036-11 passed（p=NaN / df=0） |
| N-10 | INV-10 checker 不输出启发式 p | S9 | T036-12 | ✅ T036-12 passed（NaN + not_testable） |
| N-11 | INV-11 契约（词表 / 5 键 / +1 键） | S9 | I-1 / I-6 / I-7 + T036-7/T036-9/T036-12 | ✅ 词表三值不变；5 键 / 7 键键集实测；三测试 passed |
| N-12 | INV-12 零新依赖 / Py3.9 / 版本六锚点 | S10 | K-4 / K-5 / K-6 | ✅ AST 6 文件 OK（match=False / pep604=False）；pyproject 仅 version 行；6 锚点 3.11.7 + 版本测试 9 passed |

## 5. 错误处理验收

| # | 场景（DESIGN §7） | DoR | 触发方式 | 预期行为 | 证据出口 | 结果 |
|---|---|---|---|---|---|---|
| E-1 | DF `T_eff<3` + 常数 / 零方差列 | S9 | 3 行短列 / 常数面板 | `den=max(...,1e-12)`、`sigma2` 分母 max(1)；τ 有限或 0；不抛异常 | 构造脚本（T036 外）+ 读码 | ✅ 3×5 与 200×5 常数面板 τ 全 finite（E-1 脚本） |
| E-2 | DF α 非 0.01/0.05/0.10 | S9 | `_df_critical_value(231, 0.03)` / `0.20` | 分档到 5%，与现行行为一致 | 读码 + 单次调用 | ✅ α=0.03 / 0.20 / 0.05 均返回 −2.8741347（E-2 脚本） |
| E-3 | VR `q<2` / `T<q` / `m≤0` | S9 | `_panel_variance_ratio(arr, 1)` / 短面板 | `vr=1, z1=z2=0`，不抛异常 | T036 外构造 + 读码 | ✅ q=1 与 T=3<q=5 均返回全 1/0（E-3 脚本） |
| E-4 | VR 常数 / 全 NaN 列 | S9 | 常数面板 + 含全 NaN 列面板 | `var1≤1e-12` → `vr=1, z=0`；不因 VR 伪拒绝 | T036 外构造 | ✅ 常数面板与全 NaN 列 → vr=1 / z=0（E-4 脚本）；快照常数面板 z1 伪拒绝 60 → 0 |
| E-5 | VR 早退 `T<2q` 或 `N<10` | S9 | 小面板 `classify` | 返回 `'static'`（现行早退不变） | T036-13 + 读码 | ✅ `classify(5×50)` → `'static'`（E-5 脚本）；T036-13 passed |
| E-6 | Little `N<2` | S9 | 单列 / 空列 DataFrame | `p=NaN, df=0, patterns=0, is_mcar=False` | T036-12（N=1） | ✅ `100×1` 直接调用 → NaN/0/0/False（E-6 脚本）；T036-12 经 checker 同路径 |
| E-7 | Little 无缺失 | S9 | 完整 20×4 | `p=1.0, df=0, patterns=1, is_mcar=True` | 既有 `test_no_missing_returns_trivial` | ✅ `20×4` → 1.0/0/1/True（E-7 脚本）；既有测试 passed |
| E-8 | Little 单模式含缺失（全部行缺同一列组） | S9 | 20×4，第 4 列全 NaN（patterns=1，p_j=3） | `n_missing>0` 不走 p=1；`df=3−4<1` → `p=NaN, df=0, statistic=NaN, is_mcar=False`；旧码实测 `p=1.0 / df=0 / is_mcar=True`（红） | **T036-16**（Step 7 派生） | ✅ T036-16 passed（NaN/0/1/False）；旧码红基线 `np.isnan(1.0)` 失败 |
| E-9 | Little 奇异 Σ_g / df<1 / 无观测列 | S9 | T036-11 共线构造；全 NaN 行 | 奇异模式从 d² 与 df 同时删除；df<1 → `p=NaN, df=0, statistic=NaN, is_mcar=False` | T036-11 | ✅ T036-11 passed（p=NaN / df=0 / statistic=NaN / is_mcar=False） |
| E-10 | Little EM 未收敛（`max_iter=1`） | S9 | 10% MCAR + `max_iter=1` | 返回当前 `mu/sigma`，全部有限，不抛异常；N=1 直接调用不崩 | 构造脚本 + 读码 | ✅ `max_iter=1` 返回 mu/sigma 全 finite（E-10 脚本） |
| E-11 | checker 真实 p 为 NaN / 异常 / N=1 | S9 | N=1、30% 缺失；monkeypatch diagnoser 抛错（RULE-3 环境分支） | `little_mcar_pvalue=NaN` + `little_mcar_status='not_testable'`；mechanism 默认 MAR（prior 0.3）；不再返回 0.4 | T036-12 + monkeypatch 用例 | ✅ T036-12 passed（N=1）；monkeypatch `MissingTypeDiagnoser.diagnose` 抛错 → `_little_mcar_test_simplified` 返回 `None`（E-11 脚本） |

## 6. 性能验收

| # | 指标 | DoR | 目标 | 实测 | 结果 |
|---|---|---|---|---|---|
| P-1 | `classify`（T=231,N=100） | S9 | <10 ms（10 次中位数） | **3.112 ms** | ✅ 预算内 |
| P-2 | T036-5 单测（100 reps × 231×500） | S9 | <30 s | **1.68 s** | ✅ 预算内 |
| P-3 | `_little_mcar_test`（T=60,N=80，10% MCAR） | S9 | <2 s（U-7 判据 ①；Step 3 探针 1.01 s） | **0.996 s** | ✅ 预算内 |
| P-4 | `_little_mcar_test`（T=200,N=10） | S9 | <0.5 s（U-7 判据 ②） | **0.035 s** | ✅ 预算内 |
| P-5 | T036-6 单测（300×500×300 reps） | S9 | <60 s；超时降 reps，精确 J2 由标定脚本承载 | **5.92 s** | ✅ 预算内 |
| P-6 | T036-8 单测（60 reps × 精确 EM） | S9 | <90 s；超时降 reps，精确 J2 由标定脚本承载 | **1.67 s** | ✅ 预算内 |

## 7. 兼容性验收

| # | 项 | DoR | DoD（可观察） | 证据出口 | 结果 |
|---|---|---|---|---|---|
| K-1 | 既有 DF / 分类测试 | S9 | `tests/unit/test_fix_p0_df_tau.py` **7 passed**（`demean=False` 参考 + 随机游走 ≤15 / AR(1) >90 不受影响）；`tests/unit/test_step7_statistical_classifier.py` **4 passed**（仅 docstring 文案改，断言不改） | pytest + git diff | ✅ 7 + 4 = **11 passed**；step7 仅改 docstring 一行 |
| K-2 | 既有 Little 测试 | S9 | `tests/unit/test_fix_p0_little_mcar.py` **10 passed**；弱断言（MCAR p>0.01 / df>0 / 有限 / 无缺失 trivial / MAR p<MCAR p）不被精确 EM 破坏 | pytest | ✅ **10 passed** |
| K-3 | 内生性 S1 测试 | S9 | `tests/test_endogeneity_check/test_endogeneity.py` E3-T01~T03 **3 passed**：E3_T01 MCAR、E3_T02 MAR、E3_T03 prior ∈[0,1]（Step 3 探针 E3_T01 p=1.0） | pytest | ✅ 该文件 **36 passed**（含 E3-T01~T03）；定向合计 57 passed |
| K-4 | Python 3.9 语法 | S9 | 三模块 + 新测试 AST 通过；无 PEP 604 联合类型 / `match`；`typing.Tuple` / `Optional` 用法 3.9 合法（`requires-python = ">=3.9"`） | AST 命令 + grep | ✅ AST 6 文件 OK（三模块 + 测试 + 两脚本）；match=False / pep604=False |
| K-5 | 零新增依赖 | S9 | `pyproject.toml` 仅 version 行变化；三模块 import 仅 numpy / pandas / scipy / typing / 既有内部模块 | `git diff pyproject.toml` + grep imports | ✅ diff 仅 `version` 行（3.11.2 → 3.11.7，前批未提交累积）；imports 仅 numpy/pandas/scipy/typing/base |
| K-6 | 版本 6 锚点 | S10 | `3.11.7` 落 6 处（`__init__.py:58` / `config_v2.py:371` / `reporting.py:40` / `pyproject.toml:7` / `test_fix3_version_unification.py:34` / `verify_fix3_manual.py:21`）；版本测试 **9 passed** | grep + pytest | ✅ 6 锚点全 3.11.7、旧 3.11.6 0 残留；版本测试 **9 passed**（14.77 s） |
| K-7 | 全量回归 | S10 | 0 新增失败；目标 **2353 passed / 36 skipped / 0 failed**（基线 2339 + 14 新增） | `pytest tests -q` → `out/p036_full_regression.log` | ✅ **2353 passed / 36 skipped / 0 failed**（968.88 s；基线 2339 + 14） |

## 8. ADD 审计（Step 10）

### 8.1 Phase 0：Spec 质量门

| # | 维度 | DoR | 得分（0-1） | 说明 |
|---|---|---|---|---|
| A-1 | 可测试约束 / 模块映射 / 接口契约 / 修正项 / 跨模块契约 | S10 | **4.9 / 5（档位 A）**：可测试约束 1.0 —— 16 行测试矩阵（T036-1~13+16 + 机械 14/15），红基线 12 failed 与 §11 预测**完全一致**，关键断言用独立参考（lstsq / statsmodels `tau_c_2010` / 手工 df=462 / 二项 CI），0 恒真式；模块映射 1.0 —— C-3 十项映射闭合（R-1 修复后），无遗漏功能点；接口契约 1.0 —— 八接口签名逐字一致（C-2），契约最小变化（`_little_mcar_test` 5 键不变 / `diagnose` 仅 +1 键 / `classify` 词表不变）且 T036-12 契约测试；修正项 0.95 —— Step 6（1×P2 / 4×P3）+ Step 8（4×P3）全部就地修复并在最终代码状态确认在位；扣分：valid-pair 均值 vs DESIGN 逐列 nanmean 的派生偏差（C-5 ① 已登记 + 探针 5.3e-15，属文档级而非缺陷）；跨模块契约 0.95 —— checker↔little 5 键 + `little_mcar_status` 加法键经 T036-12 契约测试，`threat_assessor` 仅读 `missingness_mechanism` / `mnar_risk_prior`（Step 4 已核）；扣分：加法键下游新增消费者需感知（IMPL §9.1 P3-4 已披露） |

### 8.2 ADD 审计发现

| # | 严重性 | 发现 | 证据 | 修复建议 |
|---|---|---|---|---|
| A-2 | 0×P1 / 0×P2 / 2×P3（接受披露，无需修复） | Phase 2 忠实度机械抽查全过——骨架逐字在位：classify L61 `vr, _z1, z2 = self._panel_variance_ratio(arr, self.vr_q)`（z2 接线）、L179 `np.maximum(n_eff - 2, 1)`、L223 响应面四系数展开、diagnoser L366 `sigma_tilde = sigma * T / max(T - 1, 1)`、L423 `np.atleast_2d`、checker L51 `little_status` 三元 / L71 `elif little_pvalue is not None and little_pvalue > 0.05:` / L92 `Optional[float]` / L106 `np.isfinite`——与 IMPL §3.1-§3.6 一致；Step 6 / Step 8 全部修复在最终代码状态确认 | ① grep 读数（本会话 Step 10 取证，11 处新符号命中）+ ② 既有披露 | P3-①：DF 临界值 nobs≈T 近似（MacKinnon nobs 为回归样本 T−1）——IMPL §3.2 docstring 已披露差异 <1e-3 @T≥120，接受；P3-②：`little_mcar_status` 加法键下游感知——IMPL §9.1 P3-4 已登记 + T036-12 契约测试，接受 |

### 8.3 ADD Iron Law 检查

| # | 检查项 | DoR | 结果 |
|---|---|---|---|
| A-3 | 断言恒真式 / 单文件检查盲区 / 设计独有约束无测试 / 修正阻断项无测试 | S10 | ✅ 四类全过：① 恒真式——T036 测试文件 grep `assert True` / `pytest.skip` / `xfail` / `.mark.skip` **0 命中**，关键断言均用独立参考（lstsq / statsmodels / 手工 df）；② 单文件盲区——无，测试文件直接 import 三目标模块（L12 classifier / L13 diagnoser / L16 checker），T036-1~7→classifier、T036-8~11+16→diagnoser、T036-12~13→checker 全覆盖；③ 设计独有约束无测试——无，INV-1~12 矩阵 12/12（§6），**T036-16 覆盖 DESIGN §7 单模式行**（p=NaN / df=0 / patterns=1 / is_mcar=False，passed，DoD 点名项）；④ 修正阻断项无测试——无，Step 6 P2（DF 口径）由 T036-1/2/3 承载、Step 8 R-2（T036-11 断言收紧）由 T036-11 passed 承载、R-1/R-3/R-4 文档级由 C-3/C-5 复核承载 |

### 8.4 取证矩阵（RULE-6）

| # | 审计项 | 取证手段 | 可重放产物 | 等级 |
|---|---|---|---|---|
| A-4 | 测试 / 快照 / 机械校验 | pytest 重放（定向 T036 + 既有三文件 + 全量）；标定 / 快照 compare；机械校验（6 锚点 grep / AST / `git status` 改动面 / 版本测试）；学术锚点在 RESEARCH 层完成（Step 1-2 已验） | `out/p036_size_calibration.*` / `out/p036_classifier_{before,after}.json` / `out/p036_classifier_diff.md` / `out/p036_full_regression.log` | ✅ **等级 A（四类证据全执行，本会话 Step 10 重放）**——E1 测试：定向重放 T036 14 + df_tau 7 + step7 4 + little_mcar 10 + endogeneity 36 + version 9 = **80 passed**（15.72 s）；全量 **2353 / 36 / 0**（`out/p036_full_regression.log`）；E2 工件：9 个 out/ 工件在位（Step 9 落盘，LastWriteTime 2026-12-02）；E3 读码绑 git：改动面 `git status --porcelain` + diff stat 29 files（多批累积；本批 = 三目标模块 M + `tests/test_p036_statistical_caliber.py` + 两脚本 ??），骨架忠实度抽查（A-2）逐字在位；E4 扫描：旧口径残留 modules/ **0 命中**（`RW?` / `1.0 - missing_rate` / `fill-in`；唯一 `max(0.01` 命中在不相关模块 winsor 的 moments 钳制）、版本锚点 6 处全 `3.11.7`、新符号 11 处命中在位 |

## 9. 文档完整性

| 文档 | 存在 | 与实现一致 | 说明 |
|---|---|---|---|
| RESEARCH.md | ☑ v1.1 verified | ✅（Step 8 C-1/C-4/C-6） | F-1~F-15 + E1 探针 + J1-J6 |
| DESIGN.md | ☑ v1.2 verified（§9.5 含 Step 8 注记；§10.3 含 T036-16；§11.1 含 Step 10 后 U-6/U-7 复核注记） | ✅（Step 8 C-1/C-2；R-2 收紧后） | D1-D10 + INV-1~12 + T036-1~16 |
| IMPLEMENTATION.md | ☑ v1.1 verified（§4 含 T036-16 + §9.2 Step 8 注记 + §9.3 Step 9 记录） | ✅（Step 8 C-2/C-3；R-4 同步后） | 10 项改动 + 骨架 + T036-1~13+16 全文 + 版本 / CHANGELOG 草稿 |
| CHECKLIST.md（本文件） | ☑ v1.2 pending | ✅（Step 8 回填 §1；Step 9 回填 §2-§7） | 67 项；Step 10 回填 ADD / E-TODO |
| CHANGELOG.md | ☑ v3.11.7 | ✅（Step 9 写入） | 概览 / 变更 / 行为影响 / 验证 |
| PROGRESS.md | ☑ 已同步 Step 1-10（终态 done） | ✅（Step 10 E5 同步） | P-036 → done；P2 优先级视图收口 |

## 10. 验收结论

### 10.1 验收统计

| 类别 | 总数 | 通过 | 失败 | 待办 |
|---|---|---|---|---|
| 文档一致性 | 6 | 6 | 0 | 0 |
| 功能 | 13 | 13 | 0 | 0 |
| 接口 | 8 | 8 | 0 | 0 |
| 不变式 | 12 | 12 | 0 | 0 |
| 错误处理 | 11 | 11 | 0 | 0 |
| 性能 | 6 | 6 | 0 | 0 |
| 兼容性 | 7 | 7 | 0 | 0 |
| ADD 审计 | 4 | 4 | 0 | 0 |
| **总计** | **67** | **67** | **0** | **0** |

> **统计口径（RULE-2）**：上表来自本文件逐项标记（C-1~C-6 / F-1~F-13 / I-1~I-8 / N-1~N-12 / E-1~E-11 / P-1~P-6 / K-1~K-7 / A-1~A-4），Step 9 阶段由逐行结果回填（A-1~A-4 已于 Step 10 回填），非事后汇总推算。逐行 `总数 = 通过 + 失败 + 待办` 成立；总计行按列求和。

### 10.2 验收决定

- [x] **验收通过**：所有 P1 项通过，无阻塞性问题（67/67；0×P1 / 0×P2；ADD 4.9/5 档位 A，2×P3 接受披露/确认记录；E-TODO 12/12 映射闭环）
- [ ] **有条件通过**：—
- [ ] **验收失败**：—

> **验收通过（Step 10，2026-12-02，异构 GLM）**：67/67；ADD 4.9/5 档位 A（2×P3 接受披露/确认记录）；E-TODO 12/12（#3 done + 9 处置确认/披露 + 2 裁决点保留带触发条件）；0×P1 / 0×P2；定向重放 **80 passed**（15.72 s）+ 全量回归 **2353 passed / 36 skipped / 0 failed**；版本 **3.11.7**。

### 10.3 签字

| 角色 | 签字 | 日期 |
|---|---|---|
| 实施者 | AI 实施会话（DeepSeek；Step 5-9 代码 / 测试 / 快照 / 回归） | 2026-12-02 |
| 审查者 | AI 异构审查会话（GLM；Step 8 复核 + Step 10 ADD / E-TODO） | 2026-12-02 |

## 11. 后续行动

| 行动 | 责任人 | 期限 | 状态 |
|---|---|---|---|
| Step 8 三对文档一致性复核（C-1~C-6） | 审查者 | Step 8 | ☑ done（C-1~C-6 全过；0×P1/0×P2/4×P3 就地修复，见 §1.6） |
| Step 8 回填 T036-16 至 DESIGN §10.3 / IMPL §4（或裁决替代覆盖） | 审查者 | Step 8 | ☑ done（已回填：DESIGN §10.3 行 + IMPL `test_t036_16` + 计数 13→14；见 §1.6 R-3） |
| Step 9 首步：新建 `tests/test_p036_statistical_caliber.py` + T036-16，记录红用例（预期 12 红：T036-1/2/3/5/6/7/8/9/10/11/12/16；2 绿守护：T036-4/13） | 实施者 | Step 9 | ☑ done（**12 failed / 2 passed**，红集合与预测完全一致；`out/p036_step9_red.log`） |
| Step 9：按 IMPL §3 改三模块；T036 红→绿 + 既有三文件全绿 | 实施者 | Step 9 | ☑ done（T036 **14 passed**；既有 7+4+10+36 = **57 passed**；`out/p036_step9_green.log` / `_targeted.log`） |
| Step 9：before 快照（v3.11.6）→ 改码 → after 快照 + diff + 标定脚本 | 实施者 | Step 9 | ☑ done（before=v3.11.6 / after=v3.11.7；`out/p036_classifier_{before,after}.json` + `_diff.md`；`out/p036_size_calibration.{json,md}`，112.91 s） |
| Step 9：性能 P-1~P-6 实测（超预算按 §12 #2 降 reps） | 实施者 | Step 9 | ☑ done（3.112 ms / 1.68 s / 0.996 s / 0.035 s / 5.92 s / 1.67 s，全部预算内） |
| Step 9-10：版本 3.11.7（6 锚点）+ CHANGELOG | 实施者 | Step 9-10 | ☑ done（6 锚点全 3.11.7、0 残留；版本测试 9 passed；CHANGELOG v3.11.7 已写入） |
| Step 10：ADD 审计（A-1~A-4）+ E-TODO 门禁（§12）+ PROGRESS 同步 | 审查者 / 实施者 | Step 10 | ☑ done（ADD **4.9/5 档位 A**，2×P3 接受披露/确认记录；E-TODO **12/12**：#3 done + 9 处置确认/披露 + 2 裁决点保留带触发条件；定向重放 80 passed；§10.2 验收通过 → **v1.3 done，67/67**） |
| Step 10 后：遗留触发项 U-6 / U-7 复核 | 审查者 / 实施者 | 2026-12-02 | ☑ done（U-6 **关闭**：真实快照 `out/p036_u6_real_snapshot.{json,md}` + 生产路由 0 命中；U-7 **触发成立**：N=120 194.9 s / N=160 >25 min，**方案已落档暂不处置**，见 `FOLLOWUP_U6_U7.md`；**异构复审 PASS_WITH_FIXES**：0×P1/0×P2/6×P3（R-1~R-5 就地修复：草案 logger→warnings / 爆炸点表述 / CHECKLIST §9 与 PROGRESS DESIGN v1.1→v1.2 / Python 3.13.5；R-6 探针死分支记录不修复），见 `FOLLOWUP_U6_U7.md` §6） |

## 12. E-TODO 出口门禁（SPEC_COMPLIANCE §7）

| 步 | 动作 | DoR | 通过判据 | 结果 |
|---|---|---|---|---|
| E1 | 扫描 RESEARCH U-0~U-6、DESIGN §11.1 U-1~U-7、IMPL §9.1 P3-1~P3-5 / §9.2 V-1~V-5 / §10 风险 | S10 | 候选清单编号去重 | ☑ 去重后 **12 项**（§12.1；U-1~U-5 与 IMPL P3/V 项重叠归并后无遗漏） |
| E2 | 每项映射到 P 行 / 已闭环证据 / 不修复裁决 | S10 | 映射率 100% | ☑ **12/12 = 100%**：#3 done（T036-16 passed）；#1/#9 裁决点保留带触发条件（未触发：E1 探针 1.01 s / classifier 不在生产路由）；#2 处置路径预登记（未触发：P-5 5.92 s < 60 s / P-6 1.67 s < 90 s）；#4/5/8/12 披露确认（探针 5.3e-15 / `chi2.sf` / docstring / <1e-3 @T≥120）；#6 兜底未触发（T036-13 + 全量绿）；#7 代码审查确认（N<2 早退 + `np.atleast_2d`）；#10 快照 + CHANGELOG 在位；#11 契约测试 T036-12 passed |
| E3 | CHECKLIST 逐行状态非「待」；汇总由逐行统计 | S10 | 与 §10.1 一致 | ☑ A-1~A-4 回填后逐行无「待」；§10.1 **67/67**（通过 67 = 失败 0 + 待办 0），列和成立 |
| E4 | `done` 带证据链接；`blocked` 带触发条件 | S10 | 抽查 10% | ☑ 抽查 9 项（≈10%）：F-3 / F-6 / F-9 / F-10 / I-1 / E-9 / K-7 证据（测试名 + out/ 工件 + grep 读数）全部在位；E-TODO #3（T036-16 passed）/ #10（diff 工件）在位；`blocked` 项 0（裁决点均带触发条件而非 blocked） |
| E5 | 结果同步 CHECKLIST §12 与 PROGRESS.md | S10 | 两处一致 | ☑ PROGRESS P-036 终态 done 与本文件 §10.2 一致（Step 10-e 执行） |

### 12.1 E-TODO 候选（Step 7 预登记，12 项；Step 10 映射）

| # | 候选（来源） | 处置（Step 10 已映射） | 证据 / 触发条件（预登记） |
|---|---|---|---|
| 1 | U-7 精确 EM 大 N 性能（DESIGN §11.1） | **触发成立 + 方案已落档，暂不处置**（用户裁决 2026-12-02）：判据两档 PASS，N>80 超线性恶化（N=120 194.9 s / N=160 >25 min）；A/B/C 初步方案见 `FOLLOWUP_U6_U7.md` §4 | 实证回放见 `FOLLOWUP_U6_U7.md` §2 + `out/p036_u7_probe.{json,md}` + `_stage_probe.py`；下游触发面：demo (60,500)、cache 真实矩阵 (242,5589) / (12,5659)；S1 默认关 |
| 2 | T036-6 / T036-8 超时降 reps（IMPL §9.1 P3-3 / §9.2 Step 7 输入） | 处置路径预登记 | 触发：P-5 >60 s 或 P-6 >90 s；降 reps 后精确 J2 由 `p036_size_calibration.py` 承载 |
| 3 | T036-16 单模式含缺失测试（Step 7 派生 C-5） | **done**（Step 8 已回填 DESIGN §10.3 行 + IMPL §4 `test_t036_16`） | 断言 p=NaN / df=0 / patterns=1 / is_mcar=False；旧码实测 p=1.0 伪 MCAR 红；见 §1.6 R-3 |
| 4 | valid-pair 均值 vs 全列 nanmean（IMPL §3.1 要点 2） | 披露 | T036-1 预验证 5.3e-15；有缺失时 valid-pair 更严谨 |
| 5 | `chi2.sf` vs `1−chi2.cdf`（IMPL §3.5 要点 7 / V-3） | 披露 | 数值等价；大 d² 左尾更精确（避免 1−cdf 截断为 0） |
| 6 | μ+Σ 双收敛 vs 探针 μ-only（IMPL §3.4 要点 6 / V-4） | 由 T036-13 + 全量兜底 | 若 T036-13 或既有 Little 测试翻转 → 回退 μ-only 并重开 V-4 |
| 7 | N=1 `np.atleast_2d` 兼容（IMPL §3.4 要点 4） | 代码审查 | `_little_mcar_test` 在 N<2 早退；直接调用 `_em_estimate` 不崩 |
| 8 | 小 df χ² 近似（DESIGN D7 披露） | docstring 披露 | 不在代码中加任意阈值 |
| 9 | U-6 真实因子快照（RESEARCH U-6 / DESIGN §11.1） | **关闭**（Step 10 后复核）：真实快照已补；生产路由 0 命中 | `out/p036_u6_real_snapshot.{json,md}`（LT 242×5589 mixed→mixed / UTR 12×5659 dynamic→mixed）；`pipelines_v2.py` L1239-1240 不再调用 |
| 10 | DF / VR 标签分布变化（IMPL §10 风险） | 快照 + CHANGELOG | `out/p036_classifier_diff.md` 逐项归因；`StatisticalClassifier` 不在生产路由（F-15） |
| 11 | `little_mcar_status` 加法键（IMPL §9.1 P3-4） | 契约测试 | T036-12；`threat_assessor` 仅读 `missingness_mechanism`/`mnar_risk_prior`（Step 4 已核） |
| 12 | 面板 T vs 逐列 `n_eff`（IMPL §9.1 P3-1） | docstring 披露 | 差异 <1e-3 @T≥120；残差 df 用逐列 `n_eff` |

---

**Review 签字**: AI 异构审查会话（GLM） 日期: 2026-12-02
