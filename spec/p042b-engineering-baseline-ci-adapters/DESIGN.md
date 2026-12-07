# 设计文档：P-042b 工程基线收口（CI 静态检查 / adapters 拆分）

---

id: p042b-engineering-baseline-ci-adapters-DESIGN
type: design
version: 1.4
status: verified
date: 2026-12-07
depends: [p042b-engineering-baseline-ci-adapters-RESEARCH]
upstream: null
---

> **Feature**: P-042 ① `ruff` + `mypy` 进 CI 且绿；④ `adapters.py`（1546 行）按步骤类型拆分为 `adapters/` 包。P-042a 已完成 ②③⑤。
> **创建日期**: 2026-12-07
> **状态**: verified（v1.4，2026-12-07：Step 3-4 完成（§9.5）+ S5-0 回填（§9.6）；Step 8 勘误 S8-R1/R2/R4/R5 就地修复（§9.7）；Step 9 回填 §11.1 U-1/U-2 证据等级）
> **Spec 步骤**: Step 3-4
> **基于调研**: [RESEARCH.md](./RESEARCH.md)（v1.1 verified）
> **基线**: v3.14.2，全量 **2483 passed / 36 skipped / 0 failed**

---

## 1. 设计目标

在**默认数值路径零变更**前提下关闭两条工程债：① 为 CI 增加低噪声、可确定复现的 `ruff` 与 `mypy` 门禁，并修复其暴露的 10 个未定义名缺陷与 1 个非法类型注释（修复仅涉错误路径/注解/可导入性，含 1 处真实 `NameError` 修复，见 §2.4）；④ 把 `adapters.py` 拆为同路径包 `adapters/`，保持 `factor_pipeline.adapters` 全部导入契约与默认数值路径不变。

## 2. 设计依据

### 2.1 调研结论 → 设计决策

| 调研发现 | 设计决策 | 引用 |
|---|---|---|
| F-1：CI 仅 pytest，无 lint/类型检查；`lock-check` 对 `requirements.in` 变更敏感 | **D1** 新增独立 `lint` job；工具**不进** `requirements.in`/lock（CI 独立 pin） | RESEARCH F-1/F-7 |
| F-5：`loaders.py` L183 非法类型注释阻断 mypy；mypy 1.14.1 在 `follow-imports=skip` 下内部崩溃（2.4.1 不崩溃，见 §2.4） | **D2** 先修 L183；mypy 统一 `follow_imports=silent`（1.14.1 实测 291 条 / 2.4.1 实测 266 条，均不崩溃） | RESEARCH F-5 + §2.4 |
| F-6：ruff 默认规则集已扩大；窄 `E4/E7/E9/F` 全仓 926 条、核心 262 条 | **D3** 阻塞集收窄为 `E9,F63,F7,F82`（全仓仅 10 条 F821），固定 ruff 版本 | RESEARCH F-6 + 本文件 §2.4 |
| F-3/F-4：`adapters.py` 1546 行，6 类边界清晰；约 50 处导入、含私有工具与裸导入 | **D4** 单文件 → 同路径 `adapters/` 包 + `__init__` 全量再导出；不改调用点 | RESEARCH F-2/F-3 |
| F-5/U-1：mypy 基线未取证（RESEARCH，1.14.1 崩溃）；§2.4 补测 modules 266 条（2.4.1，imputer 135 / winsor 51） | **D5** `mypy` 范围 `modules/` + `backtest/`；仅允许 ≤6 条 per-module 白名单（带 TD 编号），其余清零 | RESEARCH F-5 + §2.4 |
| F-9：`requires-python >=3.9`，CI 矩阵 3.10-3.12 | **D6** 工具 `target-version` / `python_version` 取 `py39`；不改支持下限 | RESEARCH F-9 |
| U-7：当前 3.14.2，ADR-060 未占用 | **D7** 版本 **3.15.0**；新增 **ADR-060** 记录包化契约与静态门禁 | RESEARCH F-8/U-7 |
| P-042a 边界：①④ 明确排除 | **D8** 本批只做 ①④；不改 ②③⑤ 产物与 U-9 结论 | P-042a DESIGN §2.3 |

### 2.2 相关 ADR

| ADR | 决策 | 对本设计的影响 |
|---|---|---|
| [ADR-016](../../DECISIONS.md#L918) | `types.py` 遮蔽作为接受债、CI 从父目录运行 | P-042a 已反转遮蔽债；本批继承「父目录运行」CI 形态 |
| [ADR-017](../../DECISIONS.md) | CI 跨版本矩阵 3.10/3.11/3.12 | `lint` job 单版本 3.11，不进矩阵 |
| [ADR-019](../../DECISIONS.md) | 5 个处理模块内化到 `modules/` | 本批 `mypy` 范围覆盖内化模块 |
| **ADR-060（新增）** | `adapters` 包化契约 + CI 静态门禁（ruff 窄集 / mypy 渐进范围与白名单） | 记录 D1-D6 与回滚方式 |

### 2.3 职责边界

**职责内**：`adapters.py` 物理拆分与再导出、10 处 F821 修复、L183 类型注释修复、ruff/mypy 配置、CI `lint` job、tox lint 同步、版本 3.15.0 八锚点、ADR-060、文档同步。

**职责外**（明确不做）：
- 不启用 `ruff format`/black，不扩展到 `E4/E7/E9/F` 全量规则（926 条，另批）；
- 不启用 mypy `strict`，不修 `backtest` 数值逻辑，不做类型注解全面补全；
- 不改 `requirements.in`/`requirements.lock`，不把工具加入运行时依赖；
- 不改现有 `test` job 的安装链与矩阵，不改 `tests/` 既有断言语义；
- 不重构 Adapter 方法体（除 F821 所涉 3 个文件的最小修复）；
- 不改 `requires-python`/classifiers（3.9 下限保持）。

### 2.4 Step 3 前置补测（补 RESEARCH 未取证项）

使用 `out/p042b_toolvenv`（隔离 venv，未改主环境）安装 `ruff==0.17.6`、`mypy==2.4.1`。**ruff 全部读数来自 0.17.6；mypy 读数分别标注 1.14.1（本机主环境）与 2.4.1（toolvenv）**（S4-2 修正：原稿曾把 1.14.1 读数误标为 2.4.1）：

| 命令 | 读数 | 结论 |
|---|---|---|
| `ruff check . --select E4,E7,E9,F` | **926** | 过宽，不作阻塞集 |
| 同上，核心包（根 py + `modules` + `backtest`） | **262**（F401 180 / F541 23 / E722 18 / F841 18 / F821 9 / E741 8 / E402 6） | 仍偏宽 |
| `ruff check . --select E9,F63,F7,F82` | **10**（全部 F821） | **采纳为阻塞集**；修复后可立即全绿 |
| `mypy modules --follow-imports=skip` | **1.14.1**：14 条 error 后**内部崩溃**（工件含 AssertionError；「15」为 grep 误计 AssertionError 行）；**2.4.1：266 条，不崩溃**（与 silent 输出逐字节一致） | 禁用 skip（1.14.1 教训）；2.4.1 两种模式皆可 |
| `mypy modules --follow-imports=normal`（1.14.1） | **414**（own 291 + 外部/根包 123） | 会分析外部 `Factor_DB`，不用 |
| `mypy modules --follow-imports=silent`（1.14.1 / **2.4.1**） | 1.14.1：**291**（imputer 143 / winsor 57 / neutralizer 25 / fingerprint 21 / orthogonalizer 20 / endogeneity_check 11 / decoupler 10 / health 3 / classifier 1）；**2.4.1：266**（135 / 51 / 24 / 19 / 18 / 10 / 5 / 3 / 1），均不崩溃 | **采纳 silent + 白名单；CI pin 2.4.1，基线以 2.4.1 冻结** |
| `mypy backtest` | 被 L183 语法错误阻断（退出码 2） | Step 9 首步修复后再冻结基线 |

**10 处 F821（全部需修）**：

| # | 位置 | 根因 | 修复 |
|---|---|---|---|
| 1 | `backtest/data_bridge.py` L117 | 字符串前向引用无 `TYPE_CHECKING` 导入 | 增 `if TYPE_CHECKING: from Factor_Trading_v3_0.core.data_v3 import DataLoaderV3` |
| 2-3 | `backtest/multiple_testing.py` L649/L650 | 字符串注解用 `pd` 但未导入 | `if TYPE_CHECKING: import pandas as pd` |
| 4 | `modules/factor_neutralizer/core/FactorNeutralizer.py` L773 | `del y_clean` 后立即 `len(y_clean)`（NUMBA 分支潜在 `NameError`） | 将 `del` 移到 `if` 之后 |
| 5-9 | `modules/factor_neutralizer/utils/error_handling.py` L282/L297-L303 | `pd`/`np` 未导入（`pd` 在 L370 才导入，模块级注解先求值；`np` 运行时缺失） | 顶部补 `import numpy as np` / `import pandas as pd`，删除 L370 重复导入 |
| 10 | `notebooks/demo_v3_1_0.py` L410 | `_plot_W_heatmap` 内用 `plt` 但未局部导入 | 函数内补 `import matplotlib.pyplot as plt` |

## 3. 架构设计

### 3.1 落点总览

| 债项 | 落点 | 改动类型 |
|---|---|---|
| ① ruff 配置 | `pyproject.toml [tool.ruff]` | 新增配置 |
| ① mypy 配置 | `pyproject.toml [tool.mypy]` + `[[tool.mypy.overrides]]` | 新增配置 |
| ① CI 门禁 | `.github/workflows/ci.yml` 新增 `lint` job | 新增 job |
| ① 本地 lint | `tox.ini [testenv:lint]` | 增命令与 pin |
| ① 阻断缺陷 | `loaders.py` L183 + 10 处 F821 | 最小代码修复 |
| ① 基线台账 | 新建 `MYPY_BASELINE.md` | 文档 |
| ④ 包化 | `adapters.py` → `adapters/{__init__,base,_imports,imputer,processing,neutralizer,garch,orthogonalizer}.py` | 文件移动 + 再导出 |
| 发布 | 版本 3.15.0 八锚点 + CHANGELOG + ADR-060 | 文档 |

### 3.2 模块划分

| 模块 | 职责 | 输入 | 输出 | 依赖 |
|---|---|---|---|---|
| `adapters/base.py` | `PipelineStep` 抽象 | — | 抽象类 | stdlib/pandas |
| `adapters/_imports.py` | `_temp_sys_path` / `_import_external_class` | 路径/类名 | 类或 `None` | stdlib/logging |
| `adapters/imputer.py` | `ImputerAdapter` | 因子面板 | 插补后面板 | `base` |
| `adapters/processing.py` | `ProcessingAdapter` + 离群/变换常量 | 因子面板 | 处理后面板 | `base` |
| `adapters/neutralizer.py` | `NeutralizerAdapter` + 中性化常量 | 因子/收益/行业/市值 | 中性化面板 | `base` |
| `adapters/garch.py` | `GarchWhiteningAdapter` + GARCH/滚动常量 | 因子面板 | 白化面板 | `base` |
| `adapters/orthogonalizer.py` | `OrthogonalizerAdapter` | 因子字典/配置 | 正交化字典 | `_imports` |
| `adapters/__init__.py` | 公共 API 再导出 | — | 6 公共名 + 4 私有属性 + 3 私有常量（13 名） | 上述模块 |

预计行数（口径 S4-5：类/函数跨度 + 迁入常量块 + 文件头与 imports；「≈」为估算）：`base` ≈46 / `_imports` ≈64 / `imputer` ≈160 / `processing` ≈486（类跨度 443 + 常量 ~28 + 头 ~15）/ `neutralizer` ≈375 / `garch` ≈188 / `orthogonalizer` ≈265 / `__init__` ≈40；最大 ≈486 < 500（**RESEARCH U-4** 判据，余量 ~14 行）。

### 3.3 数据流

运行时数据流零变化。唯一可见变化：类的 `__module__` 由 `factor_pipeline.adapters` 变为 `factor_pipeline.adapters.<type>`；`from factor_pipeline.adapters import X` 行为与对象身份不变。跨版本 pickle 兼容不作承诺（「仓内无持久化 Adapter 工件」为 E4 判断；RESEARCH E1 仅证无模块级 patch/getsource 耦合）。

### 3.4 控制流（CI）

```
push/PR
  ├─ test job（不变）：checkout 外部仓 → lock 安装 → pytest
  └─ lint job（新增，独立）
       ├─ checkout 本仓（不 checkout 外部仓）
       ├─ setup-python 3.11
       ├─ pip install ruff==0.17.6 mypy==2.4.1
       ├─ ruff check .                                  # 仓根
       └─ cd 父目录 && mypy --config-file factor_pipeline/pyproject.toml \
                          factor_pipeline/modules factor_pipeline/backtest
```

## 4. 接口定义

### 4.1 `factor_pipeline.adapters` 包 API

```python
# adapters/__init__.py
from ._imports import _import_external_class, _temp_sys_path
from .base import PipelineStep
from .garch import GarchWhiteningAdapter, HAS_ARCH, _arch_model
from .imputer import ImputerAdapter
from .neutralizer import NeutralizerAdapter
from .orthogonalizer import OrthogonalizerAdapter
from .processing import (
    ProcessingAdapter,
    _MIN_RANK_CROSS_SECTION_OBS,
    _TRANSFORMATION_ALIASES,
    _TRANSFORMATION_METHODS,
)

__all__ = [
    "PipelineStep",
    "ImputerAdapter",
    "ProcessingAdapter",
    "NeutralizerAdapter",
    "GarchWhiteningAdapter",
    "OrthogonalizerAdapter",
]
```

契约：
- `factor_pipeline.adapters.X` 对 **6 个公共名 + 4 个私有运行属性**（`_import_external_class` / `_temp_sys_path` / `HAS_ARCH` / `_arch_model`）+ **3 个私有常量**（`_TRANSFORMATION_ALIASES` / `_TRANSFORMATION_METHODS` / `_MIN_RANK_CROSS_SECTION_OBS`）可用；
- 私有再导出**不进 `__all__`**（S4-1：`tests/test_p2_fixes.py` 依赖 `_import_external_class`、`tests/unit/test_transform_rank_cross_sectional.py` L16-L21 依赖 3 个私有常量；S5-0：`scripts/verify_p3_manual.py` L52-L55 依赖 `HAS_ARCH`/`_arch_model`）；
- `pipeline.py` / `pipelines_v2.py` / `__init__.py` / `demo.py` **零改动**。

### 4.2 类归属映射

| 类 | 所属模块 |
|---|---|
| `PipelineStep` | `factor_pipeline.adapters.base` |
| `ImputerAdapter` | `factor_pipeline.adapters.imputer` |
| `ProcessingAdapter` | `factor_pipeline.adapters.processing` |
| `NeutralizerAdapter` | `factor_pipeline.adapters.neutralizer` |
| `GarchWhiteningAdapter` | `factor_pipeline.adapters.garch` |
| `OrthogonalizerAdapter` | `factor_pipeline.adapters.orthogonalizer` |

### 4.3 工具配置契约

```toml
[tool.ruff]
target-version = "py39"
extend-exclude = ["out"]

[tool.ruff.lint]
select = ["E9", "F63", "F7", "F82"]

[tool.mypy]
python_version = "3.9"
explicit_package_bases = true
ignore_missing_imports = true
follow_imports = "silent"
warn_unused_configs = true
show_error_codes = true

# 白名单：Step 9 首跑后冻结（候选，见 §4.4）
[[tool.mypy.overrides]]
module = ["factor_pipeline.modules.factor_imputer.*"]
ignore_errors = true
# TD-TYPE-01：基线 135（mypy 2.4.1，2026-12-07）；错误清零后移除

[[tool.mypy.overrides]]
module = ["factor_pipeline.modules.factor_adaptive_winsor.*"]
ignore_errors = true
# TD-TYPE-02：基线 51（mypy 2.4.1，2026-12-07）；错误清零后移除
```

### 4.4 `MYPY_BASELINE.md` schema

| 列 | 含义 |
|---|---|
| TD-ID | `TD-TYPE-01`…（唯一、连续） |
| module | `[[tool.mypy.overrides]]` 的 module 模式 |
| 基线错误数 | Step 9 首跑冻结值 |
| 冻结日期 | `YYYY-MM-DD` |
| 移除触发 | 「错误清零」或「P-042c 立项时重测」 |
| 责任人 | 项目维护者 |

约束：条目 ≤ 6；被忽略错误总数 ≤ 400；每条必须有 TD-ID 与移除触发，禁止无编号白名单。

## 5. 替代方案

### 5.1 ① ruff 规则集

- **方案 A（采纳）**：`E9,F63,F7,F82`（语法/未定义名/无效比较）。优点：全仓仅 10 条，修复后立即可阻塞；缺点：不覆盖未使用导入等。选择理由：先建立**真实可绿**的门禁，再扩张。
- 方案 B（否决）：`E4,E7,E9,F`——926 条（核心 262），本批无法在不制造大规模改动的前提下转绿。
- 方案 C（否决）：默认规则集——0.17.6 默认已扩展为大集合，且随版本漂移。

### 5.2 ① mypy 范围与绿态策略

- **方案 A（采纳）**：`modules/` + `backtest/`，`follow_imports=silent`，错误「修复为主 + ≤6 条 per-module 白名单」。优点：覆盖评审指定范围、可解释、可审计。
- 方案 B（否决）：全仓 strict——错误量不可控，且大量数值代码会被要求重写。
- 方案 C（否决）：仅检查 `factor_health` 等小范围——「绿」但覆盖近乎为零，属形式主义。
- 方案 D（否决）：仓库外基线 diff 工具——新增 Layer-1 工具与维护面，超出本批。

### 5.3 ④ adapters 拆分兼容策略

- **方案 A（采纳）**：同路径包 + `__init__` 再导出。优点：~50 处调用零改动，变更面最小；缺点：`__init__` 多一层导入。
- 方案 B（否决）：把 `adapters.py` 改名 `adapters_impl/` 并改所有调用点——触碰 50 处，回归风险大。
- 方案 C（否决）：保留 `adapters.py` 仅转移部分类——单文件仍超 1000 行，未达拆分目标。

### 5.4 ① 工具依赖落点

- **方案 A（采纳）**：CI 独立 pin 安装（`RUFF_VERSION`/`MYPY_VERSION` 环境变量）。优点：lock 与运行时零膨胀；缺点：版本不在 lock 单点。
- 方案 B（否决）：写入 `requirements.in` 并重编译 lock——dev 工具进入运行时锁定语义，且每次升级触发 `lock-check`。
- 方案 C（否决）：只写 `dev` extras——CI 现有安装链使用 `--no-deps`，不会安装 extras，门禁无法执行。

### 5.5 版本幅度

- **方案 A（采纳）**：`3.15.0`。理由：新增 CI 门禁 + 包结构变化（traceback 中模块路径可见），按 minor 发布。
- 方案 B（否决）：`3.14.3` patch——低估包结构变化的可见性。
- 方案 C（否决）：`4.0.0`——无公开 API 断裂（导入路径保持）。

## 6. 数据结构

### 6.1 `adapters/` 包结构（设计态）

```
adapters/
├── __init__.py          # 6 公共名 + 4 私有属性 + 3 私有常量再导出（13 名）
├── base.py              # PipelineStep
├── _imports.py          # _temp_sys_path / _import_external_class
├── imputer.py           # ImputerAdapter
├── processing.py        # ProcessingAdapter + 处理常量
├── neutralizer.py       # NeutralizerAdapter + 中性化常量
├── garch.py             # GarchWhiteningAdapter + GARCH/滚动常量
└── orthogonalizer.py    # OrthogonalizerAdapter
```

### 6.2 `MYPY_BASELINE.md` 行形态

```
| TD-TYPE-01 | factor_pipeline.modules.factor_imputer.* | 135 | 2026-12-07 | 错误清零 / P-042c 重测 | 维护者 |
```

## 7. 错误处理

| 错误场景 | 处理方式 | 用户可见信息 |
|---|---|---|
| CI 未安装工具 | `pip install` 失败即 job 失败 | 安装日志 |
| mypy 找不到配置文件 | CI 显式 `--config-file factor_pipeline/pyproject.toml` | mypy 报错并退出非 0 |
| mypy 在 skip 模式崩溃 | 禁止 `follow_imports=skip`，配置固定 `silent` | 配置注释说明 |
| 白名单条目失效（模块错误清零） | `warn_unused_configs` 不覆盖 overrides；由 `MYPY_BASELINE.md` 移除触发 + 测试 T042b-10 校验条目有 TD-ID | 台账提示 |
| 拆分遗漏私有符号/常量 | `__init__` 全量再导出（6 公共名 + 4 私有属性 + 3 私有常量，13 名）+ T042b-4 导入断言 | 测试失败 |
| 包/文件同名冲突 | 拆分在同一次提交完成（删除 `adapters.py` 同时建包） | `git status` 无两态 |

## 8. 不变式（Invariants）

1. **INV-1** 仓根不存在 `adapters.py`；存在 `adapters/__init__.py`。
2. **INV-2** `factor_pipeline.adapters.__all__` 恰为 6 个公共名；4 个私有运行属性（`_import_external_class`/`_temp_sys_path`/`HAS_ARCH`/`_arch_model`）与 3 个私有常量（`_TRANSFORMATION_ALIASES`/`_TRANSFORMATION_METHODS`/`_MIN_RANK_CROSS_SECTION_OBS`）可显式导入。
3. **INV-3** 类 `__module__` 与 §4.2 映射逐一一致。
4. **INV-4** `adapters/` 内单模块 ≤ 500 行；`__init__.py` ≤ 60 行。
5. **INV-5** 每个 Adapter 类在包内只定义一次；方法体除导入调整外零变更。
6. **INV-6** `pipeline.py` / `pipelines_v2.py` / `__init__.py` / `demo.py` 零修改且导入成功。
7. **INV-7** `[tool.ruff.lint].select == ["E9","F63","F7","F82"]`；`ruff check .` 退出 0。
8. **INV-8** `[tool.mypy]` 六个键值如 §4.3；`mypy` 对两目录退出 0。
9. **INV-9** `MYPY_BASELINE.md` 条目 ≤ 6、每条含 TD-ID/计数/移除触发；非白名单模块 0 错误。
10. **INV-10** `loaders.py` L183 类型注释无自然语言尾巴；`mypy` 可解析 `backtest/`。
11. **INV-11** ruff `F821` 全仓 == 0（notebooks 一并修复）。
12. **INV-12** 版本 3.15.0 在八锚点一致：`pyproject.toml` / `__init__.py` / `config_v2.py` / `reporting.py` / `test_fix3_version_unification.py` / `verify_fix3_manual.py` / README 区块 / CHANGELOG 首条。
13. **INV-13** 默认数值路径零变更：Adapter 方法体与参数默认值不变；全量回归 0 新增失败。
14. **INV-14** 现有 `test` job 的安装链/矩阵/命令不变；仅新增 `lint` job。

## 9. 幻觉抑制审查（Step 3 自查）

### 9.1 设计基于已验证的调研结论

- [x] D1-D8 全部可追溯 RESEARCH F-1/F-2/F-3/F-5/F-6/F-7/F-8/F-9（§2.1 映射）
- [x] §2.4 的读数均为本机实测（ruff 0.17.6 / mypy 2.4.1，隔离 venv）
- [x] 无未经验证的数字进入配置（白名单计数标注「Step 9 冻结」）

### 9.2 替代方案审查

- [x] 5 组决策均列 ≥2 个替代方案与否决理由（§5）
- [x] 每个采纳方案写明选择理由与代价

### 9.3 职责边界审查

- [x] 显式排除 ruff 全规则、mypy strict、lock 变更、数值重构（§2.3）
- [x] 区分职责外（另批）与能力边界（backtest 基线待测，非不做）

### 9.4 Step 3 自查记录

- **结论**：PASS_WITH_NOTES（3×P3，均接受披露）
  - N-1：`backtest/` 的 mypy 基线仍未知（被 L183 阻断）；D5 的白名单上限为设计约束，最终条目在 Step 9 首跑后冻结（U-1）。
  - N-2：per-module `ignore_errors` 会隐藏白名单模块的**新增**错误——已用 ≤6 条、TD 编号、移除触发与 `MYPY_BASELINE.md` 降低风险，但无法在 CI 内机械阻止回退（诚实边界）。
  - N-3：`py39` 目标与 CI 矩阵（3.10-3.12）不完全一致；本批不改支持下限，3.9 仍属「声明支持但未在 CI 验证」的存量状态。

### 9.5 Step 4 异构复核记录（2026-12-07，独立 general-purpose 子代理）

- **结论**：**PASS_WITH_FIXES**（1×P1 / 3×P2 / 5×P3，全部就地修复，本文件升 v1.1 verified）。复核者输出经主代理逐条回源核验（F-1/F-2/F-8 三项关键发现均确认属实）。
- **P1**：
  - **S4-1**：§4.1 再导出清单遗漏 `tests/unit/test_transform_rank_cross_sectional.py` L16-L21 依赖的 3 个私有常量（`_MIN_RANK_CROSS_SECTION_OBS` / `_TRANSFORMATION_ALIASES` / `_TRANSFORMATION_METHODS`）——按原稿实现该测试必 ImportError，阻断 INV-13。已补入 `__init__` 契约与 INV-2。
- **P2**：
  - **S4-2**：§2.4 mypy 读数误标版本——崩溃/291/414 工件实际来自本机 **1.14.1**（traceback 路径 `Anaconda3\...\mypy\`），原稿标 2.4.1；且「15 条」为 grep 误计 AssertionError 行（真实 14 条 error）。已改双版本标注，并以 toolvenv 2.4.1 补测：silent/skip 均 **266 条、不崩溃**（两工件逐字节一致）。
  - **S4-3**：§2.1 D5 把补测计数错挂为 RESEARCH 发现（RESEARCH F-5 明言未取证）。引用列已改「RESEARCH F-5 + §2.4」。
  - **S4-4**：INV-8「五个键值」与 §4.3 实列 6 键不符，已改「六个」。
- **P3**：S4-5 §3.2 行数口径标注（含 processing ≈486 余量披露）；S4-6 「U-4 判据」→「RESEARCH U-4」；S4-7 pickle 断言标 E4；S4-8 ADR-016 锚点 L917→L918（标题实为 L918）；S4-9 「零运行时行为变更」→「默认数值路径零变更」（`FactorNeutralizer.py` L772-773 修复会消除 NUMBA 分支 NameError 错误路径）。
- **通过项佐证**：ruff 10/262/926 计数、10 处 F821 根因、配置键存在性（0.17.6/2.4.1 CLI 同名 flag）、其余导入面、§10.3 清单、U-1~U-5 四元块均核验吻合。
- **新增取证**：`out/p042b_mypy241_silent_tv.txt`（2.4.1 silent 266）/ `out/p042b_mypy241_skip_tv.txt`（2.4.1 skip 266）。

### 9.6 Step 5 前置回填（S5-0，2026-12-07）

- **发现**：`scripts/verify_p3_manual.py` L52-L55 以 `import factor_pipeline.adapters as adapters_mod` 访问 `HAS_ARCH` / `_arch_model`；L64 直接读取 `adapters.py` 源文件做死代码断言。按 v1.1 拆分将导致该手工脚本 `AttributeError` / `FileNotFoundError`。
- **回填**：§4.1 私有再导出扩为 **4 个私有运行属性 + 3 个私有常量**；INV-2 同步；§10.2/§10.3 增补 `scripts/verify_p3_manual.py` 路径改造。
- **影响**：不改变 D1-D8 与包化方案；T042b-4 覆盖新增私有属性。

### 9.7 Step 8 勘误回填（S8-R1/R2/R4/R5，2026-12-07）

- **S8-R1**：§2.1 D2 残留「1.14.1/2.4.1 均崩溃」与 §2.4 矛盾 → 改「1.14.1 崩溃（2.4.1 不崩溃）」；291/266 双版本标注。
- **S8-R2**：§6.2 台账示例 143 → 135（与 §2.4/§4.3/IMPL I-8/CHECKLIST V-33 对齐）。
- **S8-R4**：§3.2 / §6.1 / §7 三处旧口径「6 公共名 + 2 私有工具(+3 常量)」→ 统一「6 公共名 + 4 私有属性 + 3 私有常量（13 名）」（S5-0 回填的遗留）。
- **S8-R5**：§11.1 U-2/U-3 补「承接 RESEARCH U-x」注；本设计 U-1/U-5 为新增。
- **影响**：均为文字/数值勘误，不动 D1-D8 与包化方案。

## 10. 对实施的输入

### 10.1 关键工程约束

1. **顺序**：先修 L183 → 跑 mypy 冻结基线 → 修可修 + 登记白名单 → 再拆分 adapters（拆分后需重跑全量）。
2. **零调用点改动**：`pipeline.py` / `pipelines_v2.py` / `__init__.py` / `demo.py` 不改。
3. **数值中性**：Adapter 方法体只允许「导入调整」与 F821 涉及的 3 个文件最小修复；禁止顺手重构。
4. **工具版本唯一真值源**：`ci.yml` 的 `RUFF_VERSION` / `MYPY_VERSION`；`tox.ini` 与文档必须一致（T042b-12 机械校验）。
5. **文档同步**：`ARCHITECTURE.md` 的 4 处 `adapters.py` 描述、README 目录树（如有）、CHANGELOG、ADR-060。
6. **测试入口**：`python -m pytest`（U-9 方案 A）。

### 10.2 风险与缓解

| 风险 | 缓解 |
|---|---|
| mypy 修复触碰数值路径 | 只改注解/None 守卫/导入；全量 2483 回归 + 定向回测测试 |
| 白名单掩盖新错误 | 条目上限 + TD 编号 + 移除触发 + Step 10 审计抽查 |
| 拆分包引入循环导入 | 依赖方向固定 `base/_imports → 具体 Adapter`，`__init__` 仅向下 |
| `__module__` 变化影响 pickle/日志 | 仓内无持久化 Adapter；日志影响可接受并写入 CHANGELOG |
| CI 新增 job 拖慢反馈 | `lint` 不 checkout 外部仓、单版本、无缓存依赖，预计 < 2 min |
| `F821` 修复误判动态全局 | 10 处已逐行回读（§2.4），无 `globals()` 注入场景 |
| `tests/verify_objective_function.py` 中 `"adapters.py"` 显示标签过期 | 该串仅作打印展示（L375-L377），脚本不读文件且不被 pytest 收集；Step 9 文档同步时顺带更新标签 |
| `scripts/verify_p3_manual.py` 读取 `adapters.py` 源路径（L64） | 改为拼接 `adapters/*.py` 源码；`HAS_ARCH`/`_arch_model` 由包级再导出保持 |

### 10.3 变更文件清单（预估）

| 类别 | 文件 |
|---|---|
| 新增 | `adapters/` 8 个模块、`tests/test_p042b_ci_adapters.py`、`spec/p042b.../MYPY_BASELINE.md` |
| 删除 | `adapters.py` |
| 修改（工具） | `pyproject.toml`、`.github/workflows/ci.yml`、`tox.ini` |
| 修改（缺陷） | `backtest/execution/shell/loaders.py`、`backtest/data_bridge.py`、`backtest/multiple_testing.py`、`modules/factor_neutralizer/core/FactorNeutralizer.py`、`modules/factor_neutralizer/utils/error_handling.py`、`notebooks/demo_v3_1_0.py` |
| 修改（发布） | `__init__.py`、`config_v2.py`、`reporting.py`、`tests/test_fix3_version_unification.py`、`tests/test_backtest/verify_fix3_manual.py`、`README.md`、`README.en.md`、`CHANGELOG.md`、`DECISIONS.md`（ADR-060）、`docs/ARCHITECTURE.md`、`docs/PROGRESS.md`、`docs/DEV_PROGRESS.md` |
| 修改（可选） | `tests/verify_objective_function.py`（仅 `"adapters.py"` 显示标签，非收集脚本） |
| 修改（脚本） | `scripts/verify_p3_manual.py`（源路径改读 `adapters/*.py`，断言不变） |

## 11. 未决项登记（四元块）与决策矩阵

### 11.1 未决项登记

- **U-1 `backtest/` mypy 基线读数**
  - **判据**：修复 L183 后 `mypy factor_pipeline/backtest` 的退出码与错误分布已落 `MYPY_BASELINE.md`
  - **触发条件**：Step 9 首个 mypy 运行
  - **当前倾向**：与 `modules/` 同策略（修复为主 + 白名单 ≤6 条）
  - **证据等级**：**已核**（Step 9：**77 条 / 15 文件**，冻结为 TD-TYPE-03；见 [MYPY_BASELINE](./MYPY_BASELINE.md) §3）

- **U-2 白名单最终条目**（承接 RESEARCH U-1 范围裁决）
  - **判据**：`MYPY_BASELINE.md` 条目 ≤6 且总数 ≤400；其余模块 0 错误
  - **触发条件**：Step 9 基线冻结时
  - **当前倾向**：**最终 6 条**（TD-TYPE-01~06 / 9 个 module 模式 / **338 条**）：imputer 135 + winsor 51 + backtest 77 + (neutralizer 19 + orthogonalizer 19) + (fingerprint 18 + decoupler 10) + (endogeneity_check 5 + factor_health 3 + statistical_classifier 1)
  - **证据等级**：**已核**（Step 9 冻结，mypy 2.4.1 exit 0）

- **U-3 ruff 规则扩张**（承接 RESEARCH U-3；本设计新增 U-1/U-5，U-4 承接 RESEARCH U-7 发布项）
  - **判据**：下一批将 `F401`/`F541`/`E722` 等分批纳入并转绿
  - **触发条件**：本批验收通过后
  - **当前倾向**：本批不扩张；登记为 P-042c 候选
  - **证据等级**：E1（§2.4 计数）

- **U-4 ADR-060 文本**
  - **判据**：`DECISIONS.md` 新增 ADR-060 且被 DESIGN/IMPLEMENTATION 引用
  - **触发条件**：Step 9
  - **当前倾向**：按 §2.2 摘要撰写
  - **证据等级**：E2

- **U-5 `create_fallback_data` 是否死代码**
  - **判据**：全仓调用面扫描结果为 0 或 >0 已登记
  - **触发条件**：Step 9 修复该文件时
  - **当前倾向**：先修导入（恢复可导入/可调用），是否删除留独立批次
  - **证据等级**：E1（Grep 仅定义处命中）

**11.2 决策矩阵**：不启用（全部为 Type-2 可逆项：配置/文件移动/注解修复，均可 `git revert`）。

---

**Review 签字**: _________ 日期: _________
