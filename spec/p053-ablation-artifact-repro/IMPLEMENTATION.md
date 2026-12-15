# 实施：消融真实工件可复现性（P-053）

---
id: p053-ablation-artifact-repro-IMPLEMENTATION
type: implementation
version: 1.4
status: verified
date: 2026-12-15
depends: [p053-ablation-artifact-repro-DESIGN]
upstream: [p052-rho-step-multifactor-CHECKLIST]
---

> **基于设计**：[DESIGN.md](./DESIGN.md) **v1.5 verified**（Step 4/6/8/10 复核 + 独立复审均 PASS_WITH_FIXES 且已处置）
> **档位**：T1；**版本**：不升（3.18.2）
> **落地文件**：`scripts/run_ablation_real.py`、`scripts/run_ablation.py`、删除 `scripts/notebooks/ablation_real_results.json`、新增 `tests/test_p053_ablation_artifact_repro.py`、P-052 CHECKLIST + PROGRESS + PROJECT_STATUS

---

## 1. 落点

| # | 文件 | 位置 | 改动 |
|---|---|---|---|
| I-1 | `scripts/run_ablation_real.py` | L26-L31 | 三级路径（`_HERE` / `_PROJECT_ROOT` / `_REPO_PARENT`）+ 去重插入 |
| I-2 | 同上 | 常量区末尾（`SEED` 之后） | 新增 `_OUT_DIR = os.path.join(_PROJECT_ROOT, 'notebooks')` |
| I-3 | 同上 | L109 | `turnover_raw = _load_pickle_checked(path, "换手率数据")` |
| I-4 | 同上 | 模块级（导入之后） | 新增 `_load_pickle_checked(path, label)` |
| I-5 | 同上 | `analyze_and_save` L274 | `out_dir = _OUT_DIR` |
| I-6 | `scripts/run_ablation.py` | L13-L18 | 三级路径同构（保留 `_PROJECT_ROOT` 供 `tests` 与输出） |
| I-7 | `scripts/notebooks/ablation_real_results.json` | — | 删除（tracked，0 消费者）；本地空目录 `rmdir scripts/notebooks`（git 不跟踪空目录，不作断言） |
| I-8 | `tests/test_p053_ablation_artifact_repro.py` | 新建 | T053-1~10 |
| I-9 | `spec/p052-rho-step-multifactor/CHECKLIST.md` | §7 L-3 / L-6 | L-3 已关闭；L-6 blocked + trigger |
| I-10 | `docs/PROGRESS.md` / `docs/PROJECT_STATUS.md` | P-053 行 / §2 | 台账回填；§2 blockquote 待办范围改 `P-001 ~ P-053` |

---

## 2. 代码骨架

### 2.1 `run_ablation_real.py`（I-1~I-5）

```python
_HERE = os.path.dirname(os.path.abspath(__file__))
_PROJECT_ROOT = os.path.dirname(_HERE)          # 仓库根（也是包目录）
_REPO_PARENT = os.path.dirname(_PROJECT_ROOT)   # 包父目录，供 import factor_pipeline
for _path in (_PROJECT_ROOT, _REPO_PARENT):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from factor_pipeline.pipelines_v2 import PipelineV2Config
from factor_pipeline.backtest.ablation_runner import (
    AblationRunner, build_rho_step_payload, to_json_safe,
)

DATA_ROOT = r"E:\Ashare_data"
N_PERIODS = 252
TOP_N = 100
SEED = 42
_OUT_DIR = os.path.join(_PROJECT_ROOT, 'notebooks')


def _load_pickle_checked(path: str, label: str):
    """读取 pickle；缺失/不可读时给出可操作指引并以 exit 2 终止。"""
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

- 调用点：
```python
turnover_raw = _load_pickle_checked(
    os.path.join(DATA_ROOT, 'price_volume_factors', 'UTR_turnover.pkl'),
    "换手率数据",
)
```
- 输出目录：`out_dir = _OUT_DIR`。

### 2.2 `run_ablation.py`（I-6）

```python
_HERE = os.path.dirname(os.path.abspath(__file__))
_PROJECT_ROOT = os.path.dirname(_HERE)          # 仓库根（供 import tests.* 与输出）
_REPO_PARENT = os.path.dirname(_PROJECT_ROOT)
for _path in (_PROJECT_ROOT, _REPO_PARENT):
    if _path not in sys.path:
        sys.path.insert(0, _path)
```

- 其余不变（`_PROJECT_ROOT` 已用于 L124 输出）。

---

## 3. 测试计划（TDD）

新建 `tests/test_p053_ablation_artifact_repro.py`：

```python
import json
import os
import subprocess
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
REAL = ROOT / 'scripts' / 'run_ablation_real.py'
SYNTH = ROOT / 'scripts' / 'run_ablation.py'


def _run_loaded(script: Path, tail: str, tmp_path: Path) -> subprocess.CompletedProcess:
    """在干净环境（剔除 PYTHONPATH、cwd=tmp）子进程加载脚本并执行 tail。"""
    code = (
        "import importlib.util as u, sys, json\n"
        f"spec = u.spec_from_file_location('p053_mod', r'{script}')\n"
        "mod = u.module_from_spec(spec)\n"
        "spec.loader.exec_module(mod)\n"
        + tail
    )
    env = {k: v for k, v in os.environ.items() if k != 'PYTHONPATH'}
    env['PYTHONIOENCODING'] = 'utf-8'
    return subprocess.run(
        [sys.executable, '-B', '-c', code], cwd=str(tmp_path), env=env,
        capture_output=True, text=True, encoding='utf-8', timeout=300,
    )


def _payload(proc):
    for line in proc.stdout.splitlines():
        if line.startswith('P053_JSON:'):
            return json.loads(line[len('P053_JSON:'):])
    raise AssertionError(f"无 P053_JSON 输出\nstdout={proc.stdout}\nstderr={proc.stderr}")


_PATH_TAIL = (
    "print('P053_JSON:' + json.dumps({"
    "'root': mod._PROJECT_ROOT, 'parent': mod._REPO_PARENT, "
    "'root_idx': sys.path.index(mod._PROJECT_ROOT), "
    "'parent_idx': sys.path.index(mod._REPO_PARENT), "
    "'out_dir': getattr(mod, '_OUT_DIR', None)}))"
)


class TestScriptPaths:
    def test_real_constants(self, tmp_path):
        proc = _run_loaded(REAL, _PATH_TAIL, tmp_path)
        assert proc.returncode == 0, proc.stderr
        data = _payload(proc)
        assert data['root'] == str(ROOT)
        assert data['parent'] == str(ROOT.parent)
        assert data['parent_idx'] < data['root_idx']
        assert data['out_dir'] == str(ROOT / 'notebooks')

    def test_real_loads_in_clean_env(self, tmp_path):
        proc = _run_loaded(REAL, "", tmp_path)
        assert proc.returncode == 0, proc.stderr

    def test_synth_constants(self, tmp_path):
        proc = _run_loaded(SYNTH, _PATH_TAIL, tmp_path)
        assert proc.returncode == 0, proc.stderr
        data = _payload(proc)
        assert data['root'] == str(ROOT)
        assert data['parent_idx'] < data['root_idx']


class TestPickleGuard:
    def test_normal_pickle_roundtrip(self, tmp_path):
        pkl = tmp_path / 'ok.pkl'
        pd.DataFrame({'a': [1.5, 2.5]}).to_pickle(pkl)
        tail = (f"obj = mod._load_pickle_checked(r'{pkl}', 't')\n"
                "print('P053_VALUE:' + repr(float(obj['a'].iloc[0])))")
        proc = _run_loaded(REAL, tail, tmp_path)
        assert proc.returncode == 0, proc.stderr
        assert 'P053_VALUE:1.5' in proc.stdout

    def test_unreadable_pickle_exits_2(self, tmp_path):
        bad = tmp_path / 'bad.pkl'
        bad.write_bytes(b'not a pickle')
        proc = _run_loaded(REAL, f"mod._load_pickle_checked(r'{bad}', 't')", tmp_path)
        assert proc.returncode == 2
        out = proc.stdout + proc.stderr
        assert '读取失败' in out and 'pandas' in out and '不会静默跳过' in out
        assert 'convert_legacy_pickles.py' in out
        # INV-3：turnover 必须走 helper，源码不得保留裸 read_pickle 降级入口
        src = REAL.read_text(encoding='utf-8')
        assert 'turnover_raw = _load_pickle_checked(' in src

    def test_missing_pickle_exits_2(self, tmp_path):
        missing = tmp_path / 'nope.pkl'
        proc = _run_loaded(REAL, f"mod._load_pickle_checked(r'{missing}', 't')", tmp_path)
        assert proc.returncode == 2
        assert '不存在' in (proc.stdout + proc.stderr)


def test_output_dir_constant(tmp_path):
    assert 'out_dir = _OUT_DIR' in REAL.read_text(encoding='utf-8')
    proc = _run_loaded(REAL, _PATH_TAIL, tmp_path)
    assert proc.returncode == 0, proc.stderr
    assert _payload(proc)['out_dir'] == str(ROOT / 'notebooks')


def test_stray_artifact_removed():
    rel = 'scripts/notebooks/ablation_real_results.json'
    assert not (ROOT / rel).exists()
    proc = subprocess.run(
        ['git', 'ls-files', '--error-unmatch', rel],
        cwd=str(ROOT), capture_output=True, text=True, timeout=60,
    )
    assert proc.returncode != 0, "文件仍被 git 跟踪"


def test_p052_legacy_states():
    lines = (ROOT / 'spec' / 'p052-rho-step-multifactor' / 'CHECKLIST.md').read_text(
        encoding='utf-8').splitlines()
    l3 = next(line for line in lines if line.startswith('| L-3 |'))
    l6 = next(line for line in lines if line.startswith('| L-6 |'))
    assert '已关闭' in l3
    assert 'blocked' in l6 and 'todo: trigger=' in l6


def test_version_and_cache_untouched():
    assert 'version = "3.18.2"' in (ROOT / 'pyproject.toml').read_text(encoding='utf-8')
    assert '__version__ = "3.18.2"' in (ROOT / '__init__.py').read_text(encoding='utf-8')
    assert 'v2.4.0-cache' in (ROOT / 'backtest' / 'cache_manager.py').read_text(encoding='utf-8')
```

**用例映射**

| ID | 测试方法 |
|---|---|
| T053-1 | `TestScriptPaths::test_real_constants` |
| T053-2 | `TestScriptPaths::test_real_loads_in_clean_env` |
| T053-3 | `TestScriptPaths::test_synth_constants`（常量/下标，不以 import 成败判红） |
| T053-4 | `TestPickleGuard::test_normal_pickle_roundtrip` |
| T053-5 | `TestPickleGuard::test_unreadable_pickle_exits_2` |
| T053-6 | `TestPickleGuard::test_missing_pickle_exits_2` |
| T053-7 | `test_output_dir_constant` |
| T053-8 | `test_stray_artifact_removed` |
| T053-9 | `test_p052_legacy_states`（`startswith('| L-3 |')` / `('| L-6 |')`，原文裸管道） |
| T053-10 | `test_version_and_cache_untouched` |

**红阶段（改动前）预期**：T053-1/3/4/5/6/7 红（`_PROJECT_ROOT` / `_REPO_PARENT` / `_load_pickle_checked` / `_OUT_DIR` 缺失 → 子进程 AttributeError）、T053-2 红（`ModuleNotFoundError`）、T053-8 红（文件仍存在）、T053-9 红（文档未更新）；**T053-10 绿（守护）**。

**绿阶段**：T053-1~10 全绿；既有全量 2654 不回归（预期 2664）。

---

## 4. 文档与台账

- P-052 CHECKLIST：L-3 行改为「已关闭：demo 未读取 `p_value_hac`（唯一 NaN→null 键）；全量回归覆盖（P-052 2654 / P-053 2664）」；L-6 行改为「blocked：`<!-- todo: trigger=数据侧给可读 UTR_turnover.pkl（pandas>=3 重导出，或 scripts/convert_legacy_pickles.py 生成兼容副本，或后续批次切换 _converted/price_volume_factors/UTR_turnover.parquet） -->`」。
- PROGRESS：P-053 行登记四文档 + 结果；P-052 行补遗留指针（L-6 已由 P-053 转 blocked，trigger 见 P-052 CHECKLIST L-6）。
- PROJECT_STATUS §2：P3 视图补 P-053 完成说明（与 PROGRESS 一致）；blockquote 待办范围改 `P-001 ~ P-053`。
- 不升版本 ⇒ 不新增 CHANGELOG 段（沿用 P-049 先例）；不新增 ADR。

---

## 5. 回退

见 DESIGN §6：2 个脚本 + 删除的 `scripts/notebooks/ablation_real_results.json` + 根 `notebooks/ablation_results.json` / `notebooks/ablation_real_results.json`（若手工重跑过）+ P-052 CHECKLIST + PROGRESS + PROJECT_STATUS + 新增测试 + spec 目录；无版本/缓存/数据变更。

---

## 6. 未决/遗留

| # | 项 | 处置 |
|---|---|---|
| L-1 | 真实工件本批不重跑（数据侧 pickle 不兼容；既有 `convert_legacy_pickles.py` 产物未切换读取，F-11） | 本批转 blocked + trigger（P-052 L-6）；恢复可取 pandas>=3 重导出 / 转换脚本兼容副本 / 后续切换 `_converted` parquet |
| L-2 | 其余 3 个 UTR 读取入口（F-10）未改 | 本批不处理；风险与消融脚本相同，后续如需可复用 `_load_pickle_checked` 模式 |
| L-3 | 真实脚本 docstring 参数（504/Top300）与常量（252/100）不一致 | 本批仅登记（F-9），不改口径 |
| L-4 | `scripts/` 非包，无法 `python -m` | 已否决 `-m` 方案；用例走 importlib |

---

## 7. 变更记录

| 版本 | 日期 | 变更 |
|---|---|---|
| 1.0 | 2026-12-15 | Step 5 初稿：I-1~I-10、代码骨架、T053-1~10、文档台账、回退、遗留 |
| 1.1 | 2026-12-15 | **Step 6 独立复核 PASS_WITH_FIXES（0×P1 / 1×P2 / 7×P3）处置**：P2-1 T053-3 改常量/下标断言并订正红预期；P3-1 I-2 位置统一为 `SEED` 之后；P3-2 补裸管道 `startswith` 原文；P3-3 helper 补 `timeout=300`/`encoding='utf-8'`/`PYTHONIOENCODING`；P3-4 I-7 补本地空目录处置；P3-5 回退补根 `notebooks/*.json`；P3-6 I-10 补 `P-001 ~ P-053`；P3-7 补 T053 全部可执行代码 |
| 1.2 | 2026-12-15 | **Step 8 独立复核 PASS_WITH_FIXES（0×P1 / 3×P2 / 8×P3）处置**：P2-2 T053-7 增源码断言 `out_dir = _OUT_DIR`；P3-2 T053-10 增源码断言「turnover 走 helper」；P3-3 T053-8 增 `git ls-files` 索引断言；P3-7 L-3 关闭文案改为「demo 未读取 `p_value_hac`」 |
| 1.3 | 2026-12-15 | **Step 10 独立审计 PASS_WITH_FIXES（0×P1 / 2×P2 / 6×P3）处置（文档侧）**：P2-2 源码断言归属由 T053-10 改记入 T053-5（与代码/CHECKLIST 一致）；P3-1 落点行号 I-3 改 L109、I-5 改 L274 |
| 1.4 | 2026-12-15 | **独立复审 PASS_WITH_FIXES（0×P1 / 2×P2 / 5×P3）处置**：P2-1 报错指引骨架补 `scripts/convert_legacy_pickles.py`、T053-5 增断言、L-6 trigger/L-1 文案同步；P2-2 PROGRESS P-052 行落实指针；P3 I-1/I-6 行号订正；基于设计升 DESIGN v1.5 |
