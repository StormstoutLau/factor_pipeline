# 验收清单：P-045 modules 统计实现缺陷批次

---
id: p045-modules-statistical-defects-CHECKLIST
type: checklist
version: 1.3
status: done
date: 2026-12-05
depends: [p045-modules-statistical-defects-IMPLEMENTATION]
upstream: null
---

> **Feature**: 按 DESIGN v1.1 / IMPLEMENTATION v1.2 验收 14 项修正（M-1~M-13 + AET）与 15 例红→绿测试；默认开关零变更；版本 3.13.2 → **3.13.3**。
> **创建日期**: 2026-12-05
> **状态**: **done**（Step 7 立项 **60 项**；Step 8 异构复核 **PASS_WITH_FIXES**（4×P3 就地修复，§1.7）；Step 9 实施完成（红 14F/1P → 绿 15P、定向 98P、全量 2444/36/0，§1.8）；**Step 10 ADD 审计完成（2026-12-05，GLM-5.3-Flash，同批异构）**：A-1~A-4 **4/4、1×P3 披露**，K-1/K-4 判定通过，§1.9；**60/60 验收通过**）
> **Spec 步骤**: Step 7-10
> **档位**: **T1** ｜ **包版本**: 3.13.2 → **3.13.3**（patch）｜ **新依赖**: 0
> **基线**: P-043 收口后全量 **2429 passed / 36 skipped / 0 failed**｜ 本批预期 **2444**（+15）
> **执行约束**: Step 9 已获用户确认并完成（2026-12-05）。
> **基于实施**: [IMPLEMENTATION.md](./IMPLEMENTATION.md)（v1.2 verified；Step 9 实测见 §10）
> **基于设计**: [DESIGN.md](./DESIGN.md)（v1.1 verified；D1-D15 / INV-1~11 / T045-1~16）
> **基于调研**: [RESEARCH.md](./RESEARCH.md)（v1.2 verified；F-1~F-17 / U-1~U-12 / §9 E1 读数）

---

## 1. 文档一致性验收（Step 8）

| # | 检查项 | 步骤 | 判定基准 | 结果 |
|---|---|---|---|---|
| C-1 | RESEARCH → DESIGN | S8 | F-1~F-17 逐项映射至 D1-D15；U-1~U-12 全部闭合（DESIGN §2.16）；无悬空 F/U | ✅（R-1 修复后闭合：F-1~F-14 经 M-n≡F-n≡D-n 机械对应；F-15/F-16/F-17 已由 DESIGN §2.16 新增 F→D 映射行显式承接；U-1~U-12 于 §2.16 全闭合；F/U 无悬空） |
| C-2 | DESIGN → IMPLEMENTATION | S8 | D1→I-1；D2→I-5a；D3→I-5b；D4→I-2；D5→I-3；D6→I-6a；D7→I-6f；D8→I-4；D9→I-6b；D10→I-6c；D11→I-6d；D12→I-6e；D13→I-5c；D14→I-6g；D15→I-8；INV-1~11→§4 | ✅（15 个 D 逐条命中 I 锚点；INV-1~11 → V-1~V-11 逐条命中；R-2 修复后 D2/D3/D7 文档 bullet 承接标注动作） |
| C-3 | IMPLEMENTATION → CHECKLIST | S8 | I-1~I-8 → §2/§3/§7；T045-1~15 → §2/§4；§6 八锚点 → K-4；§8 自查 → §1.6 | ✅（R-3 修复后闭合：I-1~I-6→F-1~F-15、I-7→T045 文件、I-8→K-4；T045-1~15 逐一存在于 §2/§4；八锚点→K-4；IMPL §8 自查→§1.6——原引 §1.5 系节号笔误，已改） |
| C-4 | 术语一致 | S8 | `estimable` / `mar_signal_undefined` / `all_methods_unestimable` / `adf_pvalue_method` / `condition_number` / `_causal_fill` / `not_testable` 同拼写；T045 与「必红 14 / 守护 2」口径一致 | ✅（grep 读数：七术语在四文档拼写一致；「必红 14 / 守护 2」DESIGN §5 ≡ CHECKLIST §12；`mar_signal_undefined` 在 RESEARCH §6.1 #2 为 reason 语义、DESIGN/IMPL 为键名，同 token 双用法已登记） |
| C-5 | 派生需求登记 | S8 | G-1~G-5 各有序号与出口；Step 8 判定是否回填 DESIGN | ✅ **裁决：全部不回填**——G-1/G-2 为测试/实现细节（RESEARCH §6.6 已载 p=0.4126；DESIGN D6 已承诺「所有分支同形」）；G-3/G-4/G-5 已闭合于 DESIGN（D2 tie 明示 / D4 stat 差披露 / §9 N-3 源码扫描），回填制造双源 |
| C-6 | 断言延续 + 互链 | S8 | 三文档 `depends` 闭合；同目录链接可达；ADR N/A（均为缺陷修正，无架构选型） | ✅（grep 读数：depends 链 RESEARCH→DESIGN→IMPL→CHECKLIST 闭合；同目录链接可达；ADR N/A 成立） |

### 1.5 派生需求登记

| # | 派生需求 | 来源 | 出口 | Step 8 裁决 |
|---|---|---|---|---|
| G-1 | T045-3 固定 seed=2028（探针同参数 p=0.4126） | IMPL §3（Step 6 S-1） | T045-3 | ✅（不回填；`default_rng(2028)` 实测 `df=79`、`p=0.4126`） |
| G-2 | M-6 三分支（正常 / 全过小 1e10 / rows≤cols）统一写 `condition_number` | IMPL I-6a（Step 6 R-1） | T045-6 / E-5 | ✅（不回填；T045-6 正常分支 5992.999；E-5b 1e10 分支键存在；E-5a except 分支 NaN 符合 I-5） |
| G-3 | M-2 tie（mar=mnar=0）仍 MNAR，测试只断言「非 NaN + flag」 | DESIGN D2 / IMPL T045-2 | T045-2 / F-3 | ✅（不回填；T045-2 `_determine_missing_type` tie → `MNAR`，未宣称标签修正） |
| G-4 | M-4 stat 与 p 同源（adfuller），stat 较旧实现差 ≈0.4% | DESIGN U-4 / IMPL I-2 | F-16 / CHANGELOG | ✅（不回填；探针 stat −2.0935 → −2.0851，p 0.0363 → 0.2505） |
| G-5 | T045-7 为类级源码扫描（无生产调用方，不跑运行路径） | DESIGN §9 N-3 / IMPL T045-7 | F-8 | ✅（不回填；`inspect.getsource` 断言 `.bfill()` 0 命中） |

### 1.6 Step 7 自查记录（2026-12-05）

**结论：PASS_WITH_NOTES**——0×P1 / 0×P2 / 6×P3。

| # | 级别 | 发现 | 处置 |
|---|---|---|---|
| T-1 | P3 | 计数口径：C6+F16+I8+V11+E7+P3+K5+A4=**60**；G-1~G-5 为派生登记不计入（同 P-043 惯例） | 已在 §11.1 注明 |
| T-2 | P3 | F-3 是「tie 标签文档化」而非「标签修正」；若 Step 9 误报为已修会与 D2 冲突 | F-3 文案已写「不宣称标签修正」，与 G-3 呼应 |
| T-3 | P3 | I-8（P-043 契约）由既有 `test_p043_little_contract.py` 承载，非本批新增测试 | 验证方法写「定向回归」，K-2 承接 |
| T-4 | P3 | K-3「默认读数逐位不变」缺基线工件出口 | Step 9 采集 `out/p045_readings.json` 的默认段；以 T045-15 + E6-T11/E3-T29 为机械支撑 |
| T-5 | P3 | E-2（controls 形状不齐 → ValueError）**无对应 T045**（T045-4/5 未覆盖） | 降级为代码审查项：Step 9 记录 `pytest.raises` 手测片段于日志，不扩测试文件（保持 15 例冻结） |
| T-6 | P3 | P-1~P-3 为软指标（≤5 ms / ≤15 s / 无热点），无硬门禁 | Step 9 以探针耗时记录，Step 10 复核 |

---

### 1.7 Step 8 复核记录（2026-12-05，异构 pass）

> **异构声明**：CHECKLIST v1.0 由 DeepSeek-V4.1-Flash 会话立项；本复核由 GLM-5.3-Flash 会话执行 → RULE-5 异构复审。

**复核方式**：① C-1~C-6 逐项机械核验（grep 四文档术语拼写 / F→D→I→V 映射逐条对读 / depends 链）；② 定向回归路径真实性 Glob（`tests/test_endogeneity_check/test_endogeneity.py` / `tests/test_endogeneity_estimators/test_estimators.py` / `tests/test_p043_little_contract.py` / `tests/unit/test_td3_neutralizer_semantics.py` 均存在）；③ 标注覆盖审计（RESEARCH §6.1 #2/#3/#6/#7 的「无生产调用方」动作在 DESIGN/IMPL 的承接情况）；④ G-1~G-5 逐项裁决。

**结论：PASS_WITH_FIXES**——0×P1 / 0×P2 / **4×P3**，全部就地修复。

| # | 级别 | 发现 | 处置 |
|---|---|---|---|
| R-1 | P3 | C-1 严格口径：F-15（开关表）/F-16（既有测试约束）/F-17（版本基线）在 DESIGN 无显式编号引用（F-1~F-14 经 M-n≡F-n≡D-n 机械对应成立，同 P-043 R-1 类悬空） | DESIGN §2.16 补 F→D 映射行；C-1 修复后闭合 |
| R-2 | P3 | 验收④「无调用方/死代码标注」：IMPL 仅 M-6（I-6a L342）落实；M-2/M-3/M-7 的 docstring 标注动作在 RESEARCH §6.1 #2/#3/#7 有、DESIGN D2/D3/D7 文档 bullet 未承接、IMPL I-5a/I-5b/I-6f 缺失 | DESIGN D2/D3/D7 补文档 bullet；IMPL 三处补标注句；CHECKLIST §9 映射④ 补 F-2/F-4 |
| R-3 | P3 | C-3 判定基准引用节号错：IMPL §8 自查对应本清单 §1.6（原引 §1.5） | 已改 §1.6 |
| R-4 | P3 | C-5 的 G-3 行「是否改 `>=` 留 DESIGN/U-2 裁决」措辞易误读为悬而未决——DESIGN D2 已裁决「不改」（tie 保守落 MNAR），U-2 已关闭 | C-5 裁决行写明「G-3 已闭合于 D2」 |

**机械读数**：定向回归 4 路径 Glob 全存在（两处为目录而非单文件，K-2 命令写法正确）；RESEARCH「无生产调用方/无实例化/死代码」15 处命中、DESIGN 5 处、IMPL 修复前 2 处（I-6a/I-6f 回退行）→ 修复后 I-5a/I-5b/I-6f 补齐；`F-15|F-16|F-17` 在 DESIGN 修复前 0 命中 → §2.16 映射行补齐；术语七 token 四文档拼写一致。

**复核后一致性**：CHECKLIST v1.1 ↔ DESIGN v1.1（§2.16 F→D 映射行）/ IMPL v1.1（三处标注句）↔ PROGRESS 同步；C-1~C-6 全过（6/60）；G-1~G-5 裁决完毕；60 项统计口径经 R-3 修正后与 §11.1 一致。

---

**Review 签字**: AI 复核（GLM-5.3-Flash，异构 pass） 日期: 2026-12-05

---

### 1.8 Step 9 TDD 实测记录（2026-12-05）

| 阶段 | 工件 | 实测 | 判定 |
|---|---|---|---|
| 红 | `out/p045_step9_red.log` | **14 failed / 1 passed**（T045-15 守护） | 与 IMPL §7 预登记一致 |
| 绿 | `out/p045_step9_green.log` | **15 passed in 2.37 s** | T045-4 首轮 1F（`controls` 传 ndarray）→ 改传 `pd.DataFrame` 后全绿；未改生产代码 |
| 定向 | `out/p045_step9_directed.log` | **98 passed in 4.01 s** | endogeneity_check / endogeneity_estimators / P-043 契约 / TD-3 |
| K-5 补跑 | 终端 | **5 passed in 0.13 s**（T036-11/16 + E3-T29 + E6-T11 + E6-T27） | 既有统计口径全绿 |
| 手工 E 项 | `out/p045_step9_manual.log` | E-2 `ValueError: z_flat=2401, n_total=2400, n_valid=2400`；E-3 `score=0/is_random=False`；E-4 `(0.0,1.0)/insufficient_sample`；E-5b 1e10 分支键存在 + 告警；E-7 引用 E3-T08/09/10 + 探针 | 全部符合预期 |
| 探针 after | `out/p045_readings.json`（13:45:23） | M-1 `selected_r` 5→1；M-4 stat −2.0935→−2.0851 / p 0.0363→0.2505；M-5 `controls=None` β_iv 0.0→null、`iv_exogeneity_not_rejected` True→False、`estimable` 键出现；M-6 stability 1.0→0.6222；M-9 clipped 0→1；M-13 `diagnose_calls` 1→0、N=81 71.54→0.18 ms | 与 DESIGN 预期一致 |

**性能读数**：P-1 S1 N=81 包装 **0.18 ms**（旧 71.54 ms，目标 ≤5 ms）；P-2 探针合计 **≈5.98 s**（目标 ≤15 s）；P-3 `controls=None` 早退 + E6 expanding 为 O(TN)，未新增热点。

**默认路径披露**：T045-15 六开关全 False；E3/E6/S1 关闭时 E6-T11 / E3-T29 / T036-11/16 复跑通过（读数不变）。

**全量回归（S9 已跑，K-1 判定留 S10）**：`out/p045_step9_full.log` — **2444 passed / 36 skipped / 0 failed**（1037.32 s；预期 2429+15=2444 精确命中）。

---

### 1.9 Step 10 ADD 审计记录（2026-12-05，GLM-5.3-Flash，同批异构）

> **异构声明**：Step 9 实施由 DeepSeek-V4.1-Flash 会话执行；本审计由 GLM-5.3-Flash 会话执行 → RULE-5 异构成立。

**审计方式**：① K-1 全量日志机械复核（`out/p045_step9_full.log` 尾行 2444 passed / 36 skipped / 0 failed，1037.32 s）；② K-4 八锚点逐点 grep 实测；③ A-1 红日志 14 条 FAILED 逐条读失败原因；④ A-2 §5 七项错误路径证据源逐一核对；⑤ A-3 INV-2/INV-5/INV-8 机械断言定位；⑥ A-4 四类证据工件存在性核验。

**结论：PASS**——4/4，0×P1 / 0×P2 / **1×P3**（披露，无需修复）。

| # | 级别 | 发现 | 处置 |
|---|---|---|---|
| P3-1 | P3 | T045-4 红态失败原因为 fixture `AttributeError: 'numpy.ndarray' object has no attribute 'values'`（ndarray 无 `.values`），先于掩码比较崩溃——掩码缺陷本身的红证据由探针 M-5（β_iv 坏掩码 0.9255 vs 好掩码 0.3090，`out/p045_readings_before.json`）承载而非测试日志；绿态 T045-4（`pd.DataFrame(controls)`）已机械锁定掩码语义 | 已披露；测试修正符合 API 契约（`Optional[pd.DataFrame]`），未改生产代码 |

**机械读数**：
- **K-1**：`out/p045_step9_full.log` 尾行 `2444 passed, 36 skipped, 102 warnings in 1037.32s`，0 failed，精确命中基线 2429+15。
- **K-4**：八锚点 8/8 = 3.13.3（pyproject.toml L7 / `__init__.py` L58 / config_v2.py L371 / reporting.py L40 / README.md L44 v3.13.3 区块 / CHANGELOG.md L3 条目 / test_fix3_version_unification.py L35 / verify_fix3_manual.py L21）；`3\.13\.2` 在 py 锚点 0 残留（README 的 v3.13.2 为历史区块，预期）；Step 9 `test_fix3_version_unification.py` 9 passed。
- **A-1**：14 条红态失败原因逐条缺陷特异（`assert 5 == 1` / `assert np.False_` / `KeyError: 'df'` / `KeyError: 'estimable'` / `KeyError: 'condition_number'` / `.bfill() in src` / `19.0 != 109.909` / `assert 0 == 1` / `DID NOT RAISE` / `KeyError: 'all_methods_unestimable'` / 悬空 docstring / `None is not None` / `'abs(SR)' not in doc`），无一恒真；T045-15（六开关 False）红态即通过，守护成立。
- **A-2**：§5 七项全闭环——E-1（E6-T27 回归）/ E-2、E-3、E-4、E-5（`out/p045_step9_manual.log`，E-5a except→NaN 与 E-5b 1e10 双分支）/ E-6（T045-5）/ E-7（E3-T08~T10 + 探针）；正常分支 T045-1~14、边界分支 T045-3（block mask）/ T045-4（掩码子集）/ T045-10（0.05 与 0.10 双支持值）/ T045-13（N=80 与 N=81），无盲区。
- **A-3**：INV-2（T045-13 N=81 `pytest.warns(RuntimeWarning)` + 定向回归 P-043 契约 9 例）/ INV-5（E3-T29 `sargan_j_df > 0` 机械断言 + Step 9 补测 df=2、p=4.41e-06 有限、estimable=True）/ INV-8（T045-9 `n_clipped_` 相等 + `allclose(rtol=1e-6, atol=1e-10)`）均有机械断言。
- **A-4**：四类证据齐备——红日志 `out/p045_step9_red.log`、探针 after `out/p045_readings.json`（13:45:23，14 段 ok=true）、八锚点 8/8、默认关 T045-15 全绿 + E6-T11/E3-T29/T036-11/16 复跑通过。

---

## 2. 功能验收

| # | 项（DESIGN） | 步骤 | 预期行为 | 测试/证据 | 结果 |
|---|---|---|---|---|---|
| F-1 | M-1 IFE 惩罚符号（D1） | S9 | 秩 1 面板 `selected_r == 1` | T045-1 | ✅（绿 15P；探针 `selected_r` 5→1） |
| F-2 | M-2 MAR 非有限防护（D2） | S9 | `avg_abs_correlation==0.0`、`n_valid_pairs==0`、`mar_signal_undefined is True` | T045-2 | ✅（T045-2 绿；`_missing_data_correlation` 返回 0.0/0） |
| F-3 | M-2 tie 语义（D2） | S9 | `mar=mnar=0` → `MNAR`（文档化，不宣称标签修正） | T045-2 | ✅（tie → `MNAR` 断言通过；仅文档化） |
| F-4 | M-3 列边际卡方（D3） | S9 | 随机 mask `p>0.05`、`is_random=True`；列边际不均 mask → `False` | T045-3 | ✅（seed 2028：`df=79`、`p=0.4126`；block mask → `False`） |
| F-5 | M-5 掩码子集（D5） | S9 | `beta_iv` 与手工掩码 2SLS 一致（rtol 1e-8） | T045-4 | ✅（`beta_iv` 0.3090 ≡ 手工 2SLS；坏掩码 0.9255） |
| F-6 | M-5 不可估计（D5） | S9 | `controls=None` → `estimable=False`、`iv_exogeneity_not_rejected=False`、`df=0`、`tau=1.0`、`warning` 非空 | T045-5 | ✅（探针同读数：β_iv null / df 0 / iv_not_rejected False） |
| F-7 | M-6 条件数（D6） | S9 | `condition_number>1` 且 `stability_score<1` | T045-6 | ✅（5992.999；stability 0.6222） |
| F-8 | M-7 去 bfill（D7） | S9 | 类源码无 `.bfill()` | T045-7 | ✅（`inspect.getsource` 0 命中；四处改 ffill-only） |
| F-9 | M-8 因果填充（D8） | S9 | 改未来值不改变 t=0 填充 | T045-8 | ✅（19.0/109.9 → 0.0/0.0；future_sensitivity False） |
| F-10 | M-9 SVD 阈值（D9） | S9 | `n_clipped_` SVD==eigh；W allclose | T045-9 | ✅（clipped 0→1 = eigh 1；W allclose） |
| F-11 | M-10 Andrews alpha（D10） | S9 | 0.025 → `ValueError`；0.05→8.85、0.10→7.17 不变 | T045-10 | ✅（0.025 `ValueError`；8.85 / 7.17 不变） |
| F-12 | M-11 全不可估计（D11） | S9 | `all_methods_unestimable=True`、`recommended_regularization=='unknown'`、τ=0.0 | T045-11 | ✅（三断言全过） |
| F-13 | M-12 docstring（D12） | S9 | 无 `_transform_causal_cross_sectional`，含 `_transform_causal` | T045-12 | ✅（悬空串 0 命中） |
| F-14 | M-13 S1 直调（D13） | S9 | 无 `diagnose()` 调用仍得有限 p；N=81 → None + `RuntimeWarning` | T045-13 | ✅（monkeypatch `diagnose` 抛错仍得 p；N=81 None + 告警） |
| F-15 | AET 语义披露（D14） | S9 | 模块 docstring 含 `abs(SR)` 与 `2005`；数值不变 | T045-14 / E-7 | ✅（docstring 两字面命中；E3-T08/09/10 数值不变） |
| F-16 | 默认关 + 版本（D15） | S9/S10 | 六开关全 False；八锚点 3.13.3；CHANGELOG 有条目 | T045-15 + grep | ✅（T045-15 绿；八锚点已改 3.13.3；CHANGELOG v3.13.3 在顶） |

---

## 3. 接口验收

| # | 面 | 步骤 | 契约 | 结果 |
|---|---|---|---|---|
| I-1 | `LewbelInternalIVChecker.get_diagnostics` | S9 | 新增 `estimable`；既有键（`threat_tau/beta_iv/sargan_j_df/iv_exogeneity_not_rejected/warning`）保留；`get_residual_threat()` 仍 ∈[0,1] | ✅（T045-4/5 绿；探针 `estimable_present` False→True；τ 0.3888 ∈[0,1]） |
| I-2 | `MissingTypeDiagnoser` 返回键 | S9 | `_detect_random_missing_pattern` 四键保留 + `df`/`p_value` 新增；`_missing_data_correlation` 三键保留 + `n_valid_pairs`；`_detect_missing_mechanism` + `mar_signal_undefined` | ✅（T045-2/3 绿：`df=79`/`p=0.4126`/`n_valid_pairs=0`/flag True） |
| I-3 | `RegularizedDOLSEstimator` | S9 | `_adf_test` 签名/返回 `(stat,p)` 不变；diagnostics + `adf_pvalue_method` | ✅（E-4 返回 `(0.0,1.0)`；method `mackinnon`/`insufficient_sample` 实测） |
| I-4 | S1 返回契约 | S9 | `_little_mcar_test_simplified` 仍 `float|None`；`little_mcar_pvalue/little_mcar_status` 键与取值域不变 | ✅（T045-13 / I-8：N=80 有限 p、N=81 None） |
| I-5 | `FinalValidator` 返回 | S9 | `condition_number` 所有分支存在（正常/1e10/rows≤cols→NaN）；其余键不变 | ✅（T045-6 正常 5992.999；E-5b 1e10 键在；E-5a except→NaN 符合契约） |
| I-6 | `EndogeneityThreatAssessor.assess` | S9 | 新增 `all_methods_unestimable`；`recommended_regularization` ∈ {none,mild,strong,unknown} | ✅（T045-11 `unknown`；V-10 三档 none/mild/strong 实测） |
| I-7 | 函数签名冻结 | S9 | `git diff` 无 def 签名行变更（11 生产文件） | ✅（`git diff --unified=0` 仅新增模块级 `_causal_fill`；无既有 def 行变更） |
| I-8 | P-043 Little 契约 | S9 | N>80 有缺失 → `statistic/p_value=NaN/df=0/is_mcar=False/patterns=实际` + `RuntimeWarning`；N≤80 逐位不变 | ✅（定向回归 `test_p043_little_contract.py` 9 例全绿；T045-13 N=81 告警） |

---

## 4. 不变式验收（DESIGN §4）

| # | 不变式 | 验证方法 | 结果 |
|---|---|---|---|
| V-1 | INV-1 默认开关全 False | T045-15 + `PipelineV2Config()` 直读 | ✅（六开关全 False） |
| V-2 | INV-2 P-043 契约不变 | 定向回归 `test_p043_little_contract.py` 全绿；N=81 五键 | ✅（定向 98 passed 含 P-043 9 例） |
| V-3 | INV-3 S1 只消费 Little p | T045-13（`diagnose` 禁用仍得 p）；S1 返回键不变 | ✅（`diagnose` 抛错仍得有限 p；N=81 None） |
| V-4 | INV-4 Lewbel τ 值域 | T045-5 τ=1.0；随机样本 τ ∈[0,1] | ✅（τ=1.0；探针好掩码 τ=0.3888） |
| V-5 | INV-5 有 controls 时 Sargan 可检验 | E3-T29 回归（`sargan_j_df>0`、p 有限） | ✅（E3-T29 绿；补测 df=2、p=4.41e-06 有限、estimable=True） |
| V-6 | INV-6 全 NaN 列不崩 | E6-T27 回归 → 填 0 | ✅（E6-T27 绿；`_causal_fill` 二段填 0.0） |
| V-7 | INV-7 缺失类型值域 | T045-2 断言 ∈{MCAR,MAR,MNAR} | ✅（T045-2 绿；tie → `MNAR`） |
| V-8 | INV-8 SVD/eigh 一致 | T045-9 `n_clipped_` 相等 + `allclose(rtol=1e-6,atol=1e-10)` | ✅（clipped 1==1；W allclose） |
| V-9 | INV-9 Andrews 默认读数 | T045-10 0.05/0.10 定值 | ✅（8.85 / 7.17 不变） |
| V-10 | INV-10 推荐三值保留 | 至少一可估计且权重>0 → none/mild/strong；构造三档回归 | ✅（τ=0.2/0.5/0.8 → none/mild/strong 实测） |
| V-11 | INV-11 无新依赖/新键加法 | `pyproject` diff 空；键清单逐项比对 | ✅（`pyproject` 仅 version 行；statsmodels 既有依赖） |

---

## 5. 错误处理验收

| # | 场景 | 触发方式 | 预期行为 | 结果 |
|---|---|---|---|---|
| E-1 | E6 全 NaN 列 | 桩估计器 + 全 NaN 列 | 不抛错，填 0.0 | ✅（E6-T27 绿；`_causal_fill` 二段填 0.0） |
| E-2 | Lewbel controls 形状不齐 | `(T*N+1, K)` | `ValueError`（消息含 z_flat/n_total/n_valid） | ✅（`out/p045_step9_manual.log`：`z_flat=2401, n_total=2400, n_valid=2400`） |
| E-3 | 零缺失随机模式 | 全 False mask | 早退 `score=0/is_random=False`（语义不变） | ✅（`{'score': 0, 'is_random_missing': False}`） |
| E-4 | ADF 样本不足 | `len(e)<5` | `(0.0,1.0)`，`adf_pvalue_method='insufficient_sample'` | ✅（`(0.0, 1.0)` + `insufficient_sample`） |
| E-5 | 条件数全特征值过小 | 构造 `eigvals<=1e-10` | `condition_number=1e10` + 告警 + 键存在 | ✅（E-5b 1e10 + 告警；E-5a 自然常数输入走 except→NaN，符合 I-5 契约） |
| E-6 | Sargan df=0 | just-identified | `iv_exogeneity_not_rejected=False`（不可检验≠不拒绝） | ✅（T045-5 `df=0` / False） |
| E-7 | AET 数值不变 | SR=-0.5 / +0.8 | τ=0.5 / 0.8（仅文档变更） | ✅（E3-T08/T09/T10 全绿；探针 −0.5→0.5、+0.8→0.8） |

---

## 6. 性能验收

| # | 指标 | 目标 | 实测 | 结果 |
|---|---|---|---|---|
| P-1 | S1 N=81 包装开销 | ≤5 ms（旧 71.5 ms） | **0.18 ms**（`out/p045_readings.json`） | ✅ |
| P-2 | 探针全量 | ≤15 s | **≈5.98 s**（14 段 elapsed 合计） | ✅ |
| P-3 | 无新增热点 | `controls=None` 早退快于旧；E6 expanding O(TN) | M-5 段 1.71 ms（含 controls=None 早退）；E6 expanding O(TN)（T045-8 4.38 ms） | ✅ |

---

## 7. 兼容性验收

| # | 面 | 步骤 | DoD | 结果 |
|---|---|---|---|---|
| K-1 | 全量回归 | S10 | 0 failed；passed ≥2444（2429+15）；skipped=36 | ✅（**2444 passed / 36 skipped / 0 failed**，1037.32 s，`out/p045_step9_full.log`；§1.9） |
| K-2 | 定向回归 | S9 | `test_endogeneity_check` / `test_endogeneity_estimators` / `test_p043_little_contract.py` / `test_td3_neutralizer_semantics.py` 全绿 | ✅（**98 passed in 4.01 s**，`out/p045_step9_directed.log`） |
| K-3 | 默认路径 | S9 | E3/E6/S1 关闭时读数逐位不变（opt-in 披露） | ✅（T045-15 六开关 False；E6-T11 / E3-T29 / T036 复跑全绿） |
| K-4 | 版本一致性 | S10 | 八锚点全 3.13.3；CHANGELOG 有条目 | ✅（8/8 实测 = 3.13.3；CHANGELOG L3 v3.13.3 条目；test_fix3 9 passed；§1.9） |
| K-5 | 既有统计口径 | S9 | E6-T11、E3-T29、T036-11/16 全绿 | ✅（补跑 **5 passed in 0.13 s**：+E6-T27） |

---

## 8. ADD 审计（Step 10）

| # | 维度 | 通过条件 | 结果 |
|---|---|---|---|
| A-1 | 断言恒真检查 | 无恒真断言；红态由 Step 9 日志实证（14F/1P） | ✅（14 条 FAILED 失败原因逐条缺陷特异；T045-15 红态即通过守护；§1.9） |
| A-2 | 单文件检查盲区 | 每项覆盖正常/边界/异常三分支（§5 七项） | ✅（§5 七项全闭环；E-5 双分支手工验证；§1.9） |
| A-3 | 设计独有约束 | INV-2 顺序、INV-5 Sargan、INV-8 SVD/eigh 有机械断言 | ✅（三不变式断言定位核验；§1.9） |
| A-4 | 阻断项覆盖 | 红日志、探针 after 读数、八锚点、默认关均有证据 | ✅（四类证据齐备；§1.9） |

---

## 9. 验收映射（PROGRESS P-045 ①~⑥）

| PROGRESS 验收 | 承接项 |
|---|---|
| ① 每项红→绿单测（IFE sign / MAR NaN / pseudo chi2 / Lewbel mask / condition number / bfill） | F-1 / F-2 / F-4 / F-5 / F-7 / F-8（+ F-3~F-16 全项） |
| ② before/after 诊断读数 + opt-in 默认不变披露 | F-1（5→1）、F-2（NaN→0）、F-4（2.2e-4→p）、F-6（τ/Sargan）、F-7（1→5993）、F-16（六开关 False）+ `out/p045_readings.json` |
| ③ M-9~M-13 与 AET 裁决 | F-10~F-15（修 5 项 + AET 文档化） |
| ④ 无调用方/死代码标注 + S1 只消费 Little p | F-8（M-7 注释 + docstring 标注）、F-7（M-6 docstring）、F-2/F-4（M-2/M-3 docstring 标注，Step 8 R-2 补）、F-13（M-12 docstring）、V-3（T045-13） |
| ⑤ 全量回归 0 新增失败 | K-1 |
| ⑥ 版本 patch + CHANGELOG | F-16 / K-4 |

---

## 10. 文档完整性

| 文档 | 存在 | 与实现一致 |
|---|---|---|
| RESEARCH.md | ✅ | ✅（v1.2 verified） |
| DESIGN.md | ✅ | ✅（v1.1 verified） |
| IMPLEMENTATION.md | ✅ | ✅（v1.1 verified） |
| CHECKLIST.md（本文件） | ✅ | ✅（v1.3 done；Step 8/9/10 已回填，60/60） |
| CHANGELOG / PROGRESS | ✅ | ✅（CHANGELOG v3.13.3 条目已落含全量数字；PROGRESS P-045 done） |

---

## 11. 验收结论

### 11.1 验收统计（Step 7 立项基线）

| 类别 | 总数 | 通过 | 失败 | 待办 |
|---|---|---|---|---|
| 文档一致性 | 6 | 6 | 0 | 0 |
| 功能 | 16 | 16 | 0 | 0 |
| 接口 | 8 | 8 | 0 | 0 |
| 不变式 | 11 | 11 | 0 | 0 |
| 错误处理 | 7 | 7 | 0 | 0 |
| 性能 | 3 | 3 | 0 | 0 |
| 兼容性 | 5 | 5 | 0 | 0 |
| ADD 审计 | 4 | 4 | 0 | 0 |
| **总计** | **60** | **60** | **0** | **0** |

> **统计口径（RULE-2）**：Step 7 立项时 60 项全部待办；Step 8 闭合 C-1~C-6；Step 9 闭合 F/I/V/E/P/K-2~K-3/K-5（48 项）；Step 10 闭合 K-1/K-4 + A-1~A-4（12 项）。§10 文档完整性为独立核对表，不计入统计。

### 11.2 验收决定

- [x] **Step 9 验收通过（54/60）**：F-1~F-16 / I-1~I-8 / V-1~V-11 / E-1~E-7 / P-1~P-3 / K-2~K-3/K-5 全过；K-1/K-4 与 A-1~A-4 留 Step 10 收口。
- [x] **最终验收：通过（60/60，2026-12-05）**——ADD 审计 4/4（1×P3 披露：T045-4 红态 fixture AttributeError，掩码红证据由探针承载）；K-1 全量 2444/36/0 精确命中；K-4 八锚点 8/8；默认开关零变更；版本 3.13.3 收口。遗留：无（P-046/P-047 为独立批次）。

### 11.3 签字

| 角色 | 签字 | 日期 |
|---|---|---|
| 立项者 | AI（DeepSeek-V4.1-Flash） | 2026-12-05 |
| Step 8 审查者 | AI（GLM-5.3-Flash，异构 pass） | 2026-12-05 |
| Step 9 实施者 | AI（DeepSeek-V4.1-Flash） | 2026-12-05 |
| Step 10 审计者 | AI（GLM-5.3-Flash，同批异构 PASS，4/4 + 1×P3 披露） | 2026-12-05 |

---

## 12. 后续行动

| 行动 | 责任人 | 期限 | 状态 |
|---|---|---|---|
| Step 7 CHECKLIST 立项（60 项） | AI（DeepSeek-V4.1-Flash） | 2026-12-05 | ✅ |
| Step 8 文档一致性异构复核 | AI（GLM-5.3-Flash） | 2026-12-05 | ✅（PASS_WITH_FIXES，4×P3 就地修复；R-1 DESIGN §2.16 补 F→D 映射 / R-2 三处无调用方标注承接 / R-3 C-3 节号 / R-4 G-3 措辞；CHECKLIST v1.1） |
| Step 9 TDD（T045-1~15；红 14F/1P → 绿 15P） | AI（用户已确认） | 2026-12-05 | ✅（红 14F/1P → 绿 **15 passed**；定向 **98 passed**；探针 after 复跑；54/60；§1.8） |
| Step 10 ADD 审计 + PROGRESS 收口 | AI（GLM-5.3-Flash，同批异构） | 2026-12-05 | ✅（**4/4、1×P3 披露**；K-1 2444/36/0、K-4 八锚点 8/8；**60/60 验收通过**；§1.9） |
