# 验收：消融真实工件可复现性（P-053）

---
id: p053-ablation-artifact-repro-CHECKLIST
type: checklist
version: 1.5
status: accepted
date: 2026-12-15
depends: [p053-ablation-artifact-repro-IMPLEMENTATION]
---

> **基于实施**：[IMPLEMENTATION.md](./IMPLEMENTATION.md) v1.4；**基于设计**：[DESIGN.md](./DESIGN.md) v1.5
> **档位**：T1（`scripts/` + `tests/`）；**版本**：不升（3.18.2）
> **结论**：T053-1~10 全绿（复审后复跑 10 passed，27.06 s）；定向回归 **219 passed**（复审后复跑 58.85 s）；全量 **2664 passed / 36 skipped / 0 failed**（1107.72 s）；冒烟 exit 0 且合成工件逐字节不变；真实脚本负例 exit 2；Step 10 独立审计 **PASS_WITH_FIXES**（0×P1 / 2×P2 / 6×P3 已处置，§7）；独立复审 **PASS_WITH_FIXES**（0×P1 / 2×P2 / 5×P3 已处置，§7.1）。

---

## 1. 用例验收（T053-1~10）

| ID | 用例 | 落点 | 结果 |
|---|---|---|---|
| T053-1 | 真实脚本路径常量与下标关系 | `TestScriptPaths::test_real_constants` | ✅ |
| T053-2 | 真实脚本干净环境可加载 | `TestScriptPaths::test_real_loads_in_clean_env` | ✅ |
| T053-3 | 合成脚本路径常量与下标关系 | `TestScriptPaths::test_synth_constants` | ✅ |
| T053-4 | `_load_pickle_checked` 正常往返 | `TestPickleGuard::test_normal_pickle_roundtrip` | ✅ |
| T053-5 | 不可读 → exit 2 + 指引 | `TestPickleGuard::test_unreadable_pickle_exits_2` | ✅ |
| T053-6 | 缺失 → exit 2 + 指引 | `TestPickleGuard::test_missing_pickle_exits_2` | ✅ |
| T053-7 | 输出目录常量与实际接线 | `test_output_dir_constant` | ✅ |
| T053-8 | 误生成工件已删（工作区 + 索引） | `test_stray_artifact_removed` | ✅ |
| T053-9 | P-052 L-3/L-6 状态（L-6 已由 P-054 关闭；真实工件已重跑刷新） | `test_p052_legacy_states` | ✅（P-054 后断言更新为 L-6 已关闭） |
| T053-10 | 版本/缓存零变更（守护） | `test_version_and_cache_untouched` | ✅ |

**计数**：`tests/test_p053_ablation_artifact_repro.py` **10 passed**（23.99 s；复审后复跑 27.06 s）。

---

## 2. 不变式核验（INV-1~6）

| # | 判据 | 证据 | 结果 |
|---|---|---|---|
| INV-1 | 干净环境（无 `PYTHONPATH`、任意 cwd）两脚本均可 import `factor_pipeline` | T053-1/2/3 子进程（父目录下标 < 包目录下标） | ✅ |
| INV-2 | 真实脚本输出固定 `<repo>/notebooks/`；`scripts/notebooks/ablation_real_results.json` 文件不存在 | T053-7 源码 + 常量；T053-8 工作区 + `git ls-files` | ✅ |
| INV-3 | turnover 缺失/不可读 → exit 2；源码无降级分支 | T053-5/6；T053-5 源码断言 `turnover_raw = _load_pickle_checked(` | ✅ |
| INV-4 | 正常 pickle 读取与旧实现逐位一致 | T053-4（同一 `pd.read_pickle`，零变换） | ✅ |
| INV-5 | `backtest/`、`factor_pipeline/`、缓存键、版本锚点零变更；零新增依赖 | T053-10 + `git diff --stat`（Step 10 取证） | ✅ |
| INV-6 | P-052 L-3 已关闭；L-6 当时为 blocked + trigger（P-053 时点）；真实工件 6 处 NaN 未改写（P-053 时点） | T053-9 + `git diff -- notebooks/ablation_real_results.json` 为空；**后续**：L-6 已由 P-054 关闭；真实工件已重跑刷新（见 P-054 CHECKLIST） | ✅（历史口径保留） |

---

## 3. 回归矩阵

| 命令 | 结果 |
|---|---|
| `python -m pytest tests/test_p053_ablation_artifact_repro.py -q` | **10 passed**（23.99 s；复审后复跑 27.06 s） |
| 定向组合（P-053 + P-052 + P-051 + ablation runner + decoupler + 版本守卫 5 文件） | **219 passed**（44.74 s；复审后复跑 58.85 s） |
| `python -m pytest tests/test_p042a_types_config_cleanup.py tests/test_p042b_ci_adapters.py tests/test_p042c_static_gate_tightening.py tests/test_p042d_ruff_wide_rules.py tests/test_fix3_version_unification.py -q`（版本守卫） | 含于上述 219（59 passed） |
| `python scripts/run_ablation.py`（冒烟） | exit 0；`git diff -- notebooks/ablation_results.json` 为空（逐字节复现） |
| `python scripts/run_ablation_real.py`（负例） | exit 2；输出「读取失败 / 若由更高版本 pandas 写出（疑似 pandas>=3）/ convert_legacy_pickles.py / 不会静默跳过」（**P-053 时点**；P-054 后默认路径读取 `_converted` parquet，真实脚本改 exit 0；负例分支由 T053-5/6 与 P-054 T054-3/10 覆盖） |
| 全量复跑说明 | 全量 2664/36/0 运行于报错文案调整前；文案仅在异常分支（由 T053-5 与负例覆盖），复审后已复跑 P-053 10 例 + 定向 219 例全绿 |
| `ruff check .` | **未执行**：本机 `No module named ruff`；由 CI（P-042b~d 门禁）承载 |
| `python -m pytest tests -q`（全量） | **2664 passed / 36 skipped / 0 failed**（1107.72 s） |

### 3.1 红阶段记录

- 改动前：**9 failed / 1 passed**——T053-1/4/5/6/7 红（常量/helper 缺失）、T053-3 红（`_REPO_PARENT` 缺失 → AttributeError，加载本身成功）、T053-2 红（`ModuleNotFoundError`）、T053-8 红（文件存在且被跟踪）、T053-9 红（文档未更新）；T053-10 绿（守护）。
- 绿阶段：**10 passed**；定向 219 passed；冒烟 exit 0 且合成工件逐字节不变；真实脚本负例 exit 2。

---

## 4. 版本/缓存

| 项 | 值 |
|---|---|
| 包版本 | 3.18.2（**不变**） |
| 缓存键 | `v2.4.0-cache`（**不变**） |
| 版本锚点文件（`pyproject.toml` / `__init__.py` / `config_v2.py` / `reporting.py` / `README.md` / `CHANGELOG.md` / `tests/test_fix3_version_unification.py` / `tests/test_backtest/verify_fix3_manual.py`）+ 4 守卫（`test_p042a~d`）+ P-051/P-052 `TestVersionAnchor` | 均不改 |
| CHANGELOG / ADR | 不新增（脚本-only，沿用 P-049 先例） |

---

## 5. 回退

1. `git checkout -- scripts/run_ablation.py scripts/run_ablation_real.py scripts/notebooks/ablation_real_results.json notebooks/ablation_results.json notebooks/ablation_real_results.json spec/p052-rho-step-multifactor/CHECKLIST.md docs/PROGRESS.md docs/PROJECT_STATUS.md`；删除 `tests/test_p053_ablation_artifact_repro.py` 与 `spec/p053-ablation-artifact-repro/`。根 `notebooks/*.json` **仅手工重跑后需要回退**（正常运行会覆盖 tracked 工件）。
2. `scripts/notebooks/` 随 `git checkout` 恢复文件即恢复目录；删除文件后本地空目录可 `rmdir`（git 不跟踪空目录，不作断言）。
3. 无版本锚点、缓存键、数据文件、SHA 工件变更。

---

## 6. 遗留与偏离

| # | 项 | 处置 |
|---|---|---|
| L-1 | 真实工件本批不重跑（数据侧 pickle 不兼容；既有 `convert_legacy_pickles.py` 产物未切换读取） | **已关闭**（P-054）：`run_ablation_real.py` 优先读取 `_converted/price_volume_factors/UTR_turnover.parquet` 并重跑真实工件；P-052 L-6 同步关闭 |
| L-2 | 其余 3 个 UTR 读取入口（`verify_layer3_real.py` / `test_more_factors.py` / `p030_ipca_bayes_research.py`）未改 | **已关闭**（P-054）：`verify_layer3_real.py` / `test_more_factors.py` 同构接入 `_converted` parquet 优先 + pkl 回退；`p030_ipca_bayes_research.py` 已 `_converted` 默认 + parquet 优先，零改动 |
| L-3 | 真实脚本 docstring 参数（504/Top300）与常量（252/100）不一致 | **已关闭**（P-054）：docstring 订正为 252 个交易日 (~1年) / Top100 市值股票，与常量一致 |
| L-4 | `scripts/` 非包，无法 `python -m` | 已否决 `-m`；用例走 importlib（保留） |
| L-5 | 脚本收尾打印硬编码 `notebooks/ablation_real_results.json`，与 `_OUT_DIR` 无绑定（审计 P3-6） | **已关闭**（P-054）：收尾 `Saved:` 打印改用 `os.path.join(out_dir, ...)`，与 `_OUT_DIR` 绑定 |
| 偏离-1 | 本批不升版本（T1 但脚本-only） | 依据 U-3=A 与 P-049 先例；不影响包行为 |
| R-6 | D2 使「合成 vs 真实」对比分支由死代码转活，会读取根 `notebooks/ablation_results.json`（只读、不落盘） | 由 `PYTHONIOENCODING`/schema 由 P-052 保证；冒烟行核对输出；不改分支逻辑 |

---

## 7. Step 10 独立审计

| 项 | 结果 |
|---|---|
| 审计方式 | 独立只读子代理（general-purpose）：仅 Read/Grep/Glob + 只读 git（`status` / `diff` / `diff --cached` / `ls-files`）；不修改文件、不运行 pytest/python |
| 发现 | **0×P1**；**2×P2 已处置**：P2-1 CHECKLIST 头部上游版本引用过期（IMPLEMENTATION v1.1 / DESIGN v1.2 → v1.3 / v1.4，并补 §8 v1.2）；P2-2「turnover 走 helper」源码断言在 DESIGN/IMPLEMENTATION 记为 T053-10、代码实际在 T053-5（已把文档归属改为 T053-5，与代码/INV-3 证据一致）。**6×P3**：P3-1 落点行号（I-3 → L109、I-5 → L274）与 P3-7 行号引用（RESEARCH L309、DESIGN L312-L331）已订正；P3-2 源串断言格式敏感、P3-3 T053-8 依赖 git、P3-5 T053-2 未锚定模块来源——评估为可接受不修（当前逐字匹配已被全量回归证实、CI 含 git、F-2 已实测反证）；P3-4 `except Exception` 把 MemoryError/OSError 也归因 pandas 版本——仅文案误诊、不影响退出码与降级行为，不修；P3-6 收尾打印与 `_OUT_DIR` 未绑定——登记 L-5 |
| 总评 | **PASS_WITH_FIXES**：D1~D5、INV-1~6、T053-1~10 全部实证通过；生产代码 `backtest/` / `factor_pipeline/` 零改动，版本 3.18.2 与缓存键 `v2.4.0-cache` 零变更；无 P1 |
| 复核要点 | D1 路径下标；D2 `_OUT_DIR` 与删除；D3 两分支 exit 2；D4 文案；D5 文档状态；INV-1~6；生产零变更 |

### 7.1 独立复审（全新视角只读子代理）

| 项 | 结果 |
|---|---|
| 审计方式 | 独立只读子代理（general-purpose），不沿用 §7 结论；仅 Read/Grep/Glob + 只读 git；不修改文件、不运行 pytest/python |
| 发现 | **0×P1**；**2×P2 已处置**：P2-1 调研/报错指引漏掉仓库既有 `scripts/convert_legacy_pickles.py`（`d8003a6`，2026-11-16）与 `E:\Ashare_data\_converted\price_volume_factors\UTR_turnover.parquet`（manifest `written`，72×5659）——RESEARCH 补 F-11、订正 RQ-3 前提/方案 C/D 理由/结论与 L-6 trigger；报错文案软化诊断并指向 convert 脚本；T053-5 增 `convert_legacy_pickles.py` 断言；P2-2 规格称 PROGRESS P-052 行补遗留指针但未落实——已在 P-052 行补「L-6 已由 P-053 转 blocked（trigger 见 P-052 CHECKLIST L-6）」。**5×P3 已处置**：P3-1 测试头引用 DESIGN v1.3 → v1.5；P3-2 DESIGN §3.1 收窄「父目录下标更小」为干净环境并说明预置父目录分支；P3-3 F-9/I-1/I-6 行号订正；P3-4 P-052 L-3 文案改「P-052 2654 / P-053 2664」；P3-5 不可读诊断措辞弱化并给出 convert 脚本路径 |
| 总评 | **PASS_WITH_FIXES**：核心实现与范围控制正确（D1~D5、INV-1~6、T053-1~10 通过）；2×P2 属文档/指引层，已按用户裁决「只修文档与报错指引」处置，未扩大范围切换数据源；复审后 P-053 10 passed（27.06 s）、定向 219 passed（58.85 s）、负例 exit 2 文案含 convert 指引 |
| 复核要点 | F-11 与既有转换方案一致；L-6 blocked 口径（本批范围选择）；PROGRESS P-052 指针落实；报错文案断言 |

---

## 8. 变更记录

| 版本 | 日期 | 变更 |
|---|---|---|
| 1.0 | 2026-12-15 | Step 7 初稿：T053-1~10、INV-1~6、回归矩阵、版本/缓存、回退、遗留、审计位 |
| 1.1 | 2026-12-15 | **Step 8 独立复核 PASS_WITH_FIXES（0×P1/3×P2/8×P3）处置**：补版本守卫/冒烟/ruff 三行；INV-3/5/6 标取证方式；T053-3 红因拆出；版本锚点改文件清单；空目录与根 JSON 回退说明；新增 R-6 披露 |
| 1.2 | 2026-12-15 | **Step 10 独立审计 PASS_WITH_FIXES（0×P1/2×P2/6×P3）回填**：§7 审计表填实；P2-1 上游版本引用改 IMPLEMENTATION v1.3 / DESIGN v1.4；P2-2 断言归属统一为 T053-5；新增 L-5（收尾打印与 `_OUT_DIR` 未绑定）；status → accepted |
| 1.3 | 2026-12-15 | **独立复审 PASS_WITH_FIXES（0×P1/2×P2/5×P3）处置**：新增 §7.1；P2-1 补 F-11 与 convert 脚本指引（RESEARCH v1.3 / DESIGN v1.5 / IMPLEMENTATION v1.4）；P2-2 PROGRESS P-052 指针落实；L-1 文案更新；复跑 P-053 10 passed + 定向 219 passed |
| 1.4 | 2026-12-15 | **P-054 收口遗留**：L-1/L-2/L-3/L-5 标已关闭（P-054），L-4 保留；L30/L46 加注「L-6 已由 P-054 关闭；真实工件已重跑刷新」；T053-9 同步断言 L-6 已关闭 |
| 1.5 | 2026-12-15 | **Step 10 审计 P3-1 处置**：§3 `run_ablation_real.py` 负例行补充「P-053 时点」注记与新默认行为/覆盖说明，避免与时点后 exit 0 冲突 |
