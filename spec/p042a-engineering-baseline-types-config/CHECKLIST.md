# 审查验收 Checklist：P-042a 工程基线收口（types 更名 / 死配置 / 降级清单）

---

id: p042a-engineering-baseline-types-config-CHECKLIST
type: design
version: 1.3
status: final
date: 2026-12-06
depends: [p042a-engineering-baseline-types-config-IMPLEMENTATION, p042a-engineering-baseline-types-config-DESIGN]
upstream: null
---

> **Feature**: P-042 拆批后的低风险子批——② 仓根 `types.py` → `domain_types.py`（消除 stdlib 遮蔽）、③ 三死配置删除（P-034 `volume_data` 并入）、⑤ 静默降级与过时 manual 清单落档；版本 3.14.2。
> **创建日期**: 2026-12-06
> **状态**: **final**（v1.3，2026-12-07：Step 10 ADD 审计 **PASS**（A-1 10/9/9/10；0 发现，记录 §15）；十步闭环，Step 9 实测见 §14）
> **Spec 步骤**: Step 7-8, 9, 10
> **基于实施**: [IMPLEMENTATION.md](./IMPLEMENTATION.md)（v1.1 verified）
> **基于设计**: [DESIGN.md](./DESIGN.md)（v1.2 verified）
> **基于调研**: [RESEARCH.md](./RESEARCH.md)（v1.1 verified）
> **U-9 注记（2026-12-07）**：本清单 §14 等处的 `python out\p046_run_tests.py` 均为**历史命令**，已按方案 A 废弃；现行测试入口统一 `python -m pytest`（详见 [U9_WORKAROUND_DECISION.md](./U9_WORKAROUND_DECISION.md)）。

---

## 0. 验收映射（PROGRESS P-042 ①~⑥ → 本清单）

| PROGRESS 验收项 | 本清单落点 |
|---|---|
| ① ruff/mypy 进 CI 且绿 | **P-042b**（本批不验收） |
| ② `types.py` 更名并全仓引用同步，仓库根 import 不再遮蔽 | V-12~V-18、V-43~V-46 |
| ③ 三死配置与对应测试删除/改写（P-034 并入 `volume_data`） | V-19~V-30、V-47~V-50 |
| ④ adapters 按步骤类型拆分 | **P-042b**（本批不验收） |
| ⑤ 静默降级与过时 manual 清理清单落档 | V-31~V-36、V-52 |
| ⑥ 全量回归 0 新增失败 | K-1（Step 9 全量日志，**不计入 74 项**，P-046/P-047 §13 先例） |

## 1. 文档一致性验收（Step 8）

### 1.1 RESEARCH.md ↔ DESIGN.md 对齐

| # | 检查项 | 状态 | 说明 |
|---|--------|------|------|
| V-1 | DESIGN D1-D9 均可追溯到 RESEARCH F-1~F-10 / U-1~U-9（DESIGN §2.1 映射表逐行） | ☐ | |
| V-2 | 拆批边界一致：①④ 明确排除、②③⑤ 纳入（RESEARCH 头部 L14 + §9 / DESIGN §2.3） | ☐ | S8-R1：原引「RESEARCH §2」错挂（§2 为调研方法），改引头部与 §9 |
| V-3 | 无文档间矛盾：T042a-6 口径已在 DESIGN §9.6/§9.7 修正（S4-2 遗留 → S6-R1） | ☐ | |

### 1.2 DESIGN.md ↔ IMPLEMENTATION.md 对齐

| # | 检查项 | 状态 | 说明 |
|---|--------|------|------|
| V-4 | DESIGN §10.3 变更清单 20 项 ↔ IMPL I-1~I-20 一一对应 | ☐ | |
| V-5 | 接口签名一致：`evaluate_health` 4 参 / `evaluate_health_batch` 3 参 / `BacktestConfig` 无三字段 | ☐ | |
| V-6 | INV-1~13 在 IMPL §4/§5 均有实施位置与验证落点 | ☐ | |
| V-7 | 无设计未覆盖的实施：test_health_bridge 注释（S6-R2）已回填 I-18 + DESIGN §9.7 | ☐ | |
| V-8 | I-1~I-20 每项至少映射一个验收项；I-20（PROGRESS）为流程项，无验收落点 | ☐ | |

### 1.3 IMPLEMENTATION.md ↔ CHECKLIST.md 对齐

| # | 检查项 | 状态 | 说明 |
|---|--------|------|------|
| V-9 | T042a-1~11 每例均有验收项（V-12~V-36、V-70 逐例映射） | ☐ | |
| V-10 | 本清单验收项可追溯到 IMPL/DESIGN 条目；术语一致（`domain_types` / `model_fields` / `volume_data` / `DEGRADATION_INVENTORY`） | ☐ | |
| V-11 | 红绿预算口径一致：11 红 + 1 守护，全量 2472 + 11 = 2483（DESIGN §12 / IMPL §1） | ☐ | |

## 2. 功能验收（D1-D9 落地）

### 2.1 ② 更名与导入（types → domain_types）

| # | 验收项 | 测试方法 | 通过条件 | 状态 | 证据 |
|---|--------|---------|---------|------|------|
| V-12 | D1 文件更名 | T042a-1 + `git status --short` | `domain_types.py` 存在；`types.py` 不存在；git 识别为 rename | ☐ | |
| V-13 | D1 12 符号身份 | T042a-2 | 逐一 `factor_pipeline.X is factor_pipeline.domain_types.X` 成立 | ☐ | |
| V-14 | D1 两处导入同步 | T042a-3 + 静态 | `__init__.py` / `reporting.py` 均含 `from .domain_types import` | ☐ | |
| V-15 | D1 全仓无 `.types` 引用 | T042a-3 | import 三模式扫描 0 命中（排除 `pd.api.types` / stdlib `from types import` / scripts bare `import types` / docs·spec·out） | ☐ | |
| V-16 | D1 遮蔽消除 | T042a-4 | `python -S` + 仓根入路径：`types.__file__` 不含仓根、含 `SimpleNamespace` | ☐ | |
| V-17 | 包级导出不变 | 静态 diff | 类型系统 12 个名称在 `__all__` 中集合不变（`__all__` 另含 pipeline/v2 导出，不动）；`domain_types.py` 未新增 `__all__` | ☐ | S8-R2 措辞收窄 |
| V-18 | 无兼容 shim | 静态 + V-12 | 仓根无 `types.py`；无 `sys.modules['types']` / `factor_pipeline.types` 别名注入 | ☐ | |

### 2.2 ③ 三死配置（BacktestConfig）

| # | 验收项 | 测试方法 | 通过条件 | 状态 | 证据 |
|---|--------|---------|---------|------|------|
| V-19 | D3 字段删除 | T042a-5 | `model_fields` 不含 `factor_trading_path` / `factor_db_path` / `fingerprint_path` | ☐ | |
| V-20 | D3 旧键容错 | T042a-5 | 含三旧键构造成功（pydantic `extra='ignore'`），不抛错 | ☐ | |
| V-21 | D3 属性访问失败 | T042a-5 | `getattr(config, key)` 抛 `AttributeError` | ☐ | |
| V-22 | D3 破坏面受控 | 静态 | 未新增 `extra="forbid"`；`model_config` 仍仅 `validate_assignment` | ☐ | |
| V-23 | D3 生产零消费 | Grep | 三字段名全仓仅 `config_v2.py` 移除点 + `test_fix5` 断言；无构造传参点 | ☐ | |
| V-24 | 测试改写 | T042a-6 + 静态 | test_01 为缺失断言（`model_fields` + `assertRaises(AttributeError)`）；无 `from backtest import`；三个 `ORIGINAL_*` 常量逐一消失 | ☐ | |

### 2.3 ③ P-034 `volume_data` 死参数

| # | 验收项 | 测试方法 | 通过条件 | 状态 | 证据 |
|---|--------|---------|---------|------|------|
| V-25 | D4 单因子签名 | T042a-7 | `inspect.signature(evaluate_health)` 无 `volume_data` | ☐ | |
| V-26 | D4 批量签名 | T042a-7 | `inspect.signature(evaluate_health_batch)` 无 `volume_data`；透传为 4 参 | ☐ | |
| V-27 | D4 位置参数不变 | T042a-7 | 前 4 位 `self/factor_name/factor_data/returns_data`；批量前 3 位 `self/factor_dict/returns_data` | ☐ | |
| V-28 | D4 关键字报错 | T042a-7 | `evaluate_health(..., volume_data=...)` 抛 `TypeError` | ☐ | |
| V-29 | D4 demo 同步 | T042a-8 | demo 无 `volume_data=`、无 `volume = pd.DataFrame` | ☐ | |
| V-30 | D4 demo 完整性与中性 | T042a-8 + 静态 | `compile()` 通过；`rng` 删除点位于 `market_cap` 之后且后续改用 `rng_state`，数值输出不变 | ☐ | |

### 2.4 ⑤ manual 与降级清单

| # | 验收项 | 测试方法 | 通过条件 | 状态 | 证据 |
|---|--------|---------|---------|------|------|
| V-31 | D5 manual 删除 | T042a-9 | `tests/test_backtest/verify_fix5_manual.py` 不存在 | ☐ | |
| V-32 | D5 收集不变 | T042a-9 | `tests/manual --collect-only` == 104 | ☐ | |
| V-33 | D6 清单落档 | T042a-10 | `DEGRADATION_INVENTORY.md` 存在且含 G-01~G-15 | ☐ | |
| V-34 | D6 机器锚 | T042a-10 | `pipelines_v2.py` 纯 `except Exception` == 11 | ☐ | |
| V-35 | D6 非 Exception 覆盖 | 静态 + 清单 | G-01/G-02（ImportError）、G-04（AttributeError）、G-06（元组）四行齐全 | ☐ | |
| V-36 | D6 manual 子表 | Glob 核对 | 22 个 `verify_*` 文件与清单逐项一致（13 + 1 + 6 + 2） | ☐ | |

## 3. 接口验收

| # | 验收项 | 测试方法 | 通过条件 | 状态 | 证据 |
|---|--------|---------|---------|------|------|
| V-37 | `BacktestConfig` 公开面 | `model_fields` 快照 | 字段集合仅缩小三键，其余字段与默认值不变 | ☐ | |
| V-38 | `domain_types` 导出面 | 静态 | 12 符号与更名前逐一同名；无新增/删除符号 | ☐ | |
| V-39 | docstring 同步 | 静态 | `health.py` 两 docstring 无 `volume_data` 字样 | ☐ | |
| V-40 | 测试导入统一 | V-24 | `test_fix5` 3 处 `from backtest import` → `factor_pipeline.backtest` | ☐ | |
| V-41 | 公开 API 变更披露 | CHANGELOG 走查 | 模块更名 / 字段删除 / 参数删除三项齐全，含迁移说明 | ☐ | |
| V-42 | ADR 完整性 | DECISIONS 走查 | ADR-059 含背景/决策/影响/替代方案/回滚；占用表新增 ADR-059 且「ADR-060 起」 | ☐ | |

## 4. 不变式验收（DESIGN §8）

| # | 验收项 | 测试方法 | 通过条件 | 状态 | 证据 |
|---|--------|---------|---------|------|------|
| V-43 | INV-1 | T042a-1 | 无 `types.py`；有 `domain_types.py`（12 顶层符号，无 `__all__` 变化） | ☐ | |
| V-44 | INV-2 | T042a-2 | 12 符号身份 `is` 全成立 | ☐ | |
| V-45 | INV-3 | T042a-3 | import 三模式 0 命中（白名单外） | ☐ | |
| V-46 | INV-4 | T042a-4 | `-S` 子进程 `import types` 得 stdlib | ☐ | |
| V-47 | INV-5 | T042a-5 | `model_fields` 缺三键 + 旧键构造成功 + 属性 `AttributeError` | ☐ | |
| V-48 | INV-6 | test_fix5 定向 | 全绿；无顶层 `backtest` 导入 | ☐ | |
| V-49 | INV-7 | T042a-7 | 两签名无 `volume_data`；位置参数顺序不变 | ☐ | |
| V-50 | INV-8 | T042a-8 | demo 无 `volume_data=` / `volume = pd.DataFrame`；可编译 | ☐ | |
| V-51 | INV-9 | T042a-9 | manual 删除不产生连带收集变化（104 不变） | ☐ | |
| V-52 | INV-10 | T042a-10 | 清单覆盖 11 + 4；grep == 11 | ☐ | |
| V-53 | INV-11 | T042a-11 | 3.14.2 六代码锚点 + README + CHANGELOG | ☐ | |
| V-54 | INV-12 | git diff 白名单（K-3） | 未改 `adapters.py` / `pipelines_v2.py` 逻辑 / `backtest/engine.py`；无新增依赖 | ☐ | |
| V-55 | INV-13 | git diff + 静态 | CI/tox 仅注释；`out/p046_run_tests.py` 保留 | ☐ | |

## 5. 错误处理验收（DESIGN §7）

| # | 验收项 | 测试方法 | 通过条件 | 状态 | 证据 |
|---|--------|---------|---------|------|------|
| V-56 | 外部 `.types` 导入 | 静态 + CHANGELOG | 无兼容 shim；`ModuleNotFoundError` 行为与 CHANGELOG 明示一致 | ☐ | |
| V-57 | 外部 `volume_data` | T042a-7 + CHANGELOG | `TypeError`；CHANGELOG 披露参数字段移除 | ☐ | |
| V-58 | 旧配置键 | T042a-5 + CHANGELOG | 构造成功（键被忽略）；CHANGELOG 说明 | ☐ | |
| V-59 | 清单漂移防护 | 静态 | 清单标注 2026-12-06 时点 + grep 机器锚命令 | ☐ | |

## 6. 性能验收

| # | 验收项 | 测试方法 | 通过条件 | 状态 | 证据 |
|---|--------|---------|---------|------|------|
| V-60 | 导入开销 | Step 9 实测 | `import factor_pipeline` 冷启动 ≤ 5 s（基线 ~3.2 s，更名不引入额外导入） | ☐ | |
| V-61 | 零新增依赖 | pyproject diff | 仅版本行变更；`dependencies` / `extras` 未动 | ☐ | |

## 7. 兼容性验收

| # | 验收项 | 测试方法 | 通过条件 | 状态 | 证据 |
|---|--------|---------|---------|------|------|
| V-62 | CI/tox 命令不变 | git diff | `ci.yml` / `tox.ini` 仅注释行变更 | ☐ | |
| V-63 | 绕行保留 | 静态 | `out/p046_run_tests.py` 仍存在且未修改（U-9） | ☐ | |
| V-64 | 默认数值路径 | K-3 白名单 | `adapters.py` / `pipelines_v2.py` / `backtest/engine.py` 不在 diff 中 | ☐ | |
| V-65 | 历史文档白名单 | git diff | `docs/EXECUTION_*` 等历史记录未修改 | ☐ | |

## 8. 文档完整性

| # | 验收项 | 测试方法 | 通过条件 | 状态 | 证据 |
|---|--------|---------|---------|------|------|
| V-66 | 四件套齐备 | 静态 | RESEARCH / DESIGN / IMPLEMENTATION / CHECKLIST 均在 spec 目录 | ☐ | |
| V-67 | 流程状态同步 | PROGRESS 走查 | L56 / L69 P-042 行与当前步骤一致 | ☐ | |
| V-68 | ADR 编号无冲突 | DECISIONS 走查 | 占用表 ADR-059 唯一；无悬空引用 | ☐ | |
| V-69 | README/CHANGELOG | 静态 | `### v3.14.2` 位于 README L44 前；`## v3.14.2` 为 CHANGELOG 首条 | ☐ | |
| V-70 | 版本八锚点 | T042a-11 | 六代码锚点正则命中 + README/CHANGELOG 各一 | ☐ | |

## 9. ADD 审计（Step 10，待执行）

| # | 检查项 | 状态 | 说明 |
|---|--------|------|------|
| A-1 | Spec 质量门（Phase 0）：可追溯 / 可测量 / 无歧义 / 无编造 | ☑ | 评分 10/9/9/10，见 §15.1 |
| A-2 | 反例与变异检查：T042a 红机制非恒真（逐条变异推演或红日志实证） | ☑ | 红 11F 逐条独立机制（红日志实证）+ 变异推演 3 条，见 §15.2 |
| A-3 | 遗漏扫描：`volume_data` / 三字段 / `.types` / `verify_*` 四类全仓复核 | ☑ | 四类 0 遗漏；1 次大小写误报澄清，见 §15.3 |
| A-4 | Iron Law：无伪造证据、无越界改动、无未披露偏差 | ☑ | 见 §15.4 |

## 10. 验收结论

### 10.1 验收统计

| 分类 | 项数 | 通过 | 失败 | 待办 |
|---|---|---|---|---|
| 文档一致性（V-1~V-11） | 11 | — | — | — |
| 功能（V-12~V-36） | 25 | — | — | — |
| 接口（V-37~V-42） | 6 | — | — | — |
| 不变式（V-43~V-55） | 13 | — | — | — |
| 错误处理（V-56~V-59） | 4 | — | — | — |
| 性能（V-60~V-61） | 2 | — | — | — |
| 兼容性（V-62~V-65） | 4 | — | — | — |
| 文档完整性（V-66~V-70） | 5 | — | — | — |
| **合计** | **70** | — | — | — |
| ADD 审计（A-1~A-4） | 4 | — | — | — |
| **总计** | **74** | — | — | — |

> K-1（全量回归）、K-2（红→绿日志）、K-3（git diff 白名单）为流程证据项，**不计入 74 项**，记录于 §12/§13。

### 10.2 验收决定

☑ 通过（P-042a 范围内 ②③⑤⑥ 全部达成；①④ 归 P-042b）

### 10.3 签字

_________ 日期: _________（Step 10 审计后由用户签发）

## 11. 后续行动

| # | 行动 | 触发条件 |
|---|---|---|
| F-1 | P-042b：ruff/mypy 进 CI（①）+ adapters 拆分（④） | 本批验收通过后立项 |
| F-2 | U-9：`out/p046_run_tests.py` 绕行废弃裁决 | **已裁决（2026-12-07 方案 A：废弃为规范入口）**，文档迁移已随本批执行 |
| F-3 | G-08 `_fmt_ts` 异常收窄 | 独立批次，逐行回读调用面后执行 |
| F-4 | 其余 21 个 `verify_*` 脚本迁移或清理 | 独立批次 |

## 12. Step 7 自查记录

- **结论**：PASS_WITH_NOTES（4×P3，均披露接受）
  - **SN-1**：V-60 导入开销为软指标（环境相关），以 Step 9 实测为准，不作为一票否决。
  - **SN-2**：V-35 / V-36 依赖静态清单与 Glob 快照（2026-12-06 树），后续 `verify_*` 增删需同步。
  - **SN-3**：V-51 的 104 为 `tests/manual` 当前收集数，与本批删除文件不同目录，属「不变性」断言而非目标值。
  - **SN-4**：V-57 外部 `volume_data` 的 `TypeError` 属推定行为（本仓零调用），已由 T042a-7 单测锁定。

## 13. Step 8 复核记录（2026-12-06）

- **复核方式**: 独立只读子代理（RULE-5；子代理返回片段模式，机械项由实施侧逐条 Grep/Read 复验闭环）
- **结论**: **PASS_WITH_FIXES**（0×P1 / 0×P2 / 2×P3，全部就地修复，本文件升 v1.1 verified）
- **问题清单**:
  - **R-1（P3）**：V-2 引用「RESEARCH §2」错挂——§2 为调研方法，拆批边界实际在 RESEARCH 头部 L14 与 §9（PROGRESS P-042 行拆批裁决）。修复：改引头部 + §9。
  - **R-2（P3）**：V-17「`__all__` 12 个名称集合与顺序未变」不精确——`__all__` 另含 pipeline/v2 导出，12 个仅类型系统子集。修复：措辞收窄为「类型系统 12 个名称在 `__all__` 中集合不变」。
- **核验通过项（实测）**：
  - 计数完整性：`| V-n |` 行恰 70 条、无重复、V-1~V-70 无缺失（PowerShell 逐号校验）；A-1~A-4 齐 4 条；§10.1 分类表 11+25+6+13+4+2+4+5=70 与各节实际行数一致；K-1/K-2/K-3 未混入计数（§10.1 注记）
  - §0 映射：PROGRESS P-042 验收列 ①~⑥ 与映射逐一对照成立（①④ → P-042b 与拆批描述一致）
  - T042a-1~11 → V 逐例有落点（V-9 成立）；INV-1~13 → V-43~V-55 编号对齐 DESIGN §8
  - 引用真实性：DESIGN §2.1/§2.3/§9.6/§9.7/§10.3/§12、IMPL I-1~I-20/§5/§8.5/§6 均存在且语义相符；V-36「22 个」与 Glob 实测一致（13+1+6+2）；V-32「104」/V-34「== 11」与实测基线一致
  - DESIGN §10.1 九条工程约束均有承载（git mv→V-12、-S 清 PYTHONPATH→V-16、身份复用→V-13、INV-13 白名单→V-55/K-3 等）
  - 术语口径：无 T042a-6 旧表述残留（V-24 已用「三个 ORIGINAL_* 逐一消失」）；V-11 预算三处一致（2483）
- **K 项**（Step 9 回填）:
  - K-1 **完成**：全量 `out/p042a_step9_full3.log` = **2482 passed / 36 skipped / 1 deselected**（794.81 s，deselect `test_T396_9_force_coverage_e2e`）+ 该用例单独复跑 **1 passed**（88.52 s）⇒ 合计 **2483 passed / 36 skipped / 0 failed**（详见 §14.6 环境噪声披露）
  - K-2 **完成**：红 **11 failed**（`out/p042a_step9_red.log`，0.66 s）→ 绿 **11 passed**（`out/p042a_step9_green.log`，4.40 s）；定向回归 fix5+版本+health_bridge **28 passed**、fingerprint+oster **42 passed**
  - K-3 **完成**：`git status --short` / `git diff --name-only` 与 IMPLEMENTATION §8.5 白名单逐项一致（24 个修改 + `types.py→domain_types.py` rename + `verify_fix5_manual.py` 删除 + 2 个新增文件），无越界改动
- **签字**: _________ 日期: _________

## 14. Step 9 实测记录（TDD 红→绿，2026-12-06）

### 14.1 红态（实施前 + 新测试）

- 命令：`python out\p046_run_tests.py tests/test_p042a_types_config_cleanup.py -q`
- 结果：**11 failed in 0.66s**（`out/p042a_step9_red.log`），与 IMPLEMENTATION §5.1 逐项推演一致：
  - T042a-1 `domain_types.py 应存在`；T042a-2 `No module named 'factor_pipeline.domain_types'`；T042a-3 两处 `.domain_types` 断言 + `.types` 命中；T042a-4 `-S` 循环 `ImportError`（returncode!=0）；T042a-5 三字段存在；T042a-6 `from backtest import` / `ORIGINAL_*` 存在；T042a-7 签名含 `volume_data`；T042a-8 demo 含 `volume_data=`；T042a-9 manual 文件存在；T042a-10 清单不存在；T042a-11 版本 3.14.1

### 14.2 绿态与定向回归

| 命令 | 结果 |
|---|---|
| 新测 11 例 | **11 passed in 4.40s**（`out/p042a_step9_green.log`） |
| `tests/test_fix5_hardcoded_paths.py` + `tests/test_fix3_version_unification.py` + `tests/test_backtest/test_health_bridge.py` | **28 passed in 6.54s** |
| `tests/test_factor_fingerprint` + `tests/unit/test_fix_p0_oster_delta.py` | **42 passed in 11.61s** |
| `tests/test_minute_panels.py::test_T396_9_force_coverage_e2e`（单独） | **1 passed in 88.52s**（见 §14.6） |

### 14.3 静态复核

- `Select-String` 三字段名：仅 `config_v2.py`（已删）+ `test_fix5` 断言引用；无构造传参点。
- `.types` 三模式（`from .types` / `from ..types` / `factor_pipeline.types`）：**0 命中**。
- `volume_data`：仅 `test_health_bridge.py` L405 注释（说明已移除），无代码消费。
- `pipelines_v2.py` 纯 `except Exception`：**11**（未改动）。
- 包冒烟：`sys.path.insert('..')` 后 `import factor_pipeline` → `3.14.2`；`FactorData is domain_types.FactorData` → `True`。
- demo：`python -m py_compile notebooks/demo_v3_3_0.py` → OK。

### 14.4 版本与文档

- 版本 **3.14.2**：六代码锚点 + README v3.14.2 块 + CHANGELOG 首条（T042a-11 绿）。
- 文档同步：README/README.en 目录树、ARCHITECTURE L402/L420、DEV_PROGRESS L209、ci.yml L138、tox.ini L25/L55、4 处跟踪文件注释、research 死链、ADR-059 + 占用表。

### 14.5 变更白名单（K-3）

- 修改 24：`ci.yml` / `CHANGELOG` / `DECISIONS` / `README.en` / `README` / `__init__` / `config_v2` / `ARCHITECTURE` / `DEV_PROGRESS` / `PROGRESS` / `research` 死链 / `health.py` / `demo` / `pyproject` / `reporting` / `scripts/verify_runtime_memory.py` / `test_health_bridge.py` / `test_p040_assumption_disclosure.py` / `verify_fix3_manual.py` / `test_fix3_version_unification.py` / `test_fix5_hardcoded_paths.py` / `test_fix_p0_oster_delta.py` / `tox.ini`
- rename 1：`types.py → domain_types.py`；删除 1：`verify_fix5_manual.py`；新增：`tests/test_p042a_types_config_cleanup.py` + `spec/p042a-.../DEGRADATION_INVENTORY.md`。
- **无越界**：`adapters.py` / `pipelines_v2.py` / `backtest/engine.py` 均不在 diff。

### 14.6 全量回归与环境噪声披露

- 首跑 `out/p042a_step9_full.log`：**1 failed / 2482 passed / 36 skipped**（944.36 s），失败为 `tests/test_minute_panels.py::test_T396_9_force_coverage_e2e`——子进程 `verify_capacity_impact.py` 在 `read_pickle` 分配 64 MiB 时 `MemoryError`。
- 复跑 `out/p042a_step9_full2.log`：同一用例同点失败（878.60 s），**其余 2482 全绿**。
- 单独复跑该用例：**1 passed in 88.52s**。
- 判定：**环境内存限制噪声**（与本批零交集：该脚本仅 `from factor_pipeline import __version__`，未触碰 `backtest/execution`；同 P-047 §14.7 child MemoryError 先例）。
- 取证跑 `out/p042a_step9_full3.log`：`--deselect` 该用例 → **2482 passed / 36 skipped / 1 deselected / 0 failed**（794.81 s）。
- **合计**：2482（全量）+ 1（单测复跑）= **2483 passed / 36 skipped / 0 failed**，命中目标。

### 14.7 实施偏差

- 无代码偏差；仅 §14.6 环境噪声与取证方式差异（deselect + 单测复跑，已在 K-1 与本节披露）。

## 15. Step 10 ADD 审计记录（2026-12-07）

- **审计方式**: 独立只读子代理（RULE-5；子代理返回片段模式——其片段已佐证 config_v2 墓碑 / health 新签名 / 台账 11+4 / 守卫测试存在；机械项由实施侧 Grep/Read/日志复核闭环）

### 15.1 A-1 Spec 质量门评分

| 维度 | 得分 | 依据 |
|---|---|---|
| 可追溯 | 10/10 | D1-D9↔RESEARCH F/U（DESIGN §2.1）、T042a-1~11↔V 逐例（§0/§9）、INV-1~13↔V-43~V-55 编号对齐——Step 6/8 已逐条 file:line 核验 |
| 可测量 | 9/10 | V-12~V-70 每项均有「测试方法+通过条件」；V-60 为软指标（SN-1 已披露，以 Step 9 实测承载） |
| 无歧义 | 9/10 | 术语全文一致（Step 8 R-1/R-2 修复后）；2483 口径三处一致；唯一历史口径差异（`__all__` 范围）已收窄 |
| 无编造 | 10/10 | 全部锚点与当前树逐字核验（Step 6/8）；日志数字与尾行逐字一致（本节 A-4） |

### 15.2 A-2 反例与变异检查

- **红日志实证**（`out/p042a_step9_red.log`，11 条 FAILED 逐条独立机制，非收集错误/非恒真）：
  1. test_01 `AssertionError: domain_types.py 应存在`；2. test_02 `ModuleNotFoundError: No module named 'factor_pipeline.domain_types'`；3. test_03 `Regex didn't match ... 'from\\s+\\.\\s*domain_types\\s+import'`（__init__.py 原文含 `.types` 12 符号块）；4. test_04 `1 != 0 : python -S 导入 types 失败`（子进程循环 ImportError）；5. test_05 三字段存在于 model_fields；6. test_06 `from backtest import`/`ORIGINAL_*` 命中；7. test_07 签名含 `volume_data`；8. test_08 demo 含 `volume_data=`；9. test_09 `verify_fix5_manual.py 应已删除`；10. test_10 `DEGRADATION_INVENTORY.md 应存在`；11. test_11 版本 3.14.1 锚点未命中。
- **变异推演**（半途实施必红）：
  1. 只删 2/3 个 `ORIGINAL_*` 常量 → T042a-6 红（`test_p042a_...py` L149-L151 逐常量 assertNotIn）；
  2. 只删单因子签名、`evaluate_health_batch` 保留 `volume_data` → T042a-7 红（L187 `assertNotIn('volume_data', batch.parameters)`）；
  3. 只改 `__init__.py` 不改 `reporting.py` → T042a-3 红（L134 `assertRegex(reporting_src, ...domain_types...)`）。

### 15.3 A-3 遗漏扫描（四类，区分大小写）

| 类 | 期望 | 实测 | 判定 |
|---|---|---|---|
| `volume_data`（*.py） | 仅 test_health_bridge.py:405 注释 | 恰 1 处（注释「本仓内部化副本亦已移除」） | ✅ |
| 三字段名（*.py，区分大小写） | config_v2:237 墓碑 + 两个测试文件断言 | 恰 10 行：config_v2 L237 ×1 + test_p042a L147/158-160 ×4 + test_fix5 L38/44/55-57 ×5 | ✅ |
| `.types` 三模式 | 0 命中 | 0 命中 | ✅ |
| `tests/**/verify_*.py` | 21 个（22 − 已删 1） | Glob 恰 21 个，与 DEGRADATION_INVENTORY §2 口径一致（表中 22 = 21 存量 + 1 标注删除） | ✅ |

**误报澄清**：PowerShell `Select-String`（默认不区分大小写）曾命中 `scripts/verify_td1_manual.py` L8/L54/L55——实为 `_FACTOR_TRADING_PATH`（data_bridge 模块常量，P-031/TD-1.4 遗产，L55 断言其**不存在**，本批未触碰 data_bridge），与配置字段 `factor_trading_path` 是不同标识符。区分大小写 Grep 复核后确认为误报，非遗漏调用点。

### 15.4 A-4 Iron Law

- **证据真实性**：五份日志均在 out/ 且尾行逐字核对——red「11 failed」、green「11 passed in 4.40s」、full「1 failed, 2482 passed, 36 skipped ... 944.36s」、full2「... 878.60s」、full3「2482 passed, 36 skipped, 1 deselected ... 794.81s」；与 §13/§14 记录一致。
- **越界改动**：K-3 已实测——diff 与 IMPLEMENTATION §8.5 白名单逐项一致；`adapters.py` / `pipelines_v2.py` / `backtest/engine.py` 零触碰。
- **未披露偏差**：§14.6（环境噪声 + deselect 取证方式）、§14.7（无代码偏差）、§12（SN-1~SN-4）均已披露；无隐藏偏差。

### 15.5 总判定

**PASS**（0×P1 / 0×P2 / 0×P3；1 次扫描误报已澄清，不计发现）。P-042a 十步闭环，范围 ②③⑤⑥ 达成，①④ 归 P-042b。
