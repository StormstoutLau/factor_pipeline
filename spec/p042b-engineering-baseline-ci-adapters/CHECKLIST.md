# 审查验收 Checklist：P-042b 工程基线收口（CI 静态检查 / adapters 拆分）

---

id: p042b-engineering-baseline-ci-adapters-CHECKLIST
type: design
version: 1.4
status: final
date: 2026-12-07
depends: [p042b-engineering-baseline-ci-adapters-IMPLEMENTATION, p042b-engineering-baseline-ci-adapters-DESIGN]
upstream: null
---

> **Feature**: P-042 ① `ruff` + `mypy` 进 CI 且绿；④ `adapters.py`（1546 行）拆为同路径包 `adapters/`；版本 3.15.0。
> **创建日期**: 2026-12-07
> **状态**: **final**（v1.4，2026-12-07：Step 10 ADD 审计 **PASS_WITH_FIXES**（A-1 5/5 档位 A；0×P1/0×P2/3×P3 就地修复/披露，记录 §15）；十步闭环，V-91 有条件项挂 F-6；v1.4 收口 §11 F-4——PROGRESS P-042 父行 / P-034 / P2·P3 视图已对齐）
> **Spec 步骤**: Step 7-8, 9, 10
> **基于实施**: [IMPLEMENTATION.md](./IMPLEMENTATION.md)（v1.2 verified）
> **基于设计**: [DESIGN.md](./DESIGN.md)（v1.4 verified）
> **基于调研**: [RESEARCH.md](./RESEARCH.md)（v1.2 verified）
> **测试入口**: `python -m pytest`（U-9 方案 A）

---

## 0. 验收映射（PROGRESS P-042 ①④ → 本清单）

| PROGRESS 验收项 | 本清单落点 |
|---|---|
| ① ruff/mypy 进 CI 且绿 | V-13~V-43 |
| ④ adapters 按步骤类型拆分后定向测试全绿、默认 SHA 不变 | V-44~V-57、K-2/K-3 |
| ②③⑤（P-042a 已完成） | 不在本批重复验收 |
| ⑥ 全量回归 0 新增失败 | K-1（不计入 101 项，P-046/P-047/P-042a 先例） |

### 0.1 派生需求登记（Step 8 D6 预置）

| # | 派生需求 | 来源 | 验收落点 |
|---|---|---|---|
| D-1 | `scripts/verify_p3_manual.py` 源路径改读 `adapters/*.py`（非 DESIGN 初始声明） | S5-0 前置发现 | V-56 |
| D-2 | `HAS_ARCH` / `_arch_model` 包级再导出（手工脚本契约） | S5-0 | V-46 |
| D-3 | `tests/verify_objective_function.py` 显示标签 `"adapters.py"` → `"adapters/"` | Step 5 可选同步 | V-101 |

## 1. 文档一致性验收（Step 8）

### 1.1 RESEARCH ↔ DESIGN

| # | 检查项 | 状态 | 说明 |
|---|--------|------|------|
| V-1 | DESIGN D1-D8 均可追溯到 RESEARCH F-1~F-9 / U-1~U-7（DESIGN §2.1 逐行） | ☑ | S8：逐行核实；D2 勘误 S8-R1 后成立 |
| V-2 | 拆批边界一致：P-042a ②③⑤ 已完成、P-042b ①④（RESEARCH 头部 + DESIGN §2.3） | ☑ | S8：三处口径一致 |
| V-3 | DESIGN §2.4 补测读数（ruff 926/262/10；mypy 1.14.1 291/414 / 2.4.1 266）与 RESEARCH F-5/F-6「未取证」声明的衔接一致 | ☑ | S7 自纠 + S8-R3 RESEARCH 勘误后成立 |
| V-4 | DESIGN §4.1 再导出契约（6 公共 + 4 私有属性 + 3 私有常量）↔ IMPL I-7c（13 名） | ☑ | S8：逐符号一致；§3.2/§6.1/§7 旧口径经 S8-R4 修正 |

### 1.2 DESIGN ↔ IMPLEMENTATION

| # | 检查项 | 状态 | 说明 |
|---|--------|------|------|
| V-5 | DESIGN §4.3 配置（6 键 + 2 overrides）↔ IMPL I-4 逐键一致 | ☑ | S8：逐键逐值逐注释一致；Step 9 按 §4.4 扩容至 6 条（S9-3 披露，IMPL §14.2） |
| V-6 | DESIGN INV-1~14 ↔ IMPL §8 实施位置表逐条 | ☑ | S8：14 行齐备 |
| V-7 | IMPL I-1~I-16 每项至少映射一个 V 项（I-16 为可选标签，映射 V-101） | ☑ | S8：含 I-8→V-32/33/35、I-10→V-56 |
| V-8 | T042b-1~17 每例映射 V 项（§2.2~§2.5 逐例） | ☑ | S8：无幽灵编号；Step 9 实测红/守护成立（§14） |

### 1.3 IMPLEMENTATION ↔ CHECKLIST

| # | 检查项 | 状态 | 说明 |
|---|--------|------|------|
| V-9 | 红绿预算一致：14 红 + 3 守护 = 17；全量 2483 + 17 = 2500 | ☑ | S8 分类一致；S9-1 修正后红态实测 14F/3P，绿 17P，全量 2500/36/0 |
| V-10 | 术语一致（`adapters/`、`__module__`、`TD-TYPE`、`MYPY_BASELINE`、`lint`、`E9,F63,F7,F82`） | ☑ | S8：抽查统一；Step 9 台账落盘 |
| V-11 | 无设计未覆盖的实施：S5-0（verify_p3_manual）已回填 DESIGN §4.1/§10.3 + IMPL I-10 | ☑ | S8：双向核实 |
| V-12 | 文档版本链：RESEARCH v1.2 verified / DESIGN v1.4 verified / IMPL v1.2 verified | ☑ | Step 9 回填 IMPL §14 + DESIGN §11.1 证据等级后升级 |

## 2. 功能验收

### 2.1 ① 阻断缺陷（I-1~I-3）

| # | 验收项 | 测试方法 | 通过条件 | 状态 | 证据 |
|---|--------|---------|---------|------|------|
| V-13 | L183 类型注释合法 | T042b-13 + mypy | 无 `code ->` 尾巴；`# type: Dict[int, list]` 命中；mypy 不再 `[syntax]` | ☑ | T042b-13 绿；mypy exit 0 |
| V-14 | 全仓 F821 == 0 | `ruff check . --select F821` | exit 0，输出 `All checks passed` 或 0 条 | ☑ | 10 → 0，`All checks passed` |
| V-15 | data_bridge 前向引用 | 静态 + ruff | `TYPE_CHECKING` 导入 `DataLoaderV3`；`from __future__ import annotations` 保留 | ☑ | L16 future + L22-23 TYPE_CHECKING 块 |
| V-16 | multiple_testing 注解导入 | 静态 + ruff | `TYPE_CHECKING` 下 `import pandas as pd`；L649-L650 不再 F821 | ☑ | L26-L30；F821 清零 |
| V-17 | error_handling 导入 | 静态 + 导入烟测 | 顶部含 `np`/`pd`/`json`；L369-L371 重复导入已移；模块可导入 | ☑ | 顶部 L5-L14；底部块删除；导入烟测通过 |
| V-18 | create_fallback_data 可调用 | T042b-14 | `(3,2)` + `"zeros"` → `shape == (3,2)` | ☑ | T042b-14 绿；父目录直调 `(3, 2)` |
| V-19 | FactorNeutralizer del 顺序 | 静态 + 定向 | `len(y_clean)` 位于 `del y_clean` 之前；NUMBA 分支无 `NameError` | ☑ | L772-L774 顺序调整；定向回归通过 |
| V-20 | demo `plt` 局部导入 | T042b-15 | `_plot_W_heatmap` 函数块含 `import matplotlib.pyplot as plt` | ☑ | T042b-15 绿 |
| V-21 | 默认数值路径零变更 | 定向回归 + git diff | 上述修复不涉及数值计算；定向测试与全量 0 新增失败 | ☑ | 定向 245 passed；全量 2500/36/0 |

### 2.2 ① ruff（I-4）

| # | 验收项 | 测试方法 | 通过条件 | 状态 | 证据 |
|---|--------|---------|---------|------|------|
| V-22 | `[tool.ruff]` 存在 | T042b-9 | `target-version == "py39"` | ☑ | T042b-9 绿 |
| V-23 | 阻塞规则集精确 | T042b-9 | `select == ["E9","F63","F7","F82"]` | ☑ | 同上 |
| V-24 | 本地产物排除 | 静态 | `extend-exclude` 含 `out` | ☑ | pyproject L82 |
| V-25 | 全仓 ruff 绿 | `ruff check .` | exit 0 | ☑ | `All checks passed`（仓根） |
| V-26 | ruff 版本 pin | T042b-11/12 | CI `RUFF_VERSION == "0.17.6"` 且 tox 一致 | ☑ | T042b-11/12 绿 |
| V-27 | 未扩张门禁 | git diff / 配置 | 无 `ruff format`、无 `E4/E7/E9/F` 全量 select | ☑ | diff 仅新增窄集配置 |

### 2.3 ① mypy（I-4/I-8）

| # | 验收项 | 测试方法 | 通过条件 | 状态 | 证据 |
|---|--------|---------|---------|------|------|
| V-28 | `[tool.mypy]` 6 键 | T042b-10 | python_version/ explicit_package_bases / ignore_missing_imports / follow_imports=silent / warn_unused_configs / show_error_codes | ☑ | T042b-10 绿 |
| V-29 | 检查范围 | CI 命令 + 静态 | 仅 `factor_pipeline/modules` + `factor_pipeline/backtest` | ☑ | CI lint job / tox lint 同构 |
| V-30 | silent 模式固定 | T042b-10 | `follow_imports == "silent"`，无 `skip` | ☑ | 配置与 CI 均无 skip |
| V-31 | 白名单 ≤6 且带 TD | T042b-10 | `len(overrides) <= 6` 且 `# TD-TYPE-` 数相等 | ☑ | 6 条 override / 6 个 TD 注释 |
| V-32 | 台账 schema | 静态 | `MYPY_BASELINE.md` 含 TD-ID/module/基线/冻结日期/移除触发/责任人 | ☑ | [MYPY_BASELINE.md](./MYPY_BASELINE.md) §1 六列齐备 |
| V-33 | 台账数值 | 静态 + 实测 | TD-TYPE-01=135 / TD-TYPE-02=51（mypy 2.4.1） | ☑ | 台账 §1；另有 03=77 / 04=38 / 05=28 / 06=9，合计 338 ≤400 |
| V-34 | mypy 绿 | 本地 + CI | `mypy --config-file ...` exit 0 | ☑ | `Success: no issues found in 167 source files` |
| V-35 | backtest 基线冻结 | 台账 | U-1 已填实际条目或显式「0 错误」 | ☑ | TD-TYPE-03 = 77（15 文件分布见台账 §3） |
| V-36 | mypy 版本 pin | T042b-11/12 | CI `MYPY_VERSION == "2.4.1"` 且 tox 一致 | ☑ | T042b-11/12 绿 |

### 2.4 ① CI / tox（I-5/I-6）

| # | 验收项 | 测试方法 | 通过条件 | 状态 | 证据 |
|---|--------|---------|---------|------|------|
| V-37 | CI 版本 env | T042b-11 | `RUFF_VERSION` / `MYPY_VERSION` 在 workflow env | ☑ | `yaml.safe_load` 实测 env 含两键 |
| V-38 | lint job 存在 | T042b-11 | `lint:` job 含 `ruff check .` 与 `mypy --config-file factor_pipeline/pyproject.toml` | ☑ | T042b-11 绿；jobs = test/lint/lock-check/coverage |
| V-39 | lint job 轻量 | 静态 | 不 checkout 外部仓、单 Python 3.11、不进矩阵 | ☑ | job 定义仅 checkout + 2 工具 |
| V-40 | test job 未变 | git diff | `test` job 的安装链/矩阵/命令零改动 | ☑ | diff 仅 env 增 2 行 + 插入 lint job |
| V-41 | tox pin 一致 | T042b-12 | `ruff==0.17.6` / `mypy==2.4.1` 与 CI env 相等 | ☑ | T042b-12 绿 |
| V-42 | tox 命令同构 | 静态 | mypy 在父目录（继承 changedir）+ `--config-file factor_pipeline/pyproject.toml`；ruff `--config` | ☑ | tox.ini L69-L79 |
| V-43 | lock 不受影响 | git diff | `requirements.in` / `requirements.lock` 未修改；`lock-check` 不触发 | ☑ | 两文件不在 diff |

### 2.5 ④ adapters 包化（I-7）

| # | 验收项 | 测试方法 | 通过条件 | 状态 | 证据 |
|---|--------|---------|---------|------|------|
| V-44 | 包形态 | T042b-1 | `adapters.py` 不存在；`adapters/__init__.py` 存在且 `__path__` 可用 | ☑ | T042b-1 绿 |
| V-45 | `__all__` 精确 | T042b-2 | 恰为 6 个公共名 | ☑ | T042b-2 绿 |
| V-46 | 私有契约 | T042b-4 | 4 私有属性 + 3 私有常量共 7 项可导入 | ☑ | T042b-4 绿；13 名冒烟通过 |
| V-47 | 类归属 | T042b-5 | 6 类 `__module__` 与 DESIGN §4.2 逐一一致 | ☑ | T042b-5 绿 |
| V-48 | 行数上限 | T042b-6 | 子模块 ≤500；`__init__.py` ≤60 | ☑ | 实测 27/44/79/160/194/270/372/484 |
| V-49 | 类唯一定义 | T042b-7 | 每类在包内 AST 计数 == 1 | ☑ | T042b-7 绿 |
| V-50 | 导入烟测 | T042b-8 | `factor_pipeline` / `pipeline` / `pipelines_v2` 导入成功；`demo.py` 可编译 | ☑ | T042b-8 绿 |
| V-51 | 继承关系 | T042b-3 | 4 类为 `PipelineStep` 子类；`OrthogonalizerAdapter` 不是 | ☑ | T042b-3 绿 |
| V-52 | 常量归属 | 静态 | processing/neutralizer/garch 各自持有 DESIGN §I-7b 指定常量 | ☑ | processing 7 / neutralizer 2 / garch 5 |
| V-53 | logger 名不变 | 静态 | 子模块均用 `logging.getLogger("factor_pipeline.adapters")` | ☑ | 6 处（base 无日志，不需要） |
| V-54 | 方法体零变更 | git diff 语义核对 | 仅导入行/位置调整；无逻辑改写（F821 三文件除外） | ☑ | AST 核对：6 类 + `_temp_sys_path` 逐字一致；唯一差异 `_import_external_class`（S9-5） |
| V-55 | 调用方零改动 | git diff | `pipeline.py` / `pipelines_v2.py` / `__init__.py` / `demo.py` 不在 diff | ☑ | 四文件均不在 `git status` |
| V-56 | 手工脚本适配 | I-10 + 静态 | `verify_p3_manual.py` 拼接 `adapters/*.py`；L67-L82 断言可检出 | ☑ | 脚本 5/5 PASS |
| V-57 | 影响披露 | CHANGELOG 走查 | `__module__` 变化 + 不承诺 pickle 兼容已披露 | ☑ | CHANGELOG v3.15.0「可见变化」 |

### 2.6 发布（I-11~I-15）

| # | 验收项 | 测试方法 | 通过条件 | 状态 | 证据 |
|---|--------|---------|---------|------|------|
| V-58 | 八锚点 3.15.0 | T042b-16 | 8 处字符串全命中 | ☑ | T042b-16 绿（另加 P-042a 守卫断言，S9-2） |
| V-59 | README 新块 | 静态 | `### v3.15.0` 位于旧块 L44 前 | ☑ | README L44-L52 |
| V-60 | CHANGELOG 首条 | 静态 | `## v3.15.0` 为 L3 首条 | ☑ | CHANGELOG L3 |
| V-61 | ADR-060 | DECISIONS 走查 | 含背景/决策/影响/替代/回滚；占用表 `ADR-060` 已登记 | ☑ | DECISIONS L63 + ADR-060 全文 |
| V-62 | ARCHITECTURE 同步 | T042b-17 | 4 处 `adapters.py` → `adapters/` / `adapters/base.py` | ☑ | T042b-17 绿 |
| V-63 | PROGRESS/DEV_PROGRESS | 走查 | P-042b 状态与链路更新；DEV_PROGRESS 新增行 | ☑ | PROGRESS L56/L69；DEV_PROGRESS §2 注记 + §5 v3.15.0 行 |

## 3. 接口验收

| # | 验收项 | 通过条件 | 状态 |
|---|--------|---------|------|
| V-64 | `PipelineStep` 签名 | `__init__(name, step_type, enabled=True, **params)` 与 4 个抽象/具体方法逐字不变 | ☑ |
| V-65 | 5 Adapter 构造签名 | 参数名、默认值、顺序逐字不变 | ☑ |
| V-66 | 包级 13 名 | `from factor_pipeline.adapters import ...` 13 名全部成功 | ☑ |
| V-67 | 裸导入兼容 | `demo.py` 的 `from adapters import ...` 仍可解析（包名不变） | ☑ |
| V-68 | CI 命令接口 | ruff/mypy 参数与 DESIGN §3.4/IMPL §5.2 一致 | ☑ |

> V-64/V-65 证据：AST 等价核对（`out/p042b_ast_check.py`）逐类 dump 一致，签名含在类节点内；V-66 证据：13 名冒烟命令通过。

## 4. 不变式验收（DESIGN §8）

| # | 不变式 | 验证方法 | 状态 |
|---|--------|---------|------|
| V-69 | INV-1 包形态 | T042b-1 | ☑ |
| V-70 | INV-2 再导出 | T042b-2/4 | ☑ |
| V-71 | INV-3 `__module__` | T042b-5 | ☑ |
| V-72 | INV-4 行数 | T042b-6 | ☑ |
| V-73 | INV-5 唯一定义/方法体 | T042b-7 + diff | ☑ |
| V-74 | INV-6 四文件零改动 | T042b-8 + diff | ☑ |
| V-75 | INV-7 ruff select | T042b-9 | ☑ |
| V-76 | INV-8 mypy 六键 | T042b-10 | ☑ |
| V-77 | INV-9 白名单台账 | T042b-10 + 台账 | ☑ |
| V-78 | INV-10 L183 可解析 | T042b-13 + mypy | ☑ |
| V-79 | INV-11 F821==0 | V-14 | ☑ |
| V-80 | INV-12 版本八锚点 | T042b-16 | ☑ |
| V-81 | INV-13 数值零变更 | 全量 + 定向 | ☑ |
| V-82 | INV-14 test job 不变 | git diff | ☑ |

## 5. 错误处理验收（DESIGN §7）

| # | 场景 | 触发方式 | 预期行为 | 状态 |
|---|------|---------|---------|------|
| V-83 | 配置未找到 | CI 命令带 `--config-file` | 不依赖 cwd；mypy 读到 6 键配置 | ☑ |
| V-84 | skip 崩溃规避 | 静态 | 配置与 CI 均无 `follow-imports=skip` | ☑ |
| V-85 | 白名单超限/无 TD | T042b-10 | 断言失败 | ☑ |
| V-86 | 包/文件两态 | T042b-1 | 断言失败 | ☑ |
| V-87 | 私有符号遗漏 | T042b-4 | 断言失败 | ☑ |
| V-88 | CI 安装失败 | lint job 日志 | 显式失败（不静默跳过） | ☑ |

> V-88 证据：lint job 使用 `set -euo pipefail` + 显式 `pip install "ruff==${RUFF_VERSION}"`，版本不存在即 job 失败；CI 首跑待推送后观测（不阻塞本批）。

## 6. 性能验收

| # | 指标 | 目标 | 实测 | 状态 |
|---|------|------|------|------|
| V-89 | lint job 时长 | < 2 min | ruff 全仓 1.09 s + mypy 167 文件 2.45 s（`out/p042b_perf.txt`，热缓存） | ☑ |
| V-90 | `import factor_pipeline` 冷启动 | ≤ 5 s（基线 ~3.2 s） | **3.30 s**（`out/p042b_import_cold.txt`） | ☑ |
| V-91 | 全量回归时长 | ≤ 基线 +10%（~980 s） | **1965.45 s**（`out/p042b_step9_full2.log`）——本机负载归因，待复测 | ☐ |

## 7. 兼容性验收

| # | 项 | 通过条件 | 状态 |
|---|----|---------|------|
| V-92 | CI 测试矩阵 | 3.10/3.11/3.12 未变；lint 单 3.11 | ☑ |
| V-93 | 工具目标版本 | ruff `py39` / mypy `python_version=3.9` | ☑ |
| V-94 | 导入路径 | `factor_pipeline.adapters.X` 全兼容 | ☑ |
| V-95 | pickle 披露 | CHANGELOG 明示不承诺跨版本 | ☑ |
| V-96 | 支持声明 | `requires-python` / classifiers 未改 | ☑ |

## 8. 文档完整性

| # | 文档 | 存在 | 与实现一致 | 状态 |
|---|------|------|----------|------|
| V-97 | 四件套（RESEARCH/DESIGN/IMPL/CHECKLIST） | ☑ | ☑ | ☑ |
| V-98 | `MYPY_BASELINE.md` | ☑ | ☑ | ☑ |
| V-99 | ADR-060 | ☑ | ☑ | ☑ |
| V-100 | PROGRESS L56/L69 | ☑ | — | ☑ |
| V-101 | 历史文档白名单（`docs/EXECUTION_*` 等不追改；可选标签同步） | ☑ | — | ☑ |

## 9. ADD 审计（Step 10，已完成，记录 §15）

### 9.1 Spec 质量门（Phase 0）

| 维度 | 得分（0-1） | 说明 |
|------|-----------|------|
| 可测试约束 | 1 | 抽查 V-13/22/31/44/45/48/59/60/91/9 等 15+ 项均可机械核验；V-48 行数 / V-34 mypy 读数已实测复核 |
| 模块映射 | 1 | D1-D8 → I-1~I-16 → V 项三级映射齐备，I-16 显式挂 V-101，无悬空 |
| 接口契约 | 1 | 13 名契约 DESIGN §4.1 + IMPL I-7c 全文；签名 / 6 mypy 键 / CI 命令逐字明确；tox ruff 形态差异 S6-2 已声明 |
| 修正项 | 1 | S4/S5/S6/S8/S9 系列全部文档+代码双落（S9-1 tests L75-76 / S9-2 L166-170 / S9-5 _imports.py L69） |
| 跨模块契约 | 1 | 0.17.6/2.4.1 ci.yml ↔ tox.ini ↔ T042b-12 三方一致；6 overrides 与 TD 注释数机械断言相等；mypy 命令逐词同构 |
| **总分** | **5/5** | **档位**: **A** |

### 9.2 ADD 审计发现

| 严重性 | 发现 | 证据 | 修复建议 | 处置 |
|--------|------|------|---------|------|
| P1 | （无） | — | — | — |
| P2 | （无） | — | — | — |
| P3 | S10-1 红态修正工件缺失：`out/p042b_step9_red.log` 仅存首跑 13F/4P | 日志末行实测 `13 failed, 4 passed` | 注记工件口径 | **就地修复**：IMPL §14.1 注记「现存工件即首跑」，修正态由 test_06 断言逻辑承载 |
| P3 | S10-2 活代码注释残留已删文件引用 | ablation_runner.py L1004 `(adapters.py:796)` | 改指新路径 | **就地修复**：改 `(adapters/orthogonalizer.py, ADR-020)` |
| P3 | S10-3 V-91 判据中途放宽且负载归因无直接证据工件 | CHECKLIST §14.3 vs §6 目标 ≤980s | 维持待办 + F-6 复测；验收按有条件通过 | **采纳**：V-91 维持待办，§10.2 按有条件通过收口 |

### 9.3 Iron Law 检查

- [x] 断言恒真式扫描（红 14F 分属 5 类独立根因；T042b-3/4/8 变异推演必红；守护例已逐行核实断言对象存在）
- [x] 单文件检查盲区（A-3 六类扫描：adapters.py 残留 / 3.14.2 字面量 / 白名单覆盖 / 私有符号消费点 / 命令一致性 / V-91 处置）
- [x] 设计文档独有约束无测试（13 名契约 → T042b-2/4；行数 → T042b-6；TD 注释数 → T042b-10；版本双 pin → T042b-16）
- [x] 修正阻断性项无测试（S9-5 路径语义由 test_p2_fixes test_39 assertIsNotNone 承载；L183 → T042b-13 + mypy）

## 10. 验收结论

### 10.1 验收统计

| 类别 | 总数 | 通过 | 失败 | 待办 |
|------|------|------|------|------|
| 文档一致性 | 12 | 12 | 0 | 0 |
| 功能 | 51 | 51 | 0 | 0 |
| 接口 | 5 | 5 | 0 | 0 |
| 不变式 | 14 | 14 | 0 | 0 |
| 错误处理 | 6 | 6 | 0 | 0 |
| 性能 | 3 | 2 | 0 | 1 |
| 兼容性 | 5 | 5 | 0 | 0 |
| 文档完整性 | 5 | 5 | 0 | 0 |
| **总计** | 101 | 100 | 0 | 1 |

> **统计口径（RULE-2）**：上表来自逐项核对，非事后推算；`总数 = 通过 + 失败 + 待办` 逐行成立，总计按列求和。A-1~A-4 为 Step 10 审计项，另行统计。

### 10.2 验收决定

- [ ] **验收通过**：所有 P1 项通过，无阻塞性问题
- [x] **有条件通过**：P-042b 范围 ①④ 全部达成（101 项中 100 通过 / 0 失败 / 1 待办）；唯一条件项 V-91（全量时长 1965 s vs 目标 ~980 s，本机负载归因）挂 F-6 环境空闲复测闭环——与 P-046「V-57 待数据环境」先例同口径。ADD 审计 A-1 5/5 档位 A，0×P1/0×P2/3×P3（2 项就地修复 + 1 项采纳披露）
- [ ] **验收失败**：<原因>

### 10.3 签字

| 角色 | 签字 | 日期 |
|------|------|------|
| 实施者 | | |
| 审查者 | | |

## 11. 后续行动

| # | 行动 | 触发条件 | 状态 |
|---|------|---------|------|
| F-1 | ruff 规则扩张（`F401`/`F541`/`E722` 等分批转绿） | 本批验收通过后立项 P-042c | 待办 |
| F-2 | mypy 白名单收敛（微件 338 条 → 0，按 TD-TYPE-01~06 逐条） | 独立批次 | 待办 |
| F-3 | 3.9 支持下限与 CI 矩阵一致性重审（mypy 2.4.1 已不支持 3.9 目标；见 MYPY_BASELINE §4） | 下次版本规划 | 待办 |
| F-4 | 更新 PROGRESS.md / 开发日志 | Step 9-10 | 已完成（2026-12-07：P-042 父行 / P-034 / P2·P3 视图收口） |
| F-5 | `CODE_WIKI.md` / `README` 旧引用清理（历史快照，不追改；新引用已改 `adapters/`） | 下次文档批 | 待办 |
| F-6 | 全量回归时长复测（V-91；本机负载致 1965 s vs ~980 s 目标） | 环境空闲时 | 待办 |

## 12. Step 7 自查记录

- **计数**：V-1~V-101 连续无缺号；八类 12/51/5/14/6/3/5/5 = **101**。
- **映射**：I-1~I-16 全覆盖（I-16 → V-101）；T042b-1~17 全覆盖（14 红 + 3 守护）；INV-1~14 → V-69~V-82 逐条。
- **可证伪性**：每项均有测试方法/通过条件；无「✅ 无证据」项。
- **派生需求**：D-1~D-3 已登记（§0.1）。
- **自查声明（RULE-4）**：本清单由实施者编写，属**自查（单视角）**；Step 8 需独立 pass 复核。
- **S7 自纠（1 项）**：V-3 原引「RESEARCH §2.4」错挂（RESEARCH 无该节），已改引 DESIGN §2.4 与 RESEARCH F-5/F-6 衔接。

## 13. Step 8 一致性复核记录（2026-12-07，独立 general-purpose 子代理）

- **方式**：子代理只读复核 CHECKLIST §1 V-1~V-12 + 18 项机械面（编号连续性、八类计数、红绿分类、版本链、双向引用、术语、树态抽查）；关键发现经主代理回源 grep 确认原文命中。
- **结论**：**PASS_WITH_FIXES**（0×P1 / 3×P2 / 2×P3，全部就地修复）→ 本清单 v1.1 verified，可进 Step 9。
- **P2**：
  - **S8-R1**：DESIGN §2.1 D2 残留「1.14.1/2.4.1 均崩溃」与 §2.4 矛盾、291 未标版本 → 已改双版本标注（DESIGN 升 v1.3）。
  - **S8-R2**：DESIGN §6.2 台账示例仍为 143（S6-3 只回填了 §4.3）→ 135。
  - **S8-R3**：RESEARCH F-5「15 条真实错误」与 DESIGN §2.4 勘误（14 条）矛盾 → RESEARCH 升 v1.2：14 条 + `[单源-待二核]` 闭环（2.4.1 补测不崩溃，崩溃为 1.14.1 特有）。
- **P3**：
  - **S8-R4**：DESIGN §3.2/§6.1/§7 三处旧口径「6+2(+3)」→ 统一「6 公共名 + 4 私有属性 + 3 私有常量（13 名）」（S5-0 回填遗留）。
  - **S8-R5**：未决项编号跨文档同号不同义（RESEARCH U-1 范围 ↔ DESIGN U-1 backtest 基线）→ DESIGN §11.1 补「承接 RESEARCH U-x」注。
- **通过要点**：V-1~V-12 全过；V-1~V-101 连续无缺号；八类 12/51/5/14/6/3/5/5=101 与逐节行数一致；0.17.6/2.4.1 四文档一致；树态抽查 T042b-2/14 红成立（adapters 无 `__all__`、error_handling 无 future annotations）、T042b-3/4/8 守护成立；ARCHITECTURE 恰 4 处；DECISIONS L63/L918 锚点正确。

## 14. Step 9 实施记录（2026-12-07）

### 14.1 红→绿

| 阶段 | 结果 | 日志 |
|---|---|---|
| 红（原样） | **13 failed / 4 passed** —— T042b-6 空跑（S9-1） | `out/p042b_step9_red.log` |
| 红（S9-1 修正） | **14 failed / 3 passed** | 同上（重跑） |
| 绿 | **17 passed** | — |

### 14.2 静态门禁

- ruff 0.17.6（隔离 venv，仓根）：`All checks passed`；F821 **10 → 0**。
- mypy 2.4.1（父目录 + 显式 `--config-file`）：`Success: no issues found in 167 source files`（exit 0）；白名单 6 条 / 338 条（`MYPY_BASELINE.md`）。

### 14.3 性能实测

| 项 | 实测 |
|---|---|
| V-89 | lint（本地） | ruff 全仓 **1.09 s** + mypy 167 文件 **2.45 s**（`out/p042b_perf.txt`；CI cold 首次会更高，仍远 < 2 min） |
| V-90 | `import factor_pipeline` | **3.30 s**（`out/p042b_import_cold.txt`，≤ 5 s） |
| V-91 | 全量 | 首跑 **2083.87 s**（`out/p042b_step9_full.log`，1F）；次跑 **1965.45 s**（`out/p042b_step9_full2.log`，**2500 passed / 36 skipped / 0 failed**）。两次均 ~2× 历史 894–1037 s，本机同期存在其他 Python 负载，时长不构成结论判据；已登记 F-6 待环境空闲复测 |

### 14.4 Step 9 发现

- **S9-1（P3）**：T042b-6 对不存在目录 `glob` 空集合 → 无断言通过。补 `is_dir` 前置断言。
- **S9-2（P2）**：版本锚点清单漏掉 P-042a 自带守卫测试（`test_11_version_3142_eight_anchors` pin 3.14.2）→ 首跑唯一失败。同步字面量至 3.15.0，并在 T042b-16 增加防复发断言。
- **S9-3（P2）**：mypy 实数 152 条（34 文件）→ 白名单按 §4.4 约束扩为 6 条 TD（338 条），见 IMPL §14.2。
- **S9-4（P3）**：mypy 2.4.1 不支持 `python_version=3.9` 目标（警告 + 按 3.10 语义检查），保留并披露，挂 F-3。
- **S9-5（P2）**：`_import_external_class` 基准目录必须上移一级（相对路径语义保持），否则 `'../Factor_DB'` 静默返回 None；实测返回有效类。

---

## 15. Step 10 ADD 审计记录（2026-12-07，独立 general-purpose 只读子代理）

- **方式**：子代理只读审计四件套 + git 工作区 + 测试 + 取证工件（A-1~A-4）；关键发现经主代理回源核验属实（红日志末行 `13 failed, 4 passed`、ablation_runner.py L1004 原文）。
- **结论**：**PASS_WITH_FIXES**（0×P1 / 0×P2 / 3×P3）；**A-1 质量门 5/5，档位 A**。
- **A-2 变异推演**：T042b-3（继承）/ T042b-4（7 私有名 hasattr，删任一再导出行必红）/ T042b-8（导入链 + demo py_compile）均必红；红 14F 分属 5 类独立根因，无同根因复制。
- **A-3 遗漏扫描 6 项**：① adapters.py 活代码残留仅 ablation_runner L1004 一处（已修，S10-2）；README/README.en 正文、tox.ini、DECISIONS ADR-060 已同步；② 3.14.2 活文件零残留，test_p042a 与 T042b-16 双 pin 一致；③ 白名单 6 overrides/9 模式覆盖首跑 152 条/34 文件，338 ≤ 400；④ 7 个私有符号消费点全部经包级解析（test_p2_fixes 5 处 / test_transform_rank 3 常量 / verify_p3_manual HAS_ARCH）；⑤ CI↔tox 命令逐词同构（ruff 形态差异 S6-2 已披露）；⑥ V-91 披露自洽，按 S10-3 采纳有条件收口。
- **A-4 Iron Law**：4 项读数复现吻合（ruff exit 0 / T042b 17 passed / adapters 8 文件行数 / mypy 167 文件 exit 0）；git diff 全部落在 DESIGN §10.3 + S9-2 追加项内，test job 与 requirements 不动；S9-1~S9-5 偏差全部披露。
- **三项 P3 处置**：S10-1 注记（IMPL §14.1）、S10-2 就地修复（ablation_runner 注释）、S10-3 采纳（V-91 待办 + 有条件通过 + F-6）。
- **验收决定**：**有条件通过**（条件：F-6 空闲复测 V-91）；本清单升 **v1.3 final**，十步闭环。

---

**Review 签字**: _________ 日期: _________
