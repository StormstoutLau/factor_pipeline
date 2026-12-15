# 设计：ρ_step 数据完整性（U-14，P-051）

---
id: p051-rho-step-integrity-DESIGN
type: design
version: 1.2
status: draft
date: 2026-12-15
depends: [p051-rho-step-integrity-RESEARCH]
upstream: null
---

> **Feature**：修复消融诊断 `ρ_step` 的三类完整性问题——键映射、轴向、不可测表达；并给出正交化的反事实测量口径。生产 `fit/transform` 数值路径零变更。
> **基于调研**：[RESEARCH.md](./RESEARCH.md) **v1.0**（F-1~F-12 / D-1~D-5 / S1~S9 外部来源）
> **档位**：T1（Layer-1：`backtest/ablation_runner.py` + `tests/`）
> **版本**：3.18.0 → **3.18.1**（patch）
> **裁决输入**：U-1 NaN 保留键、U-2 逐日截面、U-3 反事实重跑、U-4 patch（用户 2026-12-15 确认，依据 RESEARCH §7.1）

---

## 1. 目标与非目标

**目标**

1. `unified/static` 臂 5 个模块的 ρ_step 在中间数据存在时**不再恒为 1.0**。
2. ρ_step 口径改为**逐日截面**秩相关（与 Alphalens/Qlib/学术定义一致）。
3. 「不可测」显式表达为 `NaN`，不再以 `1.0` 冒充；报告按既有 `_fmt` 显示 `N/A`。
4. 正交化（`post_transform_hooks`）在有 hook 时以**反事实重跑**取得前值；无 hook 时 1.0（恒等）。
5. 键集合与报告列不变；生产数值路径零影响。

**非目标**

- 不改 `pipelines_v2.py` 的中间数据写入语义（P-018 冻结）。
- 不改 `compute_rho_step` 的公开名称/签名。
- 不做多因子加权（仍以首个因子为代表；登记为 U-5 既有局限）。
- 不新增 `rho_step_status` 等并行键（U-1 裁决）。
- 不改 CUSUM/其他诊断。

---

## 2. 关键决策

| # | 决策 | 依据 |
|---|---|---|
| **D1** | 建立「逻辑模块 → (before_key, after_key)」三型映射（static / dynamic / mixed），缺失即 NaN | RESEARCH F-2~F-6 |
| **D2** | `compute_rho_step` 改逐日截面：按 index（日期）逐行计算 Spearman，再对日期取均；无效日跳过，全无效 → NaN | RESEARCH F-8、S2/S4/S5/S6 |
| **D3** | 删除全部静默回落（见 §3.5 站点表）：缺键 / None / 计算 NaN / 异常 → `NaN`；中间数据采集异常与 `except: pass` 改为 `logger.warning` | RESEARCH F-7、S1/S2/S3；Step 4 复核 A-P2-1 |
| **D4** | orthogonalizer：无 hook → 1.0；有 hook → 诊断侧临时清空 hooks 重跑 `transform` 取前值；重跑失败 → NaN | RESEARCH F-10、S7/S8 |
| **D5** | 版本 patch 3.18.1（11 pin + 4 守卫同步） | U-4 |

---

## 3. 接口与数据契约

### 3.1 键映射表（D1）

| 逻辑模块 | static（steps 名） | dynamic | mixed |
|---|---|---|---|
| `imputer` | `original` → `imputer` | `original` → `imputation` | `original` → `imputation` |
| `winsorizer` | `imputer` → `outlier` | **NaN**（无独立缩尾阶段） | `imputation` → `outlier` |
| `neutralizer` | `outlier` → `neutralize` | **NaN**（中性化并入 decoupler） | `outlier` → `neutralize` |
| `scaler` | `transform`（若 `garch_whiten` 存在则用它）→ `standardize` | `decoupling` → `final_before_hooks` | `transform` → `final_before_hooks` |
| `orthogonalizer` | 见 D4 | 见 D4 | 见 D4 |
| `decoupler`（dynamic 追加） | — | `imputation` → `decoupling` | — |

- `original` = 传入的原始因子面板；`final_before_hooks` = 关闭 hooks 的 transform 输出（D4）；无 hooks 时等于 `processed_data`。
- **mixed 可达性**：生产 `fit` 的 `pipe_type` 仅 `static`/`dynamic`（`pipelines_v2.py#L1250`），mixed 仅手工实例可测——表中第三列仅用于手工构造的回归用例（T051-9）。
- **未知 pipe_type**：映射缺失 → 该管线全部模块 NaN（不猜测）。
- 模块被 `enabled=False` 关闭时中间键仍写入（恒等），ρ 自然为 1.0——**不特殊处理**。
- `keep_intermediate=False`（P-018 流式口径）时中间字典为空 → 全部 NaN（不伪 1.0）；`decoupler` 键按 `pipe_type=='dynamic'` 追加并写 NaN（不再因缺 `decoupling` 而丢键）。

### 3.2 `compute_rho_step`（D2）

```python
def compute_rho_step(factor_before: pd.DataFrame, factor_after: pd.DataFrame) -> float:
    """按日期逐行（截面）计算 Spearman，再对有效日期取均值；无有效日期 → NaN。"""
```

- 对齐：`index` / `columns` 取交集，保持 `before` 顺序。
- 每行：`dropna` 后有效股票 < 3 → 跳过该日；`spearmanr` 返回 NaN 也跳过。
- 返回 `float(np.mean(rhos))`；`rhos` 为空 → `float('nan')`。
- **口径变更**：原实现按列（股票）做时序相关；新实现按行（日期）做截面相关。所有 ρ_step 读数将变化（登记于 CHECKLIST）。

### 3.3 `_collect_rho_steps`（D1/D3/D4）

签名扩展（可选参数，保持向后兼容）：

```python
def _collect_rho_steps(self, pipeline, original_data, processed_data,
                       pre_hook_data: Optional[Dict[str, pd.DataFrame]] = None) -> Dict[str, float]:
```

- 中间数据收集改为 `name -> (pipe_type, dict)`，用 `pipe_type` 选映射表（不再靠键名猜）。
- 每一步：取映射的 before/after；任一缺失 → `NaN`。
- B0 分支保持 `{step: 1.0}`（恒等语义）。
- `decoupler` 仍仅在中间数据含 `decoupling` 时追加（键集合契约不变）。
- 异常：`logger.warning` 后写 `NaN`（不吞成 1.0）。

### 3.4 正交化反事实（D4）

- `_run_pipeline`：`processed_data = pipeline.transform(factor_data)` 之后，若 `pipeline.post_transform_hooks` 非空：
  1. 保存 hooks，临时置空；
  2. `pre_hook_data = pipeline.transform(factor_data)`；
  3. `finally` 恢复 hooks；
  4. 失败 → `pre_hook_data = None` + warning。
- **已知副作用**：反事实 `transform` 会再次执行 L1384-L1390 的中间数据提升（同名键幂等覆盖，内容不变）；每因子整链重算一次（ablation 专属，仅 hooks 非空时 2×）。
- `_collect_rho_steps` 的 `orthogonalizer`：
  - hooks 为空 → 1.0；
  - `pre_hook_data` 可用且首因子键存在 → `compute_rho_step(pre_hook[first], processed[first])`；
  - 否则（重跑失败/首因子被跳过）→ NaN。
- 生产路径不调用 `_run_pipeline`，零成本。

### 3.5 静默回落站点清单（D3）

| 站点 | 现行为 | 改为 |
|---|---|---|
| 中间数据采集 `except Exception: pass`（L739-L743） | 静默丢键 | `logger.warning` + 该因子标记缺失 |
| imputer after 缺键回退 before（L757） | 自比 → 1.0 | NaN |
| winsorizer before/after 缺键（L759-L760） | 回退 → 自比/Nones | NaN |
| scaler before/after 缺键（L762-L763） | 回退 → 自比 | NaN |
| neutralizer before/after 缺键（L765-L766） | 回退 → None | NaN |
| orthogonalizer before 缺键（L771） | 回退 → None | 见 §3.4 |
| decoupler before/after 缺键（L776-L777） | 回退 → None | NaN（键仍保留） |
| 未知 step（L779） | 1.0 | NaN |
| 计算返回 NaN（L784） | 1.0 | NaN |
| before/after 为 None（L786） | 1.0 | NaN |
| `except Exception`（L787-L788） | 1.0 | NaN + warning |

### 3.6 实测读数（决定 INV-3 修订）

同一合成面板（24×20、2 因子、3% 缺失、3 行业）下 `run_single(B3)` 的实测值：

| 模块 | 旧实现 | 新实现 | 说明 |
|---|---|---|---|
| `imputer` | 1.0（键 `imputation` 不存在 → 回落） | **1.0** | 插补只改缺失单元；`before` 为 NaN 的股票在两侧均被剔除，观测值秩不变 |
| `winsorizer` | 1.0（`before` 缺 `imputation` → 回落） | **1.0** | 缩尾/裁剪是截面**单调**映射，秩不变 |
| `scaler` | 1.0（`after` 缺 `standardization` → 自比 `outlier`） | **1.0** | `rank` 变换 + z-score 逐行单调，秩不变 |
| `neutralizer` | 1.0（`standardization`/`neutralization` 均缺 → 回落） | **0.921** | 行业中性化真实改变截面排序 |
| `orthogonalizer` | 1.0（`neutralization` 缺 → 回落） | **1.0** | 默认 `enabled=False` → 无 hook，恒等 |
| `orthogonalizer`（`enabled=True`） | 1.0 | **0.99998** | 近似独立的因子间对称正交化，秩几近不变 |

结论：`imputer/winsorizer/scaler` 的 1.0 是**真实测量结果**（三步均为截面单调算子），不是回落；`neutralizer` 的 0.921 是本批修复的可见读数变化。故 INV-3 不以「≥3 个 <1」为判据，而以「5 键非 NaN + neutralizer<1」为判据，另由 T051-5/8/9（合成秩反转）证明每条映射取到正确键对。

---

## 4. 不变式（INV）

| # | 判据 |
|---|---|
| INV-1 | `rho_step` 键集合不变：unified/B0 = 5 键；dynamic/decoupling 存在时 = 6 键 |
| INV-2 | B0 五键仍全部 = 1.0 |
| INV-3 | unified/static 中间数据存在时，**5 键全部非 NaN**（映射全部命中，缺一即红），且 `neutralizer` 为有限值 `<1`；`imputer/winsorizer/scaler` 读 `1.0` 属**正确测量**（插补只改缺失单元、缩尾与 z-score 为截面单调），不得据此判映射失效；**不得以全 1.0（伪造）或全 NaN（无测量）冒充**（v1.2 修订，实测见 §3.6） |
| INV-4 | 缺键 / None / 异常一律 NaN；代码中不再存在「缺失 → 1.0」分支 |
| INV-5 | 轴向：构造「某日秩反转」面板 → 该日 ρ≈−1；逐日平均后仍显著 < 0 |
| INV-6 | 正交化：无 hook → 1.0；有 hook → 与前值比较（秩反转 mock → <0.5）；重跑失败 → NaN |
| INV-7 | 生产路径零影响：`fit/transform` 数值与调用次数不变（hooks 为空时）；`rho_step` 不进生产 |
| INV-8 | 报告：NaN → `N/A`；不新增键；报告列集合不变。**无 JSON 落盘入口**（`scripts/run_ablation.py` 仅写 IC/贡献表，不含 rho_step）；若未来落盘，按 RFC 8259 将 NaN 转 `null` |
| INV-9 | 可回退：回滚单文件 + 测试即可复原；无数据迁移、无缓存键变更 |

---

## 5. 用例（T051）

| ID | 用例 | 断言 |
|---|---|---|
| T051-1 | 轴向：逐日截面 | `dates × stocks`，某日秩反转 → 该日 ρ≈−1；恒等 =1 |
| T051-2 | 轴向：单调变换 | 逐日单调（z-score）→ ρ≈1 |
| T051-3 | 轴向：部分重排 | 每行交换少量股票 → 0<ρ<1 |
| T051-4 | 轴向：NaN 跳过 | 少量 NaN 不影响结果；仍非 NaN |
| T051-5 | static 键映射 | mock 中间键 `imputer/outlier/neutralize/transform/standardize` → 5 步均非 NaN |
| T051-6 | 缺键 → NaN | 中间字典缺键 → 对应模块 NaN（非 1.0） |
| T051-7 | 异常 → NaN | `compute_rho_step` 抛异常 → NaN + warning |
| T051-8 | dynamic 映射 | `imputation/decoupling` → imputer/decoupler 有效；winsorizer/neutralizer = NaN |
| T051-9 | mixed 映射 | `imputation/outlier/neutralize/transform` → 前三步可测；scaler 用 final |
| T051-10 | 正交化 | 无 hook → 1.0；有 hook（mock 秩反转）→ <0.5；重跑异常 → NaN |
| T051-11 | 报告渲染 | NaN → `N/A`；列集合不变 |
| T051-12 | 端到端 static | `run_single(B3)`：5 键**全部非 NaN**、`neutralizer` 有限且 `<1`、`orthogonalizer`=1.0（默认无 hook）；`run_single(B0)`：5 键全 1.0；真实 `StaticFactorPipeline` 中间键 ⊇ 映射键 |
| T051-13 | 版本守卫 | 3.18.1 与 11 pin + 4 守卫一致 |
| T051-14 | dynamic 缺中间数据 | `keep_intermediate=False` 等场景 → 仍保留 `decoupler` 键且值为 NaN |
| T051-15 | 未知 pipe_type | 手工注入 `{'unknown': pipe}` → 全部模块 NaN |
| T051-16 | 旧单测迁移 | `TestRhoStep`（L505-L566）改用 `dates × stocks`；恒等/单调/部分重排/NaN 四类断言在新口径下成立 |

---

## 6. 版本与文档

- 3.18.0 → **3.18.1**：`pyproject.toml` / `__init__.py` / `config_v2.py` / `reporting.py` / 守卫测试。
- `CHANGELOG.md` 新增 v3.18.1 段；`README.md` 版本块补一句（诊断口径变更）。
- 不改缓存键（`v2.4.0-cache`）、不改 `CODE_VERSION`。

---

## 7. 回退

- 代码：`git checkout -- backtest/ablation_runner.py tests/test_backtest/test_ablation_runner.py`；删除 `tests/test_p051_rho_step_integrity.py`。
- 版本锚点 3.18.1 → 3.18.0（11 pin + 4 守卫）：`pyproject.toml` / `__init__.py` / `config_v2.py` / `reporting.py` / `README.md` / `CHANGELOG.md` / `tests/test_fix3_version_unification.py` / `tests/test_backtest/verify_fix3_manual.py` / `tests/test_p042a_types_config_cleanup.py` / `tests/test_p042b_ci_adapters.py` / `tests/test_p042c_static_gate_tightening.py` / `tests/test_p042d_ruff_wide_rules.py`。
- 无数据迁移、无缓存失效。

---

## 8. 风险与局限

| # | 风险 | 处置 |
|---|---|---|
| R-1 | ρ_step 读数全变（轴向 + 键映射） | 预注册：本批报告只作诊断，不改任何对外结论；CHANGELOG 明示 |
| R-2 | 正交化反事实多一次 transform | 仅 hooks 非空时；失败 → NaN，不阻断 |
| R-3 | 首因子代表多因子（U-5） | 本批不改；DESIGN/报告注明「单因子代表」 |
| R-4 | `keep_intermediate=False` 下全 NaN | 预期行为（P-018 诊断边界）；NaN 显示 N/A |
| R-5 | 旧 P1-8 用例与 `TestRhoStep`（L505-L566）需改写 | 属预期（虚构键 + 转置数据）；T051-16 承接迁移 |
| R-6 | 单调模块（imputer/winsorizer/scaler）读数恒 1.0，易被误判为「修复无效」 | §3.6 实测 + T051-5/8/9 秩反转用例证明映射生效；CHECKLIST 登记前后读数对照 |

---

## 9. 变更记录

| 版本 | 日期 | 变更 |
|---|---|---|
| 1.0 | 2026-12-15 | Step 3-4 初稿：D1-D5、INV-1~9、T051-1~13；U-1~U-4 按调研结论裁决 |
| 1.1 | 2026-12-15 | **Step 4 独立只读复核 PASS_WITH_FIXES（0×P1 / 4×P2 / 4×P3）处置**：A-P2-1 补 §3.5 静默站点表（含 L760 自比与 L739-L743 采集静默）；A-P2-2 明确 `TestRhoStep` 一并迁移；A-P2-3 INV-3 改「≥3 模块有限且 <1，不得以全 NaN 冒充」；A-P2-4 mixed 标注仅手工可测 + 未知 pipe_type→NaN；A-P3-1 INV-8 删「序列化」并注明无 JSON 入口；A-P3-2 补反事实副作用与首因子缺失→NaN；A-P3-3 dynamic 缺中间数据保留 `decoupler`=NaN；A-P3-4 回退清单补 11 pin + 4 守卫 |
| 1.2 | 2026-12-15 | **Step 9 TDD 实测反馈**：新增 §3.6 实测读数表；INV-3 由「≥3 个 <1」改为「5 键非 NaN + neutralizer<1」（imputer/winsorizer/scaler 为截面单调算子，1.0 属正确测量）；T051-12 同步；新增 R-6 |
