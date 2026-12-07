# 调研文档：P-042b 工程基线收口（CI 静态检查 / adapters 拆分）

---

id: p042b-engineering-baseline-ci-adapters-RESEARCH
type: design
version: 1.2
status: verified
date: 2026-12-07
depends: []
upstream: null
---

> **Feature**: P-042 拆批后的工程端子批——① `ruff` + `mypy` 进 CI 且绿；④ `adapters.py` 按步骤类型拆分。P-042a 已完成 ② `types.py` 更名、③ 三死配置删除、⑤ 降级/过时 manual 清单。
> **创建日期**: 2026-12-07
> **状态**: verified（v1.2，2026-12-07：Step 1-2 完成（复核 §5.3）；Step 8 勘误 S8-R3——F-5 计数 15→14 并闭环 [单源-待二核]）
> **Spec 步骤**: Step 1-2
> **基线**: v3.14.2，全量 **2483 passed / 36 skipped / 0 failed**（P-042a 收口）
> **来源**: [PROGRESS.md](../../docs/PROGRESS.md) P-042 行 ①④｜[REVIEW_ARCH_2026-12-04.md](../../docs/private/REVIEW_ARCH_2026-12-04.md) §3.2 / §4.1｜[P-042a RESEARCH](../p042a-engineering-baseline-types-config/RESEARCH.md) §2.3（①④ 明确排除）

---

## 1. 调研目标

1. **① CI 静态检查如何落地**：在**零运行时行为变更**前提下，`ruff` 与 `mypy` 的版本、配置、检查范围、依赖落点（运行时 lock vs CI 独立安装）、门禁强度（阻塞/非阻塞）应如何选择？当前代码库的**真实基线**（可阻塞的语法级缺陷、mypy 报错规模、ruff 规则面）是什么？
2. **④ adapters 如何拆分**：`adapters.py`（1546 行）按步骤类型拆为包后，如何保持 `factor_pipeline.adapters` 的**导入契约**（含私有工具函数）、默认数值路径与测试收集不变？

## 2. 调研方法

### 2.1 使用的工具

| 工具 | 用途 | 证据出口 |
|---|---|---|
| `Read` / `Grep` / `Glob` | 回读 `ci.yml` / `tox.ini` / `pyproject.toml` / `requirements.in` / `adapters.py` / `__init__.py` / `pipelines_v2.py` / `pipeline.py` / 测试与文档引用面 | §3 行号引用 |
| `python -m mypy`（本机 1.14.1） | 尝试建立 `modules/` + `backtest/` 基线 | §3 F-5 / §7 |
| `python -m pip index versions` | PyPI 可用版本核对 | §3 F-5/F-6 |
| `WebFetch` | 官方文档原文 | §5.1 |
| `git ls-files` + `Get-Content` | `adapters.py` 行数与测试目录盘点 | §3 F-3 |

### 2.2 调研范围

| 文件/目录 | 角色 | 关注点 |
|---|---|---|
| [.github/workflows/ci.yml](../../.github/workflows/ci.yml) L42-L150 | CI 唯一工作流 | 仅 pytest；无 lint/类型检查；`lock-check` 依赖 `requirements.in` |
| [tox.ini](../../tox.ini) L69-L79 | 本地 lint env | 仅 `py_compile` 三个文件 + YAML 语法 |
| [pyproject.toml](../../pyproject.toml) L5-L58 / L74-L82 | 打包与 pytest 配置 | 无 `[tool.ruff]` / `[tool.mypy]`；`requires-python = ">=3.9"` |
| [requirements.in](../../requirements.in) | lock 输入 | 无 ruff/mypy；CI `lock-check` 会 `uv pip compile` 并 diff |
| [adapters.py](../../adapters.py) | 适配层单文件（1546 行） | 6 个类 + 2 个模块级工具函数；5 个 Adapter 被包级再导出 |
| [__init__.py](../../__init__.py) L35-L41 | 包导出 | `from .adapters import (PipelineStep, ...)` |
| [pipelines_v2.py](../../pipelines_v2.py) L29 / L1114 | 编排层 | 顶层导入 4 个 Adapter；正交化按需导入 |
| `tests/` 全仓 | 导入契约 | `factor_pipeline.adapters` 引用约 50 处 |
| [docs/ARCHITECTURE.md](../../docs/ARCHITECTURE.md) L50/L72/L258/L282 | 架构文档 | 需随拆分同步 |

### 2.3 降级链（F3）

| 目标通道 | 实际处置 | 读到的事实 / 未取证 |
|---|---|---|
| `ruff check` 基线 | **未安装 ruff，未执行** | 记录为「未取证」；版本存在性经 PyPI 确认（0.17.6） |
| `mypy` 完整基线 | 本机 1.14.1 执行，先被语法错误阻断、后内部崩溃 | 取得 2 条阻断性证据；**完整报错规模未取证**，留 Step 6 用 2.4.x 重测 |
| 官方文档检索 | `WebFetch` 直连成功 | 4 个页面均命中；无降级 |
| 生产代码修改 | 不修改 | 本阶段仅只读 + 类型检查探针 |

## 3. 调研发现

### F-1 CI 当前只有 pytest，没有任何静态检查

- `ci.yml` 的 `test` job 仅执行 `python -m pytest factor_pipeline/tests/ -v --tb=short --no-header`（L136-L140），前置步骤为依赖安装与 `pip list`（L116-L134）。
- 全文件 grep `ruff|mypy|black` = **0 命中**；无 `.pre-commit-config.yaml`（Glob 0 命中）。
- `tox.ini` 的 `lint` env（L69-L79）只做 `yaml.safe_load` + 3 个文件的 `py_compile`，不构成风格/类型门禁。
- `lock-check` job（L152-L170）用 `uv pip compile requirements.in --universal --python-version 3.10 --generate-hashes` 并 `diff`，**任何 `requirements.in` 变更都要求同步重编译 lock**。

### F-2 adapters.py 的规模与真实结构（2026-12-07 树）

`git ls-files adapters.py` + 行数实测 **1546 行**（评审快照为 1350 行，属后续批次增长）。顶层符号：

| 区间 | 符号 | 角色 |
|---|---|---|
| L37-L73 | 常量（缩尾/中性化/GARCH/离群/变换/滚动窗） | 共享默认值 |
| L80-L143 | `_temp_sys_path` / `_import_external_class` | 动态导入工具（私有但被测试直接引用） |
| L145-L180 | `PipelineStep(ABC)` | 统一抽象（fit/transform/fit_transform/get_stats） |
| L182-L327 | `ImputerAdapter` | 插补 |
| L329-L771 | `ProcessingAdapter` | 去极值 + 变换（含 5 个 `_transform_*` 分支） |
| L773-L1124 | `NeutralizerAdapter` | 中性化（含 AR R²、缓存、哑变量） |
| L1126-L1292 | `GarchWhiteningAdapter` | GARCH 白化（可选 `arch`） |
| L1294-L1546 | `OrthogonalizerAdapter` | 正交化（非 `PipelineStep` 子类） |

- 结论：按**步骤类型**拆分有清晰边界；`ProcessingAdapter` 单类 442 行是最大单元，是否二次拆分属设计决策（U-7）。

### F-3 导入契约面：约 50 处引用，必须保持 `factor_pipeline.adapters` 路径

| 引用形态 | 命中数（约） | 拆分风险 |
|---|---|---|
| `from factor_pipeline.adapters import <公共类>` | 40+ | 包 `__init__` 再导出即可保持 |
| `from factor_pipeline.adapters import _import_external_class` | 5（`tests/test_p2_fixes.py`） | 私有工具须在包级可见 |
| `from .adapters import ...`（包内） | 3（`__init__.py` / `pipelines_v2.py` / `pipeline.py`） | 同上 |
| `from adapters import ...`（裸导入） | 1（`demo.py` L16） | 拆分后包名不变即兼容 |
| 模块属性级 patch / `inspect.getsource(adapters)` | **0** | 无「按模块对象打补丁」的隐藏耦合 |

- 结论：最稳妥契约 = **`adapters.py` → `adapters/` 包，`adapters/__init__.py` 逐符号再导出**；外部无需改 import。`_import_external_class` 属于既有测试契约，需在 `__init__` 一并导出（或在测试中改到内部模块，二选一由设计裁决）。

### F-4 拆分后的行为中性可由现有测试覆盖

- `tests/test_adapters/` 仅 1 个测试文件（`test_module_enabled.py`），但 Adapter 行为测试分散在 `tests/unit/`、`tests/integration/`、`tests/test_p1_fixes.py`、`tests/test_pipelines_v2.py`、`tests/test_factor_orthogonalizer/` 等（F-3 导入面即覆盖范围）。
- 拆分是**纯移动 + 再导出**，不改任何方法体；默认数值路径应零变化，可由全量回归 2483/36/0 验证。

### F-5 mypy 在现有树上存在两个**阻断级**前置缺陷

1. **语法级类型注释错误（E1，直接阻断）**：[backtest/execution/shell/loaders.py](../../backtest/execution/shell/loaders.py#L183) L183
   `acc = {}  # type: Dict[int, list]  code -> [rsum, r2sum, n]` —— 注释尾部混入自然语言，mypy 报
   `Syntax error in type comment ... [syntax]` 并以退出码 **2** 中止，**全量基线无法建立**。
2. **mypy 1.14.1 内部崩溃（E1）**：`modules/` 在 `--follow-imports=skip` 下先报出 14 条真实错误（如 `factor_neutralizer/utils/error_handling.py` L297-L303 `Name "np" is not defined`、`config_manager.py` L58-L61 赋值类型不兼容；原稿误写 15，系 grep 误计 AssertionError 行，S8-R3 勘误），随后触发
   `AssertionError: Internal error: unresolved placeholder type None`（mypy `types.py` 序列化路径）。**[已二核（2026-12-07 Step 6 补测）]**：2.4.1 skip/silent 均 266 条、不崩溃（`out/p042b_mypy241_skip_tv.txt`）；崩溃为 1.14.1 特有，E1 工件可重放。
3. 版本面（T2，PyPI 查询）：ruff 最新 **0.17.6**（本机未安装）；mypy 最新 **2.4.1**，本机 **1.14.1**（落后一个大版本）。
- 结论：① 落地必须**先修 L183 语法错误**，并在 Step 6 用 **mypy 2.4.x** 重测基线；1.14.1 的读数不能作为 CI 判据。

### F-6 ruff 基线未取证，但可确定性风险已明确

- 本机无 ruff（`No module named ruff`），故**违规数未取证**（按 F3 记录，不猜测）。
- 官方 `Default Rules`（0.17.6 快照，T1）显示默认 `select` 已扩展为**大量规则集**（含 `YTT` / `ASYNC` / `S` / `B` / `DTZ` 等），**不再是旧版「E4/E7/E9/F」小集**；若直接采用默认配置，基线会随 ruff 版本漂移。
- 官方 `Configuring Ruff`（T1）支持 `pyproject.toml [tool.ruff]` 统一配置、`line-length`/`target-version`/`lint.select`/`per-file-ignores`。
- 结论：应**显式 `select` 一个窄基线**（如 `E4/E7/E9/F` 的语法与未定义名类）并固定 ruff 版本；是否扩大规则集属设计决策（U-3）。

### F-7 依赖落点有两个合法选项，代价不同

| 选项 | 做法 | 代价 / 风险 |
|---|---|---|
| A. 进 `requirements.in` + lock | ruff/mypy 固定版本写入 `requirements.in`，重编译 `requirements.lock` | `lock-check` 通过；所有 CI 安装变重；dev 工具进入「运行时锁定」语义 |
| B. CI 独立 pin 安装 | 在 lint job 内 `pip install ruff==X mypy==Y` | lock 不变、运行时不膨胀；但工具版本不在 lock 单点真值源内，需在 CI/文档双处固定 |

- 现状约束：`requirements.in` 注释明确「不含外部 editable；lock 为唯一解析来源」；`pytest` 已在 `dev` extra 与 `requirements.in` 中，存在「测试工具进 lock」的先例。

### F-8 版本与 ADR 编号

- 当前版本 **3.14.2**（八锚点，P-042a 收口）。
- ADR-060 起未占用（`DECISIONS.md` L63）→ 本批如需架构决策（拆分契约 / 类型检查范围）可用 ADR-060。

### F-9 Python 下限与 CI 矩阵不一致

- `pyproject.toml` `requires-python = ">=3.9"`，classifiers 含 3.9；CI 矩阵为 **3.10/3.11/3.12**（L49）；本地为 **3.13.5**。
- ruff `target-version` 与 mypy `python_version` 若取 `3.9`，会按最低语法检查；若取 `3.10`，则 3.9 声明失去静态保障。属设计决策（U-6）。

## 4. 综合分析

### 4.1 关键发现总结

1. ① 的真实起点不是「加两个命令」，而是「先修 1 个语法阻断 + 重新测基线」；mypy 1.14.1 不可作为 CI 版本。[置信度 ★★★★★，E1]
2. ④ 可通过「单文件 → 同路径包 + 再导出」实现**零外部 import 改动**；约 50 处引用与 5 处私有工具引用均被覆盖。[置信度 ★★★★★，E1]
3. ruff 采用默认配置会引入版本漂移；显式窄 `select` + 固定版本是可控起点。[置信度 ★★★★☆，T1]
4. mypy 官方明确建议「先小范围、统一配置、尽早进 CI、固定版本」，与本仓「先 `modules/` + `backtest/`」的评审建议一致。[置信度 ★★★★★，T1]
5. 依赖落点（lock vs CI 独立）与版本 bump 幅度仍开放，需设计阶段裁决。[置信度 ★★★☆☆，判断]

### 4.2 技术 landscape

- **渐进式类型检查**（mypy 官方 existing-code 指南）：先选 5k-50k 行子集跑通，用 `# type: ignore` 与 per-module overrides 控制，随后在 CI 固化；禁止「一次性全仓 strict」。
- **Lint 配置收敛**（ruff 官方）：`pyproject.toml` 单点配置、显式 `select`、`per-file-ignores` 处理历史兼容点；CI 只需一条 `ruff check`。
- **大模块拆分**（本仓实测）：以「导入路径不变 + 包再导出」替代「改所有调用点」，把变更面压到文件移动本身。

### 4.3 研究空白

- ruff 在本仓的真实违规数（未安装，未取证）。
- mypy 2.4.x 在本仓 `modules/` + `backtest/` 的真实报错数与分布（1.14.1 崩溃，未取证）。
- 拆分后 `adapters/` 内部模块的行数与依赖方向尚未定形（设计阶段产出）。

## 5. 幻觉抑制审查（Step 2）

> **状态：已完成（2026-12-07）**。复核方式与门禁四问结论见 §5.3；§5.2 前两项留待 Step 6（U-1/U-2 触发条件）。

### 5.1 引用验证表（F4）

| 引用 | ID / URL | 验证方式 | 状态 | 命中/差异 |
|---|---|---|---|---|
| Ruff — Configuring Ruff | https://docs.astral.sh/ruff/configuration/ | WebFetch（2026-12-07） | 已验证（抓取命中） | 配置键与默认值一致 |
| Ruff — Default Rules | https://docs.astral.sh/ruff/default-rules/ | WebFetch（2026-12-07） | 已验证（抓取命中） | 默认 `select` 为大集合（非旧版小集） |
| mypy — The mypy configuration file | https://mypy.readthedocs.io/en/stable/config_file.html | WebFetch（2026-12-07） | 已验证（抓取命中） | `[tool.mypy]` 与 per-module overrides 存在 |
| mypy — Using mypy with an existing codebase | https://mypy.readthedocs.io/en/stable/existing_code.html | WebFetch（2026-12-07） | 已验证（抓取命中） | 「start small / 统一配置 / 尽早进 CI / 固定版本」原文一致 |
| ruff 版本 | PyPI `pip index versions ruff` | 本机命令（2026-12-07） | 已验证 | 最新 0.17.6 |
| mypy 版本 | PyPI `pip index versions mypy` | 本机命令（2026-12-07） | 已验证 | 最新 2.4.1；本机 1.14.1 |

### 5.2 待修正/待核项

- [ ] ruff 违规基线（需安装后实测）
- [ ] mypy 2.4.x 基线（需 Step 6 安装后实测）
- [x] Step 2 独立复核（含断言分级与门禁四问）——完成于 2026-12-07，记录 §5.3

### 5.3 Step 2 复核记录（2026-12-07）

**方式**：Explore 子代理（只读）佐证 ci.yml L136-L140 / L152-L170 与 §5 状态声明两项；其余 18 项断言由主代理 Grep/Read 机械复核闭环（子代理未产出结构化判定，属既有失效模式）。按 RULE-4 标注**自查（单视角）**；关键断言均为 E1（可重放命令 / Grep 计数），工件见 §7.2。

**核验读数**（11 组，全部吻合）：

| 断言 | 读数 |
|---|---|
| ci.yml 仅 pytest / lock-check uv compile+diff | L136-L140 / L152-L170 ✓ |
| 全文件 0 处 ruff/mypy/black；无 .pre-commit-config.yaml | Grep 0 / Glob 0 ✓ |
| tox lint env 仅 yaml + 3×py_compile | L69-L79 ✓ |
| pyproject 无 [tool.ruff]/[tool.mypy]；requires-python ">=3.9" | L10 ✓ |
| adapters.py 1546 行；8 段区间 | class 行号 81/102/145/182/329/773/1126/1294 逐一吻合 ✓ |
| OrthogonalizerAdapter 非 PipelineStep 子类 | `class OrthogonalizerAdapter:` 无继承 ✓ |
| 导入契约 ~50 / 5 私有 / demo L16 / 0 patch | 54 行命中（含 ~5 文档行）；L310/351/394/432/468；Grep 0 ✓ |
| loaders.py L183 非法 type 注释 | 原文吻合 ✓ |
| DECISIONS L63 ADR-060 未占用；ARCHITECTURE 四处 | ✓ |
| U-1~U-7 四元齐全；§4.1 置信度；§5.1 引用表 6 条 | ✓ |
| 无未标注推测（ruff 违规数标「未取证」） | ✓ |

**发现与修复**：

| 编号 | 等级 | 内容 | 处置 |
|---|---|---|---|
| S2-1 | P3 | F-5 mypy 1.14.1 崩溃断言为单源（仅本机执行），按门禁 (c) 须标注 | 已加 `[单源-待二核]`（F-5 第 2 点） |
| S2-2 | P3 | F-3「约 50 处」的 Grep 计数含约 5 行文档（CODE_WIKI/EXECUTION 等）；代码引用实为 ~49 | 表格本身口径精确（40+/5/3/1），不改数；本条留痕澄清 |

**门禁四问**：(a) 无 FALSIFIED 断言；(b) 无 CONFLICT；(c) 唯一单源阻断断言（mypy 1.14.1 崩溃）已标注待二核；(d) 无假设区条目——U-1~U-7 均以四元块显式携带。**判定 PASS_WITH_FIXES（0×P1/0×P2/2×P3，就地修复）→ RESEARCH v1.1 verified，可进 Step 3。**

## 6. 对设计的输入

### 6.1 可用的技术方案

| 议题 | 候选 |
|---|---|
| ruff 规则集 | 窄基线 `E4/E7/E9/F`；或扩展 `I`（isort）/`UP`/`B`（需先测基线） |
| ruff 配置位置 | `pyproject.toml [tool.ruff]`（单点，官方推荐） |
| mypy 范围 | `modules/` + `backtest/`（评审建议，先小范围）；或先仅 `modules/` |
| mypy 严格度 | 默认（不强制注解）+ `ignore_missing_imports` + per-module overrides；不启用 `strict` |
| 依赖落点 | A：`requirements.in` + lock；B：CI 独立 pin |
| 拆分粒度 | 5 模块（imputer/processing/neutralizer/garch/orthogonalizer）+ `base` + `_imports`；或 3 模块（评审原建议） |
| 兼容策略 | 同路径包 + `__init__` 再导出（推荐）；或改所有调用点（不推荐） |

### 6.2 关键约束

1. **零运行时行为变更**：拆分只移动代码；`PipelineStep` 接口、方法体、默认参数不变。
2. **导入契约不变**：`factor_pipeline.adapters.X` 对全部现有符号可用（含 `_import_external_class`）。
3. **CI 不得依赖新运行时依赖**：ruff/mypy 只能影响 lint/类型检查 job，不得进入 `dependencies`。
4. **版本与文档同步**：版本 bump 需覆盖八锚点；`ARCHITECTURE.md` 的 `adapters.py` 描述需同步。
5. **Python 下限声明一致**：工具 `target-version` / `python_version` 必须与 `requires-python` 或 CI 矩阵的裁决一致（U-6）。

### 6.3 风险

| 风险 | 缓解 |
|---|---|
| mypy 基线一次暴露数百错误，无法「进 CI 且绿」 | 先小范围 + per-module `ignore_errors` 白名单；基线读数后再定范围 |
| ruff 默认规则导致大量无关告警 | 显式 `select` + 固定版本；`per-file-ignores` 仅对历史文件 |
| 拆分遗漏私有符号（`_import_external_class`） | `__init__` 全量再导出 + 新增导入契约测试 |
| 包与旧模块同名冲突（`adapters.py` 与 `adapters/`） | `git mv` 后立即建包，禁止两态共存 |
| 改动 `requirements.in` 触发 lock 重编译差异 | 设计阶段先二选一；若选 A，Step 9 同步重编译并验证 `lock-check` |

### 6.4 未决项登记（四元块）

- **U-1 mypy 检查范围与严格度**
  - **判据**：CI 中 `mypy <scope>` 退出 0 且配置写入 `pyproject.toml`
  - **触发条件**：Step 6 用 mypy 2.4.x 实测基线后
  - **当前倾向**：先 `modules/` + `backtest/`，默认严格度 + `ignore_missing_imports`，不启用 `strict`
  - **证据等级**：已核（DESIGN §2.4 补测：2.4.1 silent 266，分布见该表；backtest 待 L183 修复后冻结）

- **U-2 mypy / ruff 版本 pin**
  - **判据**：CI 与文档中的版本号唯一且 PyPI 可解析
  - **触发条件**：Step 6
  - **当前倾向**：mypy 2.4.x、ruff 0.17.x（具体 patch 以 Step 6 查询为准）
  - **证据等级**：E1（PyPI 版本已查）

- **U-3 ruff 规则集**
  - **判据**：`select` 写入配置后 `ruff check` 退出 0
  - **触发条件**：Step 3 设计裁决
  - **当前倾向**：窄基线 `E4/E7/E9/F`；不启用格式化（`ruff format` 不在本批）
  - **证据等级**：T1（官方文档）+ 待核（本仓违规数）

- **U-4 拆分粒度**
  - **判据**：`adapters/` 单模块 ≤ 500 行且依赖方向为 `base → 具体 Adapter`
  - **触发条件**：Step 3
  - **当前倾向**：`base.py` + `imputer.py` + `processing.py` + `neutralizer.py` + `garch.py` + `orthogonalizer.py` + `_imports.py`
  - **证据等级**：E1

- **U-5 依赖落点**
  - **判据**：CI lint job 可安装工具且 `lock-check` 通过（若选 A）
  - **触发条件**：Step 3 / Step 5
  - **当前倾向**：B（CI 独立 pin），避免 dev 工具进入运行时 lock
  - **证据等级**：E1（`requirements.in` 与 `lock-check` 现状）

- **U-6 Python 版本目标**
  - **判据**：`target-version` / `python_version` 与 `requires-python` 或 CI 矩阵一致且有裁决记录
  - **触发条件**：Step 3
  - **当前倾向**：按 `requires-python >=3.9` 取 `py39`（保守）；如设计选择对齐 CI 则同步改 `requires-python`
  - **证据等级**：E1

- **U-7 版本 bump 幅度**
  - **判据**：八锚点一致且 CHANGELOG 有对应条目
  - **触发条件**：Step 3
  - **当前倾向**：`3.14.2 → 3.15.0`（新增 CI 门禁 + 包结构拆分，非纯 patch）
  - **证据等级**：判断（E4）

## 7. 参考与取证附录

### 7.1 外部参考

- Ruff — Configuring Ruff：https://docs.astral.sh/ruff/configuration/（读取日 2026-12-07）
- Ruff — Default Rules：https://docs.astral.sh/ruff/default-rules/（读取日 2026-12-07）
- mypy — The mypy configuration file：https://mypy.readthedocs.io/en/stable/config_file.html（读取日 2026-12-07）
- mypy — Using mypy with an existing codebase：https://mypy.readthedocs.io/en/stable/existing_code.html（读取日 2026-12-07）

### 7.2 仓内取证工件（`out/`，不入库）

| 文件 | 内容 |
|---|---|
| `out/p042b_mypy_baseline.txt` | 全量 mypy 被 L183 语法错误阻断（1 条 error，退出码 2） |
| `out/p042b_mypy_modules3.txt` | modules 在 1.14.1 下 15 条 error 后内部崩溃 |
| `out/p042b_mypy_from_parent.txt` | 父目录 + `--explicit-package-bases` 同样被 L183 阻断 |

---

**Review 签字**: _________ 日期: _________
