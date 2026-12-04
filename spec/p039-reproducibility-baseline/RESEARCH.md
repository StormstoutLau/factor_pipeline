# P-039 调研 — 结论可复现性基线：依赖锁定 + 缓存内容指纹

---
id: p039-reproducibility-baseline-RESEARCH
type: design
version: 1.1
status: verified
date: 2026-12-04
depends: []
upstream: docs/PROGRESS.md P-039；docs/private/REVIEW_ARCH_2026-12-04.md §2.3 / §2.4
---

> **Feature**: 依赖锁定（lock file + CI frozen/hash 安装）与缓存 key 的全量内容指纹（`cache.py` / `backtest/cache_manager.py`）。
> **创建日期**: 2026-12-04
> **批次档位**: **T1**（预计命中 `pyproject.toml`、`.github/workflows/ci.yml`、`cache.py`、`backtest/cache_manager.py`、`tests/`）
> **对应待办**: [PROGRESS.md P-039](../../docs/PROGRESS.md)（P1）
> **上游遗留**: [REVIEW_ARCH_2026-12-04.md](../../docs/private/REVIEW_ARCH_2026-12-04.md) §2.3 / §2.4；P0-3 / P0-4 立项
> **范围**: 只回答「现码事实、锁定方案候选、CI 改造、缓存指纹方案、旧缓存迁移、测试与验收」；**本步不改代码、不执行安装/测试、不进入 Step 3 DESIGN**
> **执行限制**: 工作区为 **untrusted**；本步只做**静态读码 + 公开官方文档检索**。未执行 `pip` / `uv` / `pytest`，未安装或解析任何依赖，**E1 证据空缺**（见 §5.3）

---

## 1. 调研目标

| # | 问题 | 结论落点 |
|---|------|---------|
| RQ1 | 当前依赖声明与 CI 安装路径的可复现性缺口是什么？ | §3.1.1 / F-1~F-4 |
| RQ2 | 锁定方案候选（uv / pip-tools / PEP 751 / 现状）在现有仓库结构下的可行性与代价？ | §3.2 / F-12~F-14 |
| RQ3 | `cache.py` 的 key 生成到底缺什么？注释与代码是否一致？ | §3.1.2 / F-5~F-7 |
| RQ4 | L2 `cache_manager.py` 有哪些可复用结构？两层缓存标准如何统一？ | §3.1.3 / F-8~F-10 |
| RQ5 | 全量内容指纹的方案、成本、NaN/dtype/index 语义与旧缓存迁移策略？ | §3.3 / F-15~F-16 |
| RQ6 | 测试与验收如何锁定（中间段变更必红、默认工件 SHA 不变、lock hash 写入 `specification_logger`）？ | §3.4 / §3.5 / J1-J6 |

**验收对齐（PROGRESS P-039 行）**：① lock 文件入库且 CI 以 `--frozen` / `--require-hashes` 安装通过；② 新增单测：改写面板中间段数据 → 缓存 key 变化（当前实现下必红）；③ lock hash 写入 `specification_logger` run 记录；④ 默认工件 SHA 逐位不变（缓存 key 变更不影响数值；CHANGELOG 预明示旧缓存全失效）；⑤ 全量回归 0 新增失败。

> **本步只完成调研**：给出事实、方案对比、约束与预注册判据；裁决与实施由 Step 3-10 完成。

---

## 2. 调研方法

### 2.1 工具、查询与结果

| 工具 | 用途 | 查询 / 对象 | 结果 |
|------|------|-------------|------|
| Glob | 锁文件存在性 | `requirements*.txt` / `requirements*.in` / `uv.lock` / `poetry.lock` / `Pipfile*` / `pylock.toml` | **0 命中**（F-1） |
| Read | 依赖声明 | `pyproject.toml` 全文 | 范围声明 + extras，无锁、无 `[tool.uv]`（F-2） |
| Read | CI 安装链 | `.github/workflows/ci.yml` 全文 | 外部 repo clone + editable + `pip install -e ".[all]"`（F-3/F-4） |
| Read | L1 缓存 | `cache.py` L1-161 | 采样 hash + 48 bit + 无 index/code_version（F-5~F-7） |
| Read | L2 缓存 | `backtest/cache_manager.py` L130-430 | head/tail 指纹 + `code_version` 代际校验 + meta schema（F-8~F-9） |
| Grep | 调用面 | `PipelineCache` / `CacheManager(` / `source_signature=` | L1 仅 legacy pipeline/demo/tests；L2 3 个生产缓存类（F-10） |
| Read | 规格日志 | `backtest/specification_logger/spec_log.py` L1-120 | `log_run` 字段 + `commit_hash` 计算方式（F-11） |
| WebSearch | uv 官方文档 | `uv docs uv.lock --frozen lockfile reproducible install` | 命中 `docs.astral.sh/uv/concepts/projects/sync/` 等（F-12） |
| WebSearch | pip 官方文档 | `pip --require-hashes repeatable installs`；`pip-tools --generate-hashes` | 命中 `pip.pypa.io/.../repeatable-installs/`、`pip-tools.pypa.io`（F-13） |
| WebSearch | 标准状态 | `PEP 751 pylock.toml`；`PEP 665 status` | PEP 751 **Final**（2025-03-31，Replaces 665）；PEP 665 **Rejected**（Superseded-By 751）（F-14） |
| WebSearch | pandas hash API | `pandas hash_pandas_object element-wise index` | 命中官方 API 文档（F-15） |

> **降级链声明**：
> 1. 未安装 `uv` / `pip-tools`，无法读取本地版本与 `--help` → 降级为官方在线文档（T1-code），版本号只在引用时标注文档站版本（uv 文档未标版本、pip 文档 v26.3/27.0.dev、pip-tools v7.6.2）。
> 2. 未执行 `pip freeze` / `uv lock`，无法给出当前环境的精确版本 → **不声称任何具体已安装版本**。
> 3. 未做 flat-layout + uv 的可行性 spike → 兼容性结论标 E4「待验证」，留 Step 3 只读探针。
> 4. 未测量全量 hash 的耗时 → 性能结论标「待 E1」，留 Step 9。

### 2.2 证据分层

| 级别 | 含义 | 本档使用 |
|------|------|---------|
| E1 | 本仓实测 / 只读探针 | **无**（untrusted，未执行） |
| E3 | 本仓代码事实（文件 + 行号） | §3.1 全部 |
| E4 | 方法判断 / 由 E3+T1-code 推导 | §3.2 方案对比、§3.3 指纹设计 |
| T1-code | 官方工具文档 / 官方实现 | uv 文档、pip 文档、pip-tools 文档、pandas API 文档 |
| T1 | 标准文档 | PEP 751（Final）、PEP 665（Rejected） |

### 2.3 调研范围

- **时间范围**: 2024-2026（PEP 751 起草 → Final；uv/pip 锁定能力现状）。
- **领域**: Python 依赖可复现性、缓存 key 完整性、环境指纹记录。
- **排除**: 容器镜像 digest 锁定、Nix/Bazel 等非 Python 构建体系、私有 PyPI 镜像治理。

---

## 3. 调研发现

### 3.0 发现总表

| # | 发现 | 主要来源 | 置信度 |
|---|------|---------|--------|
| F-1 | 全仓无任何锁文件：`requirements*.txt` / `requirements*.in` / `uv.lock` / `poetry.lock` / `Pipfile*` / `pylock.toml` 全部 0 命中 | Glob | ★★★★★ |
| F-2 | `pyproject.toml` 依赖全部为范围声明（`numpy>=1.22.0` 等，L25-39）；extras 见 L41-58；无 `[tool.uv]` / `[tool.pip-tools]`；`requires-python = ">=3.9"`（L10），包版本 3.11.7（L7） | [pyproject.toml L5-58](../../pyproject.toml#L5-L58) | ★★★★★ |
| F-3 | CI 每次运行 `pip install -e ".[all]"`（L88-90），无 pin、无 hash；外部 `Factor_DB` / `Factor_Trading` 从 GitHub **默认分支** clone 后 editable 安装（L48-86）→ **双层漂移**：PyPI 依赖 + 外部仓库 HEAD | [ci.yml L36-100](../../.github/workflows/ci.yml#L36-L100) | ★★★★★ |
| F-4 | CI Python 矩阵 3.10 / 3.11 / 3.12（L36），而 `requires-python >=3.9` → 3.9 未在 CI 覆盖；锁文件形态需处理多 Python 版本 | [ci.yml L33-37](../../.github/workflows/ci.yml#L33-L37) / [pyproject.toml L10](../../pyproject.toml#L10) | ★★★★★ |
| F-5 | `cache.py` 的 `_data_hash` 只采样 `head(50) + tail(50) + shape/columns/dtypes`，返回 `sha256(...)[:12]` = **48 bit**；docstring L156 写「16 位 hex = 64 bit」且「~2^32 条才有 50% 碰撞」→ 位数与碰撞概率均与代码不符（48 bit 的生日界约 2^24 条） | [cache.py L150-161](../../cache.py#L150-L161) | ★★★★★ |
| F-6 | `_data_hash` **不含 index**：只取 `df.head/tail` 的 values 与 shape/columns/dtypes。日期轴平移但数值不变时 hash 不变 → 可能命中错误缓存 | [cache.py L158-160](../../cache.py#L158-L160) | ★★★★★ |
| F-7 | `cache.py` 的 key = `sha256(step + factor + data_hash + params)[:16]`（L141-148），但**无 code version / schema version / source signature**；`get`（L87-95）只判断文件存在即返回，无内容指纹校验、无 meta → 算法变更后旧结果会被静默复用 | [cache.py L61-95](../../cache.py#L61-L95) / [L141-148](../../cache.py#L141-L148) | ★★★★★ |
| F-8 | L2 `cache_manager._compute_dataframe_fingerprint`（L142-161）同样是 head/tail 16 hex + `nan_ratio` + `shape`；读取时重算比对（L380-389）→ **中间段被改也检测不到**。但其 meta schema（`source_signature` / `code_version` / `created_at` / `data_type` / `index_freq` / `columns_freq`）可复用 | [cache_manager.py L142-161](../../backtest/cache_manager.py#L142-L161) / [L297-318](../../backtest/cache_manager.py#L297-L318) | ★★★★★ |
| F-9 | L2 有 `code_version` 代际校验（L349-357）：缓存代际 != 当前 `CODE_VERSION` 即 MISS 并删除；L1 无此机制 → 两层标准分叉 | [cache_manager.py L349-357](../../backtest/cache_manager.py#L349-L357) | ★★★★★ |
| F-10 | 调用面：L2 的 `CacheManager` 被 `fwd_returns_cache.py` L118 / `factor_cache.py` L148 / `price_cache.py` L129 以 `source_signature` 生产调用；L1 `PipelineCache` 仅被 legacy `pipeline.py`（L219 cache 参数 / L340-359 读写）与 tests 使用（`demo.py` 对 cache **0 引用**，Step 2 复核 grep 确认），`pipelines_v2.py` 0 命中 → **L1 缺陷当前潜伏**，但 P-039 验收 ② 仍要求修 | [fwd_returns_cache.py L118](../../backtest/fwd_returns_cache.py#L118) / [factor_cache.py L148](../../backtest/factor_cache.py#L148) / [price_cache.py L129](../../backtest/price_cache.py#L129) / [pipeline.py L219](../../pipeline.py#L219) | ★★★★★ |
| F-11 | `SpecificationLogger.log_run` 记录 `timestamp / run_type / factor_name / config / result`，`commit_hash = sha1(record 去掉 timestamp)[:8]`；v2 分支另有 `spec_id / values / value_type / parent_run_id / spec`。**无环境/依赖指纹字段**；新增字段会改变新记录的 `commit_hash`（旧记录不受影响） | [spec_log.py L40-95](../../backtest/specification_logger/spec_log.py#L40-L95) | ★★★★★ |
| F-12 | uv 官方文档：lockfile 记录精确版本与 hash（含传递依赖）；`--locked` 要求 lock 最新、否则报错；`--frozen` 直接使用 lock、不检查是否最新（适合 CI/Docker） | uv docs（§5.1） | ★★★★★（T1-code） |
| F-13 | pip 官方文档：`--require-hashes` 要求每项有 hash，任何带 `--hash` 的 requirements 会自动隐含该模式；pip-tools 用 `pip-compile --generate-hashes` 生成带 hash 的锁文件；pip 26.3 文档已出现 `pip lock` 命令，但项目未声明 pip 下限 → 可用性未验证 | pip docs / pip-tools docs（§5.1） | ★★★★★（T1-code） |
| F-14 | PEP 751 **Final**（Resolution 2025-03-31；Replaces 665；`pylock.toml` 规范在 2025-04 初版、2026-03 澄清文件名优先级）；PEP 665 状态为 **Rejected**（Superseded-By 751）→ 现行标准引用应选 751，不应把 665 当现行标准 | PEP 751 / PEP 665 / packaging guide（§5.1） | ★★★★★（T1） |
| F-15 | 全量指纹候选：`pandas.util.hash_pandas_object(obj, index=True)` 按底层值逐元素计算后聚合（DataFrame 返回逐行 uint64 序列），可选包含 index；object 列仅对可哈希内容（字符串等）确定；成本 O(T×N)，需实测 | pandas API 文档（§5.1） | ★★★★★（T1-code） |
| F-16 | 旧缓存迁移：key 变更会使旧 parquet 全部 miss；需 `CACHE_SCHEMA_VERSION` salt + CHANGELOG 预明示；旧文件可再生，删除安全；验收要求默认工件 SHA 逐位不变 | F-5/F-7 + P-039 验收 ④ | ★★★★★（E3/E4） |
| F-17 | 声明与实际安装可能分叉：`pyproject.toml` 把 `factor-db` 列为必装依赖（L38）、`factor-trading-v3` 列为 `backtest` extra（L45），而 CI 实际从 GitHub clone 后 editable 安装 → 若用解析器生成 lock，可能锁到索引版本而非 CI 的 editable 版本 | [pyproject.toml L36-45](../../pyproject.toml#L36-L45) / [ci.yml L48-86](../../.github/workflows/ci.yml#L48-L86) | ★★★★★ |
| F-18 | flat-layout：`[tool.setuptools.packages.find] where=[".."]`（L69-72），包根 = 仓库根、从父目录发现 → `uv sync` 若尝试构建项目本体，可能受此布局影响；需 Step 3 只读可行性探针 | [pyproject.toml L64-72](../../pyproject.toml#L64-L72) | ★★★★☆（E3 + E4 待验证） |

### 3.1 代码事实

#### 3.1.1 依赖声明与 CI 安装链

- `pyproject.toml`：
  - L10 `requires-python = ">=3.9"`；L7 版本 3.11.7。
  - L25-39 必装依赖：`numpy>=1.22.0`、`pandas>=2.0.0`、`scipy>=1.7.0`、`networkx>=2.8.0`、`pydantic>=2.0.0`、`duckdb>=0.10.0`、`statsmodels>=0.13.0`、`scikit-learn>=1.0.0`、`factor-db`。
  - L41-58 extras：`semantic` / `backtest` / `garch` / `optimizer` / `calib` / `dev` / `all`；`all` 不含 `factor-trading-v3`。
  - L69-72 flat-layout：`where=[".."]`、`include=["factor_pipeline*"]`。
- `ci.yml`：
  - L36 矩阵 `['3.10','3.11','3.12']` × `ubuntu-latest`。
  - L48-69 clone `Factor_DB` / `Factor_Trading`（默认分支），并把 `Factor_Trading` 重命名为 `Factor_Trading_v3.0`。
  - L71-86 对两个外部仓库 `pip install -e`。
  - L88-90 `pip install -e ".[all]" || pip install -e ".[dev]"`。
  - L96-100 从父目录跑 `python -m pytest factor_pipeline/tests/`。

**漂移面**：
1. PyPI 依赖：每次解析 `>=` 的最新兼容版本；
2. 外部仓库：默认分支 HEAD；
3. Python 小版本：矩阵内由 runner 决定（3.10.x / 3.11.x / 3.12.x 的 patch 级不固定）；
4. 传递依赖：无 lock，随上游发布漂移。

#### 3.1.2 L1 缓存（`cache.py`）

```python
# key: sha256(step:factor:data_hash:params)[:16]
def _data_hash(self, df):
    head = df.head(50).to_numpy().tobytes()
    tail = df.tail(50).to_numpy().tobytes() if len(df) > 50 else b""
    meta = f"{df.shape}|{list(df.columns)}|{df.dtypes.to_dict()}".encode()
    return hashlib.sha256(head + tail + meta).hexdigest()[:12]
```

问题清单：
1. **中间段盲区**：只读 head/tail 各 50 行，中间任意行变化不影响 hash；
2. **index 缺失**：日期/代码轴的值不参与 hash；轴平移但数值不变 → 命中错误结果；
3. **位数与注释不符**：`[:12]` = 48 bit，docstring 写「16 位 hex = 64 bit」，碰撞概率说明也按 64 bit 写；
4. **无 code/schema version**：同一输入在算法变更后仍命中旧结果；
5. **无 source signature**：数据来源（SQL/参数/加载时点）变化不影响 key；
6. **读路径无校验**：`get` 只看文件是否存在，无 meta/fingerprint 比对；缓存的 parquet 被替换/损坏也会被直接读出（parquet 解析失败才会抛错）；
7. **object dtype 风险**：`to_numpy().tobytes()` 对 object 列取的是对象指针而非内容，跨进程可能不确定（因子面板通常 float，但输入契约未限制）。

#### 3.1.3 L2 缓存（`backtest/cache_manager.py`）

- `_compute_dataframe_fingerprint`（L142-161）：head/tail 各 16 hex + `nan_ratio` + `shape`；与 L1 同属采样指纹，**中间段同样盲区**。
- `CacheMeta` 字段（L297-318 写入）：`cache_key / created_at / namespace / identifier / version / source_signature / data_fingerprint / code_version / data_type / index_freq / columns_freq`。
- 读路径（L325-417）：
  - `code_version` 代际校验（L349-357）→ 不匹配即删除并 MISS；
  - 数据文件存在性（L359-363）；
  - 读取后重算指纹并比对（L380-389 / L395-405）→ 不匹配即删除并 MISS。
- 生产调用（F-10）：`fwd_returns_cache` / `factor_cache` / `price_cache` 均传 `source_signature`。

**可复用与不可直接复用**：
- 可复用：meta schema、`code_version` 代际校验、读路径指纹比对、`source_signature` 约定；
- 不可直接复用：head/tail 指纹本身（同样漏中间段），必须替换为全量 hash。

#### 3.1.4 规格日志（`specification_logger`）

- `log_run` 的旧契约记录 `timestamp / run_type / factor_name / config / result`；`commit_hash = sha1(去掉 timestamp 的 record)[:8]`。
- v2 契约增加 `spec_id / values / value_type / parent_run_id / spec`，`spec_id` 缺省时按 `config` 的 canonical JSON SHA256 生成。
- 无环境字段。若把 `lock_hash` / `python_version` / `platform` 加入 record：
  - 新记录的 `commit_hash` 会变化（内容变了）；
  - 旧记录不改（append-only）；
  - 需要在 DESIGN 中明确字段名、是否参与 `commit_hash`、以及向后兼容断言。

### 3.2 锁定方案候选

| 方案 | 机制 | 优点 | 缺点 / 约束 | 适配本仓 |
|------|------|------|------------|---------|
| **A. uv.lock** | `uv lock` 生成 `uv.lock`；CI `uv sync --frozen`，或 `uv export --frozen -o requirements.txt` + `pip install --require-hashes`（`uv export --frozen` 已由官方 AWS Lambda 指南确认，§5.1 行 11） | 通用 lock（跨平台/多 Python marker）、含 hash 与传递依赖；`--frozen` 不检查更新 | 需引入 uv 工具链；`uv sync` 会尝试安装项目本体，flat-layout（`where=[".."]`）兼容性待验证；外部 editable 不在 lock 内 | 中（需 spike） |
| **B. pip-tools** | `pip-compile --generate-hashes` 生成 `requirements.lock`；CI `pip install --require-hashes -r requirements.lock` + `pip install -e . --no-deps` | 与现有 pip CI 最接近；hash 安装成熟；改动小 | 多 Python 版本需分别 lock（或接受单版本解析）；外部 editable 不覆盖；extra 组合需分别编译 | 高（改动最小） |
| **C. PEP 751 `pylock.toml`** | 标准锁文件；由 pip / uv / pdm 等生成与消费 | 标准、跨工具；含 hash | 工具支持与 pip 版本相关（`pip lock` 出现在 26.3 文档，项目未声明下限）；生态仍在落地 | 低-中（待验证） |
| **D. 现状 + `pip freeze` 工件** | CI 产出 `pip freeze` 文本 | 零改动 | 不是锁：无解析保证、无 hash、无法在安装前约束；只能事后审计 | 不推荐 |

**关键权衡**：
- 本仓 CI 是 pip 体系，B 的改动面最小；但多 Python 矩阵下，单份 pip-tools lock 可能在某些 Python 版本上解析出不同版本（marker/requires-python 差异）。
- A 的通用 lock 更适合多 Python 矩阵，但需要先验证 flat-layout 与外部 editable 的兼容性。
- C 是标准方向，但当前项目对 pip 版本无下限声明，不能假定 runner 自带 pip 支持 `pylock.toml`。
- **外部 editable（F-17）不属于任何 lock 方案的能力范围**：`Factor_DB` / `Factor_Trading_v3.0` 需单独 pin commit SHA（U-3）。

### 3.3 缓存内容指纹方案

#### 3.3.1 目标形态

```
content_hash = sha256(
    hash_pandas_object(df, index=True).to_numpy(dtype="uint64").tobytes()
    + canonical_json({
        "shape": df.shape,
        "columns": [str(c) for c in df.columns],
        "dtypes": [str(t) for t in df.dtypes],
        "index_name": df.index.name,
        "schema_version": CACHE_SCHEMA_VERSION,
      })
)[:16]

key = sha256(f"{step}:{factor}:{content_hash}:{params_json}:{code_version}")[:16]
```

- **index 纳入**：`index=True` 修复 F-6；`hash_pandas_object` 对 DataFrame 返回**逐行** uint64 序列（官方「element-wise」指按底层值逐元素计算后聚合为行 hash），故 `.to_numpy()` 得到 T 个行 hash；
- **dtype/列名纳入**：类型变化即失效；
- **schema/code version**：修复 F-7，代际变更即全失效；
- **ndarray**：`sha256(np.ascontiguousarray(arr).tobytes() + shape + dtype)[:16]`；
- **object dtype**：`hash_pandas_object` 对可哈希内容（字符串等）按内容确定 hash，避免 `tobytes()` 指针问题；**不可哈希的任意 Python 对象仍会抛 TypeError**，需在输入契约或测试中限定 object 列类型；
- **NaN**：pandas 官方 hash 对 NaN 有确定语义；需在测试中锁定（同位置 NaN 稳定、NaN 与数值互换即变化）。

#### 3.3.2 成本

- 正确性要求读全表：O(T×N)。采样方案无法检测中间段变化，因此**不能用采样换性能**。
- 对真实规模（1475×5688 ≈ 8.4M 格、242×5589 ≈ 1.35M 格）需在 Step 9 实测；若超过预算，可考虑：
  - 若调用方持有稳定且不可变的输入对象，可在对象上缓存内容 hash（须保证对象未被原地修改）；否则每次 get 仍需全量计算；
  - 仍保留 `get` 时的轻量校验（shape/mtime）作为第二道防线，但**不能替代**全量 hash。

#### 3.3.3 迁移

1. 引入 `CACHE_SCHEMA_VERSION`（如 `2`）并进入 key；
2. 旧 key 自然 miss，旧 parquet 可再生 → 可安全删除；
3. CHANGELOG 预明示「旧缓存全失效」；
4. 默认工件 SHA 必须逐位不变（缓存只影响命中率，不影响数值）；
5. 可选：把旧目录改名/归档，避免新旧混用。

### 3.4 测试缺口

1. **中间段变更测试缺失**：无「只改第 k 行（50<k<T-50）→ key 必须变化」的用例（当前实现必红）。
2. **index 变更测试缺失**：无「数值不变、日期轴平移 → key 必须变化」的用例。
3. **dtype 变更测试缺失**：float64 → float32 应失效。
4. **code/schema version 测试缺失**：版本 bump 后旧缓存必须 miss。
5. **NaN 语义测试缺失**：NaN 位置/数量变化必须失效。
6. **L1/L2 一致性测试缺失**：两层缓存对同一 DataFrame 应给出一致的内容指纹（若统一标准）。
7. **lock 测试缺失**：无「CI 使用 `--frozen` / `--require-hashes`」的机械断言；无「lock hash 写入规格日志」的断言。
8. **默认工件 SHA 测试缺失**：无「缓存 key 变更后默认工件 SHA 不变」的回归断言（P-039 验收 ④）。

### 3.5 冻结判据（J1-J6，预注册）

| # | 判据 | 通过条件 |
|---|------|---------|
| J1 | 锁文件可机械验证 | 仓库含 lock 文件；CI 安装命令含 `--frozen` 或 `--require-hashes`；安装成功 |
| J2 | 缓存 key 全量敏感 | 中间段/末尾/开头任一格变化 → key 变化；index/dtype 变化 → key 变化 |
| J3 | 旧缓存失效可预期 | `CACHE_SCHEMA_VERSION` 进入 key；旧 key 全 miss；CHANGELOG 明示 |
| J4 | 数值不变 | 默认工件 SHA 逐位不变；全量回归 0 新增失败 |
| J5 | 环境可追溯 | 每次 run 记录 lock hash + Python 版本 + 平台；可复现安装 |
| J6 | 两层标准一致 | L1 与 L2 使用同一内容指纹定义（或明确文档化差异与理由） |

---

## 4. 综合分析

### 4.1 关键发现总结

1. **依赖侧完全未锁定**：无 lock 文件，CI 每次解析 `>=` 并 clone 外部仓库默认分支，双层漂移。[★★★★★]
2. **缓存侧是采样指纹**：L1/L2 都只 hash head/tail，中间段变化不失效；L1 还缺 index、code_version、meta 校验。[★★★★★]
3. **L1 注释与代码双重不一致**：`[:12]` 是 48 bit，注释写 64 bit；碰撞概率说明按 64 bit 写。[★★★★★]
4. **L2 有可复用治理结构**：`code_version` 代际校验 + meta schema + `source_signature`，比 L1 成熟；可把 L1 对齐到 L2 并替换指纹算法。[★★★★★]
5. **锁定方案无免费午餐**：pip-tools 改动最小但多 Python 需多 lock；uv 通用 lock 更适合矩阵但需验证 flat-layout；PEP 751 标准但工具链待落地。[★★★★☆]
6. **外部 editable 不在 lock 覆盖范围**：必须在 CI 单独 pin commit SHA，否则锁了 PyPI 仍会漂移。[★★★★★]

### 4.2 技术 landscape

- **依赖锁定**：`uv.lock`（通用 lock，`--frozen`）与 pip-tools（hash requirements）是当前两条主流路线；PEP 751 提供了标准容器 `pylock.toml`，但安装端支持取决于 pip/工具版本。
- **缓存完整性**：采样 hash 是性能优化，不是正确性方案；全量内容 hash 是唯一能检测中间段变化的手段。pandas 官方 `hash_pandas_object` 提供了逐元素、可含 index 的稳定 hash。
- **环境指纹**：把 lock hash、Python 版本、平台、外部仓库 commit 写入运行记录，是「结论可复现」的最小闭环；`SpecificationLogger` 已有 append-only 与 commit_hash 机制，可直接扩展。

### 4.3 研究空白

- 仓内没有「依赖 → 运行 → 工件」的环境指纹链：规格日志只记 config/result，不记环境。
- 没有 L1/L2 统一的内容指纹标准，两层缓存各自演化。
- 没有针对「中间段数据变更」的回归测试，采样缺陷可以长期潜伏。

---

## 5. 幻觉抑制审查

### 5.1 来源验证表（F4）

| # | 引用 | ID / URL | 验证方式 | 状态 |
|---|------|----------|---------|------|
| 1 | uv — Locking and syncing | `docs.astral.sh/uv/concepts/projects/sync/` | WebSearch 命中官方文档；片段含 `--frozen` 语义 | ✅ |
| 2 | uv — CLI reference（`--locked` / `--frozen`） | `docs.astral.sh/uv/reference/cli/` | WebSearch 命中官方文档；片段含 `--locked` 要求 lock 最新 | ✅ |
| 3 | pip — Repeatable Installs | `pip.pypa.io/en/stable/topics/repeatable-installs/` | WebSearch 命中官方文档；片段含 hash-checking | ✅ |
| 4 | pip — `pip install`（`--require-hashes`） | `pip.pypa.io/en/latest/cli/pip_install/` | WebSearch 命中官方文档；片段含「Require a hash ... for repeatable installs」 | ✅ |
| 5 | pip-tools — 文档 v7.6.2（`--generate-hashes`） | `pip-tools.pypa.io/en/stable/` | WebSearch 命中官方文档；片段含 `pip-compile --generate-hashes` | ✅ |
| 6 | PEP 751 — pylock.toml | `peps.python.org/pep-0751/` | WebSearch 命中；Status **Final**、Replaces 665、Resolution 31-Mar | ✅ |
| 7 | PEP 665 — lock file format | `peps.python.org/pep-0665/` | WebSearch 命中；Status **Rejected**、Superseded-By 751 | ✅ |
| 8 | Python Packaging Guide — pylock.toml 规范 | `packaging.python.org/.../specifications/pylock-toml/` | WebSearch 命中；2025-04 初版、2026-03 文件名优先级澄清 | ✅ |
| 9 | pandas — `hash_pandas_object` | `pandas.pydata.org/.../pandas.util.hash_pandas_object.html` | WebSearch 命中官方 API 文档；片段含 element-wise + 可选 index | ✅ |
| 10 | pip — `pip lock` 命令 | `pip.pypa.io/en/stable/cli/pip_lock/` | WebSearch 命中 pip 26.3 文档；**可用性未在本仓验证** | ⚠️（仅观察） |
| 11 | uv — Using uv with AWS Lambda（`uv export --frozen`） | `docs.astral.sh/uv/guides/integration/aws-lambda/` | WebSearch 命中官方指南；原文片段含 `uv export --frozen --no-dev --no-editable -o requirements.txt`（Step 2 复核补检） | ✅ |

> **F4 说明**：外部引用 11 条 ≥3，已建表；第 10 条只作观察，不支撑方案裁决。
> **Layer / 日期**：检索日均为 2026-12-04（行 11 为 Step 2 复核补检）；Layer 见 §2.2；pip 文档以 stable 站点为准，v26.3/27.0.dev 为检索时快照版本；pip-tools v7.6.2；uv 文档未标版本。

### 5.2 技术声明验证

| 声明 | 依据 | 状态 |
|------|------|------|
| 全仓无锁文件 | Glob 0 命中 | ✅ E3 |
| CI 无 pin / hash | `ci.yml` L88-90 原文 | ✅ E3 |
| 外部仓库按默认分支 clone | `ci.yml` L59-64 | ✅ E3 |
| `_data_hash` 为 48 bit | `[:12]` 十六进制 = 48 bit | ✅ 代数 |
| 中间段变化不失效 | head/tail 采样逻辑 | ✅ E3/E4 |
| index 不参与 hash | 仅 values + shape/columns/dtypes | ✅ E3 |
| L2 有 `code_version` 校验 | L349-357 | ✅ E3 |
| `--frozen` 不检查 lock 最新 | uv 官方文档 | ✅ T1-code |
| `--require-hashes` 用于可重复安装 | pip 官方文档 | ✅ T1-code |
| PEP 751 为现行标准、PEP 665 已 Rejected | PEP 页面状态字段 | ✅ T1 |

### 5.3 待修正项 / 未取证

- [ ] **E1 空缺**：未执行 `pip freeze` / `uv lock` / 全量 hash 性能测试；所有性能与兼容性结论待 Step 9。
- [ ] **flat-layout × uv 兼容性**未验证（F-18，E4）。
- [ ] **pip 版本下限**未确认，无法判断 `pip lock` / `pylock.toml` 是否可用。
- [ ] **外部仓库 pin 策略**未定（commit SHA / tag / 发布包）。
- [ ] 未核对 `pyproject.toml` 中 `factor-db` / `factor-trading-v3` 在索引上的实际版本与 CI editable 版本的差异（F-17）。

---

## 6. 对设计的输入

### 6.1 可用的技术方案

1. **依赖锁定**：A uv.lock / B pip-tools hash lock / C PEP 751 `pylock.toml`；D 现状仅作对照。
2. **CI 改造**：在现有 `pip install -e` 之前增加锁安装步骤；保留外部 editable 安装但 pin commit SHA；`pytest` 前加 `pip check`。
3. **缓存指纹**：`hash_pandas_object(index=True)` + canonical meta + `CACHE_SCHEMA_VERSION` + `code_version`；L1/L2 统一。
4. **环境指纹**：`lock_hash = sha256(lock 文件字节)[:16]`，连同 Python 版本、平台、外部 commit 写入 `SpecificationLogger.log_run`。
5. **迁移**：`CACHE_SCHEMA_VERSION` bump + CHANGELOG + 旧缓存目录归档。

### 6.2 关键约束

- **多 Python 矩阵**（3.10/3.11/3.12）与 `requires-python >=3.9`：lock 必须跨版本可用，或明确 per-version lock。
- **flat-layout**（`where=[".."]`）：`uv sync` 若构建项目本体需验证；否则改用 `uv export` + pip。
- **外部 editable**：`Factor_DB` / `Factor_Trading_v3.0` 不在 lock 内；必须单独 pin。
- **声明分叉**（F-17）：`factor-db` / `factor-trading-v3` 的索引版本与 CI editable 版本可能不同，lock 方案必须处理。
- **零新增运行时依赖**：`hash_pandas_object` 来自 pandas，无需新依赖。
- **默认工件 SHA 逐位不变**：缓存 key 变更不得改变数值。
- **规格日志 append-only**：新增字段只能影响新记录，不能改写旧记录。

### 6.3 风险

| 风险 | 说明 | 缓解 |
|------|------|------|
| lock 与 extras 交互 | `[all]` 组合可能解析出不同版本 | 用 `--all-extras` / 显式 extras 清单锁 |
| hash 安装与 editable 冲突 | `--require-hashes` 下 editable 安装可能被拒 | 先装 lock（`--no-deps`），再 `pip install -e . --no-deps` |
| 旧缓存全失效 | 首次升级后命中率归零 | CHANGELOG 预明示 + 可再生说明 + 目录归档 |
| 全量 hash 性能 | 大面板每次 O(T×N) | Step 9 实测；必要时缓存 hash 到 meta |
| 外部仓库漂移 | 锁了 PyPI 仍漂移 | pin commit SHA + CI 校验 |
| 规格日志兼容 | 新字段改变 `commit_hash` | 只影响新记录；测试锁定旧记录不变 |

### 6.4 未决项登记（四元块）

- **U-1 锁定工具选择（uv / pip-tools / pylock）**
  - **判据**：多 Python 矩阵安装成功；外部 editable 与 flat-layout 不被破坏；CI 改动可回退
  - **触发条件**：Step 3 DESIGN 起始；flat-layout spike 失败则切换方案
  - **当前倾向**：先做 uv 只读 spike；若 flat-layout 不兼容则选 pip-tools（改动最小）
  - **证据等级**：E4（待 E1 验证）

- **U-2 多 Python 版本的 lock 形态**
  - **判据**：3.10/3.11/3.12 均可安装同一 lock（或各自的 lock）；3.9 是否纳入
  - **触发条件**：lock 方案确定后
  - **当前倾向**：优先 universal lock；否则 per-version lock 并在 CI 矩阵分派
  - **证据等级**：E4

- **U-3 外部 editable 仓库 pin**
  - **判据**：CI clone 指定 commit SHA/tag；`Factor_DB` / `Factor_Trading_v3.0` 版本可追溯
  - **触发条件**：lock 方案落地时；外部仓库发版时
  - **当前倾向**：commit SHA pin + 环境变量集中管理；是否并入 P-039 或 P-042 由 DESIGN 裁决
  - **证据等级**：E3 + E4

- **U-4 缓存指纹范围与统一**
  - **判据**：L1/L2 使用同一内容指纹定义；中间段/index/dtype 变化均失效；默认工件 SHA 不变
  - **触发条件**：Step 3 设计缓存层时
  - **当前倾向**：统一为 `hash_pandas_object(index=True)` + canonical meta；L1 对齐 L2 的 `code_version` 与 meta 结构
  - **证据等级**：E3/E4

- **U-5 lock hash 写入 `specification_logger` 的形态**
  - **判据**：每次 run 可读出 lock hash / Python 版本 / 平台；旧记录不变；新记录 commit_hash 可复算
  - **触发条件**：Step 5 IMPLEMENTATION 定义字段时
  - **当前倾向**：新增 `environment` 子字典（`lock_hash` / `python` / `platform` / `repo_commits`），参与新记录的 `commit_hash`
  - **证据等级**：E3 + E4

---

## 7. 参考文献

1. Astral. (2026). *uv — Locking and syncing*. https://docs.astral.sh/uv/concepts/projects/sync/
2. Astral. (2026). *uv — CLI reference*. https://docs.astral.sh/uv/reference/cli/
3. Python Packaging Authority. (2026). *pip — Repeatable Installs*. https://pip.pypa.io/en/stable/topics/repeatable-installs/
4. Python Packaging Authority. (2026). *pip install — `--require-hashes`*. https://pip.pypa.io/en/latest/cli/pip_install/
5. Python Packaging Authority. (2026). *pip-tools documentation v7.6.2 — `--generate-hashes`*. https://pip-tools.pypa.io/en/stable/
6. Cannon, B. (2025). *PEP 751 — A file format to record Python dependencies for installation reproducibility*. https://peps.python.org/pep-0751/
7. Cannon, B. (2021). *PEP 665 — A file format to list Python dependencies for reproducibility of an application*（Rejected）. https://peps.python.org/pep-0665/
8. Python Packaging Authority. (2026). *pylock.toml Specification*. https://packaging.python.org/en/latest/specifications/pylock-toml/
9. pandas development team. (2026). *pandas.util.hash_pandas_object*. https://pandas.pydata.org/docs/reference/api/pandas.util.hash_pandas_object.html
10. Python Packaging Authority. (2026). *pip lock*. https://pip.pypa.io/en/stable/cli/pip_lock/

---

## 8. Step 2 异构复核记录（2026-12-04）

> **复核者**：异构模型 pass（与 Step 1 产出不同基座），未参与 Step 1 写作。
> **复核范围**：全部 E3 锚点逐条重抓比对（pyproject / ci.yml / cache.py / cache_manager.py / 三个生产缓存类 / spec_log.py）；调用面 Grep 重扫；官方文档关键 flag 独立重检；机械校验。`pip freeze` / `uv lock` / 全量 hash 性能等 E1 仍未执行（untrusted）。

### 8.1 核验矩阵

| 项 | 方式 | 结果 |
|----|------|------|
| E3 锚点 | 逐条重读源码 | 全部命中，0 漂移（含 F-2 依赖清单、F-3 CI 双层漂移、F-5 48bit/64bit 注释错位、F-8/F-9 L2 结构、F-11 spec_log 字段与 commit_hash 计算） |
| 调用面 | Grep 重扫 | `demo.py` 对 cache **0 引用**（R-1 修正 F-10）；L2 三缓存类 `source_signature` 生产调用确认；`pipelines_v2.py` 仅引用 `cache_manager.CODE_VERSION` |
| 官方文档 | WebSearch 重检 | `uv export --frozen` 由官方 AWS Lambda 指南确认（R-3）；PEP 751 Final / PEP 665 Rejected 复确认 |
| 机械校验 | 表格列数 / front-matter / F4 ≥3 / U 四元块 | 0 不一致；F4 11 条 ≥3；U-1~U-5 齐备 |

### 8.2 发现与处置（0×P1 / 0×P2 / 4×P3，全部就地修复）

| # | 级别 | 发现 | 处置 |
|---|------|------|------|
| R-1 | P3 | F-10 称 L1 被「demo.py」使用，实核 `demo.py` 对 cache 0 引用（Grep 0 命中） | 已修正调用面（F-10） |
| R-2 | P3 | F-15 / §3.3.1 对 `hash_pandas_object` 语义表述不精确：DataFrame 返回逐行 uint64；object 列仅对可哈希内容确定，任意 Python 对象会抛 TypeError | 已收紧措辞并补输入契约约束（F-15 / §3.3.1） |
| R-3 | P3 | 方案 A 的 `uv export --frozen` 原表述未给证据源，实为官方 AWS Lambda 指南确认的路径（`uv export --frozen -o requirements.txt`） | 已升级为官方确认并补引用（§3.2 / §5.1 行 11） |
| R-4 | P3 | F4 说明中 pip 文档版本快照（v26.3/27.0.dev）易误读为「最新版」 | 已注明以 stable 站点为准（F4 说明） |

### 8.3 结论

**PASS_WITH_FIXES**：0×P1 / 0×P2 / 4×P3，全部就地修复 → v1.0 → **v1.1 verified**。E1 空缺维持 §5.3 披露；Step 3 起始须先闭合 U-1（uv 只读 spike）与 U-3（外部仓库 pin）。

---

**Review 签字**: _________ 日期: _________
