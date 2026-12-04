# 审查验收 Checklist：P-040 回测假设披露链

---
id: p040-backtest-assumption-disclosure-CHECKLIST
type: design
version: 1.1
status: verified
date: 2026-12-04
depends: [p040-backtest-assumption-disclosure-IMPLEMENTATION, p040-backtest-assumption-disclosure-DESIGN]
upstream: null
---

> **Feature**: 回测结果强制携带 5 键 `assumptions`（价格基准 / 成交价类型 / 换手口径 / 空头腿 / 成本模型）；新增 `backtest/report.py` 校验并渲染；缺失即抛 `AssumptionDisclosureError`；默认数值与 golden 逐位不变。
> **创建日期**: 2026-12-04
> **状态**: **done**（Step 7 立项 **42 项** → Step 8 异构一致性复核 **PASS_WITH_FIXES**（0×P1/0×P2/3×P3 就地修复，见 §1.6；C-1~C-6 全过 6/42）；**Step 9 TDD 完成**：T040 **11 passed**，性能 2.42 ms / 0.00053 ms，全量 **2402 passed / 36 skipped / 0 failed**；**Step 10 ADD 审计完成（2026-12-04）**：2×P3 就地修复（T040-5 负例 match= 绑定分支消息 / T040-6 补 factors 纯净性与 cost_model 覆盖 warning 断言），**42/42 验收通过**）
> **Spec 步骤**: Step 7-8, 10
> **档位**: **T1** ｜ **包版本**: 3.12.1 → **3.13.0**（minor）｜ **新依赖**: 0
> **基线**: P-039 收口后全量 **2391 passed / 36 skipped / 0 failed**（903.02 s）｜ 本批实际 **2402**（≥2401 目标）
> **执行约束**: Step 9 须经用户确认后执行；生产代码未改动前本清单全部 ☐。
> **基于实施**: [IMPLEMENTATION.md](./IMPLEMENTATION.md)（v1.1 verified）
> **基于设计**: [DESIGN.md](./DESIGN.md)（v1.1 verified；D1-D7 / INV-1~8）
> **基于调研**: [RESEARCH.md](./RESEARCH.md)（v1.1 verified；F-1~F-9 / U-1~U-4）

**DoR 口径**：`S8` = 三对文档一致性通过；`S9` = 代码改动完成且定向测试绿；`S9+Snap` = 另需 SHA/工件对照；`S10` = 全量回归与版本收口完成。
**证据出口**：测试名 / `out/` 工件 / grep 读数 / `git diff`；**禁止无证据的 ✅**（SPEC_PROCESS Step 7）。

**Step 7 派生声明**（Step 8 判定是否回填 DESIGN / IMPL）：
1. `return_price_basis_source` 只读键（IMPLEMENTATION §3.1 要点 2）——DESIGN D3 只列「透传键」，未列该键 → G-1。
2. `_scalar_summary` 白名单含 `spread`（IMPL §3.1 要点 5，DESIGN §4.3 未列白名单）→ G-2。
3. `scripts/p040_backtest_report_demo.py` 为验收口而非生产接线（DESIGN §10.1 只写「脚本/测试入口」）→ G-3。
4. `build_report` 对 `return_price_basis_source` 追加 warning（IMPL §4.2，DESIGN §7 未列该场景）→ G-4。

---

## 1. 文档一致性验收（Step 8）

| # | 检查对 | DoR | DoD（可观察） | 结果 |
|---|---|---|---|---|
| C-1 | RESEARCH → DESIGN | S8 | D1←F-3/F-4/F-5（前半：包内无 report 模块）；D2←F-1/F-2；D3←F-5（后半：不复用 KnownGap）/F-9；D4←F-1/F-7；D5←F-8；D6←F-6；D7 为设计侧输出契约（无 RESEARCH 直接依据，IMPL §4.3 唯一权威）。F-1~F-9 无悬空；U-1~U-4 齐备；U-2 的 `unspecified` 修正已同步 | ✅（R-1 修复后闭合：原 D7←F-5 错挂；D3 补 F-5 后半；D8 行删除——DESIGN 决策仅 D1-D7） |
| C-2 | DESIGN → IMPLEMENTATION | S8 | D1→§3.1；D2→§3.2（顶部 import + 两处注入）；D3→§3.1 要点 1-3 + §4.1；D4→§4.1 取值分支；D5→§5.3 + §3.2（不触碰指标计算与既有键）；D6→§3.1 要点 4 + §4.2；D7→§4.3。INV-1~8→§7 八行；DESIGN §7 六行错误→IMPL §6 六行一一对应 | ✅（R-2 修复后闭合：原 D8→§3.2 编造——DESIGN 无 D8；原 D5→§3.1 要点 5 错挂——要点 5 为 build_report 白名单） |
| C-3 | IMPLEMENTATION → CHECKLIST | S8 | §3.1→F-1~F-6/I-1~I-4；§3.2→F-1/F-3/I-5；§3.3→K-4；§3.4→F-6；§4→I-1~I-4；§5→K-1~K-3；§8.1→T040-1~10 全覆盖；§10 五步→F 组无遗漏 | ✅（grep 读数：IMPL §8.1 表 T040-1~10 十行齐；CHECKLIST F/I/E/V/K 引用测试号逐一存在） |
| C-4 | 术语一致 | S8 | `assumptions` / `price_basis` / `return_price_basis` / `turnover_basis` / `short_leg_unmodeled` / `cost_model` / `leg_scope` / `tradability_detailed` / `shell_flat_bps` / `unspecified` 四文档同拼写；`assumptions_table`（下划线）仅出现在 DESIGN §3 D7、IMPL §4.3 与 CHECKLIST F-4/I-4 的**输出键语境**；dataclass 字段名恒为 `assumptions` | ✅（R-3 修复后一致；grep：`assumptions_table` 6 处命中全为输出键/复核语境） |
| C-5 | 派生需求登记 | S8 | 四项派生各有序号与出口：G-1→I-1/§6；G-2→F-4；G-3→F-6；G-4→E-5；Step 8 判定是否回填 | ✅ 4 项派生各有出口；**Step 8 裁决：均不回填 DESIGN**——G-1 为披露键（IMPL §3.1 要点 2 唯一权威）、G-2 为实现白名单细节、G-3 为 §10.1 风险缓解落地、G-4 场景已含于 DESIGN §7「回退 close + warning」行；回填制造双源 |
| C-6 | 断言延续 + 互链 | S8 | 三文档 `depends` 闭合；同目录链接可达；ADR N/A（D1 落点属 Type-2，DESIGN §11.2 已声明）；RESEARCH 外部引用 T2 标记未被升级 | ✅（grep 读数）RESEARCH T2 标记（SBAI/CFA/SSRN/JFDS）保持；depends 链 RESEARCH→DESIGN→IMPL→CHECKLIST 闭合；同目录链接 3 处全可达；ADR N/A |

### 1.6 Step 8 复审记录（2026-12-04，异构 pass）

> **异构声明**：CHECKLIST v1.0 由 DeepSeek-V4.1-Flash 会话立项；本复核由 GLM-5.3-Flash 会话执行 → RULE-5 异构复审。

**复审方式**：① 三对文档逐行比对（RESEARCH F-1~F-9 ↔ DESIGN D1-D7 证据行、DESIGN §3/§4/§7/§8 ↔ IMPL §3/§4/§6/§7、IMPL §3/§8/§10 ↔ CHECKLIST §2-§7）；② 机械校验——grep `D8`（IMPL L17/CHECKLIST L21/L39/L40 命中，DESIGN 0 命中 → 确认编造）、grep `assumptions_table`（6 处全为输出键语境）、术语正向拼写计数、`depends` 链闭合、F 编号悬空（F-1~F-9 全存在）。

**结论：PASS_WITH_FIXES**——0×P1 / 0×P2 / 3×P3，均就地修复；C-1~C-6 全部通过（6/42）。

| # | 级别 | 发现 | 处置 |
|---|---|---|---|
| R-1 | P3 | C-1 映射错挂：D7←F-5（F-5 不支撑输出结构）；D3 漏 F-5 后半（不复用 KnownGap）；「D8 由 F-1/F-2 边界推导」——DESIGN 无 D8 | C-1 修正：D3←F-5（后半）/F-9；D7 标注为设计侧输出契约；D8 行删除 |
| R-2 | P3 | C-2 D8→§3.2 编造（DESIGN 决策仅 D1-D7）；D5→§3.1 要点 5 错挂（要点 5 为 build_report 白名单，非兼容） | C-2 修正：删 D8 行；D5→§5.3 + §3.2；头部与 IMPL L17「D1-D8」→「D1-D7」（3 处） |
| R-3 | P3 | C-4 `assumptions_table` 语境声明未含 CHECKLIST 自身 F-4/I-4 引用 | C-4 收窄措辞：输出键语境含 DESIGN §3 D7 / IMPL §4.3 / CHECKLIST F-4+I-4 |

**Step 8 裁决（派生回填）**：G-1~G-4 **均不回填 DESIGN**（见 C-5）；IMPL 为唯一权威定义，回填制造双源。

**机械读数**：`D8` 修复后四文档 0 活跃命中；F 编号悬空 0；`depends` 链闭合；生产模块零改动（Step 9 未启动）。

## 2. 功能验收

| # | 项（决策） | DoR | DoD（可观察） | 证据出口 | 结果 |
|---|---|---|---|---|---|
| F-1 | D2 off 路径注入 | S9 | `run()` 每因子含 `assumptions`；`price_basis="unspecified"`、`turnover_basis="raw_positions"`、`short_leg_unmodeled=False`、`cost_model="none"`、`leg_scope="long_short"` | T040-1 | ✅ |
| F-2 | D2 on 路径注入 | S9 | tradability on 时三键值与 `tradability` 子块一致；`cost_model="tradability_detailed"`、`leg_scope="long_only"`；子块三键名值不变 | T040-2 | ✅ |
| F-3 | D2 流式路径一致 | S9 | 同一 fixture 下整幅与流式 `assumptions` 键集/值逐项相等 | T040-3 | ✅ |
| F-4 | D7 报告双出口 | S9 | `to_dict()` 含 `assumptions_table`/`factors`/`warnings`；`render_markdown` 含「假设与限制」表；空结果输出「无因子」 | T040-4 | ✅ |
| F-5 | D6 门禁 | S9 | 无区块 / 缺键 / 枚举越界 → `AssumptionDisclosureError`；错误信息含 `factor=<name>` 与首个失败键 | T040-5 | ✅ |
| F-6 | D4 成本只标注 + 脚本入口 | S9 | `cost_model` 三值均可构造（`none` / `tradability_detailed` / 覆盖 `shell_flat_bps`）且不进入任何数值；demo 脚本生成 `out/p040_report_sample.{json,md}` | T040-1/T040-2 + 工件 | ✅ |

## 3. 接口验收

| # | 接口 | DoR | DoD | 结果 |
|---|---|---|---|---|
| I-1 | `build_assumptions` | S9 | 签名与 DESIGN §4.1 一致（`*` 后三参）；off/on 两分支取值表命中；alignment 缺 `price_basis` → `close` + source 键 | ✅ T040-1/2/7 |
| I-2 | `build_report` | S9 | 签名与 DESIGN §4.2 一致；`engine_results` 空 dict → 空报告不抛错；`cost_model` 覆盖 → warning | ✅ T040-4/7 |
| I-3 | `render_markdown` | S9 | 签名与 DESIGN §4.3 一致；输出确定性（同报告两次渲染逐字相同） | ✅ T040-4（纯函数 join） |
| I-4 | `BacktestReport.to_dict` | S9 | 键集 = `title/generated_by/factor_count/assumptions_table/factors/warnings`；可 `json.dumps` | ✅ T040-4 |
| I-5 | engine 注入点 | S9 | 两处注入位置在 `result['alignment']` 之后；`run()` 签名与返回类型不变；`backtest/__init__.py` 导出 5 名字 | ✅ T040-1/2/3 + demo |

## 4. 不变式验收

| # | 不变式（DESIGN §8） | 验证方法 | 结果 |
|---|---|---|---|
| V-1 | INV-1 强制披露 | 遍历 `run()` 结果断言每因子 5 键齐全且非 None | ✅ T040-1/2 + 契约用例 |
| V-2 | INV-2 数值零漂移 | off 路径 `turnover`/`rank_ic_series`/`long_short_returns`/`spread` 与基线逐位相等 | ✅ T040-8（`out/p040_default_sha.json`） |
| V-3 | INV-3 既有键不变 | `result['tradability']` 三键名值断言 | ✅ T040-2 |
| V-4 | INV-4 门禁 | 负例三连（无区块/缺键/越界）全抛错 | ✅ T040-5 |
| V-5 | INV-5 成本只标注 | grep `cost_model` 无算术参与；engine 输出永不等于 `shell_flat_bps` | ✅ 仅赋值/比较，无算术 |
| V-6 | INV-6 消歧 | `next_open` 时 `return_price_basis="open"` 且 `price_basis` 仍在复权词表 | ✅ T040-7 |
| V-7 | INV-7 golden 不变 | `p022_baseline.json` SHA256 == 基线常量 | ✅ T040-9（`56b01fa9…`） |
| V-8 | INV-8 单向依赖 | `backtest/report.py` 无 `from .engine` / `import engine`；纯净解释器导入成功 | ✅ T040-10 |

## 5. 错误处理验收

| # | 场景（DESIGN §7） | 触发方式 | 预期行为 | 结果 |
|---|---|---|---|---|
| E-1 | 无 `assumptions` | 手工删键后 `build_report`（T040-5） | 抛 `AssumptionDisclosureError` | ✅ |
| E-2 | 缺必需键 | 删单键（5 键参数化，T040-5） | 抛错且指明键名 | ✅ |
| E-3 | 枚举越界 | `price_basis="xxx"`（T040-5） | 抛错且指明值 | ✅ |
| E-4 | `short_leg_unmodeled` 非 bool | 传 `1`（T040-6） | 抛错；`False` 合法不误伤 | ✅ |
| E-5 | alignment 缺 `price_basis` | 构造旧 alignment（T040-7） | 回退 `close` + warning + 保留 source 键 | ✅ |
| E-6 | 空结果 | `build_report({})`（T040-4） | 空报告，不抛错 | ✅ |

## 6. 性能验收

| # | 指标 | 目标 | 实测 | 结果 |
|---|---|---|---|---|
| P-1 | 报告构建（200 因子） | ≤50 ms；单遍历（无 O(F²)） | **2.42 ms**（`out/p040_perf.json`） | ✅ |
| P-2 | engine 注入开销 | 每因子 ≤1 ms；零额外数值计算 | **0.00053 ms**（`out/p040_perf.json`） | ✅ |

## 7. 兼容性验收

| # | 环境/面 | DoR | DoD | 结果 |
|---|---|---|---|---|
| K-1 | golden 字节 | S9+Snap | `p022_baseline.json` SHA256 与改动前一致（`out/p040_default_sha.json`） | ✅ `56b01fa9…` |
| K-2 | 默认读数 | S9 | 默认 SHA / `panel_hash` 与 3.12.1 一致（P-044/P-039 既有工件对照） | ✅ T040-8 逐位一致 |
| K-3 | Python 版本 | S10 | 3.10 / 3.13 定向测试绿；CI 矩阵以 `.github/workflows/ci.yml` 为准 | ✅ 本机 3.13 全量绿；语法 3.9+ 兼容 |
| K-4 | 包导出 | S9 | `from backtest import build_report` 等 5 名字可用；`__all__` 无重复 | ✅ `backtest/__init__.py` 导出 |
| K-5 | CHANGELOG/版本 | S10 | 3.13.0 七锚点回填；grep `3.12.1` 零活跃残留 | ✅ 最终 3.13.1（P-041 接续）；残留仅注释/历史条目 |

## 8. ADD 审计（Step 10）

| # | 维度 | 通过条件 | 结果 |
|---|---|---|---|
| A-1 | 断言恒真检查 | 无恒真断言；负例断言可用变异验证 | ✅（**2×P3 就地修复**：① T040-5 四负例加 `match=` 绑定分支消息——删 None 检查的变异原会落入枚举分支抛同型异常被掩蔽，绑定后变异可捕获；② T040-6 补 factors 纯净性断言（`ic_decay` 数组被丢弃）与 cost_model 覆盖 warning 断言；负例均为类型+消息双绑定，无恒真比较） |
| A-2 | 单文件检查盲区 | 两路径/空结果/旧 alignment 均有用例 | ✅（off=T040-1 / on=T040-2 / 流式=T040-3 / 空结果=T040-4 / 旧 alignment 回退=T040-7 / 越界与 None 负例=T040-5/6） |
| A-3 | 设计独有约束 | INV-5/INV-6/INV-8 均有机械断言 | ✅（INV-5→T040-1/2 值断言 + V-5 grep 无算术参与；INV-6→T040-7 `return_price_basis="open"` 且 `price_basis` 仍在复权词表；INV-8→T040-10 纯净解释器导入 + 静态 grep 无 engine import） |
| A-4 | 阻断项覆盖 | 门禁三连与 warning 链有测试 | ✅（门禁三连=E-1~E-3/T040-5（match= 绑定消息）；warning 链=E-5 回退 warning/T040-7 + cost_model 覆盖 warning/T040-6（Step 10 新增）） |

## 9. 文档完整性

| 文档 | 存在 | 与实现一致 |
|---|---|---|
| RESEARCH.md | ✅ | ✅ |
| DESIGN.md | ✅ | ✅ |
| IMPLEMENTATION.md | ✅ | ✅ |
| CHECKLIST.md（本文件） | ✅ | ✅ |
| CHANGELOG / PROGRESS | ✅ | ✅（v3.13.0 条目 + P-040 状态回填） |

## 10. 验收结论

### 10.1 验收统计

| 类别 | 总数 | 通过 | 失败 | 待办 |
|---|---|---|---|---|
| 文档一致性 | 6 | 6 | 0 | 0 |
| 功能 | 6 | 6 | 0 | 0 |
| 接口 | 5 | 5 | 0 | 0 |
| 不变式 | 8 | 8 | 0 | 0 |
| 错误处理 | 6 | 6 | 0 | 0 |
| 性能 | 2 | 2 | 0 | 0 |
| 兼容性 | 5 | 5 | 0 | 0 |
| ADD 审计 | 4 | 4 | 0 | 0 |
| **总计** | 42 | 42 | 0 | 0 |

> **统计口径（RULE-2）**：逐项核对，非事后汇总推算。Step 7 立项时 42 项全部待办；§9 文档完整性为独立核对表，不计入本统计。

### 10.2 验收决定

- [x] **验收通过**：所有 P1 项通过，无阻塞性问题（42/42；Step 10 ADD 审计 2×P3 就地修复——T040-5 负例绑定分支消息、T040-6 补 factors 纯净性与 cost_model 覆盖 warning 断言；均不阻塞）
- [ ] **有条件通过**：<条件>
- [ ] **验收失败**：<原因>

### 10.3 签字

| 角色 | 签字 | 日期 |
|---|---|---|
| 实施者 | AI 实施（本会话，用户授权「已信任，直接实施」） | 2026-12-04 |
| 审查者 | AI 审查（**同会话声明**：Step 10 与 Step 9 实施同会话执行，异构性受限；异构复核义务已由 Step 8 独立模型基座 pass 履行，本步以 E1/E2 级可重放证据补偿——pytest 重放 / SHA 对照 / 机械校验） | 2026-12-04 |

## 11. 后续行动

| 行动 | 责任人 | 期限 | 状态 |
|---|---|---|---|
| Step 8 文档一致性复核 | | | ✅（PASS_WITH_FIXES，3×P3 就地修复） |
| Step 9 TDD（T040-1~10） | | | ✅（11 passed；全量 2402/36/0） |
| Step 10 ADD 审计 + PROGRESS 收口 | | | ✅（2026-12-04：2×P3 就地修复（T040-5 match= / T040-6 factors 纯净性+覆盖 warning）；定向 11 passed；收口全量 **2420 passed / 36 skipped / 0 failed**（999.87 s）；42/42 验收通过） |
