# CHECKLIST：因子处理管线流式化（P-018）

---
id: p018-factor-pipeline-streaming-CHECKLIST
type: checklist
version: 1.2
status: accepted
date: 2026-12-15
depends: [p018-factor-pipeline-streaming-IMPLEMENTATION]
upstream: null
---

> **对应实施**：[IMPLEMENTATION.md](./IMPLEMENTATION.md) **v1.2 verified**
> **对应设计**：[DESIGN.md](./DESIGN.md) **v1.4 verified**
> **对应调研**：[RESEARCH.md](./RESEARCH.md) **v1.3 verified**
> **档位**：T2（用户 2026-12-15 批准转 T2）
> **状态词**：`待验证` / `通过` / `部分` / `失败` / `阻塞` / `N/A（附理由）`
> **禁止**：无证据的 ✅；汇总只能来自逐行状态计数（RULE-2）；E5 级证据不得支撑「通过」

---

## §1 DoR / DoD

| 术语 | 含义 |
|---|---|
| **DoR** | 该项可开始验证的前置（上游工件就绪 / 依赖批次完成 / 环境可用） |
| **DoD** | 该项判定通过的**可观察**条件（命令 + 退出码 + 读数 / 字段 / 断言） |

**证据等级**：E1 实跑输出；E2 落盘工件；E3 代码行号/`git diff`；E4 文档逐字比对；E5 推理（不可单独支撑「通过」）。

---

## §2 任务级验收（E0-E5）

| E | 验收项 | DoD | 证据 | 状态 |
|---|---|---|---|---|
| E0 | `pipelines_v2.py` 两处签名扩展 | `keep_intermediate` 缺省 `True`；`git diff -U0` 仅 `fit` 相关 **4 个 hunk**；默认 `_intermediate_data` 5 键不变 | E3 diff + T018-4/10（13 passed） | 通过 |
| E1 | `streaming.py` 内核 | 四接口可导入；五步逐位（INV-3） | E1 `pytest tests/test_p018_streaming.py -q` → **13 passed**（5.72 s） | 通过 |
| E2 | 不支持即失败 | GARCH / 正交化 / dynamic / robust / 非 `ffill_ts` 五处各抛 `StreamingUnsupportedError` | E1 T018-5（含 5 例 + 未 fit 例） | 通过 |
| E3 | 测量与等价性脚本 | 三 mode 可运行且工件完整；**相对门禁不达时退出码 2 属预期行为**，不计为失败 | E1 + E2 `out/p018_streaming_{baseline,streaming,equivalence}{,_full}.json` + `out/p018_streaming_{baseline,streaming}_full_f1.json`（单因子 repeat 3） | 通过（三 mode 齐备；`equivalence_pass=true`；quick / 全规模 f1 均按门禁语义退出 2，读数见 §5.2/§5.3） |
| E4 | 收益裁决输入（INV-9） | `compare.ratio ≤ 0.60` 或明确不达并回退 D；`speed_ratio` 已披露 | E2 正式口径工件（单因子 1475×5688、repeat 3）：**ratio 0.6824（F）**、`speed_ratio` **2.7862（已披露）**；裁决经用户 2026-12-15 批准为「保留 opt-in + 登记偏离」（§5.3），未默认通过 | 通过（裁决已执行并留痕；门禁未达本身记在 INV-9 行） |
| E5 | 版本 3.18.0 与守护 | 版本锚点 11 pin + 4 守卫一致（T018-11 覆盖 5 文件）；`CODE_VERSION` / key version 未动；全量回归 0 新增失败；默认 SHA `82728CE1…` 不变 | E1 版本守卫 **72 passed**；全量 **2608/36/0**（G3）；SHA：A/B 三方一致 `597979DC…` 证明 P-018 零影响，但历史锚点 `82728CE1…` 失效（G4） | 部分（锚点失效为前置，非本批引入） |

---

## §3 用例级验收（T018-1~13，含 4a/4b）

| ID | 用例 | DoD | 状态 |
|---|---|---|---|
| T018-1 | 五步逐位 | 5 步 `assert_frame_equal(check_exact=True)` | 通过 |
| T018-2 | 窗口不变性 | `W ∈ {20,60,T}` 逐位 + `W=1` ULP ≤1e-15（INV-3 v1.3） | 通过 |
| T018-3 | 三类缺失面板 | 首行缺失 / 中段缺失 / 整列缺失 与批量逐位一致 | 通过 |
| T018-4a | 直调 `StaticFactorPipeline.fit(keep_intermediate=False)` | 正常返回；`_intermediate_data == {}` | 通过 |
| T018-4b | 顶层 `fit(keep_intermediate=False)` | `get_intermediate_data() == {}`；缺省 `True` 时 5 键齐全 | 通过 |
| T018-5 | 不支持项 | 五处各抛 `StreamingUnsupportedError`（消息含 step 名） | 通过 |
| T018-6 | 轴向前置 + imputer 关闭 | 非单调 / 重复索引抛错；`enabled=False` 与原值一致 | 通过 |
| T018-7 | 多因子编排 | 2 因子逐位一致 | 通过 |
| T018-8 | `sink` 一致性 | 分块写与内存版逐位一致；块数守恒 | 通过 |
| T018-9 | 非 `float64` 输入 | `input_dtype_cast=True` 且与「转换后批量」逐位一致 | 通过 |
| T018-10 | 默认路径零变更 | 缺省 `keep_intermediate` 时 5 键齐全 + 与流式逐位一致 | 通过 |
| T018-11 | 版本一致性 | `factor_pipeline.__version__` = pyproject；4 个源文件含同版本；缓存两版本不变 | 通过 |
| T018-12 | `StreamingLimits` | 六字段默认值与 DESIGN §6 一致 | 通过 |
| T018-13 | carry 只存原始值 | 首行缺失场景与批量 `ffill` 逐位一致；状态值来自原始面板 | 通过 |

> 读数：`python -m pytest tests/test_p018_streaming.py -q` → **13 passed**（5.72 s；2026-12-15）。

---

## §4 不变式验收（INV-1~15）

| INV | 判据 | 状态 |
|---|---|---|
| INV-1 默认路径逐位不变 | 默认 SHA `82728CE1…` + golden + T018-10 | 部分（T018-10 通过；A/B 三方 SHA 一致 `597979DC…` 证明零影响；历史锚点 `82728CE1…` 失效为前置，见 G4/§5.3） |
| INV-2 流式零副本 | T018-4a/4b | 通过 |
| INV-3 五步逐位 | T018-1/2/3/7/9 | 通过（`W≥2` 逐位；`W=1` ULP ≤1e-15） |
| INV-4 carry 只存原始值 | T018-3 + T018-13 | 通过 |
| INV-5 形状/轴序/dtype | T018-9 + 列序断言（T018-1/7） | 通过 |
| INV-6 不支持即失败 | T018-5/6 | 通过 |
| INV-7 缓存契约不变 | `streaming.py` 无缓存 import；`factor_cache.py` / `cache_manager.py` 零改动 | 通过（E3 代码审查） |
| INV-8 零新增依赖 | `pyproject.toml` 依赖段零改动（仅版本号） | 通过 |
| INV-9 收益阈值 | `compare.ratio` | **失败**（正式口径 ratio **0.6824 > 0.60**；归因 fit 侧下界 987.4 MB；用户 2026-12-15 批准保留 opt-in 并登记偏离，见 §5.3） |
| INV-10 落盘增量 | T018-8 | 通过 |
| INV-11 异常安全 | T018-8 一致性；**原子写（`*.tmp`→`os.replace`）由调用方 sink 实现，本通道未内建** | 部分（IMPLEMENTATION §4 映射已降级，Step 10 P2） |
| INV-12 无新默认开关 | `git diff` 无 dataclass 字段增删 | 通过 |
| INV-13 诊断边界 | T018-4b + docstring | 通过 |
| INV-14 轴向 | T018-6 | 通过 |
| INV-15 可回退 | IMPLEMENTATION §6 五步可执行（E4 文档比对） | 通过 |

---

## §5 门禁与统计

| 门禁 | 命令 | 判据 | 状态 |
|---|---|---|---|
| G1 新增用例 | `python -m pytest tests/test_p018_streaming.py -q` | ≥12 passed / 0 failed | 通过（**13 passed**，5.72 s） |
| G2 定向回归 | `python -m pytest tests/test_backtest/test_p0_parallel.py tests/test_p042b_ci_adapters.py tests/test_p042c_static_gate_tightening.py tests/test_p042d_ruff_wide_rules.py tests/test_fix3_version_unification.py -q` | 0 failed | 通过（**72 passed**；`test_p0_parallel.py` 1 skipped 为既有 `importorskip("Factor_Trading_v3_0")`，RULE-3 既有隔离） |
| G3 全量回归 | `python -m pytest tests -q` | 0 新增失败（基线 2595/36/0） | 通过（**2608 passed / 36 skipped / 0 failed**，950.48 s；= 基线 2595 + 新增 13，计数守恒） |
| G4 默认路径 SHA | 默认校准双跑 + HEAD A/B | `82728CE1…` 逐位一致；本批零影响 | 部分（确定性 run1=run2=run3=`597979DC…`；A/B（HEAD `pipelines_v2.py`）SHA 相同 → P-018 零影响；`82728CE1…` 为 2026-11-23 旧工件锚点、早于 v3.14.0 成本口径切换，**前置失效**） |
| G5 ruff | `python -m ruff check ...` | 0 error | N/A（本机解释器未安装 ruff；以 `p042d` 静态守卫（E722/F841/F401/E402 正则）+ 新增文件人工复核替代） |

**§5.1 汇总（逐行计数，RULE-2）**

| 维度 | 通过 | 部分 | 待验证 | N/A | 失败 |
|---|---|---|---|---|---|
| §2 任务级 E0-E5 | 5（E0/E1/E2/E3/E4） | 1（E5） | 0 | 0 | 0 |
| §3 用例 T018-1~13（含 4a/4b，14 行） | 14 | 0 | 0 | 0 | 0 |
| §4 不变式 INV-1~15 | 12 | 2（INV-1/11） | 0 | 0 | 1（INV-9） |
| §5 门禁 G1-G5 | 3（G1/G2/G3） | 1（G4） | 0 | 1（G5） | 0 |
| §6 回退确认 B-1~B-3 | 3 | 0 | 0 | 0 | 0 |
| **合计（43 项）** | **37** | **4** | **0** | **1** | **1** |

> 结论：**验收完成，含 1 项预注册门禁未达（INV-9）**——代码与用例侧 0 失败；该门禁未达经用户 2026-12-15 批准「保留 opt-in + 登记偏离」（§5.3），非默认通过；INV-1/G4 的 SHA 锚点失效属前置（旧工件早于 v3.14.0），P-018 零影响由 A/B 三方一致证明。
> 计数订正：前一版「42 项」漏计 T018-4b，本版按逐行重数为 **43 项**（§3 由 13 改 14、§2/§4/§5 状态随 T2.5 更新）。

**§5.2 内存读数（`out/p018_streaming_*.json`）**

| 档位 | 模式 | tracemalloc 中位 | RSS 中位 | 墙钟中位 | ratio | speed_ratio |
|---|---|---|---|---|---|---|
| quick（300×1000×4，repeat 3） | baseline | 220.0925 MB | 492.832 MB | 45.1528 s | — | — |
| quick（同上，window=60，repeat 3） | streaming | 134.1871 MB | 421.3047 MB | 59.3875 s | 0.6097（F） | 1.3153 |
| **全规模（1475×5688×1，repeat 3）** | **baseline** | **1412.1661 MB**（max 1436.0261） | 1626.0938 MB | 42.7411 s | — | — |
| **全规模（同上，window=60，repeat 3）** | **streaming** | **963.602 MB**（max 987.4065） | 1274.457 MB | 119.0855 s | **0.6824（F）** | **2.7862（>1.5，已披露）** |
| 全规模（1475×5688×4，repeat 1，口径外扩展读数） | baseline | 5703.316 MB | 6384.793 MB | 321.607 s | — | — |
| 全规模（同上，window=60，repeat 1） | streaming | 3174.8689 MB | 3927.0977 MB | 625.8099 s | 0.5567（口径外） | 1.9459（已披露） |

> **口径说明**：INV-9 预注册以「单因子、≥3 次取中位数、tracemalloc 含 fit 侧」为主判据 → 正式读数 **0.6824（F）**；4 因子单次读数 0.5567 仅为扩展读数，**不得**用于宣称达标（Step 10 审计 A-P1 的处置结论）。

**§5.3 T2.5 裁决记录（2026-12-15）**

- **正式读数**（工件 `out/p018_streaming_{baseline,streaming}_full_f1.json`）：baseline 1412.1661 MB / streaming 963.602 MB → **ratio 0.6824**（阈值 ≤0.60；降幅 31.8% < 40%）；`speed_ratio` 2.7862（已披露）。
- **归因诊断**（临时脚本，不入仓；同面板 1 因子）：流式 fit 侧 **987.4 MB**、transform 侧 **96.8 MB**（输出 64 MB）；批量 fit 侧 1219.7 MB、transform 侧 385.0 MB。→ transform 侧已达理论下界（96.8 vs 64 MB），**总峰值被 fit 侧锁定**；fit 侧临时量属 `adapters/**` 范畴，本批约束内不可消除 → 0.6824 为结构性下界，非实现缺陷。
- **裁决**：按 DESIGN §5.4/§12 预注册规则，未达标应回退 D；**用户 2026-12-15 明确批准「保留 opt-in 能力 + 登记偏离」**，理由：能力已通过逐位等价（T018-1~13）、默认路径零影响、删除成本高于保留。
- **偏离条款**：INV-9 判据保持原文（不重定义阈值）；本批以「**未达标但保留**」结案，任何对外结论不得声称「内存收益达标 / 下降 ≥40%」；引用时须同时给出 0.6824 与 fit 侧下界。
- **后续触发**：如另开 fit 侧批次（需改 `adapters/**`）并取得新读数，可重议 INV-9。

---

## §6 回退确认

| 项 | 内容 | 状态 |
|---|---|---|
| B-1 | 删除 3 个新增文件 + `git checkout -- pipelines_v2.py` | 通过（E4：命令与文件面核对可执行；用户选择保留，未实际执行） |
| B-2 | 版本锚点回退 3.18.0 → 3.17.2（11 pin + 4 守卫）+ README/CHANGELOG 块删除 | 通过（E4 同上） |
| B-3 | 删除 `out/p018_streaming_*.json`；台账版本指针回退 | 通过（E4） |

---

## §7 Step 10 ADD 审计记录（2026-12-15）

**方式**：独立只读审计子代理（general-purpose，未参与撰写/实施，未运行脚本）；主代理回源确认后采纳。**同基座降级**：不构成 RULE-5 异构审计。

**结论**：**1×P1 / 4×P2 / 9×P3**，判定 **PARTIAL（有条件通过）**。处置如下：

| # | 级 | 发现 | 处置 |
|---|---|---|---|
| A-P1 | **P1** | 全规模读数 `repeat=1` 且 4 因子，偏离 INV-9 预注册「≥3 次、单因子主判据」；quick 三次基线极差 9.4% → 单次 0.5567 可能翻转 | **已复测并裁决**：单因子 + repeat 3 → **0.6824（F）**；经用户 2026-12-15 批准「保留 opt-in + 登记偏离」（§5.3）；E4 改「通过（裁决完成）」、INV-9 改「失败（偏离批准）」 |
| A-P2-1 | P2 | README/CHANGELOG 声称默认 SHA 不变，而 G4 未验证 | 已改为实际读数：三跑 `597979DC…` 一致 + HEAD A/B 零影响；`82728CE1…` 为旧工件前置失效（G4） |
| A-P2-2 | P2 | E3 标「通过」但 streaming quick 退出码 2 | 最终裁定 E3 = 通过（三 mode 工件齐备、`equivalence_pass=true`；退出码 2 属相对门禁语义，读数见 §5.2/§5.3） |
| A-P2-3 | P2 | §5.1 汇总「0 通过」与正文矛盾（RULE-2） | 已改为逐行计数表；本版重数 **43 项 = 37/4/0/1/1**（含 T018-4b 订正） |
| A-P2-4 | P2 | INV-11 原子写在 IMPLEMENTATION 记为已实现，代码无 `*.tmp`/`os.replace` | IMPLEMENTATION §4 映射与 CHECKLIST 均降级为「由调用方 sink 实现」 |
| A-P3-1 | P3 | 多处引用 DESIGN v1.2（实为 v1.3） | 已改（`streaming.py` / 测试 / CHECKLIST / IMPLEMENTATION；现指向 v1.4） |
| A-P3-2 | P3 | DESIGN 接口面缺 `imputer` / `report` / `reports` 参数 | DESIGN v1.3 已同步签名（现行 v1.4） |
| A-P3-3 | P3 | neutralizer 分块告警口径差异未写进 docstring | 已补 docstring |
| A-P3-4 | P3 | 「两处 hunk」实为 4 个 hunk；`grep keep_intermediate` 命中 6 行 | IMPLEMENTATION 已订正 |
| A-P3-5 | P3 | T018-11 覆盖 5 文件 vs 文档称 12 | 已统一为「5 文件 + 4 守卫测试分担」 |
| A-P3-6 | P3 | 文档列 `--date-range` 但脚本无此参数 | 已标注「未实现（合成面板为主，真实面板留 T2.5+）」 |
| A-P3-7 | P3 | CHECKLIST 状态词「部分」超词表、引用不存在的 §5.2 | 已补 §5.2 并在 §1 扩充状态词 |
| A-P3-8 | P3 | `peak_block_bytes` 称为「实测」实为公式 | DESIGN/代码注释已改为「理论值」 |
