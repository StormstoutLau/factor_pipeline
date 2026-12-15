# -*- coding: utf-8 -*-
"""P-053: 消融脚本入口与真实工件可复现性（T053-1~10）

规格: spec/p053-ablation-artifact-repro/DESIGN.md v1.5 §5
验收: 本文件 10 例全绿 + 定向/全量回归 0 新增失败

说明: 所有「加载脚本」用例走子进程——tests/conftest.py 已把仓库根与父目录
插入 sys.path，进程内 import 在红阶段也会成功，无法检出入口路径缺陷。
"""

import json
import os
import subprocess
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
REAL = ROOT / 'scripts' / 'run_ablation_real.py'
SYNTH = ROOT / 'scripts' / 'run_ablation.py'


def _run_loaded(script, tail, tmp_path):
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
        [sys.executable, '-B', '-c', code],
        cwd=str(tmp_path), env=env,
        capture_output=True, text=True, encoding='utf-8', timeout=300,
    )


def _payload(proc):
    for line in proc.stdout.splitlines():
        if line.startswith('P053_JSON:'):
            return json.loads(line[len('P053_JSON:'):])
    raise AssertionError(
        f"无 P053_JSON 输出\nstdout={proc.stdout}\nstderr={proc.stderr}")


_PATH_TAIL = (
    "print('P053_JSON:' + json.dumps({"
    "'root': mod._PROJECT_ROOT, 'parent': mod._REPO_PARENT, "
    "'root_idx': sys.path.index(mod._PROJECT_ROOT), "
    "'parent_idx': sys.path.index(mod._REPO_PARENT), "
    "'out_dir': getattr(mod, '_OUT_DIR', None)}))"
)


class TestScriptPaths:
    def test_real_constants(self, tmp_path):
        """T053-1: 真实脚本路径常量与下标关系"""
        proc = _run_loaded(REAL, _PATH_TAIL, tmp_path)
        assert proc.returncode == 0, proc.stderr
        data = _payload(proc)
        assert data['root'] == str(ROOT)
        assert data['parent'] == str(ROOT.parent)
        assert data['parent_idx'] < data['root_idx']
        assert data['out_dir'] == str(ROOT / 'notebooks')

    def test_real_loads_in_clean_env(self, tmp_path):
        """T053-2: 真实脚本干净环境可加载（不依赖外部 PYTHONPATH）"""
        proc = _run_loaded(REAL, "", tmp_path)
        assert proc.returncode == 0, proc.stderr

    def test_synth_constants(self, tmp_path):
        """T053-3: 合成脚本路径常量与下标关系（红因 _REPO_PARENT 缺失）"""
        proc = _run_loaded(SYNTH, _PATH_TAIL, tmp_path)
        assert proc.returncode == 0, proc.stderr
        data = _payload(proc)
        assert data['root'] == str(ROOT)
        assert data['parent_idx'] < data['root_idx']


class TestPickleGuard:
    def test_normal_pickle_roundtrip(self, tmp_path):
        """T053-4: 正常 pickle 读取与旧行为一致"""
        pkl = tmp_path / 'ok.pkl'
        pd.DataFrame({'a': [1.5, 2.5]}).to_pickle(pkl)
        tail = (f"obj = mod._load_pickle_checked(r'{pkl}', 't')\n"
                "print('P053_VALUE:' + repr(float(obj['a'].iloc[0])))")
        proc = _run_loaded(REAL, tail, tmp_path)
        assert proc.returncode == 0, proc.stderr
        assert 'P053_VALUE:1.5' in proc.stdout

    def test_unreadable_pickle_exits_2(self, tmp_path):
        """T053-5: 不可读 → exit 2 + 指引；turnover 必须走 helper"""
        src = REAL.read_text(encoding='utf-8')
        assert 'turnover_raw = _load_pickle_checked(' in src
        bad = tmp_path / 'bad.pkl'
        bad.write_bytes(b'not a pickle')
        proc = _run_loaded(
            REAL, f"mod._load_pickle_checked(r'{bad}', 't')", tmp_path)
        assert proc.returncode == 2
        out = proc.stdout + proc.stderr
        assert '读取失败' in out
        assert 'pandas' in out
        assert 'convert_legacy_pickles.py' in out
        assert '不会静默跳过' in out

    def test_missing_pickle_exits_2(self, tmp_path):
        """T053-6: 缺失 → exit 2 + 指引"""
        missing = tmp_path / 'nope.pkl'
        proc = _run_loaded(
            REAL, f"mod._load_pickle_checked(r'{missing}', 't')", tmp_path)
        assert proc.returncode == 2
        assert '不存在' in (proc.stdout + proc.stderr)


def test_output_dir_constant(tmp_path):
    """T053-7: 输出目录常量与实际接线"""
    assert 'out_dir = _OUT_DIR' in REAL.read_text(encoding='utf-8')
    proc = _run_loaded(REAL, _PATH_TAIL, tmp_path)
    assert proc.returncode == 0, proc.stderr
    assert _payload(proc)['out_dir'] == str(ROOT / 'notebooks')


def test_stray_artifact_removed():
    """T053-8: 误生成工件已删（工作区 + git 索引）"""
    rel = 'scripts/notebooks/ablation_real_results.json'
    assert not (ROOT / rel).exists()
    proc = subprocess.run(
        ['git', 'ls-files', '--error-unmatch', rel],
        cwd=str(ROOT), capture_output=True, text=True, timeout=60,
    )
    assert proc.returncode != 0, "文件仍被 git 跟踪"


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


def test_version_and_cache_untouched():
    """T053-10: 版本/缓存零变更（守护）"""
    assert 'version = "3.18.3"' in (ROOT / 'pyproject.toml').read_text(encoding='utf-8')
    assert '__version__ = "3.18.3"' in (ROOT / '__init__.py').read_text(encoding='utf-8')
    assert 'v2.4.0-cache' in (
        ROOT / 'backtest' / 'cache_manager.py').read_text(encoding='utf-8')
