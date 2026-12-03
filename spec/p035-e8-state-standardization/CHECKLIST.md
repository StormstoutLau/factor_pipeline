# 审查验收 Checklist：P-035 E8 状态条件性能三缺陷

---
id: p035-e8-state-standardization-CHECKLIST
type: design
version: 1.2
status: done
date: 2026-12-01
depends: [p035-e8-state-standardization-IMPLEMENTATION, p035-e8-state-standardization-DESIGN]
upstream: null
---

> **Feature**: P-035（状态变量逐变量 as-of z-score；FH 1991 归属；`regime_labels` / 日期轴校验）
> **创建日期**: 2026-12-01
> **状态**: **done**（v1.2：Step 7 立 58 项 → Step 8 异构复核 C-1~C-6 全过（4×P3 就地修复）→ Step 9 实施完成（定向 23 passed；legacy 0 diff；全量 **2327 passed / 36 skipped / 0 failed**，1425.06 s）→ Step 10 ADD 审计 **4.9/5 档位 A**（2×P3 就地修复/披露）+ E-TODO **12/12** 映射闭环 → **58/58 验收通过**）
> **Spec 步骤**: Step 7-8, 10
> **档位**: **T1** ｜ **包版本**: 3.11.4 → **3.11.5** ｜ **新依赖**: 无
> **基线**: P-032 收口后全量 **2316 passed / 36 skipped / 0 failed**（2026-12-01）
> **基于实施**: [IMPLEMENTATION.md](./IMPLEMENTATION.md)（v1.1 verified）
> **基于设计**: [DESIGN.md](./DESIGN.md)（v1.1 verified）
> **基于调研**: [RESEARCH.md](./RESEARCH.md)（v1.1 verified）

**DoR 口径**：`S8` = 三对文档一致性通过；`S9` = 代码改动完成且定向测试绿；`S9+Snap` = 另需 before/after 快照；`S10` = 全量回归与版本收口完成。
**证据出口**：测试名 / `out/` 工件 / grep 读数；**禁止无证据的 ✅**（SPEC_PROCESS Step 7）。

---

## 1. 文档一致性验收（Step 8）

| # | 检查对 | DoR | DoD（可观察） | 结果 |
|---|---|---|---|---|
| C-1 | RESEARCH → DESIGN | S8 | D1-D9 每条有 F/E 编号；U-1 关闭；U-2~U-5 带触发条件；无悬空发现（F-1~F-8、E-1~E-9） | ✅ D1←F-2/F-5+E-3/E-4/E-6、D2←E-3/E-6、D3←E-5、D4←F-3/F-4+F-6/F-7、D5←F-4、D6←F-1+E-2、D7←F-8、D8←F-5、D9←RESEARCH §6.3 风险行（Step 4 复核补）；U-1 关闭 + U-2~U-5 四元块齐全（RESEARCH §6.4）；F-1~F-8 / E-1~E-9 无悬空 |
| C-2 | DESIGN → IMPLEMENTATION | S8 | D1-D8 在 IMPL §3 有落点、D9 在 §4.2；INV-1~10 在 IMPL §6 全有行；T035-1~11 在 IMPL §4.3 全有测试方法 | ✅ D1/D2→§3.2+§3.4、D3→§3.2 校验+§3.4（无 row/cross_sectional）、D4→§3.3+§3.5、D5→§3.7、D6→§3.1、D7/D8→§3.8、D9→§4.2；INV-1~10→§6 矩阵 10/10；T035-1~11→§4.3 11/11（D-1 修复后与 DESIGN §10.3 同步） |
| C-3 | IMPLEMENTATION → CHECKLIST | S8 | IMPL §1 的 11 项改动、§3.1-§3.8、§4、§5 每个功能 / 接口 / 错误在 §2-§7 有验收项 | ✅ 11 项映射：1→F-8/N-7、2→I-1/F-1、3→F-5/F-6+E-3~E-9、4→F-2/F-3/F-4、5→I-2/N-4、6→I-3/N-3、7→F-7/N-6、8→F-9/F-10+I-4、9→F-11+K-2、10→F-12+P-3、11→K-4/K-5；§3.1-§3.8 / §4 / §5 无未覆盖实施 |
| C-4 | 术语一致 | S8 | `standardize` / `standardize_mode` / `zscore_window` / `state_vif_max` / `as-of` / legacy 四文档同义 | ✅（grep 读数）三键名四文档同拼写（38/46/20 处，四文件全命中）；`as-of` 连字符统一，变体 `as of`/`as_of`/`standardised`/`z_score_window` 0 命中（D-4 修复后 IMPL T035-2 键名收紧） |
| C-5 | 派生需求登记 | S8 | 实施中产生且 DESIGN 未显式声明的决策已单列并验收 | ✅（D-2 修复后）4 项真实派生：① `_first_mismatch` helper（DESIGN D4 只定行为不含实现）；② `test_13` fixture 回退构造（IMPL §4.2）；③ `_compute_vif_max` 的 `np.isfinite` 行过滤守卫（IMPL §3.8 / Step 6 P3-1）；④ §12.1 E-TODO 12 项候选清单。注：VIF `inf`（DESIGN D8）与六版本锚点（DESIGN §10.1-7）为 DESIGN 显式声明，非派生 |
| C-6 | 断言延续 | S8 | RESEARCH 的 E-5（秩亏）/ E4 预注册（W=12）/ E-6（全样本 z 前视）证据等级在 DESIGN / IMPL 引用处保留，无升级为 T1 | ✅ E-5（E3 代数 + E1 数值）在 DESIGN D3 / §5.2 引用为事实读数、未改等级；E4 预注册 W=12 在 DESIGN §11.1 U-2 保留 E4；E-6 在 DESIGN §5.3 引用未升级；IMPL 不重述证据等级 |

### 1.6 Step 8 复审记录（2026-12-01，异构 pass）

> **异构声明**：本 pass 由与四文档撰写会话不同的模型基座执行（RESEARCH / DESIGN / IMPLEMENTATION / CHECKLIST 撰写：DeepSeek 会话；本复核：GLM 会话）→ RULE-5 异构复审。

**复审方式**：① 三对文档逐行比对（RESEARCH↔DESIGN §2.1/§5/§11、DESIGN↔IMPL §3/§4.3/§6、IMPL↔CHECKLIST §2-§7）；② 机械校验——版本 grep（6 锚点现值 3.11.4，目标 3.11.5 四文档一致）、`requires-python = ">=3.9"`（pyproject.toml L10）、测试 ID 反向索引（DESIGN §10.3 与 IMPL §4.3 各 11 行逐行对照；CHECKLIST 引用 T035-1~11 全覆盖）、四文档互链可达（同目录 4 文件 + depends 头）、联合类型扫描（`\w \| None` 0 命中）、术语拼写计数（`standardize_mode` 38 / `zscore_window` 46 / `state_vif_max` 20，四文档同拼写；变体 `as of` / `as_of` / `standardised` / `z_score_window` 0 命中）、代码零改动验证（`backtest/state_conditioned_performance.py` L5/L35/L238 仍为改前文本、无 `standardize` / `_validate_inputs` / `_compute_vif_max` 符号 → Step 1-8 零运行时改动；工作树 `M` 状态为 P-031/P-032 历史累积，非本批）。

**结论：PASS_WITH_FIXES**——0×P1 / 0×P2 / 4×P3，均就地修复；C-1~C-6 全部通过（6/58）。

| # | 级别 | 发现 | 处置 |
|---|---|---|---|
| D-1 | P3 | DESIGN §10.3 T035-5 未同步 IMPL Step 6 扩充（P3-7）：缺 `len(state_data) < zscore_window`（fit 期）用例，两文档测试矩阵漂移 | 已修：DESIGN T035-5 补 `__init__` / `fit` 两处触发与 `仅 standardize=True` 限定 |
| D-2 | P3 | CHECKLIST C-5 派生清单误列 DESIGN 显式项：VIF `inf`（DESIGN D8 明确定义）与六版本锚点（DESIGN §10.1-7）非派生 | 已修：C-5 收紧为 4 项真实派生（`_first_mismatch` helper / `test_13` 回退构造 / `isfinite` 行过滤 / E-TODO 12 项），并注明两项为 DESIGN 显式 |
| D-3 | P3 | CHECKLIST K-3 写「Python 3.11 语法」，与 pyproject `requires-python = ">=3.9"` 及 P-032 K-3「Python 3.9 语法」先例不符 | 已修：K-3 改为 Python 3.9 口径（AST + PEP 604 / `match` 扫描） |
| D-4 | P3 | IMPL §4.3 T035-2 用简称 `mode='rolling'` / `window=12`，违反精确键名纪律（P-032 D-3 同款） | 已修：收紧为 `standardize_mode='rolling'` / `zscore_window=12` |

**机械读数**：6 版本锚点现值 `3.11.4`（`__init__.py:58` / `config_v2.py:371` / `reporting.py:40` / `pyproject.toml:7` / `test_fix3_version_unification.py:34` / `verify_fix3_manual.py:21`）；`requires-python = ">=3.9"`（pyproject.toml L10）；`backtest/state_conditioned_performance.py` 本步零改动（L5/L35/L238 改前文本 + 新符号 0 命中）；`3.11.5` 仅出现于四文档目标段。

---

## 2. 功能验收

| # | 项（决策） | DoR | DoD（可观察） | 证据出口 | 结果 |
|---|---|---|---|---|---|
| F-1 | D1 默认标准化 + legacy 开关 | S9 | 默认 `standardize=True`；`standardize=False` 时 `_state_data_for_regression is _state_data` | T035-2 / T035-4 | ✅ T035-2/T035-4 passed；新码 legacy 与旧模块 before 0 diff |
| F-2 | D2 rolling as-of z | S9 | `window=12, min_periods=12`；`z_t` 只用 `≤ t` 数据；`shift(1)` 后回归量只用 `≤ t−1` | T035-2 / T035-3 | ✅ T035-2/T035-3 passed；诊断 `rolling` / W=12 |
| F-3 | D2 expanding 选项 | S9 | `standardize_mode='expanding'` 可运行；`min_periods=W`；诊断键 `standardize_mode='expanding'` | T035-5 | ✅ T035-5 passed；诊断键实测 expanding |
| F-4 | D3 禁止同日行内 z | S9 | `__init__` 不接受 `cross_sectional` / `row`；无行内零和变换；不引入 `Σ_j z_j ≡ 0` | T035-5 + 代码检查 | ✅ T035-5 非法 mode `ValueError`；代码无 row / cross_sectional 分支 |
| F-5 | D4 `state_data` 校验 | S9 | 非 DataFrame / 非 DatetimeIndex / 重复索引 / 乱序 / 重复列 / 非数值列 → `ValueError` | T035-8 | ✅ T035-8 passed（类型 / 重复 / 乱序 / 重复列 / 非数值） |
| F-6 | D4 日期轴 / 标签校验 | S9 | `fwd_returns.index` / `factor_returns[f].columns` 与 `state_data.index` 同序等长；`regime_labels` 1-D / 长度 / 无 NaN / Series 索引一致 | T035-7 / T035-8 | ✅ T035-7/T035-8 passed；错误信息含首个不匹配日期 |
| F-7 | D5 性能矩阵二次守卫 | S9 | fit 后篡改 `_fwd_returns` / `factor_returns` 长度 → `compute_performance_matrix` 抛 `ValueError` | T035-11 | ✅ T035-11 passed（篡改 fwd 长度后 `ValueError`） |
| F-8 | D6 docstring 归属 | S9 | 模块 / 类 / 方法无 `Ferson & Schadt`；方法含 `Ferson & Harvey 1991`；明确无基准收益 / 交互项 | T035-1 | ✅ T035-1 passed；module/class/method 三处已核 |
| F-9 | D7 诊断 10→14 键 | S9 | 既有 10 键不变；新增 `standardized` / `standardize_mode` / `zscore_window` / `state_vif_max` | T035-9 + 既有 `test_10` | ✅ T035-9 + test_10 passed；14 键逐一存在 |
| F-10 | D8 VIF 披露 | S9 | 正常面板 `state_vif_max >= 1` 或 `None`；重复列 `inf`；VIF 不参与回归 | T035-9 | ✅ T035-9 passed；正常 VIF≥1、重复列 `inf` |
| F-11 | D9 已知依赖双路径 | S9 | `test_12`（raw ramp）与 `test_13`（平稳 + 默认 z）均 `abs(beta)>0.01` 且 `p<0.10` | T035-10 | ✅ T035-10 = test_12 + test_13 passed |
| F-12 | before/after 系数 diff | S9+Snap | `out/p035_coef_{before,after}.json` + `out/p035_coef_diff.md`；样本 delta −11（before 299 → after 288；绝对损失 12 = 11 warm-up + 1 shift）可解释；144/144 系数变化、25 个显著性跨越、VIF 10.23→1.08 逐项归因 | `scripts/p035_coef_snapshot.py` | ✅ diff 已生成；legacy 0 diff；读数见 §11 / `out/p035_coef_diff.md` / CHANGELOG（A-2 P3-1 修正原「§1.6」误引） |

---

## 3. 接口验收

| # | 项 | DoR | DoD（签名 / 契约） | 证据出口 | 结果 |
|---|---|---|---|---|---|
| I-1 | `__init__` | S9 | 8 参数：`alpha, correction, min_obs_per_cell, n_lags, enable, standardize=True, standardize_mode='rolling', zscore_window=12`；非法 mode / W<2 → `ValueError` | `inspect.signature` + T035-5 | ✅ 源码 8 参数；T035-5 两处 `ValueError` |
| I-2 | `fit` | S9 | 签名 `(factor_returns, state_data, regime_labels, fwd_returns)` 不变；返回 `self` | `inspect.signature` + 既有 `test_01` | ✅ test_01 passed；签名未变 |
| I-3 | `_prepare_regression_data` | S9 | 签名不变；输出 `(y_aligned, X_aligned)` 形状 / 索引 / 列名与旧口径一致（`standardize=False`） | T035-4 | ✅ T035-4 passed；legacy 0 diff |
| I-4 | `get_diagnostics` | S9 | 既有 10 键 + 新增 4 键；`fitted=False` 分支仍两键 | T035-9 + 既有 `test_10` | ✅ T035-9 + test_10 passed |
| I-5 | 私有方法 | S9 | `_validate_inputs(...)->np.ndarray`；`_standardize_state_data(df)->df`；`_compute_vif_max(X)->Optional[float]`；`_first_mismatch(a,b)` | `inspect.signature` | ✅ 四方法落码；T035-3/4/6/9 直接调用 |
| I-6 | 公开导入契约 | S9 | `from factor_pipeline.backtest.state_conditioned_performance import StateConditionedAnalyzer` 不变；无 `__all__` 变化 | 导入冒烟 | ✅ 23 测试导入通过；无 `__all__` 变更 |

---

## 4. 不变式验收

| # | 不变式 | DoR | 判据 | 证据出口 | 结果 |
|---|---|---|---|---|---|
| N-1 | INV-1 无前视 | S9 | 改 `t >= t0` 的未来状态后，`t < t0` 的 X 逐值不变 | T035-3 | ✅ T035-3 passed |
| N-2 | INV-2 逐变量 | S9 | 标准化按列；不存在行内 `Σ_j z_j = 0`；`standardize_mode` 只允许 rolling / expanding | T035-2 / 代码检查 | ✅ T035-2 passed；代码仅 rolling / expanding |
| N-3 | INV-3 旧口径保真 | S9 | `standardize=False` 的 X 与手工 `shift(1)+dropna` 逐值相等 | T035-4 | ✅ T035-4 passed + legacy 0 diff |
| N-4 | INV-4 `enable=False` no-op | S9 | 不校验、不存储、不标准化；`compute_performance_matrix` 返回空 | 既有 `test_11` | ✅ test_11 passed |
| N-5 | INV-5 对齐 | S9 | 成功 fit 后 `len(labels)==len(state_data)==len(fwd_returns)`；因子 columns 同序等长 | T035-7 / T035-8 | ✅ T035-7/T035-8 passed |
| N-6 | INV-6 无静默错位 | S9 | 任何 `iloc[:, mask]` 前完成长度 / 日期轴校验 | T035-11 | ✅ T035-11 passed |
| N-7 | INV-7 归属 | S9 | 模块 / 类 / 方法 docstring 不含 `Ferson & Schadt`；方法声明无基准 / 交互项 | T035-1 | ✅ T035-1 passed |
| N-8 | INV-8 诊断兼容 | S9 | 既有 10 键名 / 类型不变；新增 4 键只增不改 | T035-9 | ✅ T035-9 passed |
| N-9 | INV-9 数值安全 | S9 | 零方差窗口 → NaN 而非 inf；VIF 可 inf 但不入回归 | T035-6 / T035-9 | ✅ T035-6/T035-9 passed |
| N-10 | INV-10 依赖不变 | S10 | `pyproject.toml` 仅版本行变化；无新 import | `git diff` | ✅ `git diff pyproject.toml` 仅 version 行（HEAD 3.11.2 → 3.11.5）；模块 import 面仍为 typing / logging / numpy / pandas / statsmodels / scipy / `.multiple_testing`，0 新增 |

---

## 5. 错误处理验收

| # | 场景 | DoR | 触发 | 预期 | 证据出口 | 结果 |
|---|---|---|---|---|---|---|
| E-1 | 非法 `standardize_mode` | S9 | `__init__(standardize_mode='row')` | `ValueError`，列出合法值 | T035-5 | ✅ T035-5 passed |
| E-2 | `zscore_window < 2` | S9 | `__init__(zscore_window=1)` | `ValueError` | T035-5 | ✅ T035-5 passed |
| E-3 | `state_data` 类型错误 | S9 | 传 ndarray / 非 DatetimeIndex | `ValueError` | T035-8 | ✅ T035-8 passed（非 DataFrame / 非 DatetimeIndex） |
| E-4 | 索引重复 / 非单调 | S9 | 追加重复行 / 反转索引 | `ValueError` | T035-8 | ✅ T035-8 passed |
| E-5 | 重复列 / 非数值列 | S9 | 重复列名 / 字符串列 | `ValueError` | T035-8 | ✅ T035-8 passed |
| E-6 | `len(state_data) < W` | S9 | T=5, W=12 | `ValueError`（仅 `standardize=True`） | T035-5 | ✅ T035-5 passed（short_state 5×12） |
| E-7 | `fwd_returns` 索引不符 | S9 | 反转 / 截短 `fwd_returns` | `ValueError`，含首个不匹配日期 | T035-8 | ✅ T035-8 passed；消息含首个不匹配日期 |
| E-8 | `factor_returns` 日期轴不符 | S9 | 反转某因子 columns | `ValueError` | T035-8 | ✅ T035-8 passed |
| E-9 | `regime_labels` 非法 | S9 | 短 1 行 / 2-D / 含 NaN / Series 索引反转 | `ValueError`；正确 Series 通过 | T035-7 | ✅ T035-7 passed（正例 Series 亦通过） |
| E-10 | 零方差窗口 | S9 | 常数列状态变量 | z 全 NaN、无 inf；回归 `{'error': 'insufficient observations'}` | T035-6 | ✅ T035-6 passed |
| E-11 | VIF 不可计算 / 共线 / 关闭态 | S9 | 全常数列 / 重复列 / `enable=False` 坏输入 | VIF `None` / `inf`；`enable=False` 不校验返回 self | T035-9 + T035-8 | ✅ T035-9（inf）+ T035-8（enable=False）passed |

---

## 6. 性能验收

| # | 项 | DoR | 预算 | 实测 | 结果 |
|---|---|---|---|---|---|
| P-1 | `_standardize_state_data`（T=300×12，rolling W=12） | S9 | ≤ 10 ms（`fit` 一次性，10 次中位数） | **1.084 ms**（10 次中位数，`out/p035_perf.py`） | ✅ 预算内 |
| P-2 | `get_diagnostics` VIF（12 列，T=300） | S9 | ≤ 50 ms（10 次中位数；不进 `fit` 热路径） | **1.181 ms**（10 次中位数，含 VIF 全量计算） | ✅ 预算内 |
| P-3 | `scripts/p035_coef_snapshot.py` 全链路 | S9+Snap | 合成面板 ≤ 60 s；真实面板（如可得）≤ 10 min | **6.54 s**（合成面板 6 因子；真实面板未获取） | ✅ 合成预算内 |

> 性能项为**披露性预算**，不阻塞正确性验收；超预算须记录分项读数并说明原因。

---

## 7. 兼容性验收

| # | 项 | DoR | 判据 | 证据出口 | 结果 |
|---|---|---|---|---|---|
| K-1 | demo 冒烟 | S9 | `notebooks/demo_v3_3_0.py` L697-L737 状态分析块不抛错；`returns` index=dates 与 state 同序 | 脚本冒烟 | ✅ demo 同形状冒烟（120 月 × 12 状态 × 3 因子）→ matrix (3,2), standardized=True |
| K-2 | 既有测试 | S9 | `test_state_conditioned_performance.py` 全绿；原 11 个测试断言不变，`test_12` 仅加 `standardize=False` | pytest | ✅ 23 passed（test_01~test_23） |
| K-3 | Python 3.9 语法 | S9 | AST 扫描通过；无 PEP 604 联合类型注解（`Optional[...]` 之外）/ `match` 等未支持语法（依据 `requires-python = ">=3.9"`，与 P-032 K-3 同口径） | AST 命令 | ✅ AST ok 3 files；无 PEP 604 / match |
| K-4 | 零新增依赖 | S9 | `pyproject.toml` 仅版本号变化；无新 import | `git diff` | ✅ pyproject 仅 version 行（HEAD 3.11.2 → 3.11.5，含 P-032 未提交 3.11.4 段） |
| K-5 | 版本 6 锚点 | S10 | `3.11.5` 落 6 处；`3.11.4` 仅历史段 | `test_fix3_version_unification` + grep | ✅ 6 锚点 grep 全 3.11.5；version 测试 9 passed |
| K-6 | 默认管线 | S10 | `enable=False` 默认；`pipelines_v2.py` / `backtest/` 其他模块零引用；默认 SHA 不变 | 全量回归 + grep | ✅ 源码默认 `enable=False`；grep `pipelines_v2.py` 与 `backtest/`（除本模块）**0 引用**（仅 demo / 快照脚本 / 测试引用）→ 不在默认管线链路，默认路径零变更；全量 **2327 passed / 36 skipped / 0 failed** |

---

## 8. ADD 审计（Step 10）

### 8.1 Phase 0：Spec 质量门

| # | 维度 | DoR | 得分（0-1） | 说明 |
|---|---|---|---|---|
| A-1 | 可测试约束 / 模块映射 / 接口契约 / 修正项 / 跨模块契约 | S10 | **4.9 / 5（档位 A）** | 可测试约束 1.0（D1-D9 → T035-1~11 全部可机械验证）；模块映射 1.0（生产模块 / 测试 / 快照脚本三落点，IMPL §1 的 11 项改动无遗漏）；接口契约 1.0（I-1~I-6 签名 / 参数数 / 诊断键数与实现逐一核对）；修正项 1.0（Step 2/4/6/8 累计 **15×P3 全闭环，0×P1/P2**）；跨模块契约 0.9（零依赖 / 零引用已核实；真实面板契约——P-3 上限 10 min 与 U-5「真实面板」措辞——因数据未交付未实测，以合成面板替代并已在 P-3 / CHANGELOG 披露） |

### 8.2 ADD 审计发现

| # | 严重性 | 发现 | 证据 | 修复建议 |
|---|---|---|---|---|
| A-2 #1 | P3 | CHECKLIST F-12 证据引用指向「§1.6」（Step 8 复核记录，无 diff 读数），实际读数在 §11 / CHANGELOG | F-12 结果列 vs §1.6 / §11 内容比对（2026-12-01） | 已就地修复：F-12 改指 §11 / `out/p035_coef_diff.md` / CHANGELOG |
| A-2 #2 | P3 | U-5 判据以**合成面板**闭环：RESEARCH U-5 标题含「真实面板」，真实 12 状态数据未交付（P-026 同源数据约束） | `out/p035_coef_diff.md`（合成 seed=35，非真实 A 股结论）+ P-3「真实面板未获取」 | 接受披露（CHANGELOG 已注明合成面板）；重验触发条件：真实 12 状态面板数据交付后按同口径重跑 before/after diff |

> **异构声明**：本 Step 10 审查由与四文档撰写 / Step 9 实施会话不同的模型基座执行（撰写 + 实施：DeepSeek 会话；Step 8 复核与本步：GLM 会话）→ RULE-5。

### 8.3 ADD Iron Law 检查

| # | 检查项 | DoR | 结果 |
|---|---|---|---|
| A-3 | 断言恒真式 / 单文件检查盲区 / 设计独有约束无测试 / 修正阻断项无测试 | S10 | ✅ 四类全过：① 无断言恒真式（23 测试断言均为形状 / 数值 / 异常类型 / 键名断言；legacy 保真为 JSON 逐值机械比较，非恒真）；② 无单文件检查盲区（本批单生产模块 + 快照脚本跨模块双轨验证 + 全量回归 2327）；③ 设计独有约束全有测试（D2「先标准化后 shift」→ T035-3；D3 禁行内 z → 代码检查 + T035-5；D8 VIF → T035-9；INV-1~10 → §6 矩阵 10/10）；④ 无修正阻断项缺测试（Step 8 4×P3 均文档勘误，对应行为已有 T035-5 覆盖） |

### 8.4 取证矩阵（RULE-6）

| # | 审计项 | 取证手段 | 可重放产物 | 等级 |
|---|---|---|---|---|
| A-4 | 测试 / 快照 / 机械校验 / 外部证据 | pytest 重放（定向 23 passed + 全量 2327 passed → `out/p035_full_regression.log`）；快照 compare（`out/p035_coef_before.json` / `_after.json` / `_diff.md` + `_oldmodule.json` 留档）；inspect.signature / AST / grep 六锚点 / `git diff pyproject.toml`；Crossref DOI（FH 1991 `10.1086/261755`，页码勘误后） | `out/p035_*` 7 工件 + 本文件逐行读数 | ✅ RULE-6 四手段齐备，均可重放 |

---

## 9. 文档完整性

| 文档 | 存在 | 与实现一致 | 说明 |
|---|---|---|---|
| RESEARCH.md | ☑ v1.1 verified | ✅（Step 8 C-1/C-4/C-6） | F-1~F-8 + E-1~E-9 + U-1~U-5 |
| DESIGN.md | ☑ v1.1 verified | ✅（Step 8 C-1/C-2；T035-5 已同步） | D1-D9 + INV-1~10 + T035-1~11 |
| IMPLEMENTATION.md | ☑ v1.1 verified | ✅（Step 8 C-2/C-3；T035-2 键名收紧） | 逐行锚点 + 代码骨架 + 快照方案 |
| CHECKLIST.md（本文件） | ☑ v1.2 done | ✅（Step 10 验收通过） | 58 项（**58/58 通过**；ADD 4.9/5 档位 A；E-TODO 12/12 闭环） |
| CHANGELOG.md | ☑ v3.11.5 | ✅（Step 9 写入） | 概览 / 变更 / 行为影响（合成 diff + legacy 0 diff） |
| PROGRESS.md | ☑ 已登记 | ✅（Step 9 已回填） | P-035 in-progress（Step 10 收口） |

---

## 10. 验收结论

### 10.1 验收统计

| 类别 | 总数 | 通过 | 失败 | 待办 |
|---|---|---|---|---|
| 文档一致性 | 6 | 6 | 0 | 0 |
| 功能 | 12 | 12 | 0 | 0 |
| 接口 | 6 | 6 | 0 | 0 |
| 不变式 | 10 | 10 | 0 | 0 |
| 错误处理 | 11 | 11 | 0 | 0 |
| 性能 | 3 | 3 | 0 | 0 |
| 兼容性 | 6 | 6 | 0 | 0 |
| ADD 审计 | 4 | 4 | 0 | 0 |
| **总计** | **58** | **58** | **0** | **0** |

> **统计口径（RULE-2）**：上表来自本文件逐项标记（C-1~C-6 / F-1~F-12 / I-1~I-6 / N-1~N-10 / E-1~E-11 / P-1~P-3 / K-1~K-6 / A-1~A-4），非事后汇总推算。逐行 `总数 = 通过 + 失败 + 待办` 成立；总计行按列求和。

### 10.2 验收决定

- [x] **验收通过**：所有 P1 项通过，无阻塞性问题（58/58；0×P1 / 0×P2；ADD 4.9/5 档位 A，2×P3 就地修复/披露；E-TODO 12/12 映射闭环）
- [ ] **有条件通过**：—
- [ ] **验收失败**：—

> **验收通过（Step 10，2026-12-01，异构 GLM）**：58/58；ADD 4.9/5 档位 A（2×P3 就地修复/披露）；E-TODO 12/12（9 done + 3 裁决点带触发条件）；0×P1 / 0×P2。

### 10.3 签字

| 角色 | 签字 | 日期 |
|---|---|---|
| 实施者 | AI 实施会话（DeepSeek；Step 5-9 代码 / 测试 / 快照 / 回归） | 2026-12-01 |
| 审查者 | AI 异构审查会话（GLM；Step 8 复核 + Step 10 ADD / E-TODO） | 2026-12-01 |

---

## 11. 后续行动

| 行动 | 责任人 | 期限 | 状态 |
|---|---|---|---|
| Step 8 三对文档一致性复核（C-1~C-6） | 审查者 | Step 8 | ☑ done（C-1~C-6 全过，4×P3 已修） |
| 改动前跑 before 快照（`out/p035_coef_before.json`） | 实施者 | Step 9 首步 | ☑ done（6 因子 × 双轨；旧模块 before 已留档 `_oldmodule.json`） |
| 按 IMPL §3 改代码 + T035-1~11 红→绿 | 实施者 | Step 9 | ☑ done（23 passed；legacy 0 diff） |
| after 快照 + diff + 逐项归因 | 实施者 | Step 9 | ☑ done（`out/p035_coef_diff.md`：delta −11 / 144-144 / 25 sig / VIF 10.23→1.08） |
| 全量回归 + 版本 3.11.5 + CHANGELOG | 实施者 | Step 9-10 | ☑ done（版本 3.11.5 六锚点；CHANGELOG v3.11.5；全量 **2327 passed / 36 skipped / 0 failed**，1425.06 s） |
| 性能实测 P-1~P-3 | 实施者 | Step 9 | ☑ done（1.084 ms / 1.181 ms / 6.54 s，均在披露预算内） |
| 更新 PROGRESS.md / PROJECT_STATUS.md | 实施者 | Step 10 | ☑ done（P-035 → done，两处一致） |
| Step 10 ADD 审计（A-1~A-4）+ E-TODO 门禁（§12） | 审查者 | Step 10 | ☑ done（ADD **4.9/5 档位 A**，2×P3 就地修复/披露；E-TODO **12/12**：9 done + 3 裁决点保留带触发条件；§10.2 验收通过 → **v1.2 done，58/58**） |
| E-TODO 出口门禁（§12） | 审查者 | Step 10 | ☑ done（12/12 映射闭环：9 done + 3 裁决点保留带触发条件；E1~E5 全过） |

---

## 12. E-TODO 出口门禁（SPEC_COMPLIANCE §7）

| 步 | 动作 | DoR | 通过判据 | 结果 |
|---|---|---|---|---|
| E1 | 扫描 RESEARCH U-1~U-5、DESIGN §11 未决项、IMPL §8 风险 | S10 | 候选清单编号去重 | ✅ RESEARCH §6.4（U-1 关闭 + U-2~U-5 四元块）+ DESIGN §11.1（U-2~U-5）+ IMPL §7（版本）/ §8（6 风险）→ 去重后 **12 项**（§12.1） |
| E2 | 每项映射到 P 行 / 已闭环证据 / 不修复裁决 | S10 | 映射率 100% | ✅ **12/12 = 100%**（9 done 带证据 + 3 裁决点保留带触发条件：U-2 / U-3 / U-4） |
| E3 | CHECKLIST 逐行状态非「待」；汇总由逐行统计 | S10 | 与 §10.1 一致 | ✅ §1-§8 逐行全 ✅（「待 Step 9/10」占位 0 残留）；§10.1 58/58 由逐行汇总（RULE-2） |
| E4 | `done` 带证据链接；`blocked` 带触发条件 | S10 | 抽查 10% | ✅ 抽查 6/58（F-12 / N-10 / P-3 / K-6 / E-4 / K-5）均带工件 / grep / 测试读数；U-2~U-4 裁决点触发条件均可机械识别（样本 < `min_obs_per_cell` / 下游需求 / VIF > 10） |
| E5 | 结果同步 CHECKLIST §12 与 PROGRESS.md | S10 | 两处一致 | ✅ §12.1 映射结果（12/12：9 done + 3 裁决点）已写入 PROGRESS.md P-035 行 |

### 12.1 E-TODO 候选（Step 10 已映射，12/12）

| # | 候选（来源） | 处置（Step 10 映射） | 证据 / 触发条件 |
|---|---|---|---|
| 1 | U-1 标准化对象（RESEARCH U-1） | **done**（本轮关闭） | 用户裁决 + 秩亏证明（RESEARCH §6.4 U-1 关闭块 + §3.4 E-5） |
| 2 | U-2 默认窗口 W=12（RESEARCH/DESIGN U-2） | **裁决点保留** | 触发：首次真实面板回测，或任一因子 warm-up 后样本 < `min_obs_per_cell`；合成面板 288 ≥ 30 未触发 |
| 3 | U-3 行内 z 展示指数（RESEARCH/DESIGN U-3） | **裁决点保留** | 触发：下游提出 composite state index 需求；未触发 |
| 4 | U-4 VIF 阈值 / PCA（RESEARCH/DESIGN U-4） | **裁决点保留** | 触发：`state_vif_max > 10` 或条件数 > `1e3`；after 实测 **1.08**，远离阈值 |
| 5 | U-5 真实面板 diff 解释（RESEARCH/DESIGN U-5） | **done**（合成面板闭环 + 披露，A-2 #2） | 触发已满足（Step 9 产出快照）：`out/p035_coef_diff.md` 三类归因齐备（尺度 144/144 中位 0.754 / 样本 delta −11 / 共线性 VIF 10.23→1.08）；「diff 仅作默认行为变更证据、不据以回调窗口」的裁决已执行（CHANGELOG）；重验触发：真实 12 状态面板数据交付 |
| 6 | 默认行为变更（IMPL §8） | **done** | `standardize=False` 回退可用（T035-4 + legacy 0 diff）+ CHANGELOG v3.11.5 行为影响段 + `out/p035_coef_diff.md` |
| 7 | warm-up 样本不足（IMPL §8） | **done**（未触发） | after 快照 n_obs=288 ≥ 30；`min_obs_per_cell` 兜底路径 T035-3/test_03、test_04 passed；与 #2 同判据 |
| 8 | `test_13` 正弦不显著（IMPL §8） | **done**（未触发） | test_13 passed（`abs(beta)>0.01` 且 `p<0.10`），未启用替代构造（IMPL §8 预案保留未用） |
| 9 | 严格校验破坏外部调用（IMPL §8） | **done**（未触发） | demo 同形状冒烟通过（K-1）+ 既有 test_01~test_12 断言不变全绿（K-2）；错误信息含首个不匹配日期（T035-7/T035-8） |
| 10 | VIF `inf` 序列化（IMPL §8） | **done**（裁决：沿用仓内允许 `inf` 先例） | 快照 json 写入实测成功（`out/p035_coef_after.json` 含 4 诊断键）；T035-9 覆盖 `inf` 路径；下游未提出严格有限值需求，无需另开 U |
| 11 | 行号漂移（IMPL §8） | **done**（未发生） | 实施按唯一代码片段定位；AST 3 文件通过 + 23 passed + legacy 0 diff，无误改 |
| 12 | 版本锚点遗漏（IMPL §7） | **done**（未发生） | 6 锚点 grep 全 `3.11.5` + 版本测试 9 passed（K-5） |

> **映射闭环（Step 10，2026-12-01）**：12 项 = **9 done + 3 裁决点保留**（U-2 / U-3 / U-4 均带可机械识别触发条件），映射率 100%；裁决点不转独立批次（无代码动作），由触发条件在后续批次自动重开。

---

**Review 签字**: _________ 日期: _________
