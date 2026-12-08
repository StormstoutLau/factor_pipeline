# RESEARCH：P-042d ruff 宽集扩张（E722/F841/F401/E402）

---

id: p042d-ruff-wide-rules-RESEARCH
type: design
version: 1.1
status: verified
date: 2026-12-08
depends: []
upstream: null
---

> **批次**：P-042d（P-042c 派生工程债 G-1：ruff 宽集 563 条）
> **基线**：v3.16.0，全量 **2512 passed / 36 skipped / 0 failed**；ruff 阻塞集 6 规则全仓绿；mypy 167 files Success
> **档位**：**T1**（改动 `modules/`、`backtest/`、`tests/`、`scripts/` 与门禁配置；非 Layer-0）
> **结论（v1.1，Step 2 复核后）**：建议分三阶段落地——A：E722+F841（102 条）；B：F401（349 条）；C：E402（112 条，需入口脚本豁免裁决）；版本 **3.17.0** + **ADR-062**。

---

## 1. 目标与范围

### 1.1 目标

把 ruff 阻塞集从 6 规则（`E9,F63,F7,F82,F541,E741`）扩张到 10 规则（追加 `E722,F841,F401,E402`），并在**不改变默认数值路径**的前提下清零 563 条存量违规。

### 1.2 范围内

| 规则 | 含义 | 条数 | 主要落点 |
|---|---|---|---|
| `E722` | 裸 `except:` | 18 | `modules/factor_adaptive_winsor` 17 + `factor_neutralizer` 1 |
| `F841` | 局部变量赋值未使用 | 84 | tests 58 / modules 13 / root 7 / backtest 4 / notebooks 1 / scripts 1 |
| `F401` | import 未使用 | 349 | tests 140 / modules 129 / backtest 38 / root 18 / notebooks 12 / adapters 7 / scripts 5 |
| `E402` | 模块级 import 不在文件顶部 | 112 | scripts 48 / tests 44 / notebooks 11 / root 7 / modules 1 / backtest 1 |

### 1.3 范围外

- 不扩 `E722/F841/F401/E402` 之外的 ruff 规则；
- 不做全仓格式化（`ruff format`）；
- 不改 mypy 白名单（TD-TYPE-01/02/03/05 留后续批）；
- 不改 CI 安装链与 tox 依赖（P-038 已对齐）。

---

## 2. 取证（实测，2026-12-08，v3.16.0 工作区）

> 命令：`ruff check . --select E722,F841,F401,E402 --output-format json`；取证脚本 `out/p042d_evidence.py`；明细 `out/p042d_evidence.txt`。

### F-1 总量与可自动修复面

| 指标 | 读数 |
|---|---|
| 总违规 | **563** |
| ruff 报告可修复 | **338** = F401 335 + F841 3 |
| 实际安全自动修 | **331** = F401 普通 328 + F841 3（F401 init 7 需手工改 `as`） |
| 需 unsafe / 人工 / 裁决 | **232** = E402 112 + E722 18 + F401 init 7 + F401 try 14 + F841 81 |

### F-2 E402：112 条，两类入口模式

| 类别 | 条数 | 分布 | 说明 |
|---|---|---|---|
| `sys.path` 注入后 import | **52** | tests 29 / scripts 23 | 测试/脚本先把仓根或父目录加入 `sys.path`，再导入 `factor_pipeline` / 顶层模块 |
| 其他（`other`） | **60** | notebooks 11 / scripts 25 / tests 15 / 核心 9 | 含 `logging`/`matplotlib`/`warnings` 设置后 import、`pytest.importorskip`、notebook cell 中途 import |

**核心 9 条（真乱序，可重排）**：
- `__init__.py:34/35/42`（logger 定义与 import 分组交错）
- `optimizer.py:35/38`
- `performance.py:19`
- `pipelines_v2.py:62`
- `backtest/health_bridge.py:31`
- `modules/factor_adaptive_winsor/core/transformers.py:18`

**关键判断**：E402 不是同质的“历史债”。约 103 条（tests 44 + scripts 48 + notebooks 11）是入口脚本/交互式 notebook 的**合法结构**（路径注入或环境设置后再 import）；只有核心 6~9 条是真正可重排的乱序。

### F-3 F401：349 条，三类

| 类别 | 条数 | 处置方向 |
|---|---|---|
| 普通未使用 | **328** | 自动删除（`ruff --fix`），人工审查副作用导入 |
| `try/except` 可选依赖探测 | **14** | 保留导入语义，`# noqa: F401` 或显式 `as` 别名 |
| `__init__.py` 包级再导出 | **7** | `adapters/__init__.py` 私有再导出（`_import_external_class` / `_temp_sys_path` / `HAS_ARCH` / `_arch_model` / 3 私有常量），用 `as` 别名显式再导出，**不改 `__all__`** |

**import 根分布（普通类 top）**：`typing` 94、`factor_pipeline` 63、`pytest` 32、`numpy` 19、`scipy` 10、`pathlib` 9、`warnings` 9、`datetime` 9、`dataclasses` 7、`sys` 7、`json` 7、`backtest` 7、`unittest` 7、`pandas` 4。

**副作用风险**：top 中无 `matplotlib` / `seaborn`；主要是标准库与数值库的未使用导入。`factor_pipeline` 63 条集中在 `tests/test_p1_fixes.py`（17）、`pipelines_v2.py`（7）、`notebooks/demo_v3_3_0.py`（6）、`notebooks/demo_v3_1_0.py`（6）等，需人工抽查是否存在“为副作用而导入”。

### F-4 F841：84 条，两类

| 类别 | 条数 | 说明 |
|---|---|---|
| 右侧含调用/下标（可能副作用） | **67** | 删除变量时须保留右侧表达式或确认无副作用 |
| 右侧字面量/纯表达式 | **17** | 其中 3 条为 `except Exception as e`（删 `as e`）；其余可删整行 |

**变量 top**：`results` 7、`comparisons` 5、`dates` 5、`result` 4、`adapter` 4、`e` 3。tests 占 58 条，多为“构造后未断言”的局部变量。

### F-5 E722：18 条，全部在 `modules/`

| 文件 | 条数 | 上下文 |
|---|---|---|
| `factor_adaptive_winsor/core/evaluators.py` | 7 | 统计检验（Shapiro / Kendall / 条件数 / 交叉验证）失败降级 |
| `factor_adaptive_winsor/core/data_diagnoser.py` | 4 | 多峰检测 / 时序分析失败降级 |
| `factor_adaptive_winsor/core/enhanced_transformers.py` | 4 | 核密度 / 混合模型阈值失败降级 |
| `factor_adaptive_winsor/core/transformers.py` | 2 | quantile 变换 / 标准化回退 |
| `factor_neutralizer/core/FactorNeutralizer.py` | 1 | 市值数据加载失败降级 |

**共性**：`except:` 后接 `pass` 或赋默认值，属“降级容错”路径。改为 `except Exception:` 不会改变正常路径，但会停止吞掉 `KeyboardInterrupt` / `SystemExit`（期望的修复）。

### F-6 自动修复可行性

| 规则 | `--fix` 安全面 | 风险 |
|---|---|---|
| F401 普通 328 | 高（删除未使用 import） | 低：副作用导入需人工审查；`__init__.py` 需先排除 |
| F841 84 | **低：仅 3 条 safe，81 条需 `--unsafe-fixes` 或手工** | 中：81 条须逐条 diff，确认右侧副作用表达式保留 |
| E722 18 | 无自动修复 | 手工改 `except Exception:` |
| E402 112 | 无自动修复 | 需设计裁决（重排 / noqa / per-file-ignores） |

### F-7 门禁与 CI 影响

- `pyproject.toml`：`select` 6 → 10；`[tool.ruff] extend-exclude = ["out"]` 不变。
- `.github/workflows/ci.yml`：lint job 命令不变（实为 `ruff check .`，ci.yml L175），仅规则集变化，无需改 workflow。
- `tox.ini [testenv:lint]`：命令不变，自动继承新规则集。
- 预计 ruff 全仓耗时从 ~0.08 s 增至 ~0.2 s（规则更多），仍远低于 2 s 门槛。

### F-8 版本与 ADR

- 当前 **3.16.0**；本批新增 4 条门禁规则 + 异常语义收窄 + 删除死 import/变量，建议 **3.17.0（minor）**。
- 新增 **ADR-062**：ruff 宽集扩张与 E402 入口脚本豁免；占用表 `ADR-062 | ... | v3.17.0, 2026-12-08`。
- 版本 pin **11 处**（8 锚点 + 3 守卫测试：test_p042b-16 / test_p042a-11 / test_p042c-09），沿用 P-042c 口径并纳入其历史守卫。

---

## 3. 方案选项

### 3.1 E402 处置（唯一需要设计裁决的面）

| 方案 | 内容 | 优点 | 缺点 |
|---|---|---|---|
| **A（倾向）** | `scripts/**` + `notebooks/**` 用 `per-file-ignores = ["E402"]`（59 条）；`tests/**` 44 条用行级 `# noqa: E402`；核心 6~9 条重排修复 | 入口脚本/notebook 的合法结构集中豁免；tests 保留检查；核心保持全仓口径 | 引入 2 条 per-file-ignores，与 P-042c“不做 per-file-ignores”原则需显式说明例外 |
| B | 全部 112 条行级 `# noqa: E402` | 无 per-file-ignores | 112 处噪声，难审计 |
| C | E402 不纳入阻塞集（只扩 3 规则 451 条） | 风险最低 | 违背用户“563 全量”裁决 |
| D | scripts/notebooks/tests 全部 per-file-ignores（103 条），核心 9 条重排 | 最集中 | tests 失去 E402 检查，可能掩盖真乱序 |

**倾向 A**：豁免只给“入口脚本/交互式 notebook”，tests 仍逐行标注路径注入的必要性；核心模块重排。

**例外论证（回应 P-042c「不做 per-file-ignores」）**：P-042c 的禁令针对 F541/E741 这类**代码风格债**——任何文件都应按同一口径修复，per-file-ignores 会按历史负担开洞。E402 在 `scripts/**` 与 `notebooks/**` 属于**入口脚本/交互式 notebook 的运行结构**：脚本必须先注入 `sys.path` 或设置 `matplotlib` 后端，notebook 按 cell 分段导入；这不是可“修好”的债，而是文件性质。豁免按“文件类型”而非“历史负担”，且 `tests/**` 不豁免（保留逐行 noqa），核心模块重排。

**未采用备选**：tests 侧集中到 `conftest.py` 统一注入 `sys.path` 可减少 29 条 E402，但需改 29 个测试文件的导入顺序，且会掩盖单文件可独立运行性；回归面大于收益，不采用。

### 3.2 实施阶段

| 阶段 | 规则 | 条数 | 方式 |
|---|---|---|---|
| A | E722 + F841 | 102 | E722 手工改 `except Exception:`；F841 手工/`--unsafe-fixes` + 逐条 diff（仅 3 条 safe） |
| B | F401 | 349 | 普通 328 自动修 + 审查；init 7 用 `as` 别名；try 14 加 `# noqa: F401` |
| C | E402 | 112 | 方案 A 的 per-file-ignores + tests noqa + 核心重排 |

每阶段独立跑定向 + 全量回归；任一阶段失败即回退该阶段。

---

## 4. 影响面

| 面 | 变更 | 兼容性 |
|---|---|---|
| 异常传播 | 18 处裸 `except:` → `except Exception:` | 行为微调（不再吞 `BaseException`），CHANGELOG 披露 |
| import 面 | 删除 328 条未使用 import；7 条再导出改 `as` 别名 | 不改变公开 API；副作用导入需逐条确认 |
| 死变量 | 删除 84 条未使用局部变量 | 不改变返回值；保留右侧副作用表达式 |
| 门禁 | ruff select 6 → 10；scripts/notebooks 豁免 E402 | CI 命令不变；新增 2 条 per-file-ignores |
| 数值路径 | 零变更（不触碰计算逻辑） | 全量回归验证 |

---

## 5. 未决问题（Step 3 裁决）

| # | 问题 | 选项 | 倾向 |
|---|---|---|---|
| U-1 | E402 豁免形态 | 方案 A / B / C / D | **A**：scripts+notebooks per-file-ignores；tests noqa；核心重排 |
| U-2 | E722 异常类型 | `except Exception` / 具体异常元组 / `# noqa` | **`except Exception`**；逐条确认降级语义 |
| U-3 | F401 `try_import` 14 条 | `# noqa: F401` / `as` 别名 / 删除 | **`# noqa: F401` + 原因注释**（可选依赖探测） |
| U-4 | F401 init 7 条 | `as` 别名 / `# noqa` / 改 `__all__` | **`as` 别名**（不改 `__all__` 契约） |
| U-5 | 版本与 ADR | 3.16.1 patch / **3.17.0 minor** + ADR-062 | **3.17.0 + ADR-062** |

---

## 6. 风险与缓解

| 风险 | 等级 | 缓解 |
|---|---|---|
| F401 自动修复误删副作用导入 | 中 | 先排除 `__init__.py` 与 `try_import`；对 `factor_pipeline`/`matplotlib` 类导入逐条审查；全量回归 |
| E722 改 `except Exception` 改变极端路径 | 中 | 逐条确认 except 后逻辑；winsor/neutralizer 定向测试覆盖 |
| E402 per-file-ignores 削弱门禁 | 低 | 仅 scripts/notebooks；ADR-062 记录例外理由；tests 保留行级检查 |
| F841 81 条 unsafe fix 误删副作用 | 中 | 逐条 diff；右侧含调用/下标的保留表达式；分批提交 |
| 563 条一次落地回归面大 | 中 | 分 A/B/C 三阶段，每阶段独立验收 |
| 版本 pin 遗漏 | 低 | 沿用 P-042c 的 11 pin 机械测试 |

---

## 7. 验证计划（初稿）

- V-1：`ruff check .` exit 0（10 规则全仓绿）
- V-2：`ruff check . --select E722,F841,F401,E402` 0 条
- V-3：`ruff check . --select E402` 仅豁免文件外 0 条（或按方案 A 统计）
- V-4：定向测试（winsor / neutralizer / 受影响测试文件）
- V-5：全量 `python -m pytest` = 2512/36/0
- V-6：mypy 167 files Success（不受影响）
- V-7：版本 11 pin = 3.17.0
- V-8：导入烟测与默认 SHA fixture
- V-9：`git diff` 确认未改 CI 安装链 / requirements

### 7.1 Step 2 独立复核（2026-12-08）

**方式**：独立只读子代理（未参与撰写）重跑 ruff 统计、抽查 `out/p042d_evidence.txt` 与源码、核对 CI 命令。复核者未改写任何文件。

**首轮判定**：暂不可 verified（0×P1 / 2×P2 / 5×P3）。主代理逐条回源核验后全部采信并订正。

| 编号 | 等级 | 发现 | 处置 |
|---|---|---|---|
| R-1 | P2 | F841 仅 3 条 safe，81 条需 `--unsafe-fixes`；原文按“自动修”低估 | F-1/F-6/§3.2/§6 订正 |
| R-2 | P2 | E402 per-file-ignores 与 P-042c 原则冲突，未给例外论据 | §3.1 补例外论证 + 未采用备选 |
| R-3 | P3 | other 60 子分布错误（notebooks 10 / 核心 6；实为 11 / 9） | F-2 订正并补 optimizer/performance |
| R-4 | P3 | CI 命令误引 | F-7 订正为 `ruff check .`（ci.yml L175） |
| R-5 | P3 | F401 文件分布括注偏差（pipelines_v2 6→7） | F-3 订正 |
| R-6 | P3 | F841 的 3 条 `except ... as e` 被归入“删整行” | F-4 订正为“删 `as e`” |
| R-7 | P3 | 未评估 tests 集中 sys.path 备选 | §3.1 补“未采用”理由 |

**判定 PASS_WITH_FIXES（0×P1 / 2×P2 / 5×P3，就地修复）→ RESEARCH v1.1 verified，可进 Step 3。**

---

## 8. 下一步

1. ~~Step 2：独立只读复核本 RESEARCH~~（已完成，R-1~R-7 见 §7.1）；
2. ~~Step 3-4：DESIGN（U-1~U-5 裁决、分阶段红绿预算、INV、回退点）~~（已完成，见 [DESIGN.md](./DESIGN.md) v1.1）；
3. Step 5-10：按 A/B/C 三阶段实施与验收（见 [IMPLEMENTATION.md](./IMPLEMENTATION.md) / [CHECKLIST.md](./CHECKLIST.md)）。
