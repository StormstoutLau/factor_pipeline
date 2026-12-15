# 调研：消融真实工件可复现性（P-053）

---
id: p053-ablation-artifact-repro-RESEARCH
type: research
version: 1.3
status: verified
date: 2026-12-15
depends: []
upstream: [p052-rho-step-multifactor-CHECKLIST]
---

> **Feature**：让两个消融脚本「直接可运行」，并对真实数据侧不可读的 pickle 给出可操作失败；同步关闭 P-052 L-3、把 L-6 转 blocked。
> **承接**：[P-052 CHECKLIST](../p052-rho-step-multifactor/CHECKLIST.md#L114-L127) L-3 / L-6（v1.1）
> **档位**：T1（改动 `scripts/` + `tests/` → Layer-1，`spec/SPEC_PROCESS.md` §批次档位判档规则 1）
> **约束**：不升版本（U-3=A）；不改 `backtest/` 生产代码、不改数据文件、不改缓存键；零新增依赖

---

## 1. 研究问题

| # | 问题 |
|---|---|
| RQ-1 | `scripts/run_ablation_real.py` 为何无法直接运行？根因是路径还是环境？ |
| RQ-2 | `UTR_turnover.pkl` / `UTR_turnover_new.pkl` 为何在当前环境不可读？是文件损坏还是版本不兼容？ |
| RQ-3 | 在「本批不切换数据源、不重跑真实工件」的前提下，脚本应以何种形态失败/降级，才能既不静默改变因子集、又不阻塞可复现性修复？ |
| RQ-4 | P-052 L-3（`null` 消费方）是否真的有风险，能否关闭？ |

---

## 2. 内部事实（T1：仓内文件 + 命令输出）

| # | 事实 | 证据 |
|---|---|---|
| F-1 | `run_ablation_real.py` 把 `_PROJECT` 设为**脚本目录** `scripts/`，随后 `from factor_pipeline...` 必然失败 | `scripts/run_ablation_real.py` L26-L29：`_PROJECT = os.path.dirname(os.path.abspath(__file__))` / `sys.path.insert(0, _PROJECT)` / `from factor_pipeline.pipelines_v2 import PipelineV2Config` |
| F-2 | 实测：直接运行 → `ModuleNotFoundError: No module named 'factor_pipeline'`；仅当外部提供 `PYTHONPATH=F:\Coding` 才进入数据加载阶段 | 2026-12-15 本机命令输出（两次运行） |
| F-3 | 合成脚本同样只插入了**包目录** `F:\Coding\factor_pipeline`，它能跑通是因为 L17 `from tests.test_pipelines_v2 import TestDataGenerator` 触发了该文件的路径副作用（插入 `F:\Coding`） | `scripts/run_ablation.py` L13-L21；`tests/test_pipelines_v2.py` L18-L21：`_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))` |
| F-4 | 环境与锁一致：`pandas==2.2.3`（`requirements.lock` L704），`python 3.13`；`stock_return.pkl` 可正常读取（1475×5688） | `python -c "import pandas; print(pandas.__version__)"`；`requirements.lock` L704 |
| F-5 | `UTR_turnover.pkl` 与 `UTR_turnover_new.pkl`（各约 3.6 MB）**均**读取失败：`TypeError: issubclass() arg 1 must be a class`（pandas 兼容层 unpickle 阶段）；非文件缺失。只读探针进一步定位：pickle 内 `REDUCE` 调用 `StringDtype('pyarrow', nan)`，本机 pandas 2.2.3 的 `StringDtype.__init__` 仅接受 `(storage=None)` → 先报 `takes from 1 to 2 positional arguments but 3 were given`，再由 `pandas/compat/pickle_compat.py:55` 兜底为 `issubclass()`；写出侧疑似 pandas≥3（其 `StringDtype` 接受 `storage, na_value` 两参） | 2026-12-15 本机 `pd.read_pickle` 两文件实测 + pickle 探针；异常栈见 2026-12-15 真实脚本运行日志 |
| F-6 | 真实工件 `notebooks/ablation_real_results.json`（`1f03fa5`，2026-07-10）无 `rho_step_by_config`，含 6 处 `"p_value_hac": NaN`（L28/38/48/58/68/78）；合成工件 `notebooks/ablation_results.json` 已于 P-052 重跑（`60424af`，2026-12-15）并含 `rho_step_by_config`；另有路径 bug 误生成的 tracked 副本 `scripts/notebooks/ablation_real_results.json`（`d28082a`，2026-07-11，5 键旧口径，无任何代码/文档消费） | `git log -1 -- <path>`；`git ls-files scripts/notebooks`；文件检索 |
| F-7 | `demo_v3_1_0.py` Cell 11 只读 `b3_baseline` / `l1_contributions`，不读 `rho_step` / `rho_step_by_factor`；`tests/test_demo_notebook.py` L235-L249 只断言 3 键 + 模块数 ≥4 | `notebooks/demo_v3_1_0.py` L637-L654；`tests/test_demo_notebook.py` L235-L249；全量 2654 通过（**引自 P-052 CHECKLIST L155，本批未复跑**） |
| F-8 | 数据侧：`market_value.csv` 末日 2026-01-23（收益到 2026-01-30），与 P-026 同源；本批不处理 | 2026-12-15 读取 `E:\Ashare_data\market_data\market_value.csv` |
| F-9 | 真实脚本实际参数为 `N_PERIODS=252` / `TOP_N=100`（L40-L41），与 docstring L17「504 个交易日 (~2 年), Top300」不一致；既有真实工件 `data_info` 为 231 期 × 94 股 | `scripts/run_ablation_real.py` L17 / L40-L41；`notebooks/ablation_real_results.json` `data_info` |
| F-10 | 除两个消融脚本外，仍有 3 个入口直接读 `UTR_turnover.pkl`：`scripts/verify_layer3_real.py:28`、`scripts/test_more_factors.py:65`、`scripts/p030_ipca_bayes_research.py:39/65`（同受本数据缺口影响，本批不处理） | 各文件行号（Grep） |
| F-11 | 仓库已有 `scripts/convert_legacy_pickles.py`（commit `d8003a6`，2026-11-16）以 `_CompatUnpickler` shim 处理同一 `StringDtype` 反序列化问题，默认把 6 个 legacy pickle 转成 `E:\Ashare_data\_converted\...\*.parquet`（`--format pickle` 可输出兼容 pickle）；`_converted/manifest.json` 显示 `UTR_turnover.pkl` 已 `written`（72×5659，nan_ratio 0.0）；此前研究已记录 6/6 转换成功 | `scripts/convert_legacy_pickles.py` L4-L16 / L38-L58 / L95-L137；`E:\Ashare_data\_converted\manifest.json`；`docs/research/RESEARCH_MULTIFACTOR_MULTIYEAR.md` L27-L28 |

---

## 3. 外部来源

| # | 来源 | Layer | 日期 | 版本 | 关键结论 |
|---|---|---|---|---|---|
| S1 | [Python 3 · The Module Search Path](https://docs.python.org/3/tutorial/modules.html#the-module-search-path) | T1（官方文档） | 读取 2026-12-15 | Python 3 文档 | `sys.path` 初始化首项是**输入脚本所在目录**（无脚本时为当前目录）；脚本要 import 上级包必须自行插入父目录 |
| S2 | [pandas.read_pickle](https://pandas.pydata.org/docs/reference/api/pandas.read_pickle.html) | T1（官方文档） | 读取 2026-12-15 | 文档页对应 pandas 3.1.2 | Notes 原文：「read_pickle is only guaranteed to be backwards compatible with pickles created by the current or previous major version of pandas, provided the object was serialized with to_pickle. For example, in pandas 3.x.y, the earliest supported pickle would be from 2.0.0.」→ **「旧版读新版不保证」为本文件由原文方向反向推论**，非原文直述 |
| S3 | [pickle — Python object serialization](https://docs.python.org/3/library/pickle.html) | T1（官方文档，**旁证**） | 读取 2026-12-15 | Python 3 文档 | 「The higher the protocol used, the more recent the version of Python needed to read the pickle produced」→ 说明跨版本读取有硬约束；本批失败点在 dtype 构造而非协议本身，故仅作旁证、不单独承担结论 |
| S4 | 同上「Notes」段落 | T1（同源复述，**不计独立来源**） | 2026-12-15 | — | 本条仅为 S2 的同源复述；本批独立来源为 S1/S2/S3 三条（S2 直接支撑、S3 旁证） |

> 降级链：无（三个通道均直达官方文档）。pandas IO user guide 页面抓取返回空 → 改用 API 页（S2），属**页面级降级**、来源层级仍为 T1。

---

## 4. 影响面

| 面 | 影响 |
|---|---|
| 运行时 | 仅 `scripts/run_ablation.py` / `scripts/run_ablation_real.py` 的**入口路径**、**输出目录**与**错误处理**；`backtest/` 与 `factor_pipeline/` 生产代码零改动。修正后真实脚本输出改到仓库根 `notebooks/`（与 L309 打印一致），并删除路径 bug 误生成的 `scripts/notebooks/ablation_real_results.json`（无消费者） |
| 公开接口 | 无（脚本非包 API）；`DATA_ROOT` 常量不变。真实参数仍为 `252×100`（docstring 的 504/Top300 属过期描述，本批仅登记、不改运行口径） |
| 真值源 | `notebooks/*.json` 属诊断工件，不是真值源；真实工件本批仍不重跑 |
| 门禁/CI | 无新增门禁；新增测试进入既有 pytest 集合 |
| 版本/缓存 | 不升版本（U-3=A）；缓存键、`CODE_VERSION` 不变 |
| 依赖 | 零新增 |

> 同缺口披露：`scripts/verify_layer3_real.py` / `scripts/test_more_factors.py` / `scripts/p030_ipca_bayes_research.py` 同样直接读 `UTR_turnover.pkl`（F-10），本批**不处理**；修 `sys.path` 不会改变它们的行为。

---

## 5. 方案

| 方案 | 内容 | 评价 |
|---|---|---|
| **A（采纳）** | 两脚本统一：`sys.path` 显式插入仓库父目录（`F:\Coding`）与包目录（供 `tests` import）；真实脚本输出目录改到仓库根 `notebooks/`；`UTR_turnover.pkl` 读取前置 try/except，失败输出「写出侧疑似 pandas≥3 / 当前 2.2.3 无法读取 / 可用 `scripts/convert_legacy_pickles.py` 或重导出」并 `sys.exit(2)` | 修根因、失败可操作、不改变因子集；改动集中 2 文件 + 删除 1 个误生成工件 |
| B | 仅修真实脚本；turnover 失败时降级为 momentum/volatility 两因子继续 | 拒绝：静默改变消融因子集，工件口径不可比；且合成脚本仍依赖路径副作用 |
| C | 增加 `--turnover-path` / 环境变量替代入口 | 拒绝：本批不引入新配置面；既有转换脚本与已转换 parquet 已存在（F-11），是否切换读取归 L-6 trigger 后续批次评估 |
| D | 在消融脚本内自定义 `Unpickler` 兼容 pandas 3.x `StringDtype` | 拒绝：仓库已有专用转换脚本 `convert_legacy_pickles.py`（F-11），兼容处理应外置到数据侧；在脚本内重复 shim 增加维护面，且本批不切换数据源 |

---

## 6. 未决与裁决

| # | 问题 | 选项 | 裁决 |
|---|---|---|---|
| U-1 | 路径修复范围 | A 两脚本都修 / B 只修真实脚本 | **A**（两脚本显式插入父目录 + 包目录） |
| U-2 | pickle 不可读时行为 | A 显式失败 + 指引 / B 降级 2 因子 / C 替代路径入口 | **A**（`exit 2`，不静默改因子集） |
| U-3 | 版本 | A 不升版本 / B patch 3.18.3 | **A**（脚本-only，沿用 P-049 先例） |
| U-4 | P-052 遗留 | A L-3 关闭 / L-6 blocked / B 都保留 | **A** |

---

## 7. 结论

1. RQ-1 根因 = 路径（`_PROJECT` 指向 `scripts/`），非环境；合成脚本的可用性依赖第三方文件的 `sys.path` 副作用，属脆弱耦合。
2. RQ-2 = 版本不兼容（新版 pandas 写出的 pickle 在旧版读取不保证成功，S2/S3），非文件损坏；仓库已有 `convert_legacy_pickles.py` 转换方案（F-11），问题不在「无解」而在「本批不切换数据源」。
3. RQ-3 = 显式失败 + 可操作指引（U-2=A）：指引优先指向既有 `scripts/convert_legacy_pickles.py`（默认 parquet / `--format pickle` 兼容副本）与 pandas≥3 重导出，保持工件口径诚实。
4. RQ-4 = L-3 可关闭（demo 不消费 ρ_step，全量回归覆盖）；L-6 转 blocked，触发条件为「数据侧给可读 `UTR_turnover.pkl`（pandas≥3 重导出 / `scripts/convert_legacy_pickles.py` 兼容副本 / 后续批次切换 `_converted/price_volume_factors/UTR_turnover.parquet`）」。
5. 附带事实（Step 2 复核补充）：路径 bug 使真实脚本曾把工件写到 `scripts/notebooks/`（tracked 副本，无消费者）；修路径同时把输出归位到仓库根 `notebooks/` 并删除该误生成副本。其余 3 个 UTR 读取入口（F-10）不在本批范围。
6. 本批选择不消费既有转换产物（F-11）：保持 U-2=A / U-4=A 的「exit 2 + L-6 blocked」口径，切换读取属后续范围决策。

---

## 8. 变更记录

| 版本 | 日期 | 变更 |
|---|---|---|
| 1.0 | 2026-12-15 | Step 1 初稿：RQ-1~RQ-4、F-1~F-8、S1~S3（+S4 同源复述）、方案 A~D、U-1~U-4 裁决 |
| 1.1 | 2026-12-15 | **Step 2 独立复核 PASS_WITH_FIXES（0×P1 / 2×P2 / 6×P3）处置**：P2-1 补 `scripts/notebooks/` tracked 副本与输出目录归位；P2-2 订正「两工件均 2026-07」（合成工件已于 P-052 刷新）；P3-1 补 `StringDtype` 探针证据并把「pandas 3.x 写出」改为「疑似 pandas≥3」；P3-2 补全 S2 原文并标注反向推论；P3-3 把 S3 标为旁证；P3-4 补 F-10 其余 UTR 读取入口；P3-5 标注 2654 引自 P-052；P3-6 补 F-9 实际参数口径 |
| 1.2 | 2026-12-15 | **Step 10 独立审计处置（文档侧）**：F-6 中真实脚本打印行号 L283 → L309（改后实际行号） |
| 1.3 | 2026-12-15 | **独立复审 PASS_WITH_FIXES（0×P1 / 2×P2 / 5×P3）处置**：P2-1 补 F-11（既有 `convert_legacy_pickles.py` 与 `_converted` 产物）并订正 RQ-3 前提 / 方案 C/D 理由 / 结论与 L-6 trigger；P3 F-9 行号订正为 L17 / L40-L41 |
