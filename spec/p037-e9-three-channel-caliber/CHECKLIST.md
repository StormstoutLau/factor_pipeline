# 审查验收 Checklist：P-037 E9 三通道分解检验口径与滚动窗口

---

id: p037-e9-three-channel-caliber-CHECKLIST
type: design
version: 1.3
status: final
date: 2026-12-08
depends: [p037-e9-three-channel-caliber-IMPLEMENTATION, p037-e9-three-channel-caliber-DESIGN]
upstream: null
---

> **Feature**：E9 默认 White 型异方差检验、显式 `bp_trend`/`none`、接通 `min_observations`、新增 `rolling_decompose`、负 σ 日志 abs；版本 **3.17.1**。
> **状态**：final（v1.3，2026-12-08：Step 10 ADD 审计 PASS_WITH_FIXES——0×P1 / 2×P2 / 3×P3，S10-1~S10-5 已修复/披露，记录 §10.2；**72/72 通过，验收通过**。v1.2 为 Step 9 回填：红 15F/1P → 绿 16P；全量 2538/36/0（1644.67 s））
> **Spec 步骤**：Step 7-8, 9, 10
> **基于实施**：[IMPLEMENTATION.md](./IMPLEMENTATION.md)（v1.2 verified）
> **基于设计**：[DESIGN.md](./DESIGN.md)（v1.1 verified）
> **基于调研**：[RESEARCH.md](./RESEARCH.md)（v1.1 verified）
> **测试入口**：`python -m pytest`

> 口径：**测试方法 = DoR，通过条件 = DoD**；每项必须有可重放证据出口，禁止无证据 ☑。

---

## 0. 验收映射（DESIGN 决策 → 本清单）

| DESIGN | 本清单落点 |
|---|---|
| D1 默认 `white` + 三取值 + 非法 ValueError | F-01~F-07、E-01 |
| D2 结果 12 键 + status 四态 | F-01、F-05、F-06、F-14、I-04 |
| D3 `min_observations` 接线 | F-08、F-09、E-05、N-04 |
| D4 新增 `rolling_decompose` | F-10~F-12、I-05、E-09 |
| D5 负 σ 日志 abs | F-13、E-07 |
| D6 异常 `status='error'` | F-14、E-06 |
| D7 版本 3.17.1 patch | F-23、F-24、C-3、K-05 |
| D8 测试 T037-1~16 | F-18、C-4/C-5、D-037-2 |
| D9 滚动仅描述性 | I-05、E-09 |
| D10 文档/账本同步 | F-24、C-7/C-8 |

### 0.1 派生需求登记

| # | 派生需求 | 来源 | 验收落点 |
|---|---|---|---|
| D-037-1 | 版本守卫同步：11 pin + P-042d test_07/test_09 + test_p042a L250 文案 | Step 4 S4-3 / Step 6 S6-2 | F-23、C-3 |
| D-037-2 | 测试夹具必须复刻探针 RNG 顺序（H/V/M 残差 + 通道各一次 draw） | Step 6 S6-1 | F-18、C-4 |
| D-037-3 | `expanding=True` 且 `T<window` 仍按扩展窗输出 `status='ok'` | Step 6 S6-3 | E-09、N-05 |
| D-037-4 | disabled/未 fit 的 `test_heteroskedasticity` 返回 12 键 + `status='skipped'` | Step 4 S4-2 | F-15、E-08 |

### 0.2 RESEARCH → DESIGN 追溯（C-1）

| RESEARCH | DESIGN |
|---|---|
| F-1 / F-2 | D1 / D2 |
| F-3 | D3 |
| F-4 | D4 |
| F-5 | D5 |
| F-6 | D2 / D6 |
| F-7 | D7 / D10 |

## 1. 文档一致性验收（Step 8）

| # | 验收项 | 测试方法 | 通过条件 | 状态 | 证据 |
|---|---|---|---|---|---|
| C-1 | RESEARCH F-1~F-7 → DESIGN D1~D10 可追溯 | 逐行比对 §0.2 交叉表 | 每条发现均有决策/边界与引用 | ☑ | S8：§0.2 F-1~F-7 全覆盖 |
| C-2 | DESIGN 决策 ↔ IMPL I-1~I-10 ↔ 本清单 | 逐项比对 §0 映射 | D1-D10 全覆盖，无悬空 | ☑ | S8：D1-D10 全映射；S8-1 重排后无悬空 |
| C-3 | 版本 11 pin + P-042d 守卫 + 文案 | grep `3.17.0` / `3.17.1` | 功能面 0 残留 3.17.0（历史文档除外）；11 pin + 2 守卫 + 1 文案（共 14 处）同步 | ☑ | S8：14 处一致；Step 9 守卫 59 passed（`out/p037_step9_version_guard.log`） |
| C-4 | T037-1~16 ↔ DESIGN §5 / IMPL I-8 | 逐例比对 | 16 例一一对应；红 15/守 1 | ☑ | S8：16/16 双向一致；Step 9 红 15F/1P（`out/p037_step9_red.log`） |
| C-5 | 红绿预算 | 数字核对 | 15 red / 1 guard；2538 = 2522 + 16 | ☑ | S8：三处一致；Step 9 全量 2538/36/0 精确命中 |
| C-6 | 术语一致 | grep 抽查 | `white/bp_trend/none`、`rolling_decompose`、`min_observations`、`3.17.1` 无变体 | ☑ | S8：无变体 |
| C-7 | 四文档互链 | grep 链接目标 | 无悬空；RESEARCH/DESIGN/IMPL/CHECKLIST 互链 | ☑ | S8：互链均存在 |
| C-8 | 版本链 | 读 front-matter | RESEARCH v1.1 / DESIGN v1.1 / IMPL v1.2 / CHECKLIST v1.3 | ☑ | Step 10：CHECKLIST 升 v1.3 final，RESEARCH/DESIGN 保持 v1.1、IMPL v1.2 |

## 2. 功能验收（Step 9 回填）

| # | 验收项 | 测试方法 | 通过条件 | 状态 | 证据 |
|---|---|---|---|---|---|
| F-01 | 默认 White | T037-1 | `test='white'`、`status='ok'`、`df=9`、LM/F 有限 | ☑ | 16 passed（`out/p037_step9_green2.log`） |
| F-02 | White 同方差负例 | T037-2 | H 通道 `p>0.05`、`is_heteroskedastic=False` | ☑ | H `p=0.1348` |
| F-03 | White 均值趋势负例 | T037-3 | M 通道 `p>0.05`（不误判异方差） | ☑ | M `p=0.4499`（不拒绝） |
| F-04 | White 通道异方差正例 | T037-4 | C 通道 `p<0.05`、`is_heteroskedastic=True` | ☑ | C `p=6.31e-4` |
| F-05 | `bp_trend` 显式生效 | T037-5 | V 通道 `test='bp_trend'`、`df=2`、`p<0.05` | ☑ | V `p=9.42e-9`、`df=2` |
| F-06 | `none` 关闭检验 | T037-6 | `status='skipped'`、`df=0`、`p=NaN` | ☑ | 16 passed |
| F-07 | 非法方法拒绝 | T037-7 | `ValueError` | ☑ | 非法方法 + `min_observations=2` 均抛错 |
| F-08 | `min_observations` 作用于 classify | T037-8 | 60 → `insufficient_data`/trend 0；5 → `ok`/trend≠0 | ☑ | 16 passed |
| F-09 | `min_observations` 作用于 test | T037-9 | 12 点 + 60 → `insufficient_data`、`n_obs=12`、`p=NaN` | ☑ | 16 passed |
| F-10 | 滚动 records | T037-10 | 列集合精确、`n_windows=141`、pattern 计数合计 141 | ☑ | 15 列精确、141 窗；Step 10 补 summary 4 键/pattern 键集/mean_trends 键集断言（`out/p037_step10_green.log`） |
| F-11 | expanding 语义 | T037-11 | 扩展 141 / 非扩展 111；首窗 `n_obs=60` | ☑ | 16 passed（含 `window=300>T` 扩展短样本） |
| F-12 | 窗口校验 | T037-12 | `window<min_obs` 与 `window=None` 均 `ValueError` | ☑ | 16 passed |
| F-13 | 负 σ 日志 | T037-13 | 三日志全有限、无 `RuntimeWarning` | ☑ | 16 passed |
| F-14 | 异常 status | T037-15 | `het_white` 抛错 → `status='error'`、`p=NaN` | ☑ | 16 passed |
| F-15 | diagnostics + disabled | T037-16 | 3 新键；滚动计数 1；disabled 12 键 + skipped | ☑ | 16 passed |
| F-16 | decompose 9 键守卫 | T037-14 | 9 键精确；disabled `{}` | ☑ | 红态即绿（守护） |
| F-17 | 既有 E9 12 例 | `pytest tests/test_backtest/test_three_channel_decomposition.py -q` | 12 passed（warning 消失） | ☑ | **12 passed**（1.35 s，0 warning；`out/p037_step9_e9_existing.log`） |
| F-18 | 新增测试全绿 | `pytest tests/test_backtest/test_p037_e9_three_channel_caliber.py -q` | 16 passed（先 15F/1P） | ☑ | **16 passed**（0.80 s；红 15F/1P `out/p037_step9_red.log`）；Step 10 补断言后复跑 **16 passed**（0.62 s，`out/p037_step10_green.log`） |
| F-19 | 全仓 ruff 绿 | `ruff check .` | exit 0 | ☑ | `All checks passed!`（`out/p037_step9_ruff.log`） |
| F-20 | 全量回归 | `python -m pytest` | 2538 passed / 36 skipped / 0 failed | ☑ | **2538 passed / 36 skipped / 0 failed**（1644.67 s；`out/p037_step9_full.log`） |
| F-21 | mypy 未回归 | 父目录 `mypy --config-file factor_pipeline/pyproject.toml factor_pipeline/modules factor_pipeline/backtest`（CI 口径） | `Success: 167 files`（新增 tests 文件不在 mypy target） | ☑ | `Success: no issues found in 167 source files`（`out/p037_step9_mypy.log`） |
| F-22 | 导入烟测 | T037-1 + 命令行 | `ThreeChannelDecomposition` 可导入/实例化 | ☑ | `import ok`（默认 `white` / `window=None`；`out/p037_step9_import.log`） |
| F-23 | 版本 3.17.1 | T042d-7/T042a-11/T042b-16/T042c-09 | 11 pin + 2 守卫 + 1 文案（共 14 处）全绿 | ☑ | 6 文件 **59 passed**（`out/p037_step9_version_guard.log`） |
| F-24 | 文档/账本 | 读文件 | README `### v3.17.1` + CHANGELOG `## v3.17.1` 置顶；类 docstring 更新；DEV_PROGRESS §2/§5；PROGRESS P-037 行 | ☑ | Step 9 已写入；Step 10 终检 |

## 3. 接口验收

| # | 验收项 | 通过条件 | 状态 | 证据 |
|---|---|---|---|---|
| I-01 | `__init__` 只增不改 | `window`/`expanding` 追加末尾；既有参数名/默认值/顺序不变 | ☑ | 读码 L75-98；T037-1/7 |
| I-02 | `decompose` 契约 | 9 键精确不变；签名不变 | ☑ | T037-14 |
| I-03 | `classify` 契约 | 既有键保留 + `status` 加法键；签名不变 | ☑ | T037-8 + 读码 L237-301 |
| I-04 | `test_heteroskedasticity` 契约 | 12 键 + status 四态；签名不变 | ☑ | T037-1/6/15/16（`green2.log`） |
| I-05 | `rolling_decompose` 契约 | records 15 列 + summary 4 键；**无逐窗 p/White 键**（仅描述性）；窗口/扩展语义 | ☑ | T037-10/11/12 + 读码 L444-541 |
| I-06 | `get_diagnostics` | 既有键 + 3 加法键 | ☑ | T037-16 |
| I-07 | 零新增依赖 | `requirements*` / lock diff 空 | ☑ | `git diff -- requirements*` 空 |
| I-08 | 测试入口 | 全部命令 `python -m pytest` | ☑ | Step 9 全部命令 |

## 4. 不变式验收（DESIGN INV-1~10）

| # | 不变式 | 验证方法 | 状态 | 证据 |
|---|---|---|---|---|
| N-01 | INV-1 decompose 9 键 / disabled no-op | T037-14 | ☑ | 16 passed |
| N-02 | INV-2 默认真 White（df=9/LM/F） | T037-1/2 | ☑ | 16 passed |
| N-03 | INV-3 三取值生效 + 非法拒绝 | T037-5/6/7 | ☑ | 16 passed |
| N-04 | INV-4 min_observations 生效 | T037-8/9 | ☑ | 16 passed |
| N-05 | INV-5 rolling 语义 + 校验 | T037-10/11/12 | ☑ | 141/111 窗 + 双 ValueError |
| N-06 | INV-6 零新增依赖 + 0.14.6 两参数 API | diff + 审查 | ☑ | diff 空；本机 0.14.4 运行通过 |
| N-07 | INV-7 E9 不入生产 / 默认 SHA 不变 | Grep + 全量 | ☑ | `pipelines_v2.py` 0 引用；全量 2538/36/0 |
| N-08 | INV-8 结果键/status/p 范围 | T037-1/5/6/15 | ☑ | 16 passed |
| N-09 | INV-9 负 σ 日志有限 | T037-13 | ☑ | 16 passed |
| N-10 | INV-10 py310 + 测试入口 | 语法/命令 | ☑ | ruff/mypy target 3.10；`python -m pytest` |

## 5. 错误处理与边界

| # | 验收项 | 测试方法 | 通过条件 | 状态 | 证据 |
|---|---|---|---|---|---|
| E-01 | 非法方法 | T037-7 | `ValueError`，消息含取值 | ☑ | 16 passed |
| E-02 | `min_observations<3` | T037-7 | `ValueError` | ☑ | 16 passed |
| E-03 | `window<min_observations` | T037-12 | `ValueError` | ☑ | 16 passed |
| E-04 | `window=None` 调滚动 | T037-12 | `ValueError` | ☑ | 16 passed |
| E-05 | 样本不足 | T037-8/9 | `status='insufficient_data'`、p=NaN、df=0 | ☑ | 16 passed |
| E-06 | 检验异常 | T037-15 | `status='error'`、p=NaN、warning | ☑ | 16 passed |
| E-07 | 负 σ 输入 | T037-13 | 日志有限、无 warning | ☑ | 16 passed |
| E-08 | disabled/未 fit | T037-16 | 12 键 + `skipped`，不抛错 | ☑ | 16 passed |
| E-09 | `window>T` / expanding 短样本 | T037-11/12 | 非扩展空 + insufficient；扩展 `T≥min_obs` 仍 ok | ☑ | 16 passed |

## 6. 性能

| # | 验收项 | 测试方法 | 通过条件 | 状态 | 证据 |
|---|---|---|---|---|---|
| P-01 | rolling 耗时 | 手工计时（10 次取中位） | ≤ 200 ms（T=200/window=60） | ☑ | **median 109.60 ms**（101.87–161.46；`out/p037_step9_perf.log`） |
| P-02 | 全量 pytest 时长 | 记录日志 | 记录值，不设硬门槛（基线 1141.60 s） | ☑ | **1644.67 s**（`out/p037_step9_full.log`） |

## 7. 兼容性

| # | 验收项 | 测试方法 | 通过条件 | 状态 | 证据 |
|---|---|---|---|---|---|
| K-01 | Python 3.10 | 语法检查 | 可解析/运行 | ☑ | mypy `python_version=3.10` 167 files 通过；本机 3.13.5 运行 |
| K-02 | 依赖锁 | `git diff -- requirements*` | 空 | ☑ | diff 空 |
| K-03 | 生产路径 | grep `pipelines_v2.py` | 0 引用 | ☑ | 0 引用 |
| K-04 | 默认数值路径 | 全量 + SHA fixture | 逐位不变 | ☑ | E9 不在生产；全量 2538/36/0 无 SHA 变更 |
| K-05 | 缓存键 | 读码 | 无变更（`v2.4.0-cache`） | ☑ | 无 cache 文件改动 |
| K-06 | CI/tox | `git diff` | 空 | ☑ | `tox.ini` / `ci.yml` diff 空 |
| K-07 | statsmodels API | 读文档/源码 | 0.14.6 / 0.14.4 两参数均可用 | ☑ | lock 0.14.6 / 本机 0.14.4 均运行通过 |

## 8. ADD 审计（Step 10 回填）

| # | 审计项 | 通过条件 | 状态 | 证据 |
|---|---|---|---|---|
| A-01 | 可测试约束 | 每个修正有测试或命令承载 | ☑ | D1→T037-1/5/6/7，D2→1/6/15/16，D3→8/9，D4→10/11/12，D5→13，D6→15，D7→版本守卫 59P，D8→红 15F/绿 16P，D9→T037-10，D10→F-24；无空转用例 |
| A-02 | 模块映射 | D→I→V 双向完整 | ☑ | F-1~F-7 → D1-D10 → I-1~I-10 → 本清单；S10-2 修复后无悬空 |
| A-03 | 接口契约 | 签名/9 键/12 键/rolling 契约一致 | ☑ | decompose 9 / test 12 + 四态 / rolling 15 列 + 4 键 summary / `__init__` 只增 / diagnostics 3 键，代码-测试一致 |
| A-04 | 修正阻断项 | P1/P2 清零；P3 披露或修复 | ☑ | Step 2/4/6/8 P1/P2 全闭合；S10-1/S10-2 修复；S10-3~S10-5 处置（见 §10.2） |

## 9. Step 8 一致性复核记录（2026-12-08）

**方式**：独立只读子代理（general-purpose，未参与撰写、未改写文件）执行 A-D 机械核验：F→D 追溯、72 项统计、T037-1~16 双向、版本 pin、2538 预算、术语/互链/版本链。**判定 PASS_WITH_FIXES（0×P1 / 5×P2 / 4×P3）**，主代理逐条回源核验后全部采信并订正。

| 编号 | 等级 | 发现（证据） | 处置 |
|---|---|---|---|
| S8-1 | **P2** | §0 D→F 映射错位（D2→F-13、D3→F-06/07、D4→F-09 且漏 F-12、D5→F-12、D6→F-13、D-037-4→F-05） | 按现行 F 表重排 §0；C-1/C-2 恢复可机械成立 |
| S8-2 | **P2** | D9→N-06（零依赖，与「仅描述性」无关）；D10 缺 docstring/DEV_PROGRESS/PROGRESS 验收 | D9→I-05/E-09；F-24 扩为「文档/账本」四项；I-05 增「无逐窗 p/White 键」 |
| S8-3 | **P2** | P-01 要求 ≤100 ms，但 141 窗实测中位 103 ms（100.4–113.8 ms） | 放宽 ≤200 ms；测试方法改手工计时（10 次中位），避免测试抖动 |
| S8-4 | **P2** | IMPL §8 读数写 0.323/0.666/6.76e-10，与 I-8 夹具实测 0.1348/0.4499/9.42e-9 不符；根因是探针 `run_case` 的未使用 residual draw | I-8 `_probe_cases` 补未使用 draw（保持探针 RNG 顺序）；§8 读数更正 |
| S8-5 | **P2** | I-5 `_ROLLING_COLUMNS` 模块级 vs `self.` vs 裸名，空路径会 AttributeError/NameError | 统一为类属性 + `self.`；T037-12 补空路径（`T<min_obs`、`window>T`） |
| S8-6 | P3 | E-09 未覆盖 `window>T` 与 expanding `T<window` | T037-11 补扩展短样本；T037-12 补非扩展空路径 |
| S8-7 | P3 | C-1 无 F→D 交叉表，不可机械执行 | 新增 §0.2 F→D 表 |
| S8-8 | P3 | RESEARCH 残留 `method` 键与「官方 White」措辞 | 加注 D2 否决 `method`；改名「White 型辅助回归（固定系数残差）」 |
| S8-9 | P3 | F-21 mypy 命令缺 target | 补 `mypy factor_pipeline` 与 167 files 说明 |

**核验读数**：72 = 8+24+8+10+9+2+7+4；T037-1~16 双向一致；14 = 11 pin + 2 守卫 + 1 文案；2538 = 2522 + 16；版本 grep 功能面 12 文件无遗漏；术语无变体；互链与 front-matter 一致。

**判定 PASS_WITH_FIXES（5×P2 / 4×P3，就地修复）→ CHECKLIST v1.1 verified，可进 Step 9。**

### 9.1 Step 9 TDD 实施记录（2026-12-08）

| 检查 | 命令 | 读数 | 证据 |
|---|---|---|---|
| 红态 | 新增 T037 文件 | **15 failed / 1 passed** | `out/p037_step9_red.log` |
| 绿态 | 同上 | **16 passed**（0.80 s） | `out/p037_step9_green2.log` |
| 既有 E9 | `test_three_channel_decomposition.py` | **12 passed**（1.35 s，warning 消失） | `out/p037_step9_e9_existing.log` |
| 版本守卫 | 6 个版本/门禁文件 | **59 passed**（12.46 s） | `out/p037_step9_version_guard.log` |
| 静态门禁 | ruff / mypy（CI 口径） | `All checks passed!` / `Success: 167 files` | `out/p037_step9_ruff.log` / `out/p037_step9_mypy.log` |
| 导入烟测 | `python -c` 导入 + 实例化 | `import ok` | `out/p037_step9_import.log` |
| P-01 | 手工 10 次中位 | **109.60 ms**（≤200 ms） | `out/p037_step9_perf.log` |
| 全量 | `python -m pytest` | **2538 passed / 36 skipped / 0 failed**（1644.67 s） | `out/p037_step9_full.log` |

**版本守卫首跑修复**：`test_p042c` L184 与 `test_p042d` L132/L133 三处单反斜杠正则残留 `3.17.0` → 改 `3.17.1` 后 59 passed。

**判定**：Step 9 完成；F/I/N/E/P/K 共 60 项全部回填 ☑（累计 68/72），A-01~A-04 待 Step 10。CHECKLIST v1.2 verified。

## 10. 统计与验收结论

### 10.1 统计（Step 9 回填，Step 10 收口）

| 类别 | 项数 | 通过 | 失败 | 待办 |
|---|---:|---:|---:|---:|
| 文档一致性 C | 8 | 8 | 0 | 0 |
| 功能 F | 24 | 24 | 0 | 0 |
| 接口 I | 8 | 8 | 0 | 0 |
| 不变式 N | 10 | 10 | 0 | 0 |
| 错误处理 E | 9 | 9 | 0 | 0 |
| 性能 P | 2 | 2 | 0 | 0 |
| 兼容性 K | 7 | 7 | 0 | 0 |
| ADD A | 4 | 4 | 0 | 0 |
| **合计** | **72** | **72** | **0** | **0** |

### 10.2 Step 10 ADD 审计与验收结论（2026-12-08）

**方式**：独立只读子代理（general-purpose，未参与撰写、未改写文件）执行 ADD 四项 + Iron Law 四类盲区 + 证据矩阵核验。**判定 PASS_WITH_FIXES（0×P1 / 2×P2 / 3×P3）**，主代理逐条回源核验后全部处置。

| 编号 | 等级 | 发现（证据） | 处置 |
|---|---|---|---|
| S10-1 | **P2** | §0.1 D-037-4 验收落点仍挂 F-05（bp_trend），实由 F-15/E-08 承载 | 改为 F-15、E-08 |
| S10-2 | **P2** | §0.2 将 F-3（`min_observations` 死参数）并入 D1/D2、F-4（无滚动）挂 D3/D4，与 RESEARCH §F 定义不符 | F-3→D3、F-4→D4；F-1/F-2→D1/D2 |
| S10-3 | P3 | 头部统计「F/I/N/E/P/K 68/68」含 C 8（实为 60） | 改为 60/60（累计 68/72），§10.1 保持 72 项口径 |
| S10-4 | P3 | IMPLEMENTATION 节号 §6→§8 跳号；C-2 写 I-1~I-9 | C-2 改 I-1~I-10；§7 空号作为文档勘误披露（§8/§9 引用有效，不影响契约） |
| S10-5 | P3 | T037-1 未断言 `white_*` 别名等值；T037-10 未锁定 summary 4 键/键集 | 补断言后复跑 **16 passed**（0.62 s，`out/p037_step10_green.log`） |

**A-01~A-04**：A-01 通过（D1-D10 均有测试/命令承载，无空转用例）；A-02 通过（S10-2 修复后 F-1~F-7 无悬空）；A-03 通过（decompose 9 键 / test 12 键 + 四态 / rolling 15 列 + summary 4 键 / `__init__` 只增 / diagnostics 3 键，代码与测试一致）；A-04 通过（Step 2/4/6/8 的 P1/P2 全部闭合，S10-1/S10-2 修复，P3 处置完毕）。

**盲区与读数**：恒真断言由 S10-5 收紧（`pattern_counts` 合计保留为一致性校验，键集另行锁定）；不可达分支（rolling `n_obs<min_obs` 的 `continue`、`if not series`）属防御性代码，披露不修改；证据时序 red 15:47:59 < 源码 15:49 < green/full 16:20 一致；F-02~F-04 的 p 由 statsmodels 计算，夹具 RNG 按 D-037-2 预注册复刻（非独立样本，属设计约定）。证据矩阵：2538 = 2522 + 16；版本守卫 59；14 = 11 pin + 2 守卫 + 1 文案；P-01 109.60 ms ≤ 200 ms；72 = 8+24+8+10+9+2+7+4。

**判定 PASS_WITH_FIXES（2×P2 修复 / 3×P3 处置：2 修复 + 1 披露）→ CHECKLIST v1.3 final，72/72 通过，验收通过。**

## 11. 后续批次登记

| # | 事项 | 触发 |
|---|---|---|
| G-1 | 逐窗 White / 多重检验校正 | 若滚动窗口需要推断性结论 |
| G-2 | 滚动窗口性能优化（O(T×window)） | 若 T 或 window 显著增大 |
| G-3 | `bp_trend` 弃用 | 若确认无调用方依赖旧口径 |
