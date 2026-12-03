# P-031 Claude 评审遗留收口（DESIGN，T2）

---
id: p031-review-closure-DESIGN
type: design
version: 1.0
status: verified
date: 2026-12-01
depends: [p028-eiv-applicability-audit-SESSION]
upstream: null
---

> **范围**：只做评审 4.3（AET 死路径）、4.4（OOS 中性化 NaN）、4.5（文档漂移）三项，不做 3.5/3.6 的能力扩展，不动 4.6 的学术归属（另批）。

## §1 事实核对（F-1~F-6）

| # | 事实 | 证据 |
|---|------|------|
| F-1 | `check_endogeneity` / orchestrator 的 S2/S4 调用 AET 时不传 `nested_controls` | `diagnostic_orchestrator.py` L104/L152；`pipelines_v2.py` L1814 起签名无该参数 |
| F-2 | 无 `nested_controls` 时 AET 返回 `selection_ratio=NaN, threat_tau=0.5` | `aet_checker.py` L43-L46 |
| F-3 | 权重 0.4/0.3：默认 `methods=['oster_delta','aet']` 下 AET 以 3/7 权重把 τ 拉向 0.5；`controls=None` 时 Oster τ=0 → τ=0.214 | `threat_assessor.py` L34-L39；P-027 Stage 1 §6 |
| F-4 | `nested_controls` 约定为 `[M0, M1, M2]` 三列索引列表；当前 `[1]/[2]` 跳过 `[0]` 且无嵌套校验 | `aet_checker.py` L49/L58；`test_E3_T08` 使用 `[[], [0], [0,1]]` |
| F-5 | transform 对 fit 未见日期 `continue` → 该行保持 NaN；`_fitted_industry_data` 已在 fit 绑定 | `adapters.py` L987-L989、L884 |
| F-6 | 三处文档与实现不一致：factor_health L737/L1108（0.5σ/1σ）、`StaticFactorPipeline` L696 顺序、`StateConditionedAnalyzer` L10-L13 未实现的 L2/L3 | 见各文件 |

## §2 决策

| # | 决策 | 内容 |
|---|---|---|
| D1 | AET 可估计契约 | `fit` 增 `self._estimable`；仅当 `controls` 与 `nested_controls` 均提供且满足 `len==3`、`0<len(M1)<=len(M2)`、索引在界内时估计，否则 `estimable=False`（保留 `threat_tau=0.5` 供直接调用向后兼容） |
| D2 | 显式透传 | `check_endogeneity(..., aet_nested_controls=None)` → orchestrator S2/S4 → `_aet.fit(..., nested_controls=...)`；不自动臆造嵌套层级 |
| D3 | 不可估计即退出融合 | `assess()` 跳过 `estimable=False` 的分量并按剩余权重重归一化；输出 `component_estimable` / `excluded_methods` / `effective_weights`（实际参与融合） |
| D4 | OOS dummies 现算 | transform 未见日期时用 `_fitted_industry_data` 现算 dummies（`industry_marketcap` 且市值可用时追加市值列），与 fit 日期同口径；失败仍 warn + 保持 NaN |
| D5 | 文档对齐 | 三处文档改为与实现一致；不改代码行为 |

## §3 不变式

- **INV-1**：AET 可估计时（显式嵌套）行为与现状逐位一致。
- **INV-2**：不可估计方法不进入分子/分母；`effective_weights` 之和为 1（非空）。
- **INV-3**：E3/E5 默认仍关闭；开启且无 `controls/nested_controls` 时 τ 不含伪造 0.5（由 0.214 → Oster-only）。
- **INV-4**：OOS 日期输出与「把该日期纳入 fit」的结果一致（同 dummies/同 mcap 口径）。
- **INV-5**：已缓存日期的中性化结果零变更。
- **INV-6**：零新增运行时依赖；包版本 patch。

## §4 测试矩阵

| 用例 | 断言 |
|---|---|
| P31-1 | 默认 pipeline（无 controls）→ `aet.estimable=False`、`excluded_methods=['aet']`、`effective_weights={'oster_delta':1.0}`、`final τ == oster τ` |
| P31-2 | 传 `controls + aet_nested_controls=[[],[0],[0,1]]` → `aet.estimable=True`、权重 4/7+3/7、τ ∈ [0,1] |
| P31-3 | 非法嵌套（M1⊄M2 / 层级数≠3 / 索引越界）→ `ValueError` |
| P31-4 | 无 `controls` 但传 `nested_controls` → 不可估计（不报错） |
| P31-5 | OOS：fit 3 日、transform 4 日 → 第 4 日 common 列非 NaN，且与「fit 4 日后 transform」逐位一致 |
| P31-6 | 已缓存日期结果不变（fit_transform 5 日与旧路径同值，用同 dummies 手算对照） |

## §5 回退

还原 `aet_checker.py` / `diagnostic_orchestrator.py` / `threat_assessor.py` / `pipelines_v2.py` / `adapters.py` / 测试与文档；版本回 3.11.2。无数据迁移。
