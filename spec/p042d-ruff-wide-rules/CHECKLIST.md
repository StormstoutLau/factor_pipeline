# 审查验收 Checklist：P-042d ruff 宽集扩张与存量清零

---
id: p042d-ruff-wide-rules-CHECKLIST
type: design
version: 1.2
status: final
date: 2026-12-08
depends: [p042d-ruff-wide-rules-IMPLEMENTATION, p042d-ruff-wide-rules-DESIGN]
upstream: null
---

> **Feature**：ruff 阻塞集 6 → 10（`E722/F841/F401/E402`），清零 563 条；版本 3.17.0 + ADR-062。
> **状态**：final（v1.2，2026-12-08：Step 9-10 回填完成——功能/接口/不变式/错误/性能/兼容全项通过，ADD 审计 A-01~A-04 全 PASS（5×P3 已订正，见 §10.2）；**67/67 验收通过，P-042d 十步闭环**）
> **Spec 步骤**：Step 7-8, 9, 10
> **基于实施**：[IMPLEMENTATION.md](./IMPLEMENTATION.md)（v1.1 verified）
> **基于设计**：[DESIGN.md](./DESIGN.md)（v1.1 verified）
> **基于调研**：[RESEARCH.md](./RESEARCH.md)（v1.1 verified）
> **测试入口**：`python -m pytest`（P-042b U-9 方案 A）

> 口径：**测试方法 = DoR，通过条件 = DoD**；每项必须有可重放证据出口，禁止无证据 ☑。

---

## 0. 验收映射（DESIGN 决策 → 本清单）

| DESIGN | 本清单落点 |
|---|---|
| D1 E722 18 条 → `except Exception` | F-03、F-04、E-01 |
| D2 F841 84 条手工/unsafe | F-05、F-06、E-02、E-05 |
| D3 F401 三类处置 | F-07~F-10、I-03、E-03 |
| D4 E402 方案 A | F-11~F-13、E-04 |
| D5 版本 3.17.0 + ADR-062 | F-18~F-20、C-3 |
| D6 CI/tox 命令不变 | F-14、I-05、K-01 |
| D7 select 10 + ignores 2 | F-01、F-02、I-04 |
| DESIGN §3.4 测试矩阵 | F-21、C-4 |
| DESIGN §4 红绿预算 | F-23、C-5 |
| DESIGN §5 INV-1~10 | N-01~N-10 |

### 0.1 派生需求登记

| # | 派生需求 | 来源 | 验收落点 |
|---|---|---|---|
| D-042d-1 | T042d-6 的 import 区口径须与 ruff E402 对齐（顶层 try/except 导入块视为 import 区） | Step 6 R-1（IMPL v1.1） | E-04、F-13 |
| D-042d-2 | D3 的 try 子类订正为「6 条探测保留 + 8 条死导入删除」 | Step 5 回源（IMPL I-4） | F-08、F-09、I-03 |
| D-042d-3 | `panels.py` 766/769/773 统一只绑定 `rho`，预清级联 F841 | Step 6 R-5（IMPL I-3） | F-06、E-05 |

## 1. 文档一致性验收（Step 8）

| # | 验收项 | 测试方法 | 通过条件 | 状态 | 证据 |
|---|---|---|---|---|---|
| C-1 | RESEARCH F-1~F-8 → DESIGN D1~D7 可追溯 | 逐行比对 §0 映射 | 每条发现均有决策与引用 | ☑ | S8：§0 映射 D1-D7 全覆盖 |
| C-2 | DESIGN 563 分布 ↔ IMPL I-2~I-5 | 以 `out/p042d_evidence.txt` 为真值逐条比对 | E722 18 / F841 84（48+30+3+1+2）/ F401 349（7+6+8+328）/ E402 112（48+11+44+9） | ☑ | S8：563 行逐条吻合 |
| C-3 | DESIGN §3.5 的 11 pin ↔ IMPL I-6 | 逐项比对 | 文件、锚点、目标值一一对应 | ☑ | S8：11/11 + 2 个 select 守卫 = 5 个既有测试 |
| C-4 | DESIGN §3.4 的 10 例 ↔ IMPL I-8 | 逐例比对 | 红 7 + 守护 3；用例名/断言与 DESIGN 一致 | ☑ | S8：10/10 主题对应 |
| C-5 | DESIGN §4 红绿预算 ↔ IMPL I-10/§4 | 数字核对 | 12 red / 3 green；2522 = 2512 + 10 | ☑ | S8：三处一致 |
| C-6 | 术语一致 | grep 抽查 | `E722/F841/F401/E402`、`per-file-ignores`、`方案 A`、`3.17.0` 无变体 | ☑ | S8：无变体 |
| C-7 | 四文档互链 + ADR-062 引用 | grep 链接目标 | 无悬空；ADR-062 在 DESIGN/IMPL/CHECKLIST 均引用 | ☑ | S8：互链无悬空；三处引用 |
| C-8 | 版本链 | 读 front-matter | RESEARCH v1.1 / DESIGN v1.1 / IMPL v1.1 | ☑ | S8：v1.1 / v1.1 / v1.1（CHECKLIST 升 v1.1） |

## 2. 功能验收（Step 9 回填）

### 2.1 门禁配置（D7）

| # | 验收项 | 测试方法 | 通过条件 | 状态 | 证据 |
|---|---|---|---|---|---|
| F-01 | `select` 10 规则 | T042d-1 + 读 pyproject | 精确等于 `["E9","F63","F7","F82","F541","E741","E722","F841","F401","E402"]` | ☑ | T042d-1 绿；pyproject L89 |
| F-02 | `per-file-ignores` 恰 2 条 | T042d-2 | `{"scripts/**":["E402"],"notebooks/**":["E402"]}` | ☑ | T042d-2 绿 |

### 2.2 阶段 A：E722 + F841（D1/D2）

| # | 验收项 | 测试方法 | 通过条件 | 状态 | 证据 |
|---|---|---|---|---|---|
| F-03 | E722 18 条清零 | `ruff check . --select E722` | 0 条 | ☑ | 全仓 ruff 绿；E722 0 条 |
| F-04 | 降级逻辑保留 | `git diff` + winsor / neutralizer 定向测试 | 仅异常类型变化；定向全绿 | ☑ | diff 仅 `except:`→`except Exception:`；tests/unit 747 passed 批次含 winsor/neutralizer |
| F-05 | F841 84 条清零 | `ruff check . --select F841` | 0 条（含级联二轮） | ☑ | 84 + 级联 7 条清理后 F841 0 条 |
| F-06 | F841 动作符合表 | `git diff` 对照 IMPL I-3 | DEL 47 / EXPR 31 / AS_E 3 / AS_F 1；UNPACK 2（panels 773）+ 预清 766/769 | ☑ | 逐条执行；`fp` 由 DEL 改 EXPR（S9-3） |

### 2.3 阶段 B：F401（D3）

| # | 验收项 | 测试方法 | 通过条件 | 状态 | 证据 |
|---|---|---|---|---|---|
| F-07 | init 7 条 `as` 别名 | T042d-4 + 读 `adapters/__init__.py` | 7 名可访问；`__all__` 仍 6 名 | ☑ | T042d-4 绿；13 名 hasattr 通过 |
| F-08 | 探测 6 条保留 | T042d-5 + 读源码 | numba/optuna 导入仍在，带 `# noqa: F401` | ☑ | T042d-5 绿 |
| F-09 | try 死导入 8 条删除 | `git diff` + `ruff --select F401` | 8 条删除；F401 = 0 | ☑ | diff 8 条；F401 0 条 |
| F-10 | 普通 328 条自动修 | `ruff --select F401 --fix` + 复验 | 0 条；diff 审查热点完成 | ☑ | ruff 输出 `Found 328 errors (328 fixed)` |

### 2.4 阶段 C：E402（D4）

| # | 验收项 | 测试方法 | 通过条件 | 状态 | 证据 |
|---|---|---|---|---|---|
| F-11 | scripts/notebooks 豁免 | 读 pyproject + `ruff --select E402` | 豁免生效；scripts 48 / notebooks 11 无残留 | ☑ | T042d-2 绿；E402 0 条 |
| F-12 | tests 行级 noqa | `--add-noqa` 输出 / `git diff` 新增计数（全量 grep 含 7 处既有 noqa，不适用） | 新增 43 处（计划 44，1 条随 F401 删除） | ☑ | `--add-noqa` 输出 `Added 43 noqa directives`；`git diff` 新增 43 行 |
| F-13 | 核心 8 条重排（计划 9，1 条随 F401 删除） | T042d-6 + `ruff --select E402` | 5 文件 0 offender；全仓 E402 = 0 | ☑ | T042d-6 绿；E402 0 条 |

### 2.5 门禁与回归

| # | 验收项 | 测试方法 | 通过条件 | 状态 | 证据 |
|---|---|---|---|---|---|
| F-14 | 全仓 ruff 绿 | `ruff check .` | exit 0，`All checks passed` | ☑ | `All checks passed!`（0.086 s） |
| F-15 | 四条规则清零 | `ruff check . --select E722,F841,F401,E402` | 0 条 | ☑ | 10 规则全绿即覆盖 |
| F-16 | 导入烟测 | T042d-10 + 命令行 | 3 入口 import 成功 | ☑ | T042d-10 绿；父目录 `ok 3.17.0 6 FactorProcessingPipelineV2` |
| F-17 | adapters 契约 | T042d-4 | 13 名可导入；`__all__` 6 名 | ☑ | T042d-4 绿 |
| F-18 | 版本 11 pin | T042d-7 | 11/11 = 3.17.0 | ☑ | T042d-7 绿 |
| F-19 | ADR-062 | T042d-8 | 正文 + 占用表 | ☑ | T042d-8 绿；DECISIONS L65 + ADR-062 正文 |
| F-20 | 发布文档 | T042d-9 | README `### v3.17.0`、CHANGELOG 首条 `## v3.17.0` | ☑ | T042d-9 绿 |
| F-21 | 新增测试 | `pytest tests/test_p042d_ruff_wide_rules.py -v` | 10 passed（红 7 → 绿） | ☑ | 定向 24 passed 含 10 例 |
| F-22 | 既有守卫 | test_p042b / test_p042a / test_p042c | 5 个既有用例全绿 | ☑ | 定向 24 passed 含 5 例 |
| F-23 | 全量回归 | `python -m pytest` | 2522 passed / 36 skipped / 0 failed | ☑ | `out/p042d_step9_full.log`：2522/36/0（1141.60 s） |
| F-24 | mypy 未回归 | 父目录 `--config-file factor_pipeline/pyproject.toml` | `Success: 167 files` | ☑ | `Success: no issues found in 167 source files` |

## 3. 接口验收

| # | 验收项 | 通过条件 | 状态 | 证据 |
|---|---|---|---|---|
| I-01 | 公开签名 | 参数名/默认值/顺序不变（`git diff` + 全量） | ☑ | `git diff -U0 '*.py'` 无 `def` 行变更（NO_DEF_CHANGES） |
| I-02 | adapters API | 6 公共类 + 7 私有名；`__all__` 6 名 | ☑ | T042d-4 绿 |
| I-03 | 可选依赖语义 | `NUMBA_AVAILABLE` / `HAS_OPTUNA` 降级路径不变 | ☑ | T042d-5 绿；仅加 noqa，未改控制流 |
| I-04 | 门禁形态 | `select` 10 + `per-file-ignores` 2 | ☑ | T042d-1/2 绿 |
| I-05 | CI/tox 命令 | `.github/workflows/ci.yml` 与 `tox.ini` 零改动（仅继承新 select） | ☑ | `git diff` 两文件空 |
| I-06 | 测试入口 | 所有命令 `python -m pytest` | ☑ | 全部命令 |

## 4. 不变式验收（DESIGN INV-1~10）

| # | 不变式 | 验证方法 | 状态 | 证据 |
|---|---|---|---|---|
| N-01 | INV-1 默认数值路径零变更 | 全量回归 + 既有 SHA fixture | ☑ | 全量 2522/36/0；SHA fixture 全绿 |
| N-02 | INV-2 公开接口不变 | T042d-4 + `git diff` | ☑ | T042d-4 绿；adapters `__all__` 6 |
| N-03 | INV-3 零新增依赖 | `git diff -- requirements.in requirements.lock` 空 | ☑ | 两文件 diff 空 |
| N-04 | INV-4 CI/tox 命令不变 | `git diff` 两文件空 | ☑ | 两文件 diff 空 |
| N-05 | INV-5 select 10 + ignores 2 | T042d-1/2 | ☑ | T042d-1/2 绿 |
| N-06 | INV-6 全仓 ruff 绿 | `ruff check .` | ☑ | `All checks passed!` |
| N-07 | INV-7 E722 降级保留 | `ruff check . --select E722`=0 + `git diff`（仅异常类型变化）+ 定向测试 | ☑ | ruff E722 0 条；diff 18 处仅异常类型；747 passed 批次 |
| N-08 | INV-8 版本 11 pin | T042d-7 | ☑ | T042d-7 绿 |
| N-09 | INV-9 ADR-062 无编号冲突 | T042d-8 | ☑ | T042d-8 绿 |
| N-10 | INV-10 测试入口 | 命令检查 | ☑ | 全部命令 |

## 5. 错误处理与边界

| # | 验收项 | 测试方法 | 通过条件 | 状态 | 证据 |
|---|---|---|---|---|---|
| E-01 | E722 不吞 `BaseException` | 读 diff + 定向测试 | 18 处均为 `except Exception:`；`KeyboardInterrupt` 可传播（代码级确认） | ☑ | diff 18 处仅异常类型变化 |
| E-02 | F841 无副作用损失 | 逐条 diff | DEL 类无调用副作用；EXPR 类调用保留 | ☑ | 84 条逐条执行；裸表达式 31 条保留调用 |
| E-03 | F401 无误删副作用 | diff 审查 + 导入烟测 + 全量 | 3 入口可导入；全量 0 失败 | ☑ | smoke 通过；全量 2522/36/0 |
| E-04 | E402 豁免不外溢 | 读 `per-file-ignores` + T042d-2 + T042d-6 | 仅 scripts/notebooks；tests 行级；核心 0 offender | ☑ | T042d-2/6 绿；E402 0 条 |
| E-05 | 级联清理 | 二轮 `ruff --select F841,F401` | 0 条（含 panels 766/769、test_multiple_testing:874） | ☑ | 级联 7 条已清；F841/F401 0 条 |
| E-06 | 守卫同步 | T042d-7 + 5 个既有守卫 | 11 pin + 5 例全绿 | ☑ | 定向 24 passed |

## 6. 性能

| # | 验收项 | 测试方法 | 通过条件 | 状态 | 证据 |
|---|---|---|---|---|---|
| P-01 | ruff 全仓耗时 | `Measure-Command` | ≤ 2 s（基线 0.08 s，P-042c P-01） | ☑ | 0.086 s |
| P-02 | 全量 pytest 时长 | 记录 `out/p042d_step9_full.log` | 记录值，不设硬门槛（基线 1539.50 s，P-042c） | ☑ | 1141.60 s（2522/36/0） |

## 7. 兼容性

| # | 验收项 | 测试方法 | 通过条件 | 状态 | 证据 |
|---|---|---|---|---|---|
| K-01 | CI 矩阵 | 读 ci.yml | 3.10/3.11/3.12 不变 | ☑ | git diff 空 |
| K-02 | 依赖锁 | `git diff -- requirements*` | 空 | ☑ | git diff 空 |
| K-03 | 默认数值路径 | 全量 + SHA fixture | 逐位不变 | ☑ | 全量 2522/36/0（含 SHA fixture） |
| K-04 | 缓存键 | 读码/测试 | 无变更（`v2.4.0-cache`） | ☑ | 无缓存键文件改动 |
| K-05 | 异常传播披露 | CHANGELOG | 明示 18 处不再吞 `BaseException` | ☑ | CHANGELOG v3.17.0「可见变化」 |
| K-06 | Python 3.10 兼容 | 测试文件 `tomli` fallback + 语法 | 3.10 可解析/运行 | ☑ | 测试文件含 `tomli` fallback；无 3.11+ 语法 |
| K-07 | 测试入口 | 命令 | `python -m pytest` | ☑ | 全部命令 |

## 8. ADD 审计（Step 10 回填）

| # | 审计项 | 通过条件 | 状态 | 证据 |
|---|---|---|---|---|
| A-01 | 可测试约束 | 每个修正有测试或命令承载 | ☑ | Step 10 PASS：E722/F841/F401/E402 分别由 ruff 门禁 + T042d-2/4/5/6 + 全量回归承载；版本/ADR/发布由 T042d-7/8/9 承载 |
| A-02 | 模块映射 | D→I→V 双向完整 | ☑ | Step 10 PASS：DESIGN D1-D7 ↔ IMPL I-1~I-10 ↔ 本清单 §0/§2-§4 映射闭环，无悬空 |
| A-03 | 接口契约 | 签名/`__all__`/可选依赖语义一致 | ☑ | Step 10 PASS：`git diff` 无 `def` 行变更；T042d-4（13 名 / `__all__` 6 名）与 T042d-5（numba/optuna 探测）绿 |
| A-04 | 修正阻断项 | P1/P2 清零；P3 披露或修复 | ☑ | Step 10 PASS：0×P1 / 0×P2；5×P3 文档精度问题已就地订正（S10-1~S10-5，见 §10.2） |

## 9. Step 8 一致性复核记录（2026-12-08）

**方式**：独立只读子代理（general-purpose，未参与撰写）执行 A-D 机械核验：563 拆分逐条比对、§0 映射与编号真实性、67 项统计、红绿预算、11 pin/5 守卫、T042d-1~10 ↔ I-8、互链/术语/版本链、路径与约束扫描。复核者未改写任何文件。

**首轮判定**：不可 verified（**1×P2** / 0×P1 / 6×P3）。主代理逐条回源核验后全部采信并订正。

| 编号 | 等级 | 发现（证据） | 处置 |
|---|---|---|---|
| S8-1 | **P2** | DESIGN §5 的 INV-2→T042d-5、INV-7→T042d-4、INV-8→T042d-8、INV-9→T042d-9 与 §7 V-9/V-10 的 T042d 编号系统性错位一位（§3.4 矩阵为准） | 回改为 INV-2→4、INV-7→3、INV-8→7、INV-9→8；V-9→7、V-10→8/9（DESIGN §12 S8-1） |
| S8-2 | P3 | RESEARCH §6/§7 残留“10 pin”，与 F-8/DESIGN/IMPL 的 11 pin 不一致 | 两处改 11 pin |
| S8-3 | P3 | DESIGN D3/§0/§3.2 仍写“try 14 条全部保留 + noqa”，与 IMPL I-4“6 探测 + 8 删除”矛盾 | 三处改为“6 保留 + 8 删除（共 14）” |
| S8-4 | P3 | RESEARCH `type: research` 与模板/p042c 的 `type: design` 不一致；DESIGN/RESEARCH 正文状态行过时 | RESEARCH type 改 design；两处状态行更新 |
| S8-5 | P3 | DESIGN §3.4 写“核心 9 文件”，实为“6 文件 / 9 条” | 订正 |
| S8-6 | P3 | IMPL I-7 写“DECISIONS.md 末尾（ADR-061 之后）”，实际 ADR-061 之后还有 `## 路线图`（L3935-EOF） | 改为“ADR-061 之后、`## 路线图` 之前” |
| S8-7 | P3 | 三处小口径差异：CHECKLIST F-06“UNPACK 3 行”、DESIGN “L168 交叉断言” vs IMPL “L169”、DESIGN §10“11 点含 2 个 select 守卫” | 统一为“UNPACK 2 + 预清 766/769”“L168-169”“11 pin + 2 个 select 守卫（共 5 个既有测试）” |

**核验读数（吻合项）**：evidence 563 行（18/84/349/112）；F841 48+30+3+1+2；F401 14=6+8；E402 48/11/44/9（tests 23 文件 44 条）；67 = C8+F24+I6+N10+E6+P2+K7+A4；红 7/守 3/既有 5 = 12 red / 3 green；2522=2512+10；11 pin 行号全对；互链无悬空；MYPY_BASELINE 291 = 135+51+77+28；DECISIONS 无 ADR-062 冲突。

**判定 PASS_WITH_FIXES（1×P2 / 0×P1 / 6×P3，就地修复）→ CHECKLIST v1.1 verified，可进 Step 9。**

## 10. 统计与验收结论

### 10.1 统计（Step 9-10 回填）

| 类别 | 项数 | 通过 | 失败 | 待办 |
|---|---:|---:|---:|---:|
| 文档一致性 C | 8 | 8 | 0 | 0 |
| 功能 F | 24 | 24 | 0 | 0 |
| 接口 I | 6 | 6 | 0 | 0 |
| 不变式 N | 10 | 10 | 0 | 0 |
| 错误处理 E | 6 | 6 | 0 | 0 |
| 性能 P | 2 | 2 | 0 | 0 |
| 兼容性 K | 7 | 7 | 0 | 0 |
| ADD A | 4 | 4 | 0 | 0 |
| **合计** | **67** | **67** | **0** | **0** |

### 10.2 Step 10 ADD 审计与验收结论

**方式**：独立只读子代理（general-purpose，未参与撰写、未改写任何文件）按 A-01~A-04 审计；主代理逐条回源核验。

**判定**：A-01~A-04 全 PASS（0×P1 / 0×P2 / 5×P3 + 1 观察）。5×P3 均为文档精度问题，已就地订正：

| 编号 | 等级 | 发现 | 处置 |
|---|---|---|---|
| S10-1 | P3 | IMPL I-3 动作表 DEL 48 / EXPR 30 与 §9 实测 47 / 31 不一致 | 表与列表同步为 47 / 31；`test_tail_regime_score.py:37 fp` 由 DEL 移入 EXPR（保留构造） |
| S10-2 | P3 | CHECKLIST F-12 用全量 grep 会得 50 处（含 7 处既有 noqa），方法不可复现 | 测试方法改为 `--add-noqa` 输出 / `git diff` 新增计数 |
| S10-3 | P3 | DESIGN INV-7 验证项仅引 T042d-3（AST 无裸 `except:`），未断言替换后的异常类型 | 改为 `ruff --select E722`=0 + `git diff` + 定向 |
| S10-4 | P3 | DESIGN D6（CI/tox 命令不变）无对应实施项，映射链看似断点 | D6 补注「非变更决策，验证落 V-12 / I-05」 |
| S10-5 | P3 | IMPL C-2 表尾「合计 44 条」与「实际 43 条」口径冲突 | 表尾改为「计划 44 / 实际新增 43」，注明 `verify_fix1_manual.py` 的 1 行 F401 死导入 |
| S10-6 | 观察 | `tests/test_p042a_types_config_cleanup.py` L250 失败文案仍写「未同步到 3.16.0」 | 已改 3.17.0（不影响断言）；`pipelines_v2` 偶然再导出经复核无仓内访问，不处理 |

**结论**：CHECKLIST **67/67 全部通过**（C 8 / F 24 / I 6 / N 10 / E 6 / P 2 / K 7 / A 4）；全量 `python -m pytest` **2522 passed / 36 skipped / 0 failed**（1141.60 s，`out/p042d_step9_full.log`）；`ruff check .` 10 规则 `All checks passed!`；mypy 167 files Success。**P-042d 十步闭环，状态 done。**

## 11. 后续批次登记

| # | 事项 | 触发 |
|---|---|---|
| G-1 | TD-TYPE-01/02/03/05 共 291 条 mypy 错误 | 后续 mypy 收敛批 |
| G-2 | `ruff format` 全仓格式化 | 独立批次（本批非目标） |
| G-3 | Python 3.10 EOL 后续（2026-10-01 已 EOL） | 用户要求或 CI 无法安装 3.10 |
| G-4 | F841 中 EXPR 类裸表达式后续可读性清理 | 若后续启用 B018 类规则 |
