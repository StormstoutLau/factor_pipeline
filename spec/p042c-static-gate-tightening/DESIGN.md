# 设计文档：P-042c 静态门禁收紧与类型债收敛

---

id: p042c-static-gate-tightening-DESIGN
type: design
version: 1.3
status: verified
date: 2026-12-07
depends: [p042c-static-gate-tightening-RESEARCH]
upstream: null
---

> **Feature**: F-3 Python 下限与静态检查目标对齐（`>=3.10`）、F-1 ruff 规则扩张（`F541 + E741`，315 条）、F-2 mypy 白名单 TD-TYPE-04/06 收敛（47 条）；版本 3.16.0。
> **创建日期**: 2026-12-07
> **状态**: verified（v1.3，2026-12-07：Step 3 完成 + Step 4 独立复核 PASS_WITH_FIXES（0×P1/1×P2/3×P3 已修，见 §12）；v1.2 据 Step 6 S6-1/S6-4 订正 T042c-4 AST 口径与方法名；v1.3 据 Step 8 订正 §4 I 编号、§10 F 编号映射、T042c-8 min_obs 与性能基线来源，D1-D7 不变）
> **Spec 步骤**: Step 3-4
> **基于调研**: [RESEARCH.md](./RESEARCH.md)（v1.1 verified）
> **基线**: v3.15.0，全量 **2500 passed / 36 skipped / 0 failed**；mypy 167 files exit 0；ruff 窄集绿
> **用户裁决（2026-12-07）**: F-3 = `>=3.10`；F-1 = `F541 + E741`（全仓）

---

## 1. 设计目标

1. 把「声明的最低 Python 版本」与「CI/tox 实际覆盖、ruff/mypy 检查目标」统一到 **3.10**，消除 mypy 2.4.1 不支持目标 3.9 的警告与语义缺口。
2. 把 ruff 阻塞集从 4 条规则扩张到 6 条（新增 `F541`、`E741`），并让全仓 315 条违规清零，**运行时行为零变化**。
3. 关闭 mypy 白名单中的 TD-TYPE-04（neutralizer + orthogonalizer，38）与 TD-TYPE-06（endogeneity_check + factor_health + statistical_classifier，9），共 **47 条**错误清零；其余 4 条 TD 白名单（291 条）保持不动。
4. 以 **3.16.0**（minor）+ **ADR-061** 记录 Python 下限变更与规则扩张，并同步配置守卫测试与版本文档。

## 2. 设计依据

### 2.1 调研结论 → 设计决策

| 调研发现 | 设计决策 | 引用 |
|---|---|---|
| F-3：`requires-python` / classifier / ruff target / mypy target 四处为 3.9，CI/tox 为 3.10-3.12；mypy 2.4.1 已弃用目标 3.9；3.9 于 2025-10-31 EOL | **D1** 四处统一到 3.10；CI 矩阵与 tox envlist 不动 | RESEARCH F-3 + 用户裁决 |
| F-1：全仓候选规则 879 条；`F541` 303（全部可安全自动修复）、`E741` 12（无自动修复） | **D2** 阻塞集追加 `F541`、`E741`；F541 自动修复，E741 手工重命名 | RESEARCH F-1 + 用户裁决 |
| F-2：关闭 TD-TYPE-04/06 后恰为 47 条；错误码 assignment 29 / attr-defined 9 / var-annotated 4 / return-value 2 / call-overload 2 / index 1 | **D3** 按「35 条注解类 + 12 条收窄类」清零，删除 2 条 override | RESEARCH F-2 |
| F-3/P-042b 经验：断言只加在既有不变量之后，避免默认路径行为变化 | **D4** 收窄一律用 `assert`/局部非 None 断言；不新增 fallback、不改默认返回值 | RESEARCH §4.2 |
| F-4：`tests/test_p042b_ci_adapters.py` L100/L109 与版本锚点测试直接 pin 旧值 | **D5** 同步配置守卫与版本 pin（含 P-042a 的 `3.15.0` 守卫） | RESEARCH F-4 |
| F-6：当前 3.15.0；ADR-061 未占用 | **D6** 版本 **3.16.0**；新增 **ADR-061** | RESEARCH F-6 + [DECISIONS L64](../../DECISIONS.md#L64) |
| F-5：零新增运行时依赖、lock 与 CI test job 不变 | **D7** 本批不改 `requirements.in` / `requirements.lock` / CI test job 安装链 | RESEARCH F-5 |

### 2.2 相关 ADR

| ADR | 决策 | 对本设计的影响 |
|---|---|---|
| [ADR-017](../../DECISIONS.md#L992) | CI 矩阵 3.10/3.11/3.12 + tox 双轨 | 本批只改声明/目标，矩阵与 tox envlist 不动 |
| [ADR-060](../../DECISIONS.md#L3898) | adapters 包化与 CI 静态门禁（ruff 窄集 / mypy 渐进白名单） | 本批是其后继：扩规则、收白名单；lint job 形态不变 |
| **ADR-061（新增）** | Python 最低版本 3.10 + ruff `F541/E741` 扩张 | 记录用户裁决、兼容性边界与回滚方式 |

### 2.3 职责边界

**职责内**：`pyproject.toml` 四处版本/目标对齐、ruff select 扩张与 315 条修复、47 条 mypy 错误修复与 2 条 override 删除、配置守卫测试与版本锚点同步、MYPY_BASELINE 回填、ADR-061、CHANGELOG/README/DEV_PROGRESS。

**职责外**（明确不做）：
- 不把 Python 下限继续提升到 3.11（3.10 已 EOL 的事实登记为后续触发项 U-5）；
- 不改 CI 矩阵、tox envlist、lock 文件、CI test job 安装链；
- 不扩张 `E722 / F841 / F401 / E402`（合计 564 条，另批）；
- 不收敛 TD-TYPE-01/02/03/05（291 条）；
- 不改任何数值算法、默认参数、公开函数签名（只允许注解加宽与不变量断言）；
- 不新增运行时依赖、不引入 `ruff format` / mypy `strict`。

## 3. 设计细节

### 3.1 F-3：Python 最低版本 3.10 对齐（D1）

| # | 文件 | 位置 | 现值 | 目标值 |
|---|---|---|---|---|
| C-1 | `pyproject.toml` | L10 | `requires-python = ">=3.9"` | `requires-python = ">=3.10"` |
| C-2 | `pyproject.toml` | L18 | classifier `"Programming Language :: Python :: 3.9"` | 删除该行 |
| C-3 | `pyproject.toml` | L86 | `target-version = "py39"` | `target-version = "py310"` |
| C-4 | `pyproject.toml` | L94 | `python_version = "3.9"` | `python_version = "3.10"` |

- **不动的面**：CI 矩阵（`ci.yml` L52 = 3.10/3.11/3.12）、tox `envlist`（L30）、lint job 单 3.11、`requirements*.{in,lock}`。
- **语义影响**：`requires-python` 是安装器边界（3.9 将拒绝安装），属 breaking；以 minor 版本 + ADR/CHANGELOG 披露。
- **MYPY_BASELINE §4**：保留 3.9 历史冻结说明，追加「F-3 已由 P-042c 关闭；目标改 3.10」一行（不改历史读数）。

### 3.2 F-1：ruff 阻塞集扩张（D2）

```toml
# pyproject.toml
[tool.ruff.lint]
select = ["E9", "F63", "F7", "F82", "F541", "E741"]
```

- **F541（303 条）**：`ruff check --fix --select F541 .`。
  - E1 预验证：safe diff 与 `--unsafe-fixes` 的**修复集合完全一致**（均为 236 hunk / 303 errors；文件遍历顺序不同导致 SHA 不同），本仓**不存在**「修复会生成 docstring」的 unsafe 场景；仍按规范不使用 `--unsafe-fixes`。
  - 分布：tests 263 / ROOT 20 / notebooks 10 / scripts 4 / adapters 3 / backtest 3。
- **E741（12 条，无自动修复）**：手工重命名，`l` → `line/values/limit`、`I` → `identity`（按语义选名），同步测试局部变量：
  - `backtest/execution/core/classification.py:60`、`spread.py:16/51/55/76/94`、`backtest/multiple_testing.py:805`
  - `modules/factor_orthogonalizer/core/cholesky.py:42`（`I`）
  - `scripts/verify_portfolio_backtest.py:133`
  - `tests/test_backtest/test_specification_logger.py:56`、`tests/test_execution_spread.py:155`、`tests/test_factor_orthogonalizer/test_core_algorithms.py:219`（`I`）
- **不做 per-file-ignores**：门禁保持全仓同口径；E741 触点的公开函数参数名若命中 `l/I`，改为局部变量而非改签名（设计阶段核对 12 处均为局部名）。
- **完成后验证**：`ruff check .`（新 select）exit 0；`ruff check . --select E9,F63,F7,F82` 保持绿。

### 3.3 F-2：TD-TYPE-04/06 的 47 条清零（D3/D4）

**总原则**：35 条注解加宽（`Optional[...]`、`Dict[str, Any]`、`Deque[...]`）+ 12 条不变量断言；不改默认值、参数顺序、返回结构；不动数值计算。

| 文件 | 条数 | 行 | 修复口径 |
|---|---:|---|---|
| `modules/factor_neutralizer/core/FactorNeutralizer.py` | 9 | 172,179,180（var-annotated）；1015,1020,1196,1200（attr/index）；1113,1127（assignment） | 三个容器注解 `Dict[str, Any]`；两个 rotation 方法开头 `assert self.industry_data/market_value_data is not None`；排序结果改用独立变量 `all_industries_sorted`（list），`top_industries` 只接 list |
| `modules/factor_neutralizer/utils/logger_config.py` | 5 | 77,81,85,89,93 | `self.logger: Optional[logging.Logger] = None`；5 个方法各加 `assert self.logger is not None` |
| `modules/factor_neutralizer/utils/config_manager.py` | 5 | 58-61,233 | 4 个 dataclass 字段改 `Optional[...] = None`；`get_config` 内先 `config = get_config_manager().config; assert config is not None` |
| `modules/factor_orthogonalizer/core/ridge.py` | 8 | 47,48,103,104（implicit Optional）；81,82,129,130（attr assignment） | 新增 `from typing import Optional`；参数 `Optional[float]/Optional[str]`；属性 `lambda_used_: Optional[float]`、`lambda_selection_: Optional[str]` |
| `modules/factor_orthogonalizer/core/symmetric.py` | 5 | 48,49,50,103,104 | 新增 `from typing import Optional`；三个参数（两处方法）改 Optional |
| `modules/factor_orthogonalizer/core/pca.py` | 3 | 56,57,120 | `variance_threshold: Optional[float]`、`center: Optional[bool]`（两处） |
| `modules/factor_orthogonalizer/core/gram_schmidt.py` | 1 | 40 | `reorthogonalize: Optional[bool]` |
| `modules/factor_orthogonalizer/rolling.py` | 2 | 59,117 | 新增 `Deque`；`self.window_: Deque[np.ndarray]`；`self.G_: Optional[np.ndarray]`；L88/L117 使用前断言非 None |
| `modules/endogeneity_check/core/diagnostic_orchestrator.py` | 5 | 46,125,146,199,200 | `methods: Optional[List[str]]`；`_s1~_s4_report: Optional[Dict[str, Any]]`；配套修正 `threat_assessor.assess` 返回注解（D-042c-1） |
| `modules/factor_health/__init__.py` | 3 | 422,1326,1365 | `m_max: Optional[int]`；`_detect_decay` 的 `result: Dict[str, Any] = {...}`（新增 `Any` 导入） |
| `modules/statistical_classifier/__init__.py` | 1 | 70 | `assert ev.vote_label is not None` 后再 `return`（`_majority_vote` 三路必返回 str） |
| **合计** | **47** | — | — |

**派生需求（Step 8 登记）**：

| # | 派生需求 | 原因 | 验收 |
|---|---|---|---|
| D-042c-1 | `modules/endogeneity_check/core/threat_assessor.py` 的 `assess()` 返回注解 `Dict[str, float]` → `Dict[str, Any]` | 返回 dict 实际含 `component_taus` / `excluded_methods` / `str` / `bool`；不改则 orchestrator 4 条 assignment 仍红 | 返回结构与运行值不变；mypy 47→0 |

**行为边界（D4）**：
- 断言只保护既有不变量（logger 构造后非 None、rotation 仅由非 None 分支调用、`window_>=min_obs` 后 `G_` 非 None、`config` 构造后非 None、`vote_label` 在 eligible 时非 None）。
- `RollingOrthogonalizer(min_obs<=0)` 属于既有未定义边界：当前会在首次使用时 `AttributeError`；本批以断言保持「立即失败」语义，不新增 fallback，也不在 `__init__` 新增校验（避免行为变更）。
- 所有修复默认路径返回值、数值、异常类型不变；仅在原本会崩溃的边界把异常类从 `AttributeError` 变为 `AssertionError`（P3 披露）。

### 3.4 版本与 ADR（D6）

- 版本 **3.15.0 → 3.16.0**（minor）。
- 锚点 **10 处**（8 文档/代码 + 2 测试 pin）：
  1. `pyproject.toml` L7
  2. `__init__.py` L58
  3. `config_v2.py` L360
  4. `reporting.py` L40
  5. `tests/test_fix3_version_unification.py` L35
  6. `tests/test_backtest/verify_fix3_manual.py` L21
  7. `README.md` 新增 `### v3.16.0` 块（置于 v3.15.0 前）
  8. `CHANGELOG.md` `## v3.16.0` 首条
  9. `tests/test_p042b_ci_adapters.py` test_16 共 **9 处**：8 条锚点字面量（L155-L162）+ L168 对 P-042a 守卫文件的 `3\.15\.0` 断言
  10. `tests/test_p042a_types_config_cleanup.py` test_11 的 `3.15.0` 正则
- **ADR-061**：沿用 ADR-060 版式——状态行 `**状态**: 已采纳（v3.16.0, 2026-12-07）`、背景（3.9 EOL / mypy 弃用 / 声明-矩阵不一致）、决策（>=3.10 + F541/E741）、影响（安装边界、门禁、修复量）、**替代方案**（保持 3.9 / 升 3.11 / 降级 mypy，均被拒）、回滚（revert 配置与 select，版本回退）。
- `DECISIONS.md` L64 占用表 `ADR-061` 行改为已占用。

### 3.5 测试与文档同步（D5）

- `tests/test_p042b_ci_adapters.py`：
  - `test_09_ruff_config`：`target-version == "py310"`；`select == ["E9","F63","F7","F82","F541","E741"]`。
  - `test_10_mypy_config`：`python_version == "3.10"`；`assertEqual(len(overrides), 4)`；`# TD-TYPE-` 计数 = 4。
  - `test_16_version_3150_eight_anchors`（方法名保留历史）：8 条锚点字面量 + L168 的 P-042a 守卫断言（共 9 处）→ `3.16.0` / `3\\.16\\.0`。
- `tests/test_p042a_types_config_cleanup.py`：`test_11` 的 6 条版本正则 + L252/L253 的 README/CHANGELOG 块断言共 8 处 → 3.16.0（方法名保留历史）。
- 新增 `tests/test_p042c_static_gate_tightening.py`（12 例，见 §5）。
- `MYPY_BASELINE.md` §4 追加 F-3 关闭记录；§1 台账中 TD-TYPE-04/06 行标注「已移除（P-042c，2026-12-07）」，历史基线数保留。
- `docs/DEV_PROGRESS.md`：§2 注记 + §5 版本行。

## 4. 变更清单（实施落点）

| # | 文件 | 变更 |
|---|---|---|
| I-1 | `pyproject.toml` | requires-python、classifier、ruff target、mypy target、ruff select |
| I-2 | F541 303（自动） | 跨 tests/scripts/notebooks/ROOT/adapters/backtest |
| I-3 | E741 12（手工） | 8 个文件逐点重命名 |
| I-4 | 11 个 F-2 源文件 | 35 注解 + 12 断言（§3.3 表） |
| I-5 | `threat_assessor.py` | 返回注解 `Dict[str, Any]`（D-042c-1） |
| I-6 | 2 个既有测试文件 | test_p042b test_09/10/16、test_p042a test_11 |
| I-7 | 新增测试文件 | `tests/test_p042c_static_gate_tightening.py` |
| I-8 | 版本 10 锚点 | 3.16.0 |
| I-9 | `DECISIONS.md` | ADR-061 + 占用表 |
| I-10 | 发布/台账文档 | README / CHANGELOG / DEV_PROGRESS / MYPY_BASELINE / PROGRESS |

## 5. 测试计划（T042c-1~12）

| # | 测试 | 断言 | 初始态 |
|---|---|---|---|
| T042c-1 | 元数据版本对齐 | `requires-python == ">=3.10"`；classifiers 无 3.9、含 3.10；ruff target `py310`；mypy target `3.10` | 红 |
| T042c-2 | ruff 阻塞集 | select 精确等于 6 规则列表 | 红 |
| T042c-3 | mypy 白名单 | override == 4；TD-TYPE-04/06 不存在；01/02/03/05 存在 | 红 |
| T042c-4 | F541 全仓扫描 | AST 遍历 `JoinedStr`（**跳过 `FormattedValue.format_spec`**），无 `FormattedValue` 即失败（排除 `out/.git/__pycache__`） | 红（AST 302 / ruff 303） |
| T042c-5 | 注解冒烟 | `inspect.signature` 抽查 7 处参数为 Optional（symmetric/ridge/pca/gram_schmidt/factor_health/diagnostic_orchestrator/config_manager） | 红 |
| T042c-6 | logger 守卫 | `FactorNeutralizerLogger` 构造后 `logger is not None`，`info()` 可用 | 绿（守护） |
| T042c-7 | classifier 守卫 | 合成 (60, 12) 面板（N≥10 方可 eligible）`StatisticalClassifier.classify` 返回 `static/dynamic/mixed` | 绿（守护） |
| T042c-8 | rolling 守卫 | `RollingOrthogonalizer(min_obs=2).fit_transform((5,10,2))` 正常返回 | 绿（守护） |
| T042c-9 | 版本锚点 | 10 处均为 3.16.0 | 红 |
| T042c-10 | ADR-061 | ADR 正文存在；占用表 L64 已登记 | 红 |
| T042c-11 | 发布文档 | README `### v3.16.0`、CHANGELOG `## v3.16.0` | 红 |
| T042c-12 | 台账回填 | MYPY_BASELINE 含「P-042c」与「F-3 关闭」注记 | 红 |

- **预算**：红 9 + 守护 3 = **12**；全量目标 **2500 + 12 = 2512**（既有测试只改断言，不增删用例）。
- **F-2 清零的机械验证**（非单测，Step 9 证据）：关闭 TD-TYPE-04/06 的临时配置跑 5 子树 → `Success`；`pyproject` 全量 mypy → 167 files exit 0。
- **ruff 门禁验证**：`ruff check .`（新 select）exit 0。
- **性能基线（P-042b 实测）**：ruff 全仓 1.09 s / mypy 167 files 2.45 s；本批新 select 与 4 override 下不预期劣化（P-01/P-02）。

## 6. 不变式（INV）

| # | 不变式 | 验证 |
|---|---|---|
| INV-1 | 默认数值路径与工件 SHA 逐位不变 | 定向回归 + 全量回归 |
| INV-2 | 公开函数/方法签名（参数名、默认值、顺序）不变 | AST/签名抽查 + git diff 语义核对 |
| INV-3 | 零新增运行时依赖；`requirements*.{in,lock}` 不改 | `git diff` |
| INV-4 | CI 矩阵、test job 安装链、lint job 命令不变 | `git diff` ci.yml |
| INV-5 | mypy 白名单恰 4 条（TD-TYPE-01/02/03/05），总数 ≤400 | 配置测试 + 台账 |
| INV-6 | ruff 新 select 下全仓 exit 0 | `ruff check .` |
| INV-7 | 47 条修复无默认路径行为变更 | 回归 + 逐条分类表 |
| INV-8 | 版本 3.16.0 覆盖 10 个 pin 点 | T042c-9 |
| INV-9 | ADR-061 占用且编号无冲突 | T042c-10 |
| INV-10 | 测试入口统一 `python -m pytest` | 执行命令 |

## 7. 回退点

| 面 | 回退动作 |
|---|---|
| F-3 | 恢复 pyproject 四处为 3.9/py39；版本与文档回退 |
| F-1 | `select` 回到 4 规则；revert 315 处修复（F541 为机械 diff，E741 为局部重命名） |
| F-2 | 重新加入 TD-TYPE-04/06 两条 override；revert 注解/断言（运行行为不变） |
| 版本/ADR | 版本锚点回 3.15.0；ADR-061 标撤回 |
| 无数据迁移 | 无缓存键/数据格式变更 |

## 8. 被拒方案

| 方案 | 拒绝理由 |
|---|---|
| 保持 `>=3.9`、仅工具改 3.10 | 声明与实测继续不一致；3.9 EOL；用户已裁决提升 |
| 直接提升到 `>=3.11` | 需同步移除 CI 矩阵/tox 的 3.10，超出本批范围；登记 U-5 |
| 降级 mypy 到 1.19 以保留目标 3.9 | 工具回退 + EOL 负担；1.14.1 已有崩溃史 |
| ruff 只扩核心包 + per-file-ignores | 门禁口径分裂；tests 占 F541 87% |
| 纳入 E722/F841/F401/E402 | 564 条且涉及异常/副作用/再导出语义，非本批「低风险」 |
| 47 条用 per-file `# type: ignore` | 隐藏债务，白名单失去收敛意义 |
| Optional 收窄用 `cast` | 无运行时校验；断言能保留不变量可证伪性 |

## 9. 风险

| 风险 | 缓解 |
|---|---|
| 303 条 F541 大 diff 冲淡审查 | 按目录分批执行与核对；`git diff` 仅去 `f` 前缀；定向测试 |
| E741 重命名触及测试/局部语义 | 逐文件 grep 复核；只改变量名，不改字符串/属性名 |
| 断言改变边缘路径异常类 | D4 披露；仅在既有不变量处断言 |
| `requires-python` 提升影响 3.9 用户 | CHANGELOG/README 明示 breaking；minor + ADR |
| 3.10 已 EOL | U-5 触发项：用户要求或 CI 无法安装时升 3.11 |
| 版本 pin 遗漏 | 10 处清单 + T042c-9 机械断言 |

## 10. 验收映射（RESEARCH → 本设计）

| RESEARCH 发现 | 设计落点 | 验收 |
|---|---|---|
| F-1 门禁基线 / ruff 879 条（D2） | §3.2 | INV-6 / F-07~F-13 |
| F-2 mypy 47 条（D3/D4） | §3.3 | F-14~F-22 |
| F-3 Python 下限（D1） | §3.1 | F-01~F-06 |
| F-4 测试 pin | §3.5 | F-23 / C-3 |
| F-5 影响面零变更 | §6/§7 | N-01~N-04、K-01~K-04 |
| F-6 版本/ADR（D6） | §3.4 | F-23~F-25 |

## 11. 未决项处置

| RESEARCH U | 处置 | 状态 |
|---|---|---|
| U-1 Python 下限 | D1：`>=3.10`（用户裁决） | 关闭 |
| U-2 ruff 规则集 | D2：`F541 + E741`（用户裁决） | 关闭 |
| U-3 F-2 收窄方式 | D3/D4：35 注解 + 12 断言；rolling 边界断言 | 关闭 |
| U-4 版本/ADR | D6：3.16.0 + ADR-061 | 关闭 |
| U-5 3.10 EOL 后续 | 保留：触发=用户要求或 CI 无法安装 3.10 | 开放（带触发） |

### 11.1 Step 3 自查记录

**方式**：主代理自查（单视角）。**PASS_WITH_NOTES（5×P3）**：

| 编号 | 等级 | 内容 | 处置 |
|---|---|---|---|
| N-1 | P3 | T042c-4 自建 AST F541 检查与 ruff 语义重复，仅覆盖单规则 | 保留：作为无 ruff 环境下的回归网；E741 仍由 CI ruff 承载 |
| N-2 | P3 | rolling `min_obs<=0` 边界由 `AttributeError` 变 `AssertionError` | 披露，不改运行时支持范围 |
| N-3 | P3 | 3.10 已于 2026-10-01 EOL | 登记 U-5 触发项 |
| N-4 | P3 | 版本 pin 为 10 处而非历史「八锚点」 | 以 T042c-9 机械断言覆盖 |
| N-5 | P3 | D-042c-1 修改 `threat_assessor.assess` 返回注解，超出 47 条错误文件清单 | 已登记派生需求，运行值不变 |

## 12. Step 4 独立复核（2026-12-07）

**方式**：独立只读子代理（general-purpose，未参与撰写）执行 A-F 机械核验：F-3 落点、F-1 数字与 E741 清单、F-2 逐文件映射与修复可行性、预算自洽、版本/ADR 锚点、拒绝方案与回退覆盖；复核者未改写任何文件。

**核验读数（全部吻合）**：

| 项 | 读数 |
|---|---|
| F-3 四处现值 | pyproject L10/L18/L86/L94 与 §3.1 逐字一致；两测试文件 pin 属实 ✓ |
| F-1 工件 | safe / all diff 均 2452 行、236 hunk、303 errors；E741 12 处与工件一一对应 ✓ |
| F-2 映射 | 47 条按文件 9/5/5/8/5/3/1/2/5/3/1 全等；`_majority_vote` 必返回 str；`assess` 返回含 dict/list/str/bool（D-042c-1 必要）；rotation 分支守卫成立；ridge/symmetric 确缺 Optional 导入 ✓ |
| 预算 | 35+12=47 与 29/9/4/2/2/1 自洽；12=9+3、2512=2500+12 ✓ |
| 版本/ADR | 10 个 pin 点均存在且当前 3.15.0；ADR-061 未占用 ✓ |

**发现与修复**：

| 编号 | 等级 | 内容 | 处置 |
|---|---|---|---|
| S4-1 | P2 | `test_p042b_ci_adapters.py` 实有 9 处 `3.15.0`（8 锚点 + L168 的 P-042a 守卫断言），原清单只写 8 条 | §3.4 #9 / §3.5 已补 L168；T042c-9 覆盖 10 个 pin 点 |
| S4-2 | P3 | T042c-7 用 (60,3) 会因 N<10 判 ineligible，`vote_label` 断言分支不可达 | 改为 (60,12) |
| S4-3 | P3 | 「safe/unsafe diff 完全一致」措辞过强（SHA 不同，仅修复集合一致） | 改为「修复集合完全一致」 |
| S4-4 | P3 | ADR-061 要点缺状态行，且小节名与 ADR-060「替代方案」不一致 | 已补状态行并统一小节名 |

**判定 PASS_WITH_FIXES（0×P1/1×P2/3×P3，就地修复）→ DESIGN v1.1 verified，可进 Step 5。**

> v1.2（2026-12-07，Step 6 回填）：据 S6-1/S6-4 订正 §5 T042c-4（跳过 `format_spec`）与 §3.5 测试方法名；D1-D7 与验收口径不变。
