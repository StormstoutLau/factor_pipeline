# 调研文档：P-047 运行时/内存/真实数据冒烟基线

---
id: p047-runtime-memory-smoke-baseline-RESEARCH
type: design
version: 1.1
status: verified
date: 2026-12-06
depends: [p046-execution-capacity-caliber-RESEARCH]
upstream: null
---

> **Feature**: 收口架构评审 §9.1/§9.4 残余（R-3/R-4/R-5 + 真实数据 E2E 未跑），并在 P-046 关闭 R-1/R-2 后**重定范围**：③ 空 IC `nanmean` 静默 NaN、④ 并行内存复制/无 chunk、⑤ `n_dates<2` 无显式护栏、⑥ 真实 probe + 内存工件；① `impact_samples` 空/常数崩溃与 ② alignment 守卫不可达移出本批（P-046 已交付）。
> **创建日期**: 2026-12-06
> **状态**: **verified**（Step 1 调研完成；E1 探针 `out/p047_probe.py → out/p047_probe.json`；**Step 2 异构复核 PASS_WITH_FIXES**（1×P1 + 2×P2 + 4×P3 就地修复，记录 §10：§3.5 外部依赖事实链订正——`Factor_Trading_v3_0` 包实已声明且外仓 venv 实测可用）→ v1.1 verified）
> **Spec 步骤**: Step 1-2
> **来源**: [PROGRESS.md](../../docs/PROGRESS.md) P-047 行｜[REVIEW_ARCH_2026-12-04.md](../../docs/private/REVIEW_ARCH_2026-12-04.md) §9.1 / §9.4 / §10｜[P-046 CHECKLIST](../p046-execution-capacity-caliber/CHECKLIST.md) §13.4（真实数据探针先例）

---

## 1. 调研目标

1. **范围重定**：以代码与测试锚点确认 ① ② 已由 P-046 关闭，本批只保留 ③④⑤⑥，避免重复实施。
2. **逐项回读** ③④⑤：确认触发面、现网行为、现有测试缺口，并区分「静默降级 / 崩溃 / 仅披露」。
3. **⑥ 路径裁决**：比较 A（轻量 loader/harness，复用 V-57 探针）与 B（`data_bridge` + 外部 `Factor_Trading_v3_0`），核实依赖真实可用性。
4. **形成设计输入**：方案对比、未决项 U-1~U-8、T047 测试矩阵、E1 读数、内存预算口径与版本位。

## 2. 调研方法

### 2.1 使用的工具

| 工具 | 用途 | 工件 |
|---|---|---|
| `Read` / `Grep` | 逐行回读 engine / parallel_runner / data_bridge / tradability_loader / factor_metrics | 本文件 §3 行号引用 |
| E1 探针（合成） | 空/全 NaN IC、T=1、T=0、bridge 可用性、worker 载荷体积 | `out/p047_probe.py` → `out/p047_probe.json` |
| 外部环境核实 | `F:\Coding\Factor_Trading_v3.0` 目录、包名与安装状态 | §3.5 |
| 既有工件复用 | P-023 内存基准、P-046 V-57 真实数据探针 | §3.6 |

### 2.2 调研范围

| 文件 | 角色 | 关注点 |
|---|---|---|
| [engine.py](../../backtest/engine.py) | 单因子回测引擎 | L105-106 n_dates；L291-320 fwd；L394-430 IC 指标；L741-757 `summary()` |
| [factor_metrics.py](../../backtest/factor_metrics.py) | IC/ICIR/HitRate | L109-180 `compute_ic_series`；L203-214 ICIR 守卫；L428-431 HitRate 守卫 |
| [parallel_runner.py](../../backtest/parallel_runner.py) | 多进程并行 | L278-283 worker_args；L295-306 ProcessPool；L317-336 分组 |
| [data_bridge.py](../../backtest/data_bridge.py) | 外部 loader 桥 | L50-70 lazy import；L112-196 `create_dataloader` + `DEFAULT_MIN_DATES` |
| [tradability_loader.py](../../backtest/tradability_loader.py) | 流式 plan / chunk | L237 `max_dates_per_chunk=60`；L401-418 `build_plan` |
| [REVIEW §9.1/§9.4](../../docs/private/REVIEW_ARCH_2026-12-04.md) | 原始发现 | R-3/R-4/R-5；§9.4.3 最小复现协议 |
| [P-046 CHECKLIST](../p046-execution-capacity-caliber/CHECKLIST.md) | 去重证据 | §13.2/§13.4（T046-9/10/13；V-57 真实读数） |

### 2.3 降级链（不可直读/未执行的处置）

- **不修改生产代码**：Step 1 仅只读与合成探针；所有处置留 DESIGN/IMPLEMENTATION。
- **不跑外部回测**：`data_bridge` 依赖外部包，默认解释器未装（§3.5，Step 2 订正后 B 路径经环境准备可行）；真实 probe 的**执行**留 Step 9。
- **合成探针定位**：只证明「机制存在」（告警、负维度、依赖缺失、载荷体积），不作为生产数值结论。
- **导入路径注意**：仓根 `types.py` 遮蔽 stdlib（P-042），探针采用运行时 `sys.path.insert`，并额外插入父目录以解析 `factor_pipeline.*`。
- **行号漂移声明**：评审 §9.1 的锚点（`engine.py` L606、`parallel_runner.py` L77-81）为 2026-12-04 树位置；本文件全部改用**当前树行号**（如 `engine.py` L741-757、`parallel_runner.py` L278-283），差异由 P-044/P-046 改动累积所致，非新缺陷。

## 3. 调研发现

### 3.0 范围重定：① ② 已被 P-046 关闭（移出本批）

| 原 P-047 项 | 关闭依据 | 证据锚点 |
|---|---|---|
| ① `impact_samples` 空/常数 → `cross_val_rmse`/`select_models` 抛错 | P-046 D6 样本守卫 + CV `ValueError` 捕获 | [runner.py](../../backtest/execution/shell/runner.py) L525-561；T046-9（空 + sigma 错配）/T046-10（ptp==0） |
| ② `alignment` 恒等式守卫不可达 | P-046 D8 抽 `_apply_identity_guard` 并在 return 前调用 | [alignment.py](../../backtest/execution/shell/alignment.py) L240；T046-13（注入 + 源码串断言） |

> 结论：本批范围 = **③④⑤⑥**；① ② 仅作为「已关闭」登记，**不再新增实现**。

### 3.1 R-3：空/全 NaN IC → `summary()` 静默 NaN + RuntimeWarning

- **代码事实**：`summary()` 对 `rank_ic_series` 直接 `np.nanmean(ic)`（[engine.py](../../backtest/engine.py) L751-755），是全链路唯一未做有效值守卫的聚合点；同文件其余聚合口径均有守卫——`compute_icir` 在有效值 <3 时返回 NaN（[factor_metrics.py](../../backtest/factor_metrics.py) L203-206），`compute_hit_rate` 同样（L428-431）。
- **E1 读数**（`out/p047_probe.json`）：

| 场景 | 结果 | 告警 |
|---|---|---|
| T=20 正常 | `mean_rank_ic=-0.0138`、`rank_icir=-0.0486` | 无 |
| T=20 全 NaN 因子 | `mean_rank_ic=NaN`、`rank_icir=NaN` | **1× RuntimeWarning: Mean of empty slice** |
| T=1 | `mean_rank_ic=NaN`、`rank_icir=NaN` | **1× RuntimeWarning: Mean of empty slice** |

- **触发面**：因子全 NaN / 常数（IC 恒 NaN）、`n_dates=1`、`n_dates` 极短使 IC 序列为空；`parallel_runner` 的 `_run_worker` 也走 `engine.summary()`（[parallel_runner.py](../../backtest/parallel_runner.py) L113），故串行/并行同暴露。
- **影响**：不崩溃，但 (a) 产生噪声告警污染 CI 日志；(b) 下游 `rank_by_icir` 将 NaN 转 `-inf`（engine L733-735），排序语义依赖此静默转换；(c) 摘要无「IC 不可计算」状态位，消费方无法区分「NaN 因无数据」还是「计算异常」。

### 3.2 R-4：并行 worker 全量数据复制；非 tradability 路径无 chunk

- **代码事实**：`_run_group` 为每个任务构造 `worker_args = ({因子切片}, price_data, fwd, config, spec, open_prices, ...)`（[parallel_runner.py](../../backtest/parallel_runner.py) L278-283），经 `ProcessPoolExecutor`（spawn）逐任务 pickle；每个任务都携带**完整 price 面板与 fwd 面板**，`n_workers` 路并行下内存近似 ×workers。
- **E1 读数**：200×500 合成面板、2 因子 → 单任务 pickle **3.2 MB**（≈4 张面板：2 因子 + price + fwd）；按 `1475×5688` 外推**≈268 MB/任务**（`parallel_payload.extrapolated_1475x5688_mb`），4 workers ≈ **1.07 GB**（不含解释器与结果）。
- **chunk 现状**：分块仅存在于 `TradabilitySpec.max_dates_per_chunk=60` 的流式 plan（[tradability_loader.py](../../backtest/tradability_loader.py) L237、L401-418），且只在 `spec is not None` 时走 `build_plan`（parallel_runner L85-89）；非 tradability 路径无 chunk、无共享内存。
- **既有基准**：`out/tradability_memory_p023.json`（1475×5688，chunk 60）——tracemalloc 峰值 171.5 MB、spawn RSS 峰值 618.6 MB、结束 RSS 287.2 MB、plan 5.98 s / build 10.82 s；**仅单进程**，`n_workers=4` 无工件。
- **影响**：真实规模下 4 workers 的峰值内存接近或超过 1 GB 预算（§9.4.3 约定 <2 GB），存在 OOM 风险；且 `apply_s=null`（apply 耗时未测）。
- **环境约束（Step 2 R-2 补）**：`_run_worker` 硬编码 `DataBridge().create_dataloader`（[parallel_runner.py](../../backtest/parallel_runner.py) L54/L64，无 fallback）→ 缺外部包时 `run_parallel` 整体不可用（既有测试 `tests/test_p0_parallel.py` L14-17 `pytest.importorskip` 整文件跳过）。**n_workers=4 基准的执行环境须在 DESIGN 裁决**：外仓 venv 解释器（import 实测 OK）或本仓 `pip install -e ".[backtest]"`（pyproject L45 已有 extra）。

### 3.3 R-5：`n_dates<2` 无显式护栏

- **代码事实**：`FactorBacktestEngine.__init__` 直接取 `data_loader.n_dates`（[engine.py](../../backtest/engine.py) L105-106），无下限校验；`_compute_fwd_returns` 分配 `np.full((n_dates - 1, n_stocks))`（L311）。
- **E1 读数**：

| 场景 | 结果 |
|---|---|
| T=1 | 不抛错；`summary()` NaN + RuntimeWarning（见 §3.1） |
| T=0 | **`ValueError: negative dimensions are not allowed`**（L311 负维度，错误信息无业务语义） |

- **触发面修正（沿用 §10）**：`data_bridge.create_dataloader` 的 `DEFAULT_MIN_DATES=20` 会跳过短因子（[data_bridge.py](../../backtest/data_bridge.py) L133-148）→ 全跳过时返回空因子 loader、`run()` 返回 `{}`；**但**该过滤在 `_ensure_dataloader()`（L130）之后执行，外部依赖缺失时先抛 `AdapterImportError`（§3.5）。因此当前环境下「桥兜底」不可达，只有**直接构造 loader**（测试 `_FakeDL` / 自建轻量 loader）会暴露。
- **影响**：T=0 的报错不可诊断；T=1 静默 NaN 传播到 health/rank，与 §3.1 叠加。
- **并行路径交互（Step 2 R-7 补）**：⑤ 的 `ValueError` 在并行路径先触发 `_run_with_processes` 的 `except Exception`（L287-291）→ 降级串行再抛同错（多付一次无效进程池 spawn 成本）；且 `DEFAULT_MIN_DATES` 只过滤**因子**不过滤价格面板（[data_bridge.py](../../backtest/data_bridge.py) L156-157）→ 桥路径下因子全正常但 1 日价格面板也会命中新护栏。护栏插入点（engine `__init__`，fwd 分配之前）与降级行为须在 DESIGN 注记。

### 3.4 ⑤ 的旁证：现有测试无覆盖

- `grep` 全测试目录：无 `summary()` 空 IC、`n_dates<2`、`DEFAULT_MIN_DATES` 兜底、并行内存的断言；`_FakeDL` 仅作为既有引擎测试夹具（[test_p044_alignment.py](../../tests/test_p044_alignment.py) L46-53），可直接复用于 T047。
- 结论：③④⑤ 均为「有代码路径、无测试锁定」的状态，本批需红→绿锁定。

### 3.5 ⑥ 路径裁决证据：`data_bridge` 需**环境准备**（Step 2 R-1 订正）

- **代码事实**：`DataBridge._ensure_dataloader` 导入 `Factor_Trading_v3_0.core.data_v3`（[data_bridge.py](../../backtest/data_bridge.py) L57-70），失败即抛 `AdapterImportError`。
- **环境实测（含 Step 2 复验）**：

| 检查 | 读数 |
|---|---|
| `F:\Coding\Factor_Trading_v3.0` 目录 | **存在** |
| 该仓 `pyproject.toml` L91-98 | **显式声明** `packages = ["Factor_Trading_v3_0", "Factor_Trading_v3_0.core"]` + package-dir 映射（TD-1.2/ADR-016 注释：只声明 factor_pipeline 实际依赖的包）；`root_packages` 是 `[tool.importlinter]` 配置，**非**包声明 |
| 该仓 `.venv` | 有 editable 安装（`__editable___factor_trading_v3_3_0_0_finder.py` 映射含 `Factor_Trading_v3_0`）；**venv 内实测** `import Factor_Trading_v3_0.core.data_v3` **成功**（`F:\...\core\data_v3.py`） |
| 默认 Anaconda 解释器 | **未安装** → `ModuleNotFoundError`；`DataBridge().create_dataloader(...)`（E1）抛 `AdapterImportError` |
| 本仓 `pyproject.toml` L45 | 已有可选 extra `backtest = ["factor-trading-v3"]` |

- **Step 2 R-1 订正记录**：Step 1 原写「该仓 pyproject **无** `Factor_Trading_v3_0` 包 / 模块名不存在」，系把 `root_packages`（importlinter）误读为包声明且未检查 `[tool.setuptools]` 节——**事实错误**，经复核纠正（外仓 pyproject L91-98 + editable finder + venv 内实测导入三重证实该包**存在且可安装/可用**）。
- **裁决（订正后）**：**B 路径（桥）经环境准备后可行**——外仓 venv 解释器跑基准，或本仓 extra `pip install -e ".[backtest]"`（与 `AdapterImportError` 提示一致）；**无需 shim/外仓改造**。A 路径（轻量 loader）仍为**零依赖默认推荐**，理由由「B 不可用」改为「B 需环境准备且引入外部解释器/依赖管理成本」。
- **A 路径可行性**：V-57 已用轻量 loader + 自建 harness 跑通 execution 校准全链路（`out/p046_v57_*.json`，54–62 s/次）；引擎侧测试也用 `_FakeDL` 同形 loader（n_dates/n_stocks/factor_data/price_data['close']）。
- **协议补正沿用 §9.4.3**：① 复权 `close×adj`；② `stock_amount` 千元→元（`AMT_SCALE=1e3`）；③ IC 面板与 tradability 面板同一 `(dates, codes)`；④ loader 来源二选一写入工件。

### 3.6 既有工件与复用边界

| 工件 | 读数 | 本批复用方式 |
|---|---|---|
| `out/tradability_memory_p023.json` | 单进程峰值 RSS 618.6 MB；tracemalloc 171.5 MB；chunk 60 | 作为 ④ 的单进程基线，补 `n_workers=4` 对照 |
| `out/p046_v57_*.json`（V-57） | execution 校准三臂真实读数；minute 层 `E:\Level 1 Data` | ⑥ 的 harness 先例与路径证据（**不重复**其口径结论） |
| `out/v381_minute_202303.json` | 2023-03：4949 只、coverage 0.9815、29 s | 分钟层可用性旁证 |
| `_FakeDL`（tests/test_p044_alignment.py L46-53） | 轻量 loader 契约（T×N） | T047 单测夹具直接复用 |

## 4. 方案对比

### 4.1 ③ 空/全 NaN IC（R-3）

| 方案 | 内容 | 优点 | 缺点 |
|---|---|---|---|
| **A（倾向）** | `summary()` 增加与 `compute_icir`/`compute_hit_rate` 同口径的有效值守卫：空/全 NaN 时 `mean_rank_ic` 写 `None`（JSON 安全）或 NaN，并新增状态键（如 `ic_status='insufficient'`）；不产生 RuntimeWarning | 与既有守卫一致；消费方显式感知；不改变正常路径数值 | 摘要键集合变化（加法） |
| B | 直接抛 `ValueError` | 强制上游处理 | 与「不崩溃」现状冲突，破坏 `run()` 空因子语义 |
| C | 仅文档披露 | 零改动 | 告警与歧义仍在，等于不收口 |

### 4.2 ④ 并行内存（R-4）

| 方案 | 内容 | 优点 | 缺点 |
|---|---|---|---|
| **A（倾向）** | 仅建立基准工件（单进程 + `n_workers=4`，1475×5688 或缩放，峰值 RSS/tracemalloc）+ 预算门禁（opt-in），不改并行实现 | 风险最低；先把「内存到底多少」量化 | 内存复制问题仍在 |
| B | 非 tradability 路径引入日期分块/共享内存（如 memmap/initializer 只传一次 price） | 真正降内存 | 改动大、跨进程契约复杂，回归风险高 |
| C | 二者都做 | 完整 | 本批体量过大 |

### 4.3 ⑤ `n_dates<2`（R-5）

| 方案 | 内容 | 优点 | 缺点 |
|---|---|---|---|
| **A（倾向）** | `FactorBacktestEngine.__init__` 显式护栏：`n_dates < 2` → `ValueError`（含实际 n_dates 与建议）；`n_dates=0` 不再落入「negative dimensions」 | 错误可诊断；拦截早 | 依赖「空 loader」语义（空因子仍允许，需区分 n_dates=0 与空因子） |
| B | 降级：写 `evidence_warnings` + NaN | 不破坏调用 | 静默 NaN 继续传播 |
| C | 仅文档 | 零改动 | 未收口 |

### 4.4 ⑥ 真实数据与 loader 来源（§9.4）

| 方案 | 内容 | 优点 | 缺点 |
|---|---|---|---|
| **A（推荐）** | 自建轻量 loader（`n_dates/n_stocks/factor_data/price_data['close']`，复权+单位+对齐按 §9.4.3），复用 V-57 harness 结构；输出 `out/p047_real_probe.{json,md}`（输入 SHA / 窗口 / universe / 时长 / 峰值内存 / same_close vs next_open 对照） | 当前环境可执行；零外部依赖 | 与生产桥不同路径，需披露一致性风险 |
| B | 走 `data_bridge` + 环境准备（外仓 venv 解释器或 `pip install -e ".[backtest]"`） | 贴近生产编排；包已声明且可安装（§3.5 订正） | 引入外部解释器/依赖管理；基准环境须固定并写入工件 |
| C | A 先跑 + B 作环境准备对照项 | 兼顾 | 双路径基线维护成本 |

## 5. 未决项（U）

| # | 问题 | 候选 | 倾向 |
|---|---|---|---|
| U-1 | ③ 摘要输出形态 | None+状态键 / NaN+状态键 / 省略键 / 抛错 | **None + `ic_status`**（JSON 安全 + 可区分） |
| U-2 | ⑤ 护栏形态 | `ValueError` / `warnings + NaN` / 仅文档 | **`ValueError`**（拦截早、可诊断） |
| U-3 | ④ 范围 | 仅基准+门禁 / 实施 chunk/共享内存 / 二者 | **仅基准+门禁**（本批收口证据面，实现优化单列） |
| U-4 | ⑥ loader 来源 | 轻量 loader / `data_bridge` / 二者 | **轻量 loader**（零依赖可复现；B 经环境准备可行，作 DESIGN 对照项——Step 2 R-1 订正） |
| U-5 | 真实 probe 窗口/宇宙 | 2023-01~2023-12 ADV Top300（§9.4.3）/ 2020-01~2023-03 / 其他 | **沿用 §9.4.3**（可复现、预算 <5 min） |
| U-6 | 内存预算门禁 | CI 硬门禁 / opt-in 脚本断言 / 仅工件披露 | **opt-in 脚本断言**（CI 硬门禁留 P-042） |
| U-7 | `data_bridge` 环境依赖处置 | 本批修 shim / 环境准备项（装 extra 或外仓 venv）/ 仅披露 | **环境准备项**（无契约改造；包已声明可安装——Step 2 R-1/R-3 订正） |
| U-8 | 版本位 | patch 3.14.1 / minor 3.15.0 | **patch 3.14.1**（正常路径数值不变；新增键为加法） |

## 6. T047 测试矩阵（草案，DESIGN 细化）

| # | 用例 | 断言要点 | 红态预期 |
|---|---|---|---|
| T047-1 | `summary()` 全 NaN IC | 无 RuntimeWarning；`mean_rank_ic is None`；`ic_status=='insufficient'`；`json.dumps(summary)` 序列化成功 | 现实现：告警 + NaN + 无状态键 |
| T047-2 | `summary()` T=1 | 同 T047-1（IC 序列空） | 同现实现 |
| T047-3 | `n_dates=0` | 显式 `ValueError`，消息含 `n_dates=0` 与最小要求 2 | 现实现：`negative dimensions` |
| T047-4 | `n_dates=1` | 显式 `ValueError`（U-2 裁决后） | 现实现：静默 NaN |
| T047-5 | 正常 T=20 守护 | `mean_rank_ic` / `rank_icir` / `hit_rate` / `spread` 逐位不变；无告警 | 现实现已通过（守护） |
| T047-6 | 并行载荷契约 | `worker_args` 结构守护断言（字段集/shape/无共享可变引用）；pickle 体积**只入工件**（U-3 不改实现，上限断言红态不可达） | 现实现：每任务含完整 price/fwd |
| T047-7 | 非 tradability 路径 | `spec is None` 时无 `build_plan` 调用；chunk 契约与 DESIGN 一致 | 现实现：无 chunk（按裁决判定红/守护） |
| T047-8 | 真实 probe 工件 schema | `{input_sha, window, universe, elapsed, peak_rss_mb, loader, same_close, next_open}` 全键；SHA 可复现 | 无工件 |
| T047-9 | `DEFAULT_MIN_DATES=20` 兜底 | 19 日因子被跳过、20 日保留（monkeypatch `_ensure_dataloader` 返回假 DL 类，摆脱外部包依赖） | 红态可达：monkeypatch 后现桥过滤逻辑可直接测试 |
| T047-10 | 内存基准工件 | 单进程 + `n_workers=4` 两读数；字段齐全；门禁阈值判定 | 无工件 |

## 7. E1 探针（已执行）

| 项 | 读数 | 结论 |
|---|---|---|
| 全 NaN IC（T=20） | 1× RuntimeWarning「Mean of empty slice」；`mean_rank_ic=NaN` | ③ 确认 |
| T=1 | 同上 | ③/⑤ 确认 |
| T=0 | `ValueError: negative dimensions are not allowed` | ⑤ 确认 |
| `data_bridge` | `AdapterImportError`（默认解释器未装；外仓 venv 内实测导入**成功**） | ⑥-B 需环境准备（Step 2 R-1 订正） |
| worker 载荷 | 200×500×2 因子 = 3.2 MB/任务（≈4 面板）；1475×5688 外推 ≈268 MB/任务 | ④ 定量 |

工件：`out/p047_probe.py` / `out/p047_probe.json`（临时，不入库）。

## 8. 风险与降级

- **⑧ 真实 probe 的语义边界**：轻量 loader 与生产桥可能在未来分叉 → 工件必须记录 loader 来源与复权/单位/对齐口径，且与 `data_bridge` 路径的一致性由 T047-9（兜底过滤）与披露承接，不在本批证明桥等价。
- **④ 的实测规模**：全量 1475×5688 × 4 workers 可能触及本机内存上限 → 允许以缩放面板（如 300×1000）测「线性度」并外推，工件须同时记录原始规模与外推公式。
- **③ 的键变化**：新增 `ic_status` 属输出加法；若下游有严格键集合断言，需在 IMPLEMENTATION 列出并逐一核对（grep `mean_rank_ic` 消费点）。
- **⑤ 的空因子语义**：空因子（`factor_data={}`）当前合法并返回 `{}`（engine L110-116、L702-706），护栏只能针对 `n_dates<2`，不得误伤空因子场景。
- **版本位**：若最终改动包含摘要键集合变化，按 U-8 记 patch 3.14.1；若 DESIGN 改为默认行为变更（如抛错替换静默 NaN），再评估 minor。
- **U-1 None 的消费面（Step 2 R-5 补）**：`mean_rank_ic` 现有两处算术/格式化消费点对 None 会崩——[verify_integration_real_data.py](../../tests/verify_integration_real_data.py) L243（`f"{ic_mean:.4f}"`）与 [experiment_p3_2_ab_comparison.py](../../tests/test_backtest/experiment_p3_2_ab_comparison.py) L244（`np.isnan(None)` → TypeError）；其余消费点为子集断言/键存在性检查，安全；backtest/、modules/、scripts/ **无生产消费点**。IMPLEMENTATION 须同步这两处（否则 U-1 改 NaN + 状态键）。

## 9. 来源引用

- [PROGRESS.md](../../docs/PROGRESS.md) P-047 行（pending，§9.1/§9.4 补审）
- [REVIEW_ARCH_2026-12-04.md](../../docs/private/REVIEW_ARCH_2026-12-04.md) §9.1 R-3/R-4/R-5（L401-403）、§9.4.3 协议（L486-501）、§10 S-1（L542）
- [p046 CHECKLIST](../p046-execution-capacity-caliber/CHECKLIST.md) §13.2（T046-9/10/13）、§13.4（V-57 真实三臂读数）
- [engine.py](../../backtest/engine.py) L105-106 / L291-320 / L394-430 / L741-757
- [factor_metrics.py](../../backtest/factor_metrics.py) L109-180 / L203-214 / L428-431
- [parallel_runner.py](../../backtest/parallel_runner.py) L113 / L278-283 / L295-306 / L317-336
- [data_bridge.py](../../backtest/data_bridge.py) L50-70 / L112-196
- [tradability_loader.py](../../backtest/tradability_loader.py) L237 / L401-418
- [test_p044_alignment.py](../../tests/test_p044_alignment.py) L46-53（`_FakeDL`）

## 10. Step 2 异构复核记录（2026-12-06，独立只读子代理）

- **复核范围**：RESEARCH v1.0 全部锚点（26 项）、去重证据（①②）、E1 探针复跑、外部依赖声明、方案 A-D 与 U-1~U-8、T047-1~10、与 PROGRESS/P-046 一致性。
- **核验结果**：锚点 **26/26 全部命中、0 漂移**（当前树行号）；去重证据**确认**（runner 守卫 L525-561 / alignment L240 / T046-9/10/13 断言逐条一致）；探针复跑**逐字节一致**；V-57 耗时引用 54–62 s 实测相符。
- **发现与处置（1×P1 / 2×P2 / 4×P3，全部就地修复）**：

| # | 级别 | 发现 | 处置 |
|---|---|---|---|
| R-1 | **P1** | §3.5「该仓 pyproject 无 `Factor_Trading_v3_0` 包」为**事实错误**：pyproject L91-98 显式声明该包（TD-1.2/ADR-016 注释），`root_packages` 是 importlinter 配置被误读为包声明；外仓 venv 内实测导入**成功**；本仓 pyproject L45 已有 `backtest` extra；错误已传染 PROGRESS P-047 行 | §3.5 整节订正（含订正记录留痕）；§4.4/§5 U-4/U-7/§7 同步；PROGRESS 两处同步；主会话独立复验外仓 pyproject 与 venv 导入后采纳 |
| R-2 | P2 | ④ n_workers=4 基准当前环境不可执行：`_run_worker` L54/L64 硬编码 DataBridge 无 fallback，`test_p0_parallel.py` L14-17 importorskip 整文件跳过；§3.2/§3.6/U-3/T047-10 均未披露 | §3.2 增环境约束披露；基准环境二选一（外仓 venv / 装 extra）留 DESIGN 裁决 |
| R-3 | P2 | U-7 裁决基于 R-1 错误前提，失效 | 改「环境准备项（装 extra 或外仓 venv），无契约改造」 |
| R-4 | P3 | T047-6「pickle ≤ 上限」在 U-3 不改实现下红态不可达 | 改守护断言（结构契约）+ 体积只入工件 |
| R-5 | P3 | U-1 None 会崩两处消费点（verify_integration_real_data.py L243 格式化、experiment_p3_2_ab_comparison.py L244 np.isnan） | §8 增消费面清单；IMPLEMENTATION 须同步 |
| R-6 | P3 | T047-1 缺 ic_status JSON 序列化断言；T047-9「不可达」与 monkeypatch 方案矛盾 | T047-1 补断言；T047-9 措辞改「红态可达」 |
| R-7 | P3 | ⑤ ValueError 并行路径先触发 L287-291 降级串行再抛（多付一次 spawn）；DEFAULT_MIN_DATES 只过滤因子不过滤价格面板 | §3.3 增交互注记；护栏插入点与降级行为留 DESIGN |

- **U/T 审查结论**：U-1/U-2/U-3/U-5/U-6/U-8 接受（U-8 patch 3.14.1 证实：pyproject L7 = 3.14.0）；U-4/U-7 按 R-1/R-3 订正；T047-1~5/7/8/10 接受，T047-6/9 修订。
- **结论**：**PASS_WITH_FIXES** → RESEARCH **v1.1 verified**，可进 Step 3（DESIGN）。
