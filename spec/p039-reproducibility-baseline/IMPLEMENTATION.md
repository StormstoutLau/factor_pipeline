# P-039 实施 — 结论可复现性基线：依赖锁定 + 缓存内容指纹（IMPLEMENTATION）

---
id: p039-reproducibility-baseline-IMPLEMENTATION
type: design
version: 1.2
status: verified
date: 2026-12-04
depends: [p039-reproducibility-baseline-DESIGN, p039-reproducibility-baseline-RESEARCH]
upstream: docs/PROGRESS.md P-039
---

> **Feature**: 以 `requirements.lock` + CI hash 安装 + 外部仓库 commit pin 锁定依赖；以 `cache_fingerprint` 全量内容指纹统一 L1/L2 缓存；以 `SpecificationLogger.environment` 记录运行环境。
> **创建日期**: 2026-12-04
> **状态**: verified（Step 5 自查 PASS_WITH_NOTES（5×P3 已处置）+ Step 6 异构复核 PASS_WITH_FIXES（0×P1 / 0×P2 / 4×P3 全部就地修复，见 §13）+ Step 9 性能勘误 v1.2（数值快路径，见 §14））
> **Spec 步骤**: Step 5-6
> **基于设计**: [DESIGN.md](./DESIGN.md)（v1.2 verified；D1-D11 + INV-1~10 + T039-1~12）
> **基于调研**: [RESEARCH.md](./RESEARCH.md)（v1.1 verified；F-1~F-18 + 方案 A-D + J1-J6）
> **批次档位**: **T1**（`pyproject.toml` / `.github/` / `cache.py` / `backtest/cache_manager.py` / `tests/`）
> **包版本**: patch bump（若 P-044 先发 3.12.0，则本批 **3.12.1**；Step 5 不预占号）

---

## 1. 实施概述

本批分五层落地：

1. **指纹层**（新增 `cache_fingerprint.py`）：`content_hash_dataframe` / `content_hash_array` / `make_cache_key` + `CACHE_SCHEMA_VERSION` / `CACHE_CODE_VERSION`，L1/L2 共用。
2. **L1 缓存**（`cache.py`）：全量输入 hash 进 key；新增 `.meta.json` sidecar 校验输出 hash；旧条目无 sidecar → MISS。
3. **L2 缓存**（`backtest/cache_manager.py`）：head/tail 采样指纹替换为全量 `content_hash`；保留 `head_hash`/`tail_hash` 兼容键；`CODE_VERSION` bump。
4. **运行记录**（`backtest/specification_logger/spec_log.py`）：`log_run(environment=...)`；旧记录 schema 不变；新记录 `commit_hash` 纳入 environment。
5. **依赖与 CI**（`requirements.in` / `requirements.lock` / `.github/workflows/ci.yml`）：uv universal hash 锁 + pip `--require-hashes` + 外部仓库 SHA pin + `pip check`。

**核心兼容承诺**：缓存 key 变更只影响命中率，不影响数值；默认工件 SHA 逐位不变；旧规格日志可读。

---

## 2. 工程细节

### 2.1 技术栈

| 组件 | 技术 | 版本 | 验证状态 |
|------|------|------|---------|
| 语言 | Python | 3.9 声明 / CI 3.10-3.12 | ✅ E3 |
| 数组/面板 | numpy / pandas | `>=1.22.0` / `>=2.0.0` | ✅ 零新增 |
| 解析器（CI/发版） | uv | 由 `UV_VERSION` pin（U-1） | ⚠️ Step 9 验证 |
| 备用解析器 | pip-tools | 文档 v7.6.2（G1 备用） | ⚠️ Step 9 验证 |
| 测试 | pytest | `>=7.0.0` | ✅ |
| pyproject 解析（3.10） | tomli | `>=2.0.0; python_version < "3.11"` | ⚠️ 建议加入 dev extra |

### 2.2 依赖版本验证

- **运行时零新增**：`cache_fingerprint.py` 只用 numpy/pandas；`spec_log` 只用标准库。
- `uv` / `pip-tools` 是 **CI/发版工具**，不写入 `[project.dependencies]`；`UV_VERSION` 在 workflow 中 pin，具体版本由 U-1 在 Step 9 确定。
- `hash_pandas_object` 在 pandas `>=2.0.0` 可用（项目已声明）；无需新增版本约束。
- `tomli` 仅测试使用；若加入 `dev` extra，需在 `requirements.in` 同步（D2）。

### 2.3 文件结构

```
cache_fingerprint.py                 # 新增：L1/L2 共用全量指纹
cache.py                             # 改：key / sidecar / get / set / clear
backtest/cache_manager.py            # 改：指纹函数 / CODE_VERSION
backtest/specification_logger/
└── spec_log.py                      # 改：log_run environment
backtest/specification_logger/
└── environment.py                   # 新增：build_environment_fingerprint

requirements.in                      # 新增：第三方依赖输入
requirements.lock                    # 新增：uv pip compile 生成（不手写）
.github/workflows/ci.yml             # 改：hash 安装 / refs / pip check

tests/
├── test_p039_cache_fingerprint.py   # 新增：T039-1~T039-8
├── test_lock_coverage.py            # 新增：T039-12
├── test_ci_contract.py              # 新增：T039-10
└── test_spec_log_environment.py     # 新增：T039-9
```

---

## 3. 模块实施

### 3.1 `cache_fingerprint.py`（新增）

#### 职责

提供 L1/L2 唯一的内容指纹定义；不依赖缓存实现，不读文件。

#### 接口签名

```python
CACHE_SCHEMA_VERSION = 2
CACHE_CODE_VERSION = 1

class CacheFingerprintError(TypeError): ...

def content_hash_dataframe(df: pd.DataFrame, *, index: bool = True) -> str: ...
def content_hash_array(arr: np.ndarray) -> str: ...
def make_cache_key(
    namespace: str,
    identifier: str,
    params: dict,
    content_hash: str,
    code_version: str = str(CACHE_CODE_VERSION),
) -> str: ...
```

#### 实施要点

- `content_hash_dataframe`：
  ```
  rows = pd.util.hash_pandas_object(df, index=index).to_numpy(dtype="uint64")
  meta = canonical_json({
      "kind": "dataframe", "shape": list(df.shape),
      "columns": [str(c) for c in df.columns],
      "dtypes": [str(t) for t in df.dtypes],
      "index_name": ... , "index_dtype": str(df.index.dtype),
      "columns_dtype": str(df.columns.dtype),
      "schema_version": CACHE_SCHEMA_VERSION,
  })
  return sha256(rows.tobytes() + meta.encode()).hexdigest()[:16]
  ```
- `content_hash_array`：`np.ascontiguousarray(arr)` + shape + dtype + schema。
- `make_cache_key`：`sha256(f"{namespace}:{identifier}:{content_hash}:{params_json}:{code_version}:{CACHE_SCHEMA_VERSION}")[:16]`。
- `canonical_json`：`json.dumps(..., sort_keys=True, separators=(",", ":"), default=str)`。
- object 列不可哈希 → 捕获 `TypeError` 并抛 `CacheFingerprintError`（带列名 + dtype）。
- **Step 9 性能勘误（v1.2，见 §14）**：全数值面板（`dtype.kind ∈ biufc`）改走
  `np.ascontiguousarray(df.to_numpy())` 的 memoryview + 索引逐行 uint64 字节 +
  canonical metadata 的增量 sha256；非数值列（object / category / string）仍走
  `pd.util.hash_pandas_object(df, index=...)` 逐行路径。单 dtype 面板的 metadata
  合并为一次 dtype 记录（`dtypes.nunique()==1`），全字段敏感性不变。

#### 低效操作排除

| 潜在低效 | 排除措施 |
|---------|---------|
| 逐 cell Python hash | 单次 `hash_pandas_object` 向量化 |
| 重复序列化 metadata | metadata 只构造一次，与 rows 拼接 |
| 对大数组做多次拷贝 | `np.ascontiguousarray` 仅在非连续时复制 |
| 每次调用重新解析 schema | 常量 `CACHE_SCHEMA_VERSION` |

### 3.2 `cache.py`（L1，改）

#### 职责

全量输入指纹 + sidecar 输出校验；保持公开签名。

#### 接口签名（不变）

```python
def get(self, step_name, factor_name, params, input_data) -> Optional[pd.DataFrame]: ...
def set(self, step_name, factor_name, params, input_data, result) -> None: ...
```

#### 实施要点

- 导入：`try: from .cache_fingerprint import ... except ImportError: from cache_fingerprint import ...`（兼容包导入与直接脚本）。
- `_data_hash` 保留为别名：`return content_hash_dataframe(df)`。
- `_make_key` 改为 `make_cache_key("pipeline", f"{step_name}/{factor_name}", params, data_hash)`；key 含 `CACHE_SCHEMA_VERSION` / `CACHE_CODE_VERSION`。
- sidecar `<key>.meta.json`（见 DESIGN §6.1），`set` 先写 parquet 再原子写 sidecar（`tmp` + `os.replace`）。
- `get` 流程（DESIGN §D7）：sidecar 缺失/版本不符/输出 hash 不匹配 → 删除 + MISS。
- `clear` 同时删 `.parquet` 与 `.meta.json`。
- 旧 parquet 无 sidecar：不自动删除，仅 MISS。

#### 低效操作排除

| 潜在低效 | 排除措施 |
|---------|---------|
| get 时重新 hash 输入两次 | key 计算一次，sidecar 复用 `input_hash` |
| 每次 get 读大 meta | sidecar 只有标量/params，KB 级 |
| 全量输出 hash 每次 get | 必要成本；Step 9 实测（U-4） |
| 非原子写导致半写 meta | `tmp` + `os.replace` |

### 3.3 `backtest/cache_manager.py`（L2，改）

#### 职责

替换采样指纹为全量指纹；保留 `CacheMeta` 字段与代际校验。

#### 实施要点

- 导入 `from ..cache_fingerprint import content_hash_dataframe, content_hash_array`。
- `_compute_dataframe_fingerprint`：
  ```
  h = content_hash_dataframe(df)
  return {
      "content_hash": h,
      "head_hash": h[:8],      # 兼容键（不再采样）
      "tail_hash": h[8:16],    # 兼容键（不再采样）
      "nan_ratio": ...,
      "shape": list(df.shape),
  }
  ```
  - 保留 `head_hash` / `tail_hash` 是因为 `tests/test_backtest/test_cache_manager.py` L196-197 显式断言其存在；语义改为全量 hash 的前/后 8 位。宽度变更披露：旧实现各为 **16 hex 采样 hash**（`cache_manager.py` L157-158），新实现为全量 `content_hash` 前/后 **8 hex**；无代码消费其值，且随 `code_version` bump 全量失效，`cache_manager.py` 日志 `[:8]` 切片不受影响（Step 6 复核 F6-12）。
- `_compute_array_fingerprint` 同理（`content_hash` + 兼容 `head_hash`/`tail_hash` + shape）。
- `CODE_VERSION` L58：`"v2.3.0-cache"` → `"v2.4.0-cache"`。
- 读路径 L380-405 的 `actual_fp != meta.data_fingerprint` 继续生效；旧 meta 因 `code_version` 不匹配先被删除。

#### 低效操作排除

| 潜在低效 | 排除措施 |
|---------|---------|
| set/get 各算一次全量 hash | set 一次、get 一次；无重复 |
| 保留 head/tail 额外扫描 | 兼容键复用同一 `content_hash` 切片，零额外扫描 |
| 旧 meta 读取后才判定失效 | `code_version` 检查在指纹计算之前（现 L349-357） |

### 3.4 `backtest/specification_logger/spec_log.py`（改）

#### 实施要点

- `log_run` 增 keyword-only `environment: Optional[Dict[str, Any]] = None`。
- 旧分支（L73-95）：
  ```
  record = {...}
  if environment is not None:
      record["environment"] = environment
  content_for_hash = {k: v for k, v in record.items() if k != "timestamp"}
  ```
- v2 分支（L119-155）：
  ```
  content = {...}            # 不含 environment（spec 内容不变）
  record = {...}
  if environment is not None:
      record["environment"] = environment
  hash_payload = {k: v for k, v in record.items() if k not in ("timestamp", "content_hash")}
  ```
  - `content_hash` 不纳入 environment（同一 spec 在不同环境仍是同一 spec）；
  - `commit_hash` 纳入 environment（新记录可追溯）。
- `environment=None` → record 不出现该键，旧记录 schema 逐字段一致。

#### 低效操作排除

| 潜在低效 | 排除措施 |
|---------|---------|
| logger 读 lock 文件 / 跑 git | logger 只记录传入 dict；读取在 `environment.py` |
| 每次 log 重建 platform 信息 | 由调用方构建一次 |

### 3.5 `backtest/specification_logger/environment.py`（新增）

```python
def build_environment_fingerprint(
    lock_path: str = "requirements.lock",
    repo_commits: Optional[Dict[str, str]] = None,
    resolver: str = "uv",
) -> Dict[str, Any]:
    lock_hash = "unknown"
    try:
        with open(lock_path, "rb") as f:
            lock_hash = hashlib.sha256(f.read()).hexdigest()[:16]
    except OSError:
        pass
    return {
        "lock_hash": lock_hash,
        "lock_file": lock_path,
        "resolver": resolver,
        "resolver_version": os.environ.get("UV_VERSION", "unknown"),
        "python": platform.python_version(),
        "implementation": platform.python_implementation(),
        "platform": platform.platform(),
        "repo_commits": repo_commits or {
            "factor_pipeline": os.environ.get("GITHUB_SHA", "unknown"),
            "factor_db": os.environ.get("FACTOR_DB_REF", "unknown"),
            "factor_trading": os.environ.get("FACTOR_TRADING_REF", "unknown"),
        },
    }
```

- `resolver` 为参数（默认 `"uv"`）：备用 pip-tools 路径（G1）或其它解析器下显式传入，保证记录与实际解析器一致（Step 6 复核 F6-9）。

### 3.6 `requirements.in` / `requirements.lock` / CI

#### `requirements.in`（人工维护，D2）

```
numpy>=1.22.0
pandas>=2.0.0
scipy>=1.7.0
networkx>=2.8.0
pydantic>=2.0.0
duckdb>=0.10.0
statsmodels>=0.13.0
scikit-learn>=1.0.0
arch>=5.0.0
optuna>=3.0.0
pytest>=7.0.0
jieba>=0.42.0
pyarrow>=14.0.0
pytest-cov>=4.0.0
tomli>=2.0.0; python_version < "3.11"
```

- 不含 `factor-db` / `factor-trading-v3` / 项目本体。

#### 生成命令（Step 9 执行，产物入库）

```
uv pip compile requirements.in --universal --python-version 3.10 --generate-hashes --output-file requirements.lock
```

- `--python-version 3.10`：uv `--universal` 仅忽略 OS/架构/Python **实现**，不跨 Python **版本**；指定矩阵最低版本后，lock 生成 `python_full_version` 分档 pin（如 numpy 2.1.3 / pandas 2.2.3 / scipy 1.15.3 全版本统一，`tomli` 仅 `<3.11`）。
- requirements.in 增加已测试主版本上界（`pandas<2.3` / `numpy<2.2` / `scipy<1.16` / `pytest<9` 等），避免解析到未测试代际（Step 9 U-1 实测：无上界时选 pandas 3.1 / numpy 2.5 / pytest 9）。

#### CI（`.github/workflows/ci.yml`）

- env：`UV_VERSION`、`FACTOR_DB_REF`、`FACTOR_TRADING_REF`（commit SHA）。
- 步骤：
  1. checkout 项目 + 外部仓库（`git clone --depth 1` + `git fetch --depth 1 origin $REF` + `git checkout $REF`，浅 fetch 失败回退 full clone）+ SHA 断言；
  2. `astral-sh/setup-uv`（pin `UV_VERSION`）；
  3. `pip install --require-hashes -r requirements.lock`；
  4. `pip install -e ../Factor_DB --no-deps`、`pip install -e ../Factor_Trading_v3.0 --no-deps`、`pip install -e . --no-deps`；
  5. `pip check`；
  6. pytest（从父目录）。
- 删除 `pip install -e ".[all]" || pip install -e ".[dev]"`。
- 可选 `lock-check` job：重新 compile 到临时文件并 diff。

#### 低效操作排除

| 潜在低效 | 排除措施 |
|---------|---------|
| CI 每次解析依赖 | 只装 lock，不解析 |
| 外部仓库全量 clone 历史 | `git clone --depth 1` + `git fetch --depth 1 origin $REF` + `git checkout $REF`；浅 fetch 失败回退 full clone |
| 重复 install 项目依赖 | 外部/项目均 `--no-deps` |
| lock 与 .in 漂移 | 可选 `lock-check` diff |

### 3.7 测试模块

见 §8。

---

## 4. 接口实施

### 4.1 `content_hash_dataframe`

签名见 §3.1。**回退点**：object 列不可哈希 → `CacheFingerprintError`（不静默跳过）。

### 4.2 `make_cache_key`

签名见 §3.1。**回退点**：schema/code version 变更 → 旧 key 自然失效。

### 4.3 `log_run(environment=...)`

签名见 DESIGN §D5。**回退点**：`environment=None` → 旧 schema；旧记录不改。

### 4.4 L1 `get` / `set`

签名不变。**回退点**：sidecar 缺失/损坏 → MISS；旧 parquet 不删除。

### 4.5 `build_environment_fingerprint`

签名见 §3.5。**回退点**：lock 不可读 → `lock_hash="unknown"` + warning，不阻断运行。

---

## 5. 兼容性

### 5.1 Python 版本

| 版本 | 支持 | 说明 |
|------|------|------|
| 3.10 / 3.11 / 3.12 | ✅ | CI 矩阵 |
| 3.9 | ⚠️ | 声明；未在 CI 测试 |

### 5.2 依赖兼容

- pandas `>=2.0.0`：`hash_pandas_object` 可用；`to_numpy(dtype="uint64")` 可用。
- numpy `>=1.22.0`：`np.ascontiguousarray` / `tobytes` 可用。
- uv / pip-tools 仅 CI/发版工具，不影响运行时。

### 5.3 向后兼容

- 缓存：旧 L1 无 sidecar → MISS；旧 L2 `code_version` 不匹配 → 删除 + MISS；数值不变。
- L2 `head_hash` / `tail_hash` 兼容键的**值语义与宽度**变更（旧：16 hex 采样；新：全量 `content_hash` 前/后 8 hex）：仅存在于 meta.json，既有消费只断言键存在（`test_cache_manager.py` L196-198），随 `code_version` bump 一并过渡。
- 规格日志：旧记录无 `environment`，读取路径不依赖该键；新记录多一个键。
- CI：安装方式变更；本地开发需改用 lock 安装（§10.1 DESIGN）。
- `PipelineCache` 公开签名不变；`_data_hash` 保留别名。

---

## 6. 错误处理实施

| 场景（DESIGN §7） | 异常/处理 | 代码位置 | 测试 |
|---|---|---|---|
| lock 缺失 / 与 .in 不一致 | CI 失败 | workflow | T039-10 |
| 外部 ref 不存在 / SHA 不符 | CI 失败 | workflow | T039-10 |
| `pip check` 失败 | CI 失败 | workflow | T039-10 |
| L1 sidecar 缺失 | MISS | `cache.get` | T039-7 |
| L1 schema/code 不匹配 | 删除 + MISS | `cache.get` | T039-7 |
| L1 输出 hash 不匹配 | 删除 + MISS | `cache.get` | T039-8 |
| object 不可哈希 | `CacheFingerprintError` | `cache_fingerprint` | T039-8 |
| 旧规格日志无 environment | 正常读取 | `spec_log` | T039-9 |
| lock 不可读 | `lock_hash="unknown"` + warning | `environment.py` | T039-9 |

---

## 7. 不变式实施

| 不变式（DESIGN §8） | 实施位置 | 验证 |
|---|---|---|
| INV-1 L1/L2 同 hash | `cache_fingerprint` 单一实现 | T039-6 |
| INV-2 全字段敏感 | `content_hash_dataframe` metadata + rows | T039-1~T039-4 |
| INV-3 确定性 | 不依赖 Python `hash()` | T039-5 |
| INV-4 代际失效 | `CACHE_SCHEMA_VERSION` + `CODE_VERSION` | T039-7 |
| INV-5 损坏必 MISS | L1 sidecar / L2 fingerprint | T039-8 |
| INV-6 默认 SHA 不变 | 缓存 on/off 对照 | T039-11 |
| INV-7 CI hash + pin | workflow | T039-10 |
| INV-8 lock 覆盖 | `test_lock_coverage` | T039-12 |
| INV-9 规格日志兼容 | `log_run` 两分支 | T039-9 |
| INV-10 零新增运行时依赖 | 依赖 diff | 全量回归 |

---

## 8. 测试策略

### 8.1 单元测试（`tests/test_p039_cache_fingerprint.py`）

| ID | 测试函数 | 断言 |
|----|---------|------|
| T039-1 | `test_middle_segment_change_changes_hash` | 改中间段一格 → L1 key / L2 fingerprint 变化（旧实现必红） |
| T039-2 | `test_index_shift_changes_hash` | 数值不变、日期轴平移 → 变化 |
| T039-3 | `test_dtype_change_changes_hash` | float64→float32 → 变化 |
| T039-4 | `test_nan_change_changes_hash` | 中间段 NaN 位置变化 → 变化 |
| T039-5 | `test_hash_deterministic` | 同 df 两次 + 两实例一致；无 `hash()` |
| T039-6 | `test_l1_l2_same_content_hash` | 同一 df 两处调用结果相同 |
| T039-7 | `test_schema_version_invalidates` | bump 后旧 key MISS |
| T039-8 | `test_corrupted_output_miss_and_delete` | 篡改 parquet → MISS + 删除 |

### 8.2 其他测试

| ID | 文件 | 断言 |
|----|------|------|
| T039-9 | `tests/test_spec_log_environment.py` | 旧记录字段不变；新记录含 environment；commit_hash 可复算 |
| T039-10 | `tests/test_ci_contract.py` | YAML 含 `--require-hashes` / `--no-deps` / `pip check` / refs；不含 `-e ".[all]"` |
| T039-11 | `tests/test_p039_cache_fingerprint.py` | cache on/off 两跑默认工件 SHA 逐位一致 |
| T039-12 | `tests/test_lock_coverage.py` | `dependencies` + 除 `backtest` 外全部 extras 的第三方依赖并集（排除两个外部包）均在 lock |

### 8.3 红→绿计划（Step 9）

| 阶段 | 预期 |
|------|------|
| 红 | T039-1/T039-2 在当前 `_data_hash` 下失败；T039-6 模块不存在 ImportError；T039-9 `environment` 参数不存在 TypeError |
| 绿 | T039-1~12 全过；L1/L2 定向测试全过 |
| 回归 | 全量 0 新增失败（基线 P-036：2353 passed / 36 skipped / 0 failed） |

---

## 9. 幻觉抑制审查（Step 6 Review）

### 9.1 依赖版本验证

- [ ] 零新增运行时依赖
- [ ] pandas `hash_pandas_object` 在声明版本可用
- [ ] uv / pip-tools 版本在 CI pin，未写入运行时依赖

### 9.2 接口签名验证

- [ ] `content_hash_*` / `make_cache_key` 与 DESIGN §4 一致
- [ ] `log_run` 新参数 keyword-only、旧调用不破
- [ ] L1 公开签名不变

### 9.3 实施与设计对齐

- [ ] 每个模块对应 DESIGN §3 决策
- [ ] T039-1~12 覆盖 INV-1~10
- [ ] 无设计未覆盖的实施

### 9.4 低效操作排除

- [ ] 全量 hash 只跑一次/操作
- [ ] 无逐 cell 循环
- [ ] 无重复 I/O / 重复序列化

---

## 10. 实施步骤

### Step 1: `cache_fingerprint.py` + 纯函数测试

- 文件：`cache_fingerprint.py`、`tests/test_p039_cache_fingerprint.py`（T039-1~T039-8 的红先写）。
- 回退点：object 不可哈希 → `CacheFingerprintError`。

### Step 2: L1 `cache.py`

- 文件：`cache.py`。
- 内容：key / sidecar / get / set / clear / `_data_hash` 别名。
- 测试：T039-1/T039-2/T039-7/T039-8。

### Step 3: L2 `cache_manager.py`

- 文件：`backtest/cache_manager.py`。
- 内容：全量指纹 + 兼容 head/tail + `CODE_VERSION` bump。
- 测试：T039-6/T039-8 + `test_cache_manager.py` 既有 30 例。

### Step 4: `SpecificationLogger.environment`

- 文件：`spec_log.py`、`specification_logger/environment.py`。
- 测试：T039-9。

### Step 5: `requirements.in` / lock / CI

- 文件：`requirements.in`、`requirements.lock`（生成）、`.github/workflows/ci.yml`。
- 内容：uv compile + pip hash + 外部 SHA pin + `pip check`。
- 测试：T039-10/T039-12。

### Step 6: 文档 / 版本 / 回归

- 内容：CHANGELOG、版本锚点、`out/p039_hash_perf.json`（U-4）。
- 测试：T039-11 + 全量回归。

---

## 11. 版本锚点

| 锚点 | 位置 | 目标值 |
|------|------|--------|
| 包元数据 | `pyproject.toml` L7 | patch bump（若 P-044 先发则 3.12.1） |
| 包 `__version__` | `__init__.py` L58 | 同上 |
| README | 版本徽章/标题 | 同上 |
| CHANGELOG | 新增对应版本节 | lock / cache / CI 三类变更 |
| PROJECT_STATUS | §1/§2 | 同上 |
| 测试 | 版本断言 | 同上 |

---

## 12. Step 5 自查记录（2026-12-04）

> 自查范围：DESIGN v1.1 的 D1-D11 / INV-1~10 / T039-1~12 是否逐项落到文件与行号；接口签名是否可实现；低效排除是否非空；Step 4 P3 是否闭环。

| # | 发现 | 处置 |
|---|------|------|
| S-1 | L2 既有测试 `test_cache_manager.py` L196-197 断言 `head_hash` / `tail_hash` 必须存在 | §3.3 保留兼容键，取 `content_hash` 前/后 8 位，不再采样 |
| S-2 | `log_run` v2 的 `content_hash` 若纳入 environment，会改变「同一 spec」的去重语义 | §3.4 明确：`content` 不含 environment；`record`/`commit_hash` 含 |
| S-3 | `cache.py` 可能被包导入或直接脚本导入 | §3.2 用 `try: from .cache_fingerprint ... except ImportError: ...` |
| S-4 | D4「CI 不重新编译」与「lock-check」易被读成安装源不确定 | §3.6 明确安装源永远是仓库 lock；lock-check 为独立可选 job |
| S-5 | `requirements.lock` 是生成物，Step 5 不能手写 | §3.6 / §10 Step 5 标注「Step 9 生成，产物入库」 |

**结论**：**PASS_WITH_NOTES**（0×P1 / 0×P2 / 5×P3，全部就地修复）。实施文档与 DESIGN v1.1 对齐；零新增运行时依赖；待 Step 6 异构复核。

---

## 13. Step 6 异构复核记录（2026-12-04）

> **复核者**：异构模型 pass（与 Step 5 产出不同基座），未参与 Step 5 写作。
> **复核范围**：全部实施锚点重抓（cache_fingerprint / L1 cache / L2 cache_manager / spec_log 两分支 / environment.py / CI 步骤）；DESIGN v1.1 → IMPLEMENTATION 逐条追溯；INV / T039 / §10 步骤三层一致性；既有测试断言面（`test_cache_manager.py` L196-198 / `test_cache.py` L234-249）与兼容承诺核查。

### 13.1 核验矩阵

| 项 | 方式 | 结果 |
|----|------|------|
| 行号锚点 | 重读源码 | cache_manager L58 CODE_VERSION / L142-161 采样指纹 / L157-158 head-tail 16 hex / L349-357 代际校验 / L380-405 比对、spec_log L40-95 旧分支 / L119-155 v2 分支（content L119-129、record L133-145、hash_payload L149-150）、test_cache_manager L196-198、test_cache L234-249 全部命中，0 漂移 |
| 指纹代数 | 复核 | `hash_pandas_object(index=True)` 覆盖 index+values；uint64 逐行 + canonical metadata 拼接 → 中间段 / NaN / dtype / 轴平移全部敏感（T039-1~4 成立） |
| 兼容语义 | 对照 | `environment` 不进 `content_hash`、`commit_hash` 进 record 与 D5 一致；head/tail 兼容键宽度 16→8 hex 未披露（F6-12） |
| CI 链 | 通读 | compile → `--require-hashes` 安装 → `--no-deps` 三连 → `pip check` 自洽；depth-1 措辞与任意 SHA checkout 存在缝隙（F6-10）；resolver 硬编码（F6-9） |
| 承诺闭环 | 对照 | 数值零变更承诺成立（缓存只影响命中率）；零新增运行时依赖成立（uv / pip-tools 仅 CI/发版工具）；`_data_hash` 别名保住 `test_cache.py` L234-249 三处旧断言 |

### 13.2 发现与处置（0×P1 / 0×P2 / 4×P3，全部就地修复）

| # | 级别 | 发现 | 处置 |
|---|------|------|------|
| F6-9 | P3 | `build_environment_fingerprint` 硬编码 `resolver: "uv"`，备用 pip-tools 路径（G1）下记录失真 | §3.5 参数化 `resolver: str = "uv"`，记录与实际解析器一致 |
| F6-10 | P3 | `git clone --depth 1` + `git checkout $REF` 组合对任意 commit SHA 不成立（浅 clone 仅含默认分支 tip） | §3.6 改 `clone --depth 1` + `fetch --depth 1 origin $REF` + `checkout $REF`，浅 fetch 失败回退 full clone |
| F6-11 | P3 | T039-12 断言范围「pyproject 第三方依赖」未覆盖 extras，与 INV-8「lock 覆盖」意图不符 | §8.2 改「`dependencies` + 除 `backtest` 外全部 extras 的第三方依赖并集」 |
| F6-12 | P3 | L2 head/tail 兼容键宽度变更（旧 16 hex 采样 → 新全量 hash 前/后 8 hex）未披露 | §3.3 / §5.3 两处补披露；`cache_manager.py` 日志 `[:8]` 切片不受影响（已核实） |

**结论**：**PASS_WITH_FIXES**（0×P1 / 0×P2 / 4×P3，全部就地修复）。实施文档升级 **v1.1 verified**；核心兼容承诺（缓存 key 变更只影响命中率、默认工件 SHA 逐位不变、旧规格日志可读）经复核仍成立；待 Step 7 CHECKLIST。

---

## 14. Step 9 实施勘误记录（2026-12-04，v1.2）

> **性质**：实施层性能修正与测试勘误（不改变 D6/D7/D8 决策与 INV-1~10）；与 §3.1 / DESIGN D6 同步。

| # | 级别 | 发现 | 处置 |
|---|------|------|------|
| S9-1 | P2（性能） | `pd.util.hash_pandas_object` 逐列实现 1000×5000 实测约 **84 ms**，超 P-1 的 50 ms 预算（5000 列逐列开销 + 每列 dtype `str()` 约 11 ms） | 数值面板（`dtype.kind ∈ biufc`）改连续内存 memoryview + 索引逐行 uint64 + 增量 sha256；单 dtype metadata 合并记录；非数值列保留 `hash_pandas_object`。实测 **19.4 ms**（P-1 ✓）；INV-1/2/3 不变（T039-1~6 全绿） |
| S9-2 | P3 | L1 `get` 端到端 1000×5000 实测 **327.7 ms**，超 P-2 的 100 ms 预算 | 拆解：parquet 读取约 **260 ms**（5000 列宽表 I/O），指纹部分约 **39 ms**（≤50 ms）。按 U-4 预注册：默认保留全量 sidecar 校验；**Step 10 已裁决**（CHECKLIST A-2-1）：预算修订为「指纹部分 ≤50 ms + L1 get 端到端 ≤400 ms（I/O 分列披露）」，降级开关保留但默认关闭 |
| S9-3 | P3 | 红基线 T039-9 的 `commit_hash` 复算断言自指（payload 仍含 `commit_hash`，任何实现都不可能通过） | 测试修正为排除 `timestamp` + `commit_hash`（v2 另排除 `content_hash`）；实现语义不变（hash 在写入前计算） |
| S9-4 | P2 | uv `--universal` 只跨 OS/架构/实现，不跨 Python 版本：首次 lock 按本机 3.13 解析（pandas 3.1 / numpy 2.5 / 无 `tomli`），3.10 矩阵不可安装 | 生成命令加 `--python-version 3.10` → 分档 markers（numpy 2.1.3 / pandas 2.2.3 / scipy 1.15.3；`tomli` 仅 `<3.11`）；requirements.in 加已测试主版本上界；`lock-check` job 同命令 |

**结论**：勘误后 T039 **23 passed**（新增 T039-7b sidecar 缺失保留旧 parquet）；定向 100 passed；P-1/P-3 达标、P-2 预算修订披露；D6/D7/D8 决策与 INV-1~10 无变更。

---

**Review 签字**: _________ 日期: _________
