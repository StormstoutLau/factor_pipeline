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
    assert 'P-001 ~ P-055' in status


def test_version_and_cache_untouched():
    """T054-14（守护）"""
    assert 'version = "3.19.0"' in (ROOT / 'pyproject.toml').read_text(encoding='utf-8')
    assert '__version__ = "3.19.0"' in (ROOT / '__init__.py').read_text(encoding='utf-8')
    assert 'v2.4.0-cache' in (
        ROOT / 'backtest' / 'cache_manager.py').read_text(encoding='utf-8')


def test_p030_already_uses_converted():
    """T054-15（守护）"""
    src = (ROOT / 'scripts' / 'p030_ipca_bayes_research.py').read_text(encoding='utf-8')
    assert '_converted' in src
    assert 'default=r"E:\\Ashare_data\\_converted"' in src
    assert 'if path.suffix.lower() == ".parquet":' in src
    assert 'return pd.read_parquet(path)' in src
