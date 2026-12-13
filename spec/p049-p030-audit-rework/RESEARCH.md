# 调研文档：P-030 审计遗留修复（P-049）— Step 1

---

id: p049-p030-audit-rework-RESEARCH
type: design
version: 1.1
status: verified
date: 2026-12-09
depends: [p049-p030-audit-rework-SESSION, p030-ipca-dml-bayesian-research-AUDIT, p030-ipca-dml-bayesian-research-DESIGN]
upstream: null
---

> **Feature**：P-030 Stage B 审计遗留 20 项（5×P2 + 15×P3）的逐项回源与修复方案调研；T1，改动研究脚本 + 测试 + spec 文档。
> **状态**：verified（v1.1，2026-12-09：Step 2 独立复核 PASS_WITH_FIXES——0×P1/0×P2/5×P3，S2-F1~S2-F5 已订正，记录 §10；v1.0 为 Step 1 调研）
> **Spec 步骤**：Step 1
> **基线**：v3.17.1；P-030 脚本 896 行 / 测试 374 行 15 例；AUDIT v1.1（0×P1 / 5×P2 / 15×P3）
> **输入依据**：[SESSION](SESSION.md)；[P-030 AUDIT v1.1](../p030-ipca-dml-bayesian-research/AUDIT.md) §4/§9；[P-030 DESIGN v1.3](../p030-ipca-dml-bayesian-research/DESIGN.md)；[P-030 IMPLEMENTATION v1.2](../p030-ipca-dml-bayesian-research/IMPLEMENTATION.md)；P-028 参考实现 `scripts/verify_layer3_hac_real.py`

---

## 1. 调研目标

1. 把 AUDIT v1.1 的 20 项逐项落到**精确行号 / 文档节**，确认现状与修复点。
2. 用独立探针裁决 **Q-1（退化判据）**：验证「子空间主角度判据」在「有信号 / 纯噪声 / 真退化 / 弱信号」四情形下能否区分。
3. 确认每项修复的**影响面**（是否改变样本、输出契约、退出码）与测试落点。
4. 登记未决项，供 Step 2 复核与 Step 3 裁决。

**范围**：只读代码 + 合成探针；不执行真实数据（`E:\Ashare_data` untrusted）；不写实现。

---

## 2. 调研方法

| 通道 | 用途 |
|---|---|
| Read 回源 | `scripts/p030_ipca_bayes_research.py` 全文（L78-L892 关键段逐段确认）；`tests/test_backtest/test_p030_ipca_bayes_research.py` |
| 合成探针 | Q-1 四情形（临时脚本，工作区外） |
| 文档比对 | DESIGN v1.3 / IMPL v1.2 / SESSION v1.5 / CHECKLIST v1.2 |

**降级声明**：真实数据未跑；H-2 的真实影响、H-1 的真实覆盖率仍为未实测（AUDIT §6 已登记）。

---

## 3. 逐项事实核对（20 项）

### 3.1 P2（5 项）

| # | 现状（回源） | 精确落点 | 修复点 | 影响面 |
|---|---|---|---|---|
| H-1 | 退化判定 `abs(ipca_ev - pca_ev) < 0.05`，两 EV 口径不同（IPCA 无截距全局均值 SST；PCA 逐股去均值方差份额）；EV 无定义注释 | [`run` L802-L809](file:///f:/Coding/factor_pipeline/scripts/p030_ipca_bayes_research.py#L802-L809)；[`explained_variance` L355-L366](file:///f:/Coding/factor_pipeline/scripts/p030_ipca_bayes_research.py#L355-L366) | 改**角度判据**（Q-1 探针支持，阈值 15°）；EV 仅读数；DESIGN D2/R-1 同步；**IMPL §2 I-6 同步**（S2-F3） | JSON `ipca_degenerates_to_pca` 语义变化；无生产消费者 |
| H-2 | `r = ret_m.loc[period].dropna()`，无 `\|r\|>1` 屏蔽 | [`prepare_panel` L232](file:///f:/Coding/factor_pipeline/scripts/p030_ipca_bayes_research.py#L232) | 加 `MAX_ABS_RETURN=1.0` 屏蔽 + 计数；DESIGN D5 登记；**IMPL §2 I-4 同步**（S2-F3） | 面板样本变化 → EV / 贝叶斯读数变化（需 before/after） |
| H-3 | `avg_stocks < MIN_STOCKS` 守卫不可达（`prepare_panel` 默认按月 ≥300） | [`run` L766-L771](file:///f:/Coding/factor_pipeline/scripts/p030_ipca_bayes_research.py#L766-L771) | 删除死代码；T030-9 注释订正；DESIGN D4/D8 表述改「单月门槛」；**IMPL §3 L140「月均股票 <300」与 CHECKLIST F-11/T-09 证据描述同步订正**（S2-F2） | 无（仅清理） |
| H-4 | 贝叶斯 `x[:, :, keep]` 后特征数可 <6；`bayes.n_features` 已输出 | [`run` L783-L784 / L838-L839](file:///f:/Coding/factor_pipeline/scripts/p030_ipca_bayes_research.py#L783-L839) | DESIGN D3 + IMPL §6 登记「沿用共线剔除后特征集」 | 无代码 |
| H-5 | DESIGN D5 称「沿 P-028 固定口径」；P-028 当前口径 `winsor_z`，`winsor_rank_z` 仅 EIV 变体 | DESIGN D5；`EIV_SENSITIVITY_P028.md` L31/L44；`verify_layer3_hac_real.py` L84-L89 | 订正引用；**改写 D5「`winsor_z` 作为敏感性对照，不混用」句为已兑现承诺**（该句属未兑现漂移，S2-F4）；显式登记不做 `winsor_z` 敏感性臂 | 无代码 |

### 3.2 P3（15 项）

| # | 现状（回源） | 精确落点 | 修复点 | 影响面 |
|---|---|---|---|---|
| H-6 | `return (norm - mu) / sd` → `ndarray`（注解 `-> pd.Series`） | [L212](file:///f:/Coding/factor_pipeline/scripts/p030_ipca_bayes_research.py#L212) | 包 `pd.Series(..., index=series.index)` | 下游 `pd.DataFrame` 改按索引对齐（同序，行为不变） |
| H-7 | `insufficient` 分支无 `kept_features` | [L283-L286](file:///f:/Coding/factor_pipeline/scripts/p030_ipca_bayes_research.py#L283-L286) | 补 `"kept_features": list(feature_names)` | 键集统一（`run` 不可达） |
| H-8 | `_jsonable` 无 `np.bool_` 分支 | [L619-L637](file:///f:/Coding/factor_pipeline/scripts/p030_ipca_bayes_research.py#L619-L637) | 加 `np.bool_ → bool` | 潜在缺口消除 |
| H-9 | `candidate` 无 `converged` | [L419-L426](file:///f:/Coding/factor_pipeline/scripts/p030_ipca_bayes_research.py#L419-L426) | 循环内标记 `converged` 并输出 | JSON 加法键 |
| H-10 | `adj/amount` 仅 `reindex`，列名不匹配 → 全 NaN | [L82-L106](file:///f:/Coding/factor_pipeline/scripts/p030_ipca_bayes_research.py#L82-L106)；[`run` L721-L725](file:///f:/Coding/factor_pipeline/scripts/p030_ipca_bayes_research.py#L721-L725) | 列交集为空 → `ValueError`；`run` 捕获 → exit 2 | 非法输入退出码 3 → 2（根因明确） |
| H-11 | 掩码口径 `date < list_date` 与 P-028 `+365 天` 不同未登记 | DESIGN D7；IMPL §2 I-3 | 文档登记 | 无代码 |
| H-12 | T030-10 缩比（72×600×6 / 60 迭代 / 1 restart） | [测试 L333-L341](file:///f:/Coding/factor_pipeline/tests/test_backtest/test_p030_ipca_bayes_research.py#L333-L341) | 新增 T030-10b（70×4000×10, `max_iter=5`）；IMPL 登记外推 | 测试时长 +≈1 s |
| H-13 | `main` 无条件写 `--output-json`（exit 2/3 覆盖成功工件） | [`main` L875-L892](file:///f:/Coding/factor_pipeline/scripts/p030_ipca_bayes_research.py#L875-L892) | 失败不写 JSON（只 stderr） | 失败路径无工件（可接受，Q-4） |
| H-14 | `windows` 在掩码后计算 | [`run` L740](file:///f:/Coding/factor_pipeline/scripts/p030_ipca_bayes_research.py#L740) | IMPL §3 说明 post-mask | 无代码 |
| H-15 | IMPL L16「DESIGN v1.2」/ L75 `resample("ME")`；SESSION L84「877 行 + 14 例」 | IMPL L16/L75；SESSION L84 | 文档订正 | 无代码 |
| H-16 | TDD 红阶段未前置（已披露） | IMPL §5 | 观察项登记，不回溯 | 无 |
| R-1 | `l2_distance_to_ols` / `sign_stability` 直出 | [L686-L689](file:///f:/Coding/factor_pipeline/scripts/p030_ipca_bayes_research.py#L686-L689) | 改用 `_fmt`（6 / 3 位） | Markdown 显示 |
| R-2 | `monthly_nan_ratio` = 日度缺失率月均 | [L179-L188](file:///f:/Coding/factor_pipeline/scripts/p030_ipca_bayes_research.py#L179-L188) | 加法键 `nan_ratio_semantics`；IMPL 说明 | JSON 加法键 |
| R-3 | `k_max = int(config.get("k_max", 3))` 无校验 | [`run` L713](file:///f:/Coding/factor_pipeline/scripts/p030_ipca_bayes_research.py#L713) | `k_max < 1` → exit 2 | 非法输入 0 → 2 |
| R-4 | `int(avg_stocks)` 截断 | [`run` L841](file:///f:/Coding/factor_pipeline/scripts/p030_ipca_bayes_research.py#L841) | `int(round(avg_stocks))` | 披露数值 ±1 |

---

## 4. Q-1 探针读数（核心裁决依据）

**构造**（T=60 / N=320 / P=6 / seed=11）：
- **a 有信号**：`r = (zγ)f' + 0.01·ε`（同 T030-1 构造）
- **b 纯噪声**：`r = ε`（z 无关）
- **c 真退化**：`r = fβ' + 0.01·ε`，`z[:, :, :2] = β`（特征 = 收益载荷；IPCA 应精确恢复 PCA 因子）
- **d 弱信号**：`r = 0.15·(zγ)f' + 1.0·ε`（信噪比 ≈0.15）

| 情形 | K | IPCA EV | PCA EV | \|ΔEV\| | 最大角度 | 角度<5° | 旧 EV 判据 |
|---|---:|---:|---:|---:|---:|---|---|
| a 有信号 | 1 | 0.9372 | 0.1385 | 0.7986 | **64.45°** | False | False |
| a 有信号 | 2 | 1.0000 | 0.2195 | 0.7805 | **80.41°** | False | False |
| a 有信号 | 3 | 1.0000 | 0.2802 | 0.7197 | **80.55°** | False | False |
| b 纯噪声 | 1 | 0.0047 | 0.0344 | 0.0297 | 85.52° | False | **True（误报）** |
| b 纯噪声 | 2 | 0.0084 | 0.0660 | 0.0575 | 82.44° | False | False |
| b 纯噪声 | 3 | 0.0117 | 0.0971 | 0.0853 | 85.59° | False | False |
| c 真退化 | 1 | 0.5594 | 0.5525 | 0.0069 | **9.57°** | **False（5° 过严）** | True |
| c 真退化 | 2 | 0.9999 | 1.0000 | 0.0000 | **9.61°** | **False（5° 过严）** | True |
| c 真退化 | 3 | 0.9999 | 1.0000 | 0.0000 | 85.32° | False | True |
| d 弱信号 | 1 | 0.0818 | 0.0358 | 0.0460 | 74.65° | False | **True（误报）** |
| d 弱信号 | 2 | 0.0910 | 0.0684 | 0.0225 | 69.98° | False | **True（误报）** |
| d 弱信号 | 3 | 0.0939 | 0.1003 | 0.0064 | 80.45° | False | **True（误报）** |

**读数结论**：
1. **旧 EV 判据 12 格中 4 格误报**（纯噪声 K=1；弱信号 K=1/2/3）——弱信号下 IPCA EV 0.08 > PCA 0.036（有真实增量），却因绝对差 <0.05 被判「退化」。
2. **角度判据 5° 在真退化 K=1/2 漏报**（9.57° / 9.61° > 5°）——5° 不可用。
3. **角度判据 15° 在 12 格中 11 格正确**：真退化 K=1/2 捕获（9.6° < 15°）；有信号（64°+）、纯噪声（82°+）、弱信号（70°+）均不触发。**安全边际 64.45 / 9.61 ≈ 6.7×**。
4. 真退化 K=3 的角度 85.32° 是 **K > 真实因子数（2）** 的结果（第 3 个 IPCA 因子与第 3 个 PCA 主成分均为噪声方向）→ 判据在 K 超过真实因子数时**不适用**，需在 DESIGN 说明。
5. 「有信号时角度大」的机制：IPCA 因子是**条件因子**（对 z 加权），PCA 是**无条件主成分**；当载荷时变（zγ）时两者方向差异大 → 角度大恰是 IPCA 有增量的表现。**方案 A 不会把「IPCA 更强」误判为「退化」**。

> **S2-F5 注（Step 2 复核）**：角度值**不可逐位复现**（复核独立探针 6/12 格超 ±2°，最大差 18°，均为噪声/弱信号主导的不稳定方向；EV 12/12 在 ±0.02 内）。上表角度读数**以定性分离为准**：旧判据误报格集合、5° 漏报、15° 阈值 11/12、安全边际（复核 9.7× ≥ 本文 6.7×）四项定性结论 100% 复现。Q-1 裁决依据定性结论成立，不依赖具体角度数值。

---

## 5. 修复方案评估（Q-1~Q-7）

| # | 方案 | 读数 / 论证 | 倾向 |
|---|---|---|---|
| **Q-1** | **A** 角度判据（阈值 **15°**）；**B** 移除判定仅报读数；**C** 同口径 EV | 探针：A 在 12 格中 11 格正确（唯一例外是 K>真因子数，判据本身不适用）；B 最安全但失去判定；C 需为 PCA 额外估计载荷，复杂且与「PCA 无特征载荷」冲突 | **A（阈值 15°，预注册）**；DESIGN 注明 K>真因子数不适用；保留 EV 为读数 |
| **Q-2** | **A** 加 `\|r\|>1` 屏蔽 + 计数；**B** 仅登记不做 | P-028 参考实现有该屏蔽；研究估计应剔除极端值；A 可量化（before/after） | **A** |
| **Q-3** | **A** 仅订正引用 + 登记不做；**B** 新增 `--transform` 双口径 | B 使计算量/输出翻倍，超出「遗留修复」范围；P-027 已固定 `winsor_rank_z` | **A** |
| **Q-4** | **A** 失败不写 JSON；**B** 写 `*.error.json` | A 最简、不覆盖成功工件；退出码已表达状态 | **A** |
| **Q-5** | **A** 列交集空 → `ValueError` → exit 2；**B** 仅 warning | A 根因明确；全 NaN 会静默落入 exit 3（误导） | **A** |
| **Q-6** | **A** 保留键名 + `nan_ratio_semantics`；**B** 改名 | A 不破坏既有断言/契约 | **A** |
| **Q-7** | **A** 新增 T030-10b 真实维度 smoke；**B** 仅文档登记 | A 成本约 1 s（实测 0.0345 s/迭代 × 5 × 3 K） | **A** |

**H-2 计数落点设计**：`prepare_panel` 返回 4 元组 `(records, warnings, dropped, extreme_counts)`；`extreme_counts: Dict[str, int]` 逐月记录被屏蔽的股票数；`run` 汇总入 `meta.extreme_returns`。**调用点 2 处**（S2-F1 订正：`run` L757 循环单点覆盖 FS-A/FS-B 两轮 + 测试 T030-11 L351；Step 1 原文「3 处（run ×2）」计数错误）。

---

## 6. 未决项登记

| # | 未决项 | 判据 | 当前倾向 |
|---|---|---|---|
| U-1 | Q-1 阈值 15° 是否在真实面板上仍安全 | 真实面板的 `angles_vs_pca` 分布（未实测，untrusted） | 15°；若真实读数落在 10-20° 区间需重审 |
| U-2 | H-2 屏蔽后真实面板的样本损失 | 真实 `\|r\|>1` 占比（未实测） | 屏蔽；计数披露 |
| U-3 | H-13 失败路径是否完全无工件可接受 | 用户/运维是否依赖失败 JSON | 可接受（退出码 + stderr） |
| U-4 | H-10 部分列缺失（非空交集）是否 warning | 是否影响 `adj_price` 完整性 | Step 3 定（倾向 warning + 继续） |
| U-5 | `converged` 字段是否加入 `render_markdown` | 报告可读性 | Step 3 定（倾向列加「收敛」） |

---

## 7. 引用验证（F4）

| 声明 | 来源 | 状态 |
|---|---|---|
| 退化判定 L802-809 | 脚本 Read | ✅ |
| `prepare_panel` L232 无极值屏蔽 | 脚本 Read | ✅ |
| `avg_stocks` 守卫 L766-771 | 脚本 Read | ✅ |
| `winsor_rank_z` L212 返回 ndarray | 脚本 Read + 探针 A-21 | ✅ |
| `insufficient` L283-286 缺键 | 脚本 Read | ✅ |
| `_jsonable` L619-637 | 脚本 Read | ✅ |
| `candidate` L419-426 | 脚本 Read | ✅ |
| `load_market` L82-106 | 脚本 Read | ✅ |
| `main` L875-892 无条件写 JSON | 脚本 Read | ✅ |
| `render_markdown` L686-689 | 脚本 Read | ✅ |
| `available_windows` L179-188 | 脚本 Read + 探针 E-2 | ✅ |
| `k_max` L713 无校验 | 脚本 Read + 探针 E-3 | ✅ |
| `int(avg_stocks)` L841 | 脚本 Read | ✅ |
| P-028 `winsor_z` 口径 | `verify_layer3_hac_real.py` L84-L89 | ✅ |
| P-028 EIV 含 `winsor_rank_z` 变体 | `EIV_SENSITIVITY_P028.md` L31/L44 | ✅ |
| Q-1 四情形读数 | 探针（工作区外临时脚本，2026-12-09） | ✅ |

---

## 8. 对 Step 2（独立复核）的输入

1. 核对 20 项落点行号与现状描述是否与当前代码一致（重点：L802-809 / L232 / L766-771 / L686-689 / L875-892）。
2. 独立复跑 Q-1 探针（四情形），确认「旧判据 4 格误报、角度 15° 11/12 正确」的读数可复现。
3. 检查 H-2 的 4 元组签名变更影响面（3 处调用）是否完整。
4. 检查 H-13「失败不写 JSON」是否破坏 T030-9b / 既有工件约定。
5. 检查 Q-3「不做 winsor_z 臂」是否与 DESIGN D5 的「敏感性对照」表述冲突。
6. 确认无遗漏：AUDIT v1.1 的 20 项是否全部有落点（对照 §3 表）。

---

## 9. 变更记录

| 版本 | 日期 | 变更 |
|---|---|---|
| 1.0 | 2026-12-09 | Step 1 调研：20 项逐项回源（行号 + 修复点 + 影响面）；Q-1 四情形探针（旧 EV 判据 4 格误报 / 角度 15° 11/12 正确、安全边际 6.7×）；Q-1~Q-7 方案评估；U-1~U-5；引用验证 16 条 |
| 1.1 | 2026-12-09 | Step 2 独立复核 PASS_WITH_FIXES（0×P1/0×P2/5×P3）后订正：F-1 H-2 调用点 3→2（run 循环单点）/ F-2 H-3 补 IMPL L140 与 CHECKLIST F-11/T-09 落点 / F-3 H-1/H-2/H-5 补 IMPL I-6/I-4 条目 / F-4 Q-3 显式含 DESIGN D5「winsor_z 对照」句改写 / F-5 §4 加注「角度以定性分离为准」（复核独立探针：EV 12/12 复现、定性结论 100% 复现、安全边际 9.7×）；状态 draft → verified |

## 10. Step 2 独立复核记录（2026-12-09）

**方式**：独立只读子代理（general-purpose，Agent ID `bddf854a`，未参与撰写、未修改工作区文件；探针脚本置 Temp）。**异构性**：Step 1 撰写方为 DeepSeek-V4.1-Flash，本会话复核主代理为 GLM-5.3-Flash（基座异构成立）；子代理与本会话同基座（GLM），仅上下文隔离，标注**同基座降级（子代理层）**——结论以回源证据与独立探针重建，E5 推测不支撑判定。**判定 PASS_WITH_FIXES（0×P1 / 0×P2 / 5×P3）**，主代理逐条回源核验后全部采信并订正（见 §9 v1.1）。

| 编号 | 等级 | 发现（证据） | 处置 |
|---|---|---|---|
| S2-F1 | P3 | H-2「3 处调用（run ×2 + T030-11）」计数错误：全仓 `prepare_panel(` 调用点实为 2 处（脚本 L757 循环单点 + 测试 L351）；主代理回源 grep 确认 | §5 落点设计改为「2 处调用点」 |
| S2-F2 | P3 | H-3 漏两处同源落点：IMPL L140「月均股票 <300」、CHECKLIST F-11/T-09 证据描述 | §3 H-3 修复点补两落点 |
| S2-F3 | P3 | H-1/H-2/H-5 修复点未列 SESSION 矩阵已有的 IMPL §2 I-6/I-4 条目 | §3 三行补 IMPL 条目 |
| S2-F4 | P3 | Q-3 方案 A 未点名需改写 DESIGN D5 L92「`winsor_z` 作为敏感性对照，不混用」句（该句属未兑现承诺，只订正引用会留下漂移） | §3 H-5 修复点显式含该句改写 |
| S2-F5 | P3 | §4 角度值不可逐位复现（复核探针 6/12 格超 ±2°，最大 d K2 差 18°；EV 12/12 在 ±0.02 内）；定性结论 100% 复现（误报格集合一致 / 5° 漏报 / 15° 11/12 / 安全边际 9.7×≥6.7×） | §4 加「以定性分离为准」注 |

**复核员核验读数（主代理回源确认）**：20 项行号 20/20 准确（现状描述抽查成立，含 H-1 EV 两口径 L363/L451、H-13 L883-888）；Q-1 定性结论 4/4 复现；C 影响「2 处、影响面小」结论不变；D T030-9b 只断言 exit 4、失败不写 JSON 不破坏任何断言；E DESIGN D5 该句需同步改写已并入修复点；F AUDIT 20 项全覆盖无多余、frontmatter/引用 16 条成立。

**不确定项（复核员登记，主代理确认保留）**：① 真实面板角度分布与 `|r|>1` 占比（U-1/U-2，untrusted）；② 探针角度差异只能归因「随机方向不稳定」，无法逐位归因 rng 消耗顺序；③ T030-10b ~1 s 预估未实测；④ CHECKLIST 仅核 F-11/T-09/T-10 相关行，未逐行审 40/40。
