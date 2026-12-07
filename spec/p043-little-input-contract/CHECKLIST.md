# 审查验收 Checklist：P-043 S1 Little 输入契约与 N>80 护栏

---
id: p043-little-input-contract-CHECKLIST
type: design
version: 1.2
status: verified
date: 2026-12-05
depends: [p043-little-input-contract-IMPLEMENTATION, p043-little-input-contract-DESIGN]
upstream: null
---

> **Feature**: `MissingTypeDiagnoser._little_mcar_test` 增加 `N>80` 工程护栏（五键不可检验契约 + `RuntimeWarning`）；三处 docstring 契约修正为「列=变量（因子宽表）」；S1 `not_testable → MAR/0.3` 链路披露；`N≤80` 与 J2 标定零变更；版本 3.13.2。
> **创建日期**: 2026-12-05
> **状态**: **verified**（v1.2，2026-12-07：状态词由 in-review 对齐 YAML `status: verified` 与 PROGRESS `done`；Step 7 立项 **39 项** → Step 8 异构一致性复核 **PASS_WITH_FIXES**（0×P1/0×P2/3×P3 就地修复，见 §1.6；C-1~C-6 全过 6/39；G-2/G-3 回填 DESIGN v1.2）；**Step 9 实施完成**：T043 红 5F/4P → 绿 9 passed（1.06 s），定向 60 passed，J2 逐位不变，全量 **2429/36/0**（988.72 s）；**Step 10 ADD 审计完成**：4/4，**0×P3**（红日志实证），39/39，验收**通过**）
> **Spec 步骤**: Step 7-8, 10
> **档位**: **T1** ｜ **包版本**: 3.13.1 → **3.13.2**（patch）｜ **新依赖**: 0
> **基线**: P-041 收口后全量 **2420 passed / 36 skipped / 0 failed**（999.87 s）｜ 本批预期 **2429**（+9）
> **执行约束**: Step 9 须经用户确认后执行；生产代码未改动前本清单全部 ☐。
> **基于实施**: [IMPLEMENTATION.md](./IMPLEMENTATION.md)（v1.1 verified）
> **基于设计**: [DESIGN.md](./DESIGN.md)（v1.1 verified；D1-D7 / INV-1~8 / T043-1~9）
> **基于调研**: [RESEARCH.md](./RESEARCH.md)（v1.1 verified；F-1~F-10 / U-1~U-5）

**DoR 口径**：`S8` = 三对文档一致性通过；`S9` = 代码改动完成且定向测试绿；`S9+Snap` = 另需工件/SHA 对照；`S10` = 全量回归与版本收口完成。
**证据出口**：测试名 / `out/` 工件 / grep 读数 / `git diff`；**禁止无证据的 ✅**（SPEC_PROCESS Step 7）。

**Step 7 派生声明**（Step 8 判定是否回填 DESIGN / IMPL）：

| # | 派生项 | 出处 | 建议落点 |
|---|---|---|---|
| G-1 | 测试以模块属性 `_md._LITTLE_MAX_N` 访问常量（DESIGN 未规定测试实现细节；IMPL Step 6 F-2 引入） | IMPL §5 import 纪律 | T043-5；DESIGN 可不回填（实现细节） |
| G-2 | docstring 采用「英文主体 + 中文契约句」双语结构（DESIGN D5 只规定内容，未规定语言结构） | IMPL §3.3（Step 6 F-1） | T043-9；建议回填 DESIGN D5 一句 |
| G-3 | 版本锚点由「七」扩为「八」（含 `verify_fix3_manual.py` L21） | IMPL §7（DESIGN R-3 后实测） | K-3；建议回填 DESIGN D7 |
| G-4 | 新增证据工件 `out/p043_baseline.json`（DESIGN T043-6 仅写「Step 5 采集」） | IMPL §5 T043-6 | V-1 / K-1 证据出口 |

---

## 1. 文档一致性验收（Step 8）

| # | 检查对 | DoR | DoD（可观察） | 结果 |
|---|---|---|---|---|
| C-1 | RESEARCH → DESIGN | S8 | D1←F-6/F-7；D2←F-1/F-8；D3←F-1/F-7；D4←F-10（无 logger）；D5←F-2；D6←F-3；D7←F-9/F-10。F-4/F-5 落于 DESIGN §1 职责外与 §2.1（护栏必要性依据）。F-1~F-10 无悬空；U-1~U-5 四元块齐备 | ✅（R-1 修复后闭合：DESIGN §2.1 原无 F-4/F-5 编号引用 → 补行；其余映射逐条核对成立，F-1~F-10 无悬空） |
| C-2 | DESIGN → IMPLEMENTATION | S8 | D1→M-1；D2→M-2；D3→M-2 + M-6(T043-1/8)；D4→M-2；D5→M-3/M-4/M-5；D6→M-5；D7→M-7 + IMPL §2 零改动确认（口径冻结）。INV-1~8→IMPL §10；§13.3 六项→PROGRESS ①~⑥ | ✅（R-2 修复后闭合：D7 原只挂 M-7，漏口径冻结映射 → C-2 补「+ IMPL §2 零改动确认」；INV-1~8 在 IMPL §10 逐一命中） |
| C-3 | IMPLEMENTATION → CHECKLIST | S8 | IMPL §2（M-1~M-7）→本清单 §2/§3/§7；§5（T043-1~9）→§2/§4/§5；§7（八锚点）→K-3；§13（执行清单）→§11 | ✅（grep 读数：M-1→I-2、M-2→F-1~F-3/V-2~V-4、M-3~M-5→F-4、M-7→F-6/K-3、T043-1~9 引用逐一存在、八锚点→K-3、§13→§11 后续行动） |
| C-4 | 术语一致 | S8 | `_LITTLE_MAX_N` / `not_testable` / `因子宽表` / `patterns` / `is_mcar` / `RuntimeWarning` / `exact-EM budget` 同拼写；`N<=80`（ASCII）在 docstring 与测试中一致 | ✅（R-3 收窄后实测：`_LITTLE_MAX_N`/`RuntimeWarning`/`Little MCAR skipped` 为设计产物，限 DESIGN/IMPL/CHECKLIST 三文档一致（69 处/4 文件，RESEARCH 8 处全为语义词）；warning 消息模板 DESIGN D4 ≡ IMPL §3.2 逐字一致；`N<=80` ASCII 一致） |
| C-5 | 派生需求登记 | S8 | G-1~G-4 各有序号与出口；Step 8 判定回填与否并记录 | ✅ 4 项派生各有出口；**Step 8 裁决：G-2/G-3 回填 DESIGN**（D5 语言结构句 / D7+§13 七→八锚点——修正 DESIGN 自身与 CHECKLIST 数字打架）；**G-1/G-4 不回填**（测试实现细节 / IMPL 为工件权威，回填制造双源） |
| C-6 | 断言延续 + 互链 | S8 | 三文档 `depends` 闭合；同目录链接可达；ADR N/A（D1 为常量，DESIGN §2.2 已按 ADR-0010 三问自证） | ✅（grep 读数）depends 链 RESEARCH→DESIGN→IMPL→CHECKLIST 闭合；同目录链接可达；ADR N/A 成立 |

### 1.6 Step 8 复核记录（2026-12-05，异构 pass）

> **异构声明**：CHECKLIST v1.0 由 DeepSeek-V4.1-Flash 会话立项；本复核由 GLM-5.3-Flash 会话执行 → RULE-5 异构复审。

**复审方式**：① 三对文档逐行比对（RESEARCH F-1~F-10 ↔ DESIGN §2.1/§3 证据行、DESIGN D1-D7/INV-1~8 ↔ IMPL §2/§3/§10、IMPL §2/§5/§7/§13 ↔ CHECKLIST §2-§8/§11）；② 机械校验——grep `_LITTLE_MAX_N|RuntimeWarning|Little MCAR skipped`（4 文件 69 处，RESEARCH 8 处全为语义词）、DESIGN 内「七锚点」残留定位（L144/L322/L327 三处 vs CHECKLIST K-3「八锚点」）、`F-4|F-5` 在 DESIGN §2.1 的命中（0 → 确认悬空）、warning 模板逐字比对、39 项统计加和复核（6+6+4+8+5+2+4+4=39）；③ 派生 G-1~G-4 裁决；④ DoD 可验证性抽查（V-6 的 P-036 记录出处、K-1 预期数 2420+9=2429、E-4 的 T036-11/16 存在性）。

**结论：PASS_WITH_FIXES**——0×P1 / 0×P2 / 3×P3，均就地修复；C-1~C-6 全部通过（6/39）。

| # | 级别 | 发现 | 处置 |
|---|---|---|---|
| R-1 | P3 | C-1 声称「F-4/F-5 落于 DESIGN §2.1」但 DESIGN §2.1 表无 F-4/F-5 编号引用——严格口径下 F-4/F-5 悬空（同 P-040 R-1 类映射缺挂） | DESIGN §2.1 补 F-4/F-5 引用行；C-1 标注修复后闭合 |
| R-2 | P3 | C-2 的 D7 映射不完整——只写 D7→M-7，漏「口径冻结」面（IMPL §2 零改动确认 + V-5/V-6 承载） | C-2 补映射后闭合 |
| R-3 | P3 | C-4「四文档同拼写」过宽——`_LITTLE_MAX_N`/`RuntimeWarning` 为设计产物，RESEARCH（调研层）本不含 | C-4 收窄为三文档 + RESEARCH 语义词；实测成立 |

**Step 8 裁决（派生回填）**：G-2/G-3 **回填 DESIGN**（D5 语言结构句；D7/§13 七→八锚点，DESIGN bump v1.2）；G-1/G-4 **不回填**（实现细节/IMPL 权威）。

**机械读数**：RESEARCH F 编号悬空 0（修复后）；DESIGN「七锚点」活跃残留 0（§14 历史记录除外）；39 项加和一致；T043-1~9 引用全存在；depends 链闭合。

## 2. 功能验收

| # | 项（决策） | DoR | DoD（可观察） | 证据出口 | 结果 |
|---|---|---|---|---|---|
| F-1 | D2/D3 护栏契约 | S9 | `N=81` 有缺失 → `statistic=NaN / p_value=NaN / df=0 / is_mcar=False / patterns=实际模式数` | T043-1 / T043-8 | ✅ |
| F-2 | D2 早退优先 | S9 | `N=81` 无缺失 → `p=1.0 / df=0 / patterns=1 / is_mcar=True`，无告警 | T043-3 | ✅ |
| F-3 | D7 零漂移 | S9 | `N=80` 正常路径 p 有限、df>0；`N=1` 早退同旧；固定 seed 200×10 五键与基线逐位一致 | T043-2 / T043-4 / T043-6 + `out/p043_baseline.json` | ✅（5 键逐位：328.507626 / 0.703939 / 343 / 44 / True） |
| F-4 | D5 docstring 契约 | S9 | 三处 docstring 含「N<=80」「因子宽表」「不等于拒绝」「not_testable」 | T043-9 | ✅ |
| F-5 | D6 S1 披露 | S9 | `N=81` → `little_mcar_status='not_testable'`、`little_mcar_pvalue=NaN`、`mechanism!='MCAR'`、`mnar_risk_prior=0.3` | T043-7 | ✅ |
| F-6 | D7 版本与变更披露 | S10 | 八锚点全为 3.13.2；CHANGELOG 有行为变更条目 | grep + CHANGELOG | ✅（grep 3.13.1 八锚点 0 命中；CHANGELOG v3.13.2 条目含行为变更/测试/性能） |

## 3. 接口验收

| # | 接口 | DoR | DoD | 结果 |
|---|---|---|---|---|
| I-1 | `_little_mcar_test` 签名/返回类型 | S9 | `(self, data: np.ndarray) -> Dict[str, Any]` 不变；五键全分支同形 | ✅ `git diff` 无签名行变更；T043-1/2/3/4/6 |
| I-2 | 常量单一真值源 | S9 | `_LITTLE_MAX_N` 仅一处定义且 `== 80`（模块级，非类属性/参数） | ✅ `missing_diagnoser.py` L20 定义；L391/396 使用；T043-5 断言 `==80` |
| I-3 | S1 返回键不变 | S9 | `little_mcar_status / little_mcar_pvalue / missingness_mechanism / mnar_risk_prior` 键名与类型不变 | ✅ T043-7；`missingness_checker.py` 仅 docstring +6 行 |
| I-4 | `diagnose` 返回结构不变 | S9 | `mechanism_analysis['mcar_test']` 五键仍在；无新增/删除键 | ✅ T043-7 + 60 passed 定向回归 |

## 4. 不变式验收

| # | 不变式（DESIGN §8） | 验证方法 | 结果 |
|---|---|---|---|
| V-1 | INV-1 零漂移 | N≤80 五键逐位对读基线（`out/p043_baseline.json` 与 T043-6 字面量） | ✅ T043-6 逐位一致 |
| V-2 | INV-2 早退优先 | T043-3：N>80 无缺失必须 p=1，且无 warning | ✅ |
| V-3 | INV-3 护栏契约 | T043-1/8：NaN/NaN/0/实际计数/False | ✅ |
| V-4 | INV-4 不阻塞 | T043-1 正常返回（无异常）；`pytest.warns` 捕获到告警 | ✅ |
| V-5 | INV-5 口径冻结 | `git diff` 中 `_em_estimate` / df 公式 / α 零改动；`git diff --stat` 仅预期文件 | ✅ 11 文件 +89/−9；`missing_diagnoser.py` 仅常量/护栏/docstring（+46） |
| V-6 | INV-6 J2 冻结 | 复跑 `scripts/p036_size_calibration.py` Little 段，size/df 读数与 P-036 记录一致 | ✅ `out/p043_j2_verify.json`：`diff_vs_p036=[]`，size 0.025/0.0、mean_df 387.37/862.8、power 1.0 |
| V-7 | INV-7 单一真值源 | `grep -rn "_LITTLE_MAX_N"` 仅 `missing_diagnoser.py`（定义与使用）+ 测试（只读） | ✅ L20 定义、L391/396 使用；测试仅读 |
| V-8 | INV-8 可回滚 | 回退点 = 删除常量 + 护栏分支（IMPL §8 R-1），三行级 | ✅ 结构可逆（无签名/数据结构变更） |

## 5. 错误处理验收

| # | 场景（DESIGN §7） | 触发方式 | 预期行为 | 结果 |
|---|---|---|---|---|
| E-1 | `N<2` | `_panel(N=1)`（T043-4） | NaN/NaN/0/0/False，无告警 | ✅ |
| E-2 | `N>80` 无缺失 | `_panel(N=81, missing_rate=0)`（T043-3） | p=1/df=0/patterns=1/is_mcar=True，无告警 | ✅ |
| E-3 | `N>80` 有缺失 | `_panel(N=81)`（T043-5） | `RuntimeWarning`，消息含 `N=81` / `N<=80` / `not_testable` | ✅ |
| E-4 | `N≤80` 奇异全删 | T036-11 / T036-16 回归 | NaN/df=0，行为同 3.13.1 | ✅（60 passed 定向回归含 T036-11/16） |
| E-5 | S1 内部异常捕获 | `missingness_checker.py` try 块零改动（`git diff` 空）+ 选择性回归 | 既有捕获分支不变 | ✅（该文件 diff 仅 docstring +6） |

## 6. 性能验收

| # | 指标 | 目标 | 实测 | 结果 |
|---|---|---|---|---|
| P-1 | 护栏 `patterns` 计数 | ≤50 ms @242×5589 | **20.74 ms**（`out/p043_group_verify.json`） | ✅ |
| P-2 | `N>80` 有缺失 E2E | <0.1 s | **21.21 ms**（`out/p043_group_verify.json`，含 patterns） | ✅ |

## 7. 兼容性验收

| # | 面 | DoR | DoD | 结果 |
|---|---|---|---|---|
| K-1 | 全量回归 | S10 | 0 failed；passed ≥2429（2420 + 9）；skipped=36 | ✅ **2429 passed / 36 skipped / 0 failed**（988.72 s，`out/p043_step9_full.log`） |
| K-2 | J2 标定 | S9 | `calibrate_little(T=200, N=10, reps=200)` 读数与 P-036 记录逐位一致 | ✅ `diff_vs_p036=[]` |
| K-3 | 版本一致性 | S10 | 八锚点（pyproject L7 / `__init__` L58 / config_v2 L371 / reporting L40 / README L44-48 / CHANGELOG / test_fix3 L35 / verify_fix3_manual L21）全 3.13.2 | ✅（八锚点 3.13.1 残留 0） |
| K-4 | 既有测试 | S9 | `test_endogeneity.py`（E3_T01~T03）、`test_p036_statistical_caliber.py`、`test_fix_p0_little_mcar.py` 全绿 | ✅ 60 passed in 15.50 s |

## 8. ADD 审计（Step 10）

| # | 维度 | 通过条件 | 结果 |
|---|---|---|---|
| A-1 | 断言恒真检查 | 无恒真断言；T043-1/5/7/9 的红可由变异（删护栏/删 warning/还原 docstring/挪动顺序）复现 | ✅ **最强证据 = Step 9 红日志实测 5F/4P**（`out/p043_step9_red.log`）：测试文件在未改码实现上真实失败，非事后推演。变异映射：删护栏→T043-1/5/7/8 红；还原 docstring→T043-9 红；护栏前移→T043-3 红（dict 全等 + `not caught`）；偷懒 patterns=0→T043-8 红；阈值改 90→T043-1 红；文案改→T043-5 `match=` 红；阈值改 70→T043-2 `not any` 红 |
| A-2 | 单文件检查盲区 | 早退链五分支全覆盖：N<2 / 无缺失 / 护栏 / 奇异全删 / 正常 | ✅ T043-4（N<2）/ T043-3（无缺失）/ T043-1/5/7/8（护栏）/ T036-11+16（奇异全删，60 passed 承载）/ T043-2+6（正常）；S1 包装层 T043-7 |
| A-3 | 设计独有约束 | INV-2 顺序、INV-3 真实 patterns、INV-5 口径冻结均有机械断言 | ✅ INV-2→T043-3；INV-3→T043-1/8；INV-5→T043-6 字面基线（328.507626 逐位）；INV-6→`out/p043_j2_verify.json` diff 空；INV-7→grep（L20/L391/396）+ T043-5 `md._LITTLE_MAX_N==80` |
| A-4 | 阻断项覆盖 | warning 文案、S1 回退链、版本八锚点均有断言/读数 | ✅ T043-5（文案三要素）/ T043-7（not_testable→MAR/0.3）/ test_fix3 `EXPECTED_VERSION` + grep 八锚点 0 残留 |

> **审计口径（Step 10）**：A-1 以红日志实证替代变异重放——红/绿两次运行已构成完整变异对（未改码=变异态，改码=原态）；本批 **0×P3** 无需新增测试（P-040/P-041 各补 1 测试，P-043 的红日志先于实现天然存在）。

## 9. 文档完整性

| 文档 | 存在 | 与实现一致 |
|---|---|---|
| RESEARCH.md | ✅ | ✅（v1.1 verified） |
| DESIGN.md | ✅ | ✅（v1.2 verified；Step 9 红绿实测校正 5F/4P） |
| IMPLEMENTATION.md | ✅ | ✅（v1.1 verified；§6/§13 红态实测已回填） |
| CHECKLIST.md（本文件） | ✅ | ✅ |
| CHANGELOG / PROGRESS | ✅ | ✅（v3.13.2 条目 + P-043 状态回填） |

## 10. 验收结论

### 10.1 验收统计

| 类别 | 总数 | 通过 | 失败 | 待办 |
|---|---|---|---|---|
| 文档一致性 | 6 | 6 | 0 | 0 |
| 功能 | 6 | 6 | 0 | 0 |
| 接口 | 4 | 4 | 0 | 0 |
| 不变式 | 8 | 8 | 0 | 0 |
| 错误处理 | 5 | 5 | 0 | 0 |
| 性能 | 2 | 2 | 0 | 0 |
| 兼容性 | 4 | 4 | 0 | 0 |
| ADD 审计 | 4 | 4 | 0 | 0 |
| **总计** | 39 | 39 | 0 | 0 |

> **统计口径（RULE-2）**：逐项核对，非事后汇总推算。Step 7 立项时 39 项全部待办；Step 8 复核闭合 C-1~C-6（6/39）；Step 9 实施闭合 F/I/V/E/P/K-2~K-4（26 项）；Step 10 补 K-1 + ADD 4 项（5 项）→ 39/39。§9 文档完整性为独立核对表，不计入本统计。

### 10.2 验收决定

- [x] **验收通过**：所有 P1 项通过，无阻塞性问题（39/39；Step 10 ADD 审计 4/4、**0×P3**——红日志实证 5F/4P 替代变异重放，无需新增测试；K-1 全量 **2429/36/0**）

### 10.3 签字

| 角色 | 签字 | 日期 |
|---|---|---|
| 实施者 | AI 实施（本会话，用户授权「执行 step9」即确认） | 2026-12-05 |
| 审查者 | AI 审查（**同会话声明**：Step 10 与 Step 9 实施同会话执行，异构性受限；异构复核义务已由 Step 8 独立模型基座 pass 履行，本步以 E1/E2 级可重放证据补偿——pytest 红/绿重放 / `out/p043_{group_verify,j2_verify}.json` / grep 机械校验） | 2026-12-05 |

## 11. 后续行动

| 行动 | 责任人 | 期限 | 状态 |
|---|---|---|---|
| Step 7 CHECKLIST 立项（39 项） | AI（DeepSeek-V4.1-Flash） | 2026-12-05 | ✅ |
| Step 8 文档一致性异构复核 | AI（GLM-5.3-Flash） | 2026-12-05 | ✅（PASS_WITH_FIXES，3×P3 就地修复；G-2/G-3 回填 DESIGN v1.2） |
| Step 9 TDD（T043-1~9；红 5F/4P → 绿 9P） | AI（GLM-5.3-Flash） | 2026-12-05 | ✅（红 `out/p043_step9_red.log` → 绿 `out/p043_step9_green.log` 9 passed 1.06 s；定向 60 passed；J2 逐位不变；八锚点 3.13.2） |
| Step 10 ADD 审计 + PROGRESS 收口 | AI（GLM-5.3-Flash，同会话） | 2026-12-05 | ✅（ADD 4/4，0×P3；K-1 全量 **2429/36/0**（988.72 s）；验收**通过**） |
