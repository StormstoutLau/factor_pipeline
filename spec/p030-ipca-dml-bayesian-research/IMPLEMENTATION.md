# 实施文档：P-030 Stage B — IPCA / 贝叶斯收缩研究脚本

---

id: p030-ipca-dml-bayesian-research-IMPLEMENTATION
type: design
version: 1.3
status: verified
date: 2026-12-09
depends: [p030-ipca-dml-bayesian-research-DESIGN, p030-ipca-dml-bayesian-research-RESEARCH]
upstream: null
---

> **Feature**：独立只读研究脚本 `scripts/p030_ipca_bayes_research.py`——IPCA（K∈{1,2,3} 预注册）+ PCA 对照 + 前后半样本载荷稳定性；贝叶斯收缩仅先验敏感性（τ∈{0.01,0.1,1,10}）；DML 不实现。
> **状态**：verified（v1.3，2026-12-09：P-049 修复 D-6——掩码口径 / `winsor_rank_z` 引用 / EV 口径 / 列校验与退出码 / 极值屏蔽 / 新键登记 / T049-10 真实维度；v1.2 为 Step 10 ADD 审计 PASS_WITH_FIXES——0×P1 / 2×P2 / 4×P3，S10-1~S10-6 已订正）
> **基于设计**：[DESIGN.md](./DESIGN.md)（v1.4 verified）
> **基于调研**：[RESEARCH.md](./RESEARCH.md)（v1.2 verified）
> **基线**：v3.17.1，全量 **2554 passed / 36 skipped / 0 failed**
> **版本**：**不升版本**（研究脚本非包 API；`fit/transform` / `pipelines_v2` / 生产配置零改动）
> **依赖**：仅 numpy / pandas / scipy（既有）；零新增

---

## 1. 实施目标与前置

### 1.1 目标

1. 新增 `scripts/p030_ipca_bayes_research.py`（896 行；P-049 修复后 **974 行**）：自包含纯函数 + CLI；只读 pkl/parquet，只写 `out/`。
2. IPCA ALS：`r_{i,t+1}=f_{t+1}'Γ'z_{i,t}`；Γ 列单位范数、f 正交、符号约定；K∈{1,2,3} 全报。
3. PCA 对照：同面板同 K；解释方差 + 与 IPCA 因子的子空间主角度。
4. 载荷稳定性：前后半样本 Γ 子空间主角度 + Procrustes 对齐后逐因子相关（D2）。
5. 贝叶斯：月频横截面回归 + 独立高斯先验；σ̂² 用 OLS 残差 plug-in；仅 FS-A、仅报告先验敏感性。
6. 披露：D6 固定键 + 固定文案；`pit_status` 默认 `not_supported`，掩码开启才 `masked_pre_listing`。
7. 新增 `tests/test_backtest/test_p030_ipca_bayes_research.py`（374 行，15 例）覆盖 T030-1~13。

### 1.2 前置

| 项 | 值 |
|---|---|
| 测试入口 | `python -m pytest` |
| Python / 依赖 | 本机 3.13.5 运行；代码兼容 py310；numpy / pandas / scipy |
| 数据 | `E:\Ashare_data\_converted`（FS-A 6 因子）+ `market_data`（close/adj/amount/list_date） |
| 生产调用方 | 无；脚本无 `factor_pipeline` 导入；默认数值路径零变更 |
| 数据窗口 | 2020-01-02 ~ 2026-01-15；月频约 68-73 个月 |

### 1.3 低效排除（Step 5 必填）

| 低效操作 | 排除理由 | 替代 |
|---|---|---|
| 测试依赖 `E:\Ashare_data` | 环境不确定（RULE-3） | 合成面板 + `tmp_path` 小输入 |
| 日频全样本建模 | 研究口径为月频；日频噪声与算力浪费 | `to_period("M")` 月末最后交易日 |
| 全 K 网格搜索 | 违反 K 预注册 | 固定扫描 K=1..min(k_max,P) |
| 引入 sklearn/statsmodels 拟合 IPCA | 零新增依赖；IPCA 无现成实现 | numpy ALS 自实现 |
| 贝叶斯 MCMC | K=6 小模型无需采样；成本高 | 共轭高斯后验（plug-in σ̂²） |
| DML 代理实现 | 无 treatment/IV；伪因果 | 不实现（DESIGN D1） |
| 生产 pipeline 接线 | 违反独立入口 | CLI 脚本 + 零耦合守卫 |

## 2. 逐项改动（I-1~I-9）

### I-1 文件骨架与常量（L1-L51）

- 脚本头：设计依据、用法、退出码；`from __future__ import annotations`。
- 常量：`TOOL` / `VERSION="1.0"` / `FS_A`（6 因子）/ `PRICE_FACTORS`（4 因子）/ `TAU_GRID` / `MIN_MONTHS=36` / `MIN_STOCKS=300` / `MIN_FEATURE_COVERAGE=0.5` / `COND_LIMIT=1e8` / `DISCLOSURE_TEXT`。
- 估计路径不导入 `factor_pipeline`；不定义 `fit` / `transform`；不出现 `treatment` 估计符号。

### I-2 I/O 与因子构造（L58-L120）

- `_read_table`：`.parquet` → `read_parquet`，否则 `read_pickle`。
- `_load_factor`：沿 `construction_factors` / `price_volume_factors` × `.parquet` / `.pkl` 探测。
- `load_market`：close/adj/amount 索引转 datetime、列转 str；**列校验在 `reindex` 之前**（空交集 → `ValueError`；部分缺失 → warning，P-049 I-12）；adj/amount 按 close 对齐；list_date 可选。
- `build_price_factors`：沿 P-028 `verify_layer3_hac_real.build_factors` 口径（21d momentum、-5d reversal、-21d vol、amihud ×1e8）；amount 保持源单位（千元，横截面 rank 对尺度不变）。

### I-3 月频 / 掩码 / 窗口（L128-L186）

- `month_end_last`：`resample(pd.offsets.MonthEnd()).last().dropna(how="all")`（逐列最后非空值，对齐 P-028），输出 `PeriodIndex`。
- `monthly_returns`：`price_m.shift(-1)/price_m - 1`（复权价；禁止同期）。
- `mask_pre_listing`：`date < list_date` → NaN，仅内存；返回 before/after/masked_cells。**口径与 P-028 `build_eligible`（`list_date+365`）不同，不得互相替代**（P-049 D-4）。
- `available_windows`：逐特征 first/last/nan_ratio/n_columns（D5 披露 `ocf_yoy_processed` 止点）；**post-mask：在 `--mask-pre-listing` 之后计算**（P-049 H-14）；加法键 `nan_ratio_semantics={"overall":"daily_cell_share","monthly":"daily_mean_by_month"}`（P-049 R-2）。

### I-4 截面变换与面板（L196-L270）

- `winsor_rank_z`：1/99 缩尾 → rank → normal → zscore；缺失保持 NaN；**返回 `pd.Series`（保留索引，P-049 H-6）**。
- `prepare_panel`：按 period 求交；月内收益 `dropna` → **`|r|>1.0` 屏蔽并逐月计数**（P-049 H-2）→ <300 → `thin_month`；逐特征覆盖率 <50% → 整月 `low_coverage` 剔除 + warning；否则 Z 缺失填 0（截面均值）；返回 4 元组 `(records, warnings, dropped, extreme_counts)`。
- `panel_to_arrays`：股票并集对齐为 `(T,N,P)` / `(T,N)`。

### I-5 共线前置（L273-L322）

- `check_collinearity`：入口先剔除零方差 / 非有限方差列；相关矩阵 / 条件数 / 秩；条件数 >1e8 或秩亏 → 按平均绝对相关贪心剔除；全 NaN 相关时按方差最小剔除。
- 输出 `keep` / `dropped` / `condition_number` / `rank` / `correlation`。

### I-6 IPCA ALS（L329-L419）

- `_normalize`：f 的 QR → `Γ ← ΓRᵀ` + 列缩放；Γ 列单位范数、f 列正交（不强制 `f'f/T=I`）；符号约定「第一个有效月」。
- `als_ipca`：
  - Γ 步：`Σ_t kron(z_t'z_t, f_t f_t')` 解 `(P·K)` 线性系统；小岭 `1e-12`。
  - f 步：逐期 `lstsq(z_t Γ, r_t)`。
  - 每轮归一化后计算解释方差；`|ΔEV|<1e-6` 或 **200 轮**停止；**每轮 restart 重置 `converged`** 并输出（P-049 H-9）；`n_restarts=2` 取最优；`K>P` 抛 `ValueError`。

### I-7 PCA 对照与稳定性（L421-L503）

- `pca_baseline`：complete-case 股票；去均值 SVD；报告前 K 解释方差、分因子贡献、`n_stocks_total` / `coverage` / `comparability`。
- `subspace_angles`：QR + SVD，返回主角度（度）。
- `half_sample_stability`：前/后半样本各拟一次 ALS（`n_restarts=1`，seed 固定）；报告 Γ 子空间主角度、Procrustes 对齐后逐因子相关、两半 EV 与区间。

### I-8 贝叶斯先验敏感性（L509-L571）

- `bayes_prior_sensitivity`：逐月 OLS（去均值）；`σ̂²=SSR/(n-P-1)` plug-in；后验均值 `(X'X/σ̂²+I/τ²)^{-1}X'r/σ̂²`。
- 报告：`ols_mean` / `ols_sd` / 每个 τ 的 `posterior_mean` / `posterior_sd` / `l2_distance_to_ols` / `l2_ratio_to_ols` / `sign_stability`；不报告「最优 τ」。

### I-9 披露 / 输出 / 主流程（L577-L896）

- `build_disclosure`：D6 全键（`causal_claim` / `pit_status` / `industry_control` / `style_control` / `construction_id` / `premium_stage` / `evidence_level` / `pricing_claim` / `features` / `data_window` / `mask_counts` / `text`）。
- `_jsonable`：numpy 标量/数组（**含 `np.bool_` → `bool`**，P-049 H-8）、Period/Timestamp；非有限 float → `None`。
- `render_markdown`：IPCA 表（EV / 迭代 / PCA EV / 主角度 / 前后半样本主角度 / 退化标记）+ 贝叶斯表（含 L2 范数比）+ 披露 + warnings；**所有数值经 `_fmt`，非有限值 → `-`**（P-049 R-1）。
- `run(config)`：路径校验（2）→ `k_max < 1` → 2（P-049 R-3）→ 加载（`load_factors` 与 `load_market` 同一 try：缺失 2 / 列非法 2）→ 掩码 → 月频 → FS-A/FS-B → 共线 → K 扫描（IPCA + PCA + stability + **角度退化判据 `_degeneracy_flag`**）→ Bayes（FS-A）→ disclosure；`meta.dropped_months` 记录剔除月；`meta.extreme_returns` 记录极值计数；数据不足（3）；成功（0）。
- `main`：未预期异常 → 4；**仅 code=0 写 JSON/Markdown，失败只 stderr**（P-049 H-13）。

## 3. CLI 与输出契约

```
python scripts/p030_ipca_bayes_research.py \
  --factor-root E:\Ashare_data\_converted \
  --price-path E:\Ashare_data\market_data\stock_close.pkl \
  --adj-path E:\Ashare_data\market_data\stock_adj.pkl \
  --amount-path E:\Ashare_data\market_data\stock_amount.pkl \
  --list-date-path E:\Ashare_data\market_data\list_date_df.pkl \
  --start 2020-01-02 --end 2026-01-15 \
  --k-max 3 --bootstrap-seed 20261209 \
  --output-json out/p030_research.json \
  --output-md out/p030_research.md \
  [--mask-pre-listing]
```

- **JSON 顶层键**：`meta` / `ipca` / `pca` / `bayes` / `disclosure` / `warnings` / `available_windows`。
- **IPCA 每键**：`feature_set` / `features` / `k` / `n_months` / `n_stocks` / `explained_variance` / `n_iter` / **`converged`** / `angles_vs_pca` / `ipca_degenerates_to_pca` / **`degeneracy_rule` / `degeneracy_applicable`** / `stability` / `collinearity`（加粗为 P-049 新增加法键）。
- **PCA 每键**：`status` / `n_complete` / `n_stocks_total` / `coverage` / `comparability` / `explained_variance` / `explained_variance_by_factor`。
- **meta**：`tool` / `version` / `generated_at` / `start` / `end` / `k_max` / `seed` / `mask_pre_listing` / `dropped_months`（逐特征集 thin/low_coverage 计数）/ `collinearity`（逐特征集条件数、秩、剔除项、相关矩阵）/ **`extreme_returns`（逐特征集 `{total, by_month}`；仅非零月）**。
- **available_windows**：每特征 `first` / `last` / `nan_ratio` / `monthly_nan_ratio`（逐月缺失率）/ **`nan_ratio_semantics`（`overall=daily_cell_share`、`monthly=daily_mean_by_month`）** / `n_columns`；post-mask 计算。
- **disclosure**：D6 键 + `by_feature_set`（FS-A / FS-B 各自 construction_id 与窗口）。
- **退出码**：0 成功；2 输入缺失 / 输入非法（列名无交集、`--k-max < 1`）；3 单月 <300 剔除后月数 <36（两个特征集均不足）；4 未预期异常；**失败路径不写 `--output-json` / `--output-md`**。
- **不写 E3/E5/Layer 3 键**；不产生 τ 决策输入。

## 4. 测试映射（T030-1~13，实际 15 例）

| 测试 | 覆盖 | 读数 |
|---|---|---|
| T030-1 | ALS 合成恢复（f + Γ 子空间）+ 前后半样本稳定性 | 主角度 ≤5°、EV≥0.9；stability 主角度 ≤15°；Procrustes \|corr\|>0.8 |
| T030-1b | `_normalize` 预测保持 + Γ 单位范数 + f 列正交 | 通过 |
| T030-2 | K=1..3 扫描 + K=7 `ValueError` | 通过 |
| T030-3 | PCA 字段 / coverage / 分因子贡献可加降序 | 通过（断言按无条件 PCA 现实修正） |
| T030-4 | 月频 next-month 收益 | 通过 |
| T030-5 | list_date 掩码计数 + 源不变 | 通过 |
| T030-6 | 贝叶斯 L2 距离随 τ 单调不增 + τ=10 近 OLS | 通过 |
| T030-7 | 披露键 + 固定文案 | 通过 |
| T030-8 | 零耦合（无包导入 / fit/transform / τ 键） | 通过 |
| T030-9 | run 七顶层键 + 退化/角度/coverage/dropped 字段 + exit 0/2/3 | 通过 |
| T030-9b | main 坏输入 exit 4 | 通过 |
| T030-10 | 性能预算 <120 s | 通过 |
| T030-11 | 低覆盖月剔除 + warning | 通过 |
| T030-12 | 共线 / 零方差不崩溃 | 通过 |
| T030-13 | DML 关闭守卫 | 通过 |

**P-049 增补**：`tests/test_backtest/test_p049_audit_rework.py` 新增 T049-1~15（退化三情形 / 阈值键 / 极值 / thin / Series / 键集 / np.bool_ / converged / 列不匹配 / **真实维度 smoke 70×4000×10 / max_iter=5 / K=1..3 <30 s（T049-10）** / 失败不覆盖 / Markdown 非有限 / 语义键 / k_max / 四舍五入）；T030-10 保留为**缩比预算**（72×600×6），全流程真实维度外推 ≈165 s（0.0345 s/迭代 × 2400）——两者口径互补，不互相替代。

## 5. 首轮读数与修正

| 轮次 | 命令 | 读数 | 处理 |
|---|---|---|---|
| 1 | `python -m pytest tests/test_backtest/test_p030_ipca_bayes_research.py -q` | **2 failed / 12 passed** | T030-3 PCA EV 断言过严（IPCA 面板载荷逐月变化，非低秩）；T030-8 docstring「不 import factor_pipeline」误触发守卫 |
| 2 | 同上 | **14 passed**（2.52 s） | 测试改 (0,1] + 可加降序；docstring 改「估计路径不依赖」 |
| 3 | 同上（补 stability 断言后） | **14 passed**（2.45 s） | 通过 |
| 4 | Step 6 修正后（旋转公式 / 退化标记 / max_iter / 月末 / dropped / 测试扩展） | **14 passed**（2.02 s，无 warning） | 通过；待全量回归与 Step 8/10 |
| 5 | Step 10 ADD 修正后（Procrustes / 零方差列 / 直接断言 / INV-10） | **15 passed**（3.82 s）；`ruff check` 两文件 All checks passed | 通过；待最终全量回归 |
| 6 | 最终全量回归 | **2569 passed / 36 skipped / 0 failed**（1080.81 s） | 通过；基线 2554 + 15（`out/p030_full_regression.log`） |

> 说明：本轮为「先实现、后测试」顺序，首次读数即为上表第 1 轮；未伪造红→绿前置。Step 9 证据按实际读数登记。

## 6. 派生需求登记（Step 8 用）

| # | 派生需求 | 来源 | 处置 |
|---|---|---|---|
| D-030-1 | 「block bootstrap」以**前后半样本**实现（两个 block）；`--bootstrap-seed` 固定 ALS 重启/两半 seed | DESIGN D2 措辞与算力/契约最小化取舍 | 输出 `stability.n_first/n_second` + EV 区间 + 主角度 + Procrustes 相关；DESIGN v1.2 已同步措辞 |
| D-030-2 | PCA 解释方差断言不设 ≥0.8 | IPCA 面板载荷逐月变化，原始面板非低秩；无条件 PCA 只作对照读数 | T030-3 改 (0,1] + 分因子贡献可加/降序；退化标记在 `run` 输出 |
| D-030-3 | `construction_id` 用 D6 模板（`converted_6` / `converted_6+price_4`），实际保留特征另列 `features` | 共线剔除后名称会变，但 D6 模板要求固定 | disclosure 同时输出 `features` |
| D-030-4 | 共线全 NaN 相关时按方差最小剔除 | 零方差特征使 `np.nanargmax` 无定义 | T030-12 覆盖 |
| D-030-5 | amount 不做千元→元换算 | P-028 参考实现原样使用；rank 变换尺度不变 | DESIGN v1.2 D4 文字订正 + 脚本注释 |
| D-030-6 | PCA 仅 complete-case 子样本，EV 与 IPCA 全面板不可直接比较 | SVD 需要完整矩阵；S6-3 | `coverage` / `comparability` 披露；退化标记仅 coverage ≥0.8 时给出 |
| D-030-7 | 加法输出键：`meta.collinearity` / `available_windows.monthly_nan_ratio` / `disclosure.by_feature_set` | Step 10 S10-3 | IMPL §3 / 本表登记；不改变七顶层键 |
| D-030-8 | 贝叶斯特征数 = 共线剔除后 FS-A 特征数；`construction_id` 仍按 D6 模板（`converted_6`），实际特征见 `disclosure.features` 与 `bayes.n_features` | P-049 H-4 / D-2 | 不强行补至 6；文档登记，无代码 |
| D-030-9 | 加法输出键（P-049）：`ipca[*].converged` / `ipca[*].degeneracy_rule` / `ipca[*].degeneracy_applicable` / `meta.extreme_returns` / `available_windows[*].nan_ratio_semantics` | P-049 D-6 | IMPL §3 登记；七顶层键不变 |

## 7. 边界与不宣称

- 不宣称因果识别（`causal_claim=none`）；不宣称定价改进（`pricing_claim=none`）；证据等级 `research`。
- 不替代 P-028 披露结论；不进入 τ 决策；不构成生产信号。
- PIT 默认 `not_supported`；掩码开启仅标 `masked_pre_listing`，不标「PIT 已支持」。
- 行业 / 风格控制不适用（数据止于 2023-06），披露 `not_applied`。
- K 预注册，禁止看结果选 K；贝叶斯不报「最优 τ」。

## 8. 复现命令

```
python -m pytest tests/test_backtest/test_p030_ipca_bayes_research.py -q
python -m pytest -q
python scripts/p030_ipca_bayes_research.py --help
```

> 真实数据运行需受信环境与 `E:\Ashare_data`；本轮未执行（工作区 untrusted）。

## 9. 变更记录

| 版本 | 日期 | 变更 |
|---|---|---|
| 1.0 | 2026-12-09 | Step 5 初稿：脚本 830 行 + 测试 14 例；首轮 2F/12P → 14P；派生需求 D-030-1~5 登记 |
| 1.1 | 2026-12-09 | Step 6 独立复核 PASS_WITH_FIXES（0×P1/6×P2/8×P3）后回填：S6-1 旋转公式 / S6-2 退化标记 / S6-3 PCA 可比性 / S6-4 max_iter=200 / S6-5 月末最后非空 / S6-6 dropped_months / S6-7~S6-14 P3；脚本 877 行、测试 331 行；定向 14 passed（2.02 s）；状态 draft → verified |
| 1.2 | 2026-12-09 | Step 10 ADD 审计 PASS_WITH_FIXES（0×P1/2×P2/4×P3）后回填：S10-1 Procrustes 旋转 / S10-2 零方差列 / S10-3 输出键登记（D-030-7）/ S10-4 直接断言（T030-1b 等）/ S10-5 行数 896/374/15；定向 15 passed（3.82 s），ruff 绿 |
| 1.3 | 2026-12-09 | P-049 修复（D-6）：I-2 列校验 / I-3 掩码口径与 post-mask / I-4 极值屏蔽 + 4 元组 + Series / I-6 converged / I-9 `_fmt`/`np.bool_`/退出码/失败不写工件 / §3 新键登记（D-030-9）/ §4 T049-10 真实维度 / §6 D-030-8；决策与估计路径不变 |
