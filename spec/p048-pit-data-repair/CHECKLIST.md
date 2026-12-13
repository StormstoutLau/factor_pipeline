# 审查验收 Checklist：PIT 数据侧修复（P-048 Stage B）

---

id: p048-pit-data-repair-CHECKLIST
type: design
version: 1.2
status: accepted
date: 2026-12-13
depends: [p048-pit-data-repair-IMPLEMENTATION, p048-pit-data-repair-DESIGN, p048-pit-data-repair-SESSION]
upstream: null
---

> **Feature**：Stage B（T1）——`backtest/pit_mask.py`（opt-in 掩码）+ `FactorPivotAdapter.get_loaded_at_max` + `CachedDataLoader.status()` 加法键 `provenance` + T048-1~11；版本 **3.17.2**；§6 ③ `as_of` 不实施（偏离已批准）。
> **状态**：**accepted**（v1.2，2026-12-13：台账同步完成——PROJECT_STATUS 升 v3.17.2 / P-048 done、SPEC_COMPLIANCE P-001~P-049、P-029 G-5 闭环；v1.1：Step 10 ADD 审计 PASS_WITH_FIXES——质量门 4.0/5 档 B，0×P1/4×P2/9×P3 已订正并复验；T048 绿 11P；定向 36P/1S + 59P；全量 **2595 passed / 36 skipped / 0 failed**（2046.85 s）；**53/53 通过，最终验收通过**）
> **Spec 步骤**：Step 7-8, 9, 10
> **基于实施**：[IMPLEMENTATION.md](IMPLEMENTATION.md)（v1.0）
> **基于设计**：[DESIGN.md](DESIGN.md)（v1.2 verified）
> **基线**：v3.17.1，全量 2569 passed / 36 skipped / 0 failed（`out/p030_full_regression.log`）
> **测试入口**：`python -m pytest`

> 口径：**测试方法 = DoR，通过条件 = DoD**；每项必须有可重放证据出口，禁止无证据 ☑。

---

## 0. 验收映射（PROGRESS P-048 ①~⑦）

| # | 验收标准 | 本清单落点 | 状态 |
|---|---|---|---|
| ① | 独立 spec 批次调研 | RESEARCH §3-§5 | ✅ 已完成（Step 1-2） |
| ② | 上市前记录规则 + before/after 计数 | V-11~V-15、V-24、V-27 | ☑（真实数据读数留 U-7） |
| ③ | `as_of` / 公告日契约 | **D2 不实施；偏离已获用户批准（2026-12-13）** | ⚠️ 偏离已批准，不阻塞 |
| ④ | provenance 可追溯 | V-19、V-20、V-25、V-26 | ☑ |
| ⑤ | 下游消费面审计 0 消费 | RESEARCH §3.1 / DESIGN N-7 | ✅ 已完成（Step 1） |
| ⑥ | 默认路径零变更 / 零新增依赖 / 不新增 τ 消费者 | V-21、V-22、V-30~V-41 | ☑ |
| ⑦ | 结论 + 重访条件 + 边界 | DESIGN §3/§7 | ✅ 已完成（Step 3-4） |

---

## 1. 文档一致性验收（Step 8）

| # | 验收项 | 测试方法 | 通过条件 | 状态 | 证据 |
|---|---|---|---|---|---|
| V-1 | SESSION §0 登记两项批准 | Read `SESSION.md` | 第 4 步 = 已启动；变更记录 1.4 含 D10 与 §6③ | ☑ | `SESSION.md` L29 / L163 |
| V-2 | DESIGN D10 已批准 | Read `DESIGN.md` | D10 写「已批准（2026-12-13）」+ 3.17.2 | ☑ | `DESIGN.md` D10 |
| V-3 | DESIGN §6③ 偏离已批准 | Read `DESIGN.md` | 状态列含「用户已批准该偏离」 | ☑ | `DESIGN.md` §6 ③ |
| V-4 | IMPLEMENTATION 与实现一致 | Read `IMPLEMENTATION.md` + 代码 | I-1~I-5 与实际文件/签名一致 | ☑ | 本清单 V-24~V-29 |
| V-5 | README v3.17.2 段 | `grep "### v3.17.2" README.md` | 段存在且含 T048-1~11 | ☑ | `README.md` L44 |
| V-6 | CHANGELOG v3.17.2 段与顺序 | `grep "## v3.17" CHANGELOG.md` | v3.17.2 在 v3.17.1 前 | ☑ | `CHANGELOG.md` L3 |
| V-7 | 版本锚点 11 pin + 4 守卫 | 5 个版本守卫文件 pytest | 59 passed | ☑ | `out/p048_step9_version_guard.log` |
| V-8 | 台账同步与遗留文件处置 | `git diff` | PROJECT_STATUS 升 v3.17.2 / P-048 done；SPEC_COMPLIANCE P-001~P-049；P-029 G-5 标 P-048 完成；三文件原有遗留改动保留并审阅 | ☑ | 2026-12-13 台账同步 |
| V-9 | 不宣称「PIT 已支持」 | `grep -E "PIT 已支持\|已修复 PIT"` | 新增代码 + README + CHANGELOG 0 命中（DESIGN/IMPLEMENTATION/RESEARCH 的禁止条款语境不计） | ☑ | `pit_mask.py` / README / CHANGELOG |
| V-10 | 两套上市资格口径披露 | Read DESIGN D7 / N-10 | `+365` 与 `date < list_date` 不互相替代 | ☑ | DESIGN D7 / INV-7 |

---

## 2. 功能验收（T048-1~11）

| # | 验收项 | 测试方法 | 通过条件 | 状态 | 证据 |
|---|---|---|---|---|---|
| V-11 | T048-1 掩码正确性 | `test_t048_1_mask_correctness` | `date < list_date` 全 NaN；之后保留；源 frame 不变 | ☑ | 11 passed |
| V-12 | T048-2 计数一致性 | `test_t048_2_count_consistency` | `before - after == masked_cells` | ☑ | 11 passed |
| V-13 | T048-3 默认关闭 | `test_t048_3_disabled_is_identity_and_skips_direction_check` | 输出与输入逐位相同；反向 panel 不报错 | ☑ | 11 passed |
| V-14 | T048-4 缺失策略 | `test_t048_4_missing_list_date_policy` | None/空 → ValueError；缺 index / NaT → 计数 + warning | ☑ | 11 passed |
| V-15 | T048-5 口径标识 | `test_t048_5_mask_rule_marker` | `mask_rule == "date_lt_list_date"`；无 `365` | ☑ | 11 passed |
| V-16 | T048-6 provenance 六态 | `test_t048_6_provenance_six_states` | 六态全部可判 | ☑ | 11 passed |
| V-17 | T048-7 `get_loaded_at_max` 健壮性 | `test_t048_7_get_loaded_at_max_robust` | 取最大值；空库 → `unknown`；位置参数兼容 | ☑ | 11 passed |
| V-18 | T048-8 默认路径零变更 | `test_t048_8_default_path_unchanged` | 既有返回值与 `status()` 两键逐位不变 | ☑ | 11 passed |
| V-19 | T048-9 零耦合守卫 | `test_t048_9_zero_coupling_guard` | 仅 numpy/pandas 等；无 fit/τ/pipeline；`cache_manager` / `data_bridge` 耦合锚点；白名单外未改由 `git status` | ☑ | 11 passed |
| V-20 | T048-10 披露分态 | `test_t048_10_disclosure_texts_are_distinct` | 三态文案齐全、互不混用 | ☑ | 11 passed |
| V-21 | T048-11 方向校验 | `test_t048_11_reversed_panel_raises` | DuckDB 形态 → `ValueError` | ☑ | 11 passed |
| V-22 | 上市前计数 before/after | 合成面板（T048-1/2） | 11 个掩码格；before/after 可复算 | ☑ | 真实读数留 U-7 |
| V-23 | provenance 因子 / 价格两侧 | T048-6 + Fake 工厂 | 两侧独立状态；`source="meta_json"` | ☑ | 11 passed |

---

## 3. 接口验收

| # | 验收项 | 测试方法 | 通过条件 | 状态 | 证据 |
|---|---|---|---|---|---|
| V-24 | `apply_pre_listing_mask` 签名 | Read `pit_mask.py` | `(frames, list_date, *, enabled=False)` → `(dict, dict)` | ☑ | `pit_mask.py` 公开 API |
| V-25 | `get_loaded_at_max` 位置参数 | T048-7 `get_loaded_at_max(None)` | 不抛 TypeError | ☑ | 11 passed |
| V-26 | `status()` 加法键 | T048-8 | 新增 `provenance`，既有两键不变 | ☑ | 11 passed |
| V-27 | 统计键完整 | T048-2/4/5 | before/after/masked_cells/两类缺失/`mask_rule`/`warnings` | ☑ | 11 passed |
| V-28 | 现有签名零改动 | `git diff` + 定向回归 | `get_pivoted*` / `get_price_matrix` 签名不变 | ☑ | 36 passed / 1 skipped |

---

## 4. 不变式验收

| # | 验收项 | 测试方法 | 通过条件 | 状态 | 证据 |
|---|---|---|---|---|---|
| V-29 | INV-1 源数据只读 | T048-1 | 源 frame 逐位不变；仅内存副本 | ☑ | 11 passed |
| V-30 | INV-2 默认路径零变更 | T048-3 / T048-8 | `enabled=False` 原值返回 | ☑ | 11 passed |
| V-31 | INV-3 零新增依赖 | AST 扫描（T048-9） | 仅 numpy/pandas/logging/typing | ☑ | 11 passed |
| V-32 | INV-5 缓存键不变 | Read `factor_cache.py` / `price_cache.py` | 两文件零改动 | ☑ | `git status` |
| V-33 | INV-6 缺失无静默通过 | T048-4 | 计数 + warning；None/空抛错 | ☑ | 11 passed |
| V-34 | INV-7 口径固定 | T048-5 | `date < list_date`，无成熟期 | ☑ | 11 passed |
| V-35 | INV-8 不宣称支持 | T048-10 + V-9 | 三态文案如实 | ☑ | 11 passed |
| V-36 | INV-9 provenance 如实 | T048-6 | `unknown` 不伪装为已知 | ☑ | 11 passed |
| V-37 | INV-11 不改外部包 / `cache_manager` / `data_bridge` | `git status` | 三文件零改动 | ☑ | Step 9 |

---

## 5. 错误处理验收

| # | 验收项 | 测试方法 | 通过条件 | 状态 | 证据 |
|---|---|---|---|---|---|
| V-38 | `list_date=None` | T048-4 | `ValueError` | ☑ | 11 passed |
| V-39 | `list_date` 空 Series | T048-4 | `ValueError` | ☑ | 11 passed |
| V-40 | panel 方向不符 | T048-11 | 显式 `ValueError`，不静默错位 | ☑ | 11 passed |
| V-41 | meta 不可读 / 多值不一致 | T048-6 | `unreadable` / `mixed` | ☑ | 11 passed |
| V-42 | DB 表缺失 / 查询异常 | T048-7 | 返回 `unknown`，不抛 | ☑ | 11 passed |

---

## 6. 兼容性验收

| # | 验收项 | 测试方法 | 通过条件 | 状态 | 证据 |
|---|---|---|---|---|---|
| V-43 | 既有缓存测试 | `test_cached_data_loader` / `test_factor_cache` / `test_price_cache` | 36 passed / 1 skipped | ☑ | `out/p048_step9_directed_cache.log` |
| V-44 | 版本守卫 | 5 文件 pytest | 59 passed | ☑ | `out/p048_step9_version_guard.log` |
| V-45 | 全量回归 | `pytest tests -q -p no:cacheprovider` | 2595 passed / 36 skipped / 0 failed | ☑ | `out/p048_step9_full.log`（2046.85 s） |
| V-46 | 默认工厂未改 | Read `cached_data_loader.py` | `_default_*_factory` 原样 | ☑ | `git diff` |
| V-47 | `_converted` 路径无 provenance | DESIGN D3 | 研究脚本显式 `unknown` | ☑ | DESIGN D3 / 本清单 V-9 |

---

## 7. Step 9 TDD 记录

| 项 | 读数 | 工件 |
|---|---|---|
| 红（D1 模块缺失） | 1 error（收集期 `ModuleNotFoundError: factor_pipeline.backtest.pit_mask`） | `out/p048_step9_red.log` |
| 红（D3 方法/键缺失） | 3 failed（`status()["provenance"]` KeyError / `get_loaded_at_max` AttributeError / `status()` 键集断言） | `out/p048_step9_red_d3.log` |
| 绿（T048） | 11 passed / 0 failed（0.45 s） | `out/p048_step9_green.log` |
| 定向（缓存） | 36 passed / 1 skipped（0.74 s） | `out/p048_step9_directed_cache.log` |
| 定向（版本守卫） | 59 passed（10.37 s） | `out/p048_step9_version_guard.log` |
| 全量 | 2595 passed / 36 skipped / 0 failed（2046.85 s） | `out/p048_step9_full.log` |

---

## 8. 未决项 / 披露

| # | 项 | 处置 |
|---|---|---|
| U-7 | 真实数据 before/after 读数（`E:\Ashare_data`） | 本批不承诺；受信环境补跑 |
| U-2 | 外部 DuckDB 是否多行修订 / `loaded_at` 实存 | 不实施 `as_of`；provenance 只如实披露 |
| — | `docs/PROJECT_STATUS.md` 版本指针与 P-048 状态 | **已同步（2026-12-13）**：v3.17.2 路标 + 指针、§2 优先级视图 P-048 done、P1 表 #4~#6 重新标注；SPEC_COMPLIANCE 与 P-029 G-5 一并收口 |
| — | `ruff` 未在当前解释器安装 | 以既有 CI / pre-commit 口径为准；本批仅新增纯 numpy/pandas 代码 |

---

## 9. Step 10 ADD 审计

**执行**：独立只读子代理（Agent ID `d4816ca9-68a4-4077-b748-365876fa7184`），未参与撰写/实施，全程 Read / Grep / Glob + 只读 git。**同基座降级声明**：审计方与实施方同为 DeepSeek-V4.1-Flash，仅上下文隔离，不构成异构复核。
**结论**：**PASS_WITH_FIXES**，质量门 **4.0/5（档位 B）**，0×P1 / 4×P2 / 9×P3，已全部处置并复验。

### 9.1 发现与处置

| 编号 | 等级 | 发现摘要 | 处置 | 复验 |
|---|---|---|---|---|
| A-01 | P2 | PROGRESS / DEV_PROGRESS 版本与待办账本滞后；V-8 证据反向 | 回填 PROGRESS P-048 与 DEV_PROGRESS §2/§5；V-8 改为「本批未新增触碰」，PROJECT_STATUS 因用户约束保持遗留 `M` 不动 | ☑ |
| A-02 | P2 | 红态仅覆盖 `pit_mask` 缺失，D3 无红态 | 补跑 D3 红态（revert 两文件）→ `out/p048_step9_red_d3.log` 3 failed；§7 登记 | ☑ |
| A-03 | P2 | 定向回归无工件 | 落 `out/p048_step9_directed_cache.log`（36P/1S）与 `_version_guard.log`（59P） | ☑ |
| A-04 | P2 | `db_loaded_at_max=null` → `"None"` 被当作已知；meta 顶层非 dict 抛 `AttributeError` | `_probe_provenance` 改 null/空 → `unknown`；非 dict → `unreadable`；T048-6 补两断言 | ☑ 11 passed |
| A-05 | P3 | T048-9 未含白名单文件耦合锚点 | 增 `cache_manager.py` 无 `provenance`、`data_bridge.py` 无 `pit_mask` 断言；历史未改动由 `git status` 守卫 | ☑ 11 passed |
| A-06 | P3 | T048-7 未测「缺 `loaded_at` 列」；PE 过滤失效仍通过 | 增缺列 DB 用例；PB 改为更新值，使 `None` 与 `PE` 期望分离 | ☑ 11 passed |
| A-07 | P3 | T048-6 未覆盖「meta 存在但签名缺字段」unknown | 增空签名与 null 两个断言 | ☑ 11 passed |
| A-08 | P3 | T048-8 自比较、未覆盖价格 | 增 `status()` 键名清单、`get_price_matrix` 逐位相等 | ☑ 11 passed |
| A-09 | P3 | 2 次全表 `MAX(loaded_at)` 扫描成本未披露 | IMPLEMENTATION I-2 与 CHANGELOG 增代价行 | ☑ |
| A-10 | P3 | IMPLEMENTATION 顺序守卫表述过强 | 改为 `v3.17.2 < v3.17.1 < v3.17.0`，并在 P-042d test_09 补显式断言 | ☑ 59 passed |
| A-11 | P3 | DESIGN / SESSION 变更记录顺序倒置 | 按版本号升序重排 | ☑ |
| A-12 | P3 | V-9「代码/文档 0 命中」口径过宽 | 限定为「新增代码 + README + CHANGELOG」，排除设计文档禁止条款语境 | ☑ |
| A-13 | P3 | `TypeError` 分支无设计依据、无测试 | IMPLEMENTATION I-1 增补「非 Series → `TypeError`」；T048-4 补断言 | ☑ 11 passed |

### 9.2 ADD 五维 + Iron Law

| # | 项 | 结果 | 状态 |
|---|---|---|---|
| V-48 | A-1 需求对齐 | D1/D3/D5/D6/D8 与 INV 逐条落地；§6③ 偏离如实 | ☑ |
| V-49 | A-2 证据充分性 | 关键行回源；A-02~A-04 补齐后证据链成立 | ☑ |
| V-50 | A-3 边界与不变式 | 白名单零越界；`cache_manager` / `data_bridge` / 外部包未改 | ☑ |
| V-51 | A-4 测试有效性 | T048 非恒真；红/绿/定向/全量工件齐全 | ☑ |
| V-52 | A-5 文档一致性 | 版本锚点 11 pin + 守卫；账本回填 | ☑ |
| V-53 | Iron Law | 无越界修改、无伪造证据、未知未呈现为已知（A-04 已修） | ☑ |

---

## 10. 验收结论

### 10.1 验收统计

| 类别 | 总数 | 通过 | 失败 | 待办 |
|------|------|------|------|------|
| 文档一致性 | 10 | 10 | 0 | 0 |
| 功能 | 13 | 13 | 0 | 0 |
| 接口 | 5 | 5 | 0 | 0 |
| 不变式 | 9 | 9 | 0 | 0 |
| 错误处理 | 5 | 5 | 0 | 0 |
| 兼容性 | 5 | 5 | 0 | 0 |
| ADD 审计 | 6 | 6 | 0 | 0 |
| **总计** | **53** | **53** | **0** | **0** |

> **统计口径（RULE-2）**：上表为 Step 10 收口时点（2026-12-13），53/53 全部通过；全量 2595 passed / 36 skipped / 0 failed（2046.85 s，`out/p048_step9_full.log`）。
>
> **规范形态**：① 章节号固定 `### 10.1 验收统计`；② 数值单元格 = 纯十进制整数；③ 逐行 `总数 = 通过 + 失败 + 待办`（10=10+0+0；13=13+0+0；5=5+0+0；9=9+0+0；5=5+0+0；5=5+0+0；6=6+0+0；总计 53=53+0+0）。

### 10.2 验收决定

- [x] **验收通过**：所有 P1 项通过，无阻塞性问题（0×P1；Step 10 ADD 审计 PASS_WITH_FIXES——4.0/5 档 B，4×P2 + 9×P3 已订正并复验；T048 11 passed；定向 36P/1S + 59P；全量 2595/36/0）
- [ ] **验收失败**：<无>

### 10.3 签字

| 角色 | 签字 | 日期 |
|------|------|------|
| 实施者 | 分步会话执行（Step 1-10，实施方基座 DeepSeek-V4.1-Flash） | 2026-12-13 |
| 审查者 | Step 10 ADD 审计：独立只读子代理（DeepSeek-V4.1-Flash，同基座降级已声明，Agent ID `d4816ca9`） | 2026-12-13 |

### 10.4 文档完整性

| 文档 | 存在 | 与实现一致 |
|------|------|----------|
| RESEARCH.md（v1.1 verified） | ☑ | ☑ |
| DESIGN.md（v1.2 verified） | ☑ | ☑ |
| IMPLEMENTATION.md（v1.1 verified） | ☑ | ☑ |
| CHECKLIST.md（本文件，v1.2 accepted） | ☑ | ☑ |
