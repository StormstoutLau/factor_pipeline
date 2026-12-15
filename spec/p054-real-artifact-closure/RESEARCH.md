# 调研：真实工件闭环 + UTR 兼容收口（P-054）

---
id: p054-real-artifact-closure-RESEARCH
type: design
version: 1.1
status: verified
date: 2026-12-15
depends: []
upstream: [p053-ablation-artifact-repro-CHECKLIST]
---

> **Feature**：消融真实工件闭环（消费既有 `_converted` parquet，关闭 P-052 L-6 / P-053 L-1）+ 其余 UTR 入口兼容收口（P-053 L-2 / L-3 / L-5）
> **承接**：P-052 CHECKLIST L-6、P-053 CHECKLIST L-1 / L-2 / L-3 / L-5
> **档位**：T1（`scripts/` + `tests/` + 工件/文档）；**版本裁决**：U-3=A 不升版本（3.18.2）

---

## 1. 背景与问题

P-053 修复了两个消融脚本的入口路径与输出归位，并把 `UTR_turnover.pkl` 不可读改为显式 `exit 2`；同时登记 L-1（真实工件不重跑 / L-6 blocked）、L-2（其余 3 个 UTR 入口未改）、L-3（docstring 参数过期）、L-5（收尾打印硬编码）。独立复审发现仓库早已有 `scripts/convert_legacy_pickles.py` 与已转换 parquet（P-053 RESEARCH F-11），本批据此推进闭环。

| # | 问题 |
|---|---|
| RQ-1 | 仓库既有兼容数据源（`_converted/price_volume_factors/UTR_turnover.parquet`）是否与原始 pickle 逐值一致、可直接消费？ |
| RQ-2 | 真实消融脚本改为 parquet 优先后，能否重跑并更新 `notebooks/ablation_real_results.json`（含 `rho_step_by_config`、NaN→null），从而关闭 P-052 L-6 / P-053 L-1？ |
| RQ-3 | 其余 UTR 读取入口（P-053 F-10）现状如何，哪些需要收口、哪些已兼容？ |
| RQ-4 | 本批范围、版本与工件跟踪边界如何裁定？ |

---

## 2. 内部事实（T1：仓内文件 + 命令输出）

| # | 事实 | 证据 |
|---|---|---|
| F-1 | P-052 L-6 仍为 blocked（真实工件未重跑）；P-053 L-1~L-5 中 L-1/L-2/L-3/L-5 为本批候选，L-4（`scripts/` 非包）为已否决决定 | `spec/p052-rho-step-multifactor/CHECKLIST.md` L127；`spec/p053-ablation-artifact-repro/CHECKLIST.md` L93-L97 |
| F-2 | 仓库已有 `scripts/convert_legacy_pickles.py`（commit `d8003a6`，2026-11-16）：`_CompatUnpickler` shim 处理 `StringDtype` 兼容，目标含 `UTR_turnover.pkl` / `UTR_turnover_new.pkl`，默认输出 parquet 到 `E:\Ashare_data\_converted`；`_converted/manifest.json` 显示 `UTR_turnover.pkl` 已 `written`（72×5659，nan_ratio 0.0）；既有研究记录 6/6 转换成功 | `scripts/convert_legacy_pickles.py` L4-L16 / L26-L35 / L38-L58 / L95-L137；`E:\Ashare_data\_converted\manifest.json`；`docs/research/RESEARCH_MULTIFACTOR_MULTIYEAR.md` L28 |
| F-3 | 2026-12-15 探针：`convert_legacy_pickles.load_legacy(UTR_turnover.pkl)` 与 `pd.read_parquet(_converted/price_volume_factors/UTR_turnover.parquet)` 逐值一致——形状均 72×5659、DatetimeIndex 2020-02-29→2026-01-31、5659 列字符串列名相同、nan 率均 0.0、数值 `allclose` 且 `maxdiff=0.0`；与 `stock_return.pkl` 列交集 5659 | 2026-12-15 本机只读探针输出 |
| F-4 | 仓库已有消费 `_converted` parquet 的先例：`verify_multifactor_multiyear.py` 定义 `CONVERTED_ROOT` 并 `pd.read_parquet`；`verify_portfolio_backtest.py` 仅定义 `CONVERTED_ROOT`、通过复用 `verify_multifactor_multiyear.load_financials` 间接消费 parquet（文件内无直接 `pd.read_parquet`）；`p030_ipca_bayes_research.py` 的 `_read_table` 支持 parquet/pickle、`_load_factor` 对每因子按 `.parquet` 优先于 `.pkl` 查找，且 `--factor-root` 默认即 `_converted` | `scripts/verify_multifactor_multiyear.py` L32 / L75-L91；`scripts/verify_portfolio_backtest.py` L45 / L273 / L284；`scripts/p030_ipca_bayes_research.py` L61-L77 / L930 |
| F-5 | `run_ablation_real.py` 当前唯一 turnover 读取点为 `_load_pickle_checked(DATA_ROOT/price_volume_factors/UTR_turnover.pkl, "换手率数据")`；`DATA_ROOT` L39、`N_PERIODS=252`/`TOP_N=100` L40-L41、`_OUT_DIR` L43 与 `out_dir = _OUT_DIR` L275 已就位；docstring L9 仍列 `.pkl`、L17 仍写「504 个交易日 (~2年), Top300」；收尾打印 L310 硬编码 `notebooks/...` | `scripts/run_ablation_real.py` L9 / L17 / L39-L43 / L110-L113 / L275 / L310 |
| F-6 | 其余 UTR 入口：`verify_layer3_real.py:28` 直接 `pd.read_pickle`（全文件顶层执行、无 `__main__` guard；无现有测试引用）；`test_more_factors.py:65` 直接 `pd.read_pickle`（有 `load_data`/`build_factors` 函数与 `__main__` guard L201；无现有测试引用）；`p030_ipca_bayes_research.py` 已按 F-4 兼容，无需改动；p030 仅有 `tests/test_backtest/test_p030_ipca_bayes_research.py`、`tests/test_backtest/test_p049_audit_rework.py` 以合成 `.pkl` 临时目录加载脚本（不涉及 UTR） | 各文件行号；`Grep` 结果 |
| F-7 | 既有真实工件 `notebooks/ablation_real_results.json`（tracked `1f03fa5`，2026-07-10）为旧 5 键 schema（`data_info`/`b3_baseline`/`l1_contributions`/`l1_n_significant`/`l2_n_comparisons`），`data_info` 为 231 期×94 股×3 因子，无 `rho_step_by_config`，含 6 处 `NaN` 字面量；`notebooks/ablation_real_report.md` 无 git 历史（从未跟踪） | `git log -1 -- notebooks/ablation_real_results.json`；`git log --all -- notebooks/ablation_real_report.md` 空；2026-12-15 JSON 检查；`notebooks/` 仅跟踪 4 个文件 |
| F-8 | P-053 测试约束与需同步项：T053-5 断言源码含 `turnover_raw = _load_pickle_checked(`（L98）且错误输出含 `convert_legacy_pickles.py`/`pandas`/`不会静默跳过`（L105-L108）；T053-7 断言源码含 `out_dir = _OUT_DIR`（L121）；T053-1/2/3 加载脚本；**T053-9（L138-L146）当前断言 P-052 L-6 含 `blocked` 与 `todo: trigger=`，与本批关闭 L-6 互斥，须随本批改为断言已关闭**；T053-10 为版本/缓存守护 | `tests/test_p053_ablation_artifact_repro.py` L95-L107 / L118-L123 / L137-L154 |
| F-9 | 数据侧其余文件可读：`stock_return.pkl`（1475×5688）、`market_value.csv`、`stock_ind.pkl`（3510×5344，`pickle.load` 可读）均无兼容问题；仅 turnover pkl 受 pandas 版本影响（`test_more_factors.py` 另读 `financial_factors/*.pkl`，本批未探针、不在 UTR 范围） | 2026-12-15 本机只读探针；P-053 RESEARCH F-4 |
| F-10 | 真实脚本运行时依赖 `returns.columns.intersection(turnover_raw.columns)` 并 `reindex`；转换 parquet 列名为字符串且与 `returns` 交集 5659（F-3），对齐路径与 pkl 相同 | `scripts/run_ablation_real.py` L117-L119；F-3 |
| F-11 | 旧工件含 6 处 `NaN` 的键为 `l1_contributions[*].p_value_hac`（v3.1.0 产物）；P-052 已把 `json.dump` 改 `to_json_safe` + `allow_nan=False`，重跑后任何残留 NaN 都会序列化为 `null`，但条目数与 p 值可能随 v3.18.2 口径变化，**不预设 null 数量（不硬写 6）**；合成工件已在 P-052 刷新（有 `rho_step_by_config`） | `notebooks/ablation_real_results.json` L28/38/48/58/68/78；`scripts/run_ablation_real.py` L244-L262 / L291-L297；P-052 CHANGELOG；`notebooks/ablation_results.json` L74 |

---

## 3. 外部来源

本批为仓内数据兼容与工件关闭，**无新增外部来源**；pandas 跨版本 pickle 兼容结论沿用 P-053 RESEARCH 已验证来源（S1 Python 模块搜索路径 / S2 pandas `read_pickle` 兼容政策 / S3 Python pickle 协议旁证）。

---

## 4. 影响面

| 面 | 影响 |
|---|---|
| 运行时 | `scripts/run_ablation_real.py`（turnover 数据源选择、docstring、收尾打印）、`scripts/verify_layer3_real.py` 与 `scripts/test_more_factors.py`（UTR 兼容读取，可测化重构）；`backtest/` 与 `factor_pipeline/` 生产代码零改动 |
| 工件 | `notebooks/ablation_real_results.json`（tracked）由重跑刷新；`notebooks/ablation_real_report.md` 按 U-2=A 不跟踪（验证后移除）；旧 5 键 schema → 新 schema（`rho_step_by_config` + `NaN→null`），与旧工件指标差异属 v3.1.0→v3.18.2 代码演进，需披露 |
| 公开接口 | 无（脚本非包 API） |
| 依赖/数据 | 零新增依赖；不修源数据、不改 `convert_legacy_pickles.py`、不改 `requirements.lock` |
| 版本/缓存 | 不升版本（3.18.2，U-3=A）；缓存键 `v2.4.0-cache` 与 `CODE_VERSION` 不变 |
| 门禁/CI | 无新增门禁；新增测试进入既有 pytest 集合 |
| 测试 | 新增 `tests/test_p054_real_artifact_closure.py`（沿用 P-053 importlib/子进程模式，不依赖 `python -m scripts`）；同步更新 `tests/test_p053_ablation_artifact_repro.py` 的 T053-9 以断言 P-052 L-6 已关闭（T053-5/T053-7 断言保留不动） |
| 文档 | `spec/p052-rho-step-multifactor/CHECKLIST.md` L-6 关闭；`spec/p053-ablation-artifact-repro/CHECKLIST.md` L-1/L-2/L-3/L-5 关闭；PROGRESS/PROJECT_STATUS 同步 |

---

## 5. 方案

| 方案 | 内容 | 评价 |
|---|---|---|
| **A（采纳）** | `run_ablation_real.py`：新增 `CONVERTED_ROOT`、`_load_parquet_checked(path,label)` 与 `_load_turnover_source(converted_root,data_root)`；helper 内优先读取 `_converted/price_volume_factors/UTR_turnover.parquet`，不存在则在 helper 内保留字面量 `turnover_raw = _load_pickle_checked(...)` 回退原 pkl（保留 exit 2 指引）；调用点 `turnover_raw = _load_turnover_source()`；`out_dir = _OUT_DIR` 不动。docstring L9 改为「`_converted` parquet 优先、原 pkl 回退」，L17 参数改 252/Top100；L310 打印绑定 `out_dir`。重跑真实脚本并更新 tracked JSON；`verify_layer3_real.py` / `test_more_factors.py` 各自新增同构 `load_turnover`（parquet 优先 + pkl 回退）helper，`verify_layer3_real.py` 顶层执行代码收进 `main()`（保留 `__main__` 入口，行为等价）以便 import 测试；`p030_ipca_bayes_research.py` 零改动 | 消费既有转换产物，与 `verify_multifactor_multiyear.py` 先例一致；数据逐值一致（F-3）；T053-5/T053-7 字面量与断言不破坏（F-8）；helper 可被临时目录测试覆盖 |
| B | 只在失败报错里指引用户手工转换，不改脚本数据源 | 拒绝：L-6/L-1 无法闭环，真实工件仍停留旧 schema；与既有 `_converted` 先例不一致 |
| C | 在消融脚本内重新实现 Unpickler shim 直接读旧 pkl | 拒绝：与既有 `convert_legacy_pickles.py` 重复，维护面大；P-053 已否决脚本内 shim |
| D | 新增 `--turnover-path` / 环境变量强制显式指定 | 拒绝：本批要的是默认可复现；增加配置面无消费者（沿用 P-053 方案 C 裁决） |

---

## 6. 未决与裁决（用户 2026-12-15 已裁决）

| # | 问题 | 选项 | 裁决 |
|---|---|---|---|
| U-1 | turnover 读取策略 | A parquet 优先 + pkl 回退 / B 仅 parquet / C 命令行入口 | **A** |
| U-2 | 真实工件重跑与跟踪 | A 重跑并更新 tracked JSON（不跟踪 md）/ B 重跑不提交 / C 同时跟踪 JSON+md | **A** |
| U-3 | 版本 | A 不升版本 / B patch 3.18.3 | **A** |
| U-4 | 其余 UTR 入口范围 | A 一并收口 `verify_layer3_real.py` / `test_more_factors.py`（`p030` 已兼容，仅记录）/ B 只做消融脚本 | **A**（随下一批选择 A 确认） |

---

## 7. 结论

1. RQ-1 = 既有转换 parquet 与原始 pickle 逐值一致（F-3），可直接作为 `UTR_turnover` 数据源；问题不在数据缺失而在读取入口未消费既有转换产物。
2. RQ-2 = 采用 U-1=A 后，真实脚本可重跑；预期新 JSON 含 `rho_step_by_config`、无 `NaN` 字面量，任何 NaN 经 `to_json_safe` 序列化为 `null`（**不预设 null 数量**，旧 6 处 `p_value_hac: NaN` 属 v3.1.0 工件）；具体键集/数值以 Step 9 重跑实测为准；满足后关闭 P-052 L-6 / P-053 L-1。
3. RQ-3 = `p030_ipca_bayes_research.py` 已 `_converted` 默认 + parquet 优先（F-4），零改动；`verify_layer3_real.py` 与 `test_more_factors.py` 按同构 `load_turnover` helper + parquet 优先收口（U-4=A）。
4. RQ-4 = 不升版本（U-3=A）；tracked JSON 更新、报告 md 不跟踪（U-2=A）；生产代码/数据/缓存键零变更；P-053 T053-1~8/10 保持，T053-9 随本批关闭 L-6 同步更新为断言「已关闭」（F-8）。

---

## 8. 变更记录

| 版本 | 日期 | 变更 |
|---|---|---|
| 1.0 | 2026-12-15 | Step 1 初稿：RQ-1~RQ-4、F-1~F-11、方案 A~D、U-1~U-4 用户裁决 |
| 1.1 | 2026-12-15 | **Step 2 独立复核 PASS_WITH_FIXES（1×P1 / 2×P2 / 5×P3）处置**：P1-1 明确 T053-9 与关闭 L-6 冲突须同步更新并列入影响面；P2-1 删除「6 处 null」预设；P2-2 方案 A 写明保留 `turnover_raw = _load_pickle_checked(` 字面量的 helper 结构；P3 F-4/F-6/F-9/F-11 与测试/文档清单订正 |
