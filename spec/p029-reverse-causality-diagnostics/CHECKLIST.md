# 审查验收 Checklist：P-029 反向因果诊断（lead-lag / pre-trend / PIT 审计）

---

id: p029-reverse-causality-diagnostics-CHECKLIST
type: design
version: 1.3
status: final
date: 2026-12-08
depends: [p029-reverse-causality-diagnostics-IMPLEMENTATION, p029-reverse-causality-diagnostics-DESIGN]
upstream: null
---

> **Feature**：独立只读脚本 `scripts/p029_reverse_causality.py`——lead-lag 双侧剖面（HAC / block bootstrap）、pre-trend 暴露与溢价漂移、PIT 五项审计；不接 `fit/transform`、默认关、零新增依赖、结论三态、**不升版本**（保持 3.17.1）。
> **状态**：final（v1.3，2026-12-08：Step 10 ADD 审计 **PASS_WITH_FIXES（0×P1 / 3×P2 / 6×P3）**、质量分 **4.6/5 档位 A**——S10-1~S10-9 全部处置，记录 §10.2；**72/72 通过，验收通过**。v1.2 为 Step 9 回填：红 15F/1P → 绿 16P；全量 2554/36/0（1384.05 s））
> **Spec 步骤**：Step 7-8, 9, 10
> **基于实施**：[IMPLEMENTATION.md](./IMPLEMENTATION.md)（v1.1 verified）
> **基于设计**：[DESIGN.md](./DESIGN.md)（v1.1 verified）
> **基于调研**：[RESEARCH.md](./RESEARCH.md)（v1.1 verified）
> **测试入口**：`python -m pytest`

> 口径：**测试方法 = DoR，通过条件 = DoD**；每项必须有可重放证据出口，禁止无证据 ☑。

---

## 0. 验收映射（DESIGN 决策 → 本清单）

| DESIGN | 本清单落点 |
|---|---|
| D1 独立脚本 + 测试落点 | F-01、I-01、I-03、I-10、N-01 |
| D2 数据源固定 + 缺文件 exit 2 | F-02、F-03、E-01、E-02 |
| D3 lead-lag k≥1 双侧、k=0 仅展示 | F-04、F-13、N-03 |
| D4 HAC 默认 + bootstrap 可选 + seed 固定 | F-05、F-10、F-11、K-03 |
| D5 三态连续 2 lag | F-06~F-09、F-12、N-04 |
| D6 pre-trend 暴露/溢价双读数 + 阈值 | F-14、F-15、N-04 |
| D7 PIT 五项 checks + 三态 | F-16~F-19、F-23、E-04、E-05、N-06 |
| D8 JSON 五顶层键 + NaN→null + disclosure | F-20、F-22、I-04、I-05、N-05、N-10 |
| D9 exit 0/2/3/4 | E-01~E-03、E-08、I-08 |
| D10 T029-1~16 | F-06~F-21、C-4、C-5 |
| D11 不升版本 | F-24、K-01、K-02、K-05 |
| D12 disclaimer + 文档边界 | F-22、C-7、K-05 |

### 0.1 派生需求登记

| # | 派生需求 | 来源 | 验收落点 |
|---|---|---|---|
| D-029-1 | 夹具细化：T029-1 seed=102（101 有孤立显著）；T029-2/3 改 AR(1) 持续过程以适配连续 2 lag 规则；T029-5 按 lag=1 行口径断言 | Step 5 预验证 / Step 6 F-1 | F-06~F-10、C-4 |
| D-029-2 | 加法键申报：rows `ci_source`、bootstrap 模式 `bootstrap_ci_low/high`、pre-trend `n_unique`；`classify_pit` 内部键不外泄 | Step 6 F-2 | I-04、I-06 |
| D-029-3 | INV-9 守护排查：既有全仓扫描守卫（p042a/p042c/p042d/execution_architecture）不枚举 `scripts/` | Step 6 核验 | N-09、K-04 |
| D-029-4 | PIT 当前树预期 `not_supported`（list_date 1682/5569 违例），不是 `undetermined` | Step 4 S4-1 | F-23、N-06 |
| D-029-5 | 实测行数 765（非估算 620）；`json.dumps` 失败入口并入 except `(OSError, ValueError, TypeError)` | Step 6 F-3/F-4 | F-20、E-08 |

### 0.2 RESEARCH → DESIGN 追溯（C-1）

| RESEARCH | DESIGN |
|---|---|
| F-1 / F-2 / F-3 | D1（E4 不复用：联合 Wald、无逐 lag/HAC） |
| F-4 | D3 / D4（无 lead-lag 剖面） |
| F-5 | D6（无 pre-trend 实现） |
| F-6 | D7（执行层 PIT 契约不覆盖构造输入） |
| F-7 / F-8 | D7（因子加载无 `as_of`；价格有） |
| F-9 | D7（构造输入无公告日/修订日字段；raw 120 文件 0 个公告类列名） |
| F-10 | D3 / D6（时序约定 `factor[t] → returns[t+1]`；P-044 三口径） |
| F-11 | D4 / DESIGN §3.1（HAC 用 statsmodels、bootstrap numpy 自实现，零新增依赖） |
| D-1~D-6 | D2（数据源与窗口） |
| R-1 / R-2 | D7 / INV-6（变更时滞 81373/31d/1.05%） |
| R-4 / R-5 | D3 / D4（日频/月频 lead-lag 强度） |
| R-6 / R-7 | D6（暴露漂移 vs 溢价无漂移） |
| E-1~E-7 | D3 / D4 / D5 / D6 / D7（方法学锚点） |

## 1. 文档一致性验收（Step 8）

| # | 验收项 | 测试方法 | 通过条件 | 状态 | 证据 |
|---|---|---|---|---|---|
| C-1 | RESEARCH F-1~F-11 / R-1~R-7 → DESIGN D1~D12 可追溯 | 逐行比对 §0.2 交叉表 | 每条发现均有决策/边界与引用 | ☑ | S8 已复核 |
| C-2 | DESIGN D1-D12 ↔ IMPL I-1~I-12 ↔ 本清单 | 逐项比对 §0 映射 | D1-D12 全覆盖，无悬空 | ☑ | S8 已复核 |
| C-3 | 版本零改动 | grep `3.17.1` / `3.17.2` / `3.18.0` | 功能面仍 3.17.1；无新增版本块；11 pin + 2 守卫 + 1 文案零改动 | ☑ | S8 已复核（`git diff`） |
| C-4 | T029-1~16 ↔ DESIGN §5 / IMPL I-10 | 逐例比对 | 16 例一一对应；红 15/守护 1 | ☑ | S8 已复核 |
| C-5 | 红绿预算 | 数字核对 | 15 red / 1 guard；**2554 = 2538 + 16** | ☑ | S8 已复核 |
| C-6 | 术语一致 | grep 抽查 | `supported/not_supported/undetermined`、`drift_detected/no_drift`、`factor_to_return/return_to_factor`、exit 0/2/3/4、五顶层键无变体 | ☑ | S8 已复核 |
| C-7 | 四文档互链 | grep 链接目标 | RESEARCH/DESIGN/IMPL/CHECKLIST 互链均存在 | ☑ | S8 已复核 |
| C-8 | 版本链 | 读 front-matter | RESEARCH v1.1 / DESIGN v1.1 / IMPL v1.2 / CHECKLIST v1.3（Step 10 收口） | ☑ | Step 10 终检：四文档 front-matter 实读一致 |

## 2. 功能验收（Step 9 回填）

| # | 验收项 | 测试方法 | 通过条件 | 状态 | 证据 |
|---|---|---|---|---|---|
| F-01 | 独立脚本与 CLI | `python scripts/p029_reverse_causality.py --help`；grep 生产 | exit 0 列出全部参数；生产路径 0 引用 | ☑ | Step 9 已验收（`out/p029_step9_help.log`） |
| F-02 | 因子/价格加载 | 读码 + T029-15 | parquet/pkl 均可读；索引转 DatetimeIndex、列转 str、排序；freq 校验（daily ≤7d / monthly ≤45d） | ☑ | Step 9 已验收 |
| F-03 | 缺文件 exit 2 | 临时删路径调用 | 因子/价格缺失均 exit 2 + stderr 提示 | ☑ | Step 9 已验收（`out/p029_step9_exit.log`） |
| F-04 | lead-lag 结构 | T029-1 | rows 数 = 2×max_lag；`k=0` 仅在 `contemporaneous`、不进 rows | ☑ | Step 9 已验收（`out/p029_step9_green.log`） |
| F-05 | HAC 默认推断 | T029-2 | 每行 `beta/se/t/p/ci_low/ci_high/ci_source='hac'` 非空；`maxlags=n=399→5` | ☑ | Step 9 已验收 |
| F-06 | 独立序列 not_supported | T029-1（seed 102） | 双向 `not_supported`；20 个 CI 全跨 0 | ☑ | Step 9 已验收 |
| F-07 | 因子领先 supported | T029-2（seed 104） | f→r `supported`（lag2 corr 0.751 最强）；r→f `not_supported` | ☑ | Step 9 已验收 |
| F-08 | 收益领先 supported | T029-3（seed 104） | r→f `supported`（lag1 corr 0.722）；f→r `not_supported` | ☑ | Step 9 已验收 |
| F-09 | 双向反馈 supported | T029-4（seed 104） | 两方向均 `supported` | ☑ | Step 9 已验收 |
| F-10 | HAC 自相关膨胀 | T029-5（seed 105） | lag=1 行 HAC `se` 0.050326 > iid 0.049022；CI 宽 0.197272 > 0.192749 | ☑ | Step 9 已验收 |
| F-11 | bootstrap 确定性 | T029-6 | 同 seed 逐位相等；异 seed lag2 差 0.00394/0.00042 < 0.1 | ☑ | Step 9 已验收 |
| F-12 | 短样本 undetermined | T029-7（n=15） | 全 row `n<30`、CI null、双向 `undetermined` | ☑ | Step 9 已验收 |
| F-13 | 方向约定 | T029-8（seed 108） | lag2 corr 0.809 最大；lag1 \|corr\|=0.027 且 CI 跨 0 | ☑ | Step 9 已验收 |
| F-14 | pre-trend 双读数 | T029-9 | exposure `drift_detected`（R² 0.960/share 1.0/241 窗）；premium `no_drift`（0.0057/0.0） | ☑ | Step 9 已验收 |
| F-15 | 常数序列 no_drift | T029-10 | `n_windows=0`、`n_unique=1` → `no_drift`；短序列非常数 → `undetermined` | ☑ | Step 9 已验收 |
| F-16 | PIT list_date 违例 | T029-11 | checked=4 / violations=1 / sample 非空 → `not_supported` | ☑ | Step 9 已验收 |
| F-17 | PIT undetermined | T029-12 | 五布尔 + blocking 含 `factor_as_of_missing`/`provenance_unknown` | ☑ | Step 9 已验收 |
| F-18 | PIT supported | T029-13 | 五 checks 全 true、blocking=[] | ☑ | Step 9 已验收 |
| F-19 | 变更时滞口径 | T029-14 | n_stocks=4 / n_events=44 / median=31（29–32）/ share_le_5d=0 → suspicious 空 | ☑ | Step 9 已验收 |
| F-20 | CLI e2e | T029-15 | exit 0；五顶层键；rows=6；MD 计数 3+3；`NaN` 不出现；输入 SHA256 不变 | ☑ | Step 9 已验收 |
| F-21 | 静态守护 | T029-16 | 生产路径 grep `p029_reverse_causality` = 0（脚本未落地也可先绿） | ☑ | Step 9 已验收 |
| F-22 | 输出契约与披露 | 读 JSON | `meta.disclaimer` 非空；`meta.disclosure` 四字段（industry_control/style_control/industry_data_end/causal_claim） | ☑ | Step 9 已验收 |
| F-23 | E2 真实数据读数 | 默认因子 + `--raw-factor-path accounts_receiv.pkl` | PIT `not_supported`；list_date checked 5569 / violations 1682；变更 81373/31d/1.05% | ☑ | Step 9 已验收（`out/p029_reverse_causality.json`） |
| F-24 | ruff + 全量回归 | `ruff check .`；`python -m pytest` | `All checks passed!`；**2554 passed / 36 skipped / 0 failed** | ☑ | `All checks passed!`；**2554/36/0**（1384.05 s；`out/p029_step9_full.log`） |

## 3. 接口验收

| # | 验收项 | 通过条件 | 状态 | 证据 |
|---|---|---|---|---|
| I-01 | 14 个纯函数签名 | 与 DESIGN §3.2 逐一吻合；仅 `compute_market_return` 加 kw-only `min_cross_section`（已申报） | ☑ | Step 9 已验收（`inspect.signature`） |
| I-02 | CLI 参数/默认/校验 | 16 个参数默认值与 DESIGN §3.3 一致；6 项越界校验生效 | ☑ | Step 9 已验收（T029-15 + 负例） |
| I-03 | `__all__` 导出 | 14 项与实现一致 | ☑ | Step 9 已验收（读码） |
| I-04 | JSON 契约 | 五顶层键 + meta 14 字段 + verdicts 5 键；加法键 `ci_source`/`n_unique` 已申报 | ☑ | Step 9 已验收（T029-15） |
| I-05 | Markdown 一致性 | lead-lag 表行数 = JSON rows；pre-trend/PIT 表齐 | ☑ | Step 9 已验收（T029-15） |
| I-06 | `classify_pit` 内部键 | `list_date_violations` 仅内部判定、不出现在输出 `checks`（恰五键） | ☑ | Step 9 已验收（T029-15 payload） |
| I-07 | 零新增依赖 | 仅 numpy/pandas/statsmodels；requirements/lock diff 空 | ☑ | Step 9 已验收（`git diff`） |
| I-08 | 退出码契约 | 0 完成 / 2 数据错误 / 3 参数错误 / 4 未预期 | ☑ | Step 9 已验收（`out/p029_step9_exit.log`） |
| I-09 | 测试惰性加载 | 无顶层 import 脚本；T029-16 先绿 | ☑ | Step 9 已验收（读码 + 红跑） |
| I-10 | 脚本自包含 | 不 import 生产模块（唯一 `_audit_api_as_of` 签名审计，失败降级） | ☑ | Step 9 已验收（grep + T029-12） |

## 4. 不变式验收（DESIGN INV-1~10）

| # | 不变式 | 验证方法 | 状态 | 证据 |
|---|---|---|---|---|
| N-01 | INV-1 独立入口：生产 0 引用；脚本不 import 生产（PIT 审计除外） | Grep + T029-16 | ☑ | Step 9 已验收 |
| N-02 | INV-2 只读：数据 SHA256 不变；只写 `out/` 与 tmp | T029-15（SHA） | ☑ | Step 9 已验收 |
| N-03 | INV-3 时序：判定仅 `k>=1`；`k=0` 仅展示 | T029-2/3/8 | ☑ | Step 9 已验收 |
| N-04 | INV-4 三态规则冻结：lead-lag 连续 2 lag / pre-trend 0.5·0.1 / PIT 五 checks | T029-1~4/9/11~13 | ☑ | Step 9 已验收 |
| N-05 | INV-5 JSON 合法：`allow_nan=False`、NaN→null | T029-15 | ☑ | Step 9 已验收 |
| N-06 | INV-6 PIT 诚实：当前树 `list_date_ok=False`（1682/5569）→ `not_supported` | F-23 E2 真实运行 | ☑ | Step 9 已验收 |
| N-07 | INV-7 零新增依赖 | I-07 diff | ☑ | Step 9 已验收 |
| N-08 | INV-8 py310：`from __future__ import annotations`、无 3.11+ API | ruff/mypy target 3.10 + 语法扫描 | ☑ | Step 9 已验收 |
| N-09 | INV-9 默认路径零变更：`pipelines_v2.py` 0 引用；全量 2554/36/0 | Grep + 全量 | ☑ | 生产 0 引用（T029-16 绿、`git status` 无生产改动）；全量 2554/36/0 |
| N-10 | INV-10 输出契约稳定：五顶层键 + 词表；MD 行数与 JSON 一致 | T029-15 | ☑ | Step 9 已验收 |

## 5. 错误处理与边界

| # | 验收项 | 测试方法 | 通过条件 | 状态 | 证据 |
|---|---|---|---|---|---|
| E-01 | 非法 `--freq` | CLI 负例 | exit 3 | ☑ | Step 9 已验收 |
| E-02 | 参数越界（max-lag<1 / trend-window<10 / min-cross-section<10 / min-obs<10 / n-boot<50 / hac-maxlags<0） | CLI 负例 | 均 exit 3 + stderr | ☑ | Step 9 已验收 |
| E-03 | 未预期异常 | 注入异常调用 `main` | exit 4 + `[未预期异常]` | ☑ | Step 9 已验收 |
| E-04 | `list_date` 文件缺失 | 临时删路径 | `list_date.status='missing'` → blocking `list_date_missing` → `undetermined` | ☑ | Step 9 已验收 |
| E-05 | API 审计导入失败 | mock `importlib.import_module` 抛错 | `api.status='unavailable'`、`factor_as_of=False`、脚本不崩 | ☑ | Step 9 已验收 |
| E-06 | 空/单行面板 | 直接调 `_change_lag_stats` | `no_events`、不抛错（空面板/单行索引边界） | ☑ | Step 9 已验收 |
| E-07 | 零方差 lag | 常数序列调 `lead_lag_profile` | 该 lag 行全 null → `undetermined` | ☑ | Step 9 已验收 |
| E-08 | 写出失败 | 只读目录作 `--output-json` | exit 2 + `[写出失败]`；dumps ValueError 同分支 | ☑ | Step 9 已验收 |

## 6. 性能

| # | 验收项 | 测试方法 | 通过条件 | 状态 | 证据 |
|---|---|---|---|---|---|
| P-01 | E2 真实数据耗时 | 手工计时（默认因子 + raw 单文件） | ≤ 300 s（含 PIT 全列扫描与 API 审计） | ☑ | Step 9 已验收（`out/p029_step9_perf.log`） |
| P-02 | 全量 pytest 时长 | 记录日志 | 记录值，不设硬门槛（基线 P-037 1644.67 s） | ☑ | **1384.05 s**（`out/p029_step9_full.log`） |

## 7. 兼容性

| # | 验收项 | 测试方法 | 通过条件 | 状态 | 证据 |
|---|---|---|---|---|---|
| K-01 | 版本零改动 | grep `3.17.1` | **11 pin**（pyproject / `__init__` / config_v2 / reporting / 2 处 EXPECTED_VERSION / README / CHANGELOG / p042a·p042b·p042c 三个版本守卫）+ **2 守卫**（P-042d test_07/test_09）+ 1 文案（`tests/test_p042a_types_config_cleanup.py` L250 措辞），全部保持 3.17.1；无 3.17.2 | ☑ | Step 9 已验收（`git diff`） |
| K-02 | 依赖锁 | `git diff -- requirements* pyproject.toml` | 空 | ☑ | Step 9 已验收 |
| K-03 | statsmodels HAC API | 本机 0.14.4 / lock 0.14.6 | `OLS.fit(cov_type='HAC', cov_kwds={'maxlags': m})` + `conf_int()` 均可用 | ☑ | Step 9 已验收（smoke） |
| K-04 | 生产路径 | grep `pipelines_v2.py` / `backtest/` / `modules/` | `p029_reverse_causality` 0 命中 | ☑ | Step 9 已验收 |
| K-05 | README/CHANGELOG | `git diff -- README.md CHANGELOG.md` | 空（D12：不占生产入口版面） | ☑ | Step 9 已验收 |
| K-06 | 数据只读/缓存键 | `git status` + E: 文件 mtime | 数据文件未被写；缓存键无变更 | ☑ | Step 9 已验收 |

## 8. ADD 审计（Step 10 回填）

| # | 审计项 | 测试方法 | 通过条件 | 状态 | 证据 |
|---|---|---|---|---|---|
| A-01 | 可测试约束 | 逐 D 决策检索测试 ID/命令 | D1-D12 每项有测试或命令承载，无空转用例 | ☑ | Step 10：D→测试映射 12/12（D1→T029-15/16+K-04，D2→T029-15+F-03，D3→T029-1/2/3/8，D4→T029-5/6，D5→T029-1~4/7，D6→T029-9/10，D7→T029-11~14，D8→T029-15，D9→E-01~03+CLI 负例，D10→探针 0 处 E: 引用，D11→T029-16+git 4 项，D12→disclosure+K-05）；`out/p029_step10_check.json` |
| A-02 | 模块映射 | F→D→I→本清单反向索引 | 双向完整 | ☑ | Step 10：§0 落点/§0.1 派生/§0.2 追溯全部实存，悬空 0 |
| A-03 | 接口契约 | 代码-测试-文档三方比对 | 14 签名 / CLI / 五顶层键 / 加法键申报与代码一致 | ☑ | Step 10：ast 比对 14 签名（唯一差异=两处已申报）、CLI 16 参数、rows 20（10+10）、MD 57 行、Step 9 两修正三文档一致 |
| A-04 | 修正阻断项 | 汇总 Step 4/6/8/9 复核表 | P1/P2 全闭合；P3 修复或披露 | ☑ | Step 10：S4-1~9 / F-1~F-4 / S8-1~10 / Step 9 两口径修正全闭合；S10-1~S10-9 处置见 §10.2 |

## 9. Step 8 一致性复核记录（2026-12-08）

**方式**：独立只读子代理（general-purpose，未参与撰写、未改写文件）执行 A-D 核验：A 机械校验（front-matter、72 项编号连续性、§0 映射悬空、关键读数共现、术语词表、26 个互链）+ B 组 14 签名 ast 解析、CLI 16 参数比对、JSON 契约、算法逐条、T029 三文档对齐 + C 组 RESEARCH 承接抽查。**判定 PASS_WITH_FIXES（0×P1 / 1×P2 / 9×P3）**；主代理逐条回源核验后全部采信并订正。

| 编号 | 等级 | 发现（证据） | 处置 |
|---|---|---|---|
| S8-1 | **P2** | I-02 写「17 个参数」，DESIGN §3.3 表实测 16 行、IMPL `_build_parser` 实测 16 个 add_argument（ast 解析） | 改为 16 |
| S8-2 | P3 | DESIGN §5 T029-1/2/3/14 仍写 seed=101/系数 0.6 白噪声/median≈30（IMPL I-11 已订正为 102/AR(1)/29–32） | DESIGN §5 加「夹具细化见 IMPL I-11」注记 |
| S8-3 | P3 | DESIGN §6 INV-1 验证列写 T029-15，生产 0 引用实为 T029-16 承载 | DESIGN 改 T029-16 |
| S8-4 | P3 | DESIGN §4.3 代码块 `classify_lead_lag(rows, direction)` 缺 kw-only `*`（§3.2 有） | DESIGN §4.3 补 `*` |
| S8-5 | P3 | §0.2「F-9/F-10/F-11 → D7」过粗（F-10 时序约定应落 D3/D6；F-11 零依赖应落 D4/§3.1） | 拆为三行 |
| S8-6 | P3 | DESIGN §3.4 示例漏 `share_le_30d` 与各段 `status`；raw_input 示例嵌套而 IMPL 拍平；`rule` 未注明 both 判定用 HAC | IMPL I-1 申报注补列（语义均由 §3.3/§4.5 支撑） |
| S8-7 | P3 | K-01「1 文案」未点名文件 | 点名 `tests/test_p042a_types_config_cleanup.py` L250 |
| S8-8 | P3 | §8 A-01~A-04 缺「测试方法」列，与文首 DoR 口径不完全一致 | 补方法列 |
| S8-9 | P3 | N-03 验证列多列 T029-13（PIT 用例，不验证 k≥1） | 删 T029-13 |
| S8-10 | P3 | docs/PROGRESS.md P2 汇总行 P-029 状态滞后（仍写待 Step 5） | 顺带同步（非四文档范围） |

**核验读数（复核员）**：72 项编号连续无缺漏、§0 映射悬空 **0**、四文档关键读数共现零冲突（2554/2538/1682/5569/81373/31d/1.05%/红15守护1/exit 0-2-3-4/五顶层键）、术语无第四变体、26 互链 0 悬空；14 签名唯一差异 = 已申报 `compute_market_return(min_cross_section)`；D1-D12 落点 12/12 无矛盾；INV↔N 10/10；T029-1~16 三文档对齐（断言一致，夹具细化已在 IMPL 申报）；RESEARCH §6.1 方案 A ↔ D1、U-1~U-8 ↔ DESIGN §10 一致。

**判定 PASS_WITH_FIXES（1×P2 + 9×P3 全部就地订正）→ CHECKLIST v1.1 verified，可进 Step 9。**

### 9.1 Step 9 TDD 实施记录（2026-12-08）

| 检查 | 命令 | 读数 | 证据 |
|---|---|---|---|
| 红态 | 新增 T029 文件（脚本未落地） | **15 failed / 1 passed**（仅 T029-16 守护绿） | 终端实测 |
| 绿态 | `pytest tests/test_backtest/test_p029_reverse_causality.py -q` | **16 passed**（1.14 s） | `out/p029_step9_green.log` |
| 静态门禁 | `ruff check .` | `All checks passed!` | 终端 |
| CLI 退出码 | `--help` / 非法 freq / max-lag 0 / n-boot 10 / min-obs 5 / 缺文件 | **0 / 3 / 3 / 3 / 3 / 2** | 终端 |
| E2 真实读数 | 默认因子 + `--raw-factor-path accounts_receiv.pkl` | list_date **5569/1682**；change_lag **5689/81373/31.0/1.05%**；raw 全列 **5723/82411**/31.0；blocking **4 项**（list_date_violation / factor_as_of_missing / provenance_unknown / early_share_above_threshold，share 1.05%>1% 阈值）；verdicts：lead-lag 双向 `not_supported`、exposure `drift_detected`、premium `no_drift`、PIT `not_supported` | `out/p029_reverse_causality.json` / `.md`（MD 57 行） |
| P-01 | `Measure-Command` 单次 E2 | **19.54 s**（≤300 s） | `out/p029_step9_perf.log` |
| 全量 | `python -m pytest` | **2554 passed / 36 skipped / 0 failed**（1384.05 s） | `out/p029_step9_full.log` |

> **证据时序披露（Step 10 S10-7）**：`out/p029_step9_red.log` 为**事后重放补证**（先绿后临时改名脚本重放红态再恢复，mtime 19:04 > full 19:04 > green 18:43）；原始红跑 15F/1P 在终端完成（0.57 s，读数一致）。脚本恢复完整（SHA256 `96dbe6c5…`、ruff 绿、无 .bak 残留、git status 恰 4 项）。Step 10 处置后复跑定向 **16 passed**（1.46 s，含 S10-8 守护扩展）。

**Step 9 口径修正**（真实数据暴露、合成夹具未覆盖）：
1. `run()` 原将对齐后面板（5684 列）传给 `pit_audit` → change_lag 76381/0.95%，与 R-1 不符。修正为传**原始因子面板**（6231 列），并新增 kw-only `list_date_stocks` 使上市日检查限制在价格交集（checked 5569）。
2. `_change_lag_stats` 去掉多余的 `changed.iloc[0] = False`，恢复 DESIGN §4.5 冻结口径（首日计入长度、随后丢弃首个事件）→ **81373/31.0/1.05%**；T029-14 `n_events` 40→44。

**判定**：Step 9 完成；F/I/N/E/P/K 共 68 项回填 ☑（累计 68/72），A-01~A-04 待 Step 10。CHECKLIST v1.2 verified。

## 10. 统计与验收结论

### 10.1 统计（Step 9 回填，Step 10 收口）

| 类别 | 项数 | 通过 | 失败 | 待办 |
|---|---:|---:|---:|---:|
| 文档一致性 C | 8 | 8 | 0 | 0 |
| 功能 F | 24 | 24 | 0 | 0 |
| 接口 I | 10 | 10 | 0 | 0 |
| 不变式 N | 10 | 10 | 0 | 0 |
| 错误处理 E | 8 | 8 | 0 | 0 |
| 性能 P | 2 | 2 | 0 | 0 |
| 兼容性 K | 6 | 6 | 0 | 0 |
| ADD A | 4 | 4 | 0 | 0 |
| **合计** | **72** | **72** | **0** | **0** |

### 10.2 Step 10 ADD 审计与验收结论（2026-12-08）

**方式**：独立只读子代理（general-purpose，未参与撰写与实施）执行 ADD 四项 + Iron Law 四类盲区 + 证据矩阵 + 代码-文档一致性机械比对（`out/p029_step10_check.py/json`；签名/CLI/seed/SHA 全量比对；定向复跑 16 passed + ruff + 退出码复证）。**判定 PASS_WITH_FIXES（0×P1 / 3×P2 / 6×P3）**，主代理逐条回源核验后全部处置。

| 编号 | 等级 | 发现（证据） | 处置 |
|---|---|---|---|
| S10-1 | **P2** | IMPL §9 / CHECKLIST §9.1 E2 行混录修正前后两次运行：raw 记 5719/78323（工件实为 **5723/82411**）、blocking 记 3 项（工件实为 **4 项**，early_share 1.05%>1% → `early_share_ok=False`，与 DESIGN §3.4 示例一致） | 两文档按最终工件订正 |
| S10-2 | **P2** | F-01/F-03/I-08 引用 `p029_step9_help.log` / `p029_step9_exit.log` / `p029_step9_ruff.log` 三文件不存在（悬空证据出口） | 补生成三日志（exit 3×7+2、ruff `All checks passed!`） |
| S10-3 | **P2** | IMPL I-10 测试全文残留 `n_events == 40`（现行断言 44） | 同步为 44 |
| S10-4 | P3 | E-06 通过条件引用已删除的 `changed.iloc[0]` 边界 | 改「空面板/单行索引边界」 |
| S10-5 | P3 | PROGRESS P2 汇总行滞后（仍写 Step 1-8/v1.1） | 同步 done + v1.3 |
| S10-6 | P3 | §9.1 绿态时长 1.03–1.09s 与工件 1.14s 不一致 | 统一 1.14 s |
| S10-7 | P3 | 红态日志为事后重放补证未披露 | §9.1 加时序披露句 |
| S10-8 | P3 | T029-16 守护仅覆盖 4 个根文件，另有 11 个根 .py 未覆盖（当前 0 违例） | 守护扩为 `ROOT.glob("*.py")` 全根扫描；IMPL I-10 同步；复跑 **16 passed**（1.46 s）+ ruff 绿 |
| S10-9 | P3 | C-8 版本链快照滞后 | 更新 IMPL v1.2 / CHECKLIST v1.3 |

**A-01~A-04**：A-01 通过（D1-D12 → 测试/命令映射 12/12，无空转/恒真用例；T029-1 seed 101→102 经探针校准具区分力）；A-02 通过（§0/§0.1/§0.2 落点全部实存，悬空 0）；A-03 通过（ast 比对 14 签名唯一差异=两处已申报；CLI 16 参数；JSON/MD 契约全实证；Step 9 两修正三文档一致）；A-04 通过（S4-1~9 / F-1~F-4 / S8-1~10 / Step 9 两口径修正全部闭合，S10-1~S10-9 本步处置）。

**Iron Law 四类盲区**：① 恒真/重言——无（T029-12/13 断言 `pit_audit` 真实聚合逻辑；T029-16 真实负例守卫；每用例新模块无状态泄漏）；② 不可达分支——无死代码（`main` 的 `except SystemExit` 经 --help/--freq 实证可达；DataFrame 分支被 T029-15 与真实 list_date_df.pkl 命中）；③ 证据时序——自洽，red.log 属重放补证已按 S10-7 披露（脚本恢复完整、SHA 记录、无 .bak）；④ 夹具独立性——PASS（10 个 seed 全固定且与 I-11 一致；测试 0 处 E: 引用；SHA256 断言覆盖全部 3 个输入文件）。

**证据矩阵（RULE-6）**：红 15F/1P（`out/p029_step9_red.log`，重放）→ 绿 16P（`out/p029_step9_green.log`）→ 全量 **2554/36/0**（`out/p029_step9_full.log`，1384.05 s）；E2 **5569/1682 + 5689/81373/31.0/1.05%**（`out/p029_reverse_causality.json`）+ raw 全列 5723/82411；perf 19.54 s（`out/p029_step9_perf.log`）；CLI 退出码 3×7+2 + `--help`（`out/p029_step9_exit.log` / `p029_step9_help.log`）；ruff `All checks passed!`（`out/p029_step9_ruff.log`）；版本零改动（git 4 项、无 3.17.2）；R-2 子样本口径差异在 RESEARCH R-2 注记。

**判定 PASS_WITH_FIXES（3×P2 修复 / 6×P3 处置：7 修复 + 2 披露）→ CHECKLIST v1.3 final，72/72 通过，验收通过，P-029 → done。**

## 11. 后续批次登记

| # | 事项 | 触发 |
|---|---|---|
| G-1 | 多因子批量诊断与多重检验校正 | 若需要因子池层面的显著性结论 |
| G-2 | 行业/风格控制版 lead-lag | P-026 数据补齐（barra/行业 2023-06 后）后 |
| G-3 | 逐 lag 联合 Wald / Toda-Yamamoto 对照 | 若需与 E4 联合检验交叉验证 |
| G-4 | 月频 UTR 因子正式诊断 | 若 UTR 进入候选池 |
| G-5 | PIT 数据侧修复（上市前记录清除/`as_of` 接入） | 若 F-23/E2 读数被下游消费 → **已于 2026-12-08 升格立项 P-048；2026-12-13 完成 Stage B（v3.17.2：掩码 opt-in + provenance 六态；`as_of` 不实施，偏离已批准）** |
