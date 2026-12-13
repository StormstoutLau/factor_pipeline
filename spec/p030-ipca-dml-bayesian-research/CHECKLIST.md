# 审查验收 Checklist：P-030 Stage B — IPCA / 贝叶斯收缩研究脚本

---

id: p030-ipca-dml-bayesian-research-CHECKLIST
type: design
version: 1.1
status: draft
date: 2026-12-09
depends: [p030-ipca-dml-bayesian-research-IMPLEMENTATION, p030-ipca-dml-bayesian-research-DESIGN]
upstream: null
---

> **Feature**：独立只读研究脚本 `scripts/p030_ipca_bayes_research.py`——IPCA（K 预注册）+ PCA 对照 + 前后半样本稳定性；贝叶斯仅先验敏感性；DML 不实现；不接 `fit/transform`、零新增依赖、**不升版本**（保持 3.17.1）。
> **状态**：final（v1.2，2026-12-09：全量 **2569 passed / 36 skipped / 0 failed**（1080.81 s，`out/p030_full_regression.log`）；Step 10 ADD 复核 **PASS 4.5/5**；40/40 通过）
> **Spec 步骤**：Step 7-8, 9, 10
> **基于实施**：[IMPLEMENTATION.md](./IMPLEMENTATION.md)（v1.2 verified）
> **基于设计**：[DESIGN.md](./DESIGN.md)（v1.3 verified）
> **基于调研**：[RESEARCH.md](./RESEARCH.md)（v1.2 verified）
> **测试入口**：`python -m pytest`

> 口径：**测试方法 = DoR，通过条件 = DoD**；每项必须有可重放证据出口，禁止无证据 ☑。

---

## 0. 验收映射（DESIGN 决策 → 本清单）

| DESIGN | 本清单落点 |
|---|---|
| D1 DML 关闭 | F-12、T-14、K-03 |
| D2 IPCA + PCA + 稳定性 | F-05~F-08、T-01~T-03、T-11 |
| D3 贝叶斯先验敏感性 | F-09、T-06 |
| D4 T1 脚本 / CLI / 输出 / 退出码 | F-01、F-11、T-09、T-10 |
| D5 月频 / 缺失 / 共线 | F-02~F-04、T-04、T-12、T-13 |
| D6 披露模板 | F-09、T-07 |
| D7 PIT 门控 | F-09、F-10、T-05 |
| D8 T030-1~13 | T-01~T-15 |

### 0.1 派生需求登记（Step 8）

| # | 派生需求 | 来源 | 验收落点 |
|---|---|---|---|
| D-030-1 | 前后半样本两个 block（不额外重采样）；seed 固定 | DESIGN D2 / IMPL §6 | F-07、T-01 |
| D-030-2 | PCA EV 断言不设高阈值；退化标记在 `run` 输出 | 无条件 PCA 现实 | F-06、T-03、T-09 |
| D-030-3 | `construction_id` 固定模板 + `features` 另列 | D6 契约 | F-09、T-07 |
| D-030-4 | 共线全 NaN 时按方差最小剔除 | 零方差边界 | F-04、T-12 |
| D-030-5 | amount 保持千元（rank 尺度不变） | P-028 参考 | F-02、K-02 |
| D-030-6 | PCA complete-case 子样本 + `coverage` / `comparability` | SVD 完整性约束 | F-06、T-03、T-09 |
| D-030-7 | 加法输出键：`meta.collinearity` / `monthly_nan_ratio` / `disclosure.by_feature_set` | Step 10 S10-3 | F-04、F-06、F-09、T-09 |

## 1. 文档一致性验收（Step 8）

| # | 验收项 | 测试方法 | 通过条件 | 状态 | 证据 |
|---|---|---|---|---|---|
| C-1 | RESEARCH 结论 → DESIGN 裁决可追溯 | 逐行比对 RESEARCH §4 / §6 与 DESIGN D1-D8 | DML/ IPCA/贝叶斯三条均有裁决与重访 | ☑ | S8 独立复核：一致，无升级/降级 |
| C-2 | DESIGN D1-D8 ↔ IMPL I-1~I-9 ↔ 本清单 | 逐项比对 §0 | 全覆盖，无悬空 | ☑ | S8 复核 + 本表 §0 |
| C-3 | IMPL 功能点在 CHECKLIST 有验收项 | §2 / §3 对照 | 每项有 F/T 编号 | ☑ | S8 复核；T 编号已统一 |
| C-4 | 四文档互链 | grep 链接目标 | RESEARCH/DESIGN/IMPL/CHECKLIST 互链存在 | ☑ | RESEARCH §10.1 回填；grep 已验证 |
| C-5 | 版本零改动 | `git diff` / grep `3.17.1` | 包版本保持 3.17.1；无新增版本块 | ☑ | `pyproject.toml:7` = 3.17.1；`git status` 无生产代码改动 |
| C-6 | 术语一致 | grep 抽查 | `not_supported` / `masked_pre_listing` / `ipca_degenerates_to_pca` / exit 0/2/3/4 / 七顶层键无变体 | ☑ | S8 复核：无变体 |
| C-7 | 断言延续 | 对照 RESEARCH B 类断言 | DESIGN/IMPL 引用状态一致 | ☑ | S8 复核：一致 |

## 2. 功能验收（Step 9 回填）

| # | 验收项 | 测试方法 | 通过条件 | 状态 | 证据 |
|---|---|---|---|---|---|
| F-01 | 独立脚本 + CLI | `python scripts/p030_ipca_bayes_research.py --help`；grep 生产 | exit 0 列出参数；生产路径 0 引用 | ☑ | `--help` 实测 exit 0；生产文件零改动（`git status`） |
| F-02 | I/O 与价格因子 | T-01 / 读码 | pkl/parquet 可读；`adj_price=close×adj`；4 价格因子沿 P-028 | ☑ | T-01 / 复核读数 |
| F-03 | 月频与 next-month 收益 | T-04 | 按 `to_period("M")`；`shift(-1)`；禁止同期 | ☑ | T-04 passed |
| F-04 | winsor_rank_z / 缺失 / 共线 | T-12 / T-13 | 低覆盖月剔除 + warning；零方差/共线不崩且常数列必剔除；相关矩阵 + 逐月缺失率输出 | ☑ | T-12、T-13 passed；`meta.collinearity` / `monthly_nan_ratio` 断言 |
| F-05 | IPCA ALS 恢复 | T-01 / T-15 | f 子空间 ≤5°；Γ 子空间 ≤5°；EV≥0.9；旋转预测保持 | ☑ | T-01、T-15 passed |
| F-06 | K 扫描 + PCA + 退化标记 | T-02 / T-03 / T-09 | K=1..3；K=7 `ValueError`；PCA 字段 + coverage + 退化键 | ☑ | T-02、T-03、T-09 passed |
| F-07 | 前后半样本稳定性 | T-01 / T-09 | Γ 主角度、Procrustes 相关、EV 区间字段存在 | ☑ | T-01、T-09 passed |
| F-08 | 贝叶斯先验敏感性 | T-06 | L2 距离随 τ 单调不增；τ=10 近 OLS；L2 范数比存在 | ☑ | T-06 passed |
| F-09 | 披露完整性 | T-07 | D6 全键 + 固定文案 + PIT 状态切换 + `by_feature_set` | ☑ | T-07 passed；T-09 字段断言 |
| F-10 | list_date 掩码 | T-05 | 默认关；开启后 before/after 计数；源不变 | ☑ | T-05 passed |
| F-11 | JSON / 退出码 | T-09 / T-10 | 七顶层键；exit 0/2/3/4 路径可达 | ☑ | T-09、T-10 passed |
| F-12 | 零耦合 / DML 关闭 | T-08 / T-14 | 无包导入、无 fit/transform、无 τ 键、无 DML 符号 | ☑ | T-08、T-14 passed |
| F-13 | 性能预算 | T-11 | 6 因子月频 K=1..3 <120 s | ☑ | T-11 passed |

## 3. 工程边界与依赖（K）

| # | 验收项 | 测试方法 | 通过条件 | 状态 | 证据 |
|---|---|---|---|---|---|
| K-01 | 生产零改动 | `git status --short` | 仅新增 `scripts/` + `tests/` + spec 文档；无 `fit/transform` / `pipelines_v2` 改动 | ☑ | 实施范围核对 |
| K-02 | 零新增依赖 | 读 `pyproject.toml` + import 扫描 | 仅 numpy / pandas / scipy；无新依赖声明 | ☑ | 脚本 import 段 |
| K-03 | 不新增 τ 消费者 | grep `tau_stage` / `residual_threat_tau` / `effective_weights` | 0 命中 | ☑ | T-08 passed |
| K-04 | 不替代 P-028 / 不宣称定价 | 读 disclosure + 文案 | `pricing_claim=none` / `evidence_level=research` / 固定文案 | ☑ | T-07 passed |
| K-05 | 不升版本 | grep 版本常量 | 包版本 3.17.1；脚本自带 `VERSION="1.0"` 非包版本 | ☑ | 读码 |

## 4. T030 测试证据（Step 9）

命令：`python -m pytest tests/test_backtest/test_p030_ipca_bayes_research.py -q`

| # | 测试 | 结果 |
|---|---|---|
| T-01 | T030-1 ALS 合成恢复（f + Γ）+ 稳定性 | passed |
| T-02 | T030-2 K 扫描 + K=7 `ValueError` | passed |
| T-03 | T030-3 PCA 字段 / coverage / 可加降序 | passed |
| T-04 | T030-4 月频 next-month 收益 | passed |
| T-05 | T030-5 list_date 掩码 | passed |
| T-06 | T030-6 贝叶斯 L2 单调 + τ=10 近 OLS | passed |
| T-07 | T030-7 披露键与文案 | passed |
| T-08 | T030-8 零耦合 | passed |
| T-09 | T030-9 run 七键 + 字段 + exit 0/2/3（含 thin→3） | passed |
| T-10 | T030-9b main exit 4 | passed |
| T-11 | T030-10 性能 <120 s | passed |
| T-12 | T030-11 低覆盖月剔除 | passed |
| T-13 | T030-12 共线 / 零方差（常数列必剔除） | passed |
| T-14 | T030-13 DML 守卫 | passed |
| T-15 | T030-1b 旋转预测保持 + 单位范数/正交 | passed |

**读数**：15 passed（3.82 s）；`ruff check` 两文件 All checks passed。全量回归：**2569 passed / 36 skipped / 0 failed**（1080.81 s，`out/p030_full_regression.log`；基线 2554 + 15）。

## 5. 验收统计

| 区段 | 通过 / 总数 |
|---|---|
| 文档一致性（C） | 7 / 7 |
| 功能（F） | 13 / 13 |
| 工程边界（K） | 5 / 5 |
| 测试（T） | 15 / 15 |
| **合计** | **40 / 40** |

## 6. E-TODO 出口（PROGRESS P-030 ①~⑥）

| # | 验收标准 | 落点 | 状态 |
|---|---|---|---|
| ① | 三方法评估表 | RESEARCH §4 | ✅ |
| ② | 独立 research 脚本 | 本清单 F-01~F-13 / T-01~T-15 | ✅ |
| ③ | 零新增依赖（默认） | K-02 | ✅ |
| ④ | 与 P-028 披露边界 | F-09 / K-04 | ✅ |
| ⑤ | 用户批准立项 | 2026-12-08 | ✅ |
| ⑥ | 结论 + 重访条件 | DESIGN §2 / §6 / RESEARCH §6 | ✅ |

## 7. Step 10 ADD 审计记录

**方式**：独立只读子代理，ADD 四阶段 + Iron Law 四盲区 + RULE-6 取证矩阵。**判定 PASS_WITH_FIXES（3.5/5；0×P1 / 2×P2 / 4×P3）**。

| # | 等级 | 发现 | 处置 |
|---|---|---|---|
| S10-1 | P2 | `_procrustes` 旋转取转置（E1 实测 align_err=2.81） | 改 `svd(b.T@a)`；T030-1 加 \|corr\|>0.8；T030-1b 预测保持 |
| S10-2 | P2 | 零方差列可被保留（NaN 相关被 nanmean 忽略） | 入口先剔除零方差列；T030-12 断言常数列进 `dropped` |
| S10-3 | P3 | 三个加法输出键未登记 | IMPL §3 + 本清单 D-030-7 |
| S10-4 | P3 | max_iter/月末/旋转/exit3/INV-10 缺直接断言 | T030-2/4/1b/9 已补 |
| S10-5 | P3 | 行数与状态未闭合 | 896 / 374 / 15；本清单 v1.1 |
| S10-6 | P3 | 退化度量与 exit3 边界模糊 | DESIGN D2/D4 已明确 |

**复核读数**：定向 15 passed（3.82 s）；ruff 两文件 All checks passed；全量 **2569/36/0**（1080.81 s）。残余 P3 文档项（状态行/行数/入口剔除说明）已订正。

## 8. 变更记录

| 版本 | 日期 | 变更 |
|---|---|---|
| 1.0 | 2026-12-09 | Step 7 初稿：D1-D8 映射 + 派生需求 D-030-1~6 + F/K/T 验收；定向 14 passed；Step 8/9/10 待回填 |
| 1.1 | 2026-12-09 | Step 8-10 回填：C 7/7、D-030-7、T-15（T030-1b）；Step 10 ADD 审计 0×P1/2×P2/4×P3 已处置；定向 15 passed；40/40 |
| 1.2 | 2026-12-09 | 最终收口：全量 2569/36/0（1080.81 s）；Step 10 复核 PASS 4.5/5；状态 final；验收通过 |
