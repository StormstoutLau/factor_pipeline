# DESIGN：P-042d ruff 宽集扩张与存量清零

---

id: p042d-ruff-wide-rules-DESIGN
type: design
version: 1.1
status: verified
date: 2026-12-08
depends: [p042d-ruff-wide-rules-RESEARCH]
upstream: null
---

> **Feature**：ruff 阻塞集 6 → 10 规则（追加 `E722/F841/F401/E402`），清零 563 条存量；版本 **3.17.0** + **ADR-062**。
> **基线**：v3.16.0，全量 **2512 passed / 36 skipped / 0 failed**；ruff 6 规则全仓绿；mypy 167 files Success。
> **状态**：verified（v1.1，Step 4 独立复核后订正 R-1~R-7；Step 8 仅同步用例编号与 try 子类口径，见 §11/§12）
> **基于调研**：[RESEARCH.md](./RESEARCH.md)（v1.1 verified）

---

## 0. 结论摘要

按 **A（E722+F841）→ B（F401）→ C（E402）** 三阶段清零 563 条；E402 采用**方案 A**（`scripts/**` + `notebooks/**` 文件级豁免、`tests/**` 行级 noqa、核心 9 条重排）；F401 的 `__init__.py` 7 条用 `as` 别名显式再导出（不改 `__all__`），`try/except` 14 条中 **6 条真探测保留 + `# noqa: F401`、8 条死导入删除**（Step 5 回源订正）；F841 以手工/`--unsafe-fixes` + 逐条 diff 为主（仅 3 条 safe）；E722 全部改 `except Exception:`。版本 3.17.0，新增 ADR-062，版本 pin 扩为 11 点（含 P-042c 守卫测试）。

---

## 1. 目标与非目标

### 1.1 目标

| # | 目标 | 验收 |
|---|---|---|
| G-1 | `select` 扩为 10 规则 | `pyproject.toml` 断言 |
| G-2 | 563 条清零 | `ruff check .` exit 0 |
| G-3 | E402 入口豁免集中、可审计 | `per-file-ignores` 恰 2 条；tests 行级 noqa |
| G-4 | 不改变公开接口与数值路径 | 导入烟测 + 全量回归 |
| G-5 | 版本 3.17.0 + ADR-062 | 11 pin + DECISIONS |

### 1.2 非目标

- 不扩 `E722/F841/F401/E402` 之外规则；
- 不做 `ruff format` 全仓格式化；
- 不改 mypy 白名单（TD-TYPE-01/02/03/05 留后续批）；
- 不改 CI 安装链 / `requirements.lock` / tox 依赖（P-038 已对齐）。

---

## 2. 决策

### D1 E722：18 条统一改 `except Exception:`

- 保留原 `except` 后的降级逻辑（`pass` / 默认值 / `continue`），只收窄捕获类型。
- 不改已具体的 `except Exception as e`（3 条，见 D2）。
- 披露：不再吞 `KeyboardInterrupt` / `SystemExit` / `GeneratorExit`，属修复而非回归。

### D2 F841：84 条，手工/unsafe + 逐条 diff

| 子类 | 条数 | 处置 |
|---|---|---|
| 右侧字面量/纯表达式 | 17（含 3 条 `except ... as e`） | 删除整行；异常变量删 `as e` |
| 右侧含调用/下标 | 67 | 保留右侧表达式（改为裸表达式）或确认无副作用后删除整行 |

- 仅 3 条 safe 可直接 `--fix`；其余 81 条用 `--unsafe-fixes` 生成 diff 后逐条审查，不盲目应用。
- 不引入 `# noqa: F841`。

### D3 F401：349 条，三类处置

| 子类 | 条数 | 处置 |
|---|---|---|
| 普通未使用 | 328 | `ruff check --select F401 --fix` 自动删除；对 `factor_pipeline` 等可能副作用导入逐条审查 |
| `try/except` | 14（6 探测 + 8 死导入） | 6 条真探测保留并加 `# noqa: F401`（numba / optuna）；8 条 try 内死导入删除（Step 5 回源订正，见 IMPL I-4 B-3） |
| `__init__.py` 私有再导出 | 7 | 改 `from .x import name as name` 显式再导出；**不改 `adapters.__all__`（仍 6 名）** |

- 自动修前先手工处理 `__init__.py` 7 条与 `try_import` 14 条，避免 `--fix` 误删。
- 自动修后跑 `import factor_pipeline` / `adapters` / `pipelines_v2` 烟测。

### D4 E402：方案 A

| 落点 | 条数 | 处置 |
|---|---|---|
| `scripts/**` | 48 | `per-file-ignores = ["E402"]` |
| `notebooks/**` | 11 | `per-file-ignores = ["E402"]` |
| `tests/**` | 44 | 行级 `# noqa: E402`（路径注入 / importorskip 后 import） |
| 核心 9 条 | 9 | 重排 import / logger 定义 |

**配置形态**（`pyproject.toml`）：

```toml
[tool.ruff.lint.per-file-ignores]
"scripts/**" = ["E402"]
"notebooks/**" = ["E402"]
```

**核心 9 条**：`__init__.py:34/35/42`、`optimizer.py:35/38`、`performance.py:19`、`pipelines_v2.py:62`、`backtest/health_bridge.py:31`、`modules/factor_adaptive_winsor/core/transformers.py:18`。重排原则：把 `logger = logging.getLogger(...)` / 常量定义移到全部 import 之后；不改变导入的运行时依赖顺序。

**例外论证**：见 RESEARCH §3.1——豁免按“入口脚本/notebook 文件性质”，不是按历史负担；tests 不豁免。

### D5 版本 3.17.0 + ADR-062

- 版本 3.16.0 → **3.17.0**（minor）：新增 4 条门禁规则 + E722 异常语义收窄 + 删除死 import/变量。
- 新增 **ADR-062**：ruff 宽集扩张与 E402 入口脚本豁免；占用表 `ADR-062 | ... | v3.17.0, 2026-12-08`。
- 版本 pin **11 点**：8 个产品锚点 + 3 个守卫测试（见 §3.5）。

### D6 CI / tox：命令不变

- `.github/workflows/ci.yml`：`ruff check .`（L175）不变；仅 `select` 规则集变化。
- `tox.ini [testenv:lint]`：`ruff check --config factor_pipeline/pyproject.toml factor_pipeline` 不变，自动继承新规则。
- 不改 CI 安装链、`requirements*`、测试入口（`python -m pytest`）。
- 说明：D6 为「不变更」决策，不新增实施项；验证由 V-12（依赖/CI `git diff` 空）与 I-05（CI/tox 命令零改动）承载。

### D7 门禁配置

```toml
[tool.ruff]
target-version = "py310"
extend-exclude = ["out"]

[tool.ruff.lint]
select = ["E9", "F63", "F7", "F82", "F541", "E741", "E722", "F841", "F401", "E402"]

[tool.ruff.lint.per-file-ignores]
"scripts/**" = ["E402"]
"notebooks/**" = ["E402"]
```

---

## 3. 实施设计

### 3.1 阶段 A：E722 + F841（102 条）

| 文件组 | E722 | F841 | 操作 |
|---|---|---|---|
| `modules/factor_adaptive_winsor/core/` | 17 | 部分 | 手工改 `except Exception:`；F841 逐条 |
| `modules/factor_neutralizer/core/FactorNeutralizer.py` | 1 | 部分 | 同上 |
| tests / root / backtest / notebooks / scripts | 0 | 58/7/4/1/1 | F841 逐文件清理 |

验收：`ruff check . --select E722,F841` 0 条；winsor / neutralizer 定向测试全绿。

### 3.2 阶段 B：F401（349 条）

1. 手工：`adapters/__init__.py` 7 条改 `as` 别名；`try/except` 14 条中 6 条探测加 `# noqa: F401`、8 条死导入删除。
2. 自动：`ruff check . --select F401 --fix`（排除已手工处理项）。
3. 审查 diff：重点 `tests/test_p1_fixes.py`（17）、`modules/factor_imputer/*`（81）、`pipelines_v2.py`（7）、notebooks（12）。
4. 烟测：`import factor_pipeline`、`factor_pipeline.adapters`、`factor_pipeline.pipelines_v2`。

验收：`ruff check . --select F401` 0 条；导入烟测通过。

### 3.3 阶段 C：E402（112 条）

1. `scripts/**` 48 条、`notebooks/**` 11 条：`per-file-ignores` 豁免。
2. `tests/**` 44 条：逐行加 `# noqa: E402`（路径注入/importorskip 后 import）。
3. 核心 9 条：重排 import / logger。
4. 验收：`ruff check .` 全仓绿；`ruff check . --select E402` 仅豁免文件外 0 条。

**重排原则**：把受影响的普通 import 上移到 `logger = logging.getLogger(...)` / 常量赋值等模块级可执行语句之前；`try/except` 可选依赖导入块保持原有语义（`optimizer.py` 的 `try: import optuna` 视为 import 区），不改变导入的运行时依赖顺序。

### 3.4 测试矩阵（T042d-1~10）

| 用例 | 断言 | 红/绿（实施前） |
|---|---|---|
| T042d-1 | `select` 恰 10 规则 | 红 |
| T042d-2 | `per-file-ignores` 恰 2 条，仅 scripts/notebooks 的 E402 | 红 |
| T042d-3 | `modules/**` 无裸 `except:`（AST） | 红 |
| T042d-4 | `adapters` 13 名可导入，`__all__` 仍 6 名 | 绿（守护） |
| T042d-5 | `numba` / `optuna` 可选导入仍存在 | 绿（守护） |
| T042d-6 | 核心 6 文件 / 9 条：模块级 import 在顶部（AST） | 红 |
| T042d-7 | 版本 11 pin = 3.17.0 | 红 |
| T042d-8 | ADR-062 正文 + 占用表 | 红 |
| T042d-9 | README `### v3.17.0`、CHANGELOG `## v3.17.0` | 红 |
| T042d-10 | 导入烟测（3 入口） | 绿（守护） |

> **F401/F841 的清零由 CI lint 门禁（`ruff check .`）承载**，不在 pytest 内起 ruff 子进程——测试环境（Anaconda）无 ruff，工具只在 `out/p042b_toolvenv` 与 CI `lint` job；与 P-042c 的 E741 由命令承载同理。

### 3.5 版本 pin（11 点）

| # | 文件 | 位置/形态 |
|---|---|---|
| 1 | `pyproject.toml` L7 | `version = "3.17.0"` |
| 2 | `__init__.py` L58 | `__version__ = "3.17.0"` |
| 3 | `config_v2.py` L360 | `default="3.17.0"` |
| 4 | `reporting.py` L40 | `pipeline_version: str = "3.17.0"` |
| 5 | `tests/test_fix3_version_unification.py` L35 | `EXPECTED_VERSION = "3.17.0"` |
| 6 | `tests/test_backtest/verify_fix3_manual.py` L21 | `EXPECTED_VERSION = "3.17.0"` |
| 7 | `README.md` | 新增 `### v3.17.0` 块（置 v3.16.0 前） |
| 8 | `CHANGELOG.md` | 新增 `## v3.17.0` 首条 |
| 9 | `tests/test_p042b_ci_adapters.py` test_16 | 9 处（8 锚点 + L168-169 交叉断言，正则字面量在 L169）→ 3.17.0 |
| 10 | `tests/test_p042a_types_config_cleanup.py` test_11 | 8 处（6 正则 + README/CHANGELOG 断言）→ 3.17.0；旧 v3.16.0 块保留，断言更新以验证新版本 |
| 11 | `tests/test_p042c_static_gate_tightening.py` test_09 | 11 处（10 条锚点 + L188 正则）→ 3.17.0 |

> P-042c 的 `test_09` 是历史守卫，本批必须同步，否则 T042c-9 红（S9-2 类缺口的前置规避）。
> **另有 2 个既有 select 守卫需同步**：`tests/test_p042b_ci_adapters.py::test_09_ruff_config`（6→10 规则）与 `tests/test_p042c_static_gate_tightening.py::test_02_ruff_blocking_rules`（6→10 规则）。共 **5 个既有测试**需同步（3 版本 + 2 select）。

---

## 4. 红绿预算

| 项 | 数量 |
|---|---|
| 新增 T042d | 10（红 7 + 守护绿 3） |
| 既有版本守卫（test_p042b-16 / test_p042a-11 / test_p042c-9） | 3（版本 bump 后需同步，否则红） |
| 既有 select 守卫（test_p042b-09 / test_p042c-02） | 2（select 6→10 后需同步，否则红） |
| 首跑预计（同步前） | **12 红 / 3 绿**（新增 7 红 + 既有 5 红；守护 3 绿） |
| 全量目标 | **2522 passed / 36 skipped / 0 failed**（2512 + 10） |

---

## 5. 不变式

| # | 不变式 | 验证 |
|---|---|---|
| INV-1 | 默认数值路径零变更（不触碰计算逻辑） | 全量 + SHA fixture |
| INV-2 | 公开接口不变：`adapters.__all__` 仍 6 名、13 名可导入 | T042d-4 |
| INV-3 | 零新增依赖 / `requirements*` 不改 | `git diff` |
| INV-4 | CI/tox 命令不变 | `git diff` |
| INV-5 | `select` 恰 10 规则 + `per-file-ignores` 恰 2 条 | T042d-1/2 |
| INV-6 | 全仓 ruff 绿（10 规则） | `ruff check .` |
| INV-7 | E722 仅 `except Exception`，降级逻辑保留 | `ruff check . --select E722`=0 + `git diff`（仅异常类型变化）+ 定向测试 |
| INV-8 | 版本 11 pin 一致 | T042d-7 |
| INV-9 | ADR-062 无编号冲突 | T042d-8 |
| INV-10 | 测试入口 `python -m pytest` | 全量命令 |

---

## 6. 影响与回退

| 面 | 影响 | 回退 |
|---|---|---|
| 异常传播 | 18 处不再吞 `BaseException` | 阶段 A `git revert` |
| import 面 | 删除 328 条未使用 import；7 条 `as` 再导出 | 阶段 B `git revert` |
| 门禁 | 4 条新规则 + 2 条 E402 豁免 | 恢复 select 6 规则、删除 per-file-ignores |
| 版本 | 3.16.0 → 3.17.0，11 pin | 回退 11 pin 至 3.16.0 |
| 数值 | 零变更 | 无需迁移 |

---

## 7. 验证矩阵

| # | 验证 | 命令/方法 | 通过条件 |
|---|---|---|---|
| V-1 | ruff 10 规则 | `ruff check .` | exit 0，`All checks passed` |
| V-2 | 四条规则清零 | `ruff check . --select E722,F841,F401,E402` | 0 条 |
| V-3 | E402 豁免面 | 读 `per-file-ignores` + `ruff check . --select E402` | 仅 scripts/notebooks 外 0 条 |
| V-4 | 定向测试 | winsor / neutralizer / 受影响测试 | 全绿 |
| V-5 | 新增测试 | `pytest tests/test_p042d_ruff_wide_rules.py -v` | 10 passed |
| V-6 | 既有守卫 | test_p042b / test_p042a / test_p042c | 全绿 |
| V-7 | 全量回归 | `python -m pytest` | 2522/36/0 |
| V-8 | mypy | 父目录 167 files | Success |
| V-9 | 版本 | T042d-7 | 11/11 = 3.17.0 |
| V-10 | ADR/发布 | T042d-8/9 | 命中 |
| V-11 | 导入烟测 | 3 入口 | exit 0 |
| V-12 | 依赖/CI | `git diff` | 空 |

---

## 8. 风险与缓解

| 风险 | 等级 | 缓解 |
|---|---|---|
| F401 自动修误删副作用导入 | 中 | 先手工处理 init/try；逐条审查 `factor_pipeline` 导入；烟测 |
| F841 81 条 unsafe 误删副作用 | 中 | 逐条 diff；保留右侧表达式；分文件提交 |
| E722 改异常类型影响降级 | 中 | 保留原逻辑；winsor/neutralizer 定向测试 |
| per-file-ignores 削弱门禁 | 低 | 仅 2 条；ADR-062 记录；tests 不豁免 |
| 版本 pin / select 守卫遗漏 | 中 | 11 pin 清单 + T042d-7；5 个既有守卫（3 版本 + 2 select）同步 |
| 563 条一次落地回归面大 | 中 | A/B/C 三阶段独立验收 |

---

## 9. 开放问题

无（U-1~U-5 已裁决：方案 A / `except Exception` / try 导入 noqa / init `as` 别名 / 3.17.0 + ADR-062）。

---

## 10. Step 3 自查

| 项 | 结论 |
|---|---|
| 每项决策有 RESEARCH 依据 | D1~D7 ↔ F-1~F-8 / U-1~U-5 |
| 红绿预算自洽 | 10 新增（7 红 + 3 守护）+ 5 既有守卫；2522 = 2512 + 10 |
| 版本 pin 完整 | 11 点 + 2 个 select 守卫（共 5 个既有测试） |
| 回退点覆盖三阶段 | 阶段 A/B/C + 版本 |
| 无实现细节越界 | 逐文件落在 Step 5 |

## 11. Step 4 独立复核（2026-12-08）

**方式**：独立只读子代理（未参与撰写）核对决策映射、版本 pin 处数、核心 9 条行号、per-file-ignores 语法与测试可实现性；临时配置仅放系统 temp。复核者未改写任何文件。

**首轮判定**：不可 verified（**2×P1** / 3×P2 / 2×P3）。主代理逐条回源核验后全部采信并订正。

| 编号 | 等级 | 发现 | 处置 |
|---|---|---|---|
| R-1 | **P1** | T042d-3 用 ruff 子进程：测试环境（Anaconda）无 ruff，工具只在 lint job / `out/p042b_toolvenv`；本地 PATH 版本 0.15.20 ≠ pin 0.17.6 | 删除该用例；F401/F841 清零改由 CI 门禁 `ruff check .` 承载；新增 10 条、全量 2522 |
| R-2 | **P1** | 遗漏 2 个既有 select 守卫：test_p042b-09 / test_p042c-02 硬断言 6 规则，扩 10 必红 | §3.5/§4 补入；既有同步共 5 个（3 版本 + 2 select） |
| R-3 | P2 | RESEARCH F-8 写 10 pin，实测 3 个守卫应为 11 | 订正 RESEARCH F-8 |
| R-4 | P2 | `factor_imputer` 的 F401 实测 81，非 35 | §3.2 订正 |
| R-5 | P2 | “首跑 11 红/3 绿”易误读 | §4 改为“新增 7 红 + 既有 5 红 = 12 红 / 3 守护绿” |
| R-6 | P3 | `optimizer.py` 的 `try/except optuna` 块未纳入重排原则 | §3.3 补原则 |
| R-7 | P3 | test_p042a 的 README/CHANGELOG 断言在旧块保留时非必改 | §3.5 注明“仍更新以验证新版本” |

**判定 PASS_WITH_FIXES（2×P1 / 3×P2 / 2×P3，就地修复）→ DESIGN v1.1 verified，可进 Step 5。**

## 12. Step 8 文档一致性同步（2026-12-08）

Step 8 复核发现本文件与 IMPLEMENTATION/CHECKLIST 的用例编号与子类口径有 1×P2 + 2×P3 偏差，已就地订正（不改变决策）：

| 编号 | 内容 | 处置 |
|---|---|---|
| S8-1 | §5 INV-2/7/8/9 与 §7 V-9/V-10 的 T042d 编号系统性错位一位 | 按 §3.4 矩阵回改为 4/3/7/8 与 7/8/9 |
| S8-2 | D3/§0/§3.2 仍写“try 14 条全部保留 + noqa” | 改为“6 条真探测保留 + 8 条死导入删除（共 14）”，与 IMPL I-4 B-3 一致 |
| S8-3 | §3.4 写“核心 9 文件” | 改为“核心 6 文件 / 9 条”；§3.5 #9 的 L168 改为 L168-169 |
| S9-1 | 实施时 F401 删除了 2 条同时命中 E402 的未使用 import（核心 `transformers.py` 1 条 + tests 1 条） | E402 总数 112 → 110；核心重排 9 → 8、tests noqa 44 → 43；验收口径同步（CHECKLIST F-12/F-13） |
