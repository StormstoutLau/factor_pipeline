# 设计：消融真实工件可复现性（P-053）

---
id: p053-ablation-artifact-repro-DESIGN
type: design
version: 1.5
status: verified
date: 2026-12-15
depends: [p053-ablation-artifact-repro-RESEARCH]
upstream: [p052-rho-step-multifactor-CHECKLIST]
---

> **基于调研**：[RESEARCH.md](./RESEARCH.md) **v1.3 verified**（F-1~F-11 / S1~S4 / U-1=A / U-2=A / U-3=A / U-4=A）
> **档位**：T1（`scripts/` + `tests/`）；**版本**：不升（3.18.2）
> **约束**：不改 `backtest/` 与 `factor_pipeline/` 生产代码；不改数据文件；零新增依赖

---

## 1. 目标与非目标

**目标**

1. 两个消融脚本**直接可运行**：任意 cwd 下 `python scripts/run_ablation*.py` 不依赖外部 `PYTHONPATH`，也不依赖 `tests.test_pipelines_v2` 的路径副作用。
2. 真实脚本输出归位到仓库根 `notebooks/`（模块常量 `_OUT_DIR`）；删除路径 bug 误生成的 tracked 副本 `scripts/notebooks/ablation_real_results.json`（零消费者）。
3. `UTR_turnover.pkl` 缺失/不可读时**显式失败**（exit 2）+ 可操作指引，绝不静默把 3 因子降为 2 因子。
4. 关闭 P-052 L-3；L-6 转 blocked 并写触发条件。

**非目标**

- 不重跑真实工件（数据侧未重导出）。
- 不修 `verify_layer3_real.py` / `test_more_factors.py` / `p030_ipca_bayes_research.py` 的同类读取（F-10）。
- 不改真实脚本因子集、参数口径（252×100）与 docstring 过期描述。
- 不改 pandas 版本、`requirements.lock`、数据文件、版本锚点。

---

## 2. 关键决策

| # | 决策 | 依据 |
|---|---|---|
| **D1** | 两脚本统一路径初始化：`_HERE` / `_PROJECT_ROOT`（仓库根=包目录）/ `_REPO_PARENT`（包父目录）；按 `(_PROJECT_ROOT, _REPO_PARENT)` 顺序去重插入，干净环境下父目录下标更小 | RESEARCH F-1/F-3、S1、U-1=A |
| **D2** | 真实脚本新增模块常量 `_OUT_DIR = os.path.join(_PROJECT_ROOT, 'notebooks')`，`analyze_and_save` 使用它；删除 `scripts/notebooks/ablation_real_results.json` | RESEARCH F-6、P2-1、Step 4 P1-1 |
| **D3** | 新增模块级 `_load_pickle_checked(path, label)`：`os.path.exists` 前置判缺失、`except Exception` 判不可读，两分支均 `sys.exit(2)`；正常路径直接 `return pd.read_pickle(path)` | RESEARCH F-5、U-2=A |
| **D4** | 文案使用运行时 `pd.__version__`；写「当前版本仅保证读取当前/上一主版本写出的 pickle」，写出版本表述为「若由更高版本 pandas 写出（疑似 pandas≥3）」；处理指引优先指向既有 `scripts/convert_legacy_pickles.py` 与 pandas≥3 重导出 | RESEARCH S2/S3、F-11、P3-1 |
| **D5** | 不升版本；P-052 L-3 → 已关闭，L-6 → blocked + `<!-- todo: trigger=… -->`；`docs/PROJECT_STATUS.md` §2 视图同步 | U-3=A、U-4=A、Step 4 P3-9 |

**已否决**

| 方案 | 否决理由 |
|---|---|
| 文档约定 `python -m scripts.run_ablation_real` | `scripts/` 无 `__init__.py`，且 site-packages 存在同名 `scripts` 包遮蔽；还要求特定 cwd，不满足「任意 cwd 直接运行」 |
| 仅改 `PYTHONPATH` 使用说明 | 依赖外部环境，无法由仓库自证（INV-1 不可测） |
| 降级 2 因子 / 脚本内自定义 Unpickler | 见 RESEARCH §5（静默改口径 / 仓库已有 `convert_legacy_pickles.py`，兼容处理外置到数据侧，不在脚本内重复 shim） |

---

## 3. 接口与行为契约

### 3.1 路径初始化（D1）

`scripts/run_ablation_real.py`（替换 L26-L27）：

```python
_HERE = os.path.dirname(os.path.abspath(__file__))
_PROJECT_ROOT = os.path.dirname(_HERE)          # 仓库根（也是包目录）
_REPO_PARENT = os.path.dirname(_PROJECT_ROOT)   # 包父目录，供 import factor_pipeline
for _path in (_PROJECT_ROOT, _REPO_PARENT):
    if _path not in sys.path:
        sys.path.insert(0, _path)
```

`scripts/run_ablation.py`（替换 L13-L15，语义同构）：

```python
_HERE = os.path.dirname(os.path.abspath(__file__))
_PROJECT_ROOT = os.path.dirname(_HERE)          # 仓库根（供 import tests.* 与输出）
_REPO_PARENT = os.path.dirname(_PROJECT_ROOT)
for _path in (_PROJECT_ROOT, _REPO_PARENT):
    if _path not in sys.path:
        sys.path.insert(0, _path)
```

- 顺序：先插 `_PROJECT_ROOT`、再插 `_REPO_PARENT` ⇒ 干净环境（两路径均未预置）下 `sys.path.index(_REPO_PARENT) < sys.path.index(_PROJECT_ROOT)`。
- 环境已含某路径时跳过插入（`if not in`）：若仅有父目录被外部环境（如 `PYTHONPATH`）预置，则只补插包目录，此时不保证下标关系，但仍可 `import factor_pipeline` / `tests`；T053 用例剔除 `PYTHONPATH`，覆盖干净环境。

### 3.2 输出目录（D2）

```python
_OUT_DIR = os.path.join(_PROJECT_ROOT, 'notebooks')
```

- `analyze_and_save` 内 `out_dir = _OUT_DIR`；打印不变。
- 删除 `scripts/notebooks/ablation_real_results.json`（tracked `d28082a`，0 消费者）；目录随之消失（空目录不入库）。
- **副作用披露**：改后 L312-L331 的「合成 vs 真实」对比分支由死代码转为活代码（会读取仓库根 `notebooks/ablation_results.json`）；该分支只读、不落盘，且 synth 工件 schema（`config` / `p_hac`）已由 P-052 重跑保证。

### 3.3 pickle 前置检查（D3/D4）

```python
def _load_pickle_checked(path: str, label: str):
    """读取 pickle；缺失/不可读时给出可操作指引并以 exit 2 终止，不静默降级。"""
    if not os.path.exists(path):
        print(f"[ERROR] {label} 不存在: {path}")
        print("        处理: 请确认数据目录与文件名；本脚本不会跳过该因子。")
        sys.exit(2)
    try:
        return pd.read_pickle(path)
    except Exception as exc:
        print(f"[ERROR] {label} 读取失败: {path}")
        print(f"        异常: {type(exc).__name__}: {exc}")
        print(f"        诊断: 若该 pickle 由更高版本 pandas 写出（疑似 pandas>=3），当前 pandas {pd.__version__} "
              "仅保证读取当前或上一主版本写出的 pickle。")
        print("        处理: 可先运行 python scripts/convert_legacy_pickles.py（默认输出 parquet 到 _converted/，"
              "--format pickle 可生成兼容 pickle），或用 pandas>=3 重新导出 / 提供等价 CSV/pickle 后重跑；"
              "本脚本不会静默跳过 turnover 因子。")
        sys.exit(2)
```

- 调用点：`load_real_data()` 的 `turnover_raw = _load_pickle_checked(path, "换手率数据")`；其余读取不改。
- 两分支互斥：缺失由 `exists` 前置拦截；`except` 只承担「存在但不可读」。
- 退出码 2：沿用 P-047 退出码负例先例（3/2），不宣称全仓惯例。

### 3.4 文档与遗留（D5）

- `spec/p052-rho-step-multifactor/CHECKLIST.md`：L-3 → 「已关闭」+ 证据；L-6 → 「blocked」+ `<!-- todo: trigger=数据侧给可读 UTR_turnover.pkl（pandas>=3 重导出，或 scripts/convert_legacy_pickles.py 生成兼容副本，或后续批次切换 _converted/price_volume_factors/UTR_turnover.parquet） -->`。
- `docs/PROGRESS.md`：P-053 行四文档与结果；P-052 行追加遗留状态指针。
- `docs/PROJECT_STATUS.md` §2：P3 视图补 P-053（同批回填）。

---

## 4. 不变式（INV）

| # | 判据 | 承载 |
|---|---|---|
| INV-1 | 干净环境（无 `PYTHONPATH`、任意 cwd）下两脚本均可 import `factor_pipeline` 并进入主流程 | T053-1/2/3（子进程） |
| INV-2 | 真实脚本输出固定 `<repo>/notebooks/ablation_real_results.json`；`scripts/notebooks/ablation_real_results.json` 文件不再存在 | T053-7/8 |
| INV-3 | turnover 缺失/不可读 → exit 2 + 指引；绝不降级为 2 因子 | T053-5/6 + 源码无降级分支 |
| INV-4 | 正常 pickle 读取与旧实现逐位一致（同一 `pd.read_pickle`，零变换） | T053-4 |
| INV-5 | `backtest/`、`factor_pipeline/`、缓存键、版本锚点零变更；零新增依赖 | T053-10 + git diff（审查） |
| INV-6 | P-052 L-3 已关闭、L-6 blocked 且 trigger 可检索；真实工件 6 处既有 NaN 未改写 | T053-9 + 文件核对（审查） |

---

## 5. 用例（T053）

> 全部「加载脚本」用例走**子进程**（`sys.executable -B -c`，`cwd=tmp_path`，剔除 `PYTHONPATH`）：pytest 的 `tests/conftest.py` L16-L19 已把仓库根/父目录插入 `sys.path`，进程内 import 在红阶段也会成功，无法检出 D1 缺陷（Step 4 P2-1）。

| ID | 用例 | 断言 |
|---|---|---|
| T053-1 | 真实脚本路径常量 | 子进程加载后输出：`_PROJECT_ROOT == <repo>`、`_REPO_PARENT == dirname(<repo>)`、两路径均在 `sys.path` 且父目录下标更小、`_OUT_DIR == <repo>/notebooks` |
| T053-2 | 真实脚本干净环境可加载 | 子进程 `exec_module` 退出码 0（红阶段 `ModuleNotFoundError`） |
| T053-3 | 合成脚本路径常量 | 子进程加载后输出 `_PROJECT_ROOT` / `_REPO_PARENT` / 两者下标；断言父目录下标更小（红：`_REPO_PARENT` 不存在 → AttributeError；不依赖 import 成败，因现有 `tests` 副作用会使加载本身成功） |
| T053-4 | `_load_pickle_checked` 正常 | 临时 `to_pickle`（float/object 简单 DataFrame）→ 子进程调用并输出哨兵值，断言与原值一致 |
| T053-5 | `_load_pickle_checked` 不可读 | 写入非 pickle 字节 → 退出码 2；stdout 含「读取失败」「pandas」「convert_legacy_pickles.py」「不会静默跳过」；同时断言真实脚本源码含 `turnover_raw = _load_pickle_checked(`（INV-3 接线） |
| T053-6 | `_load_pickle_checked` 缺失 | 不存在路径 → 退出码 2；stdout 含「不存在」 |
| T053-7 | 输出目录常量与实际接线 | 源码含 `out_dir = _OUT_DIR`；子进程 `_OUT_DIR == <repo>/notebooks` |
| T053-8 | 误生成工件已删 | 文件不存在 **且** `git ls-files --error-unmatch` 非 0（索引已删） |
| T053-9 | P-052 遗留状态 | `CHECKLIST.md` 中以 `\| L-3 \|` 开头的行含「已关闭」；以 `\| L-6 \|` 开头的行含「blocked」与 `todo: trigger=` |
| T053-10 | 版本/缓存零变更（守护） | `pyproject.toml` / `__init__.py` 仍 3.18.2；`backtest/cache_manager.py` 仍 `v2.4.0-cache` |

**红阶段预期**：T053-1~9 红（常量/helper 缺失、文件仍存在、文档未更新；其中 T053-3 的红来自 `_REPO_PARENT` 缺失，而非 import 失败）；**T053-10 守护型绿**。T053-4/5/6 的红均表现为 `_load_pickle_checked` 不存在（AttributeError），机制区分靠绿阶段三例分别覆盖正常/不可读/缺失（Step 4 P3-7）。

---

## 6. 回退

1. `git checkout -- scripts/run_ablation.py scripts/run_ablation_real.py scripts/notebooks/ablation_real_results.json notebooks/ablation_results.json notebooks/ablation_real_results.json spec/p052-rho-step-multifactor/CHECKLIST.md docs/PROGRESS.md docs/PROJECT_STATUS.md`；删除 `tests/test_p053_ablation_artifact_repro.py` 与 `spec/p053-ablation-artifact-repro/`。
2. `scripts/notebooks/` 随 `git checkout` 恢复文件即恢复目录。
3. 不涉及版本锚点、缓存键、数据文件、SHA 工件。

---

## 7. 风险与局限

| # | 风险 | 处置 |
|---|---|---|
| R-1 | `sys.path` 插入顺序遮蔽同名模块 | 顺序固定父目录在下标更小处；T053-1 断言下标关系；不新增路径污染（conftest 已含两条） |
| R-2 | 加载脚本会执行 `warnings.filterwarnings('ignore')`，污染 pytest 会话 | 全部加载走子进程，进程内不加载脚本（T053-1~7） |
| R-3 | `scripts/` 无 `__init__.py`，不能 `-m` 运行 | 用例统一 `importlib.util.spec_from_file_location`；`-m` 已列入否决项 |
| R-4 | 删除 tracked 工件可能被外部引用 | 全仓 0 消费；git 历史可恢复；T053-8 守护 |
| R-5 | 重导出后仍提示失败 | 正常读取走原路径，文案仅在异常时出现 |
| R-6 | D2 激活「合成 vs 真实」对比分支，依赖 synth 工件 schema | 分支只读、不落盘；P-052 已保证 `config` / `p_hac` 键存在 |
| R-7 | `exit 2` 影响自动化调用 | 当前无 CI/脚本调用该入口；沿用 P-047 先例 |

---

## 8. 变更记录

| 版本 | 日期 | 变更 |
|---|---|---|
| 1.0 | 2026-12-15 | Step 3 初稿：D1-D5、INV-1~6、T053-1~8；U-1~U-4 按用户裁决落定 |
| 1.1 | 2026-12-15 | **Step 4 独立复核 PASS_WITH_FIXES（1×P1 / 2×P2 / 10×P3）处置**：P1-1 新增模块常量 `_OUT_DIR` 并落到 `analyze_and_save`；P2-1 全部加载用例改子进程（conftest 预插路径使进程内必假绿）+ 订正红预期；P2-2 补 T053-9（L-3/L-6 状态）与 T053-10（版本/缓存守护）；P3-1 warnings 副作用的隔离说明；P3-2 `scripts/` 非包 + `-m` 不可用写入否决项；P3-3 `-m` 方案显式否决；P3-4 登记对比分支激活副作用；P3-5 缺失/不可读两分支互斥化；P3-6 退出码 2 改引 P-047 先例；P3-7 红机制混叠说明；P3-8 下标断言替代「必须为 0」；P3-9 PROJECT_STATUS 纳入 D5/回退 |
| 1.2 | 2026-12-15 | **Step 6 独立复核 PASS_WITH_FIXES（0×P1 / 1×P2 / 7×P3）处置**：P2-1 T053-3 改为常量/下标断言（合成脚本红阶段加载本身成功，不能以 import 成败判红）；INV-2 收窄为「文件不存在」；T053 红预期统一订正；回退补根 `notebooks/*.json`；PROJECT_STATUS 范围改 P-001~P-053；测试代码补 timeout/encoding |
| 1.3 | 2026-12-15 | **Step 8 独立复核 PASS_WITH_FIXES（0×P1 / 3×P2 / 8×P3）处置**：T053-7 加 `out_dir = _OUT_DIR` 源码断言；T053-8 加 `git ls-files` 索引断言；T053-10 加「turnover 走 helper」源码断言；L-3 关闭文案改为「demo 未读取 `p_value_hac`」；P-052 遗留行状态口径与仓库对齐 |
| 1.4 | 2026-12-15 | **Step 10 独立审计 PASS_WITH_FIXES（0×P1 / 2×P2 / 6×P3）处置（文档侧）**：P2-2「turnover 走 helper」源码断言归属由 T053-10 改记入 T053-5（与代码/CHECKLIST 一致）；P3-7 对比分支行号 L286-L305 → L312-L331 |
| 1.5 | 2026-12-15 | **独立复审 PASS_WITH_FIXES（0×P1 / 2×P2 / 5×P3）处置**：P2-1 D4/§3.3 报错指引补 `scripts/convert_legacy_pickles.py` 与软化诊断措辞、已否决行与 L-6 trigger 同步；P3-2 §3.1 收窄「父目录下标更小」为干净环境并说明预置父目录分支；T053-5 增加 `convert_legacy_pickles.py` 断言；基于调研升 RESEARCH v1.3 |