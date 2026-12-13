# 审查验收 Checklist：P-030 审计遗留修复（P-049）

---

id: p049-p030-audit-rework-CHECKLIST
type: design
version: 1.2
status: accepted
date: 2026-12-09
depends: [p049-p030-audit-rework-IMPLEMENTATION, p049-p030-audit-rework-DESIGN]
upstream: null
---

> **Feature**：P-030 审计遗留 20 项（5×P2 + 15×P3）修复验收——12 项代码 + 10 处文档 + 15 例新增测试 + 2 例既有更新；T1，不升版本（3.17.1）、不接生产、零新增依赖。
> **状态**：**accepted**（v1.2，2026-12-10：Step 10 ADD 审计 PASS_WITH_FIXES——质量门 **5/5 档 A**，0×P1/1×P2/3×P3 已订正并复验（§9.1）；定向 **30 passed** + ruff 绿 + 全量 2583 passed / 36 skipped / 1 failed（唯一 T396_9 `MemoryError` 孤立复跑通过 → **0 新增失败**）；**78/78 通过，最终验收通过**）
> **Spec 步骤**：Step 7-8, 9, 10
> **基于实施**：[IMPLEMENTATION.md](./IMPLEMENTATION.md)（v1.2 verified）
> **基于设计**：[DESIGN.md](./DESIGN.md)（v1.2 verified）
> **基于调研**：[RESEARCH.md](./RESEARCH.md)（v1.1 verified）
> **基线**：v3.17.1；`scripts/p030_ipca_bayes_research.py` 896 行；测试 374 行 15 例
> **测试入口**：`python -m pytest`

> 口径：**测试方法 = DoR，通过条件 = DoD**；每项必须有可重放证据出口，禁止无证据 ☑。

---

## 0. 验收映射（DESIGN D1-D10 → 本清单）

| DESIGN | 本清单落点 |
|---|---|
| D1 退化判据（H-1） | V-11、V-39、V-48 |
| D2 收益极值清洗（H-2） | V-12、V-40、V-49 |
| D3 死代码清理（H-3） | V-13 |
| D4 贝叶斯特征数（H-4） | V-14 |
| D5 变换引用（H-5） | V-15 |
| D6 类型与序列化（H-6~H-9 / R-1 / R-4） | V-16~V-19、V-27、V-30、V-41~V-43 |
| D7 输入校验（H-10 / R-3） | V-20、V-29、V-44 |
| D8 输出契约（H-13） | V-23、V-45、V-51 |
| D9 语义与文档一致（H-11/H-12/H-14/H-15/H-16/R-2） | V-21、V-22、V-24~V-26、V-28、V-46 |
| D10 版本与边界 | V-68~V-72 |

### 0.1 派生需求登记（Step 8）

| # | 派生需求 | 来源 | 验收落点 |
|---|---|---|---|
| D-049-1 | `_degeneracy_flag` 纯函数；`degeneracy_rule` / `degeneracy_applicable` 恒输出 | DESIGN D1；IMPL I-2/I-3 | V-11、V-39 |
| D-049-2 | `MAX_ABS_RETURN=1.0` + `prepare_panel` 4 元组 + `meta.extreme_returns` | DESIGN D2；IMPL I-5/I-6 | V-12、V-40 |
| D-049-3 | 失败路径不写 `--output-json/md`（只 stderr） | DESIGN D8；IMPL I-18 | V-23、V-45 |
| D-049-4 | 列校验在 `reindex` **前**、在原始列集上比较 | Step 6 S6-F1（P1）；IMPL I-12 | V-20、V-44 |
| D-049-5 | `converged` 每个 restart 轮次开始时重置（循环体内） | Step 6 S6-F2；IMPL I-11 | V-19、V-43 |
| D-049-6 | 五个加法键登记：`converged` / `degeneracy_rule` / `degeneracy_applicable` / `meta.extreme_returns` / `nan_ratio_semantics` | IMPL D-6（P-030 IMPL §3） | V-46、V-72 |
| D-049-7 | **H-16 观察项登记**：P-030 TDD 顺序偏差不回溯；本批按先红后绿 | DESIGN D9 / IMPL D-8 | V-26、V-38 |
| D-049-8 | T049-15 构造：40 月 = 37×300 + 3×312 → `avg_stocks=300.9` → `n_stocks=301` | Step 6 S6-F5 | V-30 |

---

## 1. 文档一致性验收（Step 8）

| # | 验收项 | 测试方法 | 通过条件 | 状态 | 证据 |
|---|---|---|---|---|---|
| V-1 | RESEARCH 结论 → DESIGN 裁决可追溯 | 逐项比对 RESEARCH §5 Q-1~Q-7 与 DESIGN §1 | 7/7 一致（全方案 A），无升级/降级 | ☑ | Step 8 复核：Q-1~Q-7 全 A；Q-1 探针读数与 D1 阈值依据一致 |
| V-2 | DESIGN D1-D10 ↔ IMPL I-1~I-18 ↔ 本清单双向覆盖 | §0 映射 + I 项逐条回源 | 每个 I 项至少映射一个 D 与一个 V；无悬空 | ☑ | 映射见 §0；I-1~I-18 全部有 D 落点（I-1~4→D1/D2、I-5/6→D2、I-7→D3、I-8~11→D6、I-12/13/14→D7、I-15/16/17→D6/D9、I-18→D8） |
| V-3 | IMPL 接口签名与 DESIGN 一致 | 比对 DESIGN §2 D1/D2/D6/D7 与 IMPL §2 | `_degeneracy_flag` / `prepare_panel` 4 元组 / `_fmt` / `available_windows` 键一致 | ☑ | DESIGN v1.2 已与 IMPL I-12/I-11 对齐（S8-1/S8-2） |
| V-4 | INV-1~10 在 IMPL/DESIGN 有实施位置与验证落点 | INV 逐条 → IMPL I/D | 10/10 有落点 | ☑ | 见 §5 V-47~V-56 映射 |
| V-5 | 无设计未覆盖的实施 | I-1~I-18 反向核对 | 每项可追溯到 DESIGN D 或 Step 6 订正（S6-F*） | ☑ | I 项来源表（IMPL §2 各节标注 H-*/R-*） |
| V-6 | 四文档互链有效 | 相对链接存在性脚本检查 | 0 broken link | ☑ | 链接检查：BROKEN 0（RESEARCH/DESIGN/IMPLEMENTATION/CHECKLIST） |
| V-7 | 版本零改动 | `pyproject.toml` 版本行 | 3.17.1 | ☑ | `version = "3.17.1"`（实测） |
| V-8 | 术语一致 | grep 关键符号 | `DEGENERATE_ANGLE_LIMIT` / `MAX_ABS_RETURN` / `_degeneracy_flag` / `degeneracy_rule` / `degeneracy_applicable` / `extreme_returns` / `nan_ratio_semantics` / exit 0/2/3/4 无变体 | ☑ | 符号grep：DESIGN 与 IMPL 用法一致；无同义变体 |
| V-9 | T049-1~15 三处一致 | grep 编号集合 | DESIGN §4 = IMPL §4 = 本清单引用；15/15 | ☑ | 编号集合实测 15/15 对齐 |
| V-10 | 文档无残留占位/重复节，版本引用最新 | 全文检索「待执行/待回填」+ 版本引用 | 0 残留；引用指向 v1.2/v1.5 | ☑ | S8-1~S8-5 已订正（见 §1.1）；DESIGN 尾部重复 §7/§8 已删除 |

### 1.1 Step 8 复核记录（2026-12-09）

**方式**：主代理回源逐项核对（Step 7 撰写方与 Step 8 复核方同基座 → 同基座降级声明）。**判定 PASS_WITH_FIXES（0×P1 / 2×P2 / 4×P3）**，全部就地订正。

| # | 级别 | 发现 | 处置 |
|---|---|---|---|
| S8-1 | **P2** | DESIGN D7 `load_market` 代码块仍是 `reindex` 后取交集（`close.columns.intersection(adj.columns)`），与 IMPL I-12 的 P1 订正（S6-F1）矛盾；照 DESIGN 实施会复现「交集恒等于全集」 | 改写为 reindex 前保存 `adj_orig_cols` / `amount_orig_cols` 后比较，并注明原因；DESIGN v1.2 |
| S8-2 | P3 | DESIGN D6 H-9 写「每个 restart 循环前」（可被读成外层循环前一次），与 IMPL I-11「循环体内重置」不一致 | 改为「每个 restart 轮次开始时（循环体内）」；DESIGN v1.2 |
| S8-3 | P3 | DESIGN 文件尾部残留重复的 `## 7. Step 4 独立复核记录 > 待执行` 与旧 `## 8. 变更记录`（仅 v1.0） | 删除重复块；DESIGN v1.2 |
| S8-4 | P3 | DESIGN 输入依据仍引用 `SESSION v1.2`（当前 v1.5） | 更新为 v1.5 |
| S8-5 | P3 | SESSION frontmatter 已 1.4 但变更记录缺 v1.4 行（Step 5-6 未记录） | 补 v1.4（Step 5-6）与 v1.5（Step 7-8）行 |
| S8-6 | **P2** | H-2 的 C 部分（设计披露）在 D-1~D-8 中无落点：P-030 DESIGN D5 无「收益 `\|r\|>1` 屏蔽」句，H-2 只能修复代码/IMPL 而设计侧仍缺披露 | D-3 扩写：P-030 DESIGN D5 增「`MAX_ABS_RETURN=1.0` 屏蔽（沿 P-028 `cross_section_prep`）+ 逐月计数入 `meta.extreme_returns`」；IMPL D-3 行同步 |

**复核读数**：I-1~I-18 中 D 落点 18/18；T049 编号 15/15；链接 0 broken；版本 3.17.1；行数 896/374 实测。**残余不确定**：D-1~D-8 目标文档改动属 Step 9 执行（本步仅登记，V-31~V-37 待回填）；真实数据读数仍 untrusted。

---

## 2. 20 项可追溯矩阵（AUDIT → 处置 → 落点 → 验收）

> 红绿口径（IMPL §4）：新增 15 例中**红 13 / 守护绿 2**；既有 2 例更新（T030-11 解包 / T030-9 注释）。Step 9 回填实测。

| # | AUDIT 项 | 等级 | 类型 | 处置 | 代码/文档落点 | 验收 | 状态 |
|---|---|---|---|---|---|---|---|
| V-11 | H-1 退化判据比较不可比 EV | P2 | B+C | Q-1：子空间角度 <15°；EV 仅读数 | IMPL I-2/I-3/I-4；P-030 DESIGN D2 L50（D-1） | T049-1/2 passed | ☑ |
| V-12 | H-2 收益极值守卫缺失 | P2 | A+B+C | Q-2：`MAX_ABS_RETURN=1.0` + 计数 | IMPL I-5/I-6；P-030 DESIGN D5 披露（D-3 扩充，S8-6） | T049-3 passed | ☑ |
| V-13 | H-3 `avg_stocks` 守卫不可达 | P2 | A | D3：删死代码，保留 `avg_stocks` | IMPL I-7；P-030 DESIGN D4 L82+L91 / D8 T030-11（D-5）；T030-9 注释 | T049-4 passed | ☑ |
| V-14 | H-4 贝叶斯特征数偏离 D3 | P2 | C | D4：使用共线剔除后特征集并登记 | P-030 DESIGN D3（D-2）；P-030 IMPL §6 新增 D-030-8 | D-2 已落地（v1.4 / v1.3） | ☑ |
| V-15 | H-5 截面变换引用不准确 | P2 | C | Q-3：订正引用；不做 `winsor_z` 臂 | P-030 DESIGN D5（D-3） | D-3 已落地 | ☑ |
| V-16 | H-6 `winsor_rank_z` 返回 ndarray | P3 | A | D6：返回 `pd.Series` | IMPL I-8 | T049-5 passed | ☑ |
| V-17 | H-7 `insufficient` 缺 `kept_features` | P3 | A | D6：补键 | IMPL I-9 | T049-6 passed | ☑ |
| V-18 | H-8 `_jsonable` 无 `np.bool_` | P3 | A | D6：加分支 | IMPL I-10 | T049-7 passed | ☑ |
| V-19 | H-9 `als_ipca` 无 `converged` | P3 | A | D6：每 restart 轮次重置 + 输出 | IMPL I-11 | T049-8 passed | ☑ |
| V-20 | H-10 `load_market` 无列守卫 | P3 | A | Q-5：空交集 `ValueError` → exit 2；部分 warning | IMPL I-12/I-13 | T049-9/11 passed | ☑ |
| V-21 | H-11 掩码口径差异未登记 | P3 | C | D9：`date < list_date` vs P-028 `+365` 登记 | P-030 DESIGN D7（D-4）；P-030 IMPL §2 I-3 同步 | D-4 已落地 | ☑ |
| V-22 | H-12 性能证据与真实配置不匹配 | P3 | D+C | Q-7：T049-10 真实维度 smoke；保留 T030-10 缩比 | IMPL §4 T049-10 / §5 | T049-10 passed（<30 s） | ☑ |
| V-23 | H-13 失败路径覆盖工件 | P3 | A | Q-4：仅 exit 0 写 JSON/MD | IMPL I-18 | T049-11 passed | ☑ |
| V-24 | H-14 `available_windows` post-mask 未说明 | P3 | C | D9：P-030 IMPL §3 注明 post-mask | D-6（P-030 IMPL §3 L135-L138） | D-6 已落地 | ☑ |
| V-25 | H-15 文档漂移（L16/L75/SESSION §4） | P3 | C | D9/L16 v1.3、L75 `MonthEnd`、SESSION「896 行 + 15 例」 | D-6 / D-7 | D-6/D-7 已落地 | ☑ |
| V-26 | H-16 TDD 顺序观察 | P3 | E | D9：登记观察项，不回溯；本批先红后绿 | 本清单 §0.1 D-049-7（D-8） | 本行登记 | ☑ |
| V-27 | R-1 Markdown 非有限值直出 | P3 | A | D6：改用 `_fmt` | IMPL I-15 | T049-12 passed | ☑ |
| V-28 | R-2 `monthly_nan_ratio` 语义 | P3 | A+C | Q-6：加法语义键 | IMPL I-16；P-030 IMPL §3 登记 | T049-13 passed | ☑ |
| V-29 | R-3 `--k-max` 无正数校验 | P3 | A | D7：`k_max<1` → exit 2 | IMPL I-14 | T049-14 passed | ☑ |
| V-30 | R-4 `n_stocks` 截断 | P3 | A | D6：`int(round())` | IMPL I-17；D-049-8（构造） | T049-15 passed | ☑ |

**矩阵统计（Step 9 回填）**：20 项 = P2 5（V-11~V-15）+ P3 15（V-16~V-30）；类型 A 12 / B 2 / C 10 / D 1 / E 1（去重 20）；**20/20 通过**（测试 15 例 + 文档比对 5 项）。

### 2.1 Step 9 TDD 执行记录（2026-12-09）

| 阶段 | 命令 | 读数 | 证据 |
|---|---|---|---|
| 红 | `python -m pytest tests/test_backtest/test_p049_audit_rework.py -q` | **13 failed / 2 passed**（8.58 s）——与预期红 13 / 守护绿 2 一致（绿：T049-4 thin 边界、T049-10 真实维度 smoke） | `out/p049_step9_red.log` |
| 实施 | I-1~I-18 代码 + D-1~D-7 文档 | 脚本 896 → **974 行**；新测试 **381 行**；既有 2 例更新 | 本文件 §2 / §3 |
| 绿 | 新文件 + 既有 T030 定向 | **30 passed**（18.30 s；T049 15 + T030 15） | `out/p049_step9_targeted.log` |
| 静态 | `ruff check` 三文件 | All checks passed | — |
| 全量 | `python -m pytest -q` | **2583 passed / 36 skipped / 1 failed**（1343.94 s；基线 2569 + 新增 15 = 2584，唯一失败为本批无关的 `test_T396_9_force_coverage_e2e`（`verify_capacity_impact.py` 读 pickle `MemoryError`，环境内存瞬时）；**孤立复跑 1 passed（78.05 s）→ 0 新增失败**） | `out/p049_full_regression.log` / `out/p049_t396_9_isolated.log` |

---

## 3. 文档改动验收（D-1~D-8，Step 9 执行）

| # | 验收项 | 测试方法 | 通过条件 | 状态 | 证据 |
|---|---|---|---|---|---|
| V-31 | D-1 P-030 DESIGN D2 L50 | 文档比对 | EV 判据句改为「子空间主角度最大值 <15°」+ EV 口径（IPCA 可为负 / PCA 方差份额 / 不可比） | ☑ | P-030 DESIGN v1.4 D2 L50 已改写 |
| V-32 | D-2 P-030 DESIGN D3 | 文档比对 | 追加「贝叶斯使用共线剔除后特征集；`bayes.n_features` 如实输出」 | ☑ | P-030 DESIGN v1.4 D3 尾句 |
| V-33 | D-3 P-030 DESIGN D5 | 文档比对 | 「沿 P-027 Stage 1；P-028 EIV 含该变体但当前口径 `winsor_z`」+「本批不实现敏感性臂」+「`\|r\|>1` 屏蔽（`MAX_ABS_RETURN=1.0`，沿 P-028）与逐月计数披露」 | ☑ | P-030 DESIGN v1.4 D5 L92 |
| V-34 | D-4 P-030 DESIGN D7 | 文档比对 | 登记 `date < list_date`（无 +365 成熟期）与 P-028 `build_eligible` 口径不同 | ☑ | P-030 DESIGN v1.4 D7 第 2 条 |
| V-35 | D-5 P-030 DESIGN D4 L82+L91 + D8 T030-11 | 文档比对 | 改为「单月有效股票 <300 的月份剔除；剔除后月数 <36」 | ☑ | P-030 DESIGN v1.4 D4 L82+L91 / D8 T030-11 |
| V-36 | D-6 P-030 IMPL §2/§3/§4/§5/§6 | 文档比对 | 掩码口径 / `winsor_rank_z` 引用 / EV 口径 / 退出码表述 / `available_windows` post-mask / 五个新键登记 / T049-10 / T030-10 缩比 / `D-030-8` / L16 `v1.3` / L75 `pd.offsets.MonthEnd()` | ☑ | P-030 IMPL v1.3 I-2~I-9 / §3 / §4 / §6 / D-030-9 |
| V-37 | D-7 P-030 SESSION §4 L84 | 文档比对 | 「877 行 + 14 例；全量/Step 10 收口中」→「896 行 + 15 例；Step 10 已完成」（另注 P-049 后 974 行） | ☑ | P-030 SESSION v1.6 §4 L84 |
| V-38 | D-8 H-16 观察项登记 | 本清单 | §0.1 D-049-7 已登记「不回溯；本批先红后绿」 | ☑ | 本文件 §0.1 + V-26 |

---

## 4. 接口验收

| # | 验收项 | 通过条件 | 状态 | 证据 |
|---|---|---|---|---|
| V-39 | `_degeneracy_flag` 签名 | `(angles, pca_status, coverage, *, limit=DEGENERATE_ANGLE_LIMIT) -> Tuple[Optional[bool], bool]`；不适用返回 `(None, False)`；阈值 `np.max(angles) < limit` | ☑ | T049-2 passed |
| V-40 | `prepare_panel` 返回 4 元组 | `(records, warnings, dropped, extreme_counts)`；调用点 2 处均解包 | ☑ | T049-3、T030-11 passed |
| V-41 | `check_collinearity` 键集 | insufficient 与 ok 分支键集一致（含 `kept_features`） | ☑ | T049-6 passed |
| V-42 | `_jsonable` | `np.bool_` → Python `bool`；`json.dumps` 成功 | ☑ | T049-7 passed |
| V-43 | `als_ipca.converged` | 收敛面板 `True`；`max_iter=1` → `False`；`run` 输出含该键；**双 restart 变体钉住每轮重置（S10-1）** | ☑ | T049-8 passed（含 restart==1 且 `converged is False` 变体；变异红 `out/p049_s10_1_mutation.log`） |
| V-44 | `load_market` 列守卫 | 空交集 → `ValueError`；部分缺失 → warning；`run` → exit 2 `status=="input_invalid"` | ☑ | T049-9 passed |
| V-45 | `main` 工件契约 | `code==0` 写 JSON+MD；`code!=0` 不写工件、stderr 打印 `(no artifact written)` | ☑ | T049-11 passed |
| V-46 | `available_windows` 语义键 | `nan_ratio_semantics["overall"]=="daily_cell_share"`、`["monthly"]=="daily_mean_by_month"`；`monthly_nan_ratio` 保留 | ☑ | T049-13 passed |

## 5. 不变式验收（INV-1~INV-10）

| # | 不变式 | 验证方法 | 状态 | 证据 |
|---|---|---|---|---|
| V-47 | INV-1 数学契约不变 | diff 审查（旋转/ALS Γ/后验/complete-case 未动）+ 既有 T030 测试 | ☑ | T030 15 passed |
| V-48 | INV-2 EV 不跨口径比较 | 代码走查 + T049-1/2（判定仅角度） | ☑ | T049-1/2 passed |
| V-49 | INV-3 极值计数披露 | T049-3（`extreme_counts` + `meta.extreme_returns` + warning） | ☑ | T049-3 passed |
| V-50 | INV-4 仅四处有意变更 | diff 审查：D1 判据 / D2 清洗 / D7 退出码 / D8 工件 | ☑ | diff 审查：其余为加法键 |
| V-51 | INV-5 失败不写工件、成功七键 | T049-11 + T030-9（七顶层键） | ☑ | T049-11、T030-9 passed |
| V-52 | INV-6 生产零改动/零依赖/不升版本 | `git status` + `pyproject.toml` + import 扫描 | ☑ | git status 仅 docs/spec/scripts/tests；3.17.1 |
| V-53 | INV-7 既有键不删不改名 | T030-9 + T049-13（`monthly_nan_ratio` 保留） | ☑ | T030-9、T049-13 passed |
| V-54 | INV-8 文档与实现同步 | 本清单 §1/§3 回填 | ☑ | §1 / §3 全部回填 |
| V-55 | INV-9 无 τ 消费者 / 无 fit-transform | grep `tau_stage` / `residual_threat_tau` / `fit(` / `transform(` | ☑ | T030-8/13 passed |
| V-56 | INV-10 固定 seed 确定性 | Step 9 双跑同一 fixture（除时间戳外逐位一致） | ☑ | T030-9 INV-10 断言 passed |

## 6. 错误处理验收

| # | 场景 | 触发方式 | 预期行为 | 状态 | 证据 |
|---|---|---|---|---|---|
| V-57 | exit 0 成功路径 | 300 股×40 月 fixture | 七顶层键 + JSON/MD 落盘 | ☑ | T030-9 passed |
| V-58 | exit 2 输入缺失 | 删除必需输入文件 | `status=="input_missing"`；不写工件 | ☑ | T030-9 passed |
| V-59 | exit 2 输入非法 | adj 列全不匹配 / `--k-max 0` | `input_invalid` / `invalid_k_max`；不写工件 | ☑ | T049-9/14 passed |
| V-60 | exit 3 数据不足 | 299 股×40 月 | thin_month → 月数 0 → exit 3；不写工件 | ☑ | T049-4 passed |
| V-61 | exit 4 未捕获异常 | 既有异常路径 | exit 4（行为不变） | ☑ | T030-9b passed |
| V-62 | 失败不覆盖成功工件 | 成功写 `out.json` → 失败输入同路径 | sha256 不变 | ☑ | T049-11 passed |
| V-63 | Markdown 非有限值 | 直调 `render_markdown` 注入 nan/inf | 输出 `-`；全文无 `nan`/`inf` | ☑ | T049-12 passed |
| V-64 | 部分列缺失 | adj 少 1 列（非全缺） | warning + 继续（exit 0） | ☑ | T049-9 partial passed |

## 7. 性能验收

| # | 指标 | 目标 | 实测 | 状态 | 证据 |
|---|---|---|---|---|---|
| V-65 | T049-10 真实维度 smoke | 70×4000×10 / `max_iter=5` / K=1..3 <30 s | T049-10 passed（定向 30 例总 18.30 s 内） | ☑ | `out/p049_step9_targeted.log` |
| V-66 | T030-10 缩比预算保留 | <120 s（既有断言不变） | T030-10 passed | ☑ | 同上 |
| V-67 | 全流程外推登记 | IMPL §4/§5 登记 ≈165 s（0.0345 s/迭代 × 2400） | 文档比对 | ☑ | P-030 IMPL v1.3 §4 |

## 8. 兼容性与工程边界

| # | 验收项 | 通过条件 | 状态 | 证据 |
|---|---|---|---|---|
| V-68 | 生产零改动 | `git status --short` 仅 `docs/` + `spec/` + `scripts/` + `tests/`；`fit/transform` / `pipelines_v2` / `backtest/` 零 diff | ☑ | git status 实测无生产路径改动 |
| V-69 | 零新增依赖 | 脚本 import 仅 numpy / pandas / scipy；`pyproject.toml` 无新增 | ☑ | 脚本 import 段未变 |
| V-70 | 不升版本 | 包 3.17.1；脚本 `VERSION="1.0"`（非包版本） | ☑ | `pyproject.toml` 3.17.1 |
| V-71 | 既有测试改动最小 | 仅 T030-11（解包）与 T030-9（注释）；其余 13 例零改动 | ☑ | T030 15 passed |
| V-72 | 七顶层键不变 | `meta/ipca/pca/bayes/disclosure/warnings/available_windows`；新增键均为内部加法 | ☑ | T030-9 passed |

## 9. ADD 审计（Step 10，2026-12-10 独立只读子代理回填）

| # | 维度 | 得分（0-1） | 说明 | 状态 |
|---|---|---|---|---|
| V-73 | 可测试约束 | 1.0 | INV-1~10 机械落点 10/10 核实；红绿闭合（红 13 = T049-1/2/3/5/6/7/8/9/11/12/13/14/15 + 守护绿 2 = T049-4/10 = 15，与 red.log FAILED 集合一致） | ☑ |
| V-74 | 模块映射 | 1.0 | I-1~I-18 全部 18 条按内容回源命中（常量 L49-50 / `_degeneracy_flag` L513-534 / 判定替换 L874-876 / converged L424 / 列校验 L97-109 / try L783-793 / k_max L778-779 / main L953-969 等） | ☑ |
| V-75 | 接口契约 | 1.0 | `_degeneracy_flag` 与 DESIGN D1 代码块逐字一致；4 元组注解 / `nan_ratio_semantics` / `degeneracy_rule` / `degeneracy_applicable` / converged 恒输出一致 | ☑ |
| V-76 | 修正项 | 1.0 | 抽查五条全部可查证：S4-1（try 包裹两函数）/ S6-F1（reindex 前保存原始列）/ S6-F2（循环体内重置）/ S8-1（DESIGN D7 已改）/ S8-6（P-030 DESIGN L92 极值披露） | ☑ |
| V-77 | 跨模块契约 | 1.0 | `prepare_panel` 全仓调用点恰 2 处且均 4 元组解包；D-1~D-7 落地实证；定向 30 passed（T030 零破坏）；git 无生产路径改动 | ☑ |
| V-78 | Iron Law 四盲区 | 1.0 | 盲区 1 PASS_WITH_NOTES（无恒真式；T049-1 纯噪声 K=3 对 seed 敏感由 RK-1 承载）；盲区 2 PASS（键链路跨层断言齐）；盲区 3 PASS_WITH_NOTES（INV-2 签名级钉住；两项披露由 C 区文档承载，登记自洽）；盲区 4 初判 **FAIL**（S10-1 converged 重置变异可存活）→ **订正后复验 PASS**（见 §9.1） | ☑ |

### 9.1 Step 10 ADD 审计记录（2026-12-10）

**方式**：独立只读子代理（Agent ID `39412b1b`，全程未修改工作区文件；可运行只读命令与 pytest）。**异构性**：实施方 DeepSeek-V4.1-Flash，审计方 GLM-5.3-Flash → **RULE-5 异构成立**（本会话主链已切换基座）。**判定 PASS_WITH_FIXES：质量门 5/5 档 A；0×P1 / 1×P2 / 3×P3**；审计方不修复（D-002），S10-1~S10-4 由实施侧订正并复验。

| # | 级别 | 发现（证据） | 处置（实施侧） |
|---|---|---|---|
| S10-1 | **P2** | I-11/S6-F2「converged 每 restart 重置」无测试钉住：T049-8 两例均 `n_restarts=1`，run 断言仅查类型；变异推演（重置移出循环）可存活 | T049-8 补双 restart 变体：monkeypatch `explained_variance` 构造「restart 0 收敛（第 4 次调用 Δ=0）/ restart 1 不收敛且 EV 更高（best 取 restart 1）」，断言 `restart==1` 且 `converged is False`；**变异复验**：缺陷形态下 `assert True is False` 精确触发红（`out/p049_s10_1_mutation.log`）→ 修复形态绿（`out/p049_s10_1_green.log`）；定向复跑 **30 passed**（15.96 s）+ ruff 绿（`out/p049_step10_targeted.log`） |
| S10-2 | P3 | 文档版本漂移两处：SESSION frontmatter `1.5` vs 变更记录含 v1.6；CHECKLIST §10.4「本文件 v1.0」vs 实际 v1.1 | SESSION frontmatter → **1.7**（补 1.6/1.7 行）；§10.4 → v1.2 |
| S10-3 | P3 | DESIGN §4 T049-2 仍写「monkeypatch `mod.subspace_angles`」，实施已改直跑真实 run | DESIGN v1.3：T049-2 行改「patch 方案弃用（S4-6 注记失效）」 |
| S10-4 | P3 | IMPL I-18 代码块 `payload` 在 `if code==0` 内，实现置于分支前（行为等价） | IMPLEMENTATION v1.3：I-18 代码块对齐实现并注明等价性 |

**Iron Law 复验（订正后）**：盲区 4 由 FAIL → **PASS**（四项阻断性修正全部有变异级钉住：S6-F1→T049-9、I-12→T049-9、I-18→T049-11、I-11/S6-F2→T049-8 双 restart 变体）。

**审计员核验读数（证实项）**：脚本 974 行 / 新测试 381 行 / T030 374 行实测；定向 30 passed（审计复跑 25.03 s）；红 13/绿 2 @8.58 s；全量 2583/36/1 @1343.94 s + T396_9 孤立复跑 1 passed @78.05 s；版本 3.17.1；I-1~I-18 全部落地；调用点恰 2 处；git 无生产路径改动。**证伪**：无。**无法核验/不确定**：896→974 逐行 diff（脚本 untracked 无 git 基线）；T049-11 未校验 out.md sha256（AUDIT H-13 仅指控 JSON 覆盖，满足）；V-56 双跑确定性由 T030-9 断言承载；T396_9 `MemoryError`「环境瞬时」定性建议全量回归关注复发；真实数据 15° 阈值安全性（RK-1）留受控环境。

**审计结论**：**有条件通过** → S10-1 订正复验通过后升格 **验收通过**。

---

## 10. 验收结论

### 10.1 验收统计

| 类别 | 总数 | 通过 | 失败 | 待办 |
|------|------|------|------|------|
| 文档一致性 | 18 | 18 | 0 | 0 |
| 功能 | 20 | 20 | 0 | 0 |
| 接口 | 8 | 8 | 0 | 0 |
| 不变式 | 10 | 10 | 0 | 0 |
| 错误处理 | 8 | 8 | 0 | 0 |
| 性能 | 3 | 3 | 0 | 0 |
| 兼容性 | 5 | 5 | 0 | 0 |
| ADD 审计 | 6 | 6 | 0 | 0 |
| **总计** | **78** | **78** | **0** | **0** |

> **统计口径（RULE-2）**：上表为 Step 10 收口时点（2026-12-10），78/78 全部通过。
>
> **规范形态**：① 章节号固定 `### 10.1 验收统计`；② 数值单元格 = 纯十进制整数；③ 逐行 `总数 = 通过 + 失败 + 待办`，总计行 = 8 类行按列求和（18+20+8+10+8+3+5+6=78）。
>
> **计数口径**：文档一致性 18 = V-1~V-10（Step 8 一致性）+ V-31~V-38（D-1~D-8 文档改动）；功能 20 = 20 项审计修复矩阵（V-11~V-30）；ADD 审计 6 = 质量门 5 维 + Iron Law 1（V-73~V-78），§9.1 发现表行不计入总数。

### 10.2 验收决定

- [x] **验收通过**：所有 P1 项通过，无阻塞性问题（0×P1；Step 10 ADD 审计 PASS_WITH_FIXES——5/5 档 A，1×P2（S10-1）+ 3×P3 订正并复验，§9.1；定向 30 passed + ruff 绿 + 全量 0 新增失败）
- [ ] **验收失败**：<无>

### 10.3 签字

| 角色 | 签字 | 日期 |
|------|------|------|
| 实施者 | 分步会话执行（Step 1-10，实施方基座 DeepSeek-V4.1-Flash） | 2026-12-10 |
| 审查者 | Step 10 ADD 审计：独立只读子代理（GLM-5.3-Flash，异构基座，Agent ID `39412b1b`） | 2026-12-10 |

### 10.4 文档完整性

| 文档 | 存在 | 与实现一致 |
|------|------|----------|
| RESEARCH.md（v1.1 verified） | ☑ | ☑ |
| DESIGN.md（v1.3 verified） | ☑ | ☑ |
| IMPLEMENTATION.md（v1.3 verified） | ☑ | ☑ |
| CHECKLIST.md（本文件，v1.2） | ☑ | ☑ |
| PROGRESS.md P-049 行 | ☑ | ☑ |

## 11. 后续行动

| 行动 | 责任人 | 期限 | 状态 |
|------|--------|------|------|
| Step 9 TDD：新建 `test_p049_audit_rework.py`（T049-1~15）先红后绿；既有 2 例更新 | — | Step 9 | done（§2.1） |
| Step 9 回填 V-11~V-37、V-39~V-72 证据 | — | Step 9 | done |
| Step 9 全量回归（0 新增失败）+ 双跑确定性（V-56） | — | Step 9 | done（2583/36/1；T396_9 孤立复跑通过） |
| Step 10 ADD 审计（独立子代理）回填 V-73~V-78 | — | Step 10 | done（§9.1；S10-1~S10-4 订正复验） |
| 更新 PROGRESS P-049 状态与 CHECKLIST 版本 | — | Step 10 | done（P-049 → done；本文件 v1.2 accepted） |

## 12. 变更记录

| 版本 | 日期 | 变更 |
|---|---|---|
| 1.0 | 2026-12-09 | Step 7-8：V-1~V-78 登记（八类：C 18 / 功能 20 / 接口 8 / 不变式 10 / 错误 8 / 性能 3 / 兼容 5 / ADD 6）；20 项可追溯矩阵；派生需求 D-049-1~8（含 H-16 登记）；Step 8 一致性复核 S8-1~S8-6 已订正（DESIGN v1.2 / IMPLEMENTATION v1.2；S8-6 = H-2 设计披露补落点 D-3）；登记时点 12/78 通过、66 待 Step 9-10 |
| 1.1 | 2026-12-09 | Step 9 TDD 回填：红 13 / 绿 2（8.58 s）→ 实施 I-1~I-18 + D-1~D-7 → 定向 30 passed（T049 15 + T030 15，18.30 s）；ruff 三文件 All checks passed；全量 2583 passed / 36 skipped / 1 failed（唯一 T396_9 `MemoryError` 孤立复跑通过 → 0 新增失败）；V-11~V-37、V-39~V-72 全部 ☑；72/78 通过（ADD 6 待 Step 10）；脚本 974 行、新测试 381 行 |
| 1.2 | 2026-12-10 | Step 10 收口：ADD 审计 **PASS_WITH_FIXES（5/5 档 A；0×P1/1×P2/3×P3）**——S10-1 补 T049-8 双 restart 变体钉住 converged 重置（变异红→修复绿复验）+ S10-2~S10-4 文档卫生项；定向 30 passed（15.96 s）+ ruff 绿；**78/78 通过，验收通过**；DESIGN v1.3 / IMPLEMENTATION v1.3 / SESSION v1.7 同步 |
