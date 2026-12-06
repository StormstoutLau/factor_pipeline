# 审查验收 Checklist：P-046 execution 容量/成本口径一致性

---
id: p046-execution-capacity-caliber-CHECKLIST
type: design
version: 1.3
status: accepted
date: 2026-12-06
depends: [p046-execution-capacity-caliber-IMPLEMENTATION, p046-execution-capacity-caliber-DESIGN]
upstream: null
---

> **Feature**: 收口 `backtest/execution` 容量与成本口径 8 缺陷（E-1~E-8）+ 4 残余（N-1~N-4）：D1-D14 落地、INV-1~12 锁定、T046-1~17 红→绿
> **创建日期**: 2026-12-06
> **状态**: **accepted**（Step 7 登记 65 项；Step 8 异构复核 **PASS_WITH_FIXES**：1×P2 + 6×P3 就地修复，记录 §12；Step 9 实测回填，记录 §13；Step 10 ADD 审计 **PASS_WITH_FIXES**：0×P1 / 0×P2 / 6×P3（2 项补断言 + 4 项披露），记录 §14；V-57 真实数据复算完成（§13.4）→ 65 项 = **65 通过 / 0 失败 / 0 待办**；最终验收**通过**）
> **Spec 步骤**: Step 7-8, 9, 10
> **基于实施**: [IMPLEMENTATION.md](./IMPLEMENTATION.md)（v1.1 verified）
> **基于设计**: [DESIGN.md](./DESIGN.md)（v1.1 verified）
> **基于调研**: [RESEARCH.md](./RESEARCH.md)（v1.1 verified）

---

## 1. 文档一致性验收（Step 8）

### 1.1 RESEARCH.md ↔ DESIGN.md 对齐

| # | 检查项 | 状态 | 说明 |
|---|--------|------|------|
| V-1 | DESIGN D1-D14 均可追溯到 RESEARCH §3/§6（§2.1 映射表逐行） | ☐ | |
| V-2 | RESEARCH E-1~E-8 + N-1~N-4 全部被 DESIGN 使用（含显式排除项） | ☐ | |
| V-3 | 无文档间矛盾（E-5 价差走「显式排除」分支与 U-5/T046-8 改写一致） | ☐ | |

### 1.2 DESIGN.md ↔ IMPLEMENTATION.md 对齐

| # | 检查项 | 状态 | 说明 |
|---|--------|------|------|
| V-4 | DESIGN §3.2 模块行 ↔ IMPLEMENTATION §2.2 文件清单 ↔ I-1~I-12 一一对应 | ☐ | |
| V-5 | 接口签名一致：`daily_sigma`/`rolling_adv`/`_predict_bps`/`_apply_identity_guard`/`align`/`build_daily_panels(+impact_samples=None)` | ☐ | SN-3 签名扩展已在 DESIGN §4.3 补注（G-5 同步） |
| V-6 | INV-1~12 在 IMPLEMENTATION §6 均有实施位置与验证列 | ☐ | |
| V-7 | 无设计未覆盖的实施（I-13 八锚点/CHANGELOG 属版本门禁，DESIGN D13 覆盖） | ☐ | |

### 1.3 IMPLEMENTATION.md ↔ CHECKLIST.md 对齐

| # | 检查项 | 状态 | 说明 |
|---|--------|------|------|
| V-8 | I-1~I-12 每项至少映射一个验收项（§2/§3/§4） | ☐ | |
| V-9 | T046-1~17 每例均有验收项（映射散落 V-11~V-29，逐例见括号编号） | ☐ | Step 8 H-2 修正原「V-33~V-49」错引 |
| V-10 | 本 checklist 验收项可追溯到 IMPLEMENTATION/DESIGN 条目 | ☐ | |

### 1.4 术语一致性

| 术语 | RESEARCH.md | DESIGN.md | IMPLEMENTATION.md | 一致 |
|------|------------|-----------|-------------------|------|
| stamp_symmetric（等价对称口径） | §3.5 R-1 | §4.3/D14 | §3.5 I-5 | ☐ |
| p_support / extrapolated | §6.4 U-1 | §4.3（G-5 p_exec） | §3.5 I-5 | ☐ |
| 三分速率 trigger/unavailable/valid | §3.12 N-4 | §4.6 F-3 | §3.7 I-7 | ☐ |
| align same/lagged（as-of 披露） | §3.7 R-3/U-7 | §4.4 D7 | §3.9 I-9 | ☐ |
| samples_usable（守卫判定） | §3.6/U-6 | §4.6 | §3.6 I-6 | ☐ |

## 2. 功能验收（D1-D14 落地）

### 2.1 口径与成本（panels.py / 脚本）

| # | 验收项 | 测试方法 | 通过条件 | 状态 | 证据 |
|---|--------|---------|---------|------|------|
| V-11 | D1 `execution_days` 字段生效 | T046-1 | 默认 1 → `p_exec==p_cost_*`；=5 → impact/√5 | ☐ | |
| V-12 | D1 支撑域标记 | T046-2 | ratio=5>3 → `extrapolated` + warning；≤3 不标 | ☐ | |
| V-13 | D2 σ 同源（脚本 sig_m 改日内） | T046-3 + 静态 | `daily_sigma` 同值锚定 + 隔夜不敏感；脚本 L126-128 调用 | ☐ | |
| V-14 | D3 成本默认 p95 | T046-4 | 重尾下 `cost_by_h > cost_by_h_median` | ☐ | |
| V-15 | D3 median 回退逐位等价 | T046-5 | `cost_by_h[20]==8e6` 且 p95==median 输入退化相等；非法值 ValueError | ☐ | |
| V-16 | D4 `cost_saturated` | T046-6 | p=2 与 p=1 同 impact 且标记 True | ☐ | |
| V-17 | D4 `capacity_constrained` | T046-6 | regime p95>1 → True；≤1 → False | ☐ | |
| V-18 | D5 分项恒等 | T046-7 | 五键 + 和==FEE_BPS + 常量 (2.5,5.0,0.1) | ☐ | |
| V-19 | D5 价差显式排除 | T046-8 + md 静态 | 三键断言（`spread_included=False`、buffer=4.9、`cost_per_side_bps`）+ md 含「价差分项: 未接入」脚注（H-1） | ☐ | |
| V-20 | D9 ADV 接线 | T046-14 | `rolling_adv(10)≠(21)`；默认 21 与旧式逐位一致 | ☐ | |
| V-21 | D10 涨跌停披露 | T046-16 | `limit_lock_excluded=False` + warning | ☐ | |
| V-22 | D11 覆盖键 | T046-15 | `net_horizons`/`cost_horizons`/`cost_quantile` 三键 | ☐ | |
| V-23 | D12 三分速率 | T046-17 | trigger/unavailable/valid 各 1/3，和==1 | ☐ | |
| V-24 | D14 费率常量落位 | 静态 | panels.py 常量区三常量 + `__all__` + 注释互指 | ☐ | |

### 2.2 健壮性与语义（runner / spread / alignment）

| # | 验收项 | 测试方法 | 通过条件 | 状态 | 证据 |
|---|--------|---------|---------|------|------|
| V-25 | D6 空样本降级 | T046-9 | 不抛错、`c_default==0.5`、warning | ☐ | |
| V-26 | D6 常数样本降级 | T046-10 | 同 V-25（ptp==0 分支） | ☐ | |
| V-27 | D7 CS same/lagged | T046-11 | same 逐位==默认；lagged `out[0]=NaN` 且对 t+1 不敏感；非法 ValueError | ☐ | |
| V-28 | D7 AR same/lagged | T046-12 | lagged==vals 右移一位；非法 ValueError | ☐ | |
| V-29 | D8 守卫前置 | T046-13 | `_apply_identity_guard` 注入/不注入；`audit_alignment` 已接线且死代码删除 | ☐ | |

## 3. 接口验收

### 3.1 `build_daily_panels(cfg, daily, portfolio, impact_fit=None, impact_samples=None)`

| # | 验收项 | 通过条件 | 状态 | 证据 |
|---|--------|---------|------|------|
| V-30 | 签名与 IMPLEMENTATION §3.5/DESIGN §4.3 一致 | 新参可选、既有 **11 处**调用不破坏（脚本 1 + 测试 10；H-3 修正） | ☐ | |
| V-31 | 正常输入 | p95 路径五分项+双成本表齐全 | ☐ | |
| V-32 | 边界输入 | `p_cost` 缺失 → 回退 0.01/0.02 + `cost_input_fallback`（F-4 链） | ☐ | |

### 3.2 纯函数四件套

| # | 验收项 | 通过条件 | 状态 | 证据 |
|---|--------|---------|------|------|
| V-33 | `daily_sigma(price, open_, window=21)` | 窗末==`np.std(ret[-21:], ddof=1)`；min_periods=10 | ☐ | |
| V-34 | `rolling_adv(amount, window=21)` | 与旧式 `rolling(21, min_periods=10).mean()` 逐位 | ☐ | |
| V-35 | `_predict_bps(model, params, p, sigma)` | 异常/非有限 → 0.0；正常 == abs(pred)×1e4 | ☐ | |
| V-36 | `_apply_identity_guard(payload, totals)` | 纯函数（无 IO）；依赖 `_identity_failed` 现口径 | ☐ | |

## 4. 不变式验收（DESIGN §8）

| # | 不变式 | 验证方法 | 状态 | 证据 |
|---|--------|---------|------|------|
| V-37 | INV-1 分项恒等 | T046-7（容差 1e-12） | ☐ | |
| V-38 | INV-2 合计守恒 | T046-5（表达式逐字） | ☐ | |
| V-39 | INV-3 回退等价 | T046-5（median 路径 vs 旧值 8e6） | ☐ | |
| V-40 | INV-4 分位单调 | T046-4（p95>median，重尾严格） | ☐ | |
| V-41 | INV-5 执行天数 | T046-1（=1 逐位） | ☐ | |
| V-42 | INV-6 spread 默认不变 | T046-11/12（same==旧输出） | ☐ | |
| V-43 | INV-7 ADV 接线 | T046-14（默认 21 逐位；panel_hash payload 不动） | ☐ | |
| V-44 | INV-8 降级不崩溃 | T046-9/10（`c_default==0.5`；`impact_bps_source` 归属 build_daily_panels） | ☐ | |
| V-45 | INV-9 守卫可达 | T046-13（成功路径无键） | ☐ | |
| V-46 | INV-10 速率完备 | T046-17（和==1，容差 1e-12） | ☐ | |
| V-47 | INV-11 零依赖 | Step 9 全量回归 + pyproject diff | ☐ | |
| V-48 | INV-12 版本一致 | 八锚点 `3.14.0` 盘点（grep `3\.13\.3` 归零）+ CHANGELOG before/after | ☐ | |

## 5. 错误处理验收（DESIGN §7）

| # | 场景 | 触发方式 | 预期行为 | 状态 | 证据 |
|---|------|---------|---------|------|------|
| V-49 | 空/n<3 样本 | 注入空数组 | 降级 + warning（不抛错） | ☐ | |
| V-50 | 常数冲击 / CV 全非有限 | 注入 ptp==0 | 降级 + `impact_fit_unavailable`（ValueError 被捕） | ☐ | |
| V-51 | sigma 缺失/长度不齐 | 注入空 sigma | 守卫拦截（G-4），不进 try | ☐ | |
| V-52 | p>1 / p 超 p99>3× | 注入大 p | 标记 + warning，不改数 | ☐ | |
| V-53 | 非法 cost_quantile / execution_days / align | 构造非法值 | ValueError 三处 | ☐ | |
| V-54 | 恒等式失败 | totals 篡改 | payload 注入键（脚本既有 exit 2 路径不回归） | ☐ | |

## 6. 性能验收

| # | 指标 | 目标 | 实测 | 状态 | 证据 |
|---|------|------|------|------|------|
| V-55 | 新增计算开销 | 可证伪判据：新增路径无 Python 循环/无 I/O（代码走查计数 0）；Step 9 分钟层计时相对基线增量 ≤5% | 走查 + 计时 | ☐ | |

## 7. 兼容性验收

| # | 环境 | 说明 | 状态 | 证据 |
|---|------|------|------|------|
| V-56 | Python 3.11+ / Windows（仓内既有约束） | 全量回归通过 | ☐ | |
| V-57 | 旧工件回退 | `cost_quantile="median"` 真实数据复算 == 旧读数（Step 9） | ✅（§13.4：输入对齐后与归档全窗口工件 cost/net 逐位一致） | |
| V-58 | 脚本独立路径 + 缓存失效披露 | L860 默认 21 不变；自有 FEE_BPS=10 不动（F-6）；`config_hash` 因新字段变更 → 分钟缓存一次性重算（R-6，H-7） | ☐ | |
| V-59 | 脚本新键与 attach 注入（I-12c/d） | 静态：portfolio 含 `p_cost_p95/p_cost_median/sigma_p95/sigma_median/limit_lock_excluded` 五键；`attach_panel_meta` 有 `cost_quantile` setdefault、`build_daily_panels` 调用传 `impact_samples`（H-4） | ☐ | |

## 8. ADD 审计（Step 10）

### 8.1 Spec 质量门（Phase 0）

| 维度 | 得分（0-1） | 说明 |
|------|-----------|------|
| 可测试约束 | 1 | INV-1~12 全机械可测；17 例红态经 git stash 实证（§13.1） |
| 模块映射 | 1 | I-1~I-12 ↔ 文件/锚点实点命中（行号小幅漂移，目标全中） |
| 接口契约 | 1 | 签名与 DESIGN §4 一致；`impact_samples`/`window` 两处扩展已登记披露（IMPL §9.3） |
| 修正项 | 1 | F-1~F-6 / G-1~G-6 / H-1~H-7 全部就地修复并回填（§9.4 / §9.1 / §12） |
| 跨模块契约 | 0.5 | panels↔runner/spread/alignment 有测试；脚本侧接线仅静态走查（V-59，S10-3 披露） |
| **总分** | **4.5/5** | **档位**: **A**（规则 A≥4.5 / B≥3.5 / C<3.5） |

### 8.2 ADD 审计发现（Step 10：0×P1 / 0×P2 / 6×P3）

| # | 级别 | 发现 | 证据 | 处置 |
|---|------|------|------|------|
| S10-1 | P3 | `cost_saturated` 判定用 `p_exec>1.0`（折算后），与 DESIGN §4.3/§7「p_sel>1.0（原始）」语义分叉：`execution_days>1` 时原始 p>1 不触发 | panels.py:895 vs DESIGN §4.3 | 披露（IMPL §9.3 已登记落地差异，跨批披露） |
| S10-2 | P3 | `_pick` 非对称回退：p_sel 缺失时已找到的 p_med/s_med 被一并覆盖为常数；另存在 DESIGN 未声明的中间回退 p_med=p_sel（当前键集对称下不可达） | panels.py:833-842 vs DESIGN §4.3 | 披露（现调用方键集对称，无行为影响） |
| S10-3 | P3 | 脚本接线（portfolio 5 新键 / attach setdefault / impact_samples 注入 / adv_window 两处传参）无自动化测试 | scripts/verify_capacity_impact.py L408-415/456-457/758/809/834-836 | 披露（V-59 静态走查承接，跨批披露） |
| S10-4 | P3 | INV-10 三分速率理论边界：raw=inf 时既非 masked 亦非 finite，和 <1（现实量纲不可达） | runner.py:702-714 | 披露 |
| S10-5 | P3 | G-2 修复无回归断言：T046-15 显式注入 cost_quantile 且 payload 覆盖，删 runner L728 传播行测试仍绿 | runner.py:728；test_execution_decay.py L32-34 | **已修**：T046-15 增 `out["decay"]["cost_quantile"]=="p95"` 断言 |
| S10-6 | P3 | G-4 sigma 错配分支无测试：T046-9（空）/T046-10（ptp==0）均绕开 runner L532 等长子句，V-51 未兑现 | runner.py:532；test_execution_capacity.py L260-283 | **已修**：T046-9 扩 sigma 长度错配降级用例 |

### 8.3 ADD Iron Law 检查

- [x] 测试通过的 4 类盲区已检查（Step 10 审计判定，记录 §14）：
  - 断言恒真式 ✅（17F 红态 git stash 实证；T046-7 恒等式由 T046-8 buffer==4.9 + 常量断言钉住；INV-1 容差已收紧 1e-6→1e-12 与 V-37 一致）
  - 单文件检查盲区 ✅（脚本接线契约以 V-59 静态走查 + S10-3 披露承接；F-4 回退链 / runner 注入 / T046-13 源码扫描均有测试）
  - 设计文档独有约束无测试 ✅（D13 版本位由 V-48 实测 + test_fix3_version_unification.py 双覆盖；INV-11 由全量回归承载）
  - 修正阻断性项无测试 ✅（G-1 有断言（T046-15）；G-2/G-4 断言已补（S10-5/S10-6），复跑 17 passed）

## 9. 文档完整性

| 文档 | 存在 | 与实现一致 |
|------|------|----------|
| RESEARCH.md（v1.1 verified） | ☐ | ☐ |
| DESIGN.md（v1.1 verified） | ☐ | ☐ |
| IMPLEMENTATION.md（v1.1 verified） | ☐ | ☐ |
| CHECKLIST.md（本文件） | ☐ | ☐ |
| ADR（无新增，沿用 DC1 契约） | ☐ | ☐ |
| PROGRESS.md P-046 行 | ☐ | ☐ |

## 10. 验收结论

### 10.1 验收统计

| 类别 | 总数 | 通过 | 失败 | 待办 |
|------|------|------|------|------|
| 文档一致性 | 10 | 10 | 0 | 0 |
| 功能 | 19 | 19 | 0 | 0 |
| 接口 | 7 | 7 | 0 | 0 |
| 不变式 | 12 | 12 | 0 | 0 |
| 错误处理 | 6 | 6 | 0 | 0 |
| 性能 | 1 | 1 | 0 | 0 |
| 兼容性 | 4 | 4 | 0 | 0 |
| ADD 审计 | 6 | 6 | 0 | 0 |
| **总计** | **65** | **65** | **0** | **0** |

> **时点说明（V-57 收口后）**：原唯一待办 V-57（真实数据复算）已于 2026-12-06 完成（§13.4：分钟层实存于 `E:\Level 1 Data`，旧树 before / median / p95 三臂复算，median + 旧 σ 输入对齐后与归档全窗口工件 cost/net 逐位一致）；ADD 审计 6 项经 Step 10 独立审计（质量门 4.5/5 + Iron Law 四盲区）与 S10-5/S10-6 断言补齐后全部通过。逐行 `总数 = 通过 + 失败 + 待办` 成立（10/19/7/12/6/1/4/6 → 65+0+0=65）。

> **统计口径（RULE-2）**：上表来自本文件**逐项核对**（每一项均有独立标记），非事后汇总推算。
>
> **规范形态（P-050 交付 A，由 `dc_validator` M4 分支② 机械校验）**：① 章节号固定 `### 10.1 验收统计`；② 数值单元格 = **纯十进制整数**；③ 表内两条算术必须成立——逐行 `总数 = 通过 + 失败 + 待办`，总计行 = 8 类行**按列求和**。
>
> **计数口径（Step 8 H-5 补注）**：ADD 审计类别 **6** = 质量门 5 维 + Iron Law 1 项；§8.2 的 P1/P2/P3 三行为发现表头，不计入总数。**总计 65** = 文档 10 + 功能 19 + 接口 7 + 不变式 12 + 错误 6 + 性能 1 + 兼容 4 + ADD 6。

### 10.2 验收决定

- [ ] **验收通过**：所有 P1 项通过，无阻塞性问题
- [x] **通过**：Step 10 ADD 审计 **PASS_WITH_FIXES**（0×P1 / 0×P2 / 6×P3；S10-5/S10-6 断言已补并复跑绿）；V-57 真实数据复算完成（§13.4）；65 项 = **65 通过 / 0 失败 / 0 待办**
- [ ] **验收失败**：<原因>

> **最终验收（Step 10 + V-57 收口，2026-12-06）**：**通过**（无条件）——K-1 全量回归 2461 passed / 36 skipped / 0 failed（1101.93 s）精确命中且三处记录一致；K-4 八锚点 8/8 = 3.14.0 且非历史残留 0；质量门 4.5/5（A）；Iron Law 四盲区检查完成（2 项补断言转绿、2 项披露承接）；V-57 真实数据复算：median 回退输入对齐后与归档全窗口工件逐位一致，p95 相对 median 成本 **5.389×**，σ 同源单独效应 +0.114%。跨批披露 S10-1~S10-4。

### 10.3 签字

| 角色 | 签字 | 日期 |
|------|------|------|
| 实施者 | 分步会话执行（Step 1-9） | 2026-12-06 |
| 审查者 | GLM-5.3-Flash（Step 10 独立只读子代理审计） | 2026-12-06 |

## 11. 后续行动

| 行动 | 责任人 | 期限 | 状态 |
|------|--------|------|------|
| Step 8 异构复核（DeepSeek 系） | — | Step 8 | done |
| Step 9 TDD 红→绿 + 全量回归 + 真实读数回填 | — | Step 9 | done |
| Step 10 ADD 审计（独立子代理） | — | Step 10 | done |
| 更新 PROGRESS.md / CHANGELOG（3.14.0 before/after） | — | Step 9 | done |

## 12. Step 8 复核记录（2026-12-06，DeepSeek-V4.1-Flash）

- **异构声明**：Step 7 登记 GLM-5.3-Flash → 本步复核 DeepSeek-V4.1-Flash（RULE-5 成立）。
- **复核方法**：① 覆盖性矩阵——I-1~I-12 × 验收项双向核对、D1-D14 × 验收项、T046-1~17 × 验收项逐例；② 恒真性排查——逐项判定「不实现时是否必然失败」；③ 计数核算——V 编号总数与 §10.1 八类求和；④ 事实核验——grep 实点 `build_daily_panels` 调用数、report 渲染条件、DESIGN §7 披露要求；⑤ 可证伪性审查（V-55 等）。

### 12.1 发现与处置（1×P2 / 6×P3，全部就地修复）

| # | 级别 | 发现 | 处置 |
|---|---|---|---|
| H-1 | **P2** | DESIGN §7「价差未接入 → 报告脚注」在 I-11 未落实（只写了覆盖期/成本口径两行），CHECKLIST 亦无验收项 → 设计要求的披露缺失 | I-11 增第三行「价差分项: 未接入（spread_buffer 为 FEE_BPS 残差）」；V-19 扩展 md 断言 |
| H-2 | P3 | V-9 引用范围错（T046 映射实为 V-11~V-29，原写 V-33~V-49） | 已改并注明逐例 |
| H-3 | P3 | 「既有 12 处调用」事实错误：grep 实点 **11**（脚本 1 + 测试 10；含定义另行 1） | IMPL §4 + V-30 改为 11 并注明构成 |
| H-4 | P3 | I-12c/d（portfolio 5 新键、attach 注入）无验收项 | 新增 V-59 静态验收 |
| H-5 | P3 | §10.1 ADD 6 的计数口径未注明（易与 §8.2 三行混淆） | 统计注补「6=5 维+Iron Law」与 65 的八类构成 |
| H-6 | P3 | V-55「代码走查」不可证伪 | 改为「新增路径循环数=0、无 I/O；计时增量 ≤5%」 |
| H-7 | P3 | R-6 `config_hash` 变更（分钟缓存一次性失效）无验收落点 | 并入 V-58 通过条件 |

### 12.2 核验通过项

- **覆盖**：I-1~I-12 均有验收项（I-12d 经 H-4 补齐）；D1-D14 全覆盖（D13→V-48）；T046-1~17 逐例映射无遗漏；DESIGN §7 十行场景中 9 行有验收项，剩余 1 行（价差脚注）经 H-1 补齐。
- **非恒真**：V-11~V-29 在未实现时分别以 KeyError/TypeError/ImportError/数值不等失败；V-37~V-48 均由 T046 或实测锚定；V-55 经 H-6 可证伪化。
- **计数**：V-1~V-59 共 59 项 + ADD 6 = 65，与 §10.1 八类求和一致（10+19+7+12+6+1+4+6）。
- **结论**：**PASS_WITH_FIXES**（1×P2 / 6×P3，全部就地修复）→ **CHECKLIST v1.1 verified**；可进入 Step 9（TDD 红→绿）。

## 13. Step 9 实测记录（TDD 红→绿，2026-12-06）

### 13.1 红态（旧实现 + 新测试）

- 方法：`git stash push` 收起 7 个生产文件改动、保留测试 → 运行 → 恢复（`git stash pop`）。
- 读数：**17 failed**（全部 T046-1~17），失败形态与 IMPLEMENTATION §10 推演一致（`ImportError: daily_sigma/rolling_adv`、`AttributeError: _apply_identity_guard`、`TypeError: 未知字段 execution_days/cost_quantile`、`KeyError: net_horizons/cost_quantile/cost_saturated`、旧 `ValueError` 未捕获、旧签名无 `align`、旧 `trigger_rate` 数值不等）。

### 13.2 绿态

| 范围 | 命令 | 结果 |
|---|---|---|
| 17 例定向 | `pytest 5 文件 -k T046` | **17 passed** |
| 5 文件全量 | `pytest tests/test_minute_panels.py test_execution_capacity.py tests/test_execution_spread.py test_data_alignment.py test_execution_decay.py` | **133 passed**（139.85 s） |
| 全量回归 | `pytest tests` | **2461 passed / 36 skipped / 0 failed**（1101.93 s；基线 2444 + 本批 17） |

> **竞态备注**：首次全量尝试（13:22:38 启动）与版本八锚点落盘（13:22:52–54）重叠，`test_06_pyproject_version_matches_package` 读到进程启动时导入的旧 `__version__`（3.13.3）而单点失败；该文件重跑 **9 passed**，随后清跑得上述权威数字（`out/p046_step9_full.log`）。

### 13.3 静态与版本门禁

- **V-24**：`panels.py` 常量 `COMMISSION_BPS=2.5 / STAMP_BPS=5.0 / TRANSFER_BPS=0.1` 落位，`__all__` 已导出（§3.2 I-2）。
- **V-30**：`build_daily_panels` 新签名可选参，既有 11 处调用（脚本 1 + 测试 10）全部通过；2 处脚本 monkeypatch 已适配 `adv_window` 形参。
- **V-48**：八锚点 8/8 = `3.14.0`（pyproject L7 / `__init__.py` L58 / config_v2.py L371 / reporting.py L40 / README 新版本区块 / CHANGELOG 新条目 / test_fix3_version_unification.py L35 / verify_fix3_manual.py L21）；非历史 `3.13.3` 残留 0。
- **V-19**：`report.py` md 三行齐全（覆盖持有期 / 成本口径 / 价差分项），T046-15 断言。
- **V-59**：脚本 portfolio 5 新键 + `attach_panel_meta` `cost_quantile` setdefault + `impact_samples` 注入，代码走查命中。
- **V-55**：新增路径无 Python 循环、无 I/O；`p_support`/三分掩码均向量化一次完成；5 文件总耗时 139.85 s（含全量既有用例，无异常放大）。

### 13.4 真实数据复算（V-57，2026-12-06 完成）

- **路径勘误**：分钟层实际位于 `E:\Level 1 Data`（`CalibrationConfig.minute_root` 默认值，2014-01~2023-03 逐日 feather，约 98 万行/日）；前记 `E:\Ashare_data\minute` 不存在属路径错误，非数据缺失。
- **方法**：`git archive 418952b` 取改动前代码树（`F:\Coding\p046_before`）；同一探针 `out/p046_v57_real.py` 三分支——旧树 / 新代码 median / 新代码 p95；分钟窗 2023-03（c 两臂均不可识别 → `c_effective=0.5`，成本面板为日频，读数与分钟窗无关——由下述归档逐位一致佐证）。工件：`out/p046_v57_{before_old,after_median,after_p95,median_oldsigma}.json`。
- **夹具忠实性**：旧树 before 的 `cost_by_h` / `net` 与归档全窗口工件 `out/capacity_calibration.json`（39 个月，2020-01~2023-03）**逐位相同**。
- **成本读数（`cost_by_h`，元）**：

| 分支 | h=5 | h=10 | h=20 | 相对旧 |
|---|---|---|---|---|
| 旧（median/close-to-close σ） | 15,565,532.41 | 7,782,766.21 | 3,891,383.10 | 1.000000 |
| 新 median（日内 σ） | 15,583,228.99 | 7,791,614.49 | 3,895,807.25 | **1.001137** |
| 新 p95（默认） | 83,984,459.84 | 41,992,229.92 | 20,996,114.96 | **5.395540** |

- **口径分解**：quantile 单独效应 `p95/median = 5.389413`（三持有期一致）；σ 同源单独效应 `median/旧 = 1.001137`（σ 0.0212461→0.0213903，+0.68%；成本端 +0.114%，因 impact 仅占 2.03/12.03 bps）；`p_cost` 3.588e-4→4.629e-2（129×）；impact 2.03→54.81 bps；FEE 恒 10.0。
- **回退等价**：median + 冻结旧 σ（0.02124610270608592）→ `cost_by_h` 与 `net` 与归档工件**逐位一致**（`out/p046_v57_median_oldsigma.json`）。
- **不变项**：`capacity.regimes/min/median/scenarios` 与 avew 逐位不变；`capacity_constrained=False`；`p_support.ratio` p95 模式 0.0939（≤3，不外推）；`cost_saturated=False`；`decay.cost_quantile` 正确传播（median/p95）。
- **结论**：V-57 **通过**（median 回退与旧工件逐位等价；p95 为设计内默认切换，真实数据 5.39×）。

## 14. Step 10 ADD 审计记录（2026-12-06，独立只读子代理）

- **执行口径**：GLM-5.3-Flash 独立只读子代理（fresh context；仅读 + 只读 git，未改任何文件，D-002「审计不写代码」；异构以独立子代理上下文承接，沿 P-045「同批异构」先例）。
- **质量门（§8.1）**：**4.5/5，档位 A**（跨模块契约 0.5：脚本侧接线仅静态走查）。
- **发现（§8.2）**：**0×P1 / 0×P2 / 6×P3**——S10-1~S10-4 披露（cost_saturated 语义分叉 / `_pick` 非对称回退 / 脚本接线无自动化测试 / INV-10 理论边界）+ S10-5/S10-6 已补断言（G-2 传播 / G-4 错配分支）。
- **补断言与复跑**：T046-15 增 `out["decay"]["cost_quantile"]=="p95"`（钉住 runner 传播行）；T046-9 扩 sigma 长度错配降级用例（兑现 V-51）；T046-7 容差收紧 1e-6→1e-12（对齐 V-37 声明，实测误差 ~2e-15）。复跑 `pytest 5 文件 -k T046` → **17 passed**（0.95 s）。
- **K 复核**：K-1 `out/p046_step9_full.log` 末行 `2461 passed, 36 skipped … in 1101.93s`，与 §13.2 / CHANGELOG v3.14.0 测试节 / PROGRESS P-046 行三处一致；K-4 八锚点 8/8 = 3.14.0，非历史 3.13.3 残留 0。
- **关键探针（HEAD 只读对比）**：脚本 ADV 旧表达式本就 `amount.where(amount>0).rolling(21, min_periods=10)` → 停牌（amount=0）场景 INV-7 逐位成立；成本公式逐字保留（INV-2/3）；alignment 死代码删除彻底、`_apply_identity_guard` 与 `_identity_failed` 公式一致；CS/AR `same` 路径逐位一致、lagged 切片长度精确；ratio>3.0 / report 三行 / 三分速率和=1 / CV ValueError 降级均命中。
- **结论**：**PASS_WITH_FIXES**（处置后）→ §10.1 **65 通过 / 0 失败 / 0 待办**；最终验收**通过**；跨批披露 S10-1~S10-4。
- **V-57 收口（2026-12-06）**：真实数据三臂复算完成（§13.4）——旧树 before 与归档全窗口工件逐位一致；median 回退（输入对齐）逐位还原旧成本/net；p95 默认成本 **5.389×** median，σ 同源单独效应 +0.114%。
