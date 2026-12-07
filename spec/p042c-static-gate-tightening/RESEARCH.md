# 调研文档：P-042c 静态门禁收紧与类型债收敛

---

id: p042c-static-gate-tightening-RESEARCH
type: design
version: 1.2
status: verified
date: 2026-12-07
depends: []
upstream: null
---

> **Feature**: P-042 派生工程债——F-3 Python 下限与静态检查目标对齐（`requires-python` / classifiers / ruff / mypy）、F-1 ruff 规则扩张（`F541` + `E741`，全仓 315 条）、F-2 mypy 白名单 TD-TYPE-04/06 收敛（47 条）。
> **创建日期**: 2026-12-07
> **状态**: verified（v1.2，2026-12-07：Step 1 完成 + Step 2 独立复核 PASS_WITH_FIXES（0×P1/0×P2/1×P3 已修，见 §5.3）；v1.2 据 Step 8 订正 U-4 锚点口径 8→10 pin）
> **Spec 步骤**: Step 1-2
> **基线**: v3.15.0，全量 **2500 passed / 36 skipped / 0 failed**（P-042b 收口）；mypy 2.4.1 `Success: no issues found in 167 source files`；ruff 窄集 `All checks passed`
> **用户裁决（2026-12-07）**: F-3 = 提升到 `>=3.10`；F-1 = `F541 + E741`（全仓）
> **来源**: [p042b CHECKLIST §11](../../spec/p042b-engineering-baseline-ci-adapters/CHECKLIST.md#L291-L296)｜[MYPY_BASELINE.md](../p042b-engineering-baseline-ci-adapters/MYPY_BASELINE.md) §1/§4｜[ADR-017](../../DECISIONS.md#L992)｜[ADR-060 占用表](../../DECISIONS.md#L64)

---

## 1. 调研目标

1. **F-3 版本一致性**：当前 `requires-python = ">=3.9"`、classifiers 含 3.9、ruff `target-version = "py39"`、mypy `python_version = "3.9"`，而 CI 矩阵与 tox 均从 **3.10** 起。mypy 2.4.1 已不再支持目标 3.9。需给出可机械核验的对齐方案与影响面。
2. **F-1 ruff 扩张**：在**运行时行为零变化**前提下，把 `F541`（f-string 无占位符）与 `E741`（歧义变量名 `l/O/I`）纳入阻塞集；量化全仓违规、修复方式与残余风险。
3. **F-2 类型债收敛**：仅收敛 TD-TYPE-04（neutralizer + orthogonalizer）与 TD-TYPE-06（endogeneity_check + factor_health + statistical_classifier）共 **47 条**；证明可在默认数值路径零变更下清零并从白名单移除，其余 TD-TYPE-01/02/03/05（291 条）留待后续批次。

## 2. 调研方法

### 2.1 使用的工具

| 工具 | 用途 | 证据出口 |
|---|---|---|
| `Read` / `Grep` / `Glob` | 回读 `pyproject.toml` / `ci.yml` / `tox.ini` / `tests/test_p042b_ci_adapters.py` / `MYPY_BASELINE.md` / 目标 11 文件 | §3 行号引用 |
| `ruff 0.17.6`（`out/p042b_toolvenv`） | 全仓候选规则读数（`F401/F541/E722/F841/E741/E402`） | §3 F-1 / 工件 `out/p042c_ruff_full.txt` |
| `mypy 2.4.1`（同 venv） | 关闭 TD-TYPE-04/06 白名单后的 47 条逐条读取；3.9 / 3.10 目标对照 | §3 F-2 / 工件 `out/p042c_mypy_scope{39,310}.txt` |
| `WebFetch` | 官方文档原文（PEP 596 / Python devguide / mypy / ruff） | §5.1 引用验证表 |

### 2.2 调研范围

| 文件/目录 | 角色 | 关注点 |
|---|---|---|
| [pyproject.toml](../../pyproject.toml) L10 / L18 / L86 / L94 | 打包与静态门禁配置 | `requires-python`、classifier、ruff target、mypy target |
| [.github/workflows/ci.yml](../../.github/workflows/ci.yml) L52 | CI 矩阵 | 3.10 / 3.11 / 3.12；lint job 单 3.11 |
| [tox.ini](../../tox.ini) L30 | 本地跨版本 | `envlist = py310, py311, py312` |
| [tests/test_p042b_ci_adapters.py](../../tests/test_p042b_ci_adapters.py) L100 / L109 | 配置守卫测试 | 直接 pin `py39` / `3.9`，P-042c 必须同步 |
| [MYPY_BASELINE.md](../p042b-engineering-baseline-ci-adapters/MYPY_BASELINE.md) L29-L37 / L64-L67 | 白名单台账 | 6 条 TD / 338 条；本批收敛其中 47 条 |
| `modules/factor_neutralizer/`、`factor_orthogonalizer/`、`endogeneity_check/`、`factor_health/`、`statistical_classifier/` | TD-TYPE-04/06 目标 | 47 条错误逐条分类 |

### 2.3 降级链（F3）

| 目标通道 | 实际处置 | 读到的事实 / 未取证 |
|---|---|---|
| ruff / mypy | **无降级**：复用 P-042b 隔离 venv（ruff 0.17.6 / mypy 2.4.1） | 全部读数可重放 |
| 外部文档 | `WebFetch` 直连成功；mypy changelog 页面内容较长，目标段落在抓取截断区，改由 WebSearch 摘要命中同一页面 | §5.1 如实标注 |
| 生产代码 | 不修改 | 本阶段仅只读 + 静态检查探针 |

## 3. 调研发现

### F-1 当前门禁基线为绿，扩张读数已取证

- 窄集 `ruff check .`（`E9,F63,F7,F82`）当前 `All checks passed`；mypy 2.4.1 在当前配置下 `Success: no issues found in 167 source files`（E1，2026-12-07 复跑）。
- 全仓候选规则合计 **879** 条（`out/p042c_ruff_full.txt`：879 条 error 行 + 2 行汇总）：

| 规则 | 全仓 | ROOT | modules | backtest | adapters | tests | scripts | notebooks |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| F401 | 350 | 18 | 130 | 38 | 7 | 140 | 5 | 12 |
| F541 | 303 | 20 | 0 | 3 | 3 | 263 | 4 | 10 |
| E402 | 112 | 7 | 1 | 1 | 0 | 44 | 48 | 11 |
| F841 | 84 | 7 | 13 | 4 | 0 | 58 | 1 | 1 |
| E722 | 18 | 0 | 18 | 0 | 0 | 0 | 0 | 0 |
| E741 | 12 | 0 | 1 | 7 | 0 | 3 | 1 | 0 |
| **合计** | **879** | 52 | 163 | 53 | 10 | 508 | 59 | 34 |

- 核心四区（ROOT + modules + backtest + adapters）合计 **278**：F401 193 / F541 26 / E722 18 / F841 24 / E402 9 / E741 8。tests/scripts/notebooks 占 601 条，主要来自 F401/F541/E402。
- **本批采纳（用户裁决）**：`F541 + E741`，全仓 **315** 条（F541 303 + E741 12）。
  - F541 官方规则页（T1）：“Fix is always available”；但**当修复会把 f-string 变成 docstring 时标记为 unsafe**，因此不能无审查地 `--unsafe-fixes`，需对 `--fix` 后残余逐点人工处理。
  - E741 官方规则页（T1）：仅检查 `l` / `O` / `I` 作为变量名，无自动修复；核心 8 条、tests 3 条、scripts 1 条，全部为重命名。
- **不纳入本批**：`E722`（18 条 bare except，17 条在 `factor_adaptive_winsor`，改为 `except Exception` 会改变 `KeyboardInterrupt/SystemExit` 边界语义）、`F841`（84 条，删除赋值可能移除副作用）、`F401`（350 条，包 `__init__` 再导出与副作用导入需逐文件判定）、`E402`（112 条，scripts/notebooks 的延迟导入多为有意设计）。

### F-2 TD-TYPE-04/06 白名单关闭后恰为 47 条

关闭 6 条 override 后，对五个目标子树运行 mypy 2.4.1（父目录 + `explicit_package_bases` + `follow_imports=silent` + `ignore_missing_imports`），读数 **47 errors in 11 files**，与台账基线 **38 + 9** 精确一致（E1）；目标 3.9 与 3.10 的 47 条错误行**逐行一致**（`Compare-Object` diff = 0）：

| 包 | 条数 | 明细（台账 §3） |
|---|---:|---|
| `factor_neutralizer/` | 19 | FactorNeutralizer 9 / logger_config 5 / config_manager 5 |
| `factor_orthogonalizer/` | 19 | ridge 8 / symmetric 5 / pca 3 / rolling 2 / gram_schmidt 1 |
| `endogeneity_check/` | 5 | diagnostic_orchestrator 5 |
| `factor_health/` | 3 | `__init__` 3 |
| `statistical_classifier/` | 1 | `__init__` 1 |
| **合计** | **47** | — |

按错误码分类与修复性质：

| 错误码 | 条数 | 修复性质 | 典型位置 |
|---|---:|---|---|
| `assignment` | 29 | 15 条 implicit Optional 注解补齐；14 条变量/容器注解收宽 | symmetric `min_eigval=None` 等 5；ridge 4+4；pca 3；gram_schmidt 1；factor_health L422；diagnostic_orchestrator 5；config_manager 4；FactorNeutralizer set/list 2 |
| `attr-defined` | 9 | Optional 属性/句柄收窄（断言或守卫） | logger_config 5；FactorNeutralizer L1015/L1196/L1200；rolling L117 |
| `var-annotated` | 4 | 容器注解 | FactorNeutralizer 3；rolling `window_` 1 |
| `return-value` | 2 | Optional→非 Optional 收窄 | config_manager L233；statistical_classifier L70 |
| `call-overload` | 2 | `_detect_decay` 返回 dict 值类型收宽 | factor_health L1326/L1365 |
| `index` | 1 | Optional 属性收窄 | FactorNeutralizer L1020 |
| **合计** | **47** | — | — |

- **行为风险点**（设计阶段须逐项裁决）：
  1. `statistical_classifier.classify` 在 `eligible=True` 后返回 `ev.vote_label`；`_majority_vote` 三路必返回 `'static'/'dynamic'/'mixed'`，`None` 仅用于 ineligible。加断言可保持运行时行为不变。
  2. `logger_config` 的 `self.logger = None` 后由 `_setup_logger()` 赋值；5 处 `self.logger.info/...` 需要 `Optional` 注解 + 断言。
  3. `FactorNeutralizer._industry_rotation_analysis` / `_market_value_rotation_analysis` 由 `rotation_analysis()` 在 `is not None` 分支调用，跨方法无法窄化；加局部断言保持不变量。
  4. `rolling.py` 的 `self.G_` 仅在 `window_` 满 `min_obs` 后才使用；默认 `min_obs=60` 安全，`min_obs<=0` 时当前会 `AttributeError`——是否加护栏属设计裁决（可能改变错误路径）。
  5. `config_manager.get_config()` 的 `.config` 在 `__init__` 中必然经 `load_config()` 赋值；加断言可收窄。
- **其余白名单规模**：338 − 47 = **291** 条（TD-TYPE-01 135 / 02 51 / 03 77 / 05 28），本批不触碰。

### F-3 版本声明四处不一致，且 3.9 已 EOL

| 位置 | 当前值 | 证据 |
|---|---|---|
| `pyproject.toml` L10 | `requires-python = ">=3.9"` | [pyproject.toml](../../pyproject.toml#L10) |
| `pyproject.toml` L18 | classifier `Python :: 3.9` | [pyproject.toml](../../pyproject.toml#L18) |
| `pyproject.toml` L86 | ruff `target-version = "py39"` | [pyproject.toml](../../pyproject.toml#L86) |
| `pyproject.toml` L94 | mypy `python_version = "3.9"` | [pyproject.toml](../../pyproject.toml#L94) |
| `ci.yml` L52 | 矩阵 `3.10 / 3.11 / 3.12` | [ci.yml](../../.github/workflows/ci.yml#L52) |
| `tox.ini` L30 | `envlist = py310, py311, py312` | [tox.ini](../../tox.ini#L30) |

- mypy 2.4.1 运行即输出 `python_version: Python 3.9 is not supported (must be 3.10 or higher)`，实际按 3.10 语义检查（E1，P-042b 已披露于 [MYPY_BASELINE §4](../p042b-engineering-baseline-ci-adapters/MYPY_BASELINE.md#L66)）。
- 官方事实（T1）：
  - PEP 596：**3.9 于 2025-10-31 达到 EOL**，3.9.25 为最后安全版本。
  - Python devguide：3.9 EOL 2025-10-31；**3.10 EOL 2026-10-01**；3.11 处于 security 阶段至 2027-10。
  - mypy changelog（2.4）：**Drop Support for Targeting Python 3.9**，要求 `--python-version 3.10` 或更高。
- 用户裁决（2026-12-07）：**提升到 `>=3.10`**——`requires-python`、classifier、ruff target、mypy target 统一为 3.10；CI 矩阵保持 3.10-3.12 不变。
- 备注：3.10 已在本日期前 EOL；本批不继续提升到 3.11，登记为后续触发项（U-5）。

### F-4 配置守卫测试与台账需同步

- [tests/test_p042b_ci_adapters.py](../../tests/test_p042b_ci_adapters.py#L98-L109) 的 `test_09_ruff_config` / `test_10_mypy_config` 直接断言 `"py39"` 与 `"3.9"`，F-3 落地必须同步修改；`test_10` 还断言 override ≤6 与 `# TD-TYPE-` 计数相等，F-2 删除 2 条 override 后仍成立（6→4）。
- [MYPY_BASELINE.md](../p042b-engineering-baseline-ci-adapters/MYPY_BASELINE.md) §4 对 3.9 的「已知限制」在 F-3 完成后应回填为已解决（台账保留历史冻结值）。
- 现有版本锚点中未发现 README 对 `>=3.9` 的声明；README 的 CI 矩阵表述已是 3.10/3.11/3.12（[README.md](../../README.md#L538)），与 F-3 裁决一致。

### F-5 影响面与零变更边界

- **运行时依赖**：零新增；`requirements.in` / `requirements.lock` 不改；CI `lint` job 安装链不变。
- **CI 矩阵**：不变（3.10-3.12）；lint job 仍单 3.11。
- **默认数值路径**：F-1 仅去 f 前缀与重命名；F-2 为注解/断言收窄。预期默认工件 SHA 逐位不变，需以定向 + 全量回归证明。
- **改动面**：`pyproject.toml`（4 处）、`tests/test_p042b_ci_adapters.py`（2 处）、F-2 的 11 个源文件、F-1 的 315 处（F541 自动修复跨 tests/notebooks/ROOT 等；E741 手工 12 处）。

### F-6 版本与 ADR

- 当前包版本 **3.15.0**；`requires-python` 下限提升属兼容性边界变更（安装器会拒绝 3.9），且新增门禁规则，建议 **3.16.0**（minor）。
- ADR-061 起未占用（[DECISIONS.md L64](../../DECISIONS.md#L64)）；建议新增 **ADR-061：Python 最低版本 3.10 与 ruff 规则扩张**，记录用户裁决与回滚方式。最终由 DESIGN 裁决。

## 4. 综合分析

### 4.1 关键发现总结

1. F-3 不是「改一个字段」：`requires-python`、classifier、ruff target、mypy target 四处需一起改，且配置守卫测试同步；3.9 已 EOL、mypy 已放弃目标 3.9，提升到 3.10 与 CI/tox 完全对齐。[置信度 ★★★★★，T1 + E1]
2. F-1 的 `F541 + E741` 共 315 条，其中 F541 占 303 条且可自动修复（docstring 场景除外），E741 12 条为纯重命名；运行时行为零变化。[置信度 ★★★★★，E1 + T1]
3. F-2 的 47 条与台账 38+9 精确一致，错误集中在注解收窄（35 条）与 Optional 收窄（12 条），无默认数值路径改动。[置信度 ★★★★★，E1]
4. 主要风险不是数值，而是**大 diff 的可审查性**（303 条 F541 跨测试文件）与**断言对错误路径的改变**（logger / rolling / statistical_classifier）。[置信度 ★★★★☆，判断]

### 4.2 修复策略（供 DESIGN）

| 类别 | 策略 | 约束 |
|---|---|---|
| F541 | `ruff check --fix --select F541`（安全修复）→ 人工处理 docstring 类残余 | 禁止 `--unsafe-fixes` 全量；逐处确认后手工改 |
| E741 | 手工重命名 `l`→`line/values`、`I`→`identity`；同步测试变量 | 不改公开 API 参数名（若参数名恰为 `l`/`I`，需单独裁决） |
| F-2 注解类（35） | 补 `Optional[...]`、`Dict[str, Any]`、`Deque[np.ndarray]` 等 | 不改默认值、不改签名参数顺序 |
| F-2 收窄类（12） | 局部 `assert ... is not None` 或守卫 | 断言仅加在既有不变量之后；不改变默认路径返回值 |
| F-3 | 4 处配置 + 2 处测试 + 台账回填 | CI 矩阵、lock、运行时依赖零变更 |

### 4.3 研究空白

- F541 中「修复会变成 docstring」的条数未逐点统计（需 `--fix` 后看残余；官方规则仅说明会标记 unsafe）。
- E741 是否命中公开 API 关键字参数名尚未逐点核对（12 处已列文件/行号，设计阶段确认）。
- mypy 3.10 与 3.9 目标下的 47 条错误行逐行一致（E1：`scope39` / `scope310` 各 47 条，`Compare-Object` diff = 0），但 F-3 后需在 CI 3.11 运行时复跑确认。

## 5. 幻觉抑制审查（Step 2）

> **状态：已完成（2026-12-07）**。独立复核记录见 §5.3；外部引用由主代理逐条 WebFetch 核验。

### 5.1 引用验证表（F4）

| 引用 | ID / URL | 验证方式 | 状态 | 命中/差异 |
|---|---|---|---|---|
| PEP 596 — Python 3.9 Release Schedule | https://peps.python.org/pep-0596/ | WebFetch（2026-12-07） | 已验证（T1 原文命中） | “As of 2025-10-31, 3.9 has reached the end-of-life phase”；3.9.25 为最后安全版本 |
| Python devguide — Status of Python versions | https://devguide.python.org/versions/ | WebFetch（2026-12-07） | 已验证（T1 原文命中） | 3.9 EOL 2025-10-31；3.10 EOL 2026-10-01；3.11 security 至 2027-10 |
| mypy changelog — Drop Support for Targeting Python 3.9 | https://mypy.readthedocs.io/en/stable/changelog.html | WebFetch 页面可达（2026-12-07；目标段落在抓取截断区）+ WebSearch 摘要命中 | 已验证（页面可达；段落经搜索摘要核对） | “Mypy no longer supports type checking code with `--python-version 3.9`” |
| mypy — Getting started | https://mypy.readthedocs.io/en/stable/getting_started.html | WebFetch（2026-12-07） | 已验证（T1 原文命中） | “Mypy requires Python 3.10 or later to run.” |
| Ruff — F541 | https://docs.astral.sh/ruff/rules/f-string-missing-placeholders/ | WebFetch（2026-12-07） | 已验证（T1 原文命中） | “Fix is always available”；创建 docstring 时标记 unsafe |
| Ruff — E741 | https://docs.astral.sh/ruff/rules/ambiguous-variable-name/ | WebFetch（2026-12-07） | 已验证（T1 原文命中） | 检查 `l` / `O` / `I`；无自动修复 |

### 5.2 待核项

- [x] Step 2 独立复核（内部计数、行号锚点、U 四元、用户裁决记录）
- [x] 外部引用表逐条状态复核（主代理负责；复核者不得自任外部验证器）

### 5.3 Step 2 复核记录（2026-12-07）

**方式**：独立只读子代理（general-purpose，未参与撰写）执行机械复核 A-D：数字重算、行号锚点、代码语义抽查、U 四元完整性；外部引用由主代理 WebFetch 逐条核验（§5.1）。复核者未改写任何文件（单向权限）。

**核验读数**（全部吻合）：

| 项 | 读数 |
|---|---|
| ruff 统计 | F401 350 / F541 303 / E402 112 / F841 84 / E722 18 / E741 12，`Found 879 errors` ✓ |
| 核心四区 | 278（ROOT 52 / modules 163 / backtest 53 / adapters 10）✓ |
| mypy 目标 | 47 errors / 11 files；包 19/19/5/3/1；码 29/9/4/2/2/1 ✓ |
| 3.9 vs 3.10 | 各 47 条，`Compare-Object` diff = 0 ✓ |
| 行号锚点 | pyproject L10/L18/L86/L94、ci.yml L52、tox.ini L30、tests L100/L109、MYPY_BASELINE L29-L37/L66、DECISIONS L64/L992 全部命中 ✓ |
| 代码语义 | `_majority_vote` 必返回 str；两个 rotation 方法仅在 `is not None` 分支调用；rolling `min_obs=60`；implicit Optional 15 条 ✓ |
| U 四元 | U-1~U-5 齐全；用户裁决 `>=3.10` / `F541+E741` 记录准确 ✓ |

**发现与修复**：

| 编号 | 等级 | 内容 | 处置 |
|---|---|---|---|
| S2-1 | P3 | `out/p042c_ruff_full.txt` 实为 881 行（879 error + 2 汇总），文中写「879 行」 | 已改为「879 条 error 行 + 2 行汇总」 |

**门禁四问**：(a) 无 FALSIFIED 断言；(b) 无 CONFLICT；(c) 阻断性断言均有 T1 外部来源（PEP 596 + devguide；mypy changelog + getting started；ruff 规则页），无单源阻断；(d) U-1~U-5 以四元块显式携带。**判定 PASS_WITH_FIXES（0×P1/0×P2/1×P3，就地修复）→ RESEARCH v1.1 verified，可进 Step 3。**

## 6. 对设计的输入

### 6.1 可用的技术方案

| 议题 | 候选 | 当前倾向 |
|---|---|---|
| Python 下限 | 3.9 / **3.10** / 3.11 | **3.10（用户已裁决）** |
| ruff 规则 | **F541+E741** / 仅 F541 / 加 E722 / 核心包 per-file-ignores | **F541+E741（用户已裁决）** |
| F-2 收窄方式 | 断言 / 局部守卫 / `cast` / per-file `# type: ignore` | 断言优先；守卫仅在断言不成立时 |
| 版本幅度 | 3.15.1 patch / **3.16.0 minor** / 3.16.0 + ADR-061 | **3.16.0 + ADR-061** |
| 白名单管理 | 本批删除 2 条 override（04/06） | 删除并在台账登记移除记录 |

### 6.2 关键约束

1. 默认数值路径零变更；默认工件 SHA 逐位不变。
2. 零新增运行时依赖；`requirements.in`/`lock` 不改；CI test job 安装链不改。
3. CI 矩阵保持 3.10-3.12；lint job 保持单 3.11。
4. 公开接口签名（参数名、默认值、顺序）不变；F-2 只改注解与不变量断言。
5. 测试入口统一 `python -m pytest`（P-042b U-9 方案 A）。

### 6.3 风险

| 风险 | 缓解 |
|---|---|
| F541 303 条大 diff 冲淡审查 | 按目录拆分提交/检查；先 `--fix` 再看残余；F541 与 E741 分开核验 |
| docstring 类 F541 不可自动修复 | 统计残余并人工改；不对全仓使用 `--unsafe-fixes` |
| E741 重命名触及测试局部变量 | 逐文件跑定向测试；不改公开参数名 |
| 断言改变错误路径异常类型 | 只在既有不变量处加断言；rolling `min_obs<=0` 单独裁决 |
| `requires-python` 提升影响 3.9 用户 | CHANGELOG/README 明示 breaking；版本 minor；ADR 记录回滚方式 |

### 6.4 未决项登记（四元块）

- **U-1 F-3 Python 下限**
  - **判据**：`requires-python`、classifier、ruff target、mypy target 四处一致为 3.10，配置守卫测试同步
  - **触发条件**：Step 3 设计落地
  - **当前倾向**：`>=3.10`（用户 2026-12-07 已裁决）
  - **证据等级**：T1（PEP 596 / devguide / mypy changelog）+ E1（本仓四处读数）

- **U-2 F-1 ruff 规则集**
  - **判据**：`ruff check .` 新 select 下 exit 0，F541/E741 全仓清零
  - **触发条件**：Step 3 设计 / Step 9 实施
  - **当前倾向**：`F541 + E741`（用户 2026-12-07 已裁决）；E722/F841/F401/E402 留后续
  - **证据等级**：E1（879 条分布）+ T1（ruff 规则页）

- **U-3 F-2 收窄方式与行为边界**
  - **判据**：47 条清零、2 条 override 删除、默认路径回归通过；每条修复有「注解 / 断言 / 守卫」归类
  - **触发条件**：Step 3
  - **当前倾向**：35 条注解类 + 12 条断言类；`rolling.min_obs<=0` 单列裁决
  - **证据等级**：E1（`out/p042c_mypy_scope39.txt`）

- **U-4 版本与 ADR**
  - **判据**：10 pin 一致（8 锚点 + 2 测试 pin）+ CHANGELOG 条目 + ADR-061 登记
  - **触发条件**：Step 3
  - **当前倾向**：**3.16.0** + ADR-061（Python 最低版本 3.10 + ruff 扩张）
  - **证据等级**：判断（E4）+ 仓内占位表 E1

- **U-5 3.10 EOL 后的后续触发**
  - **判据**：`requires-python` 再次调整或 CI 矩阵变更
  - **触发条件**：用户要求，或 3.10 在 CI 中无法安装/维护
  - **当前倾向**：本批不升 3.11；登记待触发
  - **证据等级**：T1（devguide：3.10 EOL 2026-10-01）

## 7. 参考与取证附录

### 7.1 外部参考（读取日 2026-12-07）

- PEP 596 — Python 3.9 Release Schedule：https://peps.python.org/pep-0596/
- Python devguide — Status of Python versions：https://devguide.python.org/versions/
- mypy — Release Notes：https://mypy.readthedocs.io/en/stable/changelog.html
- mypy — Getting started：https://mypy.readthedocs.io/en/stable/getting_started.html
- Ruff — F541：https://docs.astral.sh/ruff/rules/f-string-missing-placeholders/
- Ruff — E741：https://docs.astral.sh/ruff/rules/ambiguous-variable-name/

### 7.2 仓内取证工件（`out/`，不入库）

| 文件 | 内容 |
|---|---|
| `out/p042c_ruff_full.txt` | 全仓候选规则 879 条逐行清单（文件 881 行，含 2 行汇总） |
| `out/p042c_ruff_stats.txt` | `--statistics` 读数：F401 350 / F541 303 / E402 112 / F841 84 / E722 18 / E741 12 |
| `out/p042c_mypy_scope.toml` | 关闭 TD 白名单的临时 mypy 配置（`[tool.mypy]`，silent） |
| `out/p042c_mypy_scope39.txt` | 目标五子树 47 errors / 11 files（目标 3.9） |
| `out/p042c_mypy_scope310.txt` | 同上（`--python-version 3.10`），47 errors |
| `out/p042c_mypy_baseline_confirm.txt` | `pyproject.toml` 全量配置复跑 `Success: no issues found in 167 source files`（基线确认） |

### 7.3 重放命令

```powershell
# ruff（仓根）
& 'F:\Coding\factor_pipeline\out\p042b_toolvenv\Scripts\python.exe' -m ruff check `
  --config pyproject.toml . --select F401,F541,E722,F841,E741,E402 --statistics

# mypy（父目录 F:\Coding）
& 'F:\Coding\factor_pipeline\out\p042b_toolvenv\Scripts\python.exe' -m mypy `
  --config-file factor_pipeline/out/p042c_mypy_scope.toml `
  factor_pipeline/modules/factor_neutralizer factor_pipeline/modules/factor_orthogonalizer `
  factor_pipeline/modules/endogeneity_check factor_pipeline/modules/factor_health `
  factor_pipeline/modules/statistical_classifier
```

---

**Review 签字**: _________ 日期: _________
