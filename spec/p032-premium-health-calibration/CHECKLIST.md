# 审查验收 Checklist：P-032 Premium health 口径校准

---
id: p032-premium-health-calibration-CHECKLIST
type: design
version: 1.2
status: done
date: 2026-12-01
depends: [p032-premium-health-calibration-IMPLEMENTATION, p032-premium-health-calibration-DESIGN]
upstream: null
---

> **Feature**: P-032（衰减检测 raw β_t + 符号门 + NW1994；FM t 改 HAC 均值 SE）
> **创建日期**: 2026-12-01
> **状态**: **done**（v1.2：Step 7 v1.0 → Step 8 v1.1（C-1~C-6 过，4×P3 修）→ Step 9 实施 + §2-§7 回填 → Step 10 ADD 审计 + E-TODO 门禁 → **53/53 通过**；全量 2316/36/0；包版本 3.11.4）
> **Spec 步骤**: Step 7-8, 10
> **档位**: **T1** ｜ **包版本**: 3.11.3 → **3.11.4** ｜ **新依赖**: 无
> **基线**: P-031 收口后全量 **2286 passed / 36 skipped / 0 failed**（2026-12-01）
> **基于实施**: [IMPLEMENTATION.md](./IMPLEMENTATION.md)（v1.1 verified）
> **基于设计**: [DESIGN.md](./DESIGN.md)（v1.1 verified）

**DoR 口径**：`S9` = 代码改动完成且定向测试绿；`S9+Snap` = 另需 before/after 快照；`S10` = 全量回归与版本收口完成；`S8` = 三对文档一致性通过。
**证据出口**：测试名 / `out/` 工件 / grep 读数；**禁止无证据的 ✅**（SPEC_PROCESS Step 7）。

---

## 1. 文档一致性验收（Step 8）

| # | 检查对 | DoR | DoD（可观察） | 结果 |
|---|---|---|---|---|
| C-1 | RESEARCH → DESIGN | S8 | D1-D6 每条有 F/E 编号；无悬空发现（F-1~F-8、E-1~E-9） | ✅ D1←F-1/F-4/F-6+E-2、D2←F-2+E-1、D3←F-3、D4←F-5（E-3/E-4 见 RESEARCH §5 D4）、D5←E-8、D6←F-7；引用的 F/E 全部存在于 RESEARCH v1.1；F-8（P-031 边界）为背景事实非设计驱动 |
| C-2 | DESIGN → IMPLEMENTATION | S8 | D1-D6 在 IMPL §3 有落点；INV-1~8 在 IMPL §6 全有行 | ✅ D1→§3.3/§3.6、D2→§3.1/§3.3、D3→§3.1/§3.2/§3.3、D4→§3.4/§3.5、D5→§3.1/§3.5、D6→§3.5/§3.6；INV-1~8 → §6 矩阵 8/8 |
| C-3 | IMPLEMENTATION → CHECKLIST | S8 | IMPL §3.1-§3.6、§4.1、§5.1 每个功能/接口/错误在 §2-§5 有验收项 | ✅ §1 范围 9 项→F/I/N/E/K 全覆盖（1→F-3/F-5+I-6、2→F-6、3→F-1/F-2/F-4+E-1/E-2、4→F-7+I-2、5→F-8~F-11+I-3、6→F-12+I-4、7→K-2、8→F-2+I-5+E-7+P-3、9→K-5/K-6）；INV-1~8→N-1~N-8 一一对应 |
| C-4 | 术语一致 | S8 | `decay_basis` / `decay_hac_lag` / `fm_t_stat` / `premium_sign_unstable` / `legacy_abs` 四文档同义 | ✅（修复后）五词逐处比对一致；F-4/N-6 简称已收紧为精确键名（D-3） |
| C-5 | 派生需求登记 | S8 | 实施中产生且 DESIGN 未显式声明的决策已单列并验收 | ✅ 4 项：① `stats_sign` 命名（IMPL §3.3 注）；② F8 键数 30→41（DESIGN §7/IMPL §4.2）；③ 快照 legacy 保真断言（IMPL §5.1/§5.2）；④ 未知 mode `ValueError`（IMPL §3.3 / CHECKLIST E-1） |
| C-6 | 断言延续 | S8 | RESEARCH 的 B 类/E4 断言（0.25/0.30、2.0/1.0）在 DESIGN/IMPL 引用处保留同样证据等级 | ✅ 0.25/0.30（E4）与 2.0/1.0（T1+E4）在 DESIGN D2/D5 均标 E4/预注册；CHECKLIST F-3/F-9 引用；Pénasse E-1（T1）保留 |

### 1.6 Step 8 复审记录（2026-12-01，异构 pass）

> **异构声明**：本 pass 由与四文档撰写会话不同的模型基座执行（会话内模型切换）→ RULE-5 异构复审。

**复审方式**：① DESIGN / IMPLEMENTATION 全文重读 + CHECKLIST 逐项对照；② 机械校验——`git status --short`（代码未动：`modules/factor_health` 无新 diff，改动均为 spec/docs）、版本 grep（6 锚点现值 3.11.3，目标 3.11.4 三文档一致）、测试 ID 反向索引（monkeypatch 9 锚点 L756~L978 全命中、F8 L1091-L1101 命中）、四文档互链可达（DESIGN→RESEARCH / IMPL→DESIGN / CHECKLIST→IMPL+DESIGN）、代码栅栏联合类型扫描。

**结论：PASS_WITH_FIXES**——自查 0×P1 / 0×P2 / 4×P3，均就地修复；C-1~C-6 全部通过。

| # | 级别 | 发现 | 处置 |
|---|---|---|---|
| D-1 | P3 | DESIGN §5.3 第二分支「仍不可用 → stable if mean>0 else suspect」在 Step 6 V-1 修复后不可达（IMPL 已移除死分支），DESIGN 未同步 | 已修：§5.3 注明第三分支不可达（删除线 + 说明） |
| D-2 | P3 | DESIGN §4.1 schema 块在 python 代码栅栏内使用 `float \| None` 联合类型注解（违仓内「文档代码块无联合类型」惯例，P-023 C-1 同口径） | 已修：类型移入注释，值位改 None 占位 |
| D-3 | P3 | CHECKLIST F-4/N-6 用简称 `sign_unstable` / `decay_rate/t/p=None`，与 DESIGN §4.3 精确键名（`decay_sign_unstable` / `decay_rate` / `decay_t_stat` / `decay_p_value`）不一致 | 已修：F-4/N-6 收紧为精确键名 |
| D-4 | P3 | IMPL §3.2 称 hac_lag 断言在「E5/E6」；实测主断言在 **E3**（L304-L318，`res['hac_lag']==expected_lag` / override==2），E5 为缺失场景（L376 `==1`）、E6 为 estimate 不变（L399） | 已修：引用改为 E3/E5/E6 并附行号 |

**机械读数**：6 版本锚点现值 `3.11.3`（`__init__.py:58` / `config_v2.py:371` / `reporting.py:40` / `pyproject.toml:7` / `test_fix3_version_unification.py:34` / `verify_fix3_manual.py:21`）；`modules/factor_health/__init__.py` 本步零改动（与 P-031 状态一致）；`3.11.4` 仅出现于 DESIGN/IMPL/CHECKLIST 目标段。

---

## 2. 功能验收

| # | 项（决策） | DoR | DoD（可观察） | 证据出口 | 结果 |
|---|---|---|---|---|---|
| F-1 | D1 衰减输入 raw β_t | S9 | `diagnose` 调用 `_detect_decay(beta_raw)`；`decay_basis='raw'`；λ̂ 仅展示 | `P032-T03/T04/T11` | ✅ diagnose [L900-L901](../../modules/factor_health/__init__.py#L900-L901) 传 `beta_raw`；T03/T11 断言 `decay_basis='raw'`；after 快照 6/6 `decay_basis='raw'`；λ̂ 仅用于 premium_mean/std/lambda_hat（diff.md 既有键逐位不变） |
| F-2 | D1 legacy 复现 | S9+Snap | `mode='legacy_abs'` 时 abs + `min(4,n//4)`；after legacy 读数 ≈ before（half_life rel ≤1e-9） | `P032-T08` + `out/p032_label_diff.md` | ✅ T08：legacy half_life = 解析值 ln2/(−ln0.97) rel≤1e-9、lag=min(4,n//4)；compare 机械断言 PASS（6/6 has_decay 相等、half_life rel≤1e-9）——[p032_label_diff.md](../../out/p032_label_diff.md) |
| F-3 | D2 符号统计 | S9 | anchor ±1；flip 仅计非零对；nonpositive 占比精确；0.25/0.30 边界 | `P032-T01` | ✅ T01 六例：anchor ±1 / 空序列 5 键 / 零值不进 flip 配对（由 nonpositive 捕获）/ 0.25、0.30 严格边界不触发 / 翻转门独立触发 |
| F-4 | D2 符号门（衰减） | S9 | `decay_sign_unstable=True` → `has_decay=False`、`half_life=None`、`decay_rate/decay_t_stat/decay_p_value=None` | `P032-T06/T07` | ✅ T06/T07：unstable → 早退返回 12 键默认（rate/t/p=None）、n_used=0；T07 分类 ≠ stable |
| F-5 | D3 NW1994 lag | S9 | 72→3、120→4、250→4、500→5、1→1；raw 模式 `decay_hac_lag` 等于该值 | `P032-T02/T07` | ✅ T02 参数化六值（另含 0→1 钳制）；T04 raw `decay_hac_lag == _nw1994_lag(decay_n_used)`（证据列原写 T07，勘误见 A-2.1） |
| F-6 | D3 `estimate_with_errors` 等价重构 | S9 | 既有 `hac_lag` 读数逐位不变（E5/E6 用例全绿） | `tests/unit/test_layer3_factor_health.py` | ✅ layer3 60 passed；hac_lag 断言 E3（L304-L318 主断言）/E5（L376 缺失）/E6（L399 estimate 不变）全绿，数值逐位不变（ID 勘误见 A-2.2） |
| F-7 | D4 FM t（raw + HAC） | S9 | `fm_t == mean/sqrt(Ω/n)` 手工值；`fm_t_n_valid` 为有限点数；`fm_t_hac_lag` 正确 | `P032-T09` | ✅ T09：AR(1) β 手工公式 rel 1e-12；`fm_t_hac_lag=_nw1994_lag(n)`；`fm_t_n_valid=120`；basis='raw' |
| F-8 | D4 分档改用 raw t | S9 | `_classify_premium_health(beta_raw,...)`；平滑 t 不参与标签 | `P032-T10/T11` | ✅ diagnose L906-L909 传 `beta_raw` + 预计算 sign_stats/fm_t；`T_eff` 分支已删除；T10/T11 通过 |
| F-9 | D5 阈值不变 | S9 | `FM_T_STABLE=2.0`、`FM_T_INSIGNIFICANT=1.0`；不引入 3.0 | `P032-T10` + 代码检查 | ✅ inspect 实测 2.0 / 1.0 / 0.25 / 0.3；无 3.0；T10 常量断言 |
| F-10 | D6 词表不变 | S9 | `premium_health ∈ {stable,suspect,insignificant,TD,ES,ES+TD}`；无新词 | `P032-T11` | ✅ T11 词表断言 + `_combine_label` 零 diff（git diff 过滤无命中） |
| F-11 | D6 符号不稳定降档 | S9 | `abs(fm_t)>2` + unstable → `suspect`；`abs(fm_t)<=1` → `insignificant` | `P032-T10` | ✅ T10：|t|=高值 + unstable → suspect（降档生效）；|t|≤1 → insignificant |
| F-12 | D1-D6 输出披露键 | S9 | `diagnose` 30→41 键；11 个新键齐全且类型正确 | `P032-T11` + F8 更新 | ✅ T11：len==41 + 11 新键逐一存在 + 类型检查；F8 契约更新为 41 并循环断言新键 |

---

## 3. 接口验收

| # | 项 | DoR | DoD（签名/契约） | 证据出口 | 结果 |
|---|---|---|---|---|---|
| I-1 | `_detect_decay` | S9 | `(self, y: np.ndarray, mode: str = 'raw') -> Dict`；仍可单参数调用 | `P032-T12` + `inspect.signature` | ✅ inspect 实测签名一致；T12 单参数 lambda 可 diagnose |
| I-2 | `_premium_fm_t` | S9 | `(self, beta: np.ndarray) -> Dict`，返回 `fm_t_stat/fm_t_n_valid/fm_t_hac_lag/fm_t_basis` | `P032-T09` | ✅ inspect 一致；T09 四键齐全且值正确 |
| I-3 | `_classify_premium_health` | S9 | 前 3 个位置参数不变；`sign_stats`/`fm_t` 为可选 keyword | `P032-T10/T12` | ✅ inspect：`(premium_series, bp_result, td_result, sign_stats=None, fm_t=None)`；T10 显式传参 + T12 缺省路径 |
| I-4 | `diagnose` 输出 | S9 | 既有键名/类型不变；新增 11 键；`len(res)==41` | `P032-T11` + F8 | ✅ T11：30 既有键逐一存在 + 11 新键 + len==41；F8 同步（30→41） |
| I-5 | 快照脚本 CLI | S9+Snap | `--output` / `--compare` 可运行；缺数据根 → `SystemExit` | `python scripts/p032_label_snapshot.py --help` | ✅ `--help` usage 正常；before/after/compare 三次端到端；缺根 `Z:\nope` → 「数据根不存在」SystemExit exit=1 |
| I-6 | 模块级 helper | S9 | `_nw1994_lag(n)->int`；`_premium_sign_stats(beta)->dict`（5 键） | `P032-T01/T02` | ✅ inspect 一致；T01 断言 5 键（含 n_valid）；T02 六值 |
| I-7 | 公开导入契约 | S9 | 模块无 `__all__`；既有 `FactorHealthDiagnoser/PremiumEstimator/...` 导入不变 | `python -c "from factor_pipeline.modules.factor_health import ..."` | ✅ 三类导入 OK；`__all__` 不存在（与改前一致）；`_newey_west_se` 仍为 staticmethod |

---

## 4. 不变式验收

| # | 不变式 | DoR | 判据 | 证据出口 | 结果 |
|---|---|---|---|---|---|
| N-1 | INV-1 词表不变 | S9 | 六词集合不变；`_combine_label` 零改动 | `P032-T11` + git diff | ✅ git diff 过滤：`_combine_label` 无 +/- 行；T11 词表断言 |
| N-2 | INV-2 既有键不变 | S9 | 30 个既有键名/类型/含义不变；只追加 11 键 | `P032-T11` + F8 | ✅ T11 OLD_KEYS 30 全存在；premium_mean/std 平滑口径逐位不变（diff.md 既有键读数 6/6） |
| N-3 | INV-3 λ̂/断点/ES/gap 零改动 | S9 | `_smooth_betas`、`_resolve_breakpoints`、ES/gap 分支无 diff | `git diff` + layer3 全绿 | ✅ git diff 过滤：`_smooth_betas`/`_resolve_breakpoints`/`_single_segment_view`/`_multi_break_materiality`/`_hac_long_run_variance`/`_epanechnikov`/`estimate` 零 diff；layer3 断点用例全绿 |
| N-4 | INV-4 单参数兼容 | S9 | 8 处 `lambda y: {...}` monkeypatch 全绿；T12 显式覆盖 | layer3 单测 + `P032-T12` | ✅ layer3 8 处 monkeypatch（L756~L978）全绿（60 passed）+ T12 |
| N-5 | INV-5 raw HAC lag | S9 | `decay_hac_lag == _nw1994_lag(decay_n_used)`；legacy 为 `min(4,n//4)` | `P032-T02/T07/T08` | ✅ T04 raw 等式 + T08 legacy `min(4,n//4)` + T02 规则值（勘误：证据列原写 T07，实际在 T04 → A-2.1） |
| N-6 | INV-6 符号不稳定降档 | S9 | `decay_sign_unstable` → 无 TD、`half_life=None`、分类 ≠ stable | `P032-T06/T07/T10` | ✅ T06/T07/T10 三层覆盖（衰减早退 + 分类降档） |
| N-7 | INV-7 退化键集 | S9 | 全 NaN / n<30 / n<10 / 零方差 → 12 键齐全、不抛异常 | `P032-T13` | ✅ T13 五例 + 机械复跑（29 点 / 全 NaN → 12 键、n_used=0、不抛） |
| N-8 | INV-8 依赖/默认管线 | S10 | 零新增依赖；`factor_health` 非默认 `run` 主链，默认 SHA 不变 | `git diff pyproject.toml` + 全量回归 | ✅ pyproject diff 仅版本行；pipelines_v2/backtest/runner/config_v2/adapters 零引用（grep 0 命中）；全量 2316/36/0（含默认管线黄金用例） |

---

## 5. 错误处理验收

| # | 场景 | DoR | 触发 | 预期 | 证据出口 | 结果 |
|---|---|---|---|---|---|---|
| E-1 | 未知 decay mode | S9 | `_detect_decay(x, mode='bogus')` | `ValueError` | `P032-T08` 或 T13 | ✅ T08 末 `pytest.raises(ValueError)`（mode='bad_mode'） |
| E-2 | 有效点 <30 | S9 | `_detect_decay(np.full(29, 0.1))` | 完整 12 键；`has_decay=False` | `P032-T13` | ✅ T13（n=20）+ 机械复跑 np.full(29,0.1)：12 键、has_decay=False、n_used=0 |
| E-3 | 进入拟合点 <10 | S9 | 30+ 点但多数 ≤1e-12 | 完整键集；`decay_n_used<10`；不抛 | `P032-T13` | ✅ T13 zero_variance（60 点全零 → n_used=0<10，不抛） |
| E-4 | 全 NaN | S9 | `_detect_decay(np.full(40,np.nan))` | `decay_n_used=0`；`half_life=None`；不抛 | `P032-T13` | ✅ T13 all_nan + 机械复跑：n_used=0、half_life=None |
| E-5 | 零方差/常数溢价 | S9 | `_classify_premium_health(np.full(40,0.05),...)` | `stable`（或符号门后 `suspect`）；无除零 | `P032-T13` | ✅ 机械复跑 const 0.05 → stable；gate on → suspect；T13 zeros → suspect；无除零 |
| E-6 | monkeypatch 缺键 | S9 | `_detect_decay = lambda y: {'has_decay':False,'half_life':None}` | `diagnose` 正常；新键 `.get` 兜底 | `P032-T12` | ✅ T12：仅 2 键 lambda → diagnose 正常，`decay_basis='raw'`/anchor=None/n_used=0 兜底，len==41 |
| E-7 | 快照数据根缺失 | S9+Snap | `--data-root Z:\nope` | `SystemExit` + 明确路径；不静默跳过 | 脚本实跑 | ✅ 实跑输出「数据根不存在： Z:\nope」SystemExit exit=1 |

---

## 6. 性能验收

| # | 项 | DoR | 预算 | 实测 | 结果 |
|---|---|---|---|---|---|
| P-1 | `_detect_decay` + `_premium_fm_t`（T=500） | S9 | <10 ms/因子 | **0.175 ms**（raw 0.158 + fm_t 0.017；10 次中位数） | ✅ |
| P-2 | `diagnose` 增量（T=250,N=300） | S9 | 同参数改前/改后各 10 次中位数，增量 ≤50 ms/因子；无新增 O(T²) 循环 | **增量 ≈ 0.039 ms**（成分分解：raw−legacy 差 ≈0.000 + sign_stats 0.023 + fm_t 0.015，legacy_abs 为旧代码等价代理）；raw/legacy 均 O(T) 拟合 + O(T·q) HAC（q≤5），无新增 O(T²) | ✅ |
| P-3 | 快照脚本（6 因子，真实数据） | S9+Snap | ≤10 min（含数据加载）；产物 JSON+MD | **8.1 s**（Measure-Command 全链路）；产物 `p032_label_snapshot_{before,after}.json` + `p032_label_diff.md` 齐全；复跑 hash 与官方 after 一致（确定性） | ✅ |

> 性能项为**披露性预算**，不阻塞标签正确性验收；超预算须记录分项读数并说明原因。

---

## 7. 兼容性验收

| # | 项 | DoR | 判据 | 证据出口 | 结果 |
|---|---|---|---|---|---|
| K-1 | 下游展示 | S9 | notebook / `verify_layer3_*` 脚本读取 `premium_health` 不破 | 脚本冒烟 | ✅ `verify_layer3_hac_real` 助手导入 OK；快照脚本全链路（load_market→prep→diagnose→读 premium_health）真实数据跑通 ×3 |
| K-2 | 既有 Layer 3 测试 | S9 | `test_layer3_factor_health.py` 全绿（F8 键数已更新为 41） | pytest | ✅ 60 passed（F8 契约 41 + 11 新键断言） |
| K-3 | Python 3.9 语法 | S9 | AST 扫描通过；无 `X \| None` / `match` | AST 命令 | ✅ 三文件（模块/新测试/快照脚本）AST clean + `| None` 文本扫描 clean |
| K-4 | 零新增依赖 | S9 | `pyproject.toml` 仅版本号变化 | `git diff` | ✅ diff 仅 version 行（工作树 3.11.2→3.11.4 含 P-031 未提交跨越；P-032 段为 3.11.3→3.11.4） |
| K-5 | 版本 6 锚点 | S10 | `3.11.4` 落 6 处；`3.11.3` 仅历史 | `test_fix3_version_unification` + grep | ✅ grep：6 锚点全 3.11.4；`3.11.3` 仅存 spec/docs 历史段；test_fix3 9 passed |
| K-6 | 默认管线 | S10 | `factor_health` 不参与默认 `run`；默认 SHA 不变 | 全量回归 + SHA 对比 | ✅ 默认主链零引用（grep）；全量 2316/36/0 含默认管线黄金用例，SHA 不变 |

---

## 8. ADD 审计（Step 10）

### 8.1 Phase 0：Spec 质量门

| # | 维度 | DoR | 得分（0-1） | 说明 |
|---|---|---|---|---|
| A-1 | 可测试约束 / 模块映射 / 接口契约 / 修正项 / 跨模块契约 | S10 | **4.9 / 5（档位 A）** | 可测试约束 1.0（INV-1~8 + T01-T13 全部可执行且实测通过）；模块映射 1.0（单模块 + 行号锚点，Step 8 D-4 勘误后零漂移）；接口契约 1.0（签名/键数/兼容性实测吻合，I-1~I-7 全过）；修正项 0.9（6×P3 全登记，但 N-5/F-6 证据 ID 偏差至 Step 10 才勘误）；跨模块契约 1.0（governance.py 仅声明、下游展示无决策强消费，Step 2 V5 复核） |

### 8.2 ADD 审计发现

| # | 严重性 | 发现 | 证据 | 修复建议 |
|---|---|---|---|---|
| A-2.1 | P3 | CHECKLIST N-5/F-5 证据出口写 `P032-T02/T07/T08`，raw 等式断言 `decay_hac_lag==_nw1994_lag(n_used)` 实际在 **T04**（T07 为符号门用例，无 hac_lag 断言） | tests/test_p032_premium_health.py T04/T07 | 已回填勘误为 T02/T04/T08 |
| A-2.2 | P3 | CHECKLIST F-6 DoD 沿用「E5/E6 用例」旧引用（Step 8 D-4 已勘误主断言在 E3） | test_layer3 L304-L318/L376/L399 | 已回填勘误为 E3/E5/E6 |
| A-2.3 | P3 | CHANGELOG v3.11.4 初记 P-032 用例数 29，实际 **30**（T01-T13 含参数化 6 例） | `pytest --collect-only` = 30 | Step 9 收口时已按收集数勘误 |

### 8.3 ADD Iron Law 检查

| # | 检查项 | DoR | 结果 |
|---|---|---|---|
| A-3 | 断言恒真式 / 单文件检查盲区 / 设计独有约束无测试 / 修正阻断项无测试 | S10 | ✅ **无恒真断言**（T01 严格边界 0.25/0.30 不触发、T08 解析值 ln2/(−ln0.97)、T09 手工公式 rel 1e-12）；**无盲区**（模块/测试/脚本三文件 AST 全扫）；**设计独有约束**：classify 的 fm_t None/inf 守卫为防御性路径（生产不可达：std<1e-12 与 n_valid≥10 双守卫使其不可达，代码注释已说明），不设「不可达」测试——接受为防御性代码；V-1 死分支移除同理（不可达性无法断言），由 D6 决策树其余分支测试覆盖 |

### 8.4 取证矩阵（RULE-6）

| # | 审计项 | 取证手段 | 可重放产物 | 等级 |
|---|---|---|---|---|
| A-4.1 | 测试证据（P-032 30 + layer3 60 + bridge/fix7 27+1s + fix3 9） | pytest 命令重放 | `out/p032_full_regression.log`（2316/36/0） | E2 |
| A-4.2 | 标签快照 / diff / legacy 保真 | `scripts/p032_label_snapshot.py --compare` 重放 | `out/p032_label_snapshot_before.json` / `_after.json` / `out/p032_label_diff.md` | E2 |
| A-4.3 | 机械校验（签名 inspect / AST / 性能 / CLI SystemExit / git diff 过滤） | Step 10 临时验证脚本（跑完即删）+ 逐条命令 | 本文件 §2-§7 逐行读数 | E2 |
| A-4.4 | 外部学术证据（8 DOI） | Crossref 独立重解（Step 2 异构） | RESEARCH §10 + §11 | E3 |

---

## 9. 文档完整性

| 文档 | 存在 | 与实现一致 | 说明 |
|---|---|---|---|
| RESEARCH.md | ☑ v1.1 verified | ✅（Step 8 C-1） | 外部证据 + D1-D6 + U-1~U-5 |
| DESIGN.md | ☑ v1.1 verified | ✅（Step 8 C-2/C-4） | D1-D6 + INV + T01-T13 + U-1~U-6 |
| IMPLEMENTATION.md | ☑ v1.1 verified | ✅（Step 8 C-3） | 逐行锚点 + 代码骨架（实现与骨架一致） |
| CHECKLIST.md（本文件） | ☑ v1.2 done | ✅（Step 10 全回填） | 53 项 53/53 |
| CHANGELOG.md | ☑ v3.11.4 | ✅（Step 9 写入 + Step 10 读数回填） | D1-D6 摘要 + 行为影响 + 验证读数 |
| PROGRESS.md | ☑ 已登记 | ✅（Step 10：P-032 → done，含 E-TODO 汇总） | P-032 done |

---

## 10. 验收结论

### 10.1 验收统计

| 类别 | 总数 | 通过 | 失败 | 待办 |
|---|---|---|---|---|
| 文档一致性 | 6 | 6 | 0 | 0 |
| 功能 | 12 | 12 | 0 | 0 |
| 接口 | 7 | 7 | 0 | 0 |
| 不变式 | 8 | 8 | 0 | 0 |
| 错误处理 | 7 | 7 | 0 | 0 |
| 性能 | 3 | 3 | 0 | 0 |
| 兼容性 | 6 | 6 | 0 | 0 |
| ADD 审计 | 4 | 4 | 0 | 0 |
| **总计** | **53** | **53** | **0** | **0** |

> **统计口径（RULE-2）**：上表来自本文件逐项标记（C-1~C-6 / F-1~F-12 / I-1~I-7 / N-1~N-8 / E-1~E-7 / P-1~P-3 / K-1~K-6 / A-1~A-4），非由 pytest 总数推算。逐行 `总数 = 通过 + 失败 + 待办` 成立。

### 10.2 验收决定

- [x] **验收通过**：所有 P1 项通过，无阻塞性问题（2026-12-01 Step 10）
  - 53/53 通过；A-2 仅 3×P3（证据 ID / 用例数勘误），均已就地闭环
  - 性能三项均在披露性预算内（0.175 ms / 0.039 ms / 8.1 s）
  - 全量回归 **2316 passed / 36 skipped / 0 failed**（基线 2286 + 新增 30，零新增失败）
  - U-1 符号门真实分布已登记（6/6 触发），按 E4 预注册不回调阈值，后续裁决点转独立批次（§12 E2）
- [ ] **有条件通过**：—
- [ ] **验收失败**：—

### 10.3 签字

| 角色 | 签字 | 日期 |
|---|---|---|
| 实施者 | AI 实施（Step 9：before 快照 → D1-D6 代码 → 30 例测试 → after/diff → 全量回归 → 3.11.4） | 2026-12-01 |
| 审查者 | AI 复核（Step 10 异构 pass——与 Step 9 实施会话不同模型基座，RULE-5 同口径声明） | 2026-12-01 |

---

## 11. 后续行动

| 行动 | 责任人 | 期限 | 状态 |
|---|---|---|---|
| 改动前跑 before 快照（`out/p032_label_snapshot_before.json`） | 实施者 | Step 9 首步 | ☑ done（6 因子读数落盘） |
| 按 IMPL §2.1 改代码 + T01-T13 红→绿 | 实施者 | Step 9 | ☑ done（30 passed + layer3 60 passed） |
| after 快照 + diff + 逐项归因 | 实施者 | Step 9 | ☑ done（legacy 保真断言 PASS；6/6 归因可解释；out/p032_label_diff.md） |
| 全量回归 + 版本 3.11.4 + CHANGELOG | 实施者 | Step 9-10 | ☑ done（2316/36/0；六锚点 + CHANGELOG v3.11.4） |
| 更新 PROGRESS.md / PROJECT_STATUS.md | 实施者 | Step 10 | ☑ done（P-032 → done，含 E-TODO 汇总） |
| E-TODO 出口门禁（§12） | 审查者 | Step 10 | ☑ done（候选 13 项映射率 100%，见 §12） |

---

## 12. E-TODO 出口门禁（SPEC_COMPLIANCE §7）

| 步 | 动作 | DoR | 通过判据 | 结果 |
|---|---|---|---|---|
| E1 | 扫描 RESEARCH U-1~U-6、DESIGN §11 未决项、IMPL §8 风险 | S10 | 候选清单编号去重 | ✅ 候选 **13 项**（来源：RESEARCH U-1~U-5 + §9 六风险 / DESIGN U-1~U-6 / IMPL §8 六风险，交叉去重，见下表） |
| E2 | 每项映射到 P 行 / 已闭环证据 / 不修复裁决 | S10 | 映射率 100% | ✅ **13/13 = 100%**（12 项 done 带证据 + 1 项裁决点 U-1 带触发条件转独立批次） |
| E3 | CHECKLIST 逐行状态非「待」；汇总由逐行统计 | S10 | 与 §10.1 一致 | ✅ 全表无未完成标记；§10.1 = 53/53/0/0，逐行可复核 |
| E4 | `done` 带证据链接；`blocked` 带触发条件 | S10 | 抽查 10% | ✅ 抽查 N-5/E-7/P-3/F-2 四行均带可重放证据；U-1 裁决点带触发条件（见下表 #1） |
| E5 | 结果同步 CHECKLIST §12 与 PROGRESS.md | S10 | 两处一致 | ✅ PROGRESS.md P-032 行（Step 10 段）已含本表汇总，两处一致 |

### 12.1 E-TODO 候选映射（13 项，E1-E2 产物）

| # | 候选（来源去重） | 处置 | 证据 / 触发条件 |
|---|---|---|---|
| 1 | U-1 符号门真实分布（RESEARCH U-1 + DESIGN U-1 + IMPL §8 行4 + RESEARCH §9 符号锚不稳） | **本批义务 done + 后续裁决点转独立批次**：真实分布已记录（flip 0.433-0.537 → 6/6 触发），按 E4 预注册不回调 0.25/0.30 | diff.md「U-1 登记」；触发条件=用户批准新 spec 批次裁决「符号门噪声稳健化口径」（平滑口径计符号 / 双门槛同时触发 / SE 加权） |
| 2 | U-2 阈值 2.0/1.0 边界（RESEARCH/DESIGN U-2） | done：保留 2.0/1.0；实测无大量 1.0~1.96 不稳定翻转（6 因子 fm_t：−1.89/3.38/2.92/−2.48/−2.45/−0.91，仅 high_52w 落 ≤1） | after 快照 fm_t_stat 读数；DESIGN D5 |
| 3 | U-3 premium_mean/std 展示口径（RESEARCH/DESIGN U-3） | done：保持平滑口径（不新增 raw mean/std 键）；`fm_t_stat` 已供审计 | diff.md 既有键 6/6 逐位不变；DESIGN §11 U-3 倾向一致 |
| 4 | U-4 half_life=None 语义（RESEARCH/DESIGN U-4） | done：统一 None + `premium_sign_unstable` 披露；无 0 代替 | T06/T07；docstring「None = 不可定义」 |
| 5 | U-5 真实 diff 可归因（RESEARCH/DESIGN U-5 + IMPL §8 行3 + RESEARCH §9 标签大面积变化） | done：6/6 逐项归因到 D2/D4/D6，无不可归因项 | diff.md 归因表 |
| 6 | U-6 半衰期 censored（DESIGN U-6 + RESEARCH §9 半衰期外推） | done（触发条件未发生）：实测无「half_life > n_used/2 仍判 TD」情形（旧 TD volatility_1m half_life 20.7 < 73/2=36.5；新口径符号门早退无 TD） | before/after 快照 half_life vs n_used |
| 7 | 小样本分辨率（RESEARCH §9；T=72 时 NW lag=3） | done：披露键 `decay_hac_lag`/`decay_n_used` 已输出；不把不显著写成无衰减 | diagnose 11 键；快照 fm_t_hac_lag 6/6=3 |
| 8 | 文档漂移（RESEARCH §9） | done：Step 10 §9 表六文档与实现一致 | 本文件 §9 |
| 9 | 环境失败混淆（RESEARCH §9） | done：基线 2286 固定；全量 0 新增失败 | out/p032_full_regression.log |
| 10 | F8 键数破测（IMPL §8 行1） | done：30→41 同步 + 11 键断言 | test_f8 更新 |
| 11 | monkeypatch 破测（IMPL §8 行2） | done：INV-4 单参数兼容 + T12；8 处全绿 | layer3 L756~L978 |
| 12 | 数据根不可用（IMPL §8 行5） | done：`E:\Ashare_data` 存在，快照三次跑通 | I-5/E-7 实跑读数 |
| 13 | 版本锚点遗漏（IMPL §8 行6） | done：6 锚点 grep 全 3.11.4 + test_fix3 9 passed | K-5 读数 |
