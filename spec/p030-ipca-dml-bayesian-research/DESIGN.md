# 设计文档：P-030 IPCA / DML / 贝叶斯收缩——Step 3-4 裁决

---
id: p030-ipca-dml-bayesian-research-DESIGN
type: design
version: 1.4
status: verified
date: 2026-12-09
depends: [p030-ipca-dml-bayesian-research-RESEARCH, p028-eiv-applicability-audit-SESSION, p048-pit-data-repair-RESEARCH]
upstream: null
---

> **Feature**：Wave 2 研究分支裁决——DML 关闭；IPCA 进入 Stage B（研究性对照）；贝叶斯收缩仅做先验敏感性；Stage B 为独立 T1 脚本 + 测试，不接生产。
> **状态**：verified（v1.4，2026-12-09：P-049 审计遗留修复 D-1~D-5——退化判据改子空间角度 15° / 贝叶斯特征数 / 变换引用与极值屏蔽 / 掩码口径 / 单月样本门槛；v1.3 为 Step 10 ADD 审计 0×P1 / 2×P2 / 4×P3，S10-1~S10-6 已订正，记录 §7.2）
> **Spec 步骤**：Step 3-4（DESIGN 决策表 + 复核）
> **批次档位**：T3 裁决；Stage B 按 **T1** 实施（`scripts/` + `tests/`）
> **基线**：v3.17.1，全量 **2554 passed / 36 skipped / 0 failed**
> **输入依据**：[RESEARCH v1.2 verified](RESEARCH.md)；[SESSION v1.5](SESSION.md)；[P-028 审计](../p028-eiv-applicability-audit/SESSION.md)；[P-048 RESEARCH v1.1](../p048-pit-data-repair/RESEARCH.md)；[PROGRESS P-030](../../docs/PROGRESS.md#L43)；[EIV 构造敏感性](../../docs/analysis/EIV_SENSITIVITY_P028.md)

---

## 1. 裁决摘要

| 方法 | 裁决 | Stage B | 关键约束 |
|---|---|---|---|
| DML | **不可行，关闭** | 不进入 | 无因果 treatment / IV / 识别假设；不得代理实现 |
| IPCA | **有条件可行** | **进入**（研究性对照） | K∈{1,2,3} 预注册；PCA 对照；月频；不宣称定价 |
| 贝叶斯收缩 | **有条件可行（低信息增益）** | **进入（最小先验敏感性）** | K=6；高斯共轭先验；仅报告先验敏感性 |

---

## 2. 决策表（D1-D8）

### D1 DML 关闭（不进入 Stage B）

- **依据**：RESEARCH R-3——无因果 treatment、无 IV（P-028）、条件 ignorability 不可辩护；仓内 `factor_significance.py` 的 treatment 轮询是 PDS 显著性检验，不是因果干预。
- **动作**：不写 DML 脚本；RESEARCH 记录「PDS 双重 Lasso 是未来非因果正交化推断的最接近锚点」。
- **重访**：出现政策冲击 / 自然实验 / 有效 IV。

### D2 IPCA 进入 Stage B（研究性对照）

- **模型**：`r_{i,t+1} = β_{i,t}' f_{t+1} + ε`，`β_{i,t} = Γ' z_{i,t}`；ALS 交替估计，收敛容差 `1e-6`，最大迭代 200。
- **旋转归一化（Step 4 C-1；Step 6 S6-1 / Step 8 订正）**：每轮 ALS 后对 Γ 做列单位范数归一化、对 f 做列正交化（`f'f` 为对角；**不强制 `f'f/T=I`**，因与 Γ 列单位范数不可同时满足）；符号约定「每个因子在 f 的第一个有效月取正」；报告旋转不变指标（解释方差、子空间主角度、Procrustes 对齐后的载荷相关）。
- **K 预注册**：`K ∈ {1,2,3}` 全部报告；禁止看结果选 K；K 必须 ≤ P（特征数）；显式负例：P=6 时传 K=7 必须抛 `ValueError`。
- **载荷稳定性（Step 6 S6-7 订正）**：以样本前/后半为两个 block（不额外重采样）；`--bootstrap-seed` 固定 ALS 重启与两半 seed；报告 Γ 子空间主角度、解释方差区间与 Procrustes 相关。
- **特征集（预注册，二选一全跑）**：
  - **FS-A（P=6）**：`current_ratio` / `debt_ratio` / `LT_debt_ratio` / `ocf_yoy_processed` / `UTR_turnover` / `UTR_turnover_new`。
  - **FS-B（P=10）**：FS-A + 价格派生 4 因子（`momentum_1m` / `reversal_1w` / `volatility_1m` / `amihud_1m`，按 P-028 `build_factors` 定义与定向）。
  - `momentum_3m` / `high_52w` 不纳入（与 momentum_1m 高度重叠，预注册排除）。
- **PCA 对照（Step 6 S6-3 订正；P-049 D-1 订正）**：同一面板、同一 K，报告解释方差与子空间主角度；PCA 在 complete-case 股票子样本上估计，输出 `coverage` 与 `comparability="complete_case_subset"`，仅当覆盖率 ≥80% 时计算退化标记；PCA 无特征载荷，Procrustes 仅用于 IPCA 前后半样本 Γ。退化判定改用**子空间主角度**：若 **IPCA 因子子空间与 PCA 因子子空间的子空间主角度最大值 < 15°**，标记 `ipca_degenerates_to_pca=True` 并披露；**EV 仅各自报告、不得跨口径比较**（IPCA：无截距、SST 以全局均值为基准、可为负；PCA：逐股去均值后的方差份额）。K > 真实因子数时角度可能接近 90°，判据在该区间不适用（`degeneracy_applicable` 只表达前置条件）。
- **输出**：每个 (特征集, K) 的收敛迭代、解释方差、载荷稳定性（前后半样本子空间主角度 + Procrustes 相关）、PCA 对照读数。
- **不宣称**：不输出「定价改进」「新因子」结论；不替代 P-028。

### D3 贝叶斯收缩进入 Stage B（最小先验敏感性）

- **模型**：月频横截面回归 `r_{i,t+1} = α_t + Σ_k β_{k,t} f_{k,i,t} + ε`，对 `β_{k,t}` 施加独立高斯先验 `N(0, τ²)`；`τ ∈ {0.01, 0.1, 1.0, 10.0}`（强收缩 → 近似平坦）。
- **σ² 处理（Step 4 C-3）**：每月用 OLS 残差方差 `σ̂²_t` 作为 **plug-in**（固定，不再设先验）；此时后验为共轭高斯，均值 `β_post = (X'X/σ̂² + I/τ²)^{-1} X'r/σ̂²`。
- **报告**：每个 τ 的后验均值 / 后验 sd / 相对 OLS 的收缩幅度（L2 范数比）/ 系数符号稳定性；**不报告「最优 τ」**。T030-6 的「单调靠近 OLS」指 L2 距离随 τ 增大而单调不增，不宣称逐系数单调。
- **边界**：这是**先验敏感性练习**，不是 KNS (2020) 高维 SDF 复刻；不宣称样本外定价改进。
- **特征集**：仅 FS-A（P=6），月频；与 IPCA 共用面板。若共线前置（D5）剔除冗余特征，贝叶斯使用**剔除后**特征集；`bayes.n_features` 如实输出，不强行补至 6。

### D4 Stage B 形态（T1）

- **脚本**：`scripts/p030_ipca_bayes_research.py`（独立；**估计路径不 import `factor_pipeline`**；如需 PIT 审计可沿 P-029 先例惰性导入 `factor_pipeline.backtest.*`）。
- **测试**：`tests/test_backtest/test_p030_ipca_bayes_research.py`（T030-1~T030-13）。
- **CLI**：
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
- **输入用途**：`--adj-path` 用于构造复权价 `adj_price = close × adj`（FS-B 与收益都使用）；`--amount-path` 用于 `amihud_1m`（保持源单位千元，与 P-028 参考实现一致；`winsor_rank_z` 对尺度不变）；`--bootstrap-seed` 用于载荷稳定性前后半样本拟合。
- **输出 JSON 顶层键**：`meta` / `ipca` / `pca` / `bayes` / `disclosure` / `warnings` / `available_windows`（各特征可用起止日期与 NaN 率）。
- **退出码**：0 成功；2 输入缺失 / 输入非法（列名无交集、`--k-max < 1`）；3 数据不足（**FS-A 与 FS-B 均**在逐月剔除单月有效股票 <300 的月份后月数 < 36）；4 计算失败。
- **版本**：不升版本（研究脚本，沿 P-029 口径）。
- **依赖**：仅 numpy / pandas / scipy（既有）；零新增。

### D5 频率与面板口径

- **月频子样本**：按 `to_period("M")` 对齐（不按日历月末日期硬匹配）；构造因子取每月 ≤ 月末最后交易日的最后值；`UTR_turnover*` 为月频，按同一 period 对齐。
- **收益**：`adj_price_m.shift(-1)/adj_price_m - 1`（复权价）；禁止用裸 `close` 或同期收益。
- **窗口**：2020-01-02 ~ 2026-01-15；月数目标 68-73；`available_windows` 逐特征披露实际可用窗口（`ocf_yoy_processed` 止于 2025-12-22，2026-01 月按缺失处理）。
- **最小样本**：单月有效股票 ≥ 300；不足的月份剔除并计数；剔除后月数 < 36 → exit 3。
- **缺失处理（Step 4 B-2 订正；P-049 D-3 订正）**：每月每特征做**固定截面变换 `winsor_rank_z`**（1/99 缩尾 → rank → normal → zscore，沿 P-027 Stage 1；P-028 EIV 报告含该变体，但 P-028 **当前口径**为 `winsor_z`）；`winsor_z` 为 P-028 当前口径；**本批不实现 `winsor_z` 敏感性臂**（如需另立批次），跨批次比较须注明口径差异。缺失值填 0（即截面均值）；**禁止时序插补 / 前后向填充**；逐特征披露月度缺失率；若某特征当月非缺失覆盖率 <50%，该月标记 `low_coverage` 并剔除，计入 `warnings`。**收益极值屏蔽**：月度收益 `|r| > 1.0`（`MAX_ABS_RETURN`）按缺失处理（沿 P-028 `cross_section_prep`），逐月计数入 `meta.extreme_returns`，禁止静默丢弃；屏蔽可能使原本 ≥300 股的月份变薄。
- **共线前置（U-8）**：建模前输出特征相关矩阵、条件数与秩；条件数 >1e8 或秩亏 → `warnings` 并剔除冗余特征（预注册规则：按方差膨胀/相关性从高到低剔除）。
- **行业 / 风格控制**：不做（数据止于 2023-06），披露 `industry_control=not_applied` / `style_control=not_applied`。

### D6 披露模板（强制）

`disclosure` 至少含：
```
causal_claim: "none"
pit_status: "not_supported" | "masked_pre_listing"
industry_control: "not_applied"
style_control: "not_applied"
construction_id: "FS-A:converted_6:winsor_rank_z" | "FS-B:converted_6+price_4:winsor_rank_z"
premium_stage: "monthly_next_return"
evidence_level: "research"
pricing_claim: "none"
data_window: {start, end, n_months, n_stocks}
```
并输出固定文案：「研究性估计；不替代 P-028 披露结论；不进入 τ 决策；不构成因果识别；不宣称定价改进；证据等级：研究级」。

### D7 PIT 门控（与 P-048 联动）

- Stage B 默认 `--mask-pre-listing` **关闭**，披露 `pit_status="not_supported"`。
- 掩码口径：本批 `date < list_date`（无上市后成熟期）与 P-028 `build_eligible`（`list_date + 365 天`）口径不同，不得互相替代（P-049 D-4）。
- 若 P-048 Stage B 交付 `list_date` 掩码，P-030 Stage B 必须补跑 `--mask-pre-listing` 敏感性，并披露 before/after 计数与 `pit_status="masked_pre_listing"`。
- 不得宣称「PIT 已支持」；`early_share` 与退市覆盖仍不可证。
- P-030 Stage B 消费因子面板**不触发** G-5 的原文条件（E2 读数消费），但触发同一数据缺陷；P-048 维持 P2。**统一升 P1 判据（Step 4 D-3）**：P-030 Stage B 结论对外发布，或任何生产 / τ 路径消费 E2 读数 → P-048 升 P1。

### D8 测试与验收计划（T030-1~13）

| # | 测试 | 断言 |
|---|---|---|
| T030-1 | ALS 合成恢复 | K=2、已知 Γ/f 的合成面板；**子空间主角度 ≤5°** 且解释方差 ≥0.9（旋转不变口径，Step 4 C-4） |
| T030-2 | K 扫描 | K=1..3 全部输出；无事后选 K；P=6 时显式 K=7 负例抛 `ValueError` |
| T030-3 | PCA 对照 | 同面板同 K；解释方差与子空间主角度字段存在 |
| T030-4 | 月频对齐 | `factor[t]` 对 `return[t+1]`；按 `to_period("M")` 对齐；禁止同期收益 |
| T030-5 | list_date 掩码 | 默认关；开启后 before/after 计数变化；源数据不变 |
| T030-6 | 贝叶斯先验敏感性 | τ 0.01→10，后验均值到 OLS 的 **L2 距离单调不增**；固定 σ̂² |
| T030-7 | 披露完整性 | §D6 键全部存在；文案含「不替代 P-028 / 不宣称定价改进 / 研究级」 |
| T030-8 | 零耦合 | 估计路径无 `factor_pipeline` import；无 `fit/transform`；无 τ 键 |
| T030-9 | JSON / 退出码 | 七顶层键；0/2/3/4 四路径 |
| T030-10 | 性能预算 | 6 因子月频面板 ≤120 s（单进程） |
| T030-11 | 缺失 / 小样本守卫 | 单月 <300 的月份剔除；剔除后月数 <36 → exit 3；单特征月覆盖 <50% → 月剔除 + warning |
| T030-12 | 共线 / 零方差 | 条件数 >1e8 或零方差特征 → warning / 剔除，不崩溃；输出相关矩阵 |
| T030-13 | DML 关闭守卫 | 脚本与测试不出现 `dml` / `double_ml` / `treatment` 估计符号 |

---

## 3. 不变式（INV-1~INV-10）

1. **INV-1**：不修改 `fit/transform` / `pipelines_v2` / 生产配置；不新增 pipeline 开关。
2. **INV-2**：零新增运行时依赖（仅 numpy/pandas/scipy）。
3. **INV-3**：不新增 τ 消费者；不写 E3/E5/Layer 3 键。
4. **INV-4**：默认输出路径与版本不变；研究脚本不升版本。
5. **INV-5**：K 预注册；禁止看结果调 K；PCA 对照必须同面板。
6. **INV-6**：不宣称因果 / 定价改进；披露文案强制。
7. **INV-7**：不修改源数据；掩码仅内存。
8. **INV-8**：月频 next-month 收益；禁止同期 / 前视。
9. **INV-9**：PIT 默认 `not_supported`；掩码开启才可标 `masked_pre_listing`。
10. **INV-10**：固定 seed；两次运行逐位一致（除时间戳）。

---

## 4. 方案取舍（被拒项）

| 方案 | 否决理由 |
|---|---|
| DML 代理 treatment（暴露分位数 / 高暴露组合） | 不改变识别问题；伪因果 |
| IPCA 日频 + 全 K 搜索 | 日频噪声 / K 事后调参；违反预注册 |
| IPCA 加入 momentum_3m / high_52w | 与 momentum_1m 高度共线；预注册排除 |
| 贝叶斯 KNS 全景复刻 | K=6 / T≈70 不支持高维 SDF；超出研究范围 |
| 贝叶斯报告「最优 τ」 | 事后调参；只报敏感性 |
| 直接清洗源数据 / 回填公告日 | 越权（P-048 B 方案已否决） |

---

## 5. 验收映射（PROGRESS P-030 ①~⑥）

| # | 验收标准 | 落点 |
|---|---|---|
| ① | 三方法数据/依赖/可识别性评估表 | RESEARCH §4（已完成） |
| ② | 独立 research 脚本（不接 `fit/transform`） | D4 / Stage B T1 |
| ③ | 新依赖仅 extra 且默认零新增 | INV-2 / D4 |
| ④ | 与 P-028 披露结论边界 | D6 / INV-6 / D7 |
| ⑤ | 用户批准立项后实施 | ✅ 2026-12-08 |
| ⑥ | 结论 + 重访条件落文档 | 本文件 §2 / §6 + RESEARCH §6 |

---

## 6. 风险与重访条件

| # | 风险 | 缓解 | 重访 |
|---|---|---|---|
| R-1 | IPCA 退化为 PCA | PCA 对照 + `ipca_degenerates_to_pca` 标记 | 因子池扩展 / 面板延长 |
| R-2 | K 事后调参 | 预注册 K∈{1,2,3}；禁止选优 | — |
| R-3 | 贝叶斯先验敏感性被误读为定价改进 | 固定文案 + 不报「最优 τ」 | 因子池显著扩展 |
| R-4 | PIT 缺陷污染结论 | D7 门控 + `pit_status=not_supported` | P-048 Stage B 交付 |
| R-5 | 脚本被误接入生产 | INV-1 / INV-8 守护测试；无包导入 | 用户明确要求接线 |
| R-6 | 月频样本短（68-73） | 只报点估计 + 稳定性；不做强显著性宣称 | 数据延长 |

---

## 7. Step 4 独立复核记录（2026-12-09）

**方式**：独立只读子代理（general-purpose，未参与撰写）复核上游一致性、数据/CLI 完整性、算法契约、工程边界、文档质量五类。**判定 PASS_WITH_FIXES（0×P1 / 5×P2 / 7×P3）**，主代理逐条回源核验后全部采信并订正。

| 编号 | 等级 | 发现（证据） | 处置 |
|---|---|---|---|
| B-1 | **P2** | CLI 缺 `--adj-path` / `--amount-path`；FS-B 无法运行，收益若用裸 close 漏复权（verify_layer3_hac_real.py L38-L49 / L166 / L171） | D4 补两参数；D5 收益改 `adj_price` |
| B-2 | **P2** | 「不做插补」与 IPCA 需要每股票月特征向量冲突；FS-A NaN 16.9%-18.7% | D5 改为「截面标准化 + 缺失填 0 + 月度覆盖 <50% 剔除 + 披露」；禁止时序插补 |
| C-1 | **P2** | IPCA 缺旋转归一化 / 识别约束 | D2 补 Γ 列单位范数 + f 正交 + 符号约定 + 旋转不变指标 |
| C-3 | **P2** | 贝叶斯 `σ²` 未定义，共轭性 / T030-6 单调性依赖固定 σ² | D3 明确 plug-in `σ̂²_t`；T030-6 改 L2 距离单调 |
| C-4 | **P2** | T030-1 载荷相关非旋转不变 | 改为子空间主角度 ≤5° + 解释方差 ≥0.9 |
| B-3 | P3 | `ocf_yoy_processed` 止 2025-12-22 未披露 | D4 输出 `available_windows`；D5 披露逐特征窗口 |
| B-4 | P3 | 日历月末 vs 最后交易日对齐歧义 | D5 改 `to_period("M")` 对齐 |
| A-1 | P3 | U-8 无建模前共线探针 | D5 增相关矩阵 / 条件数 / 秩输出；T030-12 承接 |
| D-3 | P3 | D7 与 P-048 U-6 升 P1 判据措辞不一 | D7 统一为「对外发布或生产/τ 消费 E2」 |
| D-4 | P3 | 「不 import factor_pipeline」严于 P-029 惰性导入先例 | D4 限定为「估计路径不 import；PIT 审计可惰性导入」 |
| E-1 | P3 | 互链不足 | 输入依据补 PROGRESS P-030 / EIV 报告 |
| E-2 | P3 | D6 缺「不宣称定价改进 / 研究级」 | D6 补 `evidence_level` / `pricing_claim` + 固定文案 |
| C-2 | P3 | K>P 正常扫描不可达 | T030-2 加显式 K=7 负例 |
| — | P3 | `--bootstrap-seed` 无消费者；D1 无守卫 | D2 定义 bootstrap 用途；新增 T030-13 DML 关闭守卫 |

**复核员核验读数**：上游裁决一致（未升级「有条件可行」）；§5 与 PROGRESS L43 逐项一致；INV-1~10 覆盖 D1-D8；「不升版本」与 P-029 D11 一致；D7「不触发 G-5 原文条件」准确（消费因子面板 ≠ 读 E2 读数）。

**不确定项（复核员登记）**：未执行仓内脚本（untrusted）；NaN 采样与月数由 manifest 静态推算；FS-A 同源相关性可能使 complete-case 保留率高于 50%；UTR 重采样口径待 Step 5 固化。

### 7.1 Step 6 实施复核记录（2026-12-09）

**方式**：独立只读子代理（general-purpose，未参与撰写）复核 DESIGN → 脚本/测试/IMPLEMENTATION 的逐项落地、数据口径、算法契约、工程边界、测试质量、stdlib 下限。**判定 PASS_WITH_FIXES（0×P1 / 6×P2 / 8×P3）**，主代理逐条回源核验后全部采信并订正。

| 编号 | 等级 | 发现（证据） | 处置 |
|---|---|---|---|
| S6-1 | **P2** | `_normalize` 用 `Γ←ΓR` 后缩放，预测值不再保持（`fΓ'` 用 `R'` 而非 `R`）；且 `f'f/T=I` 与 Γ 列单位范数不可同时满足 | 脚本改 `Γ←ΓRᵀ` + 列缩放 + `f=Q·s`（预测保持）；符号改「第一个有效月」；本文件 D2 同步订正 |
| S6-2 | **P2** | `ipca_degenerates_to_pca` 未输出（DESIGN D2/R-1 要求） | `run` 增加字段：PCA 可用且 coverage ≥0.8 时按 EV 差 <5% 判定；Markdown 表增「退化标记」列 |
| S6-3 | **P2** | PCA 仅 complete-case 子样本，EV 与 IPCA 全面板不可比 | `pca_baseline` 输出 `n_stocks_total` / `coverage` / `comparability`；退化标记加覆盖率门槛；D2 明确口径 |
| S6-4 | **P2** | `als_ipca` 默认 `max_iter=100`，D2 要求 200 | 改默认 200 |
| S6-5 | **P2** | 月末取 `groupby.tail(1)` 保留停牌 NaN，与 P-028 `resample("ME").last()` 不一致 | 改 `resample("ME").last().dropna(how="all")` |
| S6-6 | **P2** | `prepare_panel` 的 `dropped` 未输出（D5「剔除并计数」） | 写入 `meta.dropped_months[fs_name]` |
| S6-7 | P3 | Procrustes 载荷相关对 PCA 不可用（无特征载荷） | D2 改为仅用于 IPCA 前后半样本 Γ；PCA 只报 EV + 主角度 |
| S6-8 | P3 | 贝叶斯只报 L2 距离，未报 D3 的「L2 范数比」 | 每 τ 增 `l2_ratio_to_ols` |
| S6-9 | P3 | 因子文件缺失落到 exit 4，D4 要求「输入缺失」=2 | `load_factors` 捕获 `FileNotFoundError` → exit 2 |
| S6-10 | P3 | Markdown 非有限 EV 打印 `nan` | 增加 `_fmt`，非有限 → `-` |
| S6-11 | P3 | 价格因子 amount 单位与 D4 文字不一致 | 保持 P-028 口径（千元），订正 D4 文字 |
| S6-12 | P3 | 测试缺口：T030-1 未验 Γ、T030-3 未验 coverage、T030-6 未验 τ→OLS 收敛、T030-9 未验退化/角度字段 | 已补断言；T030-6 加 τ=10 相对 OLS 距离 ≤5% |
| S6-13 | P3 | 测试 `freq="ME"` 需 pandas≥2.2，pyproject 声明 ≥2.0 | 改 `pd.offsets.MonthEnd()`，兼容下限 |
| S6-14 | P3 | `IMPLEMENTATION.md` 行数与代码不一致 | Step 6 后统一回填（最终 896 行 / 374 行测试，含 Step 10 追加） |

**复核员核验读数**：D1/D4/D6/D7 主体落地；`adj_price=close×adj`、next-month 收益、价格派生方向与 `amihud×1e8` 与参考逐式一致；Γ 步 kron 公式、f 步 lstsq、贝叶斯 plug-in 共轭后验正确；以 Γ（P 维）做前后半稳定性合理；无 `factor_pipeline` 导入、无 `fit/transform`、无 τ 键；七顶层键与 0/2/3/4 路径可达；stdlib 在 py310 可用、零新增依赖。

### 7.2 Step 10 ADD 审计记录（2026-12-09）

**方式**：独立只读子代理（ADD 四阶段 + Iron Law 四盲区 + RULE-6 取证矩阵）。**判定 PASS_WITH_FIXES（3.5/5；0×P1 / 2×P2 / 4×P3）**，主代理逐条回源核验后采信并订正。

| 编号 | 等级 | 发现（证据） | 处置 |
|---|---|---|---|
| S10-1 | **P2** | `_procrustes` 用 `svd(a.T@b)` 返回转置旋转；E1 实测 align_err=2.81、逐因子相关 [-0.039,0.394] | 改 `svd(b.T@a)`；T030-1 断言 `min|corr|>0.8`；新增 T030-1b 预测保持 |
| S10-2 | **P2** | 零方差列与有效列混存时被保留（NaN 相关在 nanmean 中静默忽略） | `check_collinearity` 入口先剔除零方差/非有限方差；T030-12 断言常数列进 `dropped` |
| S10-3 | P3 | `meta.collinearity` / `available_windows.monthly_nan_ratio` / `disclosure.by_feature_set` 未登记 | IMPL §3 / CHECKLIST D-030-7 登记 |
| S10-4 | P3 | max_iter=200 / MonthEnd.last / ΓRᵀ / avg_stocks exit3 / INV-10 无直接断言 | T030-2 断言默认 200；T030-4 月末非空；T030-1b 预测保持；T030-9 补 thin→3 + 两次运行一致 |
| S10-5 | P3 | 行数与 CHECKLIST 状态未闭合 | 统一回填 896 行 / 374 行 / 15 例；CHECKLIST 升 v1.1 |
| S10-6 | P3 | D2「差 <5%」与 D4 exit3 边界模糊 | D2 改绝对差 `|EV_IPCA−EV_PCA|<0.05`；D4 明确两特征集均不足才 exit 3 |

---

## 8. 变更记录

| 版本 | 日期 | 变更 |
|---|---|---|
| 1.0 | 2026-12-09 | Step 3-4 裁决：D1 DML 关闭 / D2 IPCA 进入 Stage B（K 预注册 + PCA 对照 + FS-A/FS-B）/ D3 贝叶斯最小先验敏感性 / D4 T1 脚本契约 / D5 月频口径 / D6 披露模板 / D7 PIT 门控 / D8 T030-1~12；INV-1~10；被拒方案 |
| 1.1 | 2026-12-09 | Step 4 独立复核 PASS_WITH_FIXES（0×P1/5×P2/7×P3）：B-1 CLI 补 adj/amount / B-2 缺失处理改截面标准化+填 0 / C-1 IPCA 旋转归一化 / C-3 贝叶斯 plug-in σ² / C-4 T030-1 改子空间主角度；B-3/B-4/A-1/D-3/D-4/E-1/E-2/C-2 等 P3 就地订正；T030 扩至 13；状态 draft → verified |
| 1.2 | 2026-12-09 | Step 6 实施复核 PASS_WITH_FIXES（0×P1/6×P2/8×P3）：S6-1 旋转公式订正（ΓRᵀ；f 列正交不强制单位）/ S6-2 退化标记落地 / S6-3 PCA 可比性字段 / S6-4 max_iter=200 / S6-5 月末最后非空值 / S6-6 dropped_months 输出；S6-7~S6-13 P3 已订正；§7.1 记录 |
| 1.3 | 2026-12-09 | Step 10 ADD 审计 PASS_WITH_FIXES（0×P1/2×P2/4×P3）：S10-1 Procrustes 旋转订正 / S10-2 零方差列入口剔除 / S10-3 输出字段登记 / S10-4 直接断言补齐 / S10-5 行数与状态回填 / S10-6 退化度量与 exit3 边界明确；§7.2 记录 |
| 1.4 | 2026-12-09 | P-049 修复（D-1~D-5）：D2 退化判据改「子空间主角度 <15°」+ EV 口径不可比 / D3 贝叶斯使用共线剔除后特征集 / D5 变换引用订正 + 不实现 `winsor_z` 臂 + 收益 `\|r\|>1` 屏蔽披露 / D7 掩码口径差异 / D4+D8 单月样本门槛与 exit 3 表述；决策方向不变 |
