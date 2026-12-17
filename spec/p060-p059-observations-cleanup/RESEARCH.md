# 调研：P-059 观察项小清理批（P-060）

---
id: p060-p059-observations-cleanup-RESEARCH
type: research
version: 1.1
status: verified
date: 2026-12-16
depends: []
upstream: [p059-test-coverage-new-modules-CHECKLIST]
---

> **档位**：T1（测试补齐 + 只读聚合脚本小修 + 文档台账清理；零生产默认路径变更）；**版本裁决**：**不升版本**（保持 3.19.0；U-3=B 含回溯 P-056~P-059 文档项亦不触碰版本号）
> **来源**：[P-059 CHECKLIST §10](../p059-test-coverage-new-modules/CHECKLIST.md) 观察项 O-1 / O-2 / O-4 / O-5（O-3 已定位关闭，不在本批）；[PROGRESS.md](../../docs/PROGRESS.md) L82（P-060 已登记）；[SPEC_COMPLIANCE.md](../../docs/SPEC_COMPLIANCE.md) §1/§4/§6.4；[PROJECT_STATUS.md](../../docs/PROJECT_STATUS.md) L157 / L318 / L320 / L321；2026-12-16 下一步分析；用户问答裁决（U-1=A / U-2=A / U-3=B / U-4=A）；外部决策锚点（§2.1，WebSearch 读取日 2026-12-16）

---

## 1. 问题与目标

| # | 问题 | 目标 |
|---|---|---|
| RQ-1 | P-059 审计观察项 **O-1**：legacy payload `"artifacts": null`（或非 list）时 `scripts/verify_all.py` 的 `main` 遍历 `None` 崩溃（既有 legacy 行为，P-059 未修） | 明确归一化落点（`normalize_report` 统一归一 vs `main` 浇底 vs 不改），补回归测试；正常 payload 输出逐位不变 |
| RQ-2 | P-059 审计观察项 **O-2**：I13/I14/I16/I18/I19 为正向守护，无变异负例，断言敏感性未做变异验证 | 决定覆盖范围（5 条全覆盖 / 仅 3 条 / 不补）与落点；用可重放的手工扰动验证每条性质被破坏时 `check` 返回 `(False, detail)` |
| RQ-3 | P-059 审计观察项 **O-4**：SPEC_COMPLIANCE §6.4 要求每批收尾更新 `docs/dev-log/` 并在 `CHANGELOG` 指向 `spec/<feature>/`，但 P-056~P-059 均未执行（dev-log 末条停在 2026-11-21；CHANGELOG 无 P-056~P-059 的 spec 指针） | 决定处置范围（仅本批 P-060 补 / 本批 + 回溯 P-056~P-059 / 登记豁免不补），给出不进版本号下的 CHANGELOG 形态 |
| RQ-4 | P-059 审计观察项 **O-5** 与台账小漂移：I13 rank / I16 `_safe_ratio` 期望为生产实现的同构转写；PROJECT_STATUS L157 `P-001 ~ P-055`、SPEC_COMPLIANCE P/ADR 号范围、PROJECT_STATUS §2 P2 表三处陈旧 pending | 决定 O-5 处置（独立锚点 / 仅登记 / 替换实现）；清理台账漂移且不破 T054-13 守卫（`'P-001 ~ P-055' in status`）；不动生产、不升版本 |

---

## 2. 事实（E1 本仓/实测）

| # | 事实 | 证据 |
|---|---|---|
| F-1 | 来源与观测状态：P-059 CHECKLIST §10 观察项 **O-1**（L224）/ **O-2**（L225）/ **O-4**（L227）/ **O-5**（L228）；**O-3 已定位并关闭**（L226，`ac8280e` 删 5 测），不在本批范围。PROGRESS 已登记 P-060（L82，`in-progress` / P3） | [CHECKLIST](../p059-test-coverage-new-modules/CHECKLIST.md) L224-228；[PROGRESS.md](../../docs/PROGRESS.md) L82 |
| F-2 | **O-1 复现**：`verify_all.py` 的 `normalize_report` L41-95（legacy 路径 L45-47 `return dict(payload)`；p05x `_checks_from_payload` L30-38 `out.setdefault("artifacts", [])` 不覆盖显式 null；runtime/streaming `setdefault` L71/L80/L93 同）；`main` L162 `artifacts = payload.get("artifacts", [])`、L164 `for item in artifacts`、L172 `len(artifacts)`。2026-12-16 只读探针（临时目录）：payload `{'tool':'verify_capacity_impact','checks':[{'id':'c','ok':True}],'artifacts':null}` → `normalize_report` 得 `artifacts=None` → `collect` 收录 → `main` 抛 **`TypeError: 'NoneType' object is not iterable`**。真实工件 `artifacts` 均为 list（P-059 §11.1 探针 6/6） | `scripts/verify_all.py` L30-47 / L71 / L80 / L93 / L162-172；探针输出；P-059 CHECKLIST §11.1 |
| F-3 | **O-2 事实**：`tests/invariants/` 新增 8 条不变量（I13~I20）+ 存量 12 条；I15（stats before/after 独立计数 + 缺键负例）、I17（删键/非 bool 抛 `AssumptionDisclosureError`）、I20（扰动 `A_matched`/`D` +1 检出）含负例/扰动；**I13/I14/I16/I18/I19 为正向守护，无变异负例**；I14 已含非退化守卫 `np.isfinite(a).any()`；`tests/invariants/*.py` 内 `monkeypatch` 使用 **0 处**（grep 实测）；当前 `tests/invariants` 23 收集（20 参数化 + 2 自检 + 1 覆盖），实测 1.25 s（`<5 s` 预算） | `tests/invariants/{overlay,streaming,pit_mask,alignment,report,tradability_inputs,tradability_loader,execution_shell_alignment}.py`；CHECKLIST L216 / L225；P-059 §6 实测；grep `monkeypatch` |
| F-4 | **O-4 事实**：SPEC_COMPLIANCE §6.2/§6.4 第 4 条：「每批收尾更新 `PROGRESS.md` 与 `docs/dev-log/`，并在 CHANGELOG 指向 `spec/<feature>/`」（L79）；`docs/dev-log/` 仅 `DEV-LOG-2026-11-20.md` 一个文件、3 条条目（P-001 / P-002 / v3.9.4 批次 A，末条 2026-11-21），**P-056~P-059 均无条目**；`CHANGELOG.md` 4192 行、顶部 `## v3.19.0 — exQ1 覆盖层工程化（P-058）(已实施, 2026-12-16)`，全仓有 23 处 `spec/` 引用但 **P-056~P-059 均无 `spec/` 指针**（grep 实测）；CHANGELOG 无「未发版/不升版本」段落先例（grep 0 命中） | `docs/SPEC_COMPLIANCE.md` L79；`docs/dev-log/` 目录；`CHANGELOG.md` L1-19 + grep |
| F-5 | **O-5 事实**：I13 的 rank 独立重算（`tests/invariants/overlay.py` L58-59 下限秩、L64-65 剔除秩）与生产 `backtest/overlay.py` L65 / L71 / L100-101 同为 `DataFrame.where(...).rank(axis=1, pct=True)` 同构转写；I16 的 `_safe_ratio`（`tests/invariants/alignment.py` L10-16）与生产 `backtest/alignment.py` L80-95 `_safe_ratio` 逐行同构。可检出边界/切片错误，不能检出共模口径错误 | `tests/invariants/overlay.py` L58-65；`tests/invariants/alignment.py` L10-16；`backtest/overlay.py` L65/L71/L100-101；`backtest/alignment.py` L80-95；CHECKLIST L228 |
| F-6 | **台账小漂移**：① `docs/PROJECT_STATUS.md` L157 「（P-001 ~ P-055）」当前实际至 P-060，且被 `tests/test_p054_real_artifact_closure.py::test_legacy_leftovers_closed` L317-321 断言 `'P-001 ~ P-055' in status` 锁定；② `docs/SPEC_COMPLIANCE.md` L23 / L57 写 `P-001 ~ P-049`（实际至 P-060）、L56 写 `ADR-001 ~ ADR-058`（`DECISIONS.md` 最高 **ADR-062**）；③ `docs/PROJECT_STATUS.md` §2 P2 表 L318「→ P-018（P3 远期）」、L320「转 P-029（P2 pending…）」、L321「转 P-030（P3 pending…）」三处陈旧（P-018/P-029/P-030 均已 done） | `docs/PROJECT_STATUS.md` L157/L318/L320/L321；`tests/test_p054_real_artifact_closure.py` L317-321；`docs/SPEC_COMPLIANCE.md` L23/L56/L57；`DECISIONS.md` ADR-060~062 |
| F-7 | **预算与基线**：当前 `tests/test_verify_all.py` **10 passed / 0.20 s**；`tests/invariants` **23 passed / 1.25 s**；`tests/integration` 37 passed / 8.64 s；P-059 终验全量 **2738 passed / 36 skipped / 0 failed**（1413.54 s，collect 2768 / nodes 2774）；`ruff check .` 通过；版本 **3.19.0**；锚点 `out/capacity_impact.json` SHA256 `597979DC7D6B4078145399C050EB2EE6D4847B1A95E335412D9EACC5F135E8E5`；缓存键 `v2.4.0-cache`；P-059 已提交 `d7b9c75`，工作区干净 | P-059 CHECKLIST §6/§8/§11；`git log -1`；`ruff check .` |
| F-8 | **测试收集约束**：`pyproject.toml` `[tool.pytest.ini_options]` `testpaths=["tests"]`、`python_files=["test_*.py"]`；新增 `tests/invariants/test_*.py` 会被自动收集并计入 `tests/invariants` 收集数（当前 23）与 `<5 s` 预算；测试不依赖 `E:\`（RULE-3） | `pyproject.toml` L73-77 |

---

## 2.1 决策锚点（外部/社区调研，2026-12-16）

> **通道**：WebSearch（读取日 2026-12-16；F3 降级链：**无降级**，首轮即命中）。外部引用 13 条 ≥3，按 F4（`spec/SPEC_PROCESS.md` L593）于本节末建「引用验证表」。
> **边界**：本节仅作 **U-1** 与 **U-4** 的决策锚点（用户裁决要求「调研社区案例/外部案例 寻找决策锚点」）；本仓事实以 §2 F-1~F-8 为准；不引入任何外部依赖或生产改动。

### 2.1.1 U-1（O-1：`artifacts: null` 归一化落点）的锚点

| 锚点 | 指向 | 对本批的含义 |
|---|---|---|
| JSON Schema Validation draft 2020-12 §6.1.1 `type`：`null` 是六个基本类型之一，与 `array` 互斥 | 「null 不是数组」是规范级语义；消费者不得假设列表字段天然是数组 | `artifacts: null` 属类型非法输入，必须在某处显式处置，不能靠「遍历时自然成立」 |
| RFC 8927（JTD）§3.3.2 `nullable`：schema 默认只接受严格类型；`null` 仅在显式声明 `nullable: true` 时被接受；`elements` 校验要求实例为数组 | 契约应显式声明是否允许 null；未声明的 null 是违规输入 | 聚合器作为消费端需在边界把「未声明 nullable 的列表字段」归一为 `[]` |
| 腾讯云开发者社区《API接口null空值处理最佳实践》：「数组/列表：永远返回空数组，绝不返回 null」——列表的天职是被遍历/计数/过滤，`[]` 可直接操作而 `null` 不能 | 社区实践把「列表字段返回 null」归为接口缺陷；消费端以 `[]` 容错是通行做法 | 支持在聚合器边界把非 list 归一为 `[]`（选项 A），而不是在遍历点崩溃 |
| ADE-320 Array Convention（API Design Essentials）：空数组「MUST NOT use null」，无数据时应为 `[]` | 另一份 API 规范同口径 | 同上 |
| RFC 9413 Maintaining Robust Protocols（IAB，2023-06）：robustness principle 需有度；对未规定条件静默恢复会削弱反馈，建议规则显式化 | 接收端容忍有边界：只归一可解释为「空集合」的形态，不能把一切畸形都静默吞掉 | 支持选项 A 的**窄归一**：只把 `artifacts` 非 list 归一 `[]`；顶层非 dict / 缺失 `checks` 等仍保持既有跳过语义 |
| Allman 2011（CACM 54(8):40–45）：重新审视 Postel 定律——宽容接收使协议可扩展，但过度宽容会掩蔽缺陷，主张「发送保守、接收更保守」的折中 | 容忍度应按字段语义与风险分级，而非全局放开 | 选择「一处（`normalize_report`）、一字段（`artifacts` 列表）」的折中 |
| Zalando RESTful API Guidelines（Tolerant Reader）：消费端应对 payload 形态差异保持容忍，不因非关键字段差异崩溃 | 聚合器是 resource 消费端，应在边界归一而非在 `main` 炸掉 | 支持不在 `main` 遍历点崩溃 |

**锚点结论（U-1）**：规范语义（JSON Schema / JTD）确认 `null` 非数组；社区与行业规范（腾讯云实践 / ADE-320）把「列表返回 null」定为缺陷、把 `[]` 定为消费端容错口径；RFC 9413 / Allman 给出「有界宽容」的约束；Zalando Tolerant Reader 给出消费端职责 → 共同指向 **A：在 `normalize_report` 统一做 `artifacts` 非 list → `[]` 的窄归一**。不选 B（`main` 兜底后 `collect()` 返回值仍携带 `None`，其他调用方仍会踩坑，且归一点分散）；不选 C（放任规范级类型错误在遍历点爆炸）。
**反面约束（随 A 写入 DESIGN 的「不覆盖」）**：不因选 A 而静默吞掉其他畸形（非 dict/无 `checks` 仍按既有 skip 语义）；归一仅作用于 `artifacts` 键；不改变非 null payload 的输出逐位值。

### 2.1.2 U-4（O-5：I13 rank / I16 `_safe_ratio` 同构转写）的锚点

| 锚点 | 指向 | 对本批的含义 |
|---|---|---|
| McKeeman 1998, *Differential Testing for Software*, DTJ 10(1):100–107：用**独立参考实现**作 oracle，比较被测与参考的输出 | 独立参考实现（不共享被测内部推导路径）可发现单实现自证的盲区 | 支持选项 A：给 I13/I16 增补独立参考锚点（独立平均秩 / 手工常量面板） |
| Barr et al. 2015, *The Oracle Problem in Software Testing: A Survey*, IEEE TSE 41(5)：oracle 是判定正确性的核心难题；期望值若与被测共享同一推导路径，会把共模错误当成正确 | 与生产逐行同构转写的期望计算不是独立 oracle | 解释 O-5 盲区的本质；支持 A（引入独立 oracle）而非保持 B（仅登记） |
| Chen, Cheung & Yiu 1998, HKUST-CS98-01 及 Segura et al. 2016, IEEE TSE 42(9):805–824：metamorphic testing——以性质/变形关系作 oracle，适用于无精确 oracle 的场景 | 不变量 I13/I16 的性质断言属此类；但性质若用与被测同构的公式表述，共模错误可同时绕过性质与被测 | 支持「保留性质断言 + 追加独立锚点」的双层结构（A），而不是用独立实现完全替换性质断言（C） |
| Knight & Leveson 1986, IEEE TSE SE-12(1):96–109：多版本编程实验——独立实现仍可能共模失效，独立性假设在 99% 置信度被拒绝 | 独立锚点降低但不**免疫**共模错误（如对业务的同一理解偏差） | A 的结论必须披露残余风险，不得宣称「彻底消除 O-5」；不选 B（明知盲区零补强） |
| Jia & Harman 2011, IEEE TSE 37(5):649–678：变异测试综述——以变异体 killing 衡量测试/断言敏感性；等价变异体提示「断言对某些改动必然不敏感」需甄别 | 锚点/断言本身也应可被突变检出（与 O-2 的变异负例同一方法论） | 支持 A：新锚点同样以「篡改 → 断言失败」验证其非空转 |

**锚点结论（U-4）**：oracle 与变异测试文献指向「独立参考实现作 oracle + 保留性质断言 + 以突变验证锚点敏感性」的分层做法；Knight & Leveson 给出必须披露的残余风险 → **A：补独立锚点断言**（I13 增 1 行独立平均秩复核；I16 增 1 个 3×2 手工常量面板），原同构性质断言保留不动；DESIGN/CHECKLIST 披露「独立锚点降低盲区、非免疫共模错误」。不选 B（盲区零补强）；不选 C（改动面大且丢失原有快速性质守护）。

### 2.1.3 外部引用验证表（F4，2026-12-16）

| # | 引用 | ID（DOI / RFC / 报告号 / URL） | 日期（F1）与版本（F2） | 验证方式 | 状态 / 命中或差异 |
|---|---|---|---|---|---|
| C-1 | Thomson, M. & Schinazi, D., *Maintaining Robust Protocols*, RFC 9413 | DOI 10.17487/RFC9413；https://datatracker.ietf.org/doc/rfc9413/ | 发布 2023-06 / 读取 2026-12-16 | WebSearch（datatracker 原文摘要 + IETF draft 参考文献表双源） | ✅ 命中：题名/作者/DOI/年月一致 |
| C-2 | Allman, E., *The robustness principle reconsidered*, Communications of the ACM 54(8):40–45 | DOI 10.1145/1978542.1978557；https://dl.acm.org/doi/fullHtml/10.1145/1978542.1978557 | 发布 2011-08 / 读取 2026-12-16 | WebSearch（ACM DL + J-GLOBAL 书目双源） | ✅ 命中：卷 54/期 8/页 40–45/2011-08 一致 |
| C-3 | *JSON Type Definition (JTD)*, RFC 8927 | https://datatracker.ietf.org/doc/rfc8927/ | 读取 2026-12-16（发布日未显示，记读取日） | WebSearch（datatracker + rfc-editor XML 双源） | ✅ 命中：`nullable:true` 才接受 null；`elements` 要求数组 |
| C-4 | *JSON Schema Validation: A Vocabulary for Structural Validation of JSON*, draft 2020-12 | https://json-schema.org/draft/2020-12/json-schema-validation | 读取 2026-12-16 | WebSearch（json-schema.org 原文；**单源**，为官方规范原文） | ✅ 命中：`type` 六基本类型含 `null` |
| C-5 | 腾讯云开发者社区《API接口null空值处理最佳实践》 | https://developer.cloud.tencent.com/article/2719064 | 读取 2026-12-16（发布日未显示，记读取日） | WebSearch（原文摘要命中；**单源**，与 C-6 互证同一实践） | ✅ 命中：「数组/列表永远返回空数组，绝不返回 null」 |
| C-6 | *ADE-320: Array Convention*, API Design Essentials | https://alivedise.github.io/api-design-essentials/320 | 读取 2026-12-16（发布日未显示，记读取日） | WebSearch（原文摘要命中；**单源**，与 C-5 互证同一实践） | ✅ 命中：MUST NOT use null for empty arrays |
| C-7 | *Zalando RESTful API and Event Guidelines*（Tolerant Reader） | https://opensource.zalando.com/restful-api-guidelines/index.html | 读取 2026-12-16（在线规范，无固定版次） | WebSearch（原文摘要命中；**单源**） | ✅ 命中：Be tolerant with unknown fields in the payload |
| C-8 | McKeeman, W. M., *Differential Testing for Software*, Digital Technical Journal 10(1):100–107 | http://www.dtjcd.vmsresource.org.uk/pdfs/dtj_v10-01_1998.pdf | 发布 1998 / 读取 2026-12-16 | WebSearch（DTJ 原刊 PDF + 多篇独立引文双源） | ✅ 命中：卷 10/期 1/页 100–107 一致 |
| C-9 | Jia, Y. & Harman, M., *An Analysis and Survey of the Development of Mutation Testing*, IEEE TSE 37(5):649–678 | DOI 10.1109/TSE.2010.62；https://ieeexplore.ieee.org/document/5487526 | 发布 2011-09/10（在线 2010-06） / 读取 2026-12-16 | WebSearch（IEEE Xplore 元数据 + 多篇引文双源） | ✅ 命中：卷 37/期 5/页 649–678/DOI 一致 |
| C-10 | Barr, E. T., Harman, M., McMinn, P., Shahbaz, M. & Yoo, S., *The Oracle Problem in Software Testing: A Survey*, IEEE TSE 41(5):507–525 | DOI 10.1109/TSE.2014.2372785；https://discovery.ucl.ac.uk/id/eprint/1471263/1/06963470.pdf | 发布 2015 / 读取 2026-12-16 | WebSearch（UCL 作者版 PDF + McMinn 主页书目双源） | ✅ 命中：题名/作者/DOI/卷 41 期 5 一致（页码范围按卷期统一引用） |
| C-11 | Chen, T. Y., Cheung, S. C. & Yiu, S. M., *Metamorphic Testing: A New Approach for Generating Next Test Cases*, Tech. Rep. HKUST-CS98-01 | https://arxiv.org/pdf/2002.12543（技术报告重发）；引用见 DOI 10.1109/MET.2019.00017 | 发布 1998 / 读取 2026-12-16 | WebSearch（arXiv 重发全文 + ACM 引文表双源） | ✅ 命中：作者/年份/报告号一致 |
| C-12 | Segura, S., Fraser, G., Sanchez, A. B. & Ruiz-Cortés, A., *A Survey on Metamorphic Testing*, IEEE TSE 42(9):805–824 | DOI 10.1109/TSE.2016.2532875；https://eprints.whiterose.ac.uk/id/eprint/110335/ | 发布 2016 / 读取 2026-12-16 | WebSearch（White Rose 接收版 + 多篇引文双源） | ✅ 命中：卷 42/期 9/页 805–824/DOI 一致 |
| C-13 | Knight, J. C. & Leveson, N. G., *An Experimental Evaluation of the Assumption of Independence in Multiversion Programming*, IEEE TSE SE-12(1):96–109 | DOI 10.1109/TSE.1986.6312924；https://ieeexplore.ieee.org/document/6312924/ | 发布 1986-01 / 读取 2026-12-16 | WebSearch（IEEE Xplore + ACM DL + MIT 回复文摘三源） | ✅ 命中：卷 SE-12/期 1/页 96–109/DOI 一致；独立性假设被拒结论见 MIT 文摘原文 |

**F1-F3 补录**：所有外部来源读取日 = **2026-12-16**（WebSearch）；来源版本见上表（RFC 编号 / DOI / 卷期页 / 报告号）；**降级链：无降级**（无失败通道）。

---

## 3. 方案与裁决（采纳组合）

| 维度 | 采纳 | 选项与说明（✅ = 裁决采纳） |
|---|---|---|
| **U-1 O-1 修复落点** | **✅ A** | **A** 在 `normalize_report` 统一归一：各返回分支（legacy / p05x / runtime / streaming）把 `artifacts` 非 list（`None`/标量/dict）归一为 `[]`，`collect`/`main` 不改；回归测试覆盖 legacy `artifacts:null` → `n_artifacts=0`、`sha8=[]`、`main` 不崩溃且其余输出不变（一处归一覆盖所有 schema；窄归一，不掩盖其它畸形；锚点见 §2.1.1） |
| | | B 仅在 `main` 兜底：`artifacts = payload.get("artifacts") or []`（+ 类型守卫）——拒绝：`collect()` 返回值里 `artifacts` 仍为 `None`，其他调用方仍可能踩坑，归一点分散 |
| | | C 不改，登记为不修复——拒绝：放任规范级类型错误（null≠array）在遍历点崩溃 |
| **U-2 O-2 变异负例** | **✅ A** | **A** 5 条全覆盖：I13/I14/I16/I18/I19 各 ≥1 条 monkeypatch 负例，置于新文件 `tests/invariants/test_invariant_sensitivity.py`（monkeypatch 被 invariant 模块导入的符号 → `check_iN` 返回 `(False, detail)`）；`tests/invariants` 收集 23 → 28（预算 `<5 s` 内；不改原 8 个不变量文件语义） |
| | | B 仅 3 条核心（I13/I14/I16）——拒绝：I18/I19 仍留缺口 |
| | | C 不补，仅登记——拒绝：延续 P-059 的「正向守护」缺口 |
| **U-3 O-4 dev-log / CHANGELOG** | **✅ B** | **B** 本批 + 回溯 P-056~P-059：本批新增 `docs/dev-log/DEV-LOG-2026-12-16.md` + `CHANGELOG.md` 顶部新增未发版 P-060 条目（指向 `spec/p060-p059-observations-cleanup/`，不涉版本号）；同时为 P-056~P-059 在 CHANGELOG 各加 `spec/p05x-…` 指针、dev-log 补 4 条摘要（补齐 §6.4 历史缺口） |
| | | A 仅本批 P-060（原推荐）——未采纳：得零历史追改，但 P-056~P-059 缺口需另设豁免 |
| | | C 登记豁免——拒绝：§6.4 悬空 |
| **U-4 O-5 处置** | **✅ A** | **A** 补独立锚点断言：I13 增加 1 行独立平均秩（scipy `rankdata` 或小型私有平均秩）对 `ranks>exclude_frac` 与 `rank>thr` 复核；I16 增加 1 个 3×2 手工常量面板（硬编码期望值）验证 `same_close` / `gap` 两公式；不动原断言主体（独立 oracle + 保留性质断言双层；锚点见 §2.1.2） |
| | | B 仅登记不修复——拒绝：已知共模盲区零补强 |
| | | C 用完全独立实现替换原期望计算——拒绝：改动面最大，且丢失原有快速性质断言守护 |

**拒绝代价**：U-1 拒绝 B 的代价是 `normalize_report` 改动多触达 4 个分支（仍为同一函数内 ~4 行）；拒绝 C 的代价是 legacy 行为按兼容口径变更（`artifacts:null` 从崩溃变为 `[]`，属修复）。U-3 选 B 的代价是触及 4 个历史批次的 CHANGELOG 叙述（仅追加指针行/摘要，不改其验收结论）。U-4 拒绝 B 的代价是新增 3 处断言代码；拒绝 C 的代价是保留同构断言并接受其作为性质定义的定位。

**台账小漂移（默认方案，随本批执行，不单独设 U）**：
- `docs/PROJECT_STATUS.md` L157：保留子串 `P-001 ~ P-055`，改为 `（P-001 ~ P-055，现行至 P-060）`（T054-13 断言 `'P-001 ~ P-055' in status` 仍通过）。
- `docs/SPEC_COMPLIANCE.md` L23 / L57：`P-001 ~ P-049` → `P-001 ~ P-060`；L56：`ADR-001 ~ ADR-058` → `ADR-001 ~ ADR-062`。
- `docs/PROJECT_STATUS.md` §2 P2 表 L318/L320/L321：把陈旧「→ P-018（P3 远期）」「转 P-029（P2 pending…）」「转 P-030（P3 pending…）」更新为已完成状态（带 P 号/版本）。

---

## 4. 用户裁决（2026-12-16）

| # | 问题 | 裁决 |
|---|---|---|
| U-1 | O-1 修复落点 | **A：在 `normalize_report` 统一做 `artifacts` 非 list → `[]` 的窄归一**（用户先要求社区/外部调研，锚点见 §2.1.1 后确认 A） |
| U-2 | O-2 变异负例覆盖范围 | **A：5 条全覆盖**（I13/I14/I16/I18/I19 各 ≥1 条 monkeypatch 负例，新文件 `tests/invariants/test_invariant_sensitivity.py`，`tests/invariants` 收集 23→28） |
| U-3 | O-4 dev-log / CHANGELOG 范围 | **B：本批 + 回溯 P-056~P-059**（本批新增 `docs/dev-log/DEV-LOG-2026-12-16.md` + CHANGELOG 未发版 P-060 条目；同时为 P-056~P-059 在 CHANGELOG 各加 `spec/p05x-…` 指针、dev-log 补 4 条摘要；不升版本） |
| U-4 | O-5 处置 | **A：补独立锚点断言**（I13 增独立平均秩复核 + I16 增 3×2 手工常量面板；保留原同构性质断言；披露共模残余风险；用户先要求外部案例分析与决策锚点，见 §2.1.2 后确认 A） |

---

## 5. 影响面与不变式（草案）

| # | 不变式（INV） | 验证方式 |
|---|---|---|
| INV-1 | 生产默认路径零变更：不改 `backtest/*`、`streaming.py`、`modules/`、`pipelines_v2.py`；版本 3.19.0；锚点 `597979DC…`、缓存键 `v2.4.0-cache` 不变 | `git diff --name-only` 白名单 + 版本守卫 + 锚点 SHA256 |
| INV-2 | `tests/synthetic` 零改动；不新增依赖；测试不依赖 `E:\`（RULE-3） | `git diff -- tests/synthetic` 空；6 passed；grep `E:\` |
| INV-3 | `verify_all` 既有 4 工具路径与 summary/退出码语义不变；三族 schema 归一化不变；非 null `artifacts` 行为逐位不变 | `tests/test_verify_all.py` 全绿（既有 10 例不改语义） |
| INV-4 | 原 20 条不变量（I1~I20）语义与注册表不变；新增变异负例不改原不变量语义；I13/I16 仅按 U-4=A 增补独立锚点断言、原同构断言保留 | `pytest -q tests/invariants` 全绿 + 收集数记录（23→28） |
| INV-5 | 台账守卫不破：`test_legacy_leftovers_closed`（含 `'P-001 ~ P-055' in status`）passed；台账两处一致（PROGRESS ↔ PROJECT_STATUS） | 定向守卫 + grep |
| INV-6 | `ruff check .` 通过；全量回归 0 新增失败 | ruff + 全量回归（分段/单次） |

---

## 6. 验收测试计划（T060-1~8 草案，Step 5 细化；按 U-1=A / U-2=A / U-3=B / U-4=A 更新）

| ID | 用例（草案） | 落点 |
|---|---|---|
| T060-1 | O-1 回归（U-1=A）：legacy `artifacts:null` / 标量 / dict → `normalize_report` 归一 `[]`（四分支均覆盖）；`main` 返回 0、`n_artifacts=0`、`sha8=[]`；既有输出不变；非 dict/无 checks 的跳过语义不变（先红→绿） | `tests/test_verify_all.py` |
| T060-2 | O-2 变异负例 ×5（U-2=A）：I13/I14/I16/I18/I19 各有 1 条 monkeypatch 篡改 → `check` 返回 `(False, 含定位 detail)`（若首跑即绿，记录为守护性质；若暴露不敏感断言则修不变量） | `tests/invariants/test_invariant_sensitivity.py`（新；收集 23→28） |
| T060-3 | O-4 文档项（U-3=B）：本批 `docs/dev-log/DEV-LOG-2026-12-16.md` + CHANGELOG 未发版 P-060 段；回溯 P-056~P-059 各加 `spec/p05x-…` 指针 + dev-log 4 条摘要；文内链接可达、不触碰 v3.19.0 既有段 | `docs/dev-log/…`、`CHANGELOG.md` |
| T060-4 | O-5 独立锚点（U-4=A）：I13 独立平均秩复核 + I16 3×2 手工常量面板；不改变原同构断言；披露共模残余风险 | `tests/invariants/overlay.py` / `alignment.py` 增量 |
| T060-5 | 台账小漂移核验：PROJECT_STATUS L157 子串保留并补现行至 P-060、SPEC_COMPLIANCE P/ADR 范围更新、P2 表三处已更新；`test_legacy_leftovers_closed` passed | 文档 grep + 守卫测试 |
| T060-6 | `tests/test_verify_all.py` 全绿（含既有 10 例 + 新增）、`tests/invariants` 全绿且 `<5 s` | pytest + `--durations` |
| T060-7 | 定向守卫（P-054/P-058 台账与版本）+ `tests/synthetic` 6 passed + `ruff check .` | pytest + ruff |
| T060-8 | 全量回归 0 新增失败；保护面仅白名单；不升版本 | `pytest -q tests` + `git diff --name-only` |

---

## 7. 遗留与风险

| # | 项 | 处置 |
|---|---|---|
| R-1 | 新增 `tests/invariants/test_*.py` 会计入 `tests/invariants` 收集数（23 → 28）与 `<5 s` 预算 | 实测计时并回填 CHECKLIST §6；超预算则改用轻量构造或缩子样本 |
| R-2 | monkeypatch 目标为 invariant 模块内已导入符号（如 `tests.invariants.overlay.build_exq1_overlay_weights`），不是生产模块；须在测试内显式用原符号引用并恢复（monkeypatch fixture 自动恢复） | DESIGN 写明 patch 目标；每例断言 `(False, detail)` 与定位字段 |
| R-3 | U-3=B 在 CHANGELOG 顶部新增未发版段可能被误读为已发布版本；回溯 P-056~P-059 触及 4 个历史批次的叙述 | 标题明确 `（未发版/不升版本）`、不触碰 v3.19.0 既有段落；回溯仅在 P-056~P-059 段追加 `spec/p05x-…` 指针行，不改其验收结论/读数 |
| R-4 | `P-001 ~ P-055` 文案被 T054-13 以子串断言锁定；若直接改区间后缀会破坏守卫测试 | 保留子串并追加「现行至 P-060」；T060-5 实跑 `test_legacy_leftovers_closed` |
| R-5 | O-2 若某条 `check` 对篡改不返回 False（不敏感），属实际缺陷而非测试问题 | 首跑暴露即在不变量侧补强断言（与 P-059 同口径），在 CHECKLIST 记偏离/处置 |
| R-6 | U-4=A 的独立锚点降低但不免疫共模错误（Knight & Leveson 1986：独立实现仍可因同一理解偏差共模失效） | DESIGN/CHECKLIST 显式披露残余风险；原同构性质断言保留为第二层；不声称「彻底消除 O-5」 |
| L-1 | 本批触及 `docs/PROGRESS.md`、`docs/PROJECT_STATUS.md`、`docs/SPEC_COMPLIANCE.md`、`CHANGELOG.md`、`docs/dev-log/`（U-3=B）——均属文档，零生产 | 收口时随批次一并提交 |

---

## 8. Step 2 复核记录（2026-12-16，同基座只读复核）

> **降级声明**：本复核由实施会话同基座执行，依 `docs/SPEC_COMPLIANCE.md` §3 D-001，**不构成 RULE-5 异基座独立审计**，仅为自审 + 证据回源复核。

### 8.1 事实回源（E1 抽核）

| 核验点 | 结果 |
|---|---|
| F-2 `scripts/verify_all.py` 行号 | ✅ 实测一致：`_checks_from_payload` L30-38（`setdefault("artifacts", [])` L37 不覆盖显式 null）、`normalize_report` L41-95（legacy `return dict(payload)` L46-47）、runtime/streaming `setdefault` L71/L80/L93、`main` L162/L164/L172（`artifacts = payload.get("artifacts", [])` 后直接遍历/`len`） |
| F-1 来源行号 | ✅ `spec/p059-test-coverage-new-modules/CHECKLIST.md` L224 O-1 / L225 O-2 / L227 O-4 / L228 O-5（L226 O-3 已关闭） |
| F-3 收集数与 monkeypatch | ✅ `pytest --collect-only -q tests/invariants` = **23 tests collected**（0.44 s）；grep `monkeypatch` 在 `tests/invariants` = **0 处** |
| F-6 台账漂移 | ✅ `docs/PROJECT_STATUS.md` L157 含 `P-001 ~ P-055`；L318/L320/L321 为陈旧 pending（P-018/P-029/P-030）；`docs/SPEC_COMPLIANCE.md` L23/L57 `P-001 ~ P-049`、L56 `ADR-001 ~ ADR-058`；`DECISIONS.md` 最高 **ADR-062**（L65） |
| F-6 守卫测试 | ✅ 全仓 `.py` 中 `'P-001 ~ P-055'` 仅 1 处：`tests/test_p054_real_artifact_closure.py` L321 |

### 8.2 幻觉抑制核验（Step 2 Review 清单 + 门禁 (a)-(d)）

- [x] 所有 arXiv 编号已验证：本批无 arXiv 编号作为正式标识；C-11 的 arXiv 链接仅作 HKUST-CS98-01 重发全文交叉核对；其余为 RFC / DOI / 技术报告号（F4 表逐条验证）
- [x] 所有作者、年份、标题已验证：C-1~C-13 经 WebSearch 元数据/多篇独立引文核对（F4 表）
- [x] 所有技术声明有文献支撑；外部结论均区分「规范原文语义」与「本仓含义推断」
- [x] 无未标注的推测：残余风险已标 R-6；单源锚点 C-4/C-5/C-6/C-7 在 F4 表标注「单源」（非阻断性锚点，同一论点有双源互证）
- [x] 置信度标注完整：F-1~F-6 为 E1（`file:line` / 实测）；§2.1 锚点为外部文献（已建 F4 表）
- 门禁 (a) FALSIFIED 断言：无（本批复核无被证伪断言）
- 门禁 (b) CONFLICT / STEP_GAP_OPEN：无（U-3 原推荐 A 与用户裁决 B 的差异按用户裁决落档，非冲突）
- 门禁 (c) 阻断性断言双源：本仓事实均为 E1 可回放；外部锚点中 C-1/C-2/C-3/C-8/C-9/C-10/C-11/C-12/C-13 双源以上，C-4/C-5/C-6/C-7 单源已标注且不单独构成阻断性断言
- 门禁 (d) 假设区处置：无 `[待定]` 遗留；R-6 显式携带进 DESIGN/CHECKLIST

**结论**：**PASS**（同基座只读复核；0×P1 / 0×P2 / 0×P3）。RESEARCH v1.1 verified 可进入 Step 3（DESIGN）。

---

## 9. 变更记录

| 版本 | 日期 | 变更 |
|---|---|---|
| 1.0 | 2026-12-16 | Step 1 初稿：RQ-1~RQ-4、F-1~F-8、U-1~U-4 待裁决、INV-1~INV-6、T060-1~8 草案、R-1~R-5/L-1；状态 draft |
| 1.1 | 2026-12-16 | Step 1 裁决收口：补 §2.1 外部/社区决策锚点（U-1/U-4 各 7 条锚点 + F4 引用验证表 C-1~C-13、F1-F3 补录）；用户裁决 U-1=A（`normalize_report` 窄归一）/ U-2=A（5 条全覆盖）/ U-3=B（本批 + 回溯 P-056~P-059）/ U-4=A（补独立锚点断言）；§3 改为采纳组合 + 拒绝代价；§4 填实；§6 T060-1~4 按裁决更新；补 R-6（共模残余风险）；补 §8 Step 2 同基座只读复核 PASS；状态 verified |
