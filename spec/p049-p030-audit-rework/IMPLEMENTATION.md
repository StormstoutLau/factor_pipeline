# 实施文档：P-030 审计遗留修复（P-049）— Step 5

---

id: p049-p030-audit-rework-IMPLEMENTATION
type: design
version: 1.3
status: verified
date: 2026-12-09
depends: [p049-p030-audit-rework-DESIGN, p049-p030-audit-rework-RESEARCH]
upstream: null
---

> **Feature**：P-030 审计遗留 20 项修复——12 项代码（脚本）+ 10 处文档 + 16 例测试；T1，不升版本、不接生产。
> **状态**：verified（v1.3，2026-12-10：Step 10 订正 S10-4（I-18 代码块与实现对齐）；v1.2 为 Step 7-8 一致性同步；v1.1 为 Step 6 独立复核 PASS_WITH_FIXES——1×P1/4×P2/7×P3，S6-F1~F12 已订正，记录 §7.5）
> **Spec 步骤**：Step 5-6
> **基于设计**：[DESIGN.md](DESIGN.md)（v1.3 verified）
> **基于调研**：[RESEARCH.md](RESEARCH.md)（v1.1 verified）
> **基线**：v3.17.1；`scripts/p030_ipca_bayes_research.py` 896 行；测试 374 行 15 例
> **版本**：**不升版本**（研究脚本非包 API）

---

## 1. 实施目标

1. 修复 12 项代码问题（H-2/H-3/H-6~H-10/H-13/R-1~R-4），新增 2 个常量 + 1 个纯函数。
2. 订正 10 处文档（P-030 DESIGN D2/D3/D4/D5/D7/D8、IMPL §3/L16/L75/§6、SESSION §4）。
3. 新增 15 例测试（T049-1~15）+ 既有 2 例更新（T030-11 解包 / T030-9 注释），先红后绿。
4. 保持七顶层键、生产零改动、零新增依赖。

## 2. 逐项改动（I-1~I-18）

### I-1 常量（H-1 / H-2）

位置：`COND_LIMIT = 1e8`（**L48**）之后。

```python
DEGENERATE_ANGLE_LIMIT = 15.0   # 退化判据：子空间主角度 < 15°（RESEARCH §4）
MAX_ABS_RETURN = 1.0            # 收益极值屏蔽阈值（沿 P-028 cross_section_prep）
```

### I-2 `_degeneracy_flag` 纯函数（H-1）

位置：`subspace_angles` 之后（L472 后）。

```python
def _degeneracy_flag(
    angles: Optional[Sequence[float]],
    pca_status: Optional[str],
    coverage: Optional[float],
    *,
    limit: float = DEGENERATE_ANGLE_LIMIT,
) -> Tuple[Optional[bool], bool]:
    """退化判定：子空间主角度最大值 < limit；返回 (degenerate, applicable).

    不适用（PCA 不可用 / 覆盖率 <0.8 / 角度缺失）时 degenerate=None。
    注：K > 真实因子数时角度可能接近 90°，判据不适用（文档披露）。
    """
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

### I-3 `run` 退化判定替换（H-1）

位置：L802-L809。改前：
```python
degenerate = None
if (pca.get("status") == "ok" and pca.get("coverage", 0.0) >= 0.8
        and pca_ev is not None and np.isfinite(ipca_ev)):
    degenerate = bool(abs(ipca_ev - float(pca_ev)) < 0.05)
```
改后：
```python
degenerate, degeneracy_applicable = _degeneracy_flag(
    angles, pca.get("status"), pca.get("coverage")
)
```
并在 `result["ipca"][key]` 加：
```python
"degeneracy_rule": "subspace_angle_lt_15deg",
"degeneracy_applicable": bool(degeneracy_applicable),
```

### I-4 EV 口径 docstring（H-1）

- `explained_variance`（L355）：docstring 加「无截距；SST 以全局均值为基准；可为负；仅衡量 IPCA 预测解释力」。
- `pca_baseline`（L433）：docstring 加「EV = 逐股去均值后的方差份额（前 K 奇异值平方和占比）；与 IPCA EV 不可直接比较」。

### I-5 `prepare_panel` 4 元组 + 极值屏蔽（H-2）

位置：L215-L253。签名返回加 `Dict[str, int]`；**docstring（L224）同步补「极值屏蔽 + 计数」**；循环内：
```python
r = ret_m.loc[period].dropna()
n_before = int(len(r))
r = r[r.abs() <= MAX_ABS_RETURN]
n_extreme = n_before - int(len(r))
if n_extreme:
    extreme_counts[str(period)] = n_extreme
if len(r) < min_stocks:
    ...
```
返回 `(records, warnings, dropped, extreme_counts)`。

### I-6 `run` 解包 + `meta.extreme_returns`（H-2）

- L757：`records, warn, dropped, extreme = prepare_panel(factors_m, ret_m, names)`。
- `meta` 初始化（L742-754）加 `"extreme_returns": {}`。
- L759 后：
```python
if extreme:
    result["meta"]["extreme_returns"][fs_name] = {
        "total": int(sum(extreme.values())),
        "by_month": extreme,
    }
    result["warnings"].append(f"{fs_name}: extreme_returns={sum(extreme.values())}")
```

### I-7 删除 `avg_stocks` 死代码（H-3）

删除 L767-L771 的 `if avg_stocks < MIN_STOCKS: ... continue` 整块；保留 L766 `avg_stocks` 变量（供 disclosure L841）。

### I-8 `winsor_rank_z` 返回 Series（H-6）

L212：`return (norm - mu) / sd` → `return pd.Series((norm - mu) / sd, index=series.index)`。

### I-9 `check_collinearity` insufficient 键（H-7）

L284-L286 的返回 dict 加 `"kept_features": list(feature_names)`。

### I-10 `_jsonable` np.bool_（H-8）

`np.integer` 分支前加：
```python
if isinstance(obj, np.bool_):
    return bool(obj)
```

### I-11 `als_ipca` converged（H-9）

- **每个 restart 循环体内（L385 后）初始化 `converged = False`**——必须在循环内重置，否则前一个 restart 的 True 会残留到未收敛的 candidate（Step 6 F-2，P2）。
- 收敛 break 处：`converged = True; break`。
- `candidate` 加 `"converged": bool(converged)`。
- `run` 的 `result["ipca"][key]` 加 `"converged": bool(ipca["converged"])`。

### I-12 `load_market` 列校验（H-10）

**位置：L94 之前（`reindex` 之前）**——必须在原始列集上比较；若放在 L95-L96 `reindex` 之后，`adj.columns` 已被对齐为 `close.columns`，交集恒等于全集，校验失效（Step 6 F-1，P1）。

```python
close = close.loc[:, ~close.columns.duplicated()]
adj_orig_cols = set(adj.columns)          # reindex 前保存原始列
amount_orig_cols = set(amount.columns)
for label, orig_cols in (("adj", adj_orig_cols), ("amount", amount_orig_cols)):
    overlap = close.columns.intersection(pd.Index(sorted(orig_cols)))
    if len(overlap) == 0:
        raise ValueError(f"{label} 与 close 列名无交集：无法构造复权价/成交额")
    if len(overlap) < len(close.columns):
        warnings.warn(
            f"{label} 缺少 {len(close.columns) - len(overlap)} 列，按 NaN 处理"
        )
adj = adj.reindex(index=close.index, columns=close.columns)
amount = amount.reindex(index=close.index, columns=close.columns)
```

> T049-9 的期望据此：列全不匹配 → `ValueError` → exit 2；部分匹配 → warning + 继续。

### I-13 `run` try 扩展（H-10）

L717-L725 合并：
```python
try:
    raw_factors = load_factors(Path(config["factor_root"]), FS_A)
    close, adj, amount, list_date = load_market(
        Path(config["price_path"]), Path(config["adj_path"]),
        Path(config["amount_path"]),
        Path(list_date_path) if list_date_path else None,
    )
except FileNotFoundError as exc:
    return {"status": "input_missing", "missing": str(exc)}, 2
except ValueError as exc:
    return {"status": "input_invalid", "detail": str(exc)}, 2
```

### I-14 `run` k_max 校验（R-3）

L713 后：
```python
if k_max < 1:
    return {"status": "invalid_k_max", "k_max": k_max}, 2
```

### I-15 `render_markdown` `_fmt`（R-1）

L687-L689：
```python
f"| {tau:g} | {_fmt(item['l2_distance_to_ols'], 6)} | "
f"{_fmt(item.get('l2_ratio_to_ols'))} | "
f"{_fmt(item['sign_stability'], 3)} |"
```

### I-16 `available_windows` 语义键（R-2）

L183-L189 的 dict 加：
```python
"nan_ratio_semantics": {
    "overall": "daily_cell_share",
    "monthly": "daily_mean_by_month",
},
```

### I-17 `n_stocks` 四舍五入（R-4）

L841：`int(avg_stocks)` → `int(round(avg_stocks))`。

### I-18 `main` 失败不写工件（H-13）

L883-L892 改（`payload = _jsonable(result)` 置于分支前，与实现一致——失败路径多执行一次纯函数无行为差异，S10-4）：
```python
payload = _jsonable(result)
if code == 0:
    json_path = Path(args.output_json)
    md_path = Path(args.output_md)
    json_path.parent.mkdir(parents=True, exist_ok=True)
    md_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    md_path.write_text(render_markdown(result), encoding="utf-8")
    print(f"[p030] status=ok exit=0 json={json_path}")
else:
    print(
        f"[p030] status={result.get('status', 'unknown')} exit={code} (no artifact written)",
        file=sys.stderr,
    )
return code
```

## 3. 文档改动（D-1~D-8）

| # | 文件 | 改动 |
|---|---|---|
| D-1 | P-030 DESIGN D2 L50 | 「若绝对差 `\|EV_IPCA − EV_PCA\| < 0.05`」→「若子空间主角度最大值 < 15°」；补 EV 口径（IPCA 无截距可为负 / PCA 方差份额 / 不可比） |
| D-2 | P-030 DESIGN D3 | 追加「若共线剔除，贝叶斯使用剔除后特征集；`bayes.n_features` 如实输出」 |
| D-3 | P-030 DESIGN D5 | 「沿 P-027 Stage 1 / P-028 固定口径」→「沿 P-027 Stage 1；P-028 EIV 含该变体但当前口径为 `winsor_z`」；「`winsor_z` 作为敏感性对照」→「本批不实现该敏感性臂」；**补充披露「收益 `|r|>1` 屏蔽（`MAX_ABS_RETURN=1.0`，沿 P-028 `cross_section_prep`），逐月计数入 `meta.extreme_returns`」**（H-2 的 C 部分；Step 8 S8-6） |
| D-4 | P-030 DESIGN D7 | 加「本批 `date < list_date`（无上市后成熟期）与 P-028 `build_eligible`（+365 天）口径不同」 |
| D-5 | P-030 DESIGN **D4 L82 + L91** + D8 T030-11 | 「月数 <36 或月均股票 <300」→「单月有效股票 <300 的月份剔除；剔除后月数 <36」；**L91「最小样本：月均有效股票 ≥300」同步改「单月有效股票 ≥300」**（Step 6 F-6） |
| D-6 | P-030 IMPL §2 I-2/I-3/I-4/I-6/I-9 + §3 **L135-L138** + §4/§5 + §6 | 掩码口径 / `winsor_rank_z` 引用 / EV 口径 / 退出码表述 / `available_windows` post-mask / **§3 登记新键 `converged` / `degeneracy_rule` / `degeneracy_applicable` / `meta.extreme_returns` / `nan_ratio_semantics`** / §4 登记 T049-10 真实维度 / §5 登记 T030-10 缩比 / 新增 `D-030-8`（贝叶斯特征数）/ L16 `v1.3` / L75 `pd.offsets.MonthEnd()`（Step 6 F-3 / F-7） |
| D-7 | P-030 SESSION §4 L84 | 「877 行 + 14 例；全量/Step 10 收口中」→「896 行 + 15 例；Step 10 已完成」 |
| D-8 | P-049 CHECKLIST（**Step 7 新建时登记**，当前不存在；Step 6 F-8） | 登记 H-16：P-030 TDD 顺序偏差（IMPL §5 已披露）不回溯；本批按先红后绿 |

## 4. 测试计划（T049-1~15）

**文件**：`tests/test_backtest/test_p049_audit_rework.py`（新建）。
**导入**：`importlib.util` 加载脚本（沿 T030 模式）；复用 `_write_synthetic_inputs` 的构造思路（自建 fixture，避免跨文件耦合）。

| # | 函数 | 关键断言 |
|---|---|---|
| T049-1 | `test_degeneracy_three_cases` | **三情形 DGP 明确定义（Step 6 F-4）**：①有信号 `r = (zγ)f' + 0.01ε`；②纯噪声 `r = ε`（z 独立）；③**真退化 `r = fβ' + 0.01ε` 且 `z[:, :, :K] = β`（β 时间不变）**——不可复用 T030-1 的时变载荷面板。断言：有信号 K=1..3 `(False, True)`；纯噪声 `(False, True)`；真退化 K=1/2 `(True, True)`；`pca_status="skipped"` → `(None, False)` |
| T049-2 | `test_degeneracy_threshold_and_rule` | `_degeneracy_flag([14.0],"ok",1.0)` → `(True, True)`；`[16.0]` → `(False, True)`；`run` 输出含 `degeneracy_rule` / `degeneracy_applicable` |
| T049-3 | `test_extreme_return_filter_and_count` | 注入 `\|r\|=5.0/3.0` → 被剔除；`extreme_counts` 逐月；`meta.extreme_returns[fs]["total"]`；`monkeypatch.setattr(mod,"MAX_ABS_RETURN",10.0)` 对照 EV 不同 |
| T049-4 | `test_thin_month_exit3_semantics` | 299 股×40 月 → exit 3（thin→月数 0）；300 股×40 月 → exit 0；`disclosure.data_window.n_stocks` 存在 |
| T049-5 | `test_winsor_rank_z_returns_series` | 正常路径 `isinstance(..., pd.Series)`、`index.equals`；退化分支 Series；<3 有效值 Series |
| T049-6 | `test_collinearity_insufficient_keeps_features` | `(2,3,4)` → `kept_features == ["a","b","c","d"]`；键集与 ok 分支一致 |
| T049-7 | `test_jsonable_np_bool` | `json.dumps(_jsonable({"f": np.bool_(True)}))` 不抛且 `true` |
| T049-8 | `test_als_converged_flag` | 收敛面板 `converged=True`；`max_iter=1` → `False`；`run` 输出 `converged` |
| T049-9 | `test_market_column_mismatch_exit2` | adj 列全不匹配 → exit 2 + `status=="input_invalid"`；部分缺失 → warning + exit 0 |
| T049-10 | `test_real_dimension_smoke` | 70×4000×10 / `max_iter=5` / K=1..3 → <30 s |
| T049-11 | `test_failure_does_not_overwrite` | 先成功写 `out.json`（sha256）→ 失败输入（exit 2/3）同路径 → sha256 不变 |
| T049-12 | `test_markdown_nonfinite_fmt` | **直调 `render_markdown` 注入 `float('nan')` / `float('inf')`**（不经 `run`）；断言输出 `-`、全文不含 `nan` / `inf` |
| T049-13 | `test_nan_ratio_semantics` | `nan_ratio_semantics["monthly"]=="daily_mean_by_month"`；`monthly_nan_ratio` 保留 |
| T049-14 | `test_k_max_validation` | 存在路径 fixture + `k_max=0/-2` → exit 2 + `status=="invalid_k_max"` |
| T049-15 | `test_n_stocks_rounding` | **fixture：40 月 = 37 月×300 股 + 3 月×312 股 → `avg_stocks=12036/40=300.9`**（Step 6 F-5 给定构造）；断言 `disclosure.data_window.n_stocks == 301`（`int(round(300.9))`）；对照 monkeypatch `build_disclosure` 捕获入参 |

**既有测试更新**：
- T030-11（L351）：`records, warnings, dropped = ...` → `records, warnings, dropped, extreme = ...`。
- T030-9（L299 注释）：改为「单月股票 <300 → 全部 thin_month → 月数 0 → exit 3」。

**红绿预期**（修复前 → 修复后）：

| # | 修复前 | 说明 |
|---|---|---|
| T049-1/2 | **红** | `_degeneracy_flag` 不存在（AttributeError） |
| T049-3 | **红** | 无屏蔽、无 `extreme_counts` |
| T049-4 | 绿（守护） | thin→exit 3 机制已成立 |
| T049-5 | **红** | 正常路径 ndarray |
| T049-6 | **红** | 缺 `kept_features` |
| T049-7 | **红** | `np.bool_` TypeError |
| T049-8 | **红** | 无 `converged` |
| T049-9 | **红** | 列不匹配 → exit 4（或 exit 3） |
| T049-10 | 绿（守护） | `als_ipca` 未变 |
| T049-11 | **红** | 失败覆盖 `out.json` |
| T049-12 | **红** | 输出 `nan`/`inf` |
| T049-13 | **红** | 无 `nan_ratio_semantics` |
| T049-14 | **红** | `k_max=0` → exit 0 |
| T049-15 | **红** | 300.9 → 300 |

**合计（Step 6 F-9 订正）**：**红 13 / 守护绿 2 = 15 例新增**；既有 2 例更新（T030-11 / T030-9）；文档验收 6（C 区）。

## 5. 低效排除

| 低效操作 | 排除理由 | 替代 |
|---|---|---|
| 跑真实 `E:\Ashare_data` | untrusted；本批为遗留修复 | 合成 fixture（60×320×6 / 40 月×300 股） |
| 补 `winsor_z` 双口径 | 计算量/输出翻倍，超出遗留修复 | D-3 文档登记「不做」 |
| 重写 `run` | 改动面过大 | 逐点替换（I-3/I-6/I-7/I-13/I-14/I-17） |
| 为 `_degeneracy_flag` 建新模块 | 单函数无复用面 | 脚本内纯函数 |

## 6. 回退点

```powershell
git checkout -- scripts/p030_ipca_bayes_research.py tests/test_backtest/test_p030_ipca_bayes_research.py
# 新增文件：tests/test_backtest/test_p049_audit_rework.py（删除）
# 文档：spec/p030-ipca-dml-bayesian-research/{DESIGN,IMPLEMENTATION,SESSION,CHECKLIST}.md
```

## 7. 自查（Step 5）

- [x] I-1~I-18 全部有精确锚点（行号来自当前 896 行）。
- [x] 4 元组仅 2 处调用点（`run` L757 + T030-11 L351）。
- [x] 七顶层键不变（新增键均在 `meta` / `ipca` / `available_windows` 内部）。
- [x] 失败路径不写工件，exit 4 原就在写前 return。
- [x] 测试可离线（无 `E:\Ashare_data` 依赖）。
- [x] T049-15 构造已定：40 月 = 37 月×300 股 + 3 月×312 股 → `avg_stocks=12036/40=300.9` → `int(round(300.9))=301`（Step 6 F-5）。

## 7.5 Step 6 独立复核记录（2026-12-09）

**复核结论**：**PASS_WITH_FIXES**——1×P1 / 4×P2 / 7×P3，全部已订正（S6-F1~F12）。

| # | 级别 | 发现 | 订正 |
|---|---|---|---|
| S6-F1 | **P1** | I-12 原把列校验放在 L95-L96 `reindex` 之后 → `close.columns.intersection(adj.columns)` 恒等于全集，H-10 修复与 T049-9 完全失效 | I-12 重写：`reindex` **前**保存 `adj_orig_cols` / `amount_orig_cols`，在原始列集上比较；空交集 `ValueError`、部分缺失 warning，之后才 reindex |
| S6-F2 | P2 | I-11 `converged` 若只在 restart 循环前初始化，前一轮 restart 的 `True` 会残留到未收敛 candidate | I-11 改为**每个 restart 循环体内（L385 后）重置 `converged = False`** |
| S6-F3 | P2 | D-6 漏 R-2 的 IMPL §3 说明与新键登记（`converged` / `degeneracy_rule` / `degeneracy_applicable` / `meta.extreme_returns` / `nan_ratio_semantics`） | D-6 扩至 IMPL §3 **L135-L138** 新键登记 + §4 T049-10 / §5 T030-10 |
| S6-F4 | P2 | T049-1「真退化」DGP 未定义；若复用 T030-1 的时变载荷面板，`z` 与 `f` 不同向 → 退化为 False，用例不可实现 | T049-1 明确 DGP：`r = fβ' + 0.01ε` 且 `z[:, :, :K] = β`（β 时间不变） |
| S6-F5 | P2 | T049-15 的 `avg_stocks=300.9` 构造未给可行方案（受 N 约束，仅 10 倍数的月可行） | T049-15 定为 **37×300 + 3×312 = 12036 / 40 = 300.9 → 301** |
| S6-F6 | P3 | D-5 漏 P-030 DESIGN L91「最小样本：月均有效股票 ≥300」 | D-5 扩为 D4 **L82 + L91** 同步改「单月有效股票 ≥300」 |
| S6-F7 | P3 | D-6 漏 I-2 / I-9 两处 IMPL 改动登记 | D-6 覆盖范围补 I-2 / I-9 |
| S6-F8 | P3 | D-8 指向的 P-049 CHECKLIST 当前不存在，未注明新建时点 | D-8 注明「**Step 7 新建时登记**」 |
| S6-F9 | P3 | 红绿统计（红 12）与用例数（15 例）不闭合 | 改为 **红 13 / 守护绿 2 = 15 例新增**；§1 改「15 例 + 既有 2 例更新」 |
| S6-F10 | P3 | I-1 锚点写 `COND_LIMIT` 后未给行号；I-18 代码块行号区间缺失 | I-1 补 **L48**；I-18 标注 L883-L892 |
| S6-F11 | P3 | I-5 未提 `prepare_panel` docstring（L224）需同步 | I-5 补 docstring 同步要求 |
| S6-F12 | P3 | T049-12 未写注入方式（经 `run` 难以稳定注入 nan/inf） | 改为**直调 `render_markdown` 注入** `float('nan')` / `float('inf')` |

**复核员核验读数**：I-1~I-18 锚点抽查 8 处全部命中（L48 / L212 / L215-253 / L385 / L472 / L757 / L802-809 / L883-892）；`prepare_panel` 调用点独立搜索确认 2 处；七顶层键无新增；T049-10 探针 2.10 s（<30 s 预算）。

## 8. 变更记录

| 版本 | 日期 | 变更 |
|---|---|---|
| 1.0 | 2026-12-09 | Step 5 实施计划：I-1~I-18 逐项锚点 + 代码骨架；D-1~D-8 文档改动；T049-1~15 关键断言 + 红绿预期；低效排除；回退点；自查 |
| 1.1 | 2026-12-09 | Step 6 独立复核 PASS_WITH_FIXES（1×P1 / 4×P2 / 7×P3）→ S6-F1~F12 全部订正：I-12 reindex 前校验（P1）、I-11 每 restart 重置、D-6 扩 §3 新键登记、T049-1 DGP 定义、T049-15 构造定值、D-5 补 L91、D-8 新建时点、红绿统计闭合、I-1/I-18 行号、I-5 docstring、T049-12 直调注入；新增 §7.5 复核记录 |
| 1.2 | 2026-12-09 | Step 7-8 一致性同步：基于设计引用升 DESIGN v1.2（D7 `load_market` 校验顺序与 I-12 对齐 / D6 H-9 措辞与 I-11 对齐）；D-3 扩写（补 H-2 极值屏蔽披露，S8-6）；实施内容无变更 |
| 1.3 | 2026-12-10 | Step 10 订正 S10-4：I-18 代码块 `payload = _jsonable(result)` 移至分支前（与脚本实现对齐，行为等价） |
