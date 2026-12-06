# U-9 裁决简报：是否废弃 `out/p046_run_tests.py` 测试绕行

---

id: p042a-u9-workaround-decision
type: research
version: 1.1
status: accepted
date: 2026-12-07
depends: [p042a-engineering-baseline-types-config-RESEARCH, p042a-engineering-baseline-types-config-DESIGN]
upstream: null
---

> **问题**（RESEARCH §5 U-9）：`out/p046_run_tests.py` 作为「先 `sys.path.insert(ROOT)` 再 `import pytest`」的测试入口绕行，是否随 `types.py` 更名（v3.14.2 / ADR-059）一并废弃？
> **结论**：**建议废弃为「规范入口」**（方案 A）。绕行已无根因、未入库、与 `tests/conftest.py` 重复，且官方入口实测等价。代码层无需改动 CI/tox；文档迁移随 P-042b ① 执行。
> **裁决状态（2026-12-07）**：用户批准**方案 A**并当批执行文档迁移，记录见 §10。
> **证据时点**：2026-12-07，工作树 `6024d27`（v3.14.2），Python 3.13.5 / pytest 8.3.4 / Windows 10。

## 1. 绕行的真实形态（先修正前提）

| 事实 | 证据 |
|---|---|
| 绕行文件仅 13 行：`sys.path.insert(0, ROOT)` → `import pytest` → `pytest.main(args)` | [out/p046_run_tests.py](../../out/p046_run_tests.py) L1-L13 |
| **从未纳入版本库**：`out/` 被 `.gitignore` 第 61 行忽略；`git log --all -- out/p046_run_tests.py` 提交数 **0** | [.gitignore](../../.gitignore) L60-L61；实测 `count=0` |
| 因此新克隆/CI/其他开发者环境**不存在该文件**，文档却以其为规范命令 | RESEARCH §7 E1-5 等历史记录 |
| 仓内引用仅限文档层（DECISIONS + spec 四件套），`ci.yml` / `tox.ini` **从未引用** | 全仓 `Grep p046_run_tests`：0 命中于 CI/tox |

> 关键：U-9 的实质不是「删除一个仓库工具」，而是「停止把本机未入库的一次性脚本写成测试契约」。

## 2. 根因已消除（E1）

v3.14.2 后仓根无 `types.py`。复现原 E1-3 的最坏场景：

```
python -S -c "import sys; sys.path.insert(0, r'f:\Coding\factor_pipeline');
              sys.modules.pop('types', None); import types; print(types.__file__)"
→ C:\ProgramData\Anaconda3\Lib\types.py
→ hasattr(types, 'SimpleNamespace') = True
```

更名前该命令为循环 `ImportError`；现解析为 stdlib。**绕行所要防的故障已不可能发生**。

## 3. 绕行与 conftest 完全重复（E2）

[tests/conftest.py](../../tests/conftest.py) L17-L21：

```python
_REPO_ROOT = Path(__file__).resolve().parents[1]
for _p in (str(_REPO_ROOT), str(_REPO_ROOT.parent)):
    if _p not in sys.path:
        sys.path.insert(0, _p)
```

- conftest 注入 **ROOT + PARENT**；
- 绕行只注入 **ROOT**（不注入 PARENT），能力是 conftest 的**真子集**；
- 任何加载 `tests/conftest.py` 的 pytest 入口（即全部正常入口）都不需要绕行。

## 4. 官方入口实测等价（E3/E4）

### 4.1 定向（T042a-1~11）

| 入口 | 结果 |
|---|---|
| `python -m pytest`（cwd=仓根） | **11 passed**（4.58 s） |
| `python -m pytest`（cwd=父目录） | **11 passed**（4.26 s） |
| `pytest` CLI（cwd=仓根） | **11 passed**（4.62 s） |
| `pytest` CLI（cwd=父目录） | **11 passed**（4.51 s） |

### 4.2 全量

| 入口 | 结果 |
|---|---|
| 绕行 `python out\p046_run_tests.py`（P-042a Step 9 取证，deselect 环境受限用例） | 2482 passed / 36 skipped / 1 deselected，794.81 s |
| **裸 `python -m pytest -q`（cwd=仓根，本次实测）** | **2482 passed / 36 skipped / 1 failed**，891.81 s |

两跑唯一差异：裸跑未 deselect，`test_T396_9_force_coverage_e2e` 再现环境 `MemoryError`（该例单独复跑 1 passed，已在本批 §14.6 披露）。**除环境噪声外结果逐项一致**，证明绕行不提供任何额外能力。

## 5. 官方与社区决策锚点

| # | 锚点 | 内容 | 对本仓含义 |
|---|---|---|---|
| A1 | Python 官方文档 `-P` / `PYTHONSAFEPATH`（3.11+） | 禁止把 cwd（`-m`）或脚本目录加入 `sys.path` | 若未来再出现同名模块，可用 `-P` 防御；本仓现已无此需 |
| A2 | pytest 官方文档「Calling pytest through python -m pytest」 | `python -m pytest` 会把 cwd 加入 `sys.path`；`pytest` 脚本不会主动加 | 两者行为差异被 `tests/conftest.py` 抹平；本仓两者均可 |
| A3 | pytest 官方文档「Import modes / Good practices」 | `prepend`（默认）改写 `sys.path`，易与安装包/同名模块冲突；`importlib` 不改 `sys.path`/`sys.modules`，副作用更小（要求测试文件名唯一） | 本仓默认 `prepend` + conftest 已足够；无需切 `importlib` |
| A4 | tox 官方文档 | `changedir` 用于让被测试目录处于导入路径之外；也可 `--pyargs` | 本仓 `changedir={toxinidir}/..` 是同类做法，保留无害 |
| A5 | 社区案例（stdlib 同名遮蔽） | `string.py` / `types.py` 遮蔽 stdlib 的通用结论是「唯一根治 = 更名」；不更名时的绕行均为症状级 | 与本批 D1 决策一致；更名后绕行失去意义 |

## 6. 方案对比

| 方案 | 动作 | 成本 | 风险 | 评价 |
|---|---|---|---|---|
| **A. 规范层废弃（推荐）** | 文档一律改用 `python -m pytest`（仓根或父目录）；`out/` 文件可留可删（不入库）；CI/tox 命令**不动** | 低（文档批次） | 极低 | ✅ 与事实一致，不扩散变更 |
| B. 彻底清理 | A + 逐个改写 spec/DECISIONS 中 30+ 历史引用（含历史日志命令）+ 删除本机文件 | 中 | 中：改写历史证据链 | 仅需在 P-042b 一次性做 |
| C. 维持现状 | 继续以绕行为规范入口 | 0 | **高**：新环境无该文件；遮蔽根因已消，绕行纯负债 | ❌ 不推荐 |

## 7. 建议与落地

1. **裁决**：废弃为规范入口（方案 A）。`out/p046_run_tests.py` 不再作为任何文档的「推荐命令」；历史 spec 日志命令保留原文，但加「历史命令（U-9 已废弃）」注记。
2. **替代入口**（择一，均实测）：
   - 日常（仓根）：`python -m pytest tests/ -q`
   - 与 CI/tox 对齐（父目录）：`python -m pytest factor_pipeline/tests/ -q`
3. **落地批次**：P-042b ①（CI 收口）——同步更新 `docs/ARCHITECTURE.md`、`docs/DEV_PROGRESS.md`、DECISIONS ADR-059 注记与 P-042b 设计文档；CI/tox 命令保持现状（仍从父目录运行，仅注释已同步）。
4. **不做**：不在 P-042b 切 `--import-mode=importlib`（A3 仅为可选优化，非本决策必需，避免测试收集行为变化）。

## 8. 残余风险

| 风险 | 评估 |
|---|---|
| 有人仍按旧文档运行 `python out\p046_run_tests.py` | 文件在本机存在时可运行（结果等价）；新环境会 `FileNotFoundError` → 属文档误导，方案 A 的文档注记即为修复 |
| 未来新增仓根同名模块 | 与 U-9 无关；可用 `-P`/`PYTHONSAFEPATH` 或命名规范防御（A1） |
| `pytest` CLI 与 `python -m pytest` 的 cwd 差异 | 本仓 conftest 已注入路径，两者等价（E3）；跨仓复用时需注意 A2 |

## 9. 参考

- pytest — Usage and Invocations（`python -m pytest` 与 `pytest` 的 sys.path 差异）
- pytest — Import mechanisms and `sys.path`/`PYTHONPATH`（import modes / good practices）
- Python — Command line and environment（`-P`、`PYTHONSAFEPATH`）
- tox — Documentation（`changedir` / `--pyargs`）
- 社区：`string.py` 遮蔽 stdlib 讨论（discuss.python.org）、`types.py` 遮蔽案例（PyTorch 论坛 / py2exe 邮件列表）

## 10. 裁决与执行记录（2026-12-07，用户批准方案 A）

| # | 动作 | 落点 |
|---|---|---|
| 1 | ADR-059 决策第 4 条改为「绕行废弃为规范入口」 | [DECISIONS.md](../../DECISIONS.md) ADR-059 |
| 2 | RESEARCH U-9 块追加裁决行 | [RESEARCH.md](./RESEARCH.md) §5 U-9 |
| 3 | DESIGN 五处更新（D9 / INV-13 / §10.1 #5、#9 / §11.1 U-9） | [DESIGN.md](./DESIGN.md) |
| 4 | IMPLEMENTATION、CHECKLIST 顶部加历史命令注记（正文 §8.1 / §14 保留原文） | [IMPLEMENTATION.md](./IMPLEMENTATION.md)、[CHECKLIST.md](./CHECKLIST.md) |
| 5 | P-047 三处历史命令注记 | `spec/p047-runtime-memory-smoke-baseline/{IMPLEMENTATION,CHECKLIST,DESIGN}.md` |
| 6 | PROGRESS P-042b 两行追加裁决 | [PROGRESS.md](../../docs/PROGRESS.md) |
| 7 | 绕行文件头加废弃警告（本地保留，不入库） | `out/p046_run_tests.py` |

**边界**：CI/tox 命令与依赖**未改动**；不切 `--import-mode=importlib`；历史 spec 日志正文仅加注记、不改写。
