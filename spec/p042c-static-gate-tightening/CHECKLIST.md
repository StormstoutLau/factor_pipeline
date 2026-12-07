# 审查验收 Checklist：P-042c 静态门禁收紧与类型债收敛

---

id: p042c-static-gate-tightening-CHECKLIST
type: design
version: 1.3
status: final
date: 2026-12-08
depends: [p042c-static-gate-tightening-IMPLEMENTATION, p042c-static-gate-tightening-DESIGN]
upstream: null
---

> **Feature**: F-3 Python 下限 3.10、F-1 ruff `F541 + E741`（315 条）、F-2 mypy TD-TYPE-04/06（47 条）；版本 3.16.0 + ADR-061。
> **创建日期**: 2026-12-08
> **状态**: **final**（v1.3，2026-12-08：Step 10 ADD 审计通过（A-01~A-04 全 PASS，ADT-1/ADT-2 两处 P3 就地订正），**68/68 通过**；Step 9 全量 2512/36/0，见 §10.2）
> **Spec 步骤**: Step 7-8, 9, 10
> **基于实施**: [IMPLEMENTATION.md](./IMPLEMENTATION.md)（v1.2 verified）
> **基于设计**: [DESIGN.md](./DESIGN.md)（v1.3 verified）
> **基于调研**: [RESEARCH.md](./RESEARCH.md)（v1.2 verified）
> **测试入口**: `python -m pytest`（P-042b U-9 方案 A）

> 口径：**测试方法 = DoR，通过条件 = DoD**；每项必须有可重放证据出口，禁止无证据 ☑。

---

## 0. 验收映射（RESEARCH 发现 → 本清单）

| RESEARCH / DESIGN | 本清单落点 |
|---|---|
| F-3 Python 下限不一致（D1） | C-1、F-01~F-06、K-05/K-06 |
| F-1 ruff 879 条分布（D2） | C-2、F-07~F-13 |
| D-042c-2 AST F541 口径 | C-2、E-05、F-21 |
| F-2 mypy 47 条（D3/D4） | C-2、F-14~F-22、E-01~E-04 |
| D-042c-1 `assess` 返回注解 | C-5、F-19、I-03 |
| 版本 3.16.0 + ADR-061（D6） | C-3/C-7/C-8、F-23~F-26 |
| 零依赖 / CI 不变（D7） | N-03/N-04、K-01/K-02 |

### 0.1 派生需求登记

| # | 派生需求 | 来源 | 验收落点 |
|---|---|---|---|
| D-042c-1 | `threat_assessor.assess()` 返回注解 `Dict[str, float]` → `Dict[str, Any]` | DESIGN §3.3 / IMPL I-5 | F-19、I-03 |
| D-042c-2 | T042c-4 的 AST F541 检查须跳过 `FormattedValue.format_spec` | Step 6 S6-1（DESIGN v1.2） | E-05、F-21 |

## 1. 文档一致性验收（Step 8）

| # | 验收项 | 测试方法 | 通过条件 | 状态 | 证据 |
|---|---|---|---|---|---|
| C-1 | RESEARCH F-1/F-2/F-3 → DESIGN D1/D2/D3 可追溯 | 逐行比对 §2.1 映射表 | 三条发现均有唯一决策与引用 | ☑ | S8：§2.1 D1-D6 逐行 |
| C-2 | DESIGN §3.3 的 47 条/11 文件 ↔ IMPL I-4 | 以 `out/p042c_mypy_scope39.txt` 为真值逐文件核对 | 计数 9/5/5/8/5/3/1/2/5/3/1，合计 47 | ☑ | S8：47/47，无缺失/多出 |
| C-3 | DESIGN §3.4 的 10 pin ↔ IMPL I-8 | 逐项比对 | 文件、行号、目标值一一对应 | ☑ | S8：10/10（test_p042b 9 处含 L168） |
| C-4 | DESIGN §5 的 12 例 ↔ IMPL §4 红绿预算 | 逐例比对 | 红 9 + 守护 3；既有 4 例；2512=2500+12 | ☑ | S8：红9+守3+既有4；2512 |
| C-5 | D-042c-1 ↔ IMPL I-5 与 F-19 | 双向核对 | 注解/原因/验收三处一致 | ☑ | S8：三处一致 |
| C-6 | 术语一致 | grep 抽查 | `requires-python`、`py310`、`TD-TYPE-04/06`、`F541/E741`、`D-042c-1` 无变体 | ☑ | S8：TD-TYPE-* 统一；无未声明变体 |
| C-7 | 四文档互链 + ADR-061 引用 | grep 链接目标 | 无悬空；ADR-061 在 DESIGN/IMPL/CHECKLIST 均引用 | ☑ | S8：互链无悬空；三处引用 |
| C-8 | 版本链 | 读 front-matter | RESEARCH v1.2 / DESIGN v1.3 / IMPL v1.2 | ☑ | S8：v1.2 / v1.3 / v1.2 |

## 2. 功能验收（Step 9 回填）

### 2.1 F-3 Python 下限（D1）

| # | 验收项 | 测试方法 | 通过条件 | 状态 | 证据 |
|---|---|---|---|---|---|
| F-01 | `requires-python` 3.10 | T042c-1 + 读 pyproject L10 | `>=3.10` | ☑ | `pyproject.toml` L10 `>=3.10`；T042c-1 绿 |
| F-02 | classifiers 去 3.9 | T042c-1 | 无 `3.9`，含 `3.10` | ☑ | classifier 仅 3.10-3.12；T042c-1 绿 |
| F-03 | ruff target 3.10 | T042c-1 + T042b-9 | `target-version == "py310"` | ☑ | `py310`；T042c-1/T042b-9 绿 |
| F-04 | mypy target 3.10 | T042c-1 + T042b-10 | `python_version == "3.10"` | ☑ | `3.10`；T042c-1/T042b-10 绿 |
| F-05 | CI/tox 未变 | `git diff` ci.yml / tox.ini | 矩阵 3.10-3.12、envlist py310-312 零改动 | ☑ | `git status/diff` 两文件均空 |
| F-06 | 配置守卫同步 | T042b-9/10/16 + T042a-11 | 4 例全绿 | ☑ | 定向批次 49 passed（含 4 例） |

### 2.2 F-1 ruff 扩张（D2）

| # | 验收项 | 测试方法 | 通过条件 | 状态 | 证据 |
|---|---|---|---|---|---|
| F-07 | select 6 规则 | T042c-2 | `["E9","F63","F7","F82","F541","E741"]` | ☑ | T042c-2 绿；pyproject L89 |
| F-08 | F541 清零 | `ruff check . --select F541` | 0 条 | ☑ | 全仓 ruff 绿（select 含 F541）；`out/p042c_f541_fix.log` 303 fixed |
| F-09 | E741 清零 | `ruff check . --select E741` | 0 条 | ☑ | 全仓 ruff 绿（select 含 E741）；12 处重命名 |
| F-10 | 新门禁全绿 | `ruff check .` | exit 0 | ☑ | `All checks passed!`（exit 0） |
| F-11 | F541 覆盖 | git diff / `out/p042c_f541_safe_diff.txt` | 303 条：tests 263 / ROOT 20 / notebooks 10 / scripts 4 / adapters 3 / backtest 3 | ☑ | 303 fixed；`p042c_f541_safe_diff.txt` |
| F-12 | E741 覆盖 | IMPL I-3 表 | 12 处 / 8 文件，逐项重命名 | ☑ | 12 处 / 8 文件（classification/spread/multiple_testing/cholesky/verify_portfolio_backtest/test_specification_logger/test_execution_spread/test_core_algorithms） |
| F-13 | 无豁免 | grep `noqa: F541/E741` / `per-file-ignores` | 新增 0 处 | ☑ | grep 仅命中 spec 文档，代码 0 处 |

### 2.3 F-2 mypy 收敛（D3/D4）

| # | 验收项 | 测试方法 | 通过条件 | 状态 | 证据 |
|---|---|---|---|---|---|
| F-14 | 白名单 6→4 | T042c-3 | TD-TYPE-04/06 不存在；TD-TYPE-01/02/03/05 存在；291 条 | ☑ | T042c-3 绿；T042b-10 断言 4 override |
| F-15 | 47 条清零 | scoped mypy（无 TD-TYPE-04/06） | `Success`（0 error / 11 文件） | ☑ | `Success: no issues found in 34 source files`（5 子树） |
| F-16 | 全量 mypy 绿 | 父目录 `mypy --config-file ... modules backtest` | `Success: no issues found in 167 source files` | ☑ | 实测 167 files，exit 0 |
| F-17 | 35 条注解类 | IMPL I-4 表 + 源码抽查 | 15 implicit Optional + 4 var-annotated + 2 call-overload + 4 ridge attr + 4 orchestrator + 4 config dataclass + 2 set/list | ☑ | I-4 逐项；scoped 0 error |
| F-18 | 12 条断言类 | IMPL I-4 表 + 源码抽查 | logger 5 / FactorNeutralizer 4 / rolling 1 / config 1 / classifier 1 | ☑ | I-4 逐项；scoped 0 error |
| F-19 | D-042c-1 | 读 `threat_assessor.py` + 运行键集 | 返回注解 `Dict[str, Any]`；键集/值不变 | ☑ | L72 `-> Dict[str, Any]`；返回键集未动 |
| F-20 | 台账回填 | 读 MYPY_BASELINE | TD-TYPE-04/06 标「已移除」；§4 含「F-3 已关闭」 | ☑ | §1 两行「已移除」+ 现行 291；§4 末条 |
| F-21 | 新增测试 | `pytest tests/test_p042c_static_gate_tightening.py -v` | 12 passed（红 9→绿，守护 3 保持绿） | ☑ | 12 passed（红态 13F/27P 见 `out/p042c_step9_red.log`） |
| F-22 | 既有测试 | `pytest tests/test_p042b_ci_adapters.py tests/test_p042a_types_config_cleanup.py` | 全绿 | ☑ | 17 + 11 全绿（定向批次 49 passed） |

### 2.4 版本与发布（D6）

| # | 验收项 | 测试方法 | 通过条件 | 状态 | 证据 |
|---|---|---|---|---|---|
| F-23 | 版本 10 pin | T042c-9 | 10/10 = 3.16.0 | ☑ | T042c-9 绿 |
| F-24 | ADR-061 | T042c-10 | 正文存在 + 占用表已登记 | ☑ | DECISIONS L64 占用表 + 正文 |
| F-25 | 发布文档 | T042c-11 | README `### v3.16.0`、CHANGELOG 首条 `## v3.16.0` | ☑ | T042c-11 绿 |
| F-26 | 全量回归 | `python -m pytest` | 2512 passed / 36 skipped / 0 failed | ☑ | `out/p042c_step9_full.log`：2512/36/0（1539.50s） |

## 3. 接口验收

| # | 验收项 | 通过条件 | 状态 | 证据 |
|---|---|---|---|---|
| I-01 | 包元数据边界 | `requires-python` 变更在 CHANGELOG 标 breaking | ☑ | CHANGELOG「公开 API 变更（不兼容）」 |
| I-02 | 公开签名 | 参数名/默认值/顺序不变（AST/签名抽查） | ☑ | T042c-5 绿；diff 仅注解加宽 |
| I-03 | `assess` 契约 | 仅返回注解变更；键集与值不变 | ☑ | F-19 证据；返回体未动 |
| I-04 | 配置形态 | ruff select 6 项；mypy overrides 4 条 | ☑ | T042c-2/3 绿 |
| I-05 | CI 命令 | lint job 的 ruff/mypy 命令与 pin 不变 | ☑ | `git diff` ci.yml 空 |
| I-06 | 导入烟测 | `import factor_pipeline` / `pipelines_v2` / `demo.py` 编译通过 | ☑ | 父目录执行：`import_smoke_ok 3.16.0` |

## 4. 不变式验收（DESIGN INV-1~10）

| # | 不变式 | 验证方法 | 状态 |
|---|---|---|---|
| N-01 | INV-1 默认数值路径/SHA 不变 | 定向回归 + 全量 | ☑ | 全量 2512/36/0；既有 SHA fixture 全绿 |
| N-02 | INV-2 公开签名不变 | T042c-5 + AST 抽查 | ☑ |
| N-03 | INV-3 零新增依赖 / lock 不改 | `git diff -- requirements*` | ☑ |
| N-04 | INV-4 CI/tox 不变 | `git diff` | ☑ |
| N-05 | INV-5 白名单恰 4 条 ≤400 | T042c-3 + 台账 | ☑ |
| N-06 | INV-6 新 select 全仓绿 | `ruff check .` | ☑ |
| N-07 | INV-7 47 条无行为变更 | 分类表 + 回归 | ☑ | 仅注解/断言；全量回归 0 失败 |
| N-08 | INV-8 版本 10 pin | T042c-9 | ☑ |
| N-09 | INV-9 ADR-061 无冲突 | T042c-10 | ☑ |
| N-10 | INV-10 测试入口 | 所有命令 `python -m pytest` | ☑ |

## 5. 错误处理与边界

| # | 验收项 | 测试方法 | 通过条件 | 状态 | 证据 |
|---|---|---|---|---|---|
| E-01 | rolling 边界 | 读码 + T042c-8 | `G_` 使用前断言；`min_obs<=0` 以 AssertionError 失败（披露） | ☑ | T042c-8 绿；rolling L88/L118 断言（L117 为设计时点，插入首处断言后偏移） |
| E-02 | logger 句柄 | T042c-6 | 构造后非 None；`close()` 可释放临时目录 | ☑ | T042c-6 绿 |
| E-03 | config 非 None | 读码 + 定向 | `get_config()` 断言后返回 | ☑ | `get_config` 与 `validate_config` 均加断言 |
| E-04 | classifier vote | T042c-7 | eligible 面板返回三词表之一 | ☑ | T042c-7 绿 |
| E-05 | F541 AST 口径 | T042c-4 | 跳过 format_spec；红态 302 / 绿 0 | ☑ | 红态 302（`out/p042c_step9_red.log`）→ T042c-4 绿 |

## 6. 性能

| # | 验收项 | 测试方法 | 通过条件 | 状态 | 证据 |
|---|---|---|---|---|---|
| P-01 | ruff 全仓耗时 | `Measure-Command` | ≤ 2 s（基线 1.09 s；源 P-042b DESIGN §2.4 / IMPL V-1） | ☑ | 0.08 s（热缓存） |
| P-02 | mypy 全量耗时 | `Measure-Command` | ≤ 5 s（基线 2.45 s；源 P-042b DESIGN §2.4 / IMPL V-3） | ☑ | 0.74 s（热缓存，167 files） |

## 7. 兼容性

| # | 验收项 | 测试方法 | 通过条件 | 状态 | 证据 |
|---|---|---|---|---|---|
| K-01 | CI 矩阵 | 读 ci.yml | 3.10/3.11/3.12 不变 | ☑ | git diff 空 |
| K-02 | 依赖锁 | `git diff` requirements | 空 | ☑ | git diff 空 |
| K-03 | 默认工件 SHA | 既有 fixture + 全量 | 逐位不变 | ☑ | 全量 2512/36/0（含 SHA fixture） |
| K-04 | 缓存键 | 读码/测试 | 无变更 | ☑ | 无缓存键文件改动 |
| K-05 | 3.9 breaking | CHANGELOG/README | 明示安装被拒绝 | ☑ | README/CHANGELOG 均标 breaking |
| K-06 | 3.10 EOL 后续 | U-5 登记 | 触发条件非空 | ☑ | RESEARCH U-5（G-3） |
| K-07 | 测试入口 | 命令 | `python -m pytest` | ☑ | 全部命令 |

## 8. ADD 审计（Step 10 回填）

| # | 审计项 | 通过条件 | 状态 | 证据 |
|---|---|---|---|---|
| A-01 | 可测试约束 | 每个修正有测试或命令承载 | ☑ | 七类修正全有承载（T042c-1~12 + ruff/mypy/pytest 命令）；抽查 T042c-1/3/9 断言属实 |
| A-02 | 模块映射 | D→I→V 双向完整 | ☑ | D1-D7→I-1~I-10→V-1~V-13 无孤儿；INV-1~10 均有落点+验证 |
| A-03 | 接口契约 | 签名/注解/返回键一致 | ☑ | git diff 核验：orthogonalizer 5 文件 + orchestrator + factor_health 纯注解加宽；assess 返回体未动；config 断言仅窄化 |
| A-04 | 修正阻断项 | P1/P2 清零；P3 披露或修复 | ☑ | P1×1（S6-1）已修；P2×4（S8-1/S8-2/S9-1/S9-2）现态落地；P3 全部修复或披露 |

## 9. Step 8 一致性复核记录（2026-12-08）

**方式**：独立只读子代理（general-purpose，未参与撰写）执行 A-E 机械核验：三对文档逐项比对、互链/术语/版本链、数字一致性；复核者未改写任何文件。

**核验读数（吻合）**：§2.1 映射；47 条 9/5/5/8/5/3/1/2/5/3/1；错误码 29/9/4/2/2/1；35+12；10 pin；红 9+守 3；既有 4；2512；68 项；版本链复核时点 v1.1/v1.2/v1.1/v1.0。

**发现与修复**：

| 编号 | 等级 | 内容 | 处置 |
|---|---|---|---|
| S8-1 | P2 | DESIGN §4 的 I 编号与 IMPL I-1~I-10 错位 | DESIGN §4 重排为 10 项，与 IMPL 对齐 |
| S8-2 | P2 | DESIGN §10 验收映射 F-2~F-5 与 RESEARCH §3 编号错位 | 按 §2.1 重排为 F-1~F-6 正确映射 |
| S8-3 | P3 | T042c-8 `min_obs=1` vs 测试 `min_obs=2`；rolling 断言行号 L87/L116 vs 真值 L88/L117 | DESIGN 改 `min_obs=2`；IMPL 改 L88/L117 |
| S8-4 | P3 | RESEARCH U-4 判据「八锚点」与 10 pin 不一致 | 改为「10 pin（8 锚点 + 2 测试 pin）」→ RESEARCH v1.2 |
| S8-5 | P3 | CHECKLIST C-6 术语变体、§11 编号与 F-01~F-26 撞号 | 统一 TD-TYPE-*；§11 改 G-1~G-5 |
| S8-6 | P3 | P-01/P-02 性能基线无来源 | 补 P-042b 基线来源，IMPL V-1/V-3 同步标注 |
| S8-7 | P3 | 四文档均引「U-9」但本批未定义 | 统一标注「P-042b U-9 方案 A」 |

**门禁**：三对文档一致；无悬空互链；版本链 RESEARCH v1.2 / DESIGN v1.3 / IMPL v1.2 / CHECKLIST v1.1。**判定 PASS_WITH_FIXES（0×P1 / 2×P2 / 5×P3，就地修复）→ CHECKLIST v1.1 verified，可进 Step 9。**

## 10. 统计与验收结论

### 10.1 统计

| 类别 | 项数 | 通过 | 失败 | 待办 |
|---|---:|---:|---:|---:|
| 文档一致性 C | 8 | 8 | 0 | 0 |
| 功能 F | 26 | 26 | 0 | 0 |
| 接口 I | 6 | 6 | 0 | 0 |
| 不变式 N | 10 | 10 | 0 | 0 |
| 错误处理 E | 5 | 5 | 0 | 0 |
| 性能 P | 2 | 2 | 0 | 0 |
| 兼容性 K | 7 | 7 | 0 | 0 |
| ADD A | 4 | 4 | 0 | 0 |
| **合计** | **68** | **68** | **0** | **0** |

### 10.2 Step 10 ADD 审计与验收结论（2026-12-08）

**方式**：独立只读子代理（general-purpose，未参与撰写）执行 A-01~A-04 机械核验：测试承载抽查（T042c-1/3/9 断言比对源码）、D→I→V 映射双向核对、git diff 接口面核验、S6/S8/S9 发现逐条清点现态。复核者未改写任何文件。

**判定**：A-01~A-04 全 PASS（证据见 §8）。预算自洽：红态 13F/27P 与 red.log 吻合；2512=2500+12 与 full.log 吻合。

**发现与修复（就地订正）**：

| 编号 | 等级 | 内容 | 处置 |
|---|---|---|---|
| ADT-1 | P3 | rolling 第二处断言现态 L118：E-01 证据「L88/L117」为设计时点行号，S8-3 修正后实施插入首处断言偏移 1 行 | E-01 订正 L88/L118；IMPL I-4 两处注明设计时点基准 |
| ADT-2 | P3 | IMPL §9 F-2 行「15 文件」实为 12 文件（47 条所在 11 文件 + threat_assessor），疑与 F-17「15 条 implicit Optional」混淆 | IMPL §9 订正「12 文件」 |

**验收结论**：**68/68 全部通过**（C/F/I/N/E/P/K/A 八类全绿，0 失败）。红态 13F/27P → 全量 **2512 passed / 36 skipped / 0 failed**；mypy scoped 34 files / 全量 167 files Success；ruff 全仓绿（F541/E741 0 条）；导入烟测 `import_smoke_ok 3.16.0`。**P-042c 十步闭环，状态 done。**

## 11. 后续批次登记

| # | 事项 | 触发 |
|---|---|---|
| G-1 | `E722` 18 / `F841` 84 / `F401` 350 / `E402` 112（合计 564） | P-042d 候选 |
| G-2 | TD-TYPE-01/02/03/05 共 291 条 | 后续 mypy 收敛批 |
| G-3 | Python 3.10 已于 2026-10-01 EOL | 用户要求或 CI 无法安装 3.10 |
| G-4 | P-042b V-91 全量时长复测 | 本批全量空闲环境顺带 |
| G-5 | P-038 tox 5 个已内化外部 editable | 独立 T3 小批 |
