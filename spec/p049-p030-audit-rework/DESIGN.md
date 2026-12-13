# 设计文档：P-030 审计遗留修复（P-049）— Step 3-4 裁决

---

id: p049-p030-audit-rework-DESIGN
type: design
version: 1.3
status: verified
date: 2026-12-09
depends: [p049-p030-audit-rework-RESEARCH, p049-p030-audit-rework-SESSION, p030-ipca-dml-bayesian-research-AUDIT, p030-ipca-dml-bayesian-research-DESIGN]
upstream: null
---

> **Feature**：P-030 审计遗留 20 项修复裁决——1 项判据替换（退化判定）、1 项数据清洗（收益极值）、12 项代码修复、10 处文档订正；T1，不升版本、不接生产。
> **状态**：verified（v1.3，2026-12-10：Step 10 订正 S10-3（T049-2 patch 描述弃用）；v1.2 为 Step 7-8 一致性复核订正 S8-1~S8-3；v1.1 为 Step 4 独立复核 PASS_WITH_FIXES——0×P1/2×P2/17×P3，S4-1~S4-19 已订正）
> **Spec 步骤**：Step 3-4
> **批次档位**：T1（`scripts/` + `tests/` + spec 文档）
> **基线**：v3.17.1；P-030 脚本 896 行 / 测试 374 行 15 例
> **输入依据**：[RESEARCH v1.1 verified](RESEARCH.md)；[SESSION v1.5](SESSION.md)；[P-030 AUDIT v1.1](../p030-ipca-dml-bayesian-research/AUDIT.md) §4/§9；[P-030 DESIGN v1.3](../p030-ipca-dml-bayesian-research/DESIGN.md)；[P-030 IMPLEMENTATION v1.2](../p030-ipca-dml-bayesian-research/IMPLEMENTATION.md)

---

## 1. 裁决摘要（Q-1~Q-7）

| # | 问题 | 裁决 | 关键约束 |
|---|---|---|---|
| **Q-1** | H-1 退化判据 | **方案 A**：子空间主角度 < **15°**（`DEGENERATE_ANGLE_LIMIT`）；EV 仅读数不参与判定 | 前置 `pca.status=="ok"` 且 `coverage≥0.8` 且角度可得；**抽出纯函数 `_degeneracy_flag` 供直测**；K>真实因子数不适用的披露；阈值依据 = RESEARCH §4 探针（真退化 9.6° vs 有信号 64°+；**角度值以定性分离为准，S2-F5**） |
| **Q-2** | H-2 收益极值 | **方案 A**：`MAX_ABS_RETURN=1.0` 屏蔽 + 逐月计数 `extreme_counts` | 顺序 dropna→极值→thin；计数入 `meta.extreme_returns`；禁止静默 |
| **Q-3** | H-5 `winsor_z` 臂 | **方案 A**：仅订正引用 + 明确登记不做敏感性臂 | 同时改写 D5「`winsor_z` 作为敏感性对照，不混用」句（未兑现承诺） |
| **Q-4** | H-13 失败输出 | **方案 A**：失败路径**不写** `--output-json` / `--output-md`（只 stderr） | 成功路径七顶层键不变；不覆盖上一次成功工件 |
| **Q-5** | H-10 列不匹配 | **方案 A**：列交集为空 → `ValueError` → `run` 捕获 → exit 2；部分缺失 → warning 继续（U-4） | 状态 `input_invalid` |
| **Q-6** | R-2 语义键 | **方案 A**：保留 `monthly_nan_ratio` + 加法键 `nan_ratio_semantics` | 不破坏既有断言 |
| **Q-7** | H-12 性能证据 | **方案 A**：新增 **T049-10**（70×4000×10 / `max_iter=5`）；IMPL 登记外推 | 预算 <30 s；保留 T030-10 缩比 |

---

## 2. 决策表（D1-D10）

### D1 退化判据（H-1）

- **常量**：`DEGENERATE_ANGLE_LIMIT = 15.0`（预注册，依据 RESEARCH §4：真退化 9.6° vs 有信号 64°+，安全边际 6.7×；**S2-F5：角度值不可逐位复现，裁决依据定性分离**，复核独立探针安全边际 9.7×）。
- **纯函数**（新增，供直测）：
  ```python
  def _degeneracy_flag(
      angles: Optional[Sequence[float]],
      pca_status: Optional[str],
      coverage: Optional[float],
      *,
      limit: float = DEGENERATE_ANGLE_LIMIT,
  ) -> Tuple[Optional[bool], bool]:
      """返回 (degenerate, applicable)；不适用时 degenerate=None。"""
      applicable = (
          angles is not None
          and len(angles) > 0
          and pca_status == "ok"
          and coverage is not None
          and float(coverage) >= 0.8
      )
      if not applicable:
          return None, False
      return bool(float(np.max(np.asarray(angles))) < limit), True
  ```
- **`run` 调用**（L802-L809 替换）：
  ```python
  degenerate, degeneracy_applicable = _degeneracy_flag(
      angles, pca.get("status"), pca.get("coverage")
  )
  ```
- **规则键**（加法）：`degeneracy_rule = "subspace_angle_lt_15deg"`（恒输出）；`degeneracy_applicable`（布尔，恒输出）。
- **EV 口径定义**（docstring + **P-030 DESIGN D2 L50 改写** + IMPL）：
  - IPCA：`EV = 1 − SSR/SST`，SST 以**全局均值**为基准、无截距预测 → **可为负**；仅衡量 IPCA 预测解释力。
  - PCA：逐股去均值后前 K 奇异值平方和 / 总平方和 = **方差份额**；仅衡量收益共同因子集中度。
  - **两者不可直接比较**；`ipca_degenerates_to_pca` 不再使用 EV 差。
  - **P-030 DESIGN D2 L50 改写**（S4-2）：把「若绝对差 `|EV_IPCA − EV_PCA| < 0.05`，标记 `ipca_degenerates_to_pca=True`」替换为「若子空间主角度最大值 < 15°，标记 `ipca_degenerates_to_pca=True`；EV 仅各自报告」。
- **适用边界**：K > 真实因子数时第 K 个 IPCA 因子与 PCA 主成分均为噪声方向，角度可能接近 90° → 判据在该区间**不适用**（DESIGN 披露；`degeneracy_applicable` 只表达前置条件成立，不表达 K 与真因子数关系）。
- **保留**：`angles_vs_pca`、两 `explained_variance` 原样输出。

### D2 收益极值清洗（H-2）

- **常量**：`MAX_ABS_RETURN = 1.0`（沿 P-028 `cross_section_prep` 的 `r.mask(r.abs() > 1.0)`）。
- **`prepare_panel` 返回 4 元组**：`(records, warnings, dropped, extreme_counts)`；`extreme_counts: Dict[str, int]` 逐月非零计数。
- **顺序**（`prepare_panel` L232-L236）：`r = ret_m.loc[period].dropna()` → 极值剔除 `r = r[r.abs() <= MAX_ABS_RETURN]` + 计数 → `len(r) < min_stocks` → thin_month。
- **汇总**（`run`）：`meta.extreme_returns[fs_name] = {"total": int, "by_month": {str(period): n}}`；**仅记录非零月**（控制体积）；`warnings` 加一条汇总提示（`total>0` 时）。
- **调用点**（2 处，S2-F1）：`run` L757 循环单点 + 测试 T030-11 L351；均改 4 元组解包。
- **影响披露**：① 面板样本变化 → EV / 贝叶斯读数变化（before/after 合成对照，T049-3）；② **屏蔽可能使原本 ≥300 股的月降至 <300 而变为 `thin_month`，进而月数减少，极端情形触发 exit 3**——IMPL 与 `warnings` 必须如实披露（S4-2 类）。

### D3 死代码清理（H-3）

- **删除** `run` L766-L771 的 `if avg_stocks < MIN_STOCKS: ... continue` 整块；保留 `avg_stocks = float(...)` 供 `build_disclosure`（L841）。
- **语义更正**：有效股票门槛由 `prepare_panel` **逐月**执行（`min_stocks=300`），剔除后月数 <36 才 exit 3。
- **文档同步（S4-14 订正落点）**：**P-030 DESIGN D4 L82**「月数 <36 或月均股票 <300」→「单月有效股票 <300 的月份剔除；剔除后月数 <36」；**P-030 DESIGN D8 T030-11** 同步；**IMPLEMENTATION §3 L140** 同步；**T030-9 注释**（L299）改「单月股票 <300 → 全部 thin_month → 月数 0 → exit 3」。**CHECKLIST 现文不含「月均股票」句**（仅「thin→3」），不改。
- **测试注释**：T030-9 的 `# 月数足够但月均股票 <300` 改为 `# 单月股票 <300 → 全部 thin_month → 月数 0 → exit 3`。

### D4 贝叶斯特征数登记（H-4）

- **DESIGN D3 追加**：「若共线前置（D5）剔除冗余特征，贝叶斯使用**剔除后**特征集；`bayes.n_features` 如实输出，不强行补至 6。」
- **IMPL §6 新增** 派生需求 `D-030-8`：「贝叶斯特征数 = 共线剔除后 FS-A 特征数；`construction_id` 仍按 D6 模板（`converted_6`），实际特征见 `disclosure.features` 与 `bayes.n_features`。」
- **无代码**。

### D5 截面变换引用与敏感性臂（H-5）

- **DESIGN D5 改写**（两句）：
  - 原文「沿 P-027 Stage 1 / P-028 固定口径」→「沿 P-027 Stage 1（`winsor_rank_z`）；P-028 EIV 报告含该变体，但 P-028 **当前口径**为 `winsor_z`」。
  - 原文「`winsor_z` 作为敏感性对照，不混用」→「`winsor_z` 为 P-028 当前口径；**本批不实现 `winsor_z` 敏感性臂**（如需，另立批次），跨批次比较须注明口径差异」。
- **IMPL §2 I-4 同步** + §2.2 非目标加一条。
- **无代码**。

### D6 类型与序列化（H-6 / H-7 / H-8 / H-9 / R-1 / R-4）

| 项 | 规格 |
|---|---|
| H-6 | `winsor_rank_z` L212 → `return pd.Series((norm - mu) / sd, index=series.index)`；三处返回统一 `Series` |
| H-7 | `check_collinearity` insufficient 分支（L283-L286）加 `"kept_features": list(feature_names)` |
| H-8 | `_jsonable` 加分支 `if isinstance(obj, np.bool_): return bool(obj)`（置于 `np.integer` 前） |
| H-9 | `als_ipca` 在**每个 restart 轮次开始时（循环体内）** `converged = False`（S6-F2：不可放在外层循环前，否则前轮 `True` 残留）；循环内 `if np.isfinite(ev) and abs(ev - prev) < tol: converged = True; break`（首轮 `prev=-inf` → `inf < tol` 为 False，不误判）；`candidate` 加 `"converged": converged`；`run` 输出 `ipca[key]["converged"]`。**U-5 裁决：仅 JSON；Markdown 不加列**（已有 `n_iter`） |
| R-1 | `render_markdown` L687-689 → `_fmt(item["l2_distance_to_ols"], 6)` / `_fmt(item["sign_stability"], 3)`（`_fmt` 签名 `(value, digits=4)`，对 `None`/`nan`/`inf` 返回 `-`） |
| R-4 | `run` L841 → `int(round(avg_stocks))`；**注明 Python 银行家舍入**（`300.5→300`、`301.5→302`）；T049-15 用 `300.9/300.4` 避开 .5 |

### D7 输入校验（H-10 / R-3）

- **H-10**（`load_market`）：
  ```python
  close = close.loc[:, ~close.columns.duplicated()]
  adj_orig_cols = set(adj.columns)      # reindex 前保存原始列（S6-F1，P1）
  amount_orig_cols = set(amount.columns)
  for label, orig_cols in (("adj", adj_orig_cols), ("amount", amount_orig_cols)):
      overlap = close.columns.intersection(pd.Index(sorted(orig_cols)))
      if len(overlap) == 0:
          raise ValueError(f"{label} 与 close 列名无交集：无法构造复权价/成交额")
      if len(overlap) < len(close.columns):
          warnings.warn(f"{label} 缺少 {len(close.columns) - len(overlap)} 列，按 NaN 处理")
  adj = adj.reindex(index=close.index, columns=close.columns)
  amount = amount.reindex(index=close.index, columns=close.columns)
  ```
  **校验必须在 `reindex` 之前**（在原始列集上比较；`reindex` 后 `adj.columns` 已被对齐为 `close.columns`，交集恒等于全集，校验失效——S6-F1 / 本步 S8-1）。
  **`run` 的 try 必须扩展为同时包裹 `load_factors` 与 `load_market`**（当前 try 在 L717-L720 只包 `load_factors`，`load_market` 在 L721 之外；S4-1）：
  ```python
  try:
      raw_factors = load_factors(...)
      close, adj, amount, list_date = load_market(...)
  except FileNotFoundError as exc:
      return {"status": "input_missing", "missing": str(exc)}, 2
  except ValueError as exc:
      return {"status": "input_invalid", "detail": str(exc)}, 2
  ```
- **R-3**：`run` L713 后加
  ```python
  if k_max < 1:
      return {"status": "invalid_k_max", "k_max": k_max}, 2
  ```
  上限不校验（`min(k_max, len(kept_names))` 已处理）。**顺序说明（S4-4）**：路径存在性检查在 L704-L709 先执行，故 T049-14 必须提供**存在路径**的 fixture；`--k-max` 由 argparse `type=int` 解析，非数字字符串在 argparse 层 exit 2（不进入 `run`）。

### D8 输出契约（H-13）

- `main`：仅 `code == 0` 时创建目录并写 JSON / Markdown；`code != 0` 时只打印 `stderr`（`status` + `exit` + `no artifact written`）。
- **不变**：成功路径七顶层键、`render_markdown` 内容、`--output-json/md` 默认路径。
- **不变**：exit 4（异常）原就在写文件前 return。

### D9 语义与文档一致性（R-2 / H-11 / H-14 / H-15 / H-16 / H-12）

| 项 | 规格 |
|---|---|
| R-2 | `available_windows` 每特征加 `"nan_ratio_semantics": {"overall": "daily_cell_share", "monthly": "daily_mean_by_month"}`；IMPL §3 写明 |
| H-11 | DESIGN D7 加「本批 `date < list_date`（无上市后成熟期）与 P-028 `build_eligible`（`list_date+365`）口径不同，不得互相替代」；IMPL §2 I-3 同步 |
| H-14 | IMPL §3 `available_windows` 行注明「post-mask：在 `--mask-pre-listing` 之后计算」 |
| H-15 | IMPL L16 `v1.2 → v1.3`；L75 `resample("ME")` → `resample(pd.offsets.MonthEnd())`；P-030 SESSION §4「877 行 + 14 例」→「896 行 + 15 例；Step 10 已完成」 |
| H-16 | P-049 CHECKLIST 登记：P-030 的 TDD 顺序偏差（IMPL §5 已披露）不回溯；本批按**先红后绿**执行 |
| H-12 | IMPL §4/§5 登记：T030-10 为缩比预算；**T049-10**（`test_p049_audit_rework.py`）为真实维度（70×4000×10 / `max_iter=5`）smoke；全流程外推 ≈165 s（0.0345 s/迭代 × 2400）。**统一编号为 T049-10，不再用「T030-10b」**（S4-12） |

### D10 版本与边界

- **不升版本**（保持 3.17.1）；P-030 为研究脚本，非包 API。
- **生产零改动**：`fit/transform` / `pipelines_v2` / `backtest/` 零 diff。
- **零新增依赖**：仅 numpy / pandas / scipy。
- **不新增 τ 消费者**；不写 E3/E5/Layer 3 键。
- **真实数据不跑**：`E:\Ashare_data` untrusted；before/after 用合成面板（T049-3）。

---

## 3. 不变式（INV-1~INV-10）

1. **INV-1**：不修改 IPCA / PCA / 贝叶斯的数学契约（旋转归一化、ALS Γ 步、complete-case 口径、共轭后验）。
2. **INV-2**：EV 两口径仅各自报告、禁止跨口径比较；退化判定仅用子空间角度。
3. **INV-3**：收益极值屏蔽必须计数披露，禁止静默丢弃。
4. **INV-4**：除 D1（判据替换）、D2（收益清洗）、D7（非法输入退出码 3/0 → 2）、D8（失败路径不写工件）四处**有意行为变更**外，默认路径读数与契约不变。
5. **INV-5**：失败路径不写 `--output-json/md`；成功路径七顶层键不变。
6. **INV-6**：生产路径零改动、零新增依赖、不升版本。
7. **INV-7**：既有 JSON 键不删除、不改名（`monthly_nan_ratio` 保留；新增键均为加法）。
8. **INV-8**：每项修复同步 DESIGN / IMPL / CHECKLIST，文档与实现一致。
9. **INV-9**：不新增 τ 消费者；不接 `fit/transform`。
10. **INV-10**：固定 seed；同 seed 两次运行除时间戳外逐位一致（`extreme_returns` / `converged` / `degeneracy_rule` 均确定性）。

---

## 4. 测试计划（T049-1~T049-15 + 既有更新）

### 4.1 新增测试（`tests/test_backtest/test_p049_audit_rework.py`）

| # | 对应 | 测试内容 | 断言 |
|---|---|---|---|
| T049-1 | H-1 | 退化判据三情形（`_degeneracy_flag` 直测 + 合成角度） | 有信号 K=1..3 → `False`；纯噪声 K=1..3 → `False`；真退化 K=1/2 → `True`；`applicable=False` 时 `degenerate is None` |
| T049-2 | H-1 | 阈值边界 + 规则键 | 直接调 `_degeneracy_flag([14.0], "ok", 1.0)` → `(True, True)`；`[16.0]` → `(False, True)`；`run` 输出 `degeneracy_rule=="subspace_angle_lt_15deg"` 且 `degeneracy_applicable` 为布尔（**实施改为直跑真实 `run`，不 monkeypatch `subspace_angles`**——S4-6 的 patch 方案弃用，规避对 `half_sample_stability` 的连带影响；S10-3） |
| T049-3 | H-2 | 极值屏蔽 + 计数 + before/after | 注入 `\|r\|=5.0/3.0` → 被剔除；`extreme_counts` 逐月正确；`meta.extreme_returns[fs]["total"]` 正确；**对照 = `monkeypatch.setattr(mod, "MAX_ABS_RETURN", 10.0)` 重跑同一 fixture**（S4-7），断言 EV 与屏蔽版不同 |
| T049-4 | H-3 | 死代码删除 + thin 语义 | 299 股×40 月 → exit 3；300 股×40 月 → exit 0；`avg_stocks` 仍出现在 `disclosure` |
| T049-5 | H-6 | 返回 Series | 正常路径 `isinstance(..., pd.Series)` 且 `index.equals(input.index)`；退化分支仍 Series |
| T049-6 | H-7 | insufficient 键集 | `check_collinearity(2×3×4)` → `kept_features == ["a","b","c","d"]`；键集与 `ok` 分支一致 |
| T049-7 | H-8 | `np.bool_` 序列化 | `json.dumps(_jsonable({"f": np.bool_(True)}))` 不抛且为 `true` |
| T049-8 | H-9 | `converged` | 收敛面板 → `True`；`max_iter=1` → `False`；`run` 输出含该键 |
| T049-9 | H-10 | 列不匹配 | adj 列全不匹配 → exit 2 + `status=="input_invalid"`；部分缺失 → warning 且 exit 0 |
| T049-10 | H-12 | 真实维度 smoke（`test_p049_audit_rework.py`） | `als_ipca` 70×4000×10 / `max_iter=5` / K=1..3 → 耗时 <30 s（内存 70×4000×10 float64 ≈22.4 MB） |
| T049-11 | H-13 | 失败不覆盖 | 先成功写 `out.json` → 再以 **exit 2（列不匹配）或 exit 3（数据不足）** 输入跑同路径（**exit 4 本就不写，不能覆盖 H-13**，S4-8）→ `out.json` sha256 不变 |
| T049-12 | R-1 | Markdown 非有限值 | `nan` / `inf` → 输出 `-`，全文不含 `nan` / `inf` |
| T049-13 | R-2 | 语义键 | `nan_ratio_semantics["monthly"] == "daily_mean_by_month"`；`monthly_nan_ratio` 键保留 |
| T049-14 | R-3 | `--k-max` 校验 | 用**存在路径**的 fixture（S4-4）：`--k-max 0` / `-2` → exit 2 + `status=="invalid_k_max"` |
| T049-15 | R-4 | `n_stocks` 四舍五入 | 300.9 → 301；300.4 → 300 |

### 4.2 既有测试更新

| 测试 | 变更 |
|---|---|
| T030-11 | `prepare_panel` 解包 4 元组（`records, warnings, dropped, extreme = ...`） |
| T030-9 | thin 用例注释订正；`ipca` 项新增 `converged` / `degeneracy_rule` 不影响既有断言 |
| T030-3 | 无变更（PCA 口径不动） |
| T030-1 / T030-2 / T030-4 / T030-5 / T030-6 / T030-7 / T030-8 / T030-9b / T030-10 / T030-12 / T030-13 | 无变更（新增字段为加法） |

### 4.3 文档验收（无测试，CHECKLIST C 区）

H-4 / H-5 / H-11 / H-14 / H-15 / H-16 六项以文档比对验收（DESIGN / IMPL / SESSION / CHECKLIST 逐句核对）。

---

## 5. 验收映射（PROGRESS P-049 ①~⑤）

| # | 验收标准 | 落点 |
|---|---|---|
| ① | 5×P2 全部处置 | D1（H-1）/ D2（H-2）/ D3（H-3）/ D4（H-4）/ D5（H-5）+ T049-1~3 |
| ② | 15×P3 全部处置 | D6~D9 + R-1~R-4；H-16 观察登记 |
| ③ | 定向 + 全量回归 0 新增失败 | Step 9 |
| ④ | 20 项可追溯矩阵 | CHECKLIST §2 |
| ⑤ | 生产零改动 / 零新增依赖 / 不升版本 | D10 / INV-6 |

---

## 6. 风险与重访条件

| # | 风险 | 缓解 | 重访 |
|---|---|---|---|
| **RK-1** | 15° 阈值在真实面板不安全（U-1） | 预注册阈值；真实角度分布留受控环境；若落 10-20° 区间重审 | 真实数据读数后 |
| **RK-2** | H-2 屏蔽改变 EV / 贝叶斯读数 | before/after 合成对照（T049-3）+ IMPL 登记 | 真实数据读数后 |
| **RK-3** | 4 元组签名变更遗漏调用点 | Step 2 已确认仅 2 处（`run` L757 + T030-11 L351） | Step 9 全量回归 |
| **RK-4** | H-13 失败无工件影响运维 | 退出码 + stderr 已表达；如需工件另立 | 用户反馈 |
| **RK-5** | 文档订正再次漂移 | Step 8 一致性复核 + 锚点回源 | Step 8 |

> 风险编号使用 `RK-*` 前缀，避免与 AUDIT 的 `R-1~R-4`（P3 补充项）撞名（S4-11）。

## 7. Step 4 独立复核记录（2026-12-09）

**方式**：独立只读子代理（general-purpose，Agent ID `09a5cefd`，未参与撰写、未修改工作区文件）。**异构性**：Step 3 撰写方与本会话主代理同为 DeepSeek-V4.1-Flash；子代理同基座 → **同基座降级（子代理层）** 已声明；结论以回源证据重建。**判定 PASS_WITH_FIXES（0×P1 / 2×P2 / 17×P3）**，主代理逐条回源核验后全部采信并订正（见 §8 v1.1）。

| 编号 | 等级 | 发现（证据） | 处置 |
|---|---|---|---|
| S4-1 | **P2** | D7 未明确把 `load_market` 移入 `try`（当前 try L717-L720 只包 `load_factors`，L721 在外）→ ValueError 冒泡 `main` L880 → exit 4，与 D7/T049-9 声明的 exit 2 矛盾 | D7 明确 try 同时包裹两者 + 两种 except |
| S4-2 | **P2** | D1 未安排改写 **P-030 DESIGN D2 L50** 旧 EV 判据句 → 实施后文档与实现漂移 | D1 增「P-030 DESIGN D2 L50 改写」落点 |
| S4-3 | P3 | `converged` 未规定初始化 / 每 restart 重置（否则 UnboundLocalError） | D6 明确循环前 `converged=False`、break 前赋值 |
| S4-4 | P3 | `k_max` 校验晚于路径检查；非数字字符串行为未述 | D7 补顺序说明 + argparse 层 exit 2；T049-14 用存在路径 |
| S4-5 | P3 | 极值剔除前置于 thin 会改变 thin 语义 / 月数 | D2 补「可能使月变 thin → 月数减少 → exit 3」披露 |
| S4-6 | P3 | `extreme_counts` / `by_month` 键型与零计数月未明 | D2 统一 `str(period)`、仅记录非零月 |
| S4-7 | P3 | `round` 银行家舍入 `300.5→300` 未写明 | D6 注明 half-even；T049-15 用 .9/.4 |
| S4-8 | P3 | T049-2 monkeypatch 会同时影响 `half_sample_stability`；fake 签名未明 | T049-2 补「返回度数 ndarray、不断言 stability」 |
| S4-9 | P3 | T049-3 before/after 机制未写 | T049-3 指定 monkeypatch `MAX_ABS_RETURN` |
| S4-10 | P3 | T049-11 未限定失败码（exit 4 本就不写，测不到 H-13） | T049-11 限定 exit 2/3 |
| S4-11 | P3 | T049-1 判据内联，无独立可测函数 | D1 抽 `_degeneracy_flag` 纯函数；T049-1 直测 |
| S4-12 | P3 | INV-4 未承认 D7 退出码 / D8 契约变化 | INV-4 扩写为四处有意变更 |
| S4-13 | P3 | §6 风险 `R-1~R-5` 与 AUDIT `R-1~R-4` 撞名 | 改 `RK-1~RK-5` |
| S4-14 | P3 | 「T030-10b」与 T049-10 命名/落点不一 | 统一为 **T049-10**（`test_p049_audit_rework.py`） |
| S4-15 | P3 | 6.7×/9.6° 未附不可逐位复现注 | D1/Q-1 补「以定性分离为准（S2-F5）」 |
| S4-16 | P3 | CHECKLIST F-11/T-09 现文不含「月均股票 <300」 | D3 落点改为 P-030 DESIGN D4 L82 + D8 T030-11 + IMPL L140 + T030-9 注释；CHECKLIST 不改 |
| S4-17 | P3 | `degeneracy_rule` 恒输出 + K>真因子数 False 可误读 | 加 `degeneracy_applicable` 布尔；K 边界由文档披露 |
| S4-18 | P3 | 「DESIGN D4/D8」与本文 D4/D8 撞名 | D3 限定为「P-030 DESIGN D4/D8」 |
| S4-19 | P3 | depends 未含 IMPLEMENTATION/CHECKLIST | 暂不补（Step 5-7 产物尚未创建，避免死链） |

**复核员核验读数（主代理回源确认）**：20 项条目级全覆盖（H-1~H-5 / H-6~H-16 / R-1~R-4 均有 D/T 落点）；Q-1~Q-7 与 RESEARCH §5 全 A 一致；`_fmt` 签名与 None/nan/inf 行为正确；首轮 `converged` 不误判；T049-10 内存实为 ≈22.4 MB（Step 3 原文误写 224 MB，已订正）；既有测试仅 T030-11 与 T030-9 需改。

**不确定项（复核员登记）**：真实数据读数（untrusted）；T049-10 耗时未实测（按 A-20 外推）；未复跑 Q-1 探针（以 RESEARCH §4 verified 为准）。

## 8. 变更记录

| 版本 | 日期 | 变更 |
|---|---|---|
| 1.0 | 2026-12-09 | Step 3 裁决：Q-1 角度判据 15°（EV 仅读数）/ Q-2 `MAX_ABS_RETURN=1.0` + 4 元组计数 / Q-3 订正引用 + 不做 `winsor_z` 臂 / Q-4 失败不写工件 / Q-5 列交集空 exit 2 / Q-6 加法语义键 / Q-7 真实维度 smoke；D1-D10；INV-1~10；T049-1~15 + 既有更新；风险 RK-1~RK-5 |
| 1.1 | 2026-12-09 | Step 4 独立复核 PASS_WITH_FIXES（0×P1/2×P2/17×P3）后订正：S4-1 D7 try 包裹 `load_market` / S4-2 D1 补 P-030 DESIGN L50 改写 / S4-3 converged 初始化 / S4-4 k_max 顺序 / S4-5 thin 影响披露 / S4-6 键型 / S4-7 银行家舍入 / S4-8 monkeypatch 细节 / S4-9 before/after 机制 / S4-10 exit 2/3 限定 / S4-11 抽 `_degeneracy_flag` / S4-12 INV-4 扩写 / S4-13 RK 前缀 / S4-14 统一 T049-10 / S4-15 定性注 / S4-16 落点订正 / S4-17 `degeneracy_applicable` / S4-18 限定 P-030 DESIGN / S4-19 depends 暂不补；§7 记录；状态 draft → verified |
| 1.2 | 2026-12-09 | Step 7-8 一致性复核订正：S8-1 D7 `load_market` 校验代码块改为 **reindex 前**在原始列集比较（与 IMPL I-12 的 P1 订正对齐）/ S8-2 D6 H-9 措辞改「每个 restart 轮次开始时（循环体内）」（与 IMPL I-11 对齐）/ S8-3 删除尾部残留的重复 §7/§8 占位节 / 输入依据 SESSION 版本 v1.2 → v1.5；决策内容无变更 |
| 1.3 | 2026-12-10 | Step 10 订正 S10-3：§4 T049-2 行「monkeypatch `subspace_angles`」描述改为「实施直跑真实 `run`，patch 方案弃用」（S4-6 注记随之失效） |
