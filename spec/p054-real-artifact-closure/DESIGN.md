# 设计：真实工件闭环 + UTR 兼容收口（P-054）

---
id: p054-real-artifact-closure-DESIGN
type: design
version: 1.5
status: verified
date: 2026-12-15
depends: [p054-real-artifact-closure-RESEARCH]
upstream: [p053-ablation-artifact-repro-CHECKLIST]
---

> **基于调研**：[RESEARCH.md](./RESEARCH.md) **v1.1 verified**（F-1~F-11 / U-1=A / U-2=A / U-3=A / U-4=A）
> **档位**：T1（`scripts/` + `tests/` + 工件/文档）；**版本**：不升（3.18.2）
> **约束**：不改 `backtest/` 与 `factor_pipeline/` 生产代码；不改数据文件与 `convert_legacy_pickles.py`；零新增依赖

---

## 1. 目标与非目标

**目标**

1. `scripts/run_ablation_real.py` 优先消费 `_converted/price_volume_factors/UTR_turnover.parquet`；不存在时回退 P-053 的 `_load_pickle_checked` 原 pkl（保留 exit 2 与可操作指引）。
2. 用转换 parquet 重跑真实消融脚本，更新 tracked `notebooks/ablation_real_results.json`（`rho_step_by_config`、`NaN→null`、无 `NaN` 字面量）；不跟踪 `notebooks/ablation_real_report.md`。
3. `scripts/verify_layer3_real.py` / `scripts/test_more_factors.py` 同构兼容读取；`p030_ipca_bayes_research.py` 已验证 `_converted` 默认 + parquet 优先，零改动。
4. 关闭 P-052 L-6 与 P-053 L-1/L-2/L-3/L-5；P-053 T053-9 同步更新；docstring 参数与收尾打印收口。

**非目标**

- 不切换 `UTR_turnover_new` / `construction_factors` / `financial_factors` 读取；不修改 `convert_legacy_pickles.py`。
- 不改生产 `backtest/` / `factor_pipeline/`；不改数据源文件；不改版本/缓存键；不新增依赖。
- 不跟踪 `notebooks/ablation_real_report.md`；不保留 P-053 L-4 的 `python -m scripts` 方案。

---

## 2. 关键决策

| # | 决策 | 依据 |
|---|---|---|
| **D1** | `run_ablation_real.py` 新增 `CONVERTED_ROOT`、`_load_parquet_checked(path,label)`、`_load_turnover_source(converted_root=CONVERTED_ROOT, data_root=DATA_ROOT)`；helper 内 parquet 存在则 `_load_parquet_checked`，不存在则保留字面量 `turnover_raw = _load_pickle_checked(...)` 回退原 pkl；`load_real_data` 调用 `turnover_raw = _load_turnover_source()` | RESEARCH F-2/F-3/F-5/F-10/F-8、U-1=A |
| **D2** | `run_ablation_real.py` docstring：数据源注明 `_converted` parquet 优先 + 原 pkl 回退；参数改 252 交易日 / Top100（与常量一致）；收尾 `Saved:` 打印使用 `out_dir` 拼接，不硬编码 `notebooks/` | RESEARCH F-5、P-053 L-3/L-5 |
| **D3** | `verify_layer3_real.py` 补齐双路径 sys.path bootstrap（`_PROJECT_ROOT`/`_REPO_PARENT`），新增 `CONVERTED_ROOT` 与 `load_turnover(converted_root=CONVERTED_ROOT, data_root=DATA_ROOT)`（parquet 优先 + pkl 回退，缺失/不可读 exit 2 与文案固定）；顶层执行代码收进 `main()` + `if __name__ == '__main__': main()`，便于 importlib 测试且脚本行为等价 | RESEARCH F-6/F-9、U-4=A |
| **D4** | `test_more_factors.py` 补齐双路径 sys.path bootstrap，新增 `CONVERTED_ROOT` 与 `load_turnover`（与 §3.2 同口径/同文案）；`build_factors` 改调 `load_turnover()`；保留 `__main__` 入口 | RESEARCH F-6/F-9、U-4=A |
| **D5** | `p030_ipca_bayes_research.py` 零改动（默认 `--factor-root=_converted`，`_load_factor` 已 `.parquet` 优先）；仅在文档/测试守护中记录 | RESEARCH F-4/F-1、U-4=A |
| **D6** | 重跑 `python scripts/run_ablation_real.py`，更新 tracked JSON；不跟踪报告 md（验证后移除；Step 9 实测因既有 `AblationRunner.generate_report()` 签名不匹配被跳过，md 未生成且 untracked）；关闭前实测 JSON 契约（严格解析、顶层键集精确、`rho_step_by_config` 非空结构、无 `NaN`、空值 null 实例化）；不预设 null 数量 | RESEARCH F-7/F-11、U-2=A、Step 2 P2-1、Step 4 P2-4、Step 9 实测 |
| **D7** | 不升版本（3.18.2）；同步 P-052 CHECKLIST L-6（已关闭 + §9 记录）、P-053 CHECKLIST L-1/L-2/L-3/L-5（已关闭 + §8 记录）、PROGRESS/PROJECT_STATUS；T053-9 保留 L-3 断言并改为断言 L-6 已关闭（行前缀保持 `| L-6 |`） | U-3=A、RESEARCH F-1/F-8、Step 2 P1-1、Step 4 P3-3、Step 9 实测 |

**已否决**

| 方案 | 否决理由 |
|---|---|
| 仅改报错指引、不消费 `_converted` | L-6/L-1 无法闭环；真实工件停留旧 schema |
| 脚本内重现 Unpickler shim | 与既有 `convert_legacy_pickles.py` 重复；P-053 已否决脚本内 shim |
| 新增 `--turnover-path` / 环境变量 | 默认不可复现；配置面无消费者（沿用 P-053 方案 C） |
| 直接修改 `convert_legacy_pickles.py` 输出位置覆盖原 pkl | 改动数据侧/工具；U-1=A 取 parquet 优先即可，保留源数据不动 |

---

## 3. 接口与行为契约

### 3.1 `run_ablation_real.py`（D1/D2）

```python
CONVERTED_ROOT = os.path.join(DATA_ROOT, '_converted')


def _load_parquet_checked(path: str, label: str):
    """读取 parquet；缺失/不可读时给出可操作指引并以 exit 2 终止，不静默降级。"""
    if not os.path.exists(path):
        print(f"[ERROR] {label} 不存在: {path}")
        print("        处理: 可先运行 python scripts/convert_legacy_pickles.py 生成 _converted 副本；"
              "本脚本不会跳过该因子。")
        sys.exit(2)
    try:
        return pd.read_parquet(path)
    except Exception as exc:
        print(f"[ERROR] {label} 读取失败: {path}")
        print(f"        异常: {type(exc).__name__}: {exc}")
        print("        处理: 可运行 python scripts/convert_legacy_pickles.py --force 重新生成 _converted parquet；"
              "本脚本不会静默跳过 turnover 因子。")
        sys.exit(2)


def _load_turnover_source(converted_root: str = CONVERTED_ROOT,
                          data_root: str = DATA_ROOT):
    """优先读取 _converted parquet；不存在时回退 P-053 的 pkl 检查读取。"""
    parquet_path = os.path.join(converted_root, 'price_volume_factors',
                               'UTR_turnover.parquet')
    if os.path.exists(parquet_path):
        return _load_parquet_checked(parquet_path, "换手率数据")
    turnover_raw = _load_pickle_checked(
        os.path.join(data_root, 'price_volume_factors', 'UTR_turnover.pkl'),
        "换手率数据",
    )
    return turnover_raw
```

- `load_real_data` 的 turnover 调用点改为 `turnover_raw = _load_turnover_source()`（替换原 4 行 `_load_pickle_checked(...)` 调用）。
- 保留 `turnover_raw = _load_pickle_checked(` 字面量在 helper 内（T053-5 源码断言不回归）；`out_dir = _OUT_DIR`（T053-7）不动。
- 常量/函数顺序：`DATA_ROOT`（当前 L40）→ `CONVERTED_ROOT`（当前 L41）→ `N_PERIODS`/`TOP_N`/`SEED`/`_OUT_DIR` → helper；默认参数在 import 时求值，测试必须显式传入临时 `converted_root`/`data_root`，不依赖 monkeypatch 常量（Step 4 P3-4）。
- parquet 存在但不可读 → `_load_parquet_checked` exit 2，**不**静默回退原 pkl；parquet 不存在 → 原 `_load_pickle_checked` 行为与文案保持。
- docstring 数据源（当前 L9-L10）改为「`_converted/.../UTR_turnover.parquet`（优先）+ 原 `.pkl`（回退）」；参数行（当前 L18）改为「252 个交易日 (~1年), Top100 市值股票」。
- 收尾打印（单行，便于源码断言）：`print(f"\nSaved: {os.path.join(out_dir, 'ablation_real_results.json')} + {os.path.join(out_dir, 'ablation_real_report.md')}")`（与 `out_dir` 绑定，无硬编码 `notebooks/`）。

### 3.2 `verify_layer3_real.py`（D3）

- 路径 bootstrap 与 `run_ablation_real.py`（当前 L27-L32）对齐：`_HERE` / `_PROJECT_ROOT` / `_REPO_PARENT` 去重插入，保证干净环境（无 `PYTHONPATH`、任意 cwd）可 import `factor_pipeline`（Step 4 P2-1）。
- 新增 `CONVERTED_ROOT = os.path.join(DATA_ROOT, "_converted")` 与 `load_turnover(converted_root=CONVERTED_ROOT, data_root=DATA_ROOT)`：
  - parquet 存在：`pd.read_parquet`；异常打印 `[ERROR] 换手率数据 读取失败: {parquet_path}` + `异常: ...` + `处理: 可运行 python scripts/convert_legacy_pickles.py --force 重新生成 _converted parquet；本脚本不会静默跳过 turnover 因子。` + `sys.exit(2)`（不静默回退 pkl）；
  - parquet 不存在：pkl 不存在 → `[ERROR] 换手率数据 不存在: {pkl_path}` + `处理: 请确认数据目录与文件名；本脚本不会跳过该因子。` + `sys.exit(2)`；pkl 读取异常 → 与 `run_ablation_real._load_pickle_checked` 同口径文案（含「读取失败」「若该 pickle 由更高版本 pandas 写出（疑似 pandas>=3）」「当前 pandas {pd.__version__}」「python scripts/convert_legacy_pickles.py」「不会静默跳过」）+ `sys.exit(2)`。
- 原顶层执行代码（loading/factors/diagnose/print）整体包进 `def main():`，文件尾 `if __name__ == '__main__': main()`；运行时 stdout/退出行为不变。
- factors 中 `'turnover'` 一行改调 `load_turnover().pipe(...).reindex(columns=available).reindex(returns.index, method='ffill').iloc[21:]`。

### 3.3 `test_more_factors.py`（D4）

- 路径 bootstrap 同上（替换原 `sys.path.insert(0, dirname(dirname(...)))`，改为双路径去重插入）。
- 新增 `CONVERTED_ROOT = os.path.join(DATA_ROOT, "_converted")` 与 `load_turnover(converted_root=CONVERTED_ROOT, data_root=DATA_ROOT)`，错误分支/文案与 §3.2 完全一致。
- `build_factors` 中 `turnover_raw = pd.read_pickle(...UTR_turnover.pkl)` 改为 `turnover_raw = load_turnover()`。
- 保留 `load_data` / `build_factors` / `classify_factors` / `print_report` 与 `__main__` 入口。

### 3.4 `p030_ipca_bayes_research.py`（D5）

- 零改动；`--factor-root` 默认 `E:\Ashare_data\_converted`（L930），`_load_factor` 已 `.parquet` 优先（L68-L77），`_read_table` 已支持 parquet（L61-L65）。

### 3.5 真实工件重跑与跟踪（D6）

- 重跑命令：`python scripts/run_ablation_real.py`（cwd=仓库根）；退出码 0；刷新 `notebooks/ablation_real_results.json`（tracked）；`notebooks/ablation_real_report.md` 若生成则验证后删除（Step 9 实测因既有 `generate_report()` 签名不匹配未生成，untracked；不属本批修复范围）。
- 验收 JSON 契约（Step 4 P2-4）：
  - 严格解析：`json.loads(raw, parse_constant=_reject)`（拒绝 `NaN`/`Infinity`/`-Infinity`）；
  - 顶层键集合**精确**为 `{data_info, b3_baseline, l1_contributions, l1_n_significant, l2_n_comparisons, rho_step_by_config}`；
  - `rho_step_by_config` 为非空 dict；每个 value 为 dict 且键集精确为 `{rho_step, rho_step_by_factor}`，两值均为 dict（叶子仅数值或 `None`，不允许 NaN/Inf）；
  - 原文不含 `NaN` 字面量；`l1_contributions[*].p_value_hac` 为数值或 `None`；`data_info.factor_names` 含 `turnover`。
- 旧工件（v3.1.0）与新工件（v3.18.2）的指标差异属代码演进，在 CHECKLIST/PROGRESS 披露，不要求逐键相同；新工件的 `data_info`、条目数与 `p_value_hac` null 处以实测记录为准（不预设数量）。

### 3.6 文档台账（D7）

- `spec/p052-rho-step-multifactor/CHECKLIST.md`：版本 1.1 → 1.2；L-6 改为「**已关闭**（P-054）…」（行前缀保持 `| L-6 |`，新文案不得出现 `blocked` / `todo: trigger=` 字面量）；L51/L66/L101 的「L-5」历史误标订正为 L-6 并注明已关闭；L100 的「L-6」订正为 L-7（合成工件重跑）；§9 追加变更记录（注意该文件变更记录节为 §9，§8 是 Step 10 独立审计）。
- `spec/p053-ablation-artifact-repro/CHECKLIST.md`：版本 1.3 → 1.4（Step 10 审计 P3-1 对 §3 负例行补「P-053 时点」注记并升 v1.5）；L-1/L-2/L-3/L-5 改为「**已关闭**（P-054）」（L-2 写明 `verify_layer3_real.py`/`test_more_factors.py` 收口、`p030` 已 `_converted` 默认零改动）；L-4 保留；L30/L46 历史口径加注「L-6 已由 P-054 关闭；真实工件已重跑刷新」；§8 追加变更记录。
- `tests/test_p053_ablation_artifact_repro.py` T053-9：保留 L-3 断言「已关闭」；L-6 改为断言「已关闭」与「P-054」且不含 `blocked` / `todo: trigger=`；行定位仍用 `startswith('| L-6 |')`。
- `docs/PROGRESS.md`：P-054 行 done + 证据；P-052 行遗留指针同步（L-6 已由 P-054 关闭）。
- `docs/PROJECT_STATUS.md`：§2 待办范围 `P-001 ~ P-054`；P3 视图补 P-054。

---

## 4. 不变式（INV）

| # | 判据 | 承载 |
|---|---|---|
| INV-1 | `run_ablation_real.py` parquet 存在时优先读 parquet；不存在时回退 `_load_pickle_checked` 原 pkl；parquet 读取异常 exit 2 且不静默回退；parquet 缺失且 pkl 缺失 exit 2 | T054-1/2/3/10 |
| INV-2 | `verify_layer3_real.py` / `test_more_factors.py` 的 `load_turnover` 同口径（parquet 优先 + pkl 回退 + 缺失/不可读 exit 2）；`verify_layer3_real.py` import 不再执行主流程 | T054-6/7/8/9 |
| INV-3 | P-053 T053-1~8/10 保持绿；T053-5 源码字面量 `turnover_raw = _load_pickle_checked(` 与 T053-7 `out_dir = _OUT_DIR` 仍在；T053-9 随本批更新为断言 L-6 已关闭 | 全量 P-053 测试复跑 + T054-5 |
| INV-4 | `notebooks/ablation_real_results.json` 满足 §3.5 JSON 契约（严格解析、顶层键集精确、含 `rho_step_by_config` 非空结构、无 `NaN`、空值 null）；`notebooks/ablation_real_report.md` 不被 git 跟踪 | T054-11/12 |
| INV-5 | 生产 `backtest/` / `factor_pipeline/` 零改动；版本 3.18.2、缓存键 `v2.4.0-cache` 不变；零新增依赖 | T054-14 + git diff（审查） |
| INV-6 | P-052 L-6、P-053 L-1/L-2/L-3/L-5 已关闭且可检索；`p030` 零改动且默认 `_converted` | T054-13/15 |
| INV-7 | 真实脚本 docstring 参数与常量一致（252/Top100）、数据源说明含 `_converted`/parquet/回退，收尾打印绑定 `out_dir` | T054-5 |

---

## 5. 用例（T054）

> 全部「加载脚本」用例走**子进程**（`sys.executable -B -c`，`cwd=tmp_path`，剔除 `PYTHONPATH`，`timeout=300`，`PYTHONIOENCODING=utf-8`），沿用 P-053 importlib 模式（`scripts/` 非包，不依赖 `python -m`）。

| ID | 用例 | 断言 |
|---|---|---|
| T054-1 | `run_ablation_real._load_turnover_source` parquet 优先 | 临时 `_converted/.../UTR_turnover.parquet` 与 `data/.../UTR_turnover.pkl` 同时存在且值不同 → 返回 parquet 值 |
| T054-2 | `run_ablation_real` pkl 回退 | 仅有临时原 pkl（可读）→ 返回 pkl 值 |
| T054-3 | `run_ablation_real` parquet 不可读 | parquet 存在但字节损坏 → 子进程 exit 2，输出含「读取失败」「convert_legacy_pickles.py」「不会静默跳过」 |
| T054-4 | `run_ablation_real` parquet 往返 + 缺失分支 | 有效临时 parquet 经 `_load_parquet_checked` 读出哨兵值；不存在路径直接调用 `_load_parquet_checked` → exit 2 且输出含「不存在」 |
| T054-5 | `run_ablation_real` 源码契约 | 含 `turnover_raw = _load_pickle_checked(`、`turnover_raw = _load_turnover_source()`、`os.path.join(out_dir`；AST `__doc__` 含 `_converted`、`parquet`、`回退`、`UTR_turnover.parquet`、`UTR_turnover.pkl`、`252 个交易日`、`Top100`，不含 `504 个交易日`/`Top300`；含 `Saved:` 的行必须含 `out_dir` |
| T054-6 | `verify_layer3_real` import + 优先/回退 + 接线 | 干净子进程 import 成功且 `callable(main)`、存在 `load_turnover`；stdout 不含 `Loading A-share data`（import 未执行主流程）；临时 parquet/pkl 值不同 → parquet 值；仅 pkl → pkl 值；源码含 `load_turnover().pipe(` 与 `if __name__ == '__main__':` |
| T054-7 | `verify_layer3_real` 错误分支 | 损坏 parquet → exit 2 且含「读取失败」「convert_legacy_pickles.py」；parquet/pkl 均缺 → exit 2 且含「不存在」；pkl 不可读 → exit 2 且含「pandas」「convert_legacy_pickles.py」「不会静默跳过」 |
| T054-8 | `test_more_factors` 优先/回退 + 接线 | 干净子进程 import；parquet 优先返回 parquet 值；仅 pkl → pkl 值；源码含 `turnover_raw = load_turnover()` |
| T054-9 | `test_more_factors` 错误分支 | 损坏 parquet → exit 2 且含「读取失败」「convert_legacy_pickles.py」；均缺 → exit 2 且含「不存在」；pkl 不可读 → exit 2 且含「pandas」「convert_legacy_pickles.py」「不会静默跳过」 |
| T054-10 | `run_ablation_real` 双缺失 | parquet 不存在且 pkl 不存在 → `_load_turnover_source` 子进程 exit 2 且含「不存在」 |
| T054-11 | 真实工件 JSON 契约 | 严格 `json.loads(parse_constant 拒绝)`；顶层键集精确 6 键；`b3_baseline`/`data_info` 为非空 dict；`l1_contributions` 非空且条目 8 键；`rho_step_by_config` 非空且每项键集 `{rho_step, rho_step_by_factor}` 且两值为 dict（叶子数值/None）；原文无 `NaN`；`p_value_hac` 均数值/None；`factor_names` 含 `turnover` |
| T054-12 | 报告 md 不跟踪（守护） | `git ls-files --error-unmatch notebooks/ablation_real_report.md` 返回 1（未跟踪；断言 `== 1` 避免非 git 环境 128 误判） |
| T054-13 | 遗留关闭状态 + 台账同步 | P-052 L-6 行含「已关闭」「P-054」；P-053 L-1/L-2/L-3/L-5 行含「已关闭」「P-054」；P-053 L-4 仍保留且 P-053 CHECKLIST 含历史注记「L-6 已由 P-054 关闭」；PROGRESS P-054 行为 `| done |`；PROJECT_STATUS 含 `P-001 ~ P-054` |
| T054-14 | 版本/缓存零变更（守护） | `pyproject.toml` / `__init__.py` 3.18.2；`backtest/cache_manager.py` 含 `v2.4.0-cache` |
| T054-15 | `p030` 守卫（守护） | `p030_ipca_bayes_research.py` 含 `--factor-root` 默认 `_converted` 与 `_read_table` 的 `.parquet` 分支；本批不改 |

**红阶段预期**：T054-1~11、T054-13 红（helper / import guard / 工件契约 / 文档状态未落地）；T054-12/14/15 守护型绿。

---

## 6. 回退

1. `git checkout -- scripts/run_ablation_real.py scripts/verify_layer3_real.py scripts/test_more_factors.py notebooks/ablation_real_results.json tests/test_p053_ablation_artifact_repro.py spec/p052-rho-step-multifactor/CHECKLIST.md spec/p053-ablation-artifact-repro/CHECKLIST.md docs/PROGRESS.md docs/PROJECT_STATUS.md`；删除 `tests/test_p054_real_artifact_closure.py` 与 `spec/p054-real-artifact-closure/`；删除本地生成的 `notebooks/ablation_real_report.md`。
2. 不涉及版本锚点、缓存键、数据文件、`convert_legacy_pickles.py`。

---

## 7. 风险与遗留

| # | 项 | 处置 |
|---|---|---|
| R-1 | 重跑真实工件指标与旧 v3.1.0 工件可能不同（代码演进 + trivial 过滤/HAC 口径），且 null 数量不预设 | CHECKLIST 实测并披露；T054-11 只断言 schema/无 NaN/null 合法 |
| R-2 | `verify_layer3_real.py` 顶层代码收进 `main()` 属结构重构 | 行为逐行等价（仅缩进 + `if __name__`），冒烟运行验证 |
| R-3 | `notebooks/ablation_real_report.md` 本地生成但不跟踪 | 验证后删除；Step 9 实测因既有 `generate_report()` 签名不匹配未生成（不在范围，不改）；T054-12 断言未被 git 跟踪 |
| L-1 | P-053 L-4（`scripts/` 非包、`python -m` 否决）保留为既定决定 | 不处理 |
| L-2 | `test_more_factors.py` 的 `financial_factors/*.pkl` 未探针/不改 | 超出 UTR 范围，维持原状 |

---

## 8. 变更记录

| 版本 | 日期 | 变更 |
|---|---|---|
| 1.0 | 2026-12-15 | Step 3 初稿：D1-D7、INV-1~7、T054-1~13、回退、风险与遗留 |
| 1.1 | 2026-12-15 | **Step 4 独立复核 PASS_WITH_FIXES（0×P1 / 4×P2 / 5×P3）处置**：P2-1 两脚本补双路径 sys.path bootstrap；P2-2 T054-5 增 AST docstring/打印正向断言；P2-3 固定错误文案并补齐三脚本错误分支用例（T054-7/9/10）；P2-4 T054-11 严格解析 + 键集精确 + `rho_step_by_config` 结构；P3 红预期调整/T054-12 守护、D 表补 F 映射、T053-9 保留 L-3 与行前缀、常量顺序说明、`_load_parquet_checked` 缺失分支 |
| 1.2 | 2026-12-15 | **Step 6 复核同步**：T054-5 增 doc 文件名断言（`UTR_turnover.parquet`/`.pkl`）；T054-6 增「import 不执行主流程」断言；T053-9 增「L-6 不含 blocked/todo: trigger=」断言 |
| 1.3 | 2026-12-15 | **Step 8 独立复核 PASS_WITH_FIXES（0×P1 / 4×P2 / 7×P3）处置**：P2-1 T054-6/8 增脚本接线源码断言；P2-2 P-052 变更记录改 §9 + 版本 1.1→1.2；P2-3 T054-13 增 PROGRESS/PROJECT_STATUS 断言；P2-4 P-053 CHECKLIST L30/L46 加注；P3 R 编号/T054 编号订正、T054-11 加强、INV-7 同步数据源说明、L100 订正为 L-7 |
| 1.4 | 2026-12-15 | **Step 9 实测同步**：D6/D7、§3.5、R-3 补充报告 md 实测未生成（既有 `generate_report()` 签名不匹配，不在范围）与 P-052 变更记录节订正为 §9；行为契约与实测一致 |
| 1.5 | 2026-12-15 | **Step 10 独立只读审计 P3-3 处置**：§3.1/§3.2 行号引用改为当前实测行号（`DATA_ROOT` L40、参数 L18、bootstrap L27-L32 等）；§3.6 记录 P-053 CHECKLIST 随 P3-1 升 v1.5；其余 P3 属测试/台账，见 CHECKLIST §7 |
