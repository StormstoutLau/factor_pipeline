# 设计：P-059 观察项小清理批（P-060）

---
id: p060-p059-observations-cleanup-DESIGN
type: design
version: 1.1
status: verified
date: 2026-12-16
depends: [p060-p059-observations-cleanup-RESEARCH]
upstream: [p059-test-coverage-new-modules-CHECKLIST]
---

> **基于调研**：[RESEARCH.md](./RESEARCH.md) **v1.1**（RQ-1~RQ-4 / F-1~F-8 / §2.1 外部决策锚点 C-1~C-13 / U-1=A / U-2=A / U-3=B / U-4=A）
> **档位**：T1（测试补齐 + 只读聚合脚本小改 + 文档台账清理）；**版本**：**不升版本**（保持 3.19.0）
> **约束**：不改任何生产模块（`backtest/*`、`streaming.py`、`modules/`、`pipelines_v2.py`）；不改 `tests/synthetic`；零新增依赖（`scipy>=1.7.0` 已是 `pyproject.toml` L28 既有依赖）；测试不依赖 `E:\`；锚点 `597979DC…`、缓存键 `v2.4.0-cache`、版本 3.19.0 不变

---

## 1. 目标与非目标

**目标**

1. **O-1（U-1=A）**：`scripts/verify_all.py` 的 `normalize_report` 各返回分支把 `artifacts` 非 list（`None`/标量/dict/缺失）窄归一为 `[]`；`collect`/`main` 不改，legacy `artifacts: null` 时 `main` 不再抛 `TypeError`；新增回归测试（T060-1，先红后绿）。
2. **O-2（U-2=A）**：新增 `tests/invariants/test_invariant_sensitivity.py`，为 I13/I14/I16/I18/I19 各补 1 条 monkeypatch 变异负例（篡改 invariant 模块内已导入符号 → `check_iN` 返回 `(False, detail)`）；`tests/invariants` 收集 23 → 28。
3. **O-4（U-3=B）**：新增 `docs/dev-log/DEV-LOG-2026-12-16.md`（P-060 本批 + P-056~P-059 回溯 4 条摘要）；`CHANGELOG.md` 顶部新增未发版 P-060 段（含 P-056~P-059 历史批次 `spec/` 指针）并在 P-058 的 `v3.19.0` 段追加 1 行规范指针；不触碰既有 v3.19.0 段落其余文字与任何版本号。
4. **O-5（U-4=A）**：I13 增补独立平均秩锚点（`scipy.stats.rankdata`，非 pandas `rank`）；I16 增补 3×2 手工常量面板锚点（硬编码期望值）；原同构性质断言保留；在 DESIGN/CHECKLIST 披露共模残余风险（R-6）。
5. **台账小漂移（默认方案）**：`PROJECT_STATUS.md` L157 保留 `P-001 ~ P-055` 子串并补「现行至 P-060」；L318/L320/L321 三处陈旧 pending 更新为 done；`SPEC_COMPLIANCE.md` L23/L57 `P-001 ~ P-049` → `P-001 ~ P-060`、L56 `ADR-001 ~ ADR-058` → `ADR-001 ~ ADR-062`。
6. **守护**：不升版本 3.19.0；不改生产默认路径/锚点/缓存键；零新增依赖；`ruff check .` 通过；定向守卫与全量回归 0 新增失败。

**非目标（职责外）**

- 不改任何生产源码（`backtest/*.py`、`streaming.py`、`modules/`、`pipelines_v2.py`、`scripts/p05*.py` 等）。
- 不改 `scripts/verify_all.py` 的 `TOOLS`、`collect`、`merge_status`、`main`、summary 顶层字段与退出码语义；不扩展 `artifacts` 以外字段（如 `checks` 非 list）的归一。
- 不改 `tests/synthetic/{panel,scenarios}.py` 与 6 场景生成逻辑。
- 不改 P-056~P-059 的验收结论、读数、四文档内容（仅追加 `spec/` 指针与 dev-log 摘要）。
- 不引入新依赖（`scipy` 已在依赖中）；不新增测试框架插件；不依赖真实数据或 `E:\`。
- 不改版本 pin / 版本守卫 / `out/` 工件；不改 `docs/PROGRESS.md` 之外台账的历史行（P-060 行与收口回填除外）。
- 不处理 P-059 O-3（已定位关闭）与本批未登记的历史漂移（超出清理清单）。

---

## 2. 关键决策

| # | 决策 | 依据 |
|---|---|---|
| **D1** | **O-1 落点**：`scripts/verify_all.py` 新增私有辅助 `_normalize_artifacts(out)`：`out` 浅拷贝内若 `out.get("artifacts")` 不是 `list`（含缺失/`None`/标量/dict）则置 `[]`，否则保留原值（含空 list 与合法 list 元素）；在 `normalize_report` 的 **4 条返回路径全部换用**：① legacy `dict(payload)`（L47）；② `_checks_from_payload`（L37 `setdefault` 改为归一）；③ runtime `p047` 分支（L71）；④ streaming 两分支（L80/L93）。`collect`/`main` 零改动；`__all__` 不变 | RESEARCH F-2、U-1=A、§2.1.1 锚点（C-3/C-4/C-5/C-6/C-7 + C-1/C-2 有界宽容） |
| **D2** | **O-2 落点**：新增 `tests/invariants/test_invariant_sensitivity.py`（5 个测试函数，非参数化），每例先断言基线 `check_iN(get_panel(scenario))[0] is True`，再用 `monkeypatch.setattr(<invariant 模块>, <符号>, _mutated)` 注入篡改，断言 `check_iN` 返回 `ok is False` 且 `detail` 含预期定位子串（§3.2 表）；不改原 8 个不变量文件断言语义（除 D3 增补锚点）。`tests/invariants` 收集 23 → 28 | RESEARCH F-3、U-2=A、R-1/R-2/R-5 |
| **D3** | **O-5 落点**：`tests/invariants/overlay.py` 新增私有 `_independent_rank_pct(frame)`（逐行对有限值调用 `scipy.stats.rankdata(method="average") / n`，非有限保持 NaN）；`check_i13` 在原 pandas rank 断言之后追加独立秩性质复核（mv/amt 下限 `<= 0.3` 与因子剔除 `<= 0.2` 违规 → `(False, "anchor_rank_violation ...")`）。`tests/invariants/alignment.py` 新增 `_ANCHOR_CLOSE` / `_ANCHOR_OPEN` 常量数组与硬编码 `_ANCHOR_RET` / `_ANCHOR_GAP`，在 `check_i16` 末尾以 `np.allclose(..., rtol=0.0, atol=1e-12, equal_nan=True)` 复核；原断言全部保留。不替换原期望计算（不选 C），不零补强（不选 B） | RESEARCH F-5、U-4=A、§2.1.2 锚点（C-8/C-10/C-11/C-12/C-13）、R-6 |
| **D4** | **O-4 落点**：新建 `docs/dev-log/DEV-LOG-2026-12-16.md`（front-matter 仿 `DEV-LOG-2026-11-20.md`：`id: dev-log-2026-12-16`、`type: framework`、`version: 1.0`、`status: verified`、`date: 2026-12-16`、`depends: [spec-compliance]`、`upstream: null`），含 5 条：P-060 本批（Step 9-10 完成时回填实测读数）+ P-056 / P-057 / P-058 / P-059 回溯摘要（§3.4）。`CHANGELOG.md` 在 `# 开发日志 (Changelog)` 下、`## v3.19.0` 之前插入 `## 未发版 — P-059 观察项小清理批（P-060）(未发版/不升版本, 2026-12-16)`（含概览/变更/可见变化/历史批次指针回填），并在既有 `## v3.19.0` 段末追加 1 行 P-058 规范指针；既有段落其余文字零改动 | RESEARCH F-4、U-3=B、R-3 |
| **D5** | **台账小漂移精确替换**（§3.5 表）：`PROJECT_STATUS.md` L157 `（P-001 ~ P-055）` → `（P-001 ~ P-055，现行至 P-060）`（保留 `'P-001 ~ P-055'` 子串，T054-13 守卫不破）；L318/L320/L321 三处更新为 `✅` 已完成状态；`SPEC_COMPLIANCE.md` L23/L57、L56 更新范围 | RESEARCH F-6、R-4 |
| **D6** | **测试落点**：`tests/test_verify_all.py` 追加 3 个 T060-1 用例（§3.6，使用 `_write_raw` 显式写 `artifacts: null`，避免 `_report` 的 `artifacts or []` 把 null 静默变 `[]`）；`tests/invariants/test_invariant_sensitivity.py` 新增 5 例（§3.7）；`tests/invariants/{overlay,alignment}.py` 仅追加锚点断言/常量/辅助 | RESEARCH F-8、U-2=A、U-4=A |
| **D7** | **保护面/版本**：不升版本（保持 3.19.0）；不触碰 6 版本 pin 与版本守卫；白名单仅：`scripts/verify_all.py`、`tests/test_verify_all.py`、`tests/invariants/overlay.py`、`tests/invariants/alignment.py`、`tests/invariants/test_invariant_sensitivity.py`（新）、`docs/dev-log/DEV-LOG-2026-12-16.md`（新）、`CHANGELOG.md`、`docs/PROGRESS.md`、`docs/PROJECT_STATUS.md`、`docs/SPEC_COMPLIANCE.md`、`spec/p060-p059-observations-cleanup/*` | RESEARCH INV-1~INV-6、U-3=B/L-1 |

**已否决（摘要，理由见 §5）**

| 方案 | 否决理由 |
|---|---|
| U-1 B（仅 `main` 兜底） | `collect()` 返回值仍可能携带 `None`；归一点分散 |
| U-1 C（不修登记） | 放任规范级类型错误（`null` ≠ `array`）在遍历点崩溃 |
| U-2 B/C（仅 3 条 / 不补） | I18/I19 留缺口，延续 P-059 观察项 |
| U-3 A/C（仅本批 / 豁免） | 用户裁决 U-3=B：补齐 P-056~P-059 历史缺口；§6.4 不再悬空 |
| U-4 B（仅登记） | 已知共模盲区零补强 |
| U-4 C（独立实现替换） | 改动面最大且丢失原有快速性质断言守护 |
| 升 patch 3.19.1 | 纯测试/聚合脚本/文档改动不升版本 |

---

## 3. 接口与行为契约

### 3.1 O-1：`normalize_report` 的 artifacts 窄归一（D1）

**新增私有辅助（`scripts/verify_all.py` 模块内，不进 `__all__`）**

```python
def _normalize_artifacts(out):
    """返回浅拷贝 out，并把非 list 的 artifacts 归一为 []（缺省/null/标量/dict）。"""
    if not isinstance(out.get("artifacts"), list):
        out["artifacts"] = []
    return out
```

**四条返回路径改动（其余函数体零改动）**

| 路径 | 现状 | 改后 |
|---|---|---|
| legacy `tool` 为真值字符串（L46-47） | `return dict(payload)` | `return _normalize_artifacts(dict(payload))`（同步把行内注释「内容原样」改为「浅拷贝；artifacts 非 list 归一为 []」，避免注释与行为不符） |
| `_checks_from_payload`（L35-38） | `out = dict(payload); out["tool"]=tool; out.setdefault("artifacts", [])` | 删除 `setdefault` 行，`return _normalize_artifacts(out)` |
| runtime `meta.p047` 分支（L67-72） | `out.setdefault("artifacts", [])` | `return _normalize_artifacts(out)` |
| streaming 等价分支（L76-81） / gate 分支（L89-94） | `out.setdefault("artifacts", [])` | 各自 `return _normalize_artifacts(out)` |

**行为契约**

- 已识别 payload（`normalize_report` 返回非 `None` 的任一分支）返回的 dict 必含 `artifacts` 且类型为 `list`：缺失/null/标量/dict → `[]`；合法 list（含空 list、含非 dict 元素）原样保留（`main` 已自行 `isinstance(item, dict)` 过滤）。
- 返回值为原 payload 的浅拷贝：不修改调用方传入的 `payload`（含 `payload["artifacts"] is None` 保持）。
- 未识别/畸形 payload 仍返回 `None`（顶层非 dict、无有效 `tool` 且不匹配任何 schema、`_checks_from_payload` 空/非 list `checks`、`p047` 缺 `gate` dict、streaming 缺有效 `gate`）——**不扩大容忍范围**（锚点 C-1/C-2 的有界宽容约束）。
- `collect`、`merge_status`、`main`、`TOOLS`、summary 顶层字段（`generated_at/overall/tools/missing`）、`tools` 行结构（`tool/status/n_checks/n_artifacts/sha8`）与退出码语义（fail→1；`--strict` 且 missing→1；其余 0）零改动。
- 非 null payload 的输出逐位不变；`artifacts` 为合法 list 的既有行为不变（既有 T390-36 `sha8` 断言继续绿）。

### 3.2 O-2：变异负例（`tests/invariants/test_invariant_sensitivity.py`，D2）

公共约定：`from tests.invariants import get_panel`；`from tests.invariants import overlay as overlay_inv, streaming as streaming_inv, alignment as alignment_inv, tradability_inputs as ti_inv, tradability_loader as tl_inv`。每例结构：

```python
def test_i13_sensitivity(monkeypatch):
    panel = get_panel("limit_heavy")
    ok, _ = overlay_inv.check_i13(panel)
    assert ok is True
    orig = overlay_inv.build_exq1_overlay_weights

    def _mutated(*args, **kwargs):
        return orig(*args, **kwargs) * 2.0

    monkeypatch.setattr(overlay_inv, "build_exq1_overlay_weights", _mutated)
    ok, detail = overlay_inv.check_i13(panel)
    assert ok is False
    assert "row_sum_bad" in detail
```

| 用例 | invariant | scenario | patch 目标（invariant 模块属性） | 变异 | 预期 `detail` 子串 |
|---|---|---|---|---|---|
| `test_i13_sensitivity` | `check_i13` | `limit_heavy` | `overlay_inv.build_exq1_overlay_weights` | 包装原函数返回值 `* 2.0`（行和变 2） | `row_sum_bad` |
| `test_i14_sensitivity` | `check_i14` | `clean` | `streaming_inv.transform_static_streaming` | 包装原函数，返回 DataFrame `+ 1.0`（保证有限单元均改变，NaN 保持） | `first_diff=` |
| `test_i16_sensitivity` | `check_i16` | `clean` | `alignment_inv.build_aligned_returns` | 包装原函数：`r, info = orig(...)`；`arr = np.asarray(r, dtype=float).copy()`；`arr[1:] += 0.01`（`arr[0]` 保持 NaN）；返回 `(arr, info)` | `same_close first_diff=` |
| `test_i18_sensitivity` | `check_i18` | `limit_heavy` | `ti_inv.build_tradability_inputs` | 包装原函数，返回 `(inputs, {**meta, "policy_defaulted": True})` | `policy_defaulted=True` |
| `test_i19_sensitivity` | `check_i19` | `clean` | `tl_inv._take_codes` | 包装原函数，返回值 `+ 1.0`（NaN 保持 NaN） | `_take_codes first_diff=` |

- monkeypatch 目标均为 **invariant 模块命名空间内已导入的符号**（不是生产模块），由 `monkeypatch` fixture 自动恢复；包间引用不跨用例污染。
- 变异包装必须返回**新对象**（`* 2.0` / `+ 1.0` / `np.asarray(...).copy()` / `dict(meta)`），不得原地修改原函数返回值或 `get_panel` 缓存的面板（面板只读约定），保证用例间与执行顺序无关。
- 每例先做基线正向断言（未篡改时 `ok is True`），再断言变异后 `(False, detail)` 与定位子串，确保失败来自注入的变异而非既有缺陷。
- 若首跑某条检查未返回 `False`（不敏感）→ 按 R-5 在不变量侧补强并记 CHECKLIST 偏离；不伪造红。`tests/invariants` 收集数 23 → **28**。
- 断言不改 `registry`/`INVARIANTS`（不新增 `register` 调用），不改原 8 个不变量文件语义（D3 的锚点增补除外）。

### 3.3 O-5：独立锚点断言（D3）

**I13（`tests/invariants/overlay.py`）——独立平均秩**

```python
from scipy.stats import rankdata

def _independent_rank_pct(frame):
    arr = frame.to_numpy(dtype=float)
    out = np.full(arr.shape, np.nan)
    for i in range(arr.shape[0]):
        row = arr[i]
        valid = np.isfinite(row)
        n = int(valid.sum())
        if n:
            out[i, valid] = rankdata(row[valid], method="average") / n
    return out
```

`check_i13` 在原 `exclude_violation` 检查之后、`return True` 之前追加：

```python
    ind_mv = _independent_rank_pct(mv.where(universe))
    ind_amt = _independent_rank_pct(amount.where(universe))
    ind_excl = _independent_rank_pct(factor.where(valid))
    bad = held & ((ind_mv <= 0.3) | (ind_amt <= 0.3) | (ind_excl <= 0.2))
    if bad.any():
        return False, "anchor_rank_violation first_bad=%s" % (
            tuple(int(v) for v in np.argwhere(bad)[0]),)
```

- 原 pandas `rank(axis=1, pct=True)` 断言（L59-70）原样保留；新增独立实现仅用 `scipy.stats.rankdata`（项目既有依赖）逐行对有限值算平均秩并除以有效数；空行/全 NaN 行保持 NaN、不除零。
- 成功 detail 追加 `"; independent_rank anchor ok"`（原前缀保留，定位信息不变）。
- 已知残余风险（R-6）：独立锚点降低但不免疫共模错误（Knight & Leveson 1986），在格式文档/CHECKLIST 披露，不宣称「彻底消除 O-5」。

**I16（`tests/invariants/alignment.py`）——3×2 手工常量面板**

```python
_ANCHOR_CLOSE = np.array([[10.0, 20.0],
                          [11.0, 20.0],
                          [12.1, 18.0]])
_ANCHOR_OPEN = np.array([[10.0, 19.0],
                         [10.5, 21.0],
                         [12.0, 17.5]])
_ANCHOR_RET = np.array([[np.nan, np.nan],
                        [0.1, 0.0],
                        [0.1, -0.1]])
_ANCHOR_GAP = np.array([[0.05, 0.05],
                        [0.09090909090909091, -0.125]])
```

`check_i16` 末尾（原断言之后、`return True` 之前）追加：

```python
    r_anchor, _ = build_aligned_returns(_ANCHOR_CLOSE, _ANCHOR_OPEN, "same_close")
    if not np.allclose(r_anchor, _ANCHOR_RET, rtol=0.0, atol=1e-12,
                       equal_nan=True):
        return False, "anchor same_close mismatch"
    g_anchor = compute_overnight_gap(_ANCHOR_CLOSE, _ANCHOR_OPEN)
    if not np.allclose(g_anchor, _ANCHOR_GAP, rtol=0.0, atol=1e-12,
                       equal_nan=True):
        return False, "anchor gap mismatch"
```

- 期望值全部为硬编码十进制常量（非公式转写）；`atol=1e-12` 覆盖 `12.1/11-1`、`12/11-1` 的浮点尾数；已用只读探针核对与实现逐位在容差内一致（`True/True`）。
- 原公式断言与无前视断言（L26-47）原样保留；不改变 detail 成功文案前缀。

### 3.4 O-4：dev-log 与 CHANGELOG（D4，U-3=B）

**新文件 `docs/dev-log/DEV-LOG-2026-12-16.md`**（结构仿 `DEV-LOG-2026-11-20.md`）：

- 标题 `# DEV-LOG 2026-12-16 — P-060 观察项小清理批（含 P-056~P-059 回溯）` + front-matter（`id: dev-log-2026-12-16` / `type: framework` / `version: 1.0` / `status: verified` / `date: 2026-12-16` / `depends: [spec-compliance]` / `upstream: null`）。
- 条目（`---` 分隔，每条含 **批次**/**触发**/`## 事件`/`## 证据`/`## 备注`）：
  1. **P-060 本批**（T1，不升版本 3.19.0）：O-1/O-2/O-4/O-5/台账事件摘要；证据字段在 Step 9-10 收口时回填实测（测试计数、全量读数、锚点/ruff、四文档链接）；不预填未来读数。
  2. **P-056 回溯摘要**：多日执行模型 exQ1 容量真实口径复算（roadmap #4），不升版本 3.18.3；T056-1~11 11 passed；CHECKLIST v1.1 accepted；Step 10 PASS_WITH_FIXES（0×P1/0×P2/3×P3）；全量 2702/36/0（2700 + 2 MemoryError 孤立复跑通过）；报告 `docs/analysis/PORTFOLIO_CAPACITY_MULTIDAY_RECOMPUTE.md`；规范指针 `spec/p056-multiday-capacity-recompute/`。
  3. **P-057 回溯摘要**：流动性 regime / 极端月 exQ1 容量压力测试（roadmap #5），不升版本 3.18.3；T057-1~11 11 passed；CHECKLIST v1.2 accepted；Step 10 PASS_WITH_FIXES（0/0/0）；异构复审（GLM-5.3-Flash）PASS_WITH_FIXES（0/0/2 已处置，117 项对账）；全量 2713/36/0；报告 `docs/analysis/PORTFOLIO_CAPACITY_REGIME_STRESS.md`；规范指针 `spec/p057-regime-capacity-stress/`。
  4. **P-058 回溯摘要**：exQ1 覆盖层工程化（roadmap #6），版本 3.18.3 → 3.19.0（minor）；`backtest/overlay.py` + `scripts/p058_exq1_overlay.py`；T058-1~12 12 passed；CHECKLIST v1.2 accepted；Step 10 PASS_WITH_FIXES（0/0/3 已回填）；异构复审（GLM-5.3-Flash）PASS_WITH_FIXES（0/0/2 已处置，88 项对账）；全量 2725/36/0（P-058 提交时点读数；其后 `ac8280e` 清理 −5 → 2756 nodes/2720 passed 属 P-059 O-3 结论，不改 P-058 验收）；规范指针 `spec/p058-exq1-overlay-engineering/`。
  5. **P-059 回溯摘要**：测试补齐（模拟数据/不变量与集成测试覆盖新模块），不升版本 3.19.0；I13~I20 8 条不变量 / 8 模块（`tests/invariants` 23 passed）、3 组 E2E（`tests/integration` 37 passed）、`verify_all` `TOOLS` 4→9 双 schema（`tests/test_verify_all.py` 10 passed）；CHECKLIST v1.3 accepted（46/46）；Step 10 独立只读审计 PASS_WITH_FIXES（0×P1/5×P2/12×P3，同基座降级声明）；全量 2738/36/0（1413.54 s）；O-3 已定位关闭（`ac8280e` 删 5 测）；规范指针 `spec/p059-test-coverage-new-modules/`。

**`CHANGELOG.md`**：

- 在 `# 开发日志 (Changelog)` 标题之后、`## v3.19.0 …` 之前插入（标题精确为）：
  `## 未发版 — P-059 观察项小清理批（P-060）(未发版/不升版本, 2026-12-16)`
  子节：`### 概览` / `### 变更`（O-1/O-2/O-5/O-4/台账 5 条 + 版本 3.19.0 未变 + 规范指针 `spec/p060-p059-observations-cleanup/`）/ `### 可见变化` / `### 历史批次指针回填（P-056~P-059）`（4 行：各 P 号 + 标题 + 版本状态/不升版本 + `spec/p05x-…/` 链接）。
- 在既有 `## v3.19.0` 段末尾（`## v3.18.3` 之前）追加 1 行：`- **规范指针**：`spec/p058-exq1-overlay-engineering/`（四文档见目录）。` 该段其余文字/读数零改动。
- 不修改 `v3.19.0` 以下任何既有段落（P-056/P-057/P-059 在 CHANGELOG 原无独立段，指针统一落在新「未发版」段的「历史批次指针回填」块，不改写历史版本段）。
- 文档核验（T060-3）：新 dev-log 文件存在且 front-matter 7 字段齐全；`CHANGELOG.md` 含新段标题、5 个 `spec/` 指针（p056~p060）且链接目录存在；`## v3.19.0` 既有内容除追加 1 行外 `git diff` 无删除行；不出现版本号变更。

### 3.5 台账小漂移（D5）

| 文件 | 位置 | 现状（精确） | 改为 |
|---|---|---|---|
| `docs/PROJECT_STATUS.md` | L157 | `（P-001 ~ P-055）` | `（P-001 ~ P-055，现行至 P-060）`（保留子串 `P-001 ~ P-055`） |
| `docs/PROJECT_STATUS.md` | L318 | `→ **P-018**（P3 远期）` | `✅ **P-018**（done，v3.18.0；`streaming.py` + T018 13 passed；不变量 I14）` |
| `docs/PROJECT_STATUS.md` | L320 | `[ ] **转 P-029**（P2 pending，独立入口 + 默认关）` | `✅ **P-029**（done，2026-12-08 commit `5877094`，不升版本；[spec/p029-reverse-causality-diagnostics/](../spec/p029-reverse-causality-diagnostics/)）` |
| `docs/PROJECT_STATUS.md` | L321 | `[ ] **转 P-030**（P3 pending，需独立立项；不接生产）` | `✅ **P-030**（done，2026-12-09；IPCA/贝叶斯收缩研究分支，DML 关闭、不接生产，不升版本 3.17.1；P-049 审计修复 done）` |
| `docs/SPEC_COMPLIANCE.md` | L23 | `P-001 ~ P-049` | `P-001 ~ P-060` |
| `docs/SPEC_COMPLIANCE.md` | L56 | `ADR-001 ~ ADR-058` | `ADR-001 ~ ADR-062` |
| `docs/SPEC_COMPLIANCE.md` | L57 | `P-001 ~ P-049` | `P-001 ~ P-060` |

守卫约束：`tests/test_p054_real_artifact_closure.py::test_legacy_leftovers_closed` L321 断言 `'P-001 ~ P-055' in status` 必须继续通过；其余台账行/表结构不动。

### 3.6 `tests/test_verify_all.py` 新增用例（T060-1，D6）

统一使用 `_write_raw(tmp_path, name, payload)` 显式构造含 `"artifacts": null` 的 payload（避免 `_report()` 的 `artifacts or []` 把 null 静默替换为 `[]` 导致测试空转）；文件顶部可增 `normalize_report = _MOD.normalize_report`。

| 用例 | 断言 |
|---|---|
| `test_t060_o1_normalize_artifacts_non_list` | `normalize_report` 对 legacy payload：`artifacts` 依次为 `None` / `"x"` / `{"a": 1}` / `3` → 返回 `artifacts == []` 且原 `payload["artifacts"]` 未被修改；缺失 `artifacts` 键 → 返回 `artifacts == []`；合法 list（如 `[{"path": "a.json", "sha256": "ab"*32}]` 与 `[]`）→ 原样返回 |
| `test_t060_o1_new_schemas_artifacts_null` | `normalize_report` 直测四分支（p058 / runtime / streaming equivalence / streaming gate）`artifacts: None` → `[]` 且入参保持 `None`；`collect` 端到端覆盖 p058/runtime/equivalence 三族且归一 `artifacts == []`；缺失 `artifacts` 键的 p05x schema 同样归一 `[]` |
| `test_t060_o1_main_legacy_null_no_crash` | 写 legacy `artifacts: null` 报告 → `main([...])` 返回 0（修复前此处 `TypeError` 红）；summary `overall == "pass"`，对应行 `status == "pass"`、`n_artifacts == 0`、`sha8 == []` |

既有 10 个用例（T390-36/37/38/41、T059-13 系列等）语义不改，必须全绿。

### 3.7 `tests/invariants/` 新文件与锚点（T060-2/T060-4，D2/D3）

- 新文件只被 pytest 收集（`test_*.py`，`tests/invariants` 包内），不注册不变量、不改 `tests/invariants/__init__.py`（包已导入 5 个目标模块为属性）。
- `tests/invariants/overlay.py` / `alignment.py` 仅按 §3.3 追加常量/辅助/断言，原断言与 `register(...)` 调用零改动；成功 detail 前缀保持一致（I13 末尾追加锚点说明）。
- 收集数：`tests/invariants` 23 → 28；`tests/test_verify_all.py` 10 → 13；`tests/integration` 37 不变；`tests/synthetic` 6 不变。

---

## 4. 验收测试矩阵（T060-1~8）

| ID | 内容 | 落点 |
|---|---|---|
| T060-1 | O-1 回归（§3.6，3 例，先红后绿；非 null 行为不变） | `tests/test_verify_all.py` |
| T060-2 | O-2 变异负例 ×5（§3.2/§3.7，首跑预期绿为守护性质；若暴露不敏感按 R-5 处置） | `tests/invariants/test_invariant_sensitivity.py`（新） |
| T060-3 | O-4 文档项（§3.4）：dev-log 新文件 5 条 + CHANGELOG 未发版段 + P-058 指针行 + 历史指针块；链接可达、v3.19.0 既有段落仅追加 1 行 | `docs/dev-log/DEV-LOG-2026-12-16.md`、`CHANGELOG.md` |
| T060-4 | O-5 锚点（§3.3）：I13 独立平均秩 + I16 3×2 手工常量；原断言全绿；锚点失败路径可定位 | `tests/invariants/overlay.py`、`tests/invariants/alignment.py` |
| T060-5 | 台账小漂移（§3.5）：7 处精确替换；`test_legacy_leftovers_closed` passed；守卫子串保留 | `docs/PROJECT_STATUS.md`、`docs/SPEC_COMPLIANCE.md` |
| T060-6 | `tests/test_verify_all.py` 全绿（13 passed）、`tests/invariants` 全绿（28 passed）且 `<5 s`（`--durations` 实测记录） | pytest |
| T060-7 | 定向守卫（P-054 台账/版本、P-058 版本与台账、P-059 覆盖）+ `tests/synthetic` 6 passed + `ruff check .` | pytest + ruff |
| T060-8 | 全量回归 0 新增失败（基线：P-059 2738 passed / 36 skipped / 0 failed）；保护面仅白名单（D7）；不升版本 3.19.0；锚点 `597979DC…`/缓存键 `v2.4.0-cache` 不变 | `pytest -q tests` + `git diff --name-only` + SHA256 |

---

## 5. 替代方案与否决

| 维度 | 采纳 | 被否决方案与理由（另见 RESEARCH §3/§2.1） |
|---|---|---|
| O-1 落点 | **A** `normalize_report` 统一窄归一 | **B** `main` 兜底：改动 1 行但 `collect()` 返回值仍可能为 `None`，其他调用方仍踩坑，归一点分散；**C** 不修：放任 `null` 非数组在遍历点崩溃，违背社区/规范锚点（C-4/C-5/C-6） |
| O-2 覆盖 | **A** 5 条全覆盖 | **B** 仅 I13/I14/I16：I18/I19 留缺口，不满足「断言敏感性验证」；**C** 不补：延续 P-059 正向守护现状 |
| O-3 处置 | **B** 本批 + 回溯 P-056~P-059 | **A** 仅本批：P-056~P-059 缺口需另设豁免；**C** 豁免：§6.4 悬空，历史批次无 `spec/` 指针 |
| O-5 处置 | **A** 独立锚点 + 保留性质断言 | **B** 仅登记：共模盲区零补强；**C** 独立实现完全替换：改动面大且丢失原快速性质守护，且 Knight & Leveson 表明独立实现仍非免疫 |
| 版本 | 保持 3.19.0 | 升 patch 3.19.1：本批无新能力/无生产行为变更（`verify_all.py` 为只读聚合脚本，属测试/文档清理），与 U-4=A 及 P-056~P-059 不升版本惯例一致 |

---

## 6. 实施顺序与回退点（Step 5 参考）

1. **先红（T060-1）**：在 `tests/test_verify_all.py` 增加 3 个 T060-1 用例 → 运行 `pytest -q tests/test_verify_all.py`，预期 O-1 相关红（`normalize_report` 返回 `artifacts=None` 断言失败 / `main` 抛 `TypeError`）；记录红读数。
2. **绿（O-1）**：改 `scripts/verify_all.py`（`_normalize_artifacts` + 4 路径替换）→ 定向复跑 `tests/test_verify_all.py` 预期 13 passed；既有无涉变更用例全绿。
3. **O-5 锚点**：改 `tests/invariants/overlay.py`（scipy 独立秩 helper + 断言）与 `tests/invariants/alignment.py`（手工常量 + `np.allclose` 断言）→ `pytest -q tests/invariants` 预期 23 passed（锚点首跑绿，属守护性质；若红按 R-6/设计核对或登记偏离）。
4. **O-2 变异负例**：新建 `tests/invariants/test_invariant_sensitivity.py`（5 例）→ `pytest -q tests/invariants` 预期 28 passed、`<5 s`；逐条确认（如首跑有红，按 R-5 补强不变量并记录）。
5. **O-4 文档 + D5 台账**：新建 dev-log、改 `CHANGELOG.md`、改 `PROJECT_STATUS.md` 3+1 处、`SPEC_COMPLIANCE.md` 3 处；运行 `test_legacy_leftovers_closed` 与 grep 核验；PROGRESS P-060 行同步（Step 9-10 再回填证据）。
6. **收口验证**：`ruff check .`；定向守卫（P-054/P-058/P-059）；`tests/synthetic`；`tests/integration`；全量 `pytest -q tests`；`git diff --name-only` 对照 D7 白名单；锚点 SHA256 与版本 pin 核验。

- **回退点**：`git checkout -- scripts/verify_all.py tests/test_verify_all.py tests/invariants/overlay.py tests/invariants/alignment.py CHANGELOG.md docs/PROJECT_STATUS.md docs/SPEC_COMPLIANCE.md docs/PROGRESS.md`；删除新文件 `tests/invariants/test_invariant_sensitivity.py`、`docs/dev-log/DEV-LOG-2026-12-16.md`、`spec/p060-p059-observations-cleanup/DESIGN.md`（及后续 IMPLEMENTATION/CHECKLIST）即可完全回到 P-059 基线 `d7b9c75`；零数据迁移、零生产改动、无缓存失效。
- **风险应对**：① 锚点/负例若导致 `tests/invariants` 超 `<5 s` 预算 → 缩子样本或复用缓存面板（`get_panel` 已缓存），记 CHECKLIST §6；② legacy 与非 null 行为差异若触发既有断言 → 按 D1 契约核对（应为 `[]` 仅对非 list 生效），记录偏离依据；③ `CHANGELOG` 未发版段被误读为已发布 → 标题固定含「未发版/不升版本」，不触碰版本号；④ 回溯摘要若与历史文档冲突 → 以各批 CHECKLIST/PROGRESS 读数为准并在 IMPLEMENTATION 登记。

---

## 7. 不变式与约束（INV）

| # | 不变式 | 验证方式 |
|---|---|---|
| INV-1 | 生产默认路径零变更：不改 `backtest/*`、`streaming.py`、`modules/`、`pipelines_v2.py`；版本 3.19.0；锚点 `597979DC…`、缓存键 `v2.4.0-cache` 不变 | `git diff --name-only` 白名单（D7）+ 版本守卫 + SHA256 |
| INV-2 | `normalize_report` 契约：已识别 payload 返回的 `artifacts` 恒为 `list`（非 list→`[]`，合法 list 原样保留）；不修改入参原 dict；未识别/畸形仍返回 `None`；`collect`/`merge_status`/`main`/`TOOLS`/summary/退出码零改动；非 null 行为逐位不变 | T060-1 3 例 + 既有 10 例全绿 |
| INV-3 | 不变量注册表 20 条与名称/顺序/kind/scenario 不变；`tests/invariants` 23→28 且 `<5 s`；5 条变异负例均 `(False, detail)` 含定位子串；基线与变异前正向 `ok is True` | `pytest -q tests/invariants --durations=10` |
| INV-4 | I13/I16 原同构性质断言与成功路径语义保留（I13 仅追加锚点/说明、I16 仅追加常量锚点）；锚点使用独立计算（scipy `rankdata` / 硬编码常量）而非复制生产公式；残余共模风险已披露 | T060-4 + 代码 diff 审查 |
| INV-5 | O-4 文档：dev-log 新文件 front-matter 齐全、5 条；CHANGELOG 新段标题含「未发版/不升版本」、5 个 `spec/` 指针可达、`v3.19.0` 既有段落仅追加 1 行；不升版本、不改历史批次读数 | `git diff CHANGELOG.md`（仅新增）+ 文档 grep |
| INV-6 | 台账守卫不破：`'P-001 ~ P-055' in status` 仍成立、`test_legacy_leftovers_closed` passed；SPEC_COMPLIANCE 范围与 `DECISIONS.md` 最高 ADR-062 / PROGRESS 最高 P-060 一致 | 定向守卫 + grep |
| INV-7 | 零新增依赖（`scipy` 既有）；测试不依赖 `E:\`；`tests/synthetic` 6 passed；`tests/integration` 37 passed 不变 | `pyproject.toml` diff 空 + 定向 pytest + grep `E:\` |
| INV-8 | `ruff check .` 通过；全量回归 0 新增失败（基线 2738/36/0） | ruff + 全量 pytest |

---

## 8. 未决项登记与决策矩阵

**未决项**：（无）——U-1~U-4 已在 RESEARCH v1.1 全部裁决（§4），本设计无 `[待定]` 条目；R-6 残余共模风险按「披露 + 保留性质断言」携带进 CHECKLIST 验收项。

**决策矩阵**：未启用——本批各项均为 Type-2（可逆、零生产、零数据迁移），按 `spec/templates/DESIGN_TEMPLATE.md` 不启动决策矩阵。

---

## 9. Step 4 复核记录（2026-12-16，同基座只读复核）

**复核口径**：同基座只读复核（依 `docs/SPEC_COMPLIANCE.md` §3 D-001，**不构成 RULE-5 异基座独立审计**）；对照 RESEARCH v1.1（U-1=A / U-2=A / U-3=B / U-4=A）与仓库源码逐一核对：`scripts/verify_all.py` 全文、`tests/test_verify_all.py` 全文、`tests/invariants/{overlay,streaming,alignment,tradability_inputs,tradability_loader,test_registry,__init__,registry}.py`、`backtest/{alignment,overlay,tradability_inputs}.py`、`docs/PROJECT_STATUS.md` L157/L305-324、`docs/SPEC_COMPLIANCE.md` L23/L56/L57、`CHANGELOG.md` 顶部与 P-056~P-059 出现处、`docs/dev-log/DEV-LOG-2026-11-20.md`、`pyproject.toml`（依赖/ruff）、`tests/test_p054_real_artifact_closure.py` L306-322。**结论：PASS_WITH_FIXES（0×P1 / 0×P2 / 3×P3，已全部处置）**。

| # | 级别 | 发现 | 证据 | 处置 |
|---|---|---|---|---|
| R4-1 | P3 | §3.1 legacy 分支把 `return dict(payload)` 换为 `_normalize_artifacts(...)` 后，原行内注释「内容原样」与新行为不符 | `scripts/verify_all.py` L47 | 已在该行表格注明同步改注释为「浅拷贝；artifacts 非 list 归一为 []」 |
| R4-2 | P3 | §3.2 I16 变异描述仅写「返回数组 `arr[1:] += 0.01`」，未写明包装需保留 `(returns, meta)` 二元组与 `.copy()` | `tests/invariants/alignment.py` L25（`r, _ = build_aligned_returns(...)`）；`backtest/alignment.py` L120-124 返回 `Tuple[np.ndarray, Dict]` | 已补全 I16 变异步骤为 `r, info = orig(...)` + `np.asarray(r, dtype=float).copy()` + 返回 `(arr, info)` |
| R4-3 | P3 | §3.2 未约束变异包装不得原地修改原返回值/缓存面板；若原地改可能污染后续用例（面板经 `get_panel` 缓存共享） | `tests/invariants/registry.py` L46-50（面板缓存） | 已在 §3.2 增补「返回新对象、不原地修改」约定；同时把 I14 变异由 `* 2.0` 改为 `+ 1.0`（对全零有限值也必然改变，避免弱变异） |

**已核对通过的关键点**：

- O-1：`normalize_report` 四类返回路径精确位置与现状一致（legacy L46-47、`_checks_from_payload` L35-38、runtime L67-72、streaming L76-81 / L89-94）；`main` L162/L164/L172 遍历/`len` 为崩溃点；`__all__` 含 `normalize_report`（L20）。
- O-2：5 个 patch 目标在 invariant 模块命名空间内均存在（`overlay.py` L6、`streaming.py` L6-7、`alignment.py` L5、`tradability_inputs.py` L7、`tradability_loader.py` L6-8）；各 `check_iN` 返回 `(bool, detail)` 且预期定位子串与实际 detail 格式一致（`row_sum_bad` L51、`first_diff` L33、`same_close first_diff` L32、`policy_defaulted` L74、`_take_codes first_diff` L35）；全 `tests/` 无断言绑定 `check_i13` 成功 detail 字符串（grep 实测）。
- O-5：探针核对 `build_aligned_returns(_ANCHOR_CLOSE, _ANCHOR_OPEN, "same_close")` 与 `compute_overnight_gap(...)` 对 `_ANCHOR_RET` / `_ANCHOR_GAP` 在 `rtol=0, atol=1e-12, equal_nan=True` 下均为 `True`（`[[nan,nan],[0.1,0],[0.1,-0.1]]`、`[[0.05,0.05],[0.09090909090909091,-0.125]]`）；`scipy.stats.rankdata(valid, method="average") / n` 与 `DataFrame.rank(axis=1, pct=True)` 在含 NaN 的 4×6 随机探针上逐位一致（`True`），且 `scipy>=1.7.0` 已在依赖（`pyproject.toml` L28）。
- O-4：`CHANGELOG.md` 中 P-056/P-057/P-059 无既有独立段（仅 P-058 段内 2 处提及 P-056/P-057，grep 实测）→ §3.4 将历史指针统一放入新「未发版」段的「历史批次指针回填」块，仅 P-058 追加 1 行内联指针；`docs/dev-log/DEV-LOG-2026-11-20.md` front-matter 字段形态一致；P-056~P-059 摘要读数与 PROGRESS/PROJECT_STATUS 各 P 行一致（P-056 2702/36/0、P-057 2713/36/0、P-058 2725/36/0→2761 nodes、P-059 2738/36/0 / 46/46 / 0P1·5P2·12P3）。
- D5 台账：`PROJECT_STATUS.md` L157 子串、L318/L320/L321 原文与 `SPEC_COMPLIANCE.md` L23/L56/L57 原文精确匹配；`DECISIONS.md` 最高 ADR-062（L65）、PROGRESS 最高 P-060（L82）；`spec/p029-reverse-causality-diagnostics/` 目录存在；T054-13 仅断言子串 `'P-001 ~ P-055' in status`（L321），替换后仍满足。
- 测试落点：`tests/test_verify_all.py` 已有 `_write_raw`（L107）可用，`_report()` 用 `artifacts or []`（L23）会把 null 变 `[]` → §3.6 明确用 `_write_raw` 显式构造；`tests/invariants/__init__.py` 已导入 5 个目标子模块为包属性；`pyproject.toml` ruff 选择集不含 import-order 规则，`from scipy.stats import rankdata` 不触发新增 lint 违规（F401 因实际使用不触发）。

**Step 4 幻觉抑制核验**：所有设计决策可追溯到 RESEARCH（D1→U-1/§2.1.1、D2→U-2、D3→U-4/§2.1.2、D4→U-3、D5→F-6）；无未经验证的假设（外部锚点已建 F4 表，内部事实均为 E1 行号/探针）；替代方案 ≥2 且逐项否决（§5）；职责边界清晰（§1 非目标，不吞并生产/历史读数改写）；无归因扭曲（Knight & Leveson 1986 明确保留 R-6 残余风险，未把「独立锚点」夸大为「彻底消除」）。

---

## 10. 变更记录

| 版本 | 日期 | 变更 |
|---|---|---|
| 1.0 | 2026-12-16 | Step 3 初稿：D1~D7、O-1 归一契约、O-2 5 条变异负例表、O-5 独立锚点（I13/I16）、O-4 dev-log/CHANGELOG 方案、D5 台账精确替换表、T060-1~8、INV-1~INV-8、实施顺序与回退点；状态 draft |
| 1.1 | 2026-12-16 | Step 4 复核回填：PASS_WITH_FIXES（0×P1/0×P2/3×P3 已处置，R4-1~R4-3）；补 legacy 注释同步、I16 变异返回形态、变异包装不原地修改约定与 I14 更强变异 `+ 1.0`；补核对通过清单与幻觉抑制核验；状态 verified |
