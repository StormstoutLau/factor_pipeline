# 实施：真实工件闭环 + UTR 兼容收口（P-054）

---
id: p054-real-artifact-closure-IMPLEMENTATION
type: implementation
version: 1.4
status: verified
date: 2026-12-15
depends: [p054-real-artifact-closure-DESIGN]
upstream: [p053-ablation-artifact-repro-CHECKLIST]
---

> **基于设计**：[DESIGN.md](./DESIGN.md) **v1.5 verified**（Step 4/6/8 复核均 PASS_WITH_FIXES 且已处置；v1.4 = Step 9 实测同步；v1.5 = Step 10 行号订正）
> **档位**：T1；**版本**：不升（3.18.2）
> **落地文件**：`scripts/run_ablation_real.py`、`scripts/verify_layer3_real.py`、`scripts/test_more_factors.py`、`tests/test_p053_ablation_artifact_repro.py`（仅 T053-9）、新增 `tests/test_p054_real_artifact_closure.py`、`notebooks/ablation_real_results.json`、P-052/P-053 CHECKLIST、PROGRESS、PROJECT_STATUS

---

## 1. 落点

| # | 文件 | 位置 | 改动 |
|---|---|---|---|
| I-1 | `scripts/run_ablation_real.py` | docstring 当前 L9-L10 / L18（改动前 L9 / L17） | 数据源注明 `_converted` parquet 优先 + 原 `.pkl` 回退；参数改 `252 个交易日 (~1年), Top100 市值股票` |
| I-2 | 同上 | 常量区 `DATA_ROOT` 之后（当前 L41） | 新增 `CONVERTED_ROOT = os.path.join(DATA_ROOT, '_converted')` |
| I-3 | 同上 | `_load_pickle_checked` 之后（当前 L67-L95） | 新增 `_load_parquet_checked(path,label)` 与 `_load_turnover_source(converted_root=CONVERTED_ROOT, data_root=DATA_ROOT)`（内含字面量 `turnover_raw = _load_pickle_checked(`） |
| I-4 | 同上 | `load_real_data` 调用点（当前 L143；改动前 L110-L113） | 4 行 `_load_pickle_checked(...)` 调用 → `turnover_raw = _load_turnover_source()` |
| I-5 | 同上 | `Saved:` 打印（当前 L340；改动前 L310） | `Saved:` 打印改由 `out_dir` 拼接（单行） |
| I-6 | `scripts/verify_layer3_real.py` | bootstrap 当前 L4-L9 / `CONVERTED_ROOT` L14 / `load_turnover` L36-L52（改动前 L1-L7 / L28-L30） | 双路径 sys.path bootstrap；新增 `CONVERTED_ROOT`、`_read_pickle_with_guidance`、`load_turnover`；顶层执行代码收进 `main()` + `__main__` 守卫；turnover 改调 `load_turnover()` |
| I-7 | `scripts/test_more_factors.py` | bootstrap 当前 L9-L14 / helper L24-L58 / 调用点 L108（改动前 L5-L16 / L65） | 双路径 sys.path bootstrap；新增 `CONVERTED_ROOT`、`_read_pickle_with_guidance`、`load_turnover`；`build_factors` 改调 `load_turnover()` |
| I-8 | `tests/test_p053_ablation_artifact_repro.py` | T053-9（当前 L138-L148） | T053-9 改为断言 L-6 含「已关闭」「P-054」，保留 L-3 断言 |
| I-9 | `tests/test_p054_real_artifact_closure.py` | 新建 | T054-1~15 |
| I-10 | `notebooks/ablation_real_results.json` | 重跑产物 | 更新为新 schema（`rho_step_by_config` + NaN→null）；实测记录 `data_info`、条目数、`p_value_hac` null 处（不预设数量）；`notebooks/ablation_real_report.md` 验证后删除（不跟踪；Step 9 实测因既有 `generate_report()` 签名不匹配未生成，见 CHECKLIST §3.3） |
| I-11 | `spec/p052-rho-step-multifactor/CHECKLIST.md` | 版本 1.1→1.2；L-6 行 + L51/L66/L101 历史引用 + L100 订正 + §9 | L-6 整格替换为已关闭（P-054）并删除旧 `blocked`/`todo: trigger=`（新文案不得含这两个字面量）；L51/L66/L101 的「L-5」历史误标订正为 L-6 并注明已关闭；L100 的「L-6」订正为 L-7（合成工件重跑）；§9 追加变更记录（§8 是 Step 10 审计） |
| I-12 | `spec/p053-ablation-artifact-repro/CHECKLIST.md` | 版本 1.3→1.4（Step 10 审计 P3-1 后升 v1.5）；L-1/L-2/L-3/L-5 行 + L30/L46 注记 + §8 | 标记已关闭（P-054）（L-2 写明两脚本收口、p030 已 `_converted` 默认零改动）；L-4 保留；L30/L46 加注「L-6 已由 P-054 关闭；真实工件已重跑刷新」；§8 记录 |
| I-13 | `docs/PROGRESS.md` / `docs/PROJECT_STATUS.md` | 既有 P-054 行（L76，就地编辑不重复追加）/ §2 | P-054 行 done + 四文档版本引用（RESEARCH v1.1 / DESIGN v1.5 / IMPLEMENTATION v1.4 / CHECKLIST v1.4）；P-052 行遗留指针改「L-6 已由 P-054 关闭」；PROJECT_STATUS §2 范围 `P-001 ~ P-054` + P3 视图补 P-054 |

---

## 2. 代码骨架

### 2.1 `run_ablation_real.py`（I-1~I-5）

docstring L9 起：

```text
- E:/Ashare_data/market_data/stock_return.pkl — 日频收益 (fwd_returns)
- E:/Ashare_data/market_data/market_value.csv — 市值 (股票筛选)
- E:/Ashare_data/market_data/stock_ind.pkl — 行业分类
- E:/Ashare_data/_converted/price_volume_factors/UTR_turnover.parquet — 月频换手率（优先；由 convert_legacy_pickles.py 转出）
- E:/Ashare_data/price_volume_factors/UTR_turnover.pkl — 月频换手率（原 pickle，parquet 不存在时回退）
```

L17 → `- 252 个交易日 (~1年), Top100 市值股票`。

常量区：

```python
DATA_ROOT = r"E:\Ashare_data"
CONVERTED_ROOT = os.path.join(DATA_ROOT, '_converted')
N_PERIODS = 252  # ~1 year daily
TOP_N = 100       # Top 100 stocks
SEED = 42
_OUT_DIR = os.path.join(_PROJECT_ROOT, 'notebooks')
```

helper（置于 `_load_pickle_checked` 之后）：

```python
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

`load_real_data` L110-L113 替换为：

```python
    turnover_raw = _load_turnover_source()
```

L310 打印替换为（单行）：

```python
    print(f"\nSaved: {os.path.join(out_dir, 'ablation_real_results.json')} + {os.path.join(out_dir, 'ablation_real_report.md')}")
```

### 2.2 `verify_layer3_real.py`（I-6）

```python
"""Layer 3 真实 A 股数据验证 — FactorHealthDiagnoser on 3 real factors"""
import os, sys, numpy as np, pandas as pd

_HERE = os.path.dirname(os.path.abspath(__file__))
_PROJECT_ROOT = os.path.dirname(_HERE)          # 仓库根（也是包目录）
_REPO_PARENT = os.path.dirname(_PROJECT_ROOT)   # 包父目录，供 import factor_pipeline
for _path in (_PROJECT_ROOT, _REPO_PARENT):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from factor_pipeline.modules.factor_health import FactorHealthDiagnoser

DATA_ROOT = r"E:\Ashare_data"
CONVERTED_ROOT = os.path.join(DATA_ROOT, "_converted")
N_PERIODS, TOP_N = 231, 100


def _read_pickle_with_guidance(path, label="换手率数据"):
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


def load_turnover(converted_root=CONVERTED_ROOT, data_root=DATA_ROOT):
    """优先读 _converted parquet；不存在回退原 pkl；缺失/不可读 exit 2。"""
    parquet_path = os.path.join(converted_root, "price_volume_factors",
                                "UTR_turnover.parquet")
    if os.path.exists(parquet_path):
        try:
            return pd.read_parquet(parquet_path)
        except Exception as exc:
            print(f"[ERROR] 换手率数据 读取失败: {parquet_path}")
            print(f"        异常: {type(exc).__name__}: {exc}")
            print("        处理: 可运行 python scripts/convert_legacy_pickles.py --force 重新生成 _converted parquet；"
                  "本脚本不会静默跳过 turnover 因子。")
            sys.exit(2)
    return _read_pickle_with_guidance(
        os.path.join(data_root, "price_volume_factors", "UTR_turnover.pkl"),
        "换手率数据",
    )


def main():
    print("Loading A-share data...")
    # ...原 L10-L24（至 fw = returns.shift(-1)）原样移入...
    factors = {
        'momentum_1m': log_ret.rolling(21, min_periods=10).sum().iloc[21:],
        'volatility_1m': returns.rolling(21).std().iloc[21:] * np.sqrt(252),
        'turnover': load_turnover().pipe(
            lambda d: d.sort_index() if hasattr(d.index, 'sort_values') else d
        ).reindex(columns=available).reindex(returns.index, method='ffill').iloc[21:],
    }
    # ...原 L33-L66 对齐/诊断/打印原样移入...


if __name__ == '__main__':
    main()
```

### 2.3 `test_more_factors.py`（I-7）

```python
import os, sys
import numpy as np
import pandas as pd

_HERE = os.path.dirname(os.path.abspath(__file__))
_PROJECT_ROOT = os.path.dirname(_HERE)
_REPO_PARENT = os.path.dirname(_PROJECT_ROOT)
for _path in (_PROJECT_ROOT, _REPO_PARENT):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from factor_pipeline.modules.statistical_classifier import StatisticalClassifier

DATA_ROOT = r"E:\Ashare_data"
CONVERTED_ROOT = os.path.join(DATA_ROOT, "_converted")
N_PERIODS = 231
TOP_N = 100
```

新增与 §2.2 完全同文的 `_read_pickle_with_guidance` / `load_turnover`；`build_factors` 内：

```python
    turnover_raw = load_turnover()
```

### 2.4 `tests/test_p053_ablation_artifact_repro.py`（I-8）

```python
def test_p052_legacy_states():
    """T053-9: P-052 L-3 关闭 / L-6 已由 P-054 关闭"""
    lines = (ROOT / 'spec' / 'p052-rho-step-multifactor' / 'CHECKLIST.md').read_text(
        encoding='utf-8').splitlines()
    l3 = next(line for line in lines if line.startswith('| L-3 |'))
    l6 = next(line for line in lines if line.startswith('| L-6 |'))
    assert '已关闭' in l3
    assert '已关闭' in l6
    assert 'P-054' in l6
    assert 'blocked' not in l6
    assert 'todo: trigger=' not in l6
```

---

## 3. 测试计划（TDD）

新建 `tests/test_p054_real_artifact_closure.py`：

```python
# -*- coding: utf-8 -*-
"""P-054: 真实工件闭环 + UTR 兼容收口（T054-1~15）

规格: spec/p054-real-artifact-closure/DESIGN.md v1.5 §5
验收: 本文件 15 例 + T053-1~10 全绿；全量回归 0 新增失败
"""

import ast
import json
import os
import subprocess
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
REAL = ROOT / 'scripts' / 'run_ablation_real.py'
LAYER3 = ROOT / 'scripts' / 'verify_layer3_real.py'
MORE = ROOT / 'scripts' / 'test_more_factors.py'
ARTIFACT = ROOT / 'notebooks' / 'ablation_real_results.json'
P052_CL = ROOT / 'spec' / 'p052-rho-step-multifactor' / 'CHECKLIST.md'
P053_CL = ROOT / 'spec' / 'p053-ablation-artifact-repro' / 'CHECKLIST.md'


def _run_loaded(script: Path, tail: str, tmp_path: Path) -> subprocess.CompletedProcess:
    code = (
        "import importlib.util as u, sys, json\n"
        f"spec = u.spec_from_file_location('p054_mod', r'{script}')\n"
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
        if line.startswith('P054_JSON:'):
            return json.loads(line[len('P054_JSON:'):])
    raise AssertionError(f"无 P054_JSON 输出\nstdout={proc.stdout}\nstderr={proc.stderr}")


def _write_turnover_pair(tmp_path: Path, parquet_val=9.0, pkl_val=1.0,
                         with_parquet=True, with_pkl=True):
    conv = tmp_path / 'conv'
    data = tmp_path / 'data'
    (conv / 'price_volume_factors').mkdir(parents=True, exist_ok=True)
    (data / 'price_volume_factors').mkdir(parents=True, exist_ok=True)
    idx = pd.to_datetime(['2020-01-31'])
    if with_parquet:
        pd.DataFrame({'000001': [parquet_val]}, index=idx).to_parquet(
            conv / 'price_volume_factors' / 'UTR_turnover.parquet')
    if with_pkl:
        pd.DataFrame({'000001': [pkl_val]}, index=idx).to_pickle(
            data / 'price_volume_factors' / 'UTR_turnover.pkl')
    return conv, data


def _write_bytes(root: Path, rel: str, raw: bytes) -> Path:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(raw)
    return p


def _preferred_tail(conv: Path, data: Path) -> str:
    return (
        f"df = mod._load_turnover_source(r'{conv}', r'{data}')\n"
        "print('P054_JSON:' + json.dumps({'v': float(df.iloc[0, 0])}))"
    )


class TestRealTurnoverSource:
    def test_parquet_preferred(self, tmp_path):
        """T054-1"""
        conv, data = _write_turnover_pair(tmp_path)
        proc = _run_loaded(REAL, _preferred_tail(conv, data), tmp_path)
        assert proc.returncode == 0, proc.stderr + proc.stdout
        assert _payload(proc)['v'] == 9.0

    def test_pickle_fallback(self, tmp_path):
        """T054-2"""
        conv, data = _write_turnover_pair(tmp_path, with_parquet=False)
        proc = _run_loaded(REAL, _preferred_tail(conv, data), tmp_path)
        assert proc.returncode == 0, proc.stderr + proc.stdout
        assert _payload(proc)['v'] == 1.0

    def test_corrupt_parquet_exits_2(self, tmp_path):
        """T054-3"""
        conv = tmp_path / 'conv'
        data = tmp_path / 'data'
        _write_bytes(conv, 'price_volume_factors/UTR_turnover.parquet', b'bad parquet')
        _write_turnover_pair(tmp_path, with_parquet=False)
        proc = _run_loaded(REAL, _preferred_tail(conv, data), tmp_path)
        assert proc.returncode == 2, proc.stderr + proc.stdout
        out = proc.stdout + proc.stderr
        assert '读取失败' in out and 'convert_legacy_pickles.py' in out
        assert '不会静默跳过' in out

    def test_parquet_roundtrip_and_missing(self, tmp_path):
        """T054-4"""
        pq = tmp_path / 'ok.parquet'
        pd.DataFrame({'a': [1.5, 2.5]}).to_parquet(pq)
        tail = (f"df = mod._load_parquet_checked(r'{pq}', 't')\n"
                "print('P054_JSON:' + json.dumps({'v': float(df['a'].iloc[0])}))")
        proc = _run_loaded(REAL, tail, tmp_path)
        assert proc.returncode == 0, proc.stderr + proc.stdout
        assert _payload(proc)['v'] == 1.5
        missing = tmp_path / 'nope.parquet'
        proc = _run_loaded(
            REAL, f"mod._load_parquet_checked(r'{missing}', 't')", tmp_path)
        assert proc.returncode == 2
        assert '不存在' in (proc.stdout + proc.stderr)

    def test_source_contracts(self):
        """T054-5"""
        src = REAL.read_text(encoding='utf-8')
        assert 'turnover_raw = _load_pickle_checked(' in src
        assert 'turnover_raw = _load_turnover_source()' in src
        assert 'os.path.join(out_dir' in src
        doc = ast.get_docstring(ast.parse(src)) or ''
        assert '_converted' in doc and 'parquet' in doc and '回退' in doc
        assert 'UTR_turnover.parquet' in doc and 'UTR_turnover.pkl' in doc
        assert '252 个交易日' in doc and 'Top100' in doc
        assert '504 个交易日' not in doc and 'Top300' not in doc
        saved_lines = [line for line in src.splitlines() if 'Saved:' in line]
        assert saved_lines
        assert all('out_dir' in line for line in saved_lines)
        assert 'Saved: notebooks/' not in src

    def test_both_missing_exits_2(self, tmp_path):
        """T054-10"""
        conv = tmp_path / 'no_conv'
        data = tmp_path / 'no_data'
        (conv / 'price_volume_factors').mkdir(parents=True, exist_ok=True)
        (data / 'price_volume_factors').mkdir(parents=True, exist_ok=True)
        proc = _run_loaded(REAL, _preferred_tail(conv, data), tmp_path)
        assert proc.returncode == 2
        assert '不存在' in (proc.stdout + proc.stderr)


class TestLayer3Turnover:
    def test_import_prefers_parquet_and_fallback(self, tmp_path):
        """T054-6"""
        conv, data = _write_turnover_pair(tmp_path)
        empty_conv = tmp_path / 'empty_conv'
        tail = (
            "assert callable(mod.main), 'main 不可调用'\n"
            f"a = mod.load_turnover(r'{conv}', r'{data}')\n"
            f"b = mod.load_turnover(r'{empty_conv}', r'{data}')\n"
            "print('P054_JSON:' + json.dumps({'a': float(a.iloc[0, 0]), 'b': float(b.iloc[0, 0])}))"
        )
        proc = _run_loaded(LAYER3, tail, tmp_path)
        assert proc.returncode == 0, proc.stderr + proc.stdout
        assert _payload(proc) == {'a': 9.0, 'b': 1.0}
        assert 'Loading A-share data' not in proc.stdout
        src = LAYER3.read_text(encoding='utf-8')
        assert 'load_turnover().pipe(' in src
        assert "if __name__ == '__main__':" in src

    def test_error_branches(self, tmp_path):
        """T054-7"""
        # 损坏 parquet
        conv, data = _write_turnover_pair(tmp_path / 'a', with_parquet=False)
        _write_bytes(conv, 'price_volume_factors/UTR_turnover.parquet', b'bad parquet')
        proc = _run_loaded(
            LAYER3, f"mod.load_turnover(r'{conv}', r'{data}')", tmp_path)
        assert proc.returncode == 2
        out = proc.stdout + proc.stderr
        assert '读取失败' in out and 'convert_legacy_pickles.py' in out
        assert '不会静默跳过' in out
        # 双缺失
        conv2 = tmp_path / 'b' / 'conv'
        data2 = tmp_path / 'b' / 'data'
        (conv2 / 'price_volume_factors').mkdir(parents=True, exist_ok=True)
        (data2 / 'price_volume_factors').mkdir(parents=True, exist_ok=True)
        proc = _run_loaded(
            LAYER3, f"mod.load_turnover(r'{conv2}', r'{data2}')", tmp_path)
        assert proc.returncode == 2
        assert '不存在' in (proc.stdout + proc.stderr)
        # pkl 不可读
        conv3, data3 = _write_turnover_pair(tmp_path / 'c', with_parquet=False,
                                            with_pkl=False)
        _write_bytes(data3, 'price_volume_factors/UTR_turnover.pkl', b'not a pickle')
        proc = _run_loaded(
            LAYER3, f"mod.load_turnover(r'{conv3}', r'{data3}')", tmp_path)
        assert proc.returncode == 2
        out = proc.stdout + proc.stderr
        assert 'pandas' in out and 'convert_legacy_pickles.py' in out
        assert '不会静默跳过' in out


class TestMoreFactorsTurnover:
    def test_prefers_parquet_and_fallback(self, tmp_path):
        """T054-8"""
        conv, data = _write_turnover_pair(tmp_path)
        empty_conv = tmp_path / 'empty_conv'
        tail = (
            f"a = mod.load_turnover(r'{conv}', r'{data}')\n"
            f"b = mod.load_turnover(r'{empty_conv}', r'{data}')\n"
            "print('P054_JSON:' + json.dumps({'a': float(a.iloc[0, 0]), 'b': float(b.iloc[0, 0])}))"
        )
        proc = _run_loaded(MORE, tail, tmp_path)
        assert proc.returncode == 0, proc.stderr + proc.stdout
        assert _payload(proc) == {'a': 9.0, 'b': 1.0}
        assert 'turnover_raw = load_turnover()' in MORE.read_text(encoding='utf-8')

    def test_error_branches(self, tmp_path):
        """T054-9"""
        conv, data = _write_turnover_pair(tmp_path / 'a', with_parquet=False)
        _write_bytes(conv, 'price_volume_factors/UTR_turnover.parquet', b'bad parquet')
        proc = _run_loaded(
            MORE, f"mod.load_turnover(r'{conv}', r'{data}')", tmp_path)
        assert proc.returncode == 2
        out = proc.stdout + proc.stderr
        assert '读取失败' in out and 'convert_legacy_pickles.py' in out
        assert '不会静默跳过' in out
        conv2 = tmp_path / 'b' / 'conv'
        data2 = tmp_path / 'b' / 'data'
        (conv2 / 'price_volume_factors').mkdir(parents=True, exist_ok=True)
        (data2 / 'price_volume_factors').mkdir(parents=True, exist_ok=True)
        proc = _run_loaded(
            MORE, f"mod.load_turnover(r'{conv2}', r'{data2}')", tmp_path)
        assert proc.returncode == 2
        assert '不存在' in (proc.stdout + proc.stderr)
        conv3, data3 = _write_turnover_pair(tmp_path / 'c', with_parquet=False,
                                            with_pkl=False)
        _write_bytes(data3, 'price_volume_factors/UTR_turnover.pkl', b'not a pickle')
        proc = _run_loaded(
            MORE, f"mod.load_turnover(r'{conv3}', r'{data3}')", tmp_path)
        assert proc.returncode == 2
        out = proc.stdout + proc.stderr
        assert 'pandas' in out and 'convert_legacy_pickles.py' in out
        assert '不会静默跳过' in out


def _strict_load(raw: str):
    def reject(value):
        raise ValueError(f"非法 JSON 常量: {value}")
    return json.loads(raw, parse_constant=reject)


def _assert_leaf(v):
    if v is None:
        return
    assert isinstance(v, (int, float)) and not isinstance(v, bool)


def test_real_artifact_contract():
    """T054-11"""
    raw = ARTIFACT.read_text(encoding='utf-8')
    assert 'NaN' not in raw
    data = _strict_load(raw)
    assert set(data) == {
        'data_info', 'b3_baseline', 'l1_contributions', 'l1_n_significant',
        'l2_n_comparisons', 'rho_step_by_config',
    }
    assert isinstance(data['data_info'], dict) and data['data_info']
    assert isinstance(data['b3_baseline'], dict) and data['b3_baseline']
    assert isinstance(data['l1_contributions'], list) and data['l1_contributions']
    rho = data['rho_step_by_config']
    assert isinstance(rho, dict) and rho
    for payload in rho.values():
        assert isinstance(payload, dict)
        assert set(payload) == {'rho_step', 'rho_step_by_factor'}
        assert isinstance(payload['rho_step'], dict)
        assert isinstance(payload['rho_step_by_factor'], dict)
        for v in payload['rho_step'].values():
            _assert_leaf(v)
        for by_factor in payload['rho_step_by_factor'].values():
            assert isinstance(by_factor, dict)
            for v in by_factor.values():
                _assert_leaf(v)
    for c in data['l1_contributions']:
        assert set(c) == {
            'module', 'delta_ic', 'delta_sharpe', 'ic_impact_pct',
            'sharpe_impact_pct', 'p_value_hac', 'p_value_bootstrap',
            'is_significant',
        }
        _assert_leaf(c['p_value_hac'])
    assert 'turnover' in data['data_info']['factor_names']
    json.dumps(data, allow_nan=False)


def test_report_md_not_tracked():
    """T054-12（守护）"""
    rel = 'notebooks/ablation_real_report.md'
    proc = subprocess.run(
        ['git', 'ls-files', '--error-unmatch', rel],
        cwd=str(ROOT), capture_output=True, text=True, timeout=60,
    )
    assert proc.returncode == 1, f"returncode={proc.returncode}"


def _row(path: Path, prefix: str) -> str:
    lines = path.read_text(encoding='utf-8').splitlines()
    return next(line for line in lines if line.startswith(prefix))


def test_legacy_leftovers_closed():
    """T054-13"""
    l6 = _row(P052_CL, '| L-6 |')
    assert '已关闭' in l6 and 'P-054' in l6
    assert 'blocked' not in l6 and 'todo: trigger=' not in l6
    for lid in ('L-1', 'L-2', 'L-3', 'L-5'):
        row = _row(P053_CL, f'| {lid} |')
        assert '已关闭' in row and 'P-054' in row
    l4 = _row(P053_CL, '| L-4 |')
    assert '已关闭' not in l4
    assert 'L-6 已由 P-054 关闭' in P053_CL.read_text(encoding='utf-8')
    progress = (ROOT / 'docs' / 'PROGRESS.md').read_text(encoding='utf-8')
    p054 = next(line for line in progress.splitlines() if line.startswith('| P-054 |'))
    assert '| done |' in p054
    status = (ROOT / 'docs' / 'PROJECT_STATUS.md').read_text(encoding='utf-8')
    assert 'P-001 ~ P-054' in status


def test_version_and_cache_untouched():
    """T054-14（守护）"""
    assert 'version = "3.18.2"' in (ROOT / 'pyproject.toml').read_text(encoding='utf-8')
    assert '__version__ = "3.18.2"' in (ROOT / '__init__.py').read_text(encoding='utf-8')
    assert 'v2.4.0-cache' in (
        ROOT / 'backtest' / 'cache_manager.py').read_text(encoding='utf-8')


def test_p030_already_uses_converted():
    """T054-15（守护）"""
    src = (ROOT / 'scripts' / 'p030_ipca_bayes_research.py').read_text(encoding='utf-8')
    assert '_converted' in src
    assert 'default=r"E:\\Ashare_data\\_converted"' in src
    assert 'if path.suffix.lower() == ".parquet":' in src
    assert 'return pd.read_parquet(path)' in src
```

**用例映射**

| ID | 测试方法 |
|---|---|
| T054-1 | `TestRealTurnoverSource::test_parquet_preferred` |
| T054-2 | `TestRealTurnoverSource::test_pickle_fallback` |
| T054-3 | `TestRealTurnoverSource::test_corrupt_parquet_exits_2` |
| T054-4 | `TestRealTurnoverSource::test_parquet_roundtrip_and_missing` |
| T054-5 | `TestRealTurnoverSource::test_source_contracts` |
| T054-6 | `TestLayer3Turnover::test_import_prefers_parquet_and_fallback` |
| T054-7 | `TestLayer3Turnover::test_error_branches` |
| T054-8 | `TestMoreFactorsTurnover::test_prefers_parquet_and_fallback` |
| T054-9 | `TestMoreFactorsTurnover::test_error_branches` |
| T054-10 | `TestRealTurnoverSource::test_both_missing_exits_2` |
| T054-11 | `test_real_artifact_contract` |
| T054-12 | `test_report_md_not_tracked` |
| T054-13 | `test_legacy_leftovers_closed` |
| T054-14 | `test_version_and_cache_untouched` |
| T054-15 | `test_p030_already_uses_converted` |

**红阶段（改动前）预期**：T054-1~11、T054-13 红（`_load_turnover_source`/`_load_parquet_checked`/`load_turnover`/`main` 缺失 → 子进程 AttributeError 或 JSON 契约失败 / 文档未关闭）；T054-12/14/15 守护型绿。

**绿阶段**：T054-1~15 全绿；T053-1~10（T053-9 已更新）全绿；全量 2664+15=2679 不回归（预期）。

---

## 4. 文档与台账

- `spec/p052-rho-step-multifactor/CHECKLIST.md`：
  - 版本 1.1 → 1.2；L-6 行（L127）**整格替换**为「**已关闭**（P-054）：`_converted/price_volume_factors/UTR_turnover.parquet` 重跑真实工件完成；`p_value_hac` 等无 NaN 字面量」（**新文案不得含 `blocked` / `todo: trigger=` 字面量**，删除旧注释）；实测 `data_info`、`l1_contributions` 条目数、`p_value_hac` null 处以本次重跑实测记录（不预设数量；旧工件 6 处 NaN 仅作历史事实说明）；与旧 v3.1.0 工件的指标差异在 P-053/PROGRESS 披露。
  - L51 / L66 / L101 的「L-5」为真实工件历史误标（实际 L-6），订正为 L-6 并注明「已关闭（P-054）」；L100 的「L-6」订正为 L-7（合成工件重跑）。
  - §9 追加变更记录（注意 §8 是 Step 10 独立审计，不是变更记录）。
- `spec/p053-ablation-artifact-repro/CHECKLIST.md`：版本 1.3 → 1.4；L-1/L-2/L-3/L-5 → 「**已关闭**（P-054）」（L-2 写明 `verify_layer3_real.py` / `test_more_factors.py` 同构收口、`p030` 已 `_converted` 默认零改动）；L-4 保留；L30/L46 加注「L-6 已由 P-054 关闭；真实工件已重跑刷新」；§8 追加变更记录。
- `docs/PROGRESS.md`：就地编辑既有 P-054 行（L76，不重复追加）为 done + 证据（文档版本 RESEARCH v1.1 / DESIGN v1.5 / IMPLEMENTATION v1.4 / CHECKLIST v1.4、T054 计数、定向、全量、工件实测）；P-052 行遗留指针改「L-6 已由 P-054 关闭」。
- `docs/PROJECT_STATUS.md`：§2 待办范围 `P-001 ~ P-054`；P3 视图补 P-054 完成说明。
- 不升版本 ⇒ 不新增 CHANGELOG 段（沿用 P-053 先例）；不新增 ADR。
- **INV-5 零变更核验**：提交前执行 `git diff --stat` 并记录，确认仅 3 个脚本 + P-053 测试 + 新测试 + `notebooks/ablation_real_results.json` + 文档/台账；`backtest/`、`factor_pipeline/` 生产文件、`requirements.*` 零变化。

---

## 5. 回退

见 DESIGN §6：3 个脚本 + `notebooks/ablation_real_results.json` + `tests/test_p053_ablation_artifact_repro.py` + P-052/P-053 CHECKLIST + PROGRESS + PROJECT_STATUS + 新增 `tests/test_p054_real_artifact_closure.py` + spec 目录；删除本地 `notebooks/ablation_real_report.md`；无版本/缓存/数据变更。

---

## 6. 未决/遗留

| # | 项 | 处置 |
|---|---|---|
| L-1 | P-053 L-4（`scripts/` 非包、`python -m` 否决） | 保留既定决定，不处理 |
| L-2 | `test_more_factors.py` 的 `financial_factors/*.pkl` 未探针/不改 | 超出 UTR 范围，维持原状 |
| L-3 | 重跑真实工件指标与旧 v3.1.0 工件可能不同 | CHECKLIST 实测披露；不要求逐键相同 |
| L-4 | `notebooks/ablation_real_report.md` 为本地生成不跟踪 | 验证后删除；T054-12 断言未跟踪 |

---

## 7. 变更记录

| 版本 | 日期 | 变更 |
|---|---|---|
| 1.0 | 2026-12-15 | Step 5 初稿：I-1~I-13、代码骨架、T054-1~15 全文、文档台账、回退、遗留 |
| 1.1 | 2026-12-15 | **Step 6 独立复核 PASS_WITH_FIXES（0×P1 / 2×P2 / 5×P3）处置**：P2-1 §4 删除预设 null 数量并明确实测记录项；P2-2 P-052 CHECKLIST 历史引用 L51/L66/L101→L-6、L100→L-7 订正；P3 T054-5 增 doc 文件名断言、T054-6 增「不执行主流程」断言、T053-9 增无 blocked/todo 残留断言、INV-5 git diff 核验、main 注释行号、PROGRESS 既有行就地编辑 |
| 1.2 | 2026-12-15 | **Step 8 独立复核 PASS_WITH_FIXES（0×P1 / 4×P2 / 7×P3）处置**：P2-1 T054-6/8 增脚本接线源码断言；P2-2 P-052 变更记录改 §9 并升 v1.2；P2-3 T054-13 增 PROGRESS/PROJECT_STATUS 断言；P2-4 P-053 CHECKLIST L30/L46 加注；P3 T054-11 加强、T054-13 增 P-053 注记、I-12 版本/注记、文档节号与版本订正 |
| 1.3 | 2026-12-15 | **Step 9 实测同步**：I-10 记录报告 md 因既有 `generate_report()` 签名不匹配未生成（不在范围）；I-13 / §4 文档版本引用同步为 DESIGN v1.4 / IMPLEMENTATION v1.3 / CHECKLIST v1.3 |
| 1.4 | 2026-12-15 | **Step 10 独立只读审计 P3-2/P3-3 处置**：测试骨架规格引用改为 DESIGN v1.5；I-1~I-8 位置改为「当前行号 + 改动前位置」消除漂移；I-12/I-13/§4 文档版本引用同步为 DESIGN v1.5 / IMPLEMENTATION v1.4 / CHECKLIST v1.4（P-053 随 P3-1 升 v1.5） |
