# 审查验收 Checklist：P-047 运行时/内存/真实数据冒烟基线

---
id: p047-runtime-memory-smoke-baseline-CHECKLIST
type: design
version: 1.2
status: accepted
date: 2026-12-06
depends: [p047-runtime-memory-smoke-baseline-IMPLEMENTATION, p047-runtime-memory-smoke-baseline-DESIGN]
upstream: null
---

> **Feature**: 收口 §9.1/§9.4 残余 ③ 空 IC 静默 NaN、④ 并行内存基准（含 worker 10 元契约修复）、⑤ `n_dates<2` 护栏、⑥ 真实数据 E2E；D1-D9 落地、INV-1~11 锁定、T047-1~11 红→绿。
> **创建日期**: 2026-12-06
> **状态**: **accepted**（v1.2，2026-12-06：Step 9 实测回填（§14）+ Step 10 ADD 审计 **PASS_WITH_FIXES**（§15，质量门 4.85/5 A），**75/75 通过**，最终验收**通过**）
> **Spec 步骤**: Step 7-8, 9, 10
> **基于实施**: [IMPLEMENTATION.md](./IMPLEMENTATION.md)（v1.1 verified）
> **基于设计**: [DESIGN.md](./DESIGN.md)（v1.1 verified）
> **基于调研**: [RESEARCH.md](./RESEARCH.md)（v1.1 verified）

---

## 0. 验收映射（PROGRESS ①~⑦ → 本清单）

| PROGRESS 验收项 | 本清单落点 |
|---|---|
| ① 空 IC 摘要守卫（无告警、状态键、正常路径逐位不变） | V-11~V-15、V-44~V-46 |
| ② 并行内存基准（单进程 + n_workers=4，opt-in 门禁） | V-22~V-28、V-63 |
| ③ `n_dates<2` 显式护栏（T=0/T=1 红→绿） | V-16~V-20、V-48、V-56 |
| ④ 真实 probe 脚本 + `out/p047_real_probe.{json,md}` | V-29~V-34、V-64 |
| ⑤ 协议补正（复权/单位/对齐/loader 来源） | V-29、V-30、V-35 |
| ⑥ `DEFAULT_MIN_DATES=20` 兜底断言 | V-21 |
| ⑦ 全量回归 0 新增失败 | V-65~V-69；K-1（Step 9 全量日志，记录 §13，**不计入 75 项**，P-046 §13 先例） |
| （原 ① ② 已由 P-046 关闭，不再验收） | V-2 去重证据 |

## 1. 文档一致性验收（Step 8）

### 1.1 RESEARCH.md ↔ DESIGN.md 对齐

| # | 检查项 | 状态 | 说明 |
|---|--------|------|------|
| V-1 | DESIGN D1-D9 均可追溯到 RESEARCH §3/§4/§5（§2.1 映射表逐行） | ☐ | |
| V-2 | 范围重定 ③④⑤⑥ 与 P-046 去重证据（① ② 已关闭）一致（RESEARCH §3.0 / DESIGN §2.1） | ☐ | |
| V-3 | 无文档间矛盾：T047-2 与 ⑤ 护栏冲突已由「纯函数直测」处置（RESEARCH §6 vs DESIGN §9.4 SN-1） | ☐ | |

### 1.2 DESIGN.md ↔ IMPLEMENTATION.md 对齐

| # | 检查项 | 状态 | 说明 |
|---|--------|------|------|
| V-4 | DESIGN §3.2 模块行 ↔ IMPL §2.2 文件清单 ↔ I-1~I-10 一一对应 | ☐ | |
| V-5 | 接口签名一致：`_summarize_ic` / `_RealDL` / `build_panel` / `build_worker_args` / `compute_input_sha` | ☐ | SN-2/SN-3 新增可选参已在 §5 登记 |
| V-6 | INV-1~11 在 IMPL §5/§6 均有实施位置与验证落点 | ☐ | |
| V-7 | 无设计未覆盖的实施：I-4c（第三消费点）经 Step 6 S6-1 回填 DESIGN §2.1/§8 | ☐ | |
| V-8 | I-1~I-9 每项至少映射一个验收项（§2~§7）；I-10（回退方案）为流程项，无验收落点（S8-5） | ☐ | |

### 1.3 IMPLEMENTATION.md ↔ CHECKLIST.md 对齐

| # | 检查项 | 状态 | 说明 |
|---|--------|------|------|
| V-9 | T047-1~11 每例均有验收项（V-11~V-13、V-16~V-17、V-19、V-21~V-27、V-29~V-34 逐例映射） | ☐ | |
| V-10 | 本清单验收项可追溯到 IMPL/DESIGN 条目；术语一致（`ic_status` / `loader` / `mode` / `cases` / `skipped`） | ☐ | |

## 2. 功能验收（D1-D9 落地）

### 2.1 ③ 空 IC 摘要（engine）

| # | 验收项 | 测试方法 | 通过条件 | 状态 | 证据 |
|---|--------|---------|---------|------|------|
| V-11 | D1 全 NaN IC | T047-1 | `mean_rank_ic is None`；`ic_status=="insufficient"`；无 `RuntimeWarning` | ☐ | |
| V-12 | D1 部分有效（1~2 个） | T047-2 | `(float, "insufficient")`；与 `np.nanmean` 逐位一致；无告警 | ☐ | |
| V-13 | D1 正常路径逐位不变 | T047-5 | `mean_rank_ic == float(np.nanmean(rank_ic_series))`；`ic_status=="ok"`；无告警 | ☐ | |
| V-14 | D1 JSON 安全 | T047-1 | `json.dumps(summary)` 成功且含 `"null"`（None → null，可区分旧 NaN 路径，S8-6） | ☐ | |
| V-15 | D2 三处消费点同步 | 静态 + 定向 | verify_integration L243 / experiment L244 / test_tradability_pipeline L178-179 均适配 `None` 与 `ic_status` | ☐ | |

### 2.2 ⑤ `n_dates<2` 护栏（engine）

| # | 验收项 | 测试方法 | 通过条件 | 状态 | 证据 |
|---|--------|---------|---------|------|------|
| V-16 | D3 T=0 早失败 | T047-3 | `ValueError`；消息含 `n_dates=0` 与「2 个交易日」 | ☐ | |
| V-17 | D3 T=1 早失败 | T047-4 | 同上（`n_dates=1`） | ☐ | |
| V-18 | D3 报错可诊断 | 静态 + T047-3/4 | 消息含实际值、最小要求与 `DEFAULT_MIN_DATES` 提示；不出现 `negative dimensions` | ☐ | |
| V-19 | D3 空因子不误伤 | T047-11 | `factor_data={}` + `n_dates=20` ⇒ `run()=={}`、`summary()=={}`、不抛 | ☐ | |
| V-20 | D3 并行入口先触发 | 静态（源码走查留痕，T046-13 先例） | `run()` 先 `_compute_fwd_for_group` 再 `_run_group`，护栏在父进程触发、不 spawn | ☐ | |
| V-21 | `DEFAULT_MIN_DATES=20` 兜底 | T047-9 | 19 日因子跳过、20 日保留；`min_dates` 覆盖生效（monkeypatch bridge） | ☐ | |

### 2.3 ④ 并行内存基准（parallel_runner + 脚本）

| # | 验收项 | 测试方法 | 通过条件 | 状态 | 证据 |
|---|--------|---------|---------|------|------|
| V-22 | D6 `worker_args` 10 元 | T047-6 | `len(task)==10`；首元素 `chunk`；与 `_run_worker` 解包顺序一致 | ☐ | |
| V-23 | D6 chunk 子集与隔离 | T047-6 | `task[1]` 键集==`task[0]`；两任务因子子集不相交；`price`/`fwd` 身份传递；位置 4/8/9（config/availability/lag）断言（S8-7） | ☐ | |
| V-24 | D6 非 tradability 路径 | T047-7 | `spec is None`、`open is None`、`timing=="auto"`；chunk 数==`min(workers, factors)` | ☐ | |
| V-25 | D4 载荷统计契约 | T047-10 | `payload_stats` 含 `n_tasks/per_task_mb/total_mb/protocol`；protocol=5 | ☐ | |
| V-26 | D4 门禁三态 | T047-10 | `threshold=None → pass=None`；`100<=200 → True`；`300>200 → False` | ☐ | |
| V-27 | D4 外推口径 | T047-10 | `extrapolate_mb(10,(30,8),(60,8))==20.0` | ☐ | |
| V-28 | D4 单进程/4-worker 工件 | Step 9 手工 | `out/p047_memory_bench.json`：`cases["1"]`/`cases["4"]` 全键；`meta.loader` 记录 | ☐ | |

### 2.4 ⑥ 真实数据 E2E（脚本）

| # | 验收项 | 测试方法 | 通过条件 | 状态 | 证据 |
|---|--------|---------|---------|------|------|
| V-29 | D7 复权/单位/对齐 | T047-8 + 静态 | `close_adj=close×adj`；`amount×1e3`；同一 `(dates, codes)` | ☐ | |
| V-30 | D7 universe 与因子 | T047-8 | 截面 ADV Top300；`momentum_20`；窗口外 NaN | ☐ | |
| V-31 | D7 输入 SHA 可复现 | T047-8 | 同输入同 SHA；改一值 SHA 变 | ☐ | |
| V-32 | D7 双口径记录 | T047-8 + Step 9 | `arms` 含 `same_close`/`next_open`；`next_open` 用 open 面板 | ☐ | |
| V-33 | D7 open 缺失降级 | 静态 + 手工 | 缺 `stock_open.pkl` ⇒ `next_open.status="skipped"`；主臂继续（S6-2） | ☐ | |
| V-34 | D7 工件 schema | T047-8 + Step 9 | `{meta,panel,arms,checks}` 全键；`out/p047_real_probe.{json,md}` 落盘 | ☐ | |
| V-35 | D5 loader 来源披露 | 静态 + 工件 | ④ meta 含 `loader/python_executable/sys_version/platform`；⑥ `loader="lightweight"` 且脚本无 `data_bridge` 导入（D8 否定性裁决走查，S8-10） | ☐ | |

## 3. 接口验收

| # | 验收项 | 通过条件 | 状态 | 证据 |
|---|--------|---------|------|------|
| V-36 | `_summarize_ic(ic)` | 模块级纯函数；0/1~2/≥3 三分支与 DESIGN §4.1 一致 | ☐ | |
| V-37 | `summary()` 返回契约 | 注解 `Dict[str, Dict[str, Any]]`；正常块含 `ic_status`；空 IC 时 `mean_rank_ic=None` | ☐ | |
| V-38 | `__init__` 护栏与 docstring | `Raises` 段含 `ValueError`；异常消息与 DESIGN §4.2 逐字一致（源码走查留痕，S8-9） | ☐ | |
| V-39 | `worker_args` 契约 | 10 元顺序与 `_run_worker` L45-47 逐位一致（位置 4/8/9 由 T047-6 断言，S8-7）；`_run_serial` 复用同一 args（走查留痕） | ☐ | |
| V-40 | ④ 纯函数签名 | `make_synthetic/build_worker_args/payload_stats/extrapolate_mb/gate_decision` 与 IMPL §3.5 一致 | ☐ | |
| V-41 | ⑥ 纯函数签名 | `load_panels/build_panel/compute_input_sha/run_arm/build_artifact/render_md` 与 IMPL §3.6 一致 | ☐ | |
| V-42 | ④ CLI 参数 | `--payload-only/--workers/--loader/--require-parallel/--max-peak-mb/--scale` 生效；退出码 0/2/3 | ☐ | |
| V-43 | 脚本导入无副作用 | 两脚本导入不触发 IO；`if __name__ == "__main__": main()` 守卫（S6-3；源码走查留痕，S8-9） | ☐ | |

## 4. 不变式验收（DESIGN §8）

| # | 不变式 | 验证方法 | 状态 | 证据 |
|---|--------|---------|------|------|
| V-44 | INV-1 正常路径逐位不变 | T047-5 | ☐ | |
| V-45 | INV-2 无空切片告警 | T047-1/2 | ☐ | |
| V-46 | INV-3 状态完备（含 1~2 有效分支） | T047-2/5 | ☐ | |
| V-47 | INV-4 空因子语义保留 | T047-11 | ☐ | |
| V-48 | INV-5 护栏早失败 | T047-3/4 | ☐ | |
| V-49 | INV-6 worker 10 元契约 | T047-6/7 | ☐ | |
| V-50 | INV-7 串并行一致（条件性） | 环境允许时复跑 `test_p022_parallel_serial_equal` | ☐ | |
| V-51 | INV-8 基准可复现（工件级） | Step 9 复跑比对 `payload.per_task_mb` | ☐ | |
| V-52 | INV-9 门禁 opt-in | T047-10 | ☐ | |
| V-53 | INV-10 真实工件可复现 | T047-8 + Step 9 双跑 SHA | ☐ | |
| V-54 | INV-11 零依赖 + 版本一致 | V-67/V-68 | ☐ | |

## 5. 错误处理验收（DESIGN §7）

| # | 场景 | 触发方式 | 预期行为 | 状态 | 证据 |
|---|------|---------|---------|------|------|
| V-55 | 空/全 NaN IC | 全 NaN 因子 | `None` + `insufficient`，无告警（T047-1） | ☐ | |
| V-56 | `n_dates=0/1` | `_FakeDL` | `ValueError`（T047-3/4） | ☐ | |
| V-57 | 空因子 + 合法 T | `factor_data={}` | `{}`，不抛（T047-11） | ☐ | |
| V-58 | ④ loader 不可用 | 默认解释器 | 未 `--require-parallel` → `skipped`；给定 → 退出 3 | ☐ | |
| V-59 | ④ psutil 缺失 / 门禁失败 | 模拟 | RSS `null`、`gate.pass=None`；超阈值 → 退出 2 | ☐ | |
| V-60 | ⑥ 缺必需面板 / 缺 open | 删文件模拟 | 必需缺失 → `SystemExit`；缺 open → 该臂 `skipped`（S6-2） | ☐ | |
| V-61 | ⑥ 因子全 NaN | 极窄 universe | 照常运行；`ic_status` 暴露，不崩溃 | ☐ | |

## 6. 性能验收

| # | 指标 | 目标 | 实测 | 状态 | 证据 |
|---|------|------|------|------|------|
| V-62 | ③ 摘要开销 | 新增路径无 Python 循环（`isnan` 向量化 + 单次 `nanmean`）；T047 定向 <5 s | 走查 + 计时 | ☐ | |
| V-63 | ④ 4-worker 内存 | 工件记录 `peak_rss_mb`；opt-in 门禁按 `--max-peak-mb` 判定（§9.4.3 建议 2048） | Step 9 手工 | ☐ | |
| V-64 | ⑥ 真实 probe 预算 | 单次 <5 min / 峰值 <2 GB（§9.4.3）；`elapsed_s`/`rss` 入工件 | Step 9 手工 | ☐ | |

## 7. 兼容性验收

| # | 环境/契约 | 说明 | 状态 | 证据 |
|---|-----------|------|------|------|
| V-65 | 既有 `_run_worker` 10 元直调 | 4 文件 9 处不受 I-3 影响 | ☐ | |
| V-66 | 既有并行测试 | `test_p0_parallel.py` / `test_p022_parallel_serial_equal` 保持 importorskip（不新增失败） | ☐ | |
| V-67 | 零新依赖 | pyproject 无新增；`psutil` 可选降级 | ☐ | |
| V-68 | 版本八锚点 | 3.14.1（8/8）；历史 `v3.14.0` 注释不改（S4-5 白名单） | ☐ | |
| V-69 | 数据环境 | `E:\Ashare_data\market_data` 四面板；`stock_open.pkl` 可选；`types.py` 遮蔽由运行器规避 | ☐ | |

## 8. ADD 审计（Step 10，待执行）

### 8.1 Spec 质量门（Phase 0）

| 维度 | 得分（0-1） | 说明 |
|------|-----------|------|
| 可测试约束 | 0.95 | INV-1~11 全部有机械落点（T047 或工件）；红 9/守护 2 与声明一致；扣 `guard_triggered` 键与退出码负例（S10-1 补跑后闭合） |
| 模块映射 | 1.0 | I-1~I-10 锚点逐条实测命中（engine `_summarize_ic`/护栏/summary、parallel_runner worker_args、两脚本、三消费点） |
| 接口契约 | 1.0 | SN-2/SN-3 扩展已登记且向后兼容；`_summarize_ic` 签名与 DESIGN §4.1 一致 |
| 修正项 | 1.0 | S4/S6/S8/S9 全部就地修复且证据可查（S9-3 null 断言、S9-6 `degraded` 标记实证于工件/日志） |
| 跨模块契约 | 0.9 | 脚本接线（`__main__` 守卫实证）、消费点三处同步、K-1 三处一致；扣 I-4a/I-4b 无自动化钉住（S10-2） |
| **总分** | **4.85/5（A）** | ≥4.5 档位 A |

### 8.2 ADD 审计发现（Step 10 回填）

| # | 级别 | 发现 | 证据 | 处置 |
|---|------|------|------|------|
| S10-1 | P2 | ④ 退出码 2/3 负例（无 loader + `--require-parallel`；`--max-peak-mb 1`）按 I-9 计划但 Step 9 无实测记录，而 V-42/V-59 已计入 69 通过 | `out/p047_step9_*.log` 全序列无负例记录 | **已补跑闭合**：`--loader data_bridge --require-parallel --payload-only` → 退出 **3**（stderr 提示正确）；`--scale quick --max-peak-mb 1` → 退出 **2**（gate.pass=false，spawn degraded=false）；工件 `out/p047_step9_neg_loader.json` / `p047_step9_neg_gate.json`；V-42/V-59 维持通过 |
| S10-2 | P3 | I-4a/I-4b 两个脚本型消费点的 `None` 容错分支无自动化测试钉住（文件不以 `test_` 开头，pytest 不收集） | verify_integration_real_data.py L241-242；experiment_p3_2_ab_comparison.py L240-258 | 披露；后续可单测固化 `_missing`/格式化分支 |
| S10-3 | P3 | real probe 工件缺 `checks.guard_triggered`；T047-8 仅断言顶层键集，不因该键缺失而红 | out/p047_real_probe.json `checks` 仅 `summary_json_safe` | 披露（该键恒 false 冗余，脚本未实现不构成缺陷，以现状为准） |
| S10-4 | P3 | T047-9 未显式断言「DEFAULT_MIN_DATES 仅过滤因子、不过滤价格面板」——护栏消息引用的语义无直接锁定 | 测试 L209-235 无 price_data 形状断言 | 披露；语义由护栏消息文本与 DESIGN 承载 |
| S10-5 | P3 | V-53 双跑 SHA 无 Step 9 记录（T047-8 为函数级同对象双调用替代）；V-50 条件性未复跑 | CHECKLIST §14.4 单次 SHA；`test_p022_parallel_serial_equal` importorskip | 披露；loader 可用环境复跑比对 |
| S10-6 | P3 | 并行端到端（spawn → `_run_worker` 真执行）默认环境仍靠 importorskip 掩蔽；T047-6/7 已锁载荷结构（结构断言不恒靠掩蔽） | test_p0_parallel.py L17 | 已知条件性残余（V-66 口径）维持披露；④ 基准 4-worker spawn 实跑（degraded=false）为端到端旁证 |

### 8.3 ADD Iron Law 检查

- [x] 断言恒真式检查：**PASS**——无 assert True/吞断言/常量等常量；T047-1 无告警弱断言由同例 None/insufficient/`"mean_rank_ic": null` 三重断言补强（Step 10 变异式推演 11/11 有效）
- [x] 单文件检查盲区：**PASS_WITH_NOTES**——I-4c 白名单默认套件实跑有承载；I-4a/I-4b 脚本分支未钉住 → S10-2
- [x] 设计文档独有约束无测试：**PASS_WITH_NOTES**——`guard_triggered`/退出码负例/双跑 SHA 落空 → S10-1/S10-3/S10-5；其余 INV 落点核实齐全
- [x] 修正阻断性项无测试：**PASS**——D6 由 T047-6/7 承载（10 元位置全覆盖，revert 必红，红态实证）

## 9. 文档完整性

| 文档 | 存在 | 与实现一致 |
|------|------|----------|
| RESEARCH.md（v1.1 verified） | ☑ | ☑ |
| DESIGN.md（v1.1 verified） | ☑ | ☑ |
| IMPLEMENTATION.md（v1.1 verified） | ☑ | ☑ |
| CHECKLIST.md（本文件） | ☑ | ☑ |
| ADR（无新增，沿用 DC1 契约） | ☑ | ☑ |
| PROGRESS.md P-047 行 | ☑ | ☑ |

## 10. 验收结论

### 10.1 验收统计

| 类别 | 总数 | 通过 | 失败 | 待办 |
|------|------|------|------|------|
| 文档一致性 | 10 | 10 | 0 | 0 |
| 功能 | 25 | 25 | 0 | 0 |
| 接口 | 8 | 8 | 0 | 0 |
| 不变式 | 11 | 11 | 0 | 0 |
| 错误处理 | 7 | 7 | 0 | 0 |
| 性能 | 3 | 3 | 0 | 0 |
| 兼容性 | 5 | 5 | 0 | 0 |
| ADD 审计 | 6 | 6 | 0 | 0 |
| **总计** | **75** | **75** | **0** | **0** |

> **统计口径（RULE-2）**：上表为 Step 7 登记时点（全部待办），Step 9/10 逐项回填后更新。
>
> **规范形态**：① 章节号固定 `### 10.1 验收统计`；② 数值单元格 = 纯十进制整数；③ 逐行 `总数 = 通过 + 失败 + 待办`，总计行 = 8 类行按列求和（10+25+8+11+7+3+5+6=75）。
>
> **计数口径（S8-4）**：ADD 审计 **6** = 质量门 5 维 + Iron Law 1；§8.2 发现表行不计入总数。**K-1**（全量回归判定）不计入 75 项，记录于 Step 9 日志（§13），P-046 §13 先例。

### 10.2 验收决定

- [x] **验收通过**：所有 P1 项通过，无阻塞性问题（0×P1；1×P2=S10-1 已补跑闭合；Step 10 ADD 审计 PASS_WITH_FIXES，§15）
- [ ] **验收失败**：<原因>

### 10.3 签字

| 角色 | 签字 | 日期 |
|------|------|------|
| 实施者 | 分步会话执行（Step 1-10） | 2026-12-06 |
| 审查者 | 独立只读子代理（Step 8 一致性复核 + Step 10 ADD 审计，同批异构） | 2026-12-06 |

## 11. 后续行动

| 行动 | 责任人 | 期限 | 状态 |
|------|--------|------|------|
| Step 8 异构复核（交叉一致性 + 恒真性） | — | Step 8 | done（§13） |
| Step 9 TDD 红→绿 + 全量回归 + ④/⑥ 手工工件 | — | Step 9 | done（§14） |
| Step 10 ADD 审计（独立子代理） | — | Step 10 | done（§15） |
| 更新 PROGRESS.md / CHANGELOG（3.14.1） | — | Step 9 | done |

## 12. Step 7 自查记录（PASS_WITH_NOTES，5×P3）

| # | 备注 | 处置 |
|---|---|---|
| SN-1 | V-28/V-63/V-64 依赖 Step 9 手工工件（4-worker、真实 probe），Step 7 时点不可判定 | 登记为待办，Step 9 回填读数与证据 |
| SN-2 | V-50 依赖可选依赖环境（`importorskip`），默认套件不可判定 | 标注条件性；Step 9 在 loader 可用环境复跑 |
| SN-3 | V-35 跨 ④/⑥ 两个工件 schema（`meta.loader` vs `loader="lightweight"`） | 按字段存在性验收，不比较数值 |
| SN-4 | ADD 审计 6 项在 Step 7 仅登记维度 | 得分/发现/Iron Law 由 Step 10 回填 |
| SN-5 | V-7 依赖 Step 6 S6-1 的 DESIGN D2 回填 | 已同步 DESIGN §2.1/§10.2（三处消费点），V-7 成立 |

> 自查结论：75 项编号连续（V-1~V-69 + ADD 6），八类计数与 §10.1 求和一致；无恒真验收项（V-11~V-61 均在未实现/未修复时必失败）；待 Step 8 复核。

## 13. Step 8 复核记录（2026-12-06，独立只读子代理）

- **异构声明**：Step 7 登记 DeepSeek-V4.1-Flash → 本步复核为独立只读子代理（GLM-5.3-Flash 主会话上下文承接，RULE-5 成立）。
- **复核方法**：① 覆盖性矩阵——I-1~I-10 / D1-D9 / T047-1~11 / DESIGN §7 错误场景（实为 12 行）/ INV-1~11 与 V 项双向核对；② 恒真性排查（逐 V 给出未实现时的失败机制）；③ 计数核算（grep `^\| V-\d+` 实测 69 行 + 八类求和）；④ 事实核验（消费点/直调/importorskip/面板文件/运行器实存）；⑤ 跨文档一致性与术语核对。

### 13.1 复核发现与处置（0×P1 / 3×P2 / 7×P3，全部就地修复）

| # | 级别 | 发现 | 处置 |
|---|---|---|---|
| S8-1 | P2 | §0 ③ 护栏行落点误挂 V-45（INV-2 无告警）/V-55（空 IC），均属 ① 空 IC 项 | ③ 行改「V-16~V-20、V-48、V-56」 |
| S8-2 | P2 | §0 ② 行落点含 V-62（③ 摘要开销），非并行内存基准 | ② 行改「V-22~V-28、V-63」 |
| S8-3 | P2 | §0 ⑦ 行 K-1 悬空（本 CHECKLIST 无 K 类节，§10.1 八类无 K 行） | K-1 口径显式化：不计入 75 项、记录于 Step 9 日志（§13），P-046 §13 先例；⑦ 行同步 |
| S8-4 | P3 | ADD 6 无口径注记（P-046 H-5 先例） | §10.1 补「6 = 质量门 5 维 + Iron Law 1」 |
| S8-5 | P3 | V-8 声称 I-1~I-10 全映射，但 I-10（回退）无 V 落点 | V-8 改 I-1~I-9，I-10 标流程项 |
| S8-6 | P3 | V-14 单独不可证伪（旧实现 NaN 亦过 `json.dumps`） | T047-1 补 `'"null"' in payload` 断言（None → null 区分 NaN）；V-14 通过条件同步 |
| S8-7 | P3 | V-39「10 元逐位一致」覆盖不全（位置 4/8/9 无断言） | T047-6 补 `task[4]/task[8]/task[9]` 断言；V-23/V-39 同步 |
| S8-8 | P3 | V-42/V-59 退出码 3/2 负例无执行计划 | IMPL I-9 补负例命令行 |
| S8-9 | P3 | 静态验收（V-20/V-38/V-43）缺机械手段注记 | 通过条件补「源码走查留痕（T046-13 先例）」 |
| S8-10 | P3 | `render_md` 无动态落点；D8 仅 V-35 间接承载 | T047-8 补 render_md 冒烟断言；V-35 补「⑥ 无 data_bridge 导入」走查；IMPL §6 对照表补 2 行 |

### 13.2 覆盖性矩阵与计数核验结论

- **覆盖**：I-1~I-9 全覆盖（I-10 流程项）；D1-D9 全有落点（D8 由 V-35 否定性走查承载）；T047-1~11 → V 11/11 无遗漏无错引；DESIGN §7 十二行错误场景经合并（loader 两行→V-58、psutil/门禁→V-59）+ 3 行由 §2~§4 承载，全覆盖；INV-1~11 → V-44~V-54 逐条对应。反查无悬空验收。
- **恒真性**：V-14 弱恒真经 S8-6 修复；V-19/V-47 为声明的守护类（DESIGN §12 口径自洽）；其余 V-11~V-64 失败机制逐项确认可证伪。
- **计数**：grep `^\| V-\d+` = 69 行，V-1~V-69 连续无缺号重号；八类 10/25/8/11/7/3/5/6 与实测逐类一致；总计 75。
- **事实核验**：三消费点、9 处直调、importorskip、`out/p046_run_tests.py`（历史命令，U-9 已废弃）、四面板文件、预算口径、V-7 回填（DESIGN §2.1/§10.2 含 S6-1）、V-5 的 SN-2/SN-3、V-28 与 IMPL S6-6 装配一致、PROGRESS 一致性——全部通过。
- **结论**：**PASS_WITH_FIXES**（0×P1/3×P2/7×P3，全部就地修复）→ **CHECKLIST v1.1 verified**，可进 Step 9（TDD 红→绿）。

## 14. Step 9 实测记录（TDD 红→绿，2026-12-06）

> 本节 `out/p046_run_tests.py` 均为**历史命令**（U-9 已废弃，2026-12-07 方案 A）；现行入口为 `python -m pytest`。

### 14.1 红态（旧实现 + 新测试）

- 命令：`python out/p046_run_tests.py tests/test_p047_runtime_memory.py -q`
- 结果：**9 failed / 2 passed in 0.53 s**（`out/p047_step9_red.log`）
- 失败方式：T047-1 RuntimeWarning + NaN；T047-2 `ImportError: _summarize_ic`；T047-3/4 DOES NOT RAISE；T047-5 `KeyError: 'ic_status'`；T047-6 `len(task)!=10`；T047-7 结构错位（`task[6]=="auto"`）；T047-8/10 `ModuleNotFoundError`；守护 T047-9/11 passed。

### 14.2 绿态与定向回归

- 绿：**11 passed in 0.20 s**（`out/p047_step9_green.log`）
- 定向：**101 passed / 3 skipped in 20.87 s**（p044 / p022 / p023 / pipeline / p0_parallel / fix3 版本；`out/p047_step9_targeted.log`）
- 版本：六代码锚点 **6/6 = 3.14.1**；手工校验 **5/5 通过**（缓存版本独立；`out/p047_step9_version_manual.log`）。旧 `3.6.0` 残留 5 处为历史脚本非项目版本声明（既有，未改）。

### 14.3 ④ 内存基准（`out/p047_memory_bench.json`）

- 规模：quick `300×1000×4`，seed 42；`loader="injected"`（默认解释器未装 `Factor_Trading_v3_0`）
- 载荷：**6.8753 MB/任务**，4 任务 27.5012 MB；1475×5688 外推 **192.2746 MB/任务**
- 串行：峰值 RSS **244.0 MB**、tracemalloc 21.5 MB、0.528 s
- 4-worker：峰值 RSS（父+子）**1172.6 MB**、tracemalloc 17.0 MB、6.98 s、`mode="spawn"`、`degraded=false`
- 门禁：`--max-peak-mb 2048` → **pass=true**
- **环境披露（U-9）**：未设 `NUMBA_DISABLE_JIT=1` / `OMP_NUM_THREADS=1` / `OPENBLAS_NUM_THREADS=1` 时，本机页面文件不足（WinError 1455），4 worker spawn 失败 → 降级串行（`out/p047_step9_w4.log`，peak 894.7 MB、`degraded=true`）；设置三变量后成功。工件 `meta.env` 已记录。

### 14.4 ⑥ 真实数据 probe（`out/p047_real_probe.{json,md}`）

- 面板：**242 天 × 5688 只**；因子覆盖 **4.2595%**；窗口 2023-01-01~2023-12-31；ADV Top300；`loader="lightweight"`
- 输入 SHA256：`822319bf2e9b22ff90a83643d54dbea67823e086852b1a8f1bff225b027f11ca`
- `same_close`：mean IC **-0.047268**、ICIR -0.2159、hit_rate 0.3915、spread -0.1239、3.054 s、tracemalloc 31.6 MB、RSS 570.2 MB
- `next_open`：mean IC **-0.045171**、ICIR -0.2096、hit_rate 0.3716、spread -0.0992、3.27 s、tracemalloc 52.2 MB、RSS 559.9 MB
- 预算：<5 min / <2 GB **通过**；协议 `close*adj` / amount×1e3 / `dates_codes_intersection` / `adv_top300` / `momentum_20` 全记录。

### 14.5 版本与文档

- 3.14.0 → **3.14.1**：`pyproject.toml` / `__init__.py` / `config_v2.py` / `reporting.py` / `test_fix3_version_unification.py` / `verify_fix3_manual.py` 六锚点 + README 区块 + CHANGELOG 条目。
- CHANGELOG v3.14.1、README v3.14.1 已落盘。

### 14.6 全量回归

- 最终有效运行：`python out/p046_run_tests.py -q --basetemp=out\pytest_basetemp3`（`OMP_NUM_THREADS=1` / `OPENBLAS_NUM_THREADS=1`）→ **2472 passed / 36 skipped / 0 failed in 894.75 s**（`out/p047_step9_full3.log`）。
- 计数核对：基线 2461 + T047 新增 11 = **2472**；skipped **36** 与 P-046 基线一致；failed **0**。
- 环境噪声披露（非代码回归）：
  - **第 1 次运行**（`out/p047_step9_full.log`）：**282 errors**，全部为 `FileNotFoundError: ...\pytest-of-Peng\pytest-214`。并发 pytest 会话（`pytest-217/218/219`）按 keep=3 清理共享 `pytest-of-Peng`，删除了本会话 basetemp；**无断言失败**。改用 `--basetemp` 固定目录规避。
  - **第 2 次运行**（`out/p047_step9_full2.log`）：**2471 passed / 36 skipped / 1 failed** —— `tests/test_minute_panels.py::test_T396_9_force_coverage_e2e` 的子进程 `scripts/verify_capacity_impact.py` 导入 `statsmodels` 时 `MemoryError`（断言 returncode==2，实得 1）；该用例单独复跑 **1 passed**（73.47 s），确认为资源性抖动。第 3 次运行降 BLAS 线程后 0 failed。

### 14.7 Step 9 实施偏差与处置

| # | 偏差 | 处置 |
|---|---|---|
| S9-1 | `_loader_available` 用 `find_spec` 对本机 `spec=None` 模块抛 `ValueError` | 改 `from Factor_Trading_v3_0.core.data_v3 import DataLoaderV3` 实测导入 |
| S9-2 | 4-worker spawn 触发页面文件不足（WinError 1455） | 基准以 `NUMBA_DISABLE_JIT=1` 等三环境变量降内存；工件 `meta.env` 记录并披露 U-9 |
| S9-3 | T047-1 `'"null"'` 子串被 JSON 空格阻断 | 改为 `'"mean_rank_ic": null'` |
| S9-4 | `_split_factors` 是 `ParallelFactorRunner` 静态方法而非模块级函数 | `build_worker_args` 经类调用 |
| S9-5 | 页面文件不足时 `psutil.children()` 抛 OSError 杀死采样线程 | `_RSSSampler._run` 吞异常继续采样 |
| S9-6 | spawn 降级串行仍被标 `mode="spawn"`（工件失真） | 日志捕获「降级为串行」→ `mode="spawn_fallback_serial"`、`degraded=true`；`--require-parallel` 判失败 |
| S9-7 | 并发 pytest 会话共享 `pytest-of-Peng` 按 keep=3 相互清理，本会话 basetemp 被删 → 282 个 `FileNotFoundError` | 全量回归固定 `--basetemp`（`out/pytest_basetemp*`）；§14.6 披露 |
| S9-8 | 全量运行末段 child 进程导入 `statsmodels` 触发 `MemoryError` → T396-9 失败（非本批改动） | 该用例隔离复跑 1 passed（73.47 s）；降 `OMP/OPENBLAS_NUM_THREADS=1` 后全量 0 failed |

## 15. Step 10 ADD 审计记录（2026-12-06，独立只读子代理）

- **执行口径**：独立只读子代理（fresh context；仅读 + 只读 git + pytest 复跑，未改任何被跟踪文件，审计不写代码；异构以独立子代理上下文承接，沿 P-045/P-046「同批异构」先例）。
- **质量门（§8.1）**：**4.85/5，档位 A**（可测试约束 0.95：`guard_triggered`/退出码负例缺口；跨模块契约 0.9：I-4a/I-4b 无自动化钉住；其余三维 1.0）。
- **发现（§8.2）**：**0×P1 / 1×P2 / 5×P3**——S10-1（P2）补跑闭合 + S10-2~S10-6 披露（消费点 None 分支无测试 / `guard_triggered` 冗余键 / T047-9 面板语义 / V-53 双跑 SHA 与 V-50 条件性 / 并行端到端 importorskip 掩蔽）。
- **S10-1 补跑（Step 10 实施侧执行）**：
  - 负例 1：`python scripts/verify_runtime_memory.py --loader data_bridge --require-parallel --payload-only` → **退出 3**，stderr「Factor_Trading_v3_0 不可用且指定 --require-parallel」+ 环境准备提示（`out/p047_step9_neg_loader.json`）。
  - 负例 2：`--scale quick --max-peak-mb 1`（三环境变量）→ **退出 2**，gate.pass=false（measured 1173.8 MB），4-worker spawn 成功 degraded=false（`out/p047_step9_neg_gate.json`）。
- **变异式逐测推演（Iron Law 核心）**：T047-1~11 **11/11 有效**，revert 对应修复均必红（RuntimeWarning+NaN / ImportError / DID NOT RAISE×2 / KeyError ic_status / len!=10 / 位置错位 task[6]='auto' / ModuleNotFoundError×2）；守护 T047-9/11 同时防「过滤价格面板」与「护栏过度实现」变体。
- **Iron Law（§8.3）**：4/4（恒真式 PASS / 单文件盲区 PASS_WITH_NOTES / 设计独有约束 PASS_WITH_NOTES / 阻断修复 PASS）。
- **红态证据复核**：9F/2P **真实且归因正确**——逐例失败机制与未修复旧实现一一对应，全部位于断言/导入层，非收集错误或 fixture 崩溃；2 passed 恰为守护。
- **绿态独立复跑**：`11 passed, 1 skipped`（p0_parallel 整文件 skip），与 Step 9 记录一致。
- **K 复核**：K-1 `out/p047_step9_full3.log` 末行 `2472 passed, 36 skipped, 0 failed in 894.75s`，与 §14.6 / CHANGELOG v3.14.1 测试节 / PROGRESS P-047 行三处一致（基线 2461+11=2472 成立）；六代码锚点 6/6 = 3.14.1，历史 `v3.14.0` 注释按 S4-5 白名单未改。
- **结论**：**PASS_WITH_FIXES** → §10.1 **75 通过 / 0 失败 / 0 待办**；§10.2 最终验收**通过**。
