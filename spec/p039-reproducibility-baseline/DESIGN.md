# P-039 设计 — 结论可复现性基线：依赖锁定 + 缓存内容指纹（DESIGN）

---
id: p039-reproducibility-baseline-DESIGN
type: design
version: 1.2
status: verified
date: 2026-12-04
depends: [p039-reproducibility-baseline-RESEARCH]
upstream: docs/PROGRESS.md P-039
---

> **Feature**: 依赖锁（`requirements.lock` + CI hash 安装 + 外部仓库 commit pin）与缓存全量内容指纹（L1 `cache.py` / L2 `backtest/cache_manager.py` 统一）。
> **创建日期**: 2026-12-04
> **状态**: verified（Step 3 自查 PASS_WITH_NOTES（5×P3 已处置）+ Step 4 异构复核 PASS_WITH_FIXES（0×P1 / 0×P2 / 5×P3 全部就地修复，见 §14）+ Step 9 性能勘误 v1.2（D6 数值快路径注记，决策不变））
> **Spec 步骤**: Step 3-4
> **基于调研**: [RESEARCH.md](./RESEARCH.md)（v1.1 verified；F-1~F-18 + 方案 A-D + 全量指纹方案 + J1-J6 + U-1~U-5）
> **批次档位**: **T1**（`pyproject.toml` / `.github/` / `cache.py` / `backtest/cache_manager.py` / `tests/`）
> **包版本**: 按 Step 5 实际当前版本 **patch bump**（若 P-044 先发 3.12.0，则本批 3.12.1；不预占版本号）

---

## 1. 设计目标

把 P-039 的调研裁决写死为可实施、可审计的设计：

1. **依赖可复现**：以 `requirements.in` 为唯一第三方依赖输入，`uv pip compile --universal --generate-hashes` 生成 `requirements.lock`；CI 用 `pip install --require-hashes` 安装，禁止运行时解析 `>=`。
2. **外部依赖可追溯**：`Factor_DB` / `Factor_Trading_v3.0` 从 GitHub clone 时 pin commit SHA；refs 写入 CI env 与运行记录。
3. **缓存全量指纹**：L1/L2 统一使用 `hash_pandas_object(index=True)` + canonical metadata + `CACHE_SCHEMA_VERSION`；任何单元格 / index / dtype / 列 / 形状 / schema 变化都必须使 key 变化。
4. **旧缓存可预期失效**：schema/code version bump；旧 L1 无 sidecar → miss；旧 L2 `code_version` 不匹配 → 删除 + miss；CHANGELOG 预明示。
5. **运行可追溯**：`SpecificationLogger.log_run` 新增可选 `environment`（lock hash / Python / 平台 / 外部 commit）；旧记录 schema 不变。
6. **数值零变更**：缓存 key 变更只影响命中率；默认工件 SHA 逐位不变；全量回归 0 新增失败。

**职责外（不回答）**：容器镜像 digest；Nix/Bazel；私有 PyPI 镜像治理；`factor-db` / `factor-trading-v3` 的发布流程；`PipelineCache` 的删除/重写为 L2（本批只修指纹与元数据）；P-047 的真实数据 probe。

---

## 2. 设计依据

### 2.1 调研结论映射

| 调研发现 | 设计决策 | 引用 |
|---------|---------|------|
| F-1/F-2：无锁文件，`pyproject.toml` 仅范围声明 | D1/D2 建 `requirements.in` + lock | RESEARCH §3.1.1 |
| F-3：CI 每次 `pip install -e ".[all]"`，外部仓库默认分支 | D3/D4 pin + hash 安装 | RESEARCH §3.1.1 |
| F-4：矩阵 3.10/3.11/3.12，3.9 未覆盖 | D1 universal lock；D4 矩阵 | RESEARCH F-4 |
| F-5/F-6：L1 采样 hash、48 bit、无 index | D6/D7 全量指纹 + index | RESEARCH §3.1.2 |
| F-7：L1 无 code/schema version、读路径无校验 | D7 key + sidecar | RESEARCH §3.1.2 |
| F-8/F-9：L2 head/tail 指纹；已有 `code_version` | D8 替换指纹，保留代际校验 | RESEARCH §3.1.3 |
| F-10：L1 仅 legacy pipeline/tests；L2 三缓存类生产调用 | D7 就地修 L1；D8 修 L2 | RESEARCH F-10 |
| F-11：`SpecificationLogger` 无环境字段 | D5 `environment` block | RESEARCH §3.1.4 |
| F-12/F-13：uv `--universal` / `--generate-hashes`；pip `--require-hashes` | D1 工具链；D4 安装 | RESEARCH §3.2 / §5.1 |
| F-14：PEP 751 Final / PEP 665 Rejected | 本批不用 pylock.toml（U-1 保留） | RESEARCH F-14 |
| F-15：`hash_pandas_object` 逐行 uint64 / index 可选 | D6 指纹核心 | RESEARCH F-15 |
| F-16：旧缓存迁移 | D9 schema bump + CHANGELOG | RESEARCH F-16 |
| F-17/F-18：声明与 CI editable 分叉；flat-layout | D2 排除外部包；D1 不依赖 `uv sync` | RESEARCH F-17/F-18 |

### 2.2 ADR-0010 三问

| 问 | 回答 |
|----|------|
| 新增抽象是否必要？ | 是。`requirements.in` 是 lock 的唯一输入，避免 pyproject 中两个不可索引包污染解析；`cache_fingerprint` 是 L1/L2 唯一指纹定义；`environment` 是运行可追溯的最小出口。 |
| 是否与现有职责重叠？ | 不重叠。L2 已有 `source_signature` / `code_version`，本设计只替换其采样指纹并让 L1 对齐；不新建第二套缓存。 |
| 是否可逆？ | 是。lock 可回退到 `pip install -e`；缓存 schema bump 只导致一次 miss；`environment` 为可选参数，旧记录不变。 |

### 2.3 职责边界

- **职责内**：`requirements.in` / `requirements.lock`、CI 安装链与外部 refs、`cache_fingerprint` 共享模块、L1/L2 指纹与 sidecar、`SpecificationLogger.environment`、迁移与测试。
- **职责外**：`factor-db` / `factor-trading-v3` 的打包发布；`DataLoaderV3`；容器/镜像；P-047 数据 probe；P-044 的对齐逻辑。
- **不越界**：不新增运行时依赖（`tomli` 仅 dev/test，且仅 Python<3.11）；不改缓存条目格式之外的业务逻辑；不改默认工件数值。

---

## 3. 设计决策

### D1｜锁定工具：`uv pip compile --universal --generate-hashes`（主）+ pip-tools（备）

- **主路径**：
  ```
  uv pip compile requirements.in \
      --universal \
      --generate-hashes \
      --output-file requirements.lock
  ```
  - uv 官方文档确认 `--universal` 会生成带平台 marker 的通用解析；`--generate-hashes` 输出发行版哈希（RESEARCH §5.1 行 1-2、11）。
  - 只使用 uv 的 **pip 接口**，不执行 `uv sync` / `uv lock`，因此不构建项目本体、不触发 flat-layout 问题，也不解析 `factor-db` / `factor-trading-v3`（它们不在 `requirements.in`）。
- **安装路径**：
  ```
  pip install --require-hashes -r requirements.lock
  pip install -e ../Factor_DB --no-deps
  pip install -e ../Factor_Trading_v3.0 --no-deps
  pip install -e . --no-deps
  pip check
  ```
- **备用路径（G1 门禁）**：若 `uv pip compile --universal` 在任一矩阵 Python 上无法生成可安装 lock，或 `--generate-hashes` 输出与 pip 不兼容 → 切换 pip-tools：
  ```
  py -3.10 -m piptools compile --generate-hashes requirements.in -o requirements-3.10.lock
  py -3.11 -m piptools compile --generate-hashes requirements.in -o requirements-3.11.lock
  py -3.12 -m piptools compile --generate-hashes requirements.in -o requirements-3.12.lock
  # Linux/CI: python3.10 -m piptools compile ...（同一命令，解释器不同）
  ```
  CI 按矩阵选择对应 lock。
- **拒绝**：`uv sync`（会安装项目本体，flat-layout + 外部 editable 风险）；`uv.lock` 项目锁（需解析 `factor-db` / `factor-trading-v3`，索引存在性未证实）；`pip freeze` 工件（不是锁）。
- **证据**：RESEARCH F-12/F-13/F-17/F-18；uv 官方 `Resolution` / `Locking environments` 文档。

### D2｜`requirements.in` 的范围与排除

`requirements.in` 只包含**可从索引解析的第三方依赖**：

```
# core（pyproject L26-38，排除 factor-db）
numpy>=1.22.0
pandas>=2.0.0
scipy>=1.7.0
networkx>=2.8.0
pydantic>=2.0.0
duckdb>=0.10.0
statsmodels>=0.13.0
scikit-learn>=1.0.0

# extras: all（pyproject L58）
arch>=5.0.0
optuna>=3.0.0
pytest>=7.0.0
jieba>=0.42.0
pyarrow>=14.0.0

# extras: dev（pyproject L53-56）
pytest-cov>=4.0.0

# test-only（Python<3.11 解析 pyproject 用；不进入运行时）
tomli>=2.0.0; python_version < "3.11"
```

- **排除**：`factor-db`、`factor-trading-v3`（CI 从 GitHub editable 安装，且 PyPI 存在性未证实）；项目本体。
- **覆盖断言**：`tests/test_lock_coverage.py` 解析 `pyproject.toml` 的 `dependencies` + **除 `backtest` 外的全部 extras**（当前 `semantic`/`garch`/`optimizer`/`calib` 是 `all` 的子集，但未来新增到这些 extras 的包也必须被覆盖），减去两个外部包后，断言每个规范化包名都出现在 `requirements.lock`（PEP 503 规范化）。
- **tomli 归属**：建议同时把 `tomli>=2.0.0; python_version < "3.11"` 加入 `[project.optional-dependencies].dev`，使声明与 lock 一致；若不加，则 lock 中的 tomli 仅测试使用，明确不构成运行时依赖。
- **拒绝**：直接把 `pyproject.toml` 作为 `uv pip compile` 输入（会尝试解析两个外部包）；把 `[all]` 与 `[dev]` 分成两个 lock（安装组合爆炸，CI 只需并集）。

### D3｜外部仓库 pin：commit SHA，不用分支/tag

- CI env 新增：
  ```
  FACTOR_DB_REF: <commit-sha>
  FACTOR_TRADING_REF: <commit-sha>
  ```
- clone 后 `git checkout "$REF"`，并断言 `git rev-parse HEAD` 与 `$REF` 相等；不一致 → CI 失败。
- `environment.repo_commits` 记录两个 SHA（D5）。
- **拒绝**：tag（可移动）；默认分支（现状漂移）；把外部仓库打进 lock（不是索引包）。
- **证据**：RESEARCH F-3/F-17。

### D4｜CI 安装顺序与矩阵

新步骤（替换现行 L48-100 的安装段）：

1. checkout 项目 + 两个外部仓库；
2. `git checkout $FACTOR_DB_REF` / `$FACTOR_TRADING_REF`，断言 SHA；
3. `astral-sh/setup-uv`（`version: ${{ env.UV_VERSION }}`，pin 到具体版本）；
4. **安装来源永远是仓库内 `requirements.lock`**；CI 不把重新编译结果用于安装。可在独立 `lock-check` job 中重新编译到临时文件并与仓库 lock 逐字节 diff（失败即红），用于防手工漂移。
5. `pip install --require-hashes -r requirements.lock`；
6. 外部 editable + 项目 `--no-deps`；
7. `pip check`；
8. `pytest`（保持从父目录运行，绕开 `types.py` 遮蔽）。

- **矩阵**：保持 3.10 / 3.11 / 3.12；`requires-python >=3.9` 不变，3.9 是否纳入由 U-2 裁决（本批不扩矩阵）。
- **拒绝**：CI 直接 `pip install -e ".[all]"`（现状）；CI 重新解析依赖（与 lock 不一致时静默漂移）。

### D5｜`SpecificationLogger` 环境指纹

`log_run` 新增 keyword-only 参数：

```python
def log_run(
    self, config, result, run_type='exploratory', factor_name=None, *,
    spec_id=None, values=None, value_type=None, parent_run_id=None, spec=None,
    environment: Optional[Dict[str, Any]] = None,
) -> str:
```

- `environment` 建议结构：
  ```python
  {
      "lock_hash": "…16 hex…",
      "lock_file": "requirements.lock",
      "resolver": "uv",
      "resolver_version": os.environ.get("UV_VERSION", "unknown"),
      "python": platform.python_version(),
      "implementation": platform.python_implementation(),
      "platform": platform.platform(),
      "repo_commits": {
          "factor_pipeline": os.environ.get("GITHUB_SHA", "unknown"),
          "factor_db": os.environ.get("FACTOR_DB_REF", "unknown"),
          "factor_trading": os.environ.get("FACTOR_TRADING_REF", "unknown"),
      },
  }
  ```
- **兼容**：
  - `environment=None` → 记录字段与旧版逐字段一致（测试锁定）。
  - `environment` 非 None → 写入 record，并参与新记录的 `commit_hash`（旧记录不改）。
- `lock_hash = sha256(requirements.lock 字节).hexdigest()[:16]`；由调用方或 CLI 传入，logger 不读文件（保持纯记录）。
- **拒绝**：logger 内部 `subprocess` 调 git（副作用/平台差异）；把 environment 放进 `config`（污染规格语义，且旧查询会误命中）。

### D6｜共享指纹模块 `cache_fingerprint.py`

新增根模块（L1/L2 共用）：

```python
CACHE_SCHEMA_VERSION = 2
CACHE_CODE_VERSION = 1

def content_hash_dataframe(df, *, index: bool = True) -> str:
    rows = pd.util.hash_pandas_object(df, index=index).to_numpy(dtype="uint64")
    meta = canonical_json({
        "kind": "dataframe",
        "shape": list(df.shape),
        "columns": [str(c) for c in df.columns],
        "dtypes": [str(t) for t in df.dtypes],
        "index_name": None if df.index.name is None else str(df.index.name),
        "index_dtype": str(df.index.dtype),
        "columns_dtype": str(df.columns.dtype),
        "schema_version": CACHE_SCHEMA_VERSION,
    })
    return hashlib.sha256(rows.tobytes() + meta.encode()).hexdigest()[:16]

def content_hash_array(arr) -> str:
    a = np.ascontiguousarray(arr)
    meta = canonical_json({
        "kind": "ndarray",
        "shape": list(a.shape),
        "dtype": str(a.dtype),
        "schema_version": CACHE_SCHEMA_VERSION,
    })
    return hashlib.sha256(a.tobytes() + meta.encode()).hexdigest()[:16]

def make_cache_key(namespace: str, identifier: str, params: dict,
                   content_hash: str, code_version: str = str(CACHE_CODE_VERSION)) -> str:
    params_json = json.dumps(params, sort_keys=True, default=str)
    raw = f"{namespace}:{identifier}:{content_hash}:{params_json}:{code_version}:{CACHE_SCHEMA_VERSION}"
    return hashlib.sha256(raw.encode()).hexdigest()[:16]
```

- `canonical_json`：`json.dumps(..., sort_keys=True, separators=(",", ":"), default=str)`。
- **语义**：DataFrame 的 hash 覆盖全量内容 + 轴/列 metadata；行序参与；index 参与；object 列仅支持可哈希内容，不可哈希对象抛 `TypeError`（L1 在 `set/get` 捕获并转为 `CacheFingerprintError`）。
- **Step 9 实施勘误（性能，见 IMPL §14）**：全数值面板（`dtype.kind ∈ biufc`）走连续内存字节 + 索引逐行 uint64 快路径（1000×5000 实测约 19 ms vs `hash_pandas_object` 逐列约 84 ms）；非数值列仍走 `hash_pandas_object`。INV-1/2/3（单一实现 / 全字段敏感 / 确定性）不变。
- **拒绝**：head/tail 采样（不检测中间段）；只 hash values（漏 index）；引入 xxhash/blake3（新增运行时依赖）；对 **object 列** 做 `df.to_numpy().tobytes()`（指针 + dtype 不稳定；数值面板不受此限）。

### D7｜L1 `cache.py`：全量指纹 + sidecar

- `_data_hash` 改为 `content_hash_dataframe`；`_make_key` 改为 `make_cache_key`。
- 每个缓存条目新增 sidecar `<key>.meta.json`：
  ```json
  {
    "schema_version": 2,
    "code_version": "1",
    "input_hash": "<content_hash>",
    "output_hash": "<result content_hash>",
    "step_name": "...",
    "factor_name": "...",
    "params": {...},
    "created_at": "..."
  }
  ```
- `get`：
  1. 计算 key（输入全量 hash）；
  2. sidecar 不存在 → MISS（旧缓存自然失效）；
  3. sidecar schema/code version 不匹配 → 删除 parquet + sidecar，MISS；
  4. 读 parquet，计算输出 `content_hash_dataframe`；与 sidecar `output_hash` 不一致 → 删除 + MISS；
  5. 命中返回。
- `set`：先写 parquet，再原子写 sidecar（`tmp` + `os.replace`）。
- `clear`：同时清理 `.parquet` 与 `.meta.json`。
- **代价**：`get` 需要读全表并 hash 输出（O(T×N)）；这是正确性的必要成本。可在 Step 9 实测；若超预算，保留全量输入 hash（key）但 sidecar 校验改为可选（U-4）。
- **拒绝**：只改 key、不加 sidecar（无法检测缓存文件损坏/替换）；只校验 sidecar、不重算（无法检测 parquet 内容变化）。

### D8｜L2 `cache_manager.py`：替换采样指纹，保留代际校验

- `_compute_dataframe_fingerprint` → `content_hash_dataframe` + `shape` + `nan_ratio`（保留 `data_fingerprint` 字典结构，新增 `content_hash` 键）。
- `_compute_array_fingerprint` → `content_hash_array` + `shape`。
- `CODE_VERSION` 从 `"v2.3.0-cache"` → `"v2.4.0-cache"`（代际失效）。
- `CacheMeta` 结构不变（`data_fingerprint` 仍是 dict）；读路径的 `actual_fp != meta.data_fingerprint` 继续生效，但现在是全量比较。
- `source_signature` / `index_freq` / `columns_freq` 不变。
- **拒绝**：改 `CacheMeta` 的字段名/类型（破坏旧 meta 读取；schema bump 已足够）；把 L2 改成 L1 的 sidecar 结构（两套存储，收益不足）。

### D9｜迁移与失效

- `CACHE_SCHEMA_VERSION=2`（D6）；L2 `CODE_VERSION` bump（D8）。
- L1 旧 parquet 无 sidecar → 第一次 `get` MISS；不自动删除（保守），`clear()` 可清。
- L2 旧 meta `code_version` 不匹配 → 现有逻辑删除 + MISS。
- `CHANGELOG` 预明示「旧缓存全失效；首次运行命中率归零，结果可重新生成」。
- **默认工件 SHA**：缓存只影响命中率，不影响数值；用 `cache` on/off 两跑对照（T039-11）。
- **拒绝**：保留旧 key 兼容（新旧混用会继续返回过期结果）；静默删除全部缓存（用户数据不可控）。

### D10｜版本

- Step 5 按实际当前版本 patch bump；若 P-044 先发 3.12.0，则本批 **3.12.1**。
- 六锚点按既有流程；CHANGELOG 记录 lock / cache / CI 三类变更。

### D11｜机械校验与 CI 静态断言

- `tests/test_lock_coverage.py`：pyproject ↔ requirements.lock 覆盖（D2）。
- `tests/test_ci_contract.py`：读取 `.github/workflows/ci.yml`，断言包含：
  - `pip install --require-hashes -r requirements.lock`
  - `pip install -e . --no-deps`
  - `pip check`
  - `git checkout "$FACTOR_DB_REF"` / `$FACTOR_TRADING_REF` 与 SHA 断言
  - **不包含** `pip install -e ".[all]"`（防回退）
- `tests/test_spec_log_environment.py`：旧记录不变、新记录含 environment、commit_hash 可复算。
- **拒绝**：只靠代码评审保证 CI 契约（会漂移）。

---

## 4. 接口定义

### 4.1 `cache_fingerprint`（见 D6）

### 4.2 L1 `PipelineCache`（增量）

```python
class PipelineCache:
    def get(self, step_name, factor_name, params, input_data) -> Optional[pd.DataFrame]:
        ...
    def set(self, step_name, factor_name, params, input_data, result) -> None:
        ...
```

- 公开签名不变；内部 key/sidecar 变更。
- `_data_hash` 保留为兼容别名（内部调用 `content_hash_dataframe`）：`tests/test_cache.py` L234-249 三处直接调用 `_data_hash`（确定性/差异断言），别名保证旧断言语义延续（同 df 同 hash、异 df 异 hash 在全量指纹下仍成立）。

### 4.3 `SpecificationLogger.log_run`（见 D5）

### 4.4 环境指纹构造 helper

```python
def build_environment_fingerprint(
    lock_path: str = "requirements.lock",
    repo_commits: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """读取 lock 文件字节计算 lock_hash，合并 Python/平台/refs。"""
```

- 建议放 `backtest/specification_logger/environment.py`，供 CLI/脚本调用；logger 本身不读文件。

---

## 5. 替代方案

### 5.1 方案 A：uv pip compile universal + pip hash 安装（选择）

- 描述：D1-D11。
- 优点：universal 覆盖 3.10-3.12；不构建项目；不解析外部包；pip 安装链改动小。
- 缺点：需要 pin uv 版本；`--universal` + `--generate-hashes` 的兼容性需 Step 9 实测（U-1）。
- 选择理由：在现有 pip CI 与多 Python 矩阵之间取得最低风险。

### 5.2 方案 B：`uv.lock` + `uv sync --frozen`（否决）

- 优点：uv 项目原生锁，含传递依赖与 hash。
- 缺点：`uv sync` 会安装项目本体，flat-layout（`where=[".."]`）风险；`uv lock` 需解析 `factor-db` / `factor-trading-v3`，索引存在性未证实。
- 否决理由：两个外部包使项目锁不可行；绕开它们的成本高于收益。

### 5.3 方案 C：pip-tools 主路径（否决为主，保留备用）

- 优点：与 pip 生态最一致；`--generate-hashes` 成熟。
- 缺点：无 universal；多 Python 需多 lock（官方文档建议按 Python 版本分别运行）；维护 3 份文件。
- 否决理由：多 Python 矩阵下文件与升级成本高；作为 G1 备用。

### 5.4 方案 D：PEP 751 `pylock.toml`（否决）

- 优点：标准、跨工具。
- 缺点：安装端支持取决于 pip/工具版本；项目未声明 pip 下限。
- 否决理由：当前不可机械保证；作为未来迁移方向（U-1）。

### 5.5 方案 E：保留采样指纹（否决）

- 优点：零成本。
- 缺点：中间段变更不失效（P-039 核心缺陷）。
- 否决理由：正确性不可妥协。

### 5.6 方案 F：新建第二套缓存（否决）

- 优点：不动旧代码。
- 缺点：两套缓存并存、失效策略分叉。
- 否决理由：L1 就地修 + L2 对齐成本更低。

---

## 6. 数据结构

### 6.1 L1 sidecar `CacheEntryMeta`

```python
@dataclass(frozen=True)
class CacheEntryMeta:
    schema_version: int
    code_version: str
    input_hash: str
    output_hash: str
    step_name: str
    factor_name: str
    params: Dict[str, Any]
    created_at: str
```

### 6.2 环境指纹

见 D5；JSON 可序列化，字段全部为字符串/字典。

### 6.3 `requirements.in` / `requirements.lock`

- `requirements.in`：D2 的清单（人工维护）。
- `requirements.lock`：`uv pip compile` 生成，含 `--hash=sha256:...`；不手工编辑。

### 6.4 异常

```python
class CacheFingerprintError(TypeError):
    """content_hash 遇不可哈希 object 列等指纹失败；携带列名/dtype。"""
```

---

## 7. 错误处理

| 场景 | 处理 | 用户可见信息 |
|------|------|------------|
| `requirements.lock` 缺失 | CI 失败 | 提示先运行 compile |
| lock 与 `.in` 不一致（`--check`） | CI 失败 | diff 输出 |
| 外部仓库 ref 不存在 / SHA 不符 | CI 失败 | 打印 expected/actual |
| `pip check` 失败（如外部 editable 包声明了 lock 外依赖） | CI 失败；响亮失败可处置：把缺失包加入 `requirements.in` 并重新 compile | pip 输出 |
| L1 sidecar 缺失 | MISS（不报错） | debug 日志 |
| L1 sidecar schema/code 不匹配 | 删除 + MISS | warning |
| L1 输出 hash 不匹配 | 删除 + MISS | warning |
| `content_hash_dataframe` 遇不可哈希 object | `TypeError` → 包装为 `CacheFingerprintError` | 列出列名/dtype |
| `SpecificationLogger` 旧记录无 environment | 正常读取 | 无 |
| lock 文件不可读（lock_hash） | 返回 `"unknown"` + warning | 不阻断运行 |

---

## 8. 不变式（Invariants）

1. **INV-1**：L1 与 L2 对同一 DataFrame 的 `content_hash_dataframe` 结果一致。
2. **INV-2**：任一单元格、index、dtype、列名/列序、shape、schema version 变化 → hash 变化。
3. **INV-3**：相同输入在同一 schema/code version 下 hash 稳定（不依赖 Python `hash()` / 进程随机化）。
4. **INV-4**：schema/code version bump 后旧缓存不得被静默复用。
5. **INV-5**：缓存条目被替换/损坏时，sidecar/fingerprint 校验必须 MISS 并删除。
6. **INV-6**：默认工件 SHA 与实施前基线版本逐位一致（3.11.7；若 P-044 已先发 3.12.0 则以 3.12.0 为基线；缓存 on/off 对照）。
7. **INV-7**：CI 必须使用 `--require-hashes` 与 `--no-deps`；外部仓库必须 pin SHA；`pip check` 必过。
8. **INV-8**：`requirements.lock` 覆盖 pyproject 中除两个外部包外的全部第三方依赖。
9. **INV-9**：`SpecificationLogger` 旧记录字段不变；新记录含 `environment` 且 `commit_hash` 可复算。
10. **INV-10**：零新增运行时依赖；`tomli` 仅 dev/test 且仅 Python<3.11。

---

## 9. 幻觉抑制审查（Step 4 Review）

### 9.1 设计基于已验证的调研结论

- [ ] 所有决策可追溯到 RESEARCH（D1→F-12/F-13/F-17/F-18；D6/D7→F-5/F-6/F-7/F-15；D8→F-8/F-9）
- [ ] 无未经验证的假设（uv 兼容性、PyPI 存在性、性能已标 U/待测）
- [ ] 无论证驱动的归因扭曲

### 9.2 替代方案审查

- [ ] 至少 2 个替代方案（§5 列 6 个）
- [ ] 每个有否决理由

### 9.3 职责边界审查

- [ ] 边界清晰（§2.3）
- [ ] 不越界（外部包发布/P-047/P-044 均划出）

---

## 10. 对实施的输入

### 10.1 关键工程约束

- `requirements.in` / `requirements.lock` 新增于仓库根；`uv` 仅 CI/发版工具，不进入运行时依赖。
- CI 的 `UV_VERSION` 必须 pin；`FACTOR_DB_REF` / `FACTOR_TRADING_REF` 必须 pin 到 commit SHA。
- 本地开发与 CI 同源：`pip install --require-hashes -r requirements.lock` + `pip install -e . --no-deps`，避免本地环境漂移。
- `cache_fingerprint.py` 只依赖 numpy/pandas（均已是运行时依赖）。
- L1 `cache.py` 保留公开方法签名；sidecar 写入用 `tmp` + `os.replace`。
- L2 只替换指纹函数与 `CODE_VERSION`，不改 `CacheMeta` 字段。
- `SpecificationLogger` 新增参数必须 keyword-only，且 `environment=None` 时逐字段兼容。
- 测试中的 pyproject 解析：`tomllib`（3.11+）/ `tomli`（3.10，dev extra）。

### 10.2 风险与缓解

| 风险 | 缓解 |
|------|------|
| `uv pip compile --universal` 输出无法安装 | G1 门禁 → pip-tools per-Python lock |
| lock 漏包/多包 | `test_lock_coverage` 机械断言 |
| 外部仓库 ref 失效 | CI SHA 断言 + 明确错误 |
| 全量 hash 性能超预算 | Step 9 实测；sidecar 校验可配置（U-4） |
| 旧缓存全失效导致首跑慢 | CHANGELOG 预明示 + 可再生说明 |
| 新结果键/新 sidecar 破坏旧测试 | 先写测试；`clear()` 兼容 |
| `tomli` 引入 dev 依赖 | 仅 `python_version < "3.11"`；运行时零新增 |
| 外部 editable 包声明 lock 外依赖 → `pip check` 红 | 响亮失败可处置：缺失包加入 `requirements.in` 重新 compile（§7） |

---

## 11. 未决项登记与决策矩阵

### 11.1 未决项登记

- **U-1 uv universal compile 的可行性**
  - **判据**：`uv pip compile requirements.in --universal --generate-hashes` 在 3.10/3.11/3.12 均可安装；`pip check` 通过
  - **触发条件**：Step 9 首次生成 lock；任一矩阵失败 → 切 pip-tools
  - **当前倾向**：uv 主路径；pip-tools 备用
  - **证据等级**：T1-code（文档）+ 待 E1

- **U-2 是否把 Python 3.9 纳入矩阵/lock**
  - **判据**：3.9 上 lock 可安装；CI 成本可接受
  - **触发条件**：`requires-python` 调整时；或用户要求
  - **当前倾向**：本批维持 3.10-3.12；3.9 仅声明不测试
  - **证据等级**：E4

- **U-3 外部仓库 ref 的具体 SHA**
  - **判据**：两个仓库有稳定 commit；CI checkout 通过
  - **触发条件**：Step 5 编写 workflow 时
  - **当前倾向**：取当前 `master` HEAD 作为首个 pin，后续升级走 PR
  - **证据等级**：E3（仓库存在）+ 待核

- **U-4 全量输出 hash 的性能与可选降级**
  - **判据**：L1 `get` 的 hash 开销在预算内（待定，建议 ≤50ms/次或 ≤5% 总耗时）
  - **触发条件**：Step 9 性能测试
  - **当前倾向**：默认全量校验；超预算则 sidecar 校验可配置关闭（key 仍全量）
  - **证据等级**：待 E1

- **U-5 `environment` 与 `commit_hash` 的兼容边界**
  - **判据**：旧记录可读、新记录可复算；下游查询不受影响
  - **触发条件**：Step 5 修改 `log_run` 时
  - **当前倾向**：`environment` 参与新记录 hash；旧记录不变
  - **证据等级**：E3 + E4

### 11.2 决策矩阵

不启动。D1/D7/D8 均为 Type-2（lock 可回退、缓存可再生、schema 可 bump），按 SPEC_PROCESS §11.2 不启用决策矩阵。

---

## 12. 测试计划（T039-1~T039-12）

| ID | 用例 | 预期 |
|----|------|------|
| T039-1 | 改面板中间段（50<k<T-50）一格 | L1 key 变化；L2 fingerprint 变化（旧实现必红） |
| T039-2 | 数值不变、日期轴平移 | key 变化（index 纳入） |
| T039-3 | dtype float64→float32 | key 变化 |
| T039-4 | NaN 位置/数量变化 | key 变化 |
| T039-5 | 同一 DataFrame 两次 hash；两次进程（可选） | 结果一致（确定性） |
| T039-6 | L1 与 L2 对同一 DataFrame | `content_hash` 相同 |
| T039-7 | schema/code version bump | 旧缓存 MISS；不返回旧值 |
| T039-8 | 缓存 parquet 被篡改 | sidecar/fingerprint 不匹配 → 删除 + MISS |
| T039-9 | `log_run(environment=...)` | 新记录含 environment；旧记录（None）字段不变；commit_hash 可复算 |
| T039-10 | CI YAML 静态断言 | 含 `--require-hashes` / `--no-deps` / `pip check` / refs；不含 `-e ".[all]"` |
| T039-11 | cache on/off 两跑 | 默认工件 SHA 逐位一致 |
| T039-12 | lock 覆盖 | pyproject 第三方依赖（除两个外部包）全部出现在 lock；全量回归 0 新增失败 |

## 13. Step 3 自查记录（2026-12-04）

> 自查范围：D1-D11 与 RESEARCH F-1~F-18 / U-1~U-5 的映射、CI 可执行性、指纹方案自洽、与现有代码事实的一致性。

| # | 发现 | 处置 |
|---|------|------|
| S-1 | D4 原写「CI 不重新编译」又写「CI 重新编译到临时文件 diff」，自相矛盾 | 改为安装源固定为仓库 lock；`lock-check` 为独立可选 job |
| S-2 | `hash_pandas_object` 的 object 列语义不精确 | D6 明确：仅可哈希内容；不可哈希抛 `CacheFingerprintError` |
| S-3 | DataFrame 指纹未纳入 index/columns dtype，INV-2 可能不成立 | 补 `index_dtype` / `columns_dtype` 到 canonical metadata |
| S-4 | `tomli` 仅出现在 requirements.in，未在 pyproject dev extra 声明 | D2 建议加入 dev extra；否则明确测试专用、非运行时依赖 |
| S-5 | `factor-db` / `factor-trading-v3` 的 PyPI 存在性未证实，lock 不能依赖索引解析 | D2 排除 + D3 commit SHA pin；覆盖测试机械断言 |

**结论**：**PASS_WITH_NOTES**（0×P1 / 0×P2 / 5×P3，全部就地修复）。设计基于 v1.1 verified RESEARCH；E1 仍空缺（U-1/U-4 待 Step 9）。版本保持 v1.0 draft，待 Step 4 异构复核。

---

## 14. Step 4 异构复核记录（2026-12-04）

> **复核者**：异构模型 pass（与 Step 3 产出不同基座），未参与 Step 3 写作。
> **复核范围**：E3 锚点重抓（pyproject / ci.yml / cache.py / cache_manager.py L58 / spec_log.py L40-95 / `__init__.py` L58）；`_data_hash` 外部引用专项 grep；RESEARCH（v1.1 verified）→ DESIGN 追溯；INV / D / T 一致性；CI 流程可执行性。

### 14.1 核验矩阵

| 项 | 方式 | 结果 |
|----|------|------|
| E3 锚点 | 重读源码 | `CODE_VERSION="v2.3.0-cache"`（L58）、`__version__="3.11.7"`、`log_run` keyword-only 签名、pyproject 依赖/extras 清单全部命中，0 漂移 |
| `_data_hash` 引用面 | Grep | 仅 `cache.py` 内部（L87/L121/L150）+ `tests/test_cache.py` L234-249 三处直接调用 → 别名决策有依据（F4-12） |
| D2 清单 | 逐项比对 pyproject | core 8 项（除 factor-db）+ all 5 项 + dev（pytest-cov）+ tomli；`semantic/garch/optimizer/calib` 为 all 子集（F4-11 扩展覆盖依据） |
| D6 指纹 | 代数复核 | 逐行 uint64 + canonical meta（含 index_dtype/columns_dtype）；INV-2 可达；`make_cache_key` 含 schema/code version |
| 一致性 | 通读 | INV-1~10 与 D1-D11 自洽；§5 六个替代方案均有否决理由；U-1~U-5 四元块齐备 |

### 14.2 发现与处置（0×P1 / 0×P2 / 5×P3，全部就地修复）

| # | 级别 | 发现 | 处置 |
|---|------|------|------|
| F4-9 | P3 | 外部 editable 包的传递依赖不在 lock 内，`pip check` 可能失败且未写处置路径 | §7 `pip check` 行 + §10.2 风险行：响亮失败 → 缺失包加入 `requirements.in` 重新 compile |
| F4-10 | P3 | `CacheFingerprintError` 在 §7 引用但 §6 未定义 | 新增 §6.4 异常定义 |
| F4-11 | P3 | 覆盖断言只查 dependencies+all+dev；未来新增到 `semantic/garch/optimizer/calib` 的包不会被覆盖 | D2 扩展为「除 backtest 外全部 extras」 |
| F4-12 | P3 | `_data_hash` 别名缺依据记录；本地开发安装流未写 | §4.2 补 test_cache.py L234-249 依据；§10.1 补本地同源安装流 |
| F4-13 | P3 | INV-6 把基线写死为 3.11.7，与 D10「若 P-044 先发 3.12.0」冲突 | INV-6 改为「实施前基线版本（3.11.7；P-044 先行则 3.12.0）」 |

### 14.3 结论

**PASS_WITH_FIXES**：0×P1 / 0×P2 / 5×P3，全部就地修复 → v1.0 → **v1.1 verified**。设计可进入 Step 5 IMPLEMENTATION；E1 空缺项（U-1 uv 可行性 / U-4 性能）留 Step 9。

---

**Review 签字**: _________ 日期: _________
