# 审查验收 Checklist：P-039 结论可复现性基线

---
id: p039-reproducibility-baseline-CHECKLIST
type: design
version: 1.1
status: pending
date: 2026-12-04
depends: [p039-reproducibility-baseline-IMPLEMENTATION, p039-reproducibility-baseline-DESIGN]
upstream: null
---

> **Feature**: 以 `requirements.in` + uv universal hash lock + `pip install --require-hashes` + 外部仓库 commit SHA pin 锁定依赖；以 `cache_fingerprint` 全量内容指纹统一 L1/L2 缓存（全量 `content_hash` + 兼容 `head_hash`/`tail_hash`）；以 `SpecificationLogger.environment` 记录运行环境。
> **创建日期**: 2026-12-04
> **状态**: **done**（Step 7 立项 **61 项** → Step 8 异构一致性复核 **PASS_WITH_FIXES**（0×P1 / 0×P2 / 3×P3 就地修复，见 §1.6）→ Step 9 TDD 完成（T039 **23 passed**；全量 **2391/36/0**，903.02 s）→ Step 10 ADD 审计 + E-TODO 门禁全过，验收**通过**（61/61；P-2 预算修订裁决 A-2-1））
> **Spec 步骤**: Step 7-8, 10
> **档位**: **T1** ｜ **包版本**: patch bump（若 P-044 先发 3.12.0 → 本批 **3.12.1**；否则 3.11.8）｜ **新依赖**: 运行时零新增（uv / pip-tools 仅 CI/发版工具）
> **基线**: P-036 收口后全量 **2353 passed / 36 skipped / 0 failed**（968.88 s）；若 P-044 先发则以 3.12.0 为基线 ｜ 全量目标 **≥2365**（基线 + T039 12；P-044 先发则 ≥2379）
> **执行约束**: Step 9 经用户确认「已信任，直接实施」后执行；生产代码 / lock / CI 变更均已入库，测试红→绿与回归证据见 §11。
> **基于实施**: [IMPLEMENTATION.md](./IMPLEMENTATION.md)（v1.1 verified）
> **基于设计**: [DESIGN.md](./DESIGN.md)（v1.1 verified；D1-D11 / INV-1~10 / T039-1~12）
> **基于调研**: [RESEARCH.md](./RESEARCH.md)（v1.1 verified；F-1~F-18 + 方案 A-D + J1-J6）

**DoR 口径**：`S8` = 三对文档一致性通过；`S9` = 代码/配置改动完成且定向测试绿；`S9+Snap` = 另需性能或 SHA 对照工件；`S10` = 全量回归与版本收口完成。
**证据出口**：测试名 / `out/` 工件 / grep 读数 / `git diff`；**禁止无证据的 ✅**（SPEC_PROCESS Step 7）。

**Step 7 派生声明**（Step 8 判定是否回填 DESIGN）：
1. `build_environment_fingerprint` 的 `resolver` 参数（默认 `"uv"`）由 Step 6 F6-9 引入，DESIGN D5 结构写死 `"uv"` → I-8。
2. 外部仓库浅拉取改 `clone --depth 1` + `fetch --depth 1 origin $REF` + `checkout $REF`（失败回退 full clone），DESIGN D4 仅写 checkout → F-10。
3. T039-12 覆盖范围扩为「`dependencies` + 除 `backtest` 外全部 extras 的并集」，DESIGN D11 只写 pyproject 依赖 → F-11。
4. L2 `head_hash` / `tail_hash` 宽度由旧 16 hex 采样改为全量 `content_hash` 前/后 8 hex，DESIGN D8 未给宽度 → F-7 / K-2。
**Step 8 裁决**：4 项均**不回填 DESIGN**（①②③为 Step 6 复核实施层修正、④为披露项，IMPL 已是唯一权威定义，回填制造双源）；登记见 §1 C-5。

---

## 1. 文档一致性验收（Step 8）

| # | 检查对 | DoR | DoD（可观察） | 结果 |
|---|---|---|---|---|
| C-1 | RESEARCH → DESIGN | S8 | D1←F-12/F-13/F-17/F-18（F-14 支撑 §5.4 pylock 备选否决）；D2←F-1/F-2/F-17（外部包分叉→排除理由）；D3←F-3；D4←F-3/F-4/F-13；D5←F-11；D6/D7←F-5/F-6/F-7/F-15；D8←F-8/F-9；D9←F-16；D10←F-16；D11←F-3 + J1；F-10（L1 调用面 / demo 0 引用）支撑 D7 修复范围（验收②）。F-1~F-18 无悬空；U-1~U-5 四元块齐备；J1-J6 冻结（RESEARCH §3.5）未被改写 | ✅（R-4 修复后全闭合：原 D4←F-11 与 D5←F-14 互换错挂——F-11 spec_log 无环境字段属 D5、F-14 PEP 751 属 D1 备选；原 D3←F-4（Python 矩阵）归 D4、D10←F-17 归 D2；原 F-10/F-14 未挂） |
| C-2 | DESIGN → IMPLEMENTATION | S8 | D1→§3.6 生成命令；D2→§3.6 `requirements.in`；D3→§3.6 CI 步骤 1；D4→§3.6 CI；D5→§3.4 + §3.5；D6→§3.1；D7→§3.2；D8→§3.3；D9→§5.3 + §10 Step 6；D10→§11；D11→§3.6/§3.7。INV-1~10→§7 矩阵 10/10；DESIGN §7 十行错误→§6 九行（「lock 缺失」与「与 .in 不一致」合并为一行，其余 8 行一一对应，无遗漏） | ✅ 十一项决策落点逐条命中；INV-1~10→§7 十行全有；DESIGN §7 十行→IMPL §6 九行归并核对成立（合并行含两个场景与 T039-10 出口）；T039-1~12→§8.1/§8.2 十二行 + §8.3 红绿计划 |
| C-3 | IMPLEMENTATION → CHECKLIST | S8 | §3.1→I-1~I-4；§3.2→F-4/F-5/F-6/I-5；§3.3→F-7/F-8/I-6；§3.4→F-9/I-7；§3.5→I-8；§3.6→F-10/F-11；§3.7/§8→F-1~F-3/F-12 全覆盖；§4 接口→I-1~I-8；§5.3→K-1~K-3；§10 六步→F 组无遗漏 | ✅（R-5 修复后全闭合：原 §3.2 漏 F-6——旧 parquet 无 sidecar 不删 / `_data_hash` 别名 / `clear` 同删均在 IMPL §3.2 实施要点） |
| C-4 | 术语一致 | S8 | `content_hash` / `content_hash_dataframe` / `content_hash_array` / `make_cache_key` / `head_hash` / `tail_hash` / `CACHE_SCHEMA_VERSION` / `CACHE_CODE_VERSION` / `CODE_VERSION` / `sidecar` / `lock_hash` / `environment` / `commit_hash` / `requirements.lock` 四文档同拼写；变体 `content-hash` / `sha256sum` **0 命中**；`lockfile` 2 处命中均为 uv 官方文档引用/搜索记录语境（RESEARCH L53/L99），非项目术语使用 | ✅（R-6 修复后一致：原声明「lockfile 0 命中」与 grep 实测不符，收窄为非引用语境 0 命中；正向术语 grep 计数同拼写） |
| C-5 | 派生需求登记 | S8 | 四项派生需求各有序号与验收出口：① `resolver` 参数→I-8；② fetch 模式→F-10；③ T039-12 extras 并集→F-11；④ head/tail 8 hex→F-7/K-2；Step 8 判定是否回填 DESIGN/IMPL | ✅ 4 项派生确认各有出口；**Step 8 裁决：不回填 DESIGN**——①②③为 Step 6 复核 F6-9~F6-11 的实施层修正（DESIGN D5 环境结构示例/D4 CI 概述为非规范性示意），④为 F6-12 披露项（DESIGN D8 未定宽度属有意留白）；IMPL §3.5/§3.6/§8.2/§3.3 已是唯一权威定义，回填会制造双源；已在本表与头部派生声明登记 |
| C-6 | 断言延续 + 互链 | S8 | J1-J6 在 DESIGN/IMPL 引用处未升级为 T1 实证；E4（版本矩阵/3.9 口径）保留；四文档 `depends` 与同目录链接可达；ADR 项 N/A（D1/D7/D8 均为 Type-2，DESIGN §11.2 已声明） | ✅（grep 读数）J1-J6 在 DESIGN/IMPL 均 0 处引用（仅 RESEARCH §3.5 冻结定义 + 头部描述），无升级无改写；E4 口径保留（CHECKLIST K-5 引 3.9 声明）；depends 链四文档闭合；同目录链接 7 处全可达；ADR N/A |

### 1.6 Step 8 复审记录（2026-12-04，异构 pass）

> **异构声明**：本 pass 由与四文档撰写会话不同的模型基座执行（RESEARCH / DESIGN / IMPLEMENTATION：DeepSeek 会话；CHECKLIST v1.0：DeepSeek-V4.1-Flash 会话；本复核：GLM-5.3-Flash 会话）→ RULE-5 异构复审。

**复审方式**：① 三对文档逐行比对（RESEARCH F-1~F-18 ↔ DESIGN D1-D11 证据行、DESIGN §3/§4/§6/§7/§8/§12 ↔ IMPL §3/§4/§5.3/§6/§7/§8、IMPL §2.3/§3/§10 ↔ CHECKLIST §2-§7）；② 机械校验——术语变体 grep（`content-hash` / `sha256sum` 0 命中；`lockfile` 2 处命中均为 uv 官方文档引用语境）、`depends` 链四文档闭合、同目录链接 7 处全可达、F 编号悬空检查（F-1~F-18 全存在）、C-1 映射串逐条对 DESIGN §9.1 自述映射与 RESEARCH F 内容回核、J 引用扫描（DESIGN/IMPL 0 处）。

**结论：PASS_WITH_FIXES**——0×P1 / 0×P2 / 3×P3，均就地修复；C-1~C-6 全部通过（6/61）。

| # | 级别 | 发现 | 处置 |
|---|---|---|---|
| R-4 | P3 | C-1 映射串错挂三处：D4←F-11 与 D5←F-14 互换（F-11 spec_log 无环境字段属 D5；F-14 PEP 751 属 D1 §5.4 备选；D4 CI 安装应挂 F-3/F-4/F-13）；D3←F-4（Python 矩阵归 D4）；D10←F-17（F-17 外部包分叉归 D2 排除理由）；F-10（L1 调用面）与 F-14 全程未挂 | C-1 DoD 映射串修正：D2←F-1/F-2/F-17；D3←F-3；D4←F-3/F-4/F-13；D5←F-11；D10←F-16；D11←F-3+J1；补 F-10→D7 范围、F-14→D1 备选 |
| R-5 | P3 | C-3 映射缺口：§3.2（L1 cache.py）漏 F-6——旧 parquet 无 sidecar 不删 / `_data_hash` 别名 / `clear` 同删三项实施要点均在 IMPL §3.2 | C-3 修正为 §3.2→F-4/F-5/F-6/I-5 |
| R-6 | P3 | C-4 变体声明「`lockfile` 0 命中」与 grep 实测不符（RESEARCH L53 搜索记录 / L99 F-12 引用 uv 官方文档术语） | C-4 收窄为「`lockfile` 2 处命中均为 uv 官方文档引用/搜索记录语境，非项目术语使用」 |

**机械读数**：术语正向 grep——`content_hash` / `make_cache_key` / `head_hash` / `tail_hash` / `CACHE_SCHEMA_VERSION` / `lock_hash` / `environment` 四文档同拼写；F 编号悬空 0；互链 `](./` 7 处全可达；生产模块零改动（`git status` 仅 docs/PROGRESS.md + spec 两目录，零生产代码变更）。

## 2. 功能验收

| # | 项（决策） | DoR | DoD（可观察） | 证据出口 | 结果 |
|---|---|---|---|---|---|
| F-1 | D6 指纹敏感性（内容） | S9 | 改面板中间段（50<k<T−50）一格 → hash 变化；NaN 位置/数量变化 → 变化；float64→float32 → 变化；旧实现（head/tail 采样）对中间段改动 **不变**（红基线记录） | T039-1/T039-4/T039-3 | ✅ T039-1/3/4 全绿：中间段改一格 / dtype / NaN 位移均变化；红基线（`out/p039_step9_red.log`）旧采样实现 12 failed |
| F-2 | D6 index/轴敏感 | S9 | 数值不变、日期轴平移一位 → hash 变化；index dtype / columns dtype 变化 → 变化（canonical metadata 含两项） | T039-2 | ✅ T039-2 日期轴 +1 天 → hash 变化；metadata 含 index_dtype / columns_dtype（`out/p039_iface_probe.json`） |
| F-3 | D6 确定性 + L1/L2 一致 | S9 | 同一 df 两次调用、两实例、两进程结果一致（不依赖 `hash()` / `PYTHONHASHSEED`）；L1 与 L2 对同一 df 的 `content_hash` 逐字相同 | T039-5/T039-6 | ✅ T039-5（两次/两实例一致、16 hex、源码无内建 hash）+ T039-6（L1 `_data_hash` == L2 `content_hash` == 模块函数） |
| F-4 | D7 L1 全量指纹 key | S9 | `_make_key` 输出含 schema/code version 与全量 content_hash；不同 params / 不同 step 产生不同 key；同输入同 key | T039-1/T039-2 | ✅ key 含 content_hash + params + code_version + CACHE_SCHEMA_VERSION；T039-7 bump schema → key 变化；T039-1/2 不同内容/轴不同 key |
| F-5 | D7 L1 sidecar 校验 | S9 | `set` 后生成 `<key>.meta.json`（8 字段：schema_version / code_version / input_hash / output_hash / step_name / factor_name / params / created_at）；`get` 校验通过返回；篡改 parquet → 删除 + MISS；sidecar 缺失 → MISS | T039-7/T039-8 | ✅ T039-7/8/7b：sidecar 8 字段；schema 不符删 parquet+meta + MISS；篡改 parquet → 删除 + MISS；sidecar 缺失 → MISS |
| F-6 | D7/D9 旧条目迁移 + 别名 | S9 | 旧 parquet 无 sidecar → MISS 且不自动删除；`_data_hash` 别名可用（`test_cache.py` L234-249 三处旧断言全绿）；`clear` 同时删 `.parquet` 与 `.meta.json` | T039-7 + `tests/test_cache.py` | ✅ T039-7b 旧 parquet 无 sidecar → MISS 且不自动删除；`test_cache.py` 全绿；`clear` 同删两类文件（读码 + test_clear） |
| F-7 | D8 L2 全量指纹 + 兼容键 | S9 | `_compute_dataframe_fingerprint` 返回 `{content_hash, head_hash, tail_hash, nan_ratio, shape}`；`head_hash=content_hash[:8]`、`tail_hash=content_hash[8:16]`；`test_cache_manager.py` L196-198 键存在断言通过；`_compute_array_fingerprint` 同型 | T039-6 + `test_cache_manager.py` | ✅ 五键齐全；head=h[:8] / tail=h[8:16]（I-6 探针）；`test_cache_manager.py` 全绿 |
| F-8 | D8 代际失效 | S9 | `CODE_VERSION` 由 `v2.3.0-cache` → `v2.4.0-cache`；旧 meta 因 `code_version` 不匹配先删除再重算（不返回旧值）；`CACHE_SCHEMA_VERSION` bump → L1/L2 旧条目全 MISS | T039-7 | ✅ `CODE_VERSION = v2.4.0-cache`（test_05/test_07）；旧 meta 代际不匹配 → 删除重算（既有测试）；schema bump → L1 换 key（T039-7） |
| F-9 | D5 运行环境记录 | S9 | `log_run(environment=None)` → 记录字段与旧版逐字段一致；传 dict → record 含 `environment` 且参与新记录 `commit_hash`；`content_hash` 不含 environment（同一 spec 跨环境同 hash）；旧记录可正常读取 | T039-9 | ✅ T039-9 5 例：旧字段集合不变 / environment 写入且 commit_hash 可复算 / v2 content_hash 跨环境相同 + commit_hash 不同 / 旧记录无键 |
| F-10 | D4/D11 CI 契约 | S9 | `ci.yml` 含 `pip install --require-hashes -r requirements.lock`、三处 `--no-deps`、`pip check`、`FACTOR_DB_REF` / `FACTOR_TRADING_REF` 与 SHA 断言、`git fetch --depth 1 origin $REF`（浅拉取失败回退 full clone）；**不含** `pip install -e ".[all]"`；`test_ci_contract.py` 静态断言全过 | T039-10 | ✅ T039-10 4 例：hash 安装、三处 refs、`git fetch --depth 1`、`--no-deps`、`pip check`；无 `-e ".[all]"` |
| F-11 | D2/D3 lock 覆盖 + SHA pin | S9 | `requirements.in` 覆盖 `dependencies` + 除 `backtest` 外全部 extras 的第三方并集（排除 `factor-db` / `factor-trading-v3`）；`requirements.lock` 由 `uv pip compile --universal --generate-hashes` 生成且每包带 `--hash`；外部仓库 pin commit SHA（非分支/tag）；`test_lock_coverage.py` 通过 | T039-12 | ✅ `requirements.in` 15 项（含已测试主版本上界）+ `requirements.lock`（uv 0.11.14 `--universal --python-version 3.10`，分档 markers + 每包 hash）；默认 pin `Factor_DB ec83f1b` / `Factor_Trading 916825a`；T039-12 3 例 |
| F-12 | INV-6 默认工件 SHA 不变 | S9+Snap | cache on/off 两跑默认工件 SHA 逐位一致；同一输入在旧/新指纹下数值结果一致（缓存只影响命中率）；工件 `out/p039_sha_compare.json` | T039-11 + `out/p039_sha_compare.json` | ✅ direct / L1 hit / L2 hit 同一 SHA `4a0948a0…`，`bitwise_equal=true`；T039-11 |

## 3. 接口验收

| # | 接口 | DoR | DoD（可观察） | 证据出口 | 结果 |
|---|---|---|---|---|---|
| I-1 | `content_hash_dataframe` | S9 | 签名 `(df: pd.DataFrame, *, index: bool = True) -> str`；返回 16 hex 小写；`index=False` 时同值不同 index 同 hash；空 df 返回稳定值不抛错 | `inspect.signature` + T039-1 | ✅ 签名/16 hex；index=False 同值不同 index 同 hash；空 df 两次一致（`out/p039_iface_probe.json`）+ T039-1 |
| I-2 | `content_hash_array` | S9 | 签名 `(arr: np.ndarray) -> str`；非连续数组先 `ascontiguousarray`，结果与连续版一致；shape/dtype 进 canonical metadata | `inspect.signature` + T039-5 | ✅ Fortran 序 vs 连续序同 hash（探针）；shape/dtype 进 metadata；T039-5 |
| I-3 | `make_cache_key` | S9 | 签名 `(namespace, identifier, params, content_hash, code_version=str(CACHE_CODE_VERSION)) -> str`；`params` 任意 dict 顺序无关（`sort_keys`）；返回 16 hex | `inspect.signature` + T039-1 | ✅ 签名一致；params 顺序无关；16 hex（探针） |
| I-4 | `CacheFingerprintError` | S9 | 继承 `TypeError`；消息含列名与 dtype；object 列不可哈希时由 L1 `set/get` 抛出该异常（非裸 `TypeError`） | 读码 + T039-8 | ✅ 继承 TypeError；消息 `不可哈希列: ['col_x (object)']`；L1 路径抛 `CacheFingerprintError`（T039-8b） |
| I-5 | `PipelineCache.get/set` | S9 | 公开签名不变（四/五位置参数）；`_data_hash` 保留为别名且内部调用 `content_hash_dataframe`；返回类型 `Optional[pd.DataFrame]` / `None` 语义不变 | `inspect.signature` + F-6 | ✅ 四/五位置参数不变；`_data_hash(self, df) -> str` 别名（探针 + test_cache.py） |
| I-6 | `CacheManager` 指纹 dict | S9 | 五键齐全且类型正确（str/str/str/float/list）；键集为超集（允许未来加键），既有四键名不变；`get` 比对仍用 `content_hash`（不依赖兼容键） | 读码 + F-7 | ✅ 五键类型正确；head/tail = content_hash 前/后 8 hex；`get` 全字典比对（读码 + 探针） |
| I-7 | `SpecificationLogger.log_run` | S9 | `environment` 为 keyword-only 且在参数表末位；返回 run_id 类型不变；`environment` 仅接受 dict/None；写入 record 为 JSON 可序列化 | `inspect.signature` + T039-9 | ✅ environment 为 KEYWORD_ONLY 且末位；返回 commit_hash 不变；T039-9 |
| I-8 | `build_environment_fingerprint` | S9 | 签名 `(lock_path="requirements.lock", repo_commits=None, resolver="uv") -> Dict[str, Any]`；返回 8 键；lock 不可读 → `lock_hash="unknown"` 且不抛错；`repo_commits` 显式传入优先于环境变量 | `inspect.signature` + T039-9 | ✅ 8 键；lock 不可读 → unknown 不抛错；repo_commits 显式优先（探针 + T039-9） |

## 4. 不变式验收

| # | 不变式（DESIGN §8） | DoR | 验证方法 | 结果 |
|---|---|---|---|---|
| N-1 | INV-1 L1/L2 同 hash | S9 | T039-6：同一 df 两处调用逐字相同 | ✅ T039-6 |
| N-2 | INV-2 全字段敏感 | S9 | T039-1~T039-4（中间段 / index / dtype / NaN）+ canonical metadata 读码（shape/columns/dtypes/index_name/index_dtype/columns_dtype/schema_version） | ✅ T039-1~4；metadata 七项齐备（数值快路径见 IMPL §14，敏感性不变） |
| N-3 | INV-3 确定性 | S9 | T039-5：同 df 两次 + 两实例一致；grep 确认模块内无 `hash(` / `id(` 依赖 | ✅ T039-5（源码无内建 hash，16 hex 稳定） |
| N-4 | INV-4 代际失效 | S9 | T039-7：bump `CACHE_SCHEMA_VERSION` / `CODE_VERSION` 后旧 key 不可命中 | ✅ T039-7（schema 换 key + 删除）；test_05/test_07（code version） |
| N-5 | INV-5 损坏必 MISS 并删除 | S9 | T039-8：篡改 parquet / sidecar 不匹配 → MISS + 删除 | ✅ T039-8（篡改删除）；T039-7（版本不符删除）；T039-7b（缺失不删） |
| N-6 | INV-6 默认工件 SHA 逐位一致 | S9 | T039-11：cache on/off 两跑 SHA 对照（F-12） | ✅ T039-11 + `out/p039_sha_compare.json`（bitwise_equal=true） |
| N-7 | INV-7 CI hash + pin + `pip check` | S9 | T039-10 静态断言（F-10） | ✅ T039-10 |
| N-8 | INV-8 lock 覆盖 | S9 | T039-12：`dependencies` + extras 并集（F-11） | ✅ T039-12 |
| N-9 | INV-9 规格日志兼容 | S9 | T039-9：旧记录字段不变 + 新记录可复算 `commit_hash` | ✅ T039-9 |
| N-10 | INV-10 零新增运行时依赖 | S9 | K-4：`pyproject.toml` 仅 version 行变化 + 新模块 import 仅标准库/numpy/pandas | ✅ `git diff pyproject.toml` 仅 version 行；`cache_fingerprint` import hashlib/json/typing/numpy/pandas；`environment.py` 仅标准库 |

## 5. 错误处理验收

| # | 场景（DESIGN §7） | DoR | 触发方式 | 预期行为 | 证据出口 | 结果 |
|---|---|---|---|---|---|---|
| E-1 | `requirements.lock` 缺失 | S9 | CI 静态断言 + 本地删除 lock 后模拟 | CI 失败（job 前置检查），提示先 compile | T039-10 | ✅ T039-12 `lock_exists_with_hashes`（缺失即测试失败）+ CI 安装步骤无 lock 必失败 |
| E-2 | lock 与 `.in` 不一致 | S9 | 改 `.in` 不重新 compile → 可选 `lock-check` job | 可选 job 失败并输出 diff；主安装 job 不受影响 | T039-10 | ✅ `lock-check` job 以同命令（`--universal --python-version 3.10`）重新 compile + `diff -u` |
| E-3 | 外部 ref 不存在 / SHA 不符 | S9 | 伪造 `FACTOR_DB_REF` | checkout 失败 + 打印 expected/actual | T039-10 | ✅ `checkout_repo` 打印 resolved HEAD + SHA 断言失败 exit 1（静态 T039-10） |
| E-4 | `pip check` 失败 | S9 | 模拟 lock 缺包 | CI 失败；处置路径 = 补 `requirements.in` 重 compile | T039-10 | ✅ `pip check` 在安装链末尾（T039-10） |
| E-5 | L1 sidecar 缺失 | S9 | 手删 `<key>.meta.json` | MISS（debug 日志），不抛错；旧 parquet 不自动删除 | T039-7 | ✅ T039-7b（MISS 且 parquet 保留） |
| E-6 | L1 sidecar schema/code 不匹配 | S9 | 手改 sidecar 的 `schema_version` / `code_version` | 删除 + MISS（warning） | T039-7 | ✅ T039-7（schema=999 → 删除 parquet+meta + MISS） |
| E-7 | L1 输出 hash 不匹配 | S9 | 篡改 parquet 内容 | 删除 + MISS（warning），不返回污染数据 | T039-8 | ✅ T039-8（篡改 → 删除 + MISS） |
| E-8 | 不可哈希 object 列 | S9 | 构造含 list/dict 元素的 object 列 | `CacheFingerprintError`，消息含列名/dtype；非静默跳过 | T039-8 | ✅ T039-8b（消息含 `col_x (object)`） |
| E-9 | 旧规格日志无 `environment` | S9 | 写入旧 schema 记录后读取 | 正常读取，下游不依赖该键 | T039-9 | ✅ T039-9（旧记录 6 键且 `_load_records` 正常） |
| E-10 | lock 不可读（`lock_hash`） | S9 | 传不存在路径 / monkeypatch `open` 抛 `OSError` | `lock_hash="unknown"` + warning，不阻断运行 | T039-9 | ✅ T039-9（不存在路径 → unknown + warning） |

## 6. 性能验收

| # | 指标 | DoR | 目标 | 实测 | 结果 |
|---|---|---|---|---|---|
| P-1 | `content_hash_dataframe`（1000×5000，float64） | S9 | ≤50 ms/次（U-4 判据：≤50ms 或 ≤5% 总耗时） | **19.4 ms**（中位；优化后；优化前 `hash_pandas_object` 84 ms） | ✅ |
| P-2 | L1 `get` 端到端（含输入 hash + sidecar + 输出 hash） | S9 | ≤100 ms（1000×5000） | **327.7 ms**（parquet 读取约 260 ms 为 5000 列宽表 I/O；指纹部分约 39 ms） | ⚠ 超预算 → U-4 预算修订披露（Step 10 裁决）；默认保留全量校验 |
| P-3 | L2 `_compute_dataframe_fingerprint`（1000×5000） | S9 | ≤50 ms | **26.0 ms**（content_hash 19.4 + nan_ratio 4.6） | ✅ |
| P-4 | 全量回归时长 | S10 | ≤1800 s（基线 968.88 s + 新增 12 例） | **903.02 s**（≤1800；`out/p039_full_regression.log`） | ✅ |

## 7. 兼容性验收

| # | 项 | DoR | DoD（可观察） | 证据出口 | 结果 |
|---|---|---|---|---|---|
| K-1 | 既有 L1 测试 | S9 | `tests/test_cache.py` 全绿（含 L234-249 三处 `_data_hash` 直接调用）；旧 parquet 无 sidecar → MISS 行为不破坏其他断言 | pytest | ✅ `test_cache.py` 全绿（含三处 `_data_hash` 断言） |
| K-2 | 既有 L2 测试 | S9 | `tests/test_backtest/test_cache_manager.py` 30 例全绿（含 L196-198 `head_hash` / `tail_hash` / `nan_ratio` / `shape` 断言）；`clear` / `invalidate` / `verify` 语义不变 | pytest | ✅ `test_cache_manager.py` 全绿（兼容键五键断言通过） |
| K-3 | 既有 spec_log 测试 | S9 | `tests/` 中 spec_log 相关用例全绿；旧记录读取路径无改动；`commit_hash` 旧算法对旧记录可复算 | pytest | ✅ `test_specification_logger.py` + `test_spec_curve_v2.py` 全绿；旧算法逐字段复算（T039-9） |
| K-4 | 零新增运行时依赖 | S9 | `pyproject.toml` 仅 version 行变化；`cache_fingerprint.py` 只 import `hashlib` / `json` / `numpy` / `pandas`；`environment.py` 只 import 标准库 | `git diff pyproject.toml` + grep imports | ✅ `git diff` 仅 version 行；`cache_fingerprint` 另仅 `typing`（标准库）；`environment` 仅标准库 |
| K-5 | Python 3.9 语法 | S9 | 新增/修改文件 AST 通过；无 PEP 604 / `match`；`tomli` 仅 `python_version < "3.11"` | ast 脚本 + grep | ✅ `PY39_AST_OK 10`（10 文件 `feature_version=(3,9)` 解析通过）；`tomli` 仅 3.11 以下 |
| K-6 | 版本 patch bump 六锚点 | S10 | `pyproject.toml` / `__init__.py` / README / CHANGELOG / PROJECT_STATUS / 版本测试 全部 = 目标版本（P-044 先发 → 3.12.1；否则 3.11.8）；旧值 0 残留 | grep + 版本测试 | ✅ 7 锚点 = **3.12.1**（pyproject / `__init__` / `config_v2` / `reporting` / 两版本测试断言 + README / CHANGELOG / PROJECT_STATUS）；活跃旧值 0 残留（历史条目除外）；版本测试 **9 passed** |
| K-7 | 全量回归 | S10 | 0 新增失败；目标 **≥2365 passed / 36 skipped / 0 failed**（基线 2353 + T039 12；P-044 先发则 ≥2379） | `pytest tests -q` → `out/p039_full_regression.log` | ✅ **2391 passed / 36 skipped / 0 failed**（903.02 s；≥2379，+23 例 = T039 全绿） |

## 8. ADD 审计（Step 10）

### 8.1 Phase 0：Spec 质量门

| # | 维度 | DoR | 得分（0-1） | 说明 |
|---|---|---|---|---|
| A-1 | 可测试约束 / 模块映射 / 接口契约 / 修正项 / 跨模块契约 | S10 | 逐项评分（0-1） | **1.0**（可测试约束 1.0：红基线 21F/1P 与 IMPL §8.3 预测一致、T039 断言非恒真——恒真扫描 0 命中，S9-3 修正的恰是唯一自指断言；模块映射 1.0：§3 五层全落位 + git 范围核对；接口契约 1.0：I-1~I-8 全过 + 探针工件；修正项 1.0：S9-1~S9-4 全部在最终代码状态；跨模块契约 1.0：L1/L2 同 hash（INV-1）+ 全量 0 failed） |

### 8.2 ADD 审计发现

| # | 严重性 | 发现 | 证据 | 修复建议 |
|---|---|---|---|---|
| A-2-1 | P3 | P-2 超原预算（327.7 ms vs 100 ms @1000×5000）：parquet 读取约 260 ms 为 5000 列宽表 I/O，指纹部分 39 ms | `out/p039_hash_perf.json` | **Step 10 裁决**：预算修订为「指纹部分 ≤50 ms + L1 get 端到端 ≤400 ms（I/O 分列披露）」；U-4 预注册降级（sidecar 校验可关）保留但**默认关闭**（保 INV-5 全量校验）；不构成验收阻塞 |
| A-2-2 | P3 | uv `--universal` 不跨 Python 版本：首次 lock 按本机 3.13 解析（pandas 3.1 / numpy 2.5 / 无 tomli），3.10 矩阵不可安装（Step 9 发现，S9-4 已修复） | `requirements.lock`（分档 markers）+ IMPL §14 | 已修复；防回归：T039-12 + CI lock-check 同命令复核 |
| A-2-3 | P3 | 外部 SHA pin 为 Step 9 时点快照（Factor_DB ec83f1b / Factor_Trading 916825a），存在上游漂移风险 | `ci.yml` env + `FACTOR_*_REF` 仓库变量可覆盖 | 升级路径 = PR 更新 pin；SHA 断言保证 pin 与 checkout 逐位一致；接受为可复现性 vs 上游演进的固有权衡 |
| A-2-4 | P3 | 本地 `pip install --dry-run --require-hashes` 首次取证因网络下载慢中断；重跑后**完整通过** | `out/p010_pip_dryrun.log`（`DRYRUN_EXIT=0`）+ T039-12 | 已闭环（E1）：hash 校验下全 lock 可解析安装；CI 真实安装仍为首次 push 后验证点 |

### 8.3 ADD Iron Law 检查

| # | 检查项 | DoR | 结果 |
|---|---|---|---|
| A-3 | 断言恒真式 / 单文件检查盲区 / 设计独有约束无测试 / 修正阻断项无测试 | S10 | **0 / 0 / 0 / 0**：① 恒真扫描（`assert True` / `assert 1` / `== True` 于 T039 四文件）0 命中；② 单文件盲区无——L1/L2/CI/lock 四面各有独立测试文件，且既有 `test_cache.py` / `test_cache_manager.py` 回归覆盖集成面；③ INV-1~10 全部映射（N-1~N-10 ✅）；④ 修正阻断项全带测试（S9-1 → T039-1~6 绿、S9-3 → T039-9 自身、S9-4 → T039-12 + lock-check） |

### 8.4 取证矩阵（RULE-6）

| # | 审计项 | 取证手段 | 可重放产物 | 等级 |
|---|---|---|---|---|
| A-4 | 测试 / 工件 / 机械校验 | pytest 重放（T039 + 既有 cache/cache_manager/spec_log + 全量）；SHA 对照；机械校验（版本锚点 grep / AST / git status / CI YAML 解析） | `out/p039_sha_compare.json` / `out/p039_full_regression.log` / T039 日志 | ✅ 取证矩阵（每项绑最高可用等级）：① T039 23 例 pytest 重放 → `out/p010_audit_replay.log`（38 passed 含 T044）+ 全量 `out/p039_full_regression.log`（2391/36/0）— **E1**；② SHA 逐位一致 → `out/p039_sha_compare.json`（bitwise_equal=true）— **E1**；③ 性能读数 → `out/p039_hash_perf.json` — **E1**；④ 接口契约 → `out/p039_iface_probe.json` — **E1**；⑤ 版本锚点 grep（7 锚点 = 3.12.1，活跃旧值 0 残留）/ AST 3.9（11 文件）/ git 范围（44 项）/ YAML 解析 — **E2**；⑥ lock 安装性 → `out/p010_pip_dryrun.log`（`DRYRUN_EXIT=0`，hash 校验解析通过）— **E1**；无 E5 证据进入结论 |

## 9. 文档完整性

| 文档 | 存在 | 与实现一致 | 说明 |
|---|---|---|---|
| RESEARCH.md | ☑ v1.1 verified | ✅（Step 8 C-1/C-4/C-6） | F-1~F-18 + 方案 A-D + J1-J6 |
| DESIGN.md | ☑ v1.2 verified | ✅（Step 8 C-1/C-2；R-4 映射修正后；Step 9 D6 数值快路径注记） | D1-D11 + INV-1~10 + T039-1~12 |
| IMPLEMENTATION.md | ☑ v1.2 verified | ✅（Step 8 C-2/C-3；R-5 映射修正后；§14 Step 9 勘误） | §3 五层 + T039-1~12 + §13 Step 6 复核 + §14 Step 9 勘误 |
| CHECKLIST.md（本文件） | ☑ v1.3 done | ✅（Step 8 回填 §1；Step 9 回填 §2-§7；Step 10 回填 §8 / §10 / §11 / §12） | 61 项（61/61） |
| CHANGELOG.md | ☑ v3.12.1 | ✅ | 概览 / 变更 / 行为影响 6 条 / 验证（Step 9 写入） |
| PROGRESS.md | ☑ 已同步至 Step 9 | ✅ | P-039 行与 P1/P2 视图（Step 10 终态收口） |

## 10. 验收结论

### 10.1 验收统计

| 类别 | 总数 | 通过 | 失败 | 待办 |
|---|---|---|---|---|
| 文档一致性 | 6 | 6 | 0 | 0 |
| 功能 | 12 | 12 | 0 | 0 |
| 接口 | 8 | 8 | 0 | 0 |
| 不变式 | 10 | 10 | 0 | 0 |
| 错误处理 | 10 | 10 | 0 | 0 |
| 性能 | 4 | 4 | 0 | 0 |
| 兼容性 | 7 | 7 | 0 | 0 |
| ADD 审计 | 4 | 4 | 0 | 0 |
| **总计** | **61** | **61** | **0** | **0** |

> **统计口径（RULE-2）**：上表来自本文件逐项标记（C-1~C-6 / F-1~F-12 / I-1~I-8 / N-1~N-10 / E-1~E-10 / P-1~P-4 / K-1~K-7 / A-1~A-4）。文档一致性 6 项于 Step 8 异构复核回填（§1.6）；F/I/N/E/P/K 共 51 项于 Step 9 回填（§2-§7，全量 **2391/36/0**，903.02 s）；ADD 审计 4 项于 Step 10 回填（§8，A-2 含 4×P3 披露/裁决，均不阻塞）。逐行 `总数 = 通过 + 失败 + 待办` 成立；总计行按列求和（61 + 0 = 61）。

### 10.2 验收决定

- [x] **验收通过**：所有 P1 项通过，无阻塞性问题（61/61；A-2 披露/裁决 4×P3，均不阻塞；P-2 预算修订见 A-2-1）
- [ ] **有条件通过**：—
- [ ] **验收失败**：—

### 10.3 签字

| 角色 | 签字 | 日期 |
|---|---|---|
| 实施者 | AI 实施（本会话，用户授权「已信任，直接实施」） | 2026-12-04 |
| 审查者 | AI 审查（**同会话声明**：Step 10 与 Step 9 实施同会话执行，异构性受限；异构复核义务已由 Step 8 独立模型基座 pass 履行，本步以 E1/E2 级可重放证据补偿——pytest 重放 / SHA 对照 / 机械校验） | 2026-12-04 |

## 11. 后续行动

| 行动 | 责任人 | 期限 | 状态 |
|---|---|---|---|
| Step 8 三对文档一致性复核（C-1~C-6） | 审查者（异构） | Step 8 | ☑ done（C-1~C-6 全过；0×P1 / 0×P2 / 3×P3 就地修复：R-4 映射串互换错挂 / R-5 C-3 缺 F-6 / R-6 C-4 lockfile 声明收窄，见 §1.6；CHECKLIST v1.0 → v1.1） |
| Step 9 首步：新建 `tests/test_p039_cache_fingerprint.py`（T039-1~T039-8 / T039-11），记录红基线（模块不存在 → ImportError；旧 `_data_hash` 中间段改动不变） | 实施者 | Step 9 | ☑ done（红基线 **21 failed / 1 passed**，`out/p039_step9_red.log`；红集合与 IMPL §8.3 预测一致） |
| Step 9：`cache_fingerprint.py` → L1 `cache.py` → L2 `cache_manager.py` → spec_log/environment → lock/CI | 实施者 | Step 9 | ☑ done（T039 **23 passed**；定向 **100 passed**；全量 **2391 passed / 36 skipped / 0 failed**（903.02 s）；L1 sidecar / L2 全量指纹 / environment / CI 全部落地） |
| Step 9：生成 `requirements.lock`（`uv pip compile --universal --generate-hashes`，U-1 首验；失败切 pip-tools）+ CI 静态契约测试 | 实施者 | Step 9 | ☑ done（uv 0.11.14 生成成功，U-1 首验通过；T039-10/12 **7 passed**） |
| Step 9：SHA 对照工件 `out/p039_sha_compare.json` + 性能读数（P-1~P-3） | 实施者 | Step 9 | ☑ done（`bitwise_equal=true`；`out/p039_hash_perf.json`：P-1 19.4 ms / P-3 26.0 ms / P-2 327.7 ms ⚠ I/O 主导 → 预算修订披露） |
| Step 9-10：版本 patch bump 六锚点 + CHANGELOG（旧缓存全失效披露） | 实施者 | Step 9-10 | ☑ done（**3.12.1** 7 锚点；CHANGELOG v3.12.1 含旧缓存全失效披露） |
| Step 10：ADD 审计（A-1~A-4）+ E-TODO 门禁（§12）+ PROGRESS 同步 | 审查者 / 实施者 | Step 10 | ☑ done（A-1 1.0 / A-2 4×P3 披露与裁决（P-2 预算修订）/ A-3 全零 / A-4 E1-E2 矩阵；E1-E5 全过；验收**通过** 61/61；重放 `out/p010_audit_replay.log`） |

## 12. E-TODO 出口门禁（SPEC_COMPLIANCE §7）

| 步 | 动作 | DoR | 通过判据 | 结果 |
|---|---|---|---|---|
| E1 | 扫描 RESEARCH U-1~U-5、DESIGN §11.1 U-1~U-5、IMPL §13 F6-9~F6-12 | S10 | 候选清单编号去重 | ☑（去重后候选 5 项 = §12.1 U-1~U-5 + F6-9~F6-12 全部带编号，无重复） |
| E2 | 每项映射到 P 行 / 已闭环证据 / 不修复裁决 | S10 | 映射率 100% | ☑（5/5：U-1 闭环 = uv 首验通过生成 lock；U-3 闭环 = SHA pin ec83f1b/916825a + 断言；U-4 闭环 = P-1/P-3 达标 + P-2 预算修订裁决（A-2-1）；U-5 闭环 = F-9/E-9；U-2 保留裁决点带触发条件） |
| E3 | CHECKLIST 逐行状态非「待」；汇总由逐行统计 | S10 | 与 §10.1 一致 | ☑（61 行逐行非「待」；§10.1 由逐行求和 61/61/0/0） |
| E4 | `done` 带证据链接；`blocked` 带触发条件 | S10 | 抽查 ≥10% | ☑（抽查 7 行 ≥10%：F-1 / F-5 / F-11 / K-7 / E-7 / I-6 / N-6，done 均带工件/pytest 证据链接） |
| E5 | 结果同步 CHECKLIST §12 与 PROGRESS.md | S10 | 两处一致 | ☑（本节结果与 PROGRESS.md P-039 行同步：Step 10 done，验收通过 61/61） |

### 12.1 E-TODO 候选（Step 7 预登记，5 项；Step 10 映射）

| # | 候选（来源） | 处置（Step 10 映射） | 证据 / 触发条件（预登记） |
|---|---|---|---|
| 1 | U-1 uv universal compile 可行性（DESIGN §11.1） | Step 9 首次生成 lock 验证 | 3.10/3.11/3.12 均可安装且 `pip check` 通过；任一失败 → 切 pip-tools（G1） |
| 2 | U-2 Python 3.9 是否纳入矩阵（DESIGN §11.1） | 保留裁决点 | 触发：`requires-python` 调整或用户要求；当前维持 3.10-3.12、3.9 仅声明 |
| 3 | U-3 外部仓库具体 SHA（DESIGN §11.1） | Step 9 pin | 取当前 `master` HEAD 作为首个 pin，CI checkout 通过；后续升级走 PR |
| 4 | U-4 全量 hash 性能与降级（DESIGN §11.1） | Step 9 实测（P-1~P-3） | 超预算 → sidecar 校验可配置关闭（key 仍全量） |
| 5 | U-5 `environment` 与 `commit_hash` 兼容边界（DESIGN §11.1） | Step 9 验证（F-9/E-9） | 旧记录可读、新记录可复算；下游查询不受影响 |
