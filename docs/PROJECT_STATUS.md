# Project Status — 项目状态与待办追踪

> **更新日期**: 2026-12-16
> **用途**: 跨会话的单一真相源 (Single Source of Truth)，所有待办写在这里，其他文档只引用不重复。
> **更新规则**: 每次发版后划掉已完成项 + 新增下一版本待办。

---

## §1. 版本路基 (Roadmap)

```
v1.0.0 (2026-05)    统一编排层 + 顺序校验
v2.0.0 (2026-05)    智能自适应：指纹诊断 + 自适应分类 + 语义融合
v2.1.0 (2026-07)    架构修复：软路由 + 阈值校准 + 统一 fit()
v2.2.0 (2026-07)    Backtest 集成：回测引擎 + 双轨漂移融合
v2.2.1 (2026-07)    L2 磁盘缓存层 (ADR-008)
v2.2.2 (2026-07)    漂移检测与优化器改进
v2.2.3 (2026-07)    外部模块子包化 (ADR-013)
v2.2.4 (2026-07)    依赖锁定 (ADR-014)
v2.2.5 (2026-07)    adapters 重构 (ADR-015)
v2.2.6 (2026-07)    技术债清理 (ADR-016)
v2.3.0 (2026-07)    CI 矩阵 (ADR-017)
v2.4.0 (2026-07)    外部模块内化 (ADR-019)
v2.5.0 (2026-07)    多因子正交化三层架构 (ADR-020)
v2.6.0 (2026-07)    优化器与漂移检测增强 (ADR-021/022/023)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
v3.0.0 T4 (2026-07) KS BH-FDR 替代 Bonferroni (ADR-002a)      [x]
v3.0.0 T1 (2026-07) 指纹维度扩展至 21 维 (ADR-024)              [x]
v3.0.0 T3 (2026-07) CUSUM 在线漂移检测 (ADR-025)               [x]
v3.1.0     (2026-07) 内生性诊断 v1.0 (E1-E6, DESIGN_DISCUSSION)  [x]
v3.1.0          (2026-07) Audit-Driven Code Quality Remediation    [x]
v3.1.0          (2026-07) P2+ 断言恒真式 + 设计约束 + 端到端        [x]
v3.2.0     (2026-07) 学术准则驱动管线重构 (P0 固定方法 + P1 Hard Routing) [x]
v3.3.0 (2026-07-15) Layer 3 溢价健康诊断双层体系 (FactorHealthDiagnoser) [x]
v3.3.1 (2026-07-27) 插补模块 P2 完成 (向量化 + e2e + ablation)                [x]
v3.3.2 (2026-10-21) 管线级因果性测试 + PL-03 修复 + 版本号统一                 [x]
v3.3.3 (2026-10-22) PL-01 去极值逐日横截面 (ADR-037)                           [x]
v3.3.4 (2026-10-22) PL-02 变换逐日截面 rank→正态 (ADR-038)                    [x]
v3.3.5 (2026-11-04) PL-06 Mixed 缩尾逐日截面 3σ (ADR-039)                      [x]
v3.3.6 (2026-11-04) PL-05 Dynamic AR 因果三段式一步预测 (ADR-040)              [x]
v3.3.7 (2026-11-04) PL-08 AR 阶数选择统一 hold_back 样本 (ADR-041)             [x]
v3.4.0 (2026-11-10) 因子路由统一化治理 — 统一横截面秩管道 (ADR-042)             [x]
v3.4.1 (2026-11-11) 非生产路径解耦器弃用 (ADR-043)                            [x]
v3.4.2 (2026-11-12) 断点监控调度 — 节拍器 (ADR-044)                           [x]
v3.4.3 (2026-11-12) Dynamic 组件可分离性 — 中性化/AR 独立开关 (ADR-045)        [x]
v3.4.4 (2026-11-13) AblationRunner decoupler 消融臂 — dynamic_ab 内 AR 开/关   [x]
v3.4.5 (2026-11-13) run_l2 / run_baselines 市值转发断链修复                      [x]
v3.4.6 (2026-11-13) run_l3 / run_l4_oat 市值口径对齐                           [x]
v3.4.7 (2026-11-15) L3/L4 旋钮接线审计 (去极值参数化 + 臂集合收敛)              [x]
v3.4.8 (2026-11-15) 消融 trivial 判定按实跑口径 (退化臂排除 BH 分母)            [x]
v3.4.9 (2026-11-16) L1/L2 trivial 口径清扫 (ortho / unified 臂退出 BH 分母)     [x]
v3.4.10 (2026-11-16) HAC 检验 NaN 过滤 (成对 complete-case)                     [x]
v3.4.11 (2026-11-16) 技术债小包 (alpha 清理 + mean_diff 缺失 + MAD 参数化)        [x]
v3.4.12 (2026-11-16) 面板 HAC / Premium 标准误 (estimate_with_errors)            [x]
v3.4.13 (2026-11-16) DEFECT-1: BreakpointDetector 短样本退化                     [x]
v3.5.0 (2026-11-16) 多断点支持 — Bai-Perron 全局最小 SSR + Stata 对拍 (ADR-046)  [x]
v3.5.1 (2026-11-17) 多断点接入 diagnose 标签路径 — opt-in + 两级门控 (ADR-047)  [x]
v3.5.2 (2026-11-17) 多断点路径 NaN 间隙守卫 — 连续性描述 + ES 降级 (ADR-048)   [x]
v3.5.3 (2026-11-17) sup-F 自相关稳健临界值 — AR(1) sieve bootstrap (ADR-049)  [x]
v3.6.0 (2026-11-18) 治理底座 P0 四件套 — GR-1~GR-4 + 研究入口契约 (ADR-050~054) [x]
v3.7.0 (2026-11-18) P1 统计证据链 — 样本外协议 + DSR/PBO + 效应量/G2 (ADR-055~058) [x]
v3.8.0 (2026-11-19) P2 多日执行模型 + Regime 容量压力测试（证据层）              [x]
v3.9.0 (2026-11-19) P2 模拟数据验证骨架 + 步骤级追溯 + B2 修复                   [x]
v3.8.1 (2026-11-20) 真实分钟面板编排接线 — λ 面板 + lambda_fill_ratio + partial_month [x]
v3.9.2 (2026-11-20) 校准读数口径一致性修复 — c σ/c 门槛 + rho 日频 + temporary 标注 [x]
v3.9.3 (2026-11-20) alpha 衰减模型选择 — 累计 alpha 曲线 + 单参数累计比 φ + 形成期 bootstrap (FO-1) [x]
v3.9.4 (2026-11-20) 批次 A 口径收口包 — 审计遗留修复 F-1~F-6 + 覆盖度交集口径 + 强制放行留痕 [x]
v3.9.5 (2026-11-21) P-003 截面 T+1 reversal 证据层真实现（口径 A，不进成本）        [x]
v3.9.6 (2026-11-21) 清尾包 — P-016 测试有效性补强 + P-015 审计遗留 + P-014 文献订正   [x]
v3.9.7 (2026-11-21) P-017 审计遗留清尾 — T3100_3 恒真整改 + 空 minute-root exit 2 + 4 新测试 [x]
v3.9.8 (2026-11-23) 月聚类 CI + 粒度披露（P-010）/ 数据行数对齐（P-008）/ 存量待办裁决（P-011） [x]
v3.9.9 (2026-11-23) tradability 接入回测引擎 + 限价整数分 half-up（P-006）               [x]
v3.9.10 (2026-11-23) tradability 小口径收尾（P-020：eps 单源 / list_date 归一键 / 覆盖补强）+ 台账同步 [x]
v3.10.0 (2026-11-23) tradability 生产启用（P-021：C 对拍 + A 证据层 + D1-D6 + loader/管道接线） [x]
v3.10.1 (2026-11-23) tradability 收口包（P-022：紧凑缓存/零拷贝/worker 载荷 + U-7/U-8/R-3 裁决；M-2/M-3 → P-023） [x]
v3.11.0 (2026-11-24) tradability 内存第二阶（P-023：name npz + worker 日期分片；M-2 171.5 MB / M-3 618.6 MB） [x]
v3.11.1 (2026-11-24) stock_return 百分数契约口径修正（P-025：unit-aware 一致性检查；误告警 2,387,218 → 15 格） [x]
v3.11.2 (2026-11-24) 内生性 τ 披露字段（P-027 Stage 0b：weights_version/effective_weights/阶段回退 + E5 experimental） [x]
v3.11.3 (2026-12-01) Claude 评审遗留收口（P-031：AET 可估计契约 / OOS 中性化 / 文档漂移） [x]
v3.11.4 (2026-12-01) Premium health 口径校准（P-032：raw β_t 衰减 / 符号门 / NW1994 / raw FM t） [x]
v3.11.5 (2026-12-01) E8 状态变量 as-of z + FH 1991 归属 + 标签/日期校验（P-035） [x]
v3.11.6 (2026-12-01) 符号门噪声稳健化：门统计改平滑 λ̂（P-033） [x]
v3.11.7 (2026-12-02) 统计口径三缺陷修复：DF τ_μ / VR m+z2 / Little 精确 EM（P-036） [x]
v3.12.0 (2026-12-04) 信号-收益对齐（P-044：execution_timing 三口径 + alignment 13 字段 + overnight_gap + tradability 默认 next_open） [x]
v3.12.1 (2026-12-04) 结论可复现性基线（P-039：requirements.lock + CI hash/外部 SHA pin + 全量缓存指纹/sidecar + log_run environment） [x]
v3.13.0 (2026-12-04) 回测假设披露链（P-040：5 键 assumptions 注入 + backtest/report.py 门禁 + markdown 渲染） [x]
v3.13.1 (2026-12-04) 生产分类决策统计证据接入（P-041：仲裁区 τ_μ×VR 投票 + ClassificationResult 6 加法字段 + before/after 快照） [x]
v3.14.0 (2026-12-06) execution 容量/成本口径一致性（P-046：execution_days + σ 同源 + p95 成本 + 分项残差恒等） [x]
v3.14.1 (2026-12-06) 运行时/内存/真实数据冒烟基线（P-047：IC 摘要守卫 + worker_args 修复 + 内存基准 + 真实 probe） [x]
v3.14.2 (2026-12-07) 工程基线收口 A（P-042a：types → domain_types + 三死配置/过时 manual 清理） [x]
v3.15.0 (2026-12-07) 工程基线收口 B（P-042b：CI ruff/mypy + adapters 包化；ADR-060） [x]
v3.16.0 (2026-12-08) 静态门禁收紧（P-042c：Python 下限 3.10 + ruff 扩张 + mypy 收敛；ADR-061） [x]
v3.17.0 (2026-12-08) ruff 宽集扩张（P-042d：E722/F841/F401/E402 共 563 条清零；ADR-062） [x]
v3.17.1 (2026-12-08) E9 三通道检验口径与滚动窗口（P-037：White 型 + min_observations + rolling_decompose） [x]
v3.17.2 (2026-12-13) PIT 数据侧修复（P-048：上市前记录掩码 opt-in + provenance 六态披露；`as_of` 不实施） [x]
v3.18.0 (2026-12-15) 因子处理管线流式通道（P-018：opt-in 逐期执行 + T018 13 例；INV-9 未达经批准保留并登记偏离；G4 零影响） [x]
v3.18.1 (2026-12-15) 消融诊断 ρ_step 数据完整性（P-051/U-14：三型键映射 + 逐日截面 + NaN 契约 + 正交化反事实；T051-1~16；生产零变更） [x]
v3.18.2 (2026-12-15) 消融诊断 ρ_step 多因子口径与落盘（P-052：逐因子计算 + 等权均值 + 明细字段 + JSON NaN→null；T052-1~14 + 端到端；生产零变更） [x]
v3.18.3 (2026-12-16) 消融脚本收尾与 L2 市值 NaN 守卫（P-055：`DualNeutralizer` Stage 2 NaN 守卫；报告生成接线 + L2 结果；真实工件 `l2_n_comparisons=3`；T055-1~12） [x]
v3.19.0 (2026-12-16) exQ1 覆盖层工程化（P-058：`backtest/overlay.py` 负面剔除覆盖层 API，不新增多头选股 API；默认口径与研究报告逐位对账 + 下限敏感性；T058-1~12） [x]
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━ ← 当前在 v3.19.0；P-029 诊断批次（2026-12-08，5877094）与 P-030/P-049（2026-12-09，776114c）按不升版本处理
v3.4.x (候选)     非生产路径解耦器数值修复 — ❌ 不修复 (ADR-043 已弃用)          [—]
v3.5.x (远期)     内生性-溢价诊断交互 — ❌ 不实现 (P-027 Stage 1 G1/G2/G3 全失败)   [—]
```

> **v3.8.1 spec 状态（2026-11-20）**: **全 10 步完成（含步骤 10 审计复审）** — TDD 实施 8 文件白名单 + 21 例（19 + 2），全量 `pytest -q` **2047 passed / 15 skipped / 0 failed**（步骤 9: 808.70 s；步骤 10 审计独立复跑: 869.00 s，计数一致）；G5 日频层 exit 0（`evidence_level=ohlc`）、G6 全量 39 月 exit 0（`evidence_level=minutes`，审计以最终代码独立复跑）；默认 `out/capacity_impact.json` SHA256 `82728CE1…` 审计重跑逐位一致；单月 27.37 s / tracemalloc 峰值 296.6 MB（≤300 MB）；包版本 **3.9.1**。
> 验收清单 [CHECKLIST_V3.8.1_MINUTE_PANEL_WIRING.md](audit/CHECKLIST_V3.8.1_MINUTE_PANEL_WIRING.md) **v1.3** 步骤 10 复核：**84 项 = 79 通过 / 0 失败 / 0 阻塞 / 5 N/A**。五项遗留全部裁决：X5 转「通过（偏差登记）」（填充值仅展示用，EXECUTION §3.5 口径改与实现对齐）；G8 残留计数修正 21→20（声明点判定维持）；G7 升级端到端证据（合成低覆盖数据默认 exit 2 / `--force-coverage` 放行留痕）；G2 替代范围有效（执行层 9 文件审计复跑 59 passed）；CHANGELOG 标题补「对应路线图批次 v3.8.1」。
> 审计报告：[2026-11-20-v3.8.1-minute-panel-wiring-audit.md](audit/2026-11-20-v3.8.1-minute-panel-wiring-audit.md)（异构复审，5 视角 × 30+ 探针；结论 **PASS**）。审计观察（建议未来批次）：覆盖度 `universe_ratio` 可 >1（建议交集口径）；`--force-coverage` 警告未进 `evidence_warnings`。
> 步骤 9 期间新增修复：`coverage_gate` 入参归一化（`PanelCoverage` 对象 → dict，G6 首跑暴露）；`--no-minute` 证据等级降级为 `ohlc`（不再虚报 `minutes`）；分钟加载内存优化（337.6 → 296.6 MB，`panel_hash` 不变）。
> 批次收尾：无待办；下一候选批次见 §1 路线图。

> **v3.9.2 spec 状态（2026-11-20）**: **全 10 步完成** — 诊断 c/rho/temporary 三项读数；
> TDD 新增 8 例（T1-T7 + 审计补 T9，先红后绿）；全量 **2055 passed / 15 skipped / 0 failed**（772.15 s）；
> 审计报告 [AUDIT.md](../spec/v392-calibration-unit-fix/AUDIT.md)：
> PASS（本批范围），审计修复 A-1（rho 守卫）/ A-2（G3/G4 口径）/ A-3（`__all__` 越界回归）；
> 默认 SHA `82728CE1…` 逐位不变；39 月校准：c 15.07→2.91（r2=0.561，超区间→回退 0.5）、
> cost_by_h ↓5.9×、rho -0.147(月频)→+0.114(日频)、retention 无负值、temporary 标 `portfolio_ar1_proxy`；
> **FO-1 未达**：net(h) 仍 ≈ −cost(h)，根因是衰减模型选择 → v3.9.3 P0。

> **v3.9.3 spec 状态（2026-11-20）**: **全 10 步完成（Step 10 独立子代理审计，有条件通过）** — 累计 alpha 曲线 `A(h)` + 单参数累计比 `φ` + 形成期 block bootstrap；
> TDD 新增 10 例（T393-1~T393-10，先红后绿）；全量 **2057 passed / 15 skipped / 0 failed**（三次一致：796.71 s / 825.00 s / 审计复跑 1025.25 s）；
> D-3 计数差**已定位关闭**：7 个整模块级 skip 测试文件，`2065 nodes + 7 = 2072 = 2057+15` 恒等式自洽（[AUDIT.md](../spec/v393-alpha-decay-model/AUDIT.md) §4）；
> 默认 `out/capacity_impact.json` SHA `82728CE1…` 逐位不变；校准重跑 `out/v393_decay_curve.json|md`（SHA `D06225DF…`，两次逐位一致）：
> `n_periods=73`（观察项 D-1，口径改判已登记）、`alpha0_anchored=A(20)=0.00220065` vs 旧 `alpha0_calendar=0.00262866`（−16.3%）、
> `phi≈1.0`（fitted/empirical）、`m(5)=0.382`（lo −3.853 / hi 1.848）、`m(10)=0.395`（lo −3.361 / hi 1.148）、`m(20)=1`（构造性）、
> `net(5)=−7,159,077` / `net(10)=+905,290` / `net(20)=+18,115,106` → **P-002① 达成**，`verdict` 双 `flat`（「未检出衰减 ≠ 无衰减」）；
> `evidence_warnings=[]`；装配 0.100 s / 峰值 4.4 MB。
> 验收清单 [CHECKLIST.md](../spec/v393-alpha-decay-model/CHECKLIST.md) v1.0 **accepted**：**70/70 通过**；审计 [AUDIT.md](../spec/v393-alpha-decay-model/AUDIT.md)（独立子代理 + 同基座降级声明，D-001 整改落地）：**0 P1 / 2 P2 / 4 P3** → 遗留修复包 **P-012**（F-1 回退分支 net lo/hi 漏乘 (h_m/h)，默认调用图不可达；F-2 IMPLEMENTATION §5 通过线算术错误；F-3 phi_status 枚举未同步；F-4/F-5 裁决；F-6 退化态敏感性口径）；
> 判读：`m(5)`/`m(10)` 点估计 <1 但 95% CI 宽覆盖 1 → 按预注册判 `flat`，不得表述为「无衰减」；`net(20)>0` 由构造性归一保证，判别力在 h=5/10。

> **v3.9.7 spec 状态（2026-11-21，Step 1-10 完成 — 有条件通过）**: P-017 审计遗留清尾——1×P2（T3100_3 恒真断言删除 + docstring 如实化）+ 3×P3（T396_9 精确键路径、T397_1 INV-4 持久断言、v396 DESIGN §6.2/§7 勘误 + error-path 补测）；生产代码唯一改动 `scripts/verify_capacity_impact.py` 捕获 `CalibrationUnavailable` → `[minute] <msg>` + exit 2（消除 traceback + exit 1；v3.8.1 计划文档 L796-803 原有 catch 原型 → 属实施漂移）；新增 4 例（T397_1/2/3/4）；默认 SHA `82728CE1…` 逐位不变、`core/panels` 零 diff；全量 **2092 passed / 15 skipped / 0 failed**（910.12 s）。
> 验收清单 [v397 CHECKLIST.md](../spec/v397-p017-cleanup/CHECKLIST.md) **v1.2**：**65 项 = 65 通过 / 0 失败**，有条件通过；Step 10 独立只读审计 **PASS_WITH_FIXES**（4.6/5；0×P1、0×P2、5×P3——F1-F4 文档类就地核销、F5 语义级恒真登记已知局限）；包版本 **3.9.7**；流程偏差 D-397-1（Step 6/9 时序合并）如实登记并补救（IMPLEMENTATION §9 retro + CHECKLIST §12.1/§12.2）。

> **v3.9.6 spec 状态（2026-11-21，Step 1-10 完成 — 有条件通过）**: 清尾包合并 P-016/P-015/P-014——生产代码唯一改动 `scripts/verify_capacity_impact.py`（`--minute-root`（default=None，测试/诊断用）+ overrides 构造 + md 标题版本参数化），`core/` 与 `panels.py` 零改动；测试新增 9 例（T396-1/2/5/6/7/8/9 + T3100_3 重写 + T3100_9 追加），E2E 仅写 `tmp_path`（真实 2020-02 feather 尾号裁剪 30% → ratio 0.713，严格 exit 2 / force exit 0 + `coverage_gate_forced:` 留痕）；默认 SHA `82728CE1…` 与 `panel_hash dfcc4e1d…` 逐位不变；全量 **2088 passed / 15 skipped / 0 failed**（938.81 s）。
> 验收清单 [v396 CHECKLIST.md](../spec/v396-audit-backlog-cleanup/CHECKLIST.md) **v1.3**：**64 项 = 64 通过 / 0 失败 / 0 待办，有条件通过**；Step 10 独立只读审计 **PASS_WITH_FIXES**（4.75/5，A；0×P1、1×P2、3×P3）→ 遗留登记 **P-017**；包版本 **3.9.6**。
> **v3.9.5 spec 状态（2026-11-21，Step 1-10 完成 — 有条件通过）**: P-003「截面 T+1 reversal 真实现」按**口径 A** 落地——仅证据层新增 `reversal_bps` 与事件级 `share`，`cost_by_h` / `net(h)` / 容量读数不变；
> 11 例新增测试（T3100-1~10 + runner 分支），全量 `pytest -q` **2076 passed / 15 skipped / 0 failed**（861.28 s）；
> 39 月校准（实为 **73 形成月 / 72 有效聚类**，E-2）：C1 point **−2.842 bps**〔−14.974, +10.366〕、buy +11.878 / sell −18.637；C2 **−2.420**〔−11.810, +5.938〕；口径相对差 14.8% / 12.9% / 13.5% → **U-1 自动通过**；`n_limit_down_t=595`、`n_limit_up_t=0`（属预期：形成日持仓取自 `tradable`，已剔除涨停）；
> 硬不变式：默认 `out/capacity_impact.json` SHA **`82728CE1…`**、`panel_hash` **`dfcc4e1d…`**、`cost_by_h`/`net`/`capacity`/`decay` 与 v3.9.4 逐位不变；`core/decay.py` 零改动（`__all__` 5 项）；C1 双跑 JSON 逐键相等；
> 性能：39 月校准 **16 min 06 s**（基线≈14.5 min，+11%）；日频矩阵增量 **96.0 MB**；bootstrap 2.4 ms/次；`build_panels` 全量峰值 2942.8 MB 属既有日频装载口径（已在 CHECKLIST §6 披露）；
> 敏感性：U-3 share 端点极差 0.005508（≤0.01）；U-5 外部基准（全市场 vs 可投资域）相对差 **0.2%**（≤10%）；事件自身等权为自指基准（33.3%）登记为口径性质；
> 验收清单 [v3100 CHECKLIST.md](../spec/v3100-reversal-evidence/CHECKLIST.md) **v1.2 verified，有条件通过**：81 项 = 80 通过 / 0 失败 / 1 待办；Step 10 独立只读审计 **PASS_WITH_FIXES**（4.60/5，A；0×P1、2×P2、6×P3，其中 3×P3 文档类就地关闭）→ 遗留 2×P2 + 3×P3 登记 **P-016**；包版本 **3.9.5**。

> **v3.9.4 spec 状态（2026-11-21，Step 10 完成 — 验收通过，批次 A 收口）**: 批次 A「口径收口包」= **P-012**（审计遗留 F-1~F-6）+ **P-004**（覆盖度交集口径）+ **P-005**（强制放行留痕）；
> 12 处源码编辑块（`panels.py` ×5 / `runner.py` ×5 / script ×2）+ 1 处 v393 文档勘误（F-2）+ 8 例（T394-1~T394-8，先红 **7 failed + 1 passed**〔T394-7 回归护栏按设计非红〕，后绿 **8 passed**）；
> 全量 `pytest -q`：**2065 passed / 15 skipped / 0 failed**（850.84 s；静态收集 2073、运行期 2080，7 项差不变）；
> **P-004 修正生效**：39 月 `universe_ratio` ∈ **[0.981548, 0.999739]**（均值 0.993133，39/39 ≤1），改前同一口径为 **[1.049629, 1.139838]**；`ratio_raw` ∈ [1.049629, 1.139838] 与改前旧值逐位吻合（披露无损）；39/39 `ratio ≤ raw`；`stock_median=4454.0` 不变；
> **`panels.panel_hash = dfcc4e1d…` 改前/改后逐位一致**（INV-2 第二源，B-2「单源-待二核」关闭）；默认 `out/capacity_impact.json` SHA `82728CE1…` before/run1/run2 三方一致；
> 衰减曲线 `out/v394_decay_curve.json`：`net(5)=−7,159,077`（sd 2.09e7）/ `net(10)=+905,290`（sd 1.45e7）/ `net(20)=+18,115,106`（sd 8.47e6）、顶层 `plateau=[20]`、`phi_status=fitted`、`evidence_warnings=[]`；
> 版本 **3.9.4**（4 处 + 2 处版本测试断言）；`core/decay.py` 零改动、`__all__` 5 项；Python 3.9 AST 扫描通过、零新增依赖。
> 验收清单 [CHECKLIST.md](../spec/v394-audit-coverage-fix/CHECKLIST.md) **accepted（70/70**；§1 十五项 10 PASS + 5 PASS_WITH_NOTE + 0 FAIL）；Step 10 独立子代理审计 **PASS**（0×P1 + 0×P2 + 3×P3 登记 P-015；G1-G7 门禁 + B1-B3 探针 + 四阶段映射 + Iron Law 四类全过；三项声明偏离裁决可接受），批次 A 收口。

---

## §2. 当前待办 (v3.19.0 完成后)

> **待办真值源**：P 级待办统一登记在 [PROGRESS.md](PROGRESS.md)（P-001 ~ P-055，现行至 P-060），本文件不再重复维护。
> **当前优先级视图**：P0 =（无）；P1 =（无——P-026 blocked：外部数据未交付，用户 2026-11-24 裁决 suspend，触发条件见 PROGRESS 行内注释）；P2 =（无——P-048 已于 2026-12-13 完成：Stage B v3.17.2，T048-1~11 绿 11P，全量 **2595/36/0**，CHECKLIST 53/53 accepted，ADD 4.0/5 档 B；§6③ `as_of` 偏离已批准）；P3 =（无——**P-060 已于 2026-12-17 完成**：P-059 观察项小清理批（O-1/O-2/O-4/O-5 + 台账小漂移），Step 1-10 完成 [RESEARCH.md](../spec/p060-p059-observations-cleanup/RESEARCH.md) v1.1 verified / [DESIGN.md](../spec/p060-p059-observations-cleanup/DESIGN.md) v1.1 verified / [IMPLEMENTATION.md](../spec/p060-p059-observations-cleanup/IMPLEMENTATION.md) v1.2 verified / [CHECKLIST.md](../spec/p060-p059-observations-cleanup/CHECKLIST.md) **v1.2 accepted**（39/39；§11 Step 10 双视角审计 **0×P1 / 0×P2 / 1×P3**——A-1 detail 文案无测试断言登记观察项不修复；视角 B 独立子代理完整交付，视角 A 深度核对由主会话只读探针取证并声明独立性降级）；U-1=A `normalize_report` 窄归一 / U-2=A 5 条变异负例 / U-3=B 本批+回溯 P-056~P-059 / U-4=A I13·I16 独立锚点；实测：verify_all 红 **3F/10P** → 绿 **13P/0.64 s**、`tests/invariants` 23→**28 passed / 2.15 s**（`<5 s`）、integration **37P**、定向守卫 **64P**、ruff 绿、全量单次 **2746 passed / 36 skipped / 0 failed**（1174.49 s）、CHANGELOG 未发版 P-060 段 + P-056~P-059 指针回溯 + dev-log 补 6 条、台账 7 处（`P-001 ~ P-055` 守卫子串保留）；零生产、不升版本 3.19.0、锚点 `597979DC…` / 缓存键 `v2.4.0-cache` 不变；依据与验收见 [PROGRESS.md](PROGRESS.md) P-060 行；P-059 已于 2026-12-16 完成：测试补齐（模拟数据/不变量与集成测试覆盖新模块），Step 1-10 完成 [RESEARCH.md](../spec/p059-test-coverage-new-modules/RESEARCH.md) v1.1 verified / [DESIGN.md](../spec/p059-test-coverage-new-modules/DESIGN.md) v1.1 verified / [IMPLEMENTATION.md](../spec/p059-test-coverage-new-modules/IMPLEMENTATION.md) v1.3 verified / [CHECKLIST.md](../spec/p059-test-coverage-new-modules/CHECKLIST.md) **v1.3 accepted**（46/46；§11 Step 10 独立只读审计 **PASS_WITH_FIXES** 0×P1 / 5×P2 / 12×P3，同基座降级声明）；U-1=C 8 模块 / U-2=B 3 组 E2E / U-3=A 双 schema / U-4=A 不升版本 3.19.0；实测：不变量 12→20 条 / 5→8 模块（`tests/invariants` **23 passed / 1.25 s**，红 2F/13P）、E2E +3（`tests/integration` **37 passed / 8.64 s**）、`verify_all` `TOOLS` 4→9 双 schema（**10 passed / 0.20 s**，含 strict 全齐用例）、定向守卫 **29 passed**、`ruff check .` 通过、全量单次 **2738 passed / 36 skipped / 0 failed**（1413.54 s；collect 2768 / nodes 2774；Step 9 分段 2737/36/0）；补丁 D9-1~D9-11 见 IMPLEMENTATION §2.7；**O-3 已定位并关闭**（5 例差根因：P-058 提交 `54c86a8` 之后的独立清理提交 **`ac8280e`**（19:27，chore 清理死代码）删 5 个测试函数——`tests/test_p0_fixes.py` 3 个 + `tests/test_p1_fixes.py` 2 个，2755→2750 收集、2725→2720 passed、2761→2756 nodes，与 T-1 基线精确闭合；P-058 台账在其提交时点无误）；保护面仅白名单、锚点 `597979DC…` / 缓存键 `v2.4.0-cache` 不变；依据与验收见 [PROGRESS.md](PROGRESS.md) P-059 行）；其余无——P-058 已于 2026-12-16 完成：exQ1 覆盖层工程化（roadmap #6），新增生产模块 `backtest/overlay.py`（`build_exq1_overlay_weights` / `exq1_overlay_universe`，不新增多头选股 API），默认口径与研究报告 `exQ1_EW_tradable` 逐位对账（权重 max_abs_diff=0、研究工件 14 项 diff 全 0、容量锚点 base 3 项 diff 全 0），5 变体规模/流动性下限敏感性（仅描述），新报告 [EXQ1_OVERLAY_ENGINEERING.md](analysis/EXQ1_OVERLAY_ENGINEERING.md)，T058-1~12 绿 12 passed，版本 **3.19.0**（minor），全量 **2725 passed / 36 skipped / 0 failed**（分段覆盖，2761 nodes = 基线 2749 + 12；提交时点读数——其后 `ac8280e` 清理死代码删 5 测试 → 2756 nodes / 2720 passed，见 P-059 O-3 定位），CHECKLIST **v1.2 accepted**，Step 10 审计 **PASS_WITH_FIXES**（0×P1 / 0×P2 / 3×P3 收口中事项已回填），异构复审（GLM-5.3-Flash 复审 DeepSeek-V4.1-Flash 实施）**PASS_WITH_FIXES**（0×P1 / 0×P2 / 2×P3 已处置，独立探针 88 项对账全通过）；P-057 已于 2026-12-16 完成：流动性 regime / 极端月 exQ1 容量压力测试（roadmap #5），独立研究脚本 + 新报告 [PORTFOLIO_CAPACITY_REGIME_STRESS.md](analysis/PORTFOLIO_CAPACITY_REGIME_STRESS.md) + P-056/旧报告指针，Q1 最差 regime cap10 p95 114 亿（全样本 184 亿，min_regime 62.1%）、Q5 341 亿，极端月 2024-02 p95/p99 202/52 亿、2024-08 116/32 亿，κ=1.5 76 亿，AveW 182 亿（spread 4.88% 不降级），h=2/3 按 h 倍缩放，T057-1~11 绿 11 passed，不改生产/不升版本 3.18.3，全量 **2713/36/0**（1600.70 s），CHECKLIST **v1.2 accepted**，Step 10 审计 PASS_WITH_FIXES（0×P1/0×P2/0×P3），异构复审（GLM-5.3-Flash 复审 DeepSeek-V4.1-Flash 实施）**PASS_WITH_FIXES**（0×P1/0×P2/2×P3 已处置，独立探针 117 项对账全通过）；P-056 已于 2026-12-16 完成：多日执行模型 exQ1 容量真实口径复算（roadmap #4），独立研究脚本 + 新报告 [PORTFOLIO_CAPACITY_MULTIDAY_RECOMPUTE.md](analysis/PORTFOLIO_CAPACITY_MULTIDAY_RECOMPUTE.md) + 旧报告指针，h=1/2/3 日均匀拆分容量 184→368→552 亿（低流动性层 89→179→268 亿），延迟拖累 -0.19%/-0.12%（不显著），T056-1~11 绿 11 passed，不改生产/不升版本 3.18.3，全量 **2702/36/0**（2700 passed + 2 MemoryError 孤立复跑通过，1705.84 s），CHECKLIST **v1.1 accepted**，Step 10 审计 PASS_WITH_FIXES（0×P1/0×P2/3×P3 已处置/确认）；P-055 已于 2026-12-16 完成：消融脚本收尾与 L2 市值 NaN 守卫，`DualNeutralizer` Stage 2 有效子集回归 + 缺失/退化兜底，`run_ablation_real.py` 报告实例接线 + L2 纳入 + 版本横幅，真实工件重跑 `l2_n_comparisons=3`，报告验证后删除不跟踪，T055-1~12 绿 12 passed（强化断言后 4.38 s），版本守卫+P-051~P-054 组合 129 passed，全量 **2691/36/0**（1132.39 s），CHECKLIST **v1.1 accepted**，Step 10 审计 PASS_WITH_FIXES（0×P1/0×P2/5×P3 已处置），版本 **3.18.3**（11 pin + 4 守卫），`ruff check .` 通过；P-054 已于 2026-12-15 完成：真实工件闭环 + UTR 兼容收口，`run_ablation_real.py` / `verify_layer3_real.py` / `test_more_factors.py` 统一 parquet 优先 + pkl 回退，真实工件重跑刷新（exit 0，严格 JSON、无 `NaN`、含 `rho_step_by_config` 9 配置），`p030` 零改动，P-052 L-6 与 P-053 L-1/L-2/L-3/L-5 关闭，T054-1~15 绿 15 passed，P-053 复跑 10 passed，定向 234 passed，全量 **2679/36/0**（1033.05 s），CHECKLIST **v1.4 accepted**，Step 10 审计 PASS_WITH_FIXES（0×P1/0×P2/4×P3 已处置），不升版本（3.18.2）；P-053 已于 2026-12-15 完成：消融工件可复现性，脚本入口路径修复 + pickle 前置检查 exit 2 + 删除误生成工件，T053-1~10 绿 10 passed，定向 219 passed，全量 **2664/36/0**（1107.72 s），CHECKLIST **v1.5 accepted**，Step 10 审计 PASS_WITH_FIXES（0×P1/2×P2/6×P3 已处置），独立复审 PASS_WITH_FIXES（0×P1/2×P2/5×P3 已处置），不升版本（3.18.2）；P-052 已于 2026-12-15 完成：v3.18.2，T052-1~14 + 端到端 19 passed，定向 **212 passed**，全量 **2654/36/0**（978.11 s），CHECKLIST v1.2 accepted，Step 10 审计 PASS_WITH_FIXES（0×P1/1×P2/5×P3 已处置）；真实工件未重跑登记 L-6（已由 P-054 关闭）；P-051 已于 2026-12-15 完成：v3.18.1，T051-1~16 绿（新增 26 例），全量 **2635/36/0**（1358.40 s），CHECKLIST v1.0 accepted，Step 10 审计 PASS（0×P1/0×P2/0×P3）；P-018 已于 2026-12-15 完成：v3.18.0，`streaming.py` + 证据脚本 + T018 13 passed，全量回归 **2608/36/0**（950.48 s），CHECKLIST **v1.2 accepted**（43 项 = 37 通过 / 4 部分 / 1 N/A / 1 失败）；**INV-9 未达**（正式口径单因子 repeat 3：1412.17→963.60 MB，ratio **0.6824**，fit 侧下界归因），经用户批准**保留 opt-in 并登记偏离**（不宣称收益达标）；**G4**：三跑 `597979DC…` 一致 + HEAD A/B 零影响，`82728CE1…` 为 2026-11-23 旧工件前置失效）——其余 P-029 / P-030 / P-031 / P-033 / P-035 / P-036 / P-042 / P-043~P-049 全部 done。
> **说明**：P-029 反向因果诊断（2026-12-08，commit `5877094`）按 D11 不升版本，四文档见 [spec/p029-reverse-causality-diagnostics/](../spec/p029-reverse-causality-diagnostics/)；P-042 父行四子项（a/b/c/d）均十步闭环（6024d27 / 9aac982 / f20b432 / fa42c4f）。
> 治理批 P-001（`spec/` 骨架 + 四模板 + v3.9.2 四件套迁移 + front-matter + PROGRESS + ADOPTION）已完成。

### §2.1 工件锚点台账（默认工件）

| 工件 | 锚点（SHA256） | 生成日期 / 口径 | 状态 |
|---|---|---|---|
| `out/capacity_impact.json` | `597979DC7D6B4078145399C050EB2EE6D4847B1A95E335412D9EACC5F135E8E5` | 2026-12-15；样本 2020-01-31 → 2026-01-31（73 月）；10bp；v3.18.0 | **现行**（三跑逐位一致，含 HEAD `pipelines_v2.py` A/B） |
| 同上（历史） | `82728CE103D49AF211DD12DE87D9784040FC909C83FB7A88D521AF30A89B2548` | 2026-11-23 00:17；早于 v3.14.0 成本口径切换（成本 p95 / 日内 σ） | **历史，勿再作不变式** |

> 复现：`python scripts/verify_capacity_impact.py`（写 `out/capacity_impact.json`）；比对：`Get-FileHash out/capacity_impact.json -Algorithm SHA256`。
> 约束：`out/` 不入库（`.gitignore`），锚点随数据快照与口径版本变化；未来批次引用 SHA 前须核对本表。历史 spec 与 `CHANGELOG.md` 中的 `82728CE1…` 保留原文（历史不可变），其不变式效力以本表为准（依据 [P-050 SESSION](../spec/p050-artifact-anchor-reconcile/SESSION.md)）。历史文档（含 `docs/` 下执行/审计/日志与历史 spec）中出现的 `82728CE1…` 一律视为历史记录，不再具约束力。

### ✅ 最近完成 — 因子路由统一化治理 + 非生产路径弃用 + 断点调度 + 组件可分离 + decoupler 消融臂 + 市值口径全层对齐 + L3/L4 旋钮接线审计 + trivial 口径修正 + L1/L2 口径清扫 + HAC NaN 过滤 + 技术债小包 + 面板 HAC 标准误 + 短样本断点退化 + 多断点支持 + 多断点接入 diagnose + NaN 间隙守卫 + 自相关稳健断点 + 治理底座 + 统计证据链 + 执行/容量证据层 + 模拟数据验证骨架 + 真实分钟面板编排接线 (v3.4.0 – v3.9.1)

| 版本 | 任务 | 变更 | ADR | 关键实测 |
|------|------|------|-----|---------|
| v3.9.2 (=3.9.2) | P2 校准读数口径一致性修复 | `core/impact.py` 新增 `fit_r2/C_R2_MIN/C_RANGE`；`panels.py` 冲击 σ 改日频、sqrt 增 `r2/identifiable`、c 不可识别回退 0.5、rho 改日频 + 非正回退、`temporary_basis`；`runner.py` 输出 `c_r2/c_identifiable/c_effective/temporary_basis` + rho 守卫；7 新例；版本 3.9.2 | 设计 D1-D5 | c 15.0677→**2.9107**（r2=0.5606，超区间→effective 0.5）；cost_by_h 91.54M→**15.57M**（h=5；↓5.9×）；rho **-0.147(月)→+0.114(日)**；retention 非负；temporary `[0,0,0.0042]` + 代理标注；默认 SHA `82728CE1…` 不变；**FO-1** net(h) 仍负 → v3.9.3 |
| v3.8.1 (=3.9.1) | P2 真实分钟面板编排接线 | 新增 `backtest/execution/shell/panels.py`（`MinutePanelBuilder`：λ HAC + 缩尾/组中位填充 + 观测样本 ≤200k + 覆盖度 + `panel_hash` + 月缓存；`build_daily_panels`：temporary/rho/alpha0/cost(h)/plateau_sd/window_capacity；`assemble_panels`；`coverage_gate`）与 `tests/test_minute_panels.py`（19 例）；`loaders.py` 新增 `load_month_regression` + 代码过滤修复（`MIN_STOCK_CODE=1`）；`config.py` 16→19 字段；`runner.py` κ 接 `cfg.kappa` + `block_size_mode` 校验；`report.py` 新增四段 + R7/R9 脚注；脚本 `--no-minute/--panel-cache/--force-coverage` + `attach_panel_meta` + 证据等级降级；版本 3.9.1 | 设计 W1-W10 | 21 例全绿（19 + 2）；全量 **2047 passed / 15 skipped / 0 failed**（808.70 s）；默认 SHA256 `82728CE1…` 双跑 + 改前备份三方一致；G5 3.2 s（`ohlc`）/ G6 14.52 min（`minutes`）；单月 27.37 s、tracemalloc 296.6 MB；覆盖度中位 1.097 / 最差 1.050 / 深主板 57020；`fill_ratio=1.65%`、样本 200000；**X5 失败登记**（行业缺失两级退化链未实现） |
| v3.9.0 | P2 模拟数据验证骨架与步骤级追溯 | 新增 `tests/synthetic`（6 场景 + ground truth）、`tests/invariants`（12 条 + 2 自检）、`backtest/trace.py`（JSONL + 首个分歧定位）、`backtest/tradability.py`（11 条限价规则 + T+1 + 成本四分项）、`scripts/verify_all.py` + 4 脚本 `--report-json`；修复 `_build_positions` NaN 排序（B2）；版本 3.9.0；**步骤 10 异构复审 PASS_WITH_FIXES**：H1 content_hash ±inf 折叠 / H2 adj_jump 网格校验次序 / H3 collect 顶层非 dict 崩溃，3 项修复 + T390-39/40/41 回归 → 40 例，+ H4 CHECKLIST 汇总勘误（108 项）+ 2 项披露 | 设计 D1-D6 | 40 例新增全绿；全量 **2026 passed / 15 skipped / 0 failed**（757.4 s）；默认快照 SHA256 `82728CE1…` 双跑一致；B2：NaN 仓位 271→0（真实单日）/ 262→0（conftest）；G8 18 文件 0 违规；探针终跑 41/41 PASS（留档 `out/review_v390_results.txt`）；CHECKLIST 102 通过 / 6 不适用 / 0 失败 |
| v3.8.0 | P2 多日执行模型 + Regime 容量压力测试 | 新增 `backtest/execution/`（14 模块：4 端口 / 4 冲击模型 / 3 价差代理 / BVC / AR(1) 衰减 / 自动块长 / 分钟与日频加载器 / runner / report）；路径 B：`--calibrate` / `--evidence-level` / `--diagnose-window`；`pyproject` 增 `calib` extra（pyarrow）并追加进 `all`；版本 3.8.0 | ADR-055~058 后续（设计 D1-D4） | 新增 9 测试文件 56 例（先红 52 failed / 2 passed / 2 errors → 绿 56 passed）；全量 **1985 passed / 15 skipped / 0 failed**（790.5 s）；默认路径双跑 SHA256 `82728CE1…` 与 v3.7.0 逐位一致；单月分钟 23.5 s / 峰值 184 MB；校准 JSON/MD 落盘；CHECKLIST 112 通过 / 0 失败 / 2 不适用；**步骤 10 异构复审 PASS_WITH_FIXES**（H2 一字板判定修复 + T380-25b 回归 → 57 例，全量复跑 **1986 passed / 15 skipped / 0 failed**；探针留档 `out/review_v380_results.txt` 48 PASS / 4 P3 披露） |
| v3.7.0 | P1 统计证据链 | 新增 `cross_validation.py` (PurgedKFold + CPCV N=6,k=2 + `HoldoutRegistry` DuckDB 全局锁 / 跨 batch 重叠拒绝 / `dev_mask` 裁 purge)、`overfitting.py` (DSR 逐期 SR + PBO/CSCV 严格整除 + `trim_to_divisible`)、`effect_size.py` (NW HAC + stationary bootstrap CI)；`specification_logger` v2 (逐规格序列 + `joint_inference` + `content_hash`)；台账 `stage` + `holdout_checker`；`governance` `G2Policy`/`evaluate_g2`；`scripts/verify_stat_evidence.py`；版本 3.7.0 | ADR-055~058 | 新增 55 例 + 扩展 8 例全绿; 全量 1929 passed / 15 skipped / 0 failed; 异构复审 PASS_WITH_FIXES (H1 常数序列守卫修复); 四段自检全 PASS; 性能 7 项全在预算内; 缓存代际 `v2.3.0-cache` 不变 |
| v3.5.3 | sup-F 自相关稳健临界值 | `BreakpointDetector(..., sup_f_method='asymptotic'\|'bootstrap', n_bootstrap=1000, random_state=42)`; bootstrap 重写为 AR(1) sieve 残差自助 (OLS φ + 中心化残差重采样 + burn-in 50); `detect` 传 `y` + `critical_method`; 新增 `_sup_f_batch` 向量化; `FactorHealthDiagnoser` 透传 + `diagnose` +2 键 (`chow_critical` / `breakpoint_sup_f_method`, 28→30); 默认 asymptotic 逐位不变 | ADR-049 | F1-F11 11 passed; layer3 60 passed; size (T=240): φ=0.5 50.0%→5.3%, φ=0.8 93.3%→8.7%; power φ=0.5 93.7%; 实现口径复核 φ=0.5 size 48.7%→4.7% / power 96.0%; 真实 4 因子 \|φ̂\|≤0.21, 标签不变; 版本统一 7 passed + 手工 5/5; 异构复审 PASS_WITH_FIXES (P1-P8: 实现口径 8 配置复现 / 默认路径逐位不变 / 趋势+近单位根披露 / H8 因子名修正) |
| v3.5.2 | 多断点路径 NaN 间隙守卫 | `detect_multiple` +5 连续性键 (13→18); `diagnose(..., breakpoint_mode='multiple')` +6 键 (22→28); `multi_break_gap_min_run=2`; 标签相关边界跨 ≥2 期缺失 → `breakpoint_gap_risk=True`, ES/ES+TD 降级 suspect; 默认 single 零变更 | ADR-048 | G1-G9 9 passed; layer3 49 passed; 纯噪声守卫触发 0-1.3%; 真断点远离间隙误降级 ≤0.7%; 真断点正落 g=5 间隙降级 21.7%; 端到端 single=ES / multiple=suspect; 版本统一 7 passed + 手工 5/5 |
| v3.5.1 | 多断点接入 `diagnose` | `diagnose(..., breakpoint_mode='single'|'multiple', m_max=5)`; 存在性由 sup-F (`breakpoint_confirmed`) + BIC 分段 + 材料性门控 (≥1.0 within-sd) → `suspect` (不升级 ES); 输出 +10 键; 默认 single 零变更; `detect`/`detect_multiple`/Estimator 零改动 | ADR-047 | F1-F9 9 passed; layer3 40 passed; single 模式 20/20 与旧分类器一致; 双断点 T=240 → `ES`, n=2, [80,160]; 版本统一 7 passed + 手工 5/5; 全量回归 1777 passed / 15 skipped / 0 failed |
| v3.5.0 | 多断点支持 (Bai-Perron) | `BreakpointDetector.detect_multiple()` 新增: DP 全局最小 SSR (O(m·T²)) + BIC/LWZ 选段数; 13 键输出 (含 `breakpoints` / `segment_means` / `segment_bounds`); 不硬编码 sup-F 临界值表; T<30 退化; `detect` / `diagnose` 零改动 | ADR-046 | 新增 8 passed (E1-E8); layer3 31 passed; 版本统一 7 passed + 手工 5/5; **Stata 18.0 MP 官方 regress 对拍 46/46 PASS** (断点逐点相同, SSR rel ≤8.5e-9, BIC abs ≤8.5e-9); 真实 β_t (T=72) BIC/LWZ 判 m=0 无断点 (初版误读已按复审 H4 更正) |
| v3.4.13 | DEFECT-1 短样本断点退化 | `BreakpointDetector._no_breakpoint_result(T)` 补齐 (T<30 返回 6 键无断点结果: `has_breakpoint=False` / `critical=nan` / `cusum` 全 NaN / 无 `breakpoint_idx`); `detect` 正常路径与 `diagnose` 零改动; 短样本 `diagnose` 由崩溃变为正常诊断 | — (Andrews 1993 sup-F 适用性) | 新增 5 passed (E1-E5); 定向 30 passed; 版本统一 7 passed + 手工 6/6; 全量回归 1760 passed / 15 skipped / 0 failed |
| v3.4.12 | 面板 HAC / Premium 标准误 | `PremiumEstimator.estimate_with_errors` 新增 14 键输出: 逐期 OLS SE、λ̂(t) 局部 HAC SE、溢价均值 HAC SE + 正态 CI; 抽出 `_smooth_betas` / `_hac_long_run_variance`; 独立复审修正 F1 (SE 权重归一化) / F2 (σ̂² 守卫) + Stata 18 对拍验证 (引擎逐位一致, 唯一约定差 = Stata df 修正); `estimate` / `diagnose` 零变更 | — (方法学见 DESIGN_DISCUSSION_V3.3.0 §2 + RESEARCH_PREMIUM_HAC_SE) | 新增 9 passed (E1-E9); Layer 3 18 passed; `tests/test_backtest` 599 passed / 8 skipped; 版本统一 7 passed + 手工 6/6; 全量回归 1755 passed / 15 skipped / 0 failed |
| v3.4.11 | 技术债小包 | 移除 `ledoit_wolf_hac_test` 未使用的 `alpha`; `mean_diff_hac_statsmodels` 成对 complete-case; `PipelineV2Config` 新增 `static_outlier_adaptive_threshold` / `static_outlier_max_outlier_frac` 并透传到 detector; 非生产解耦器明确不修复 | — | 新增 5 passed; 定向 123 + 46 passed; `tests/test_backtest` 599 passed / 8 skipped; 版本统一 7 passed + 手工 6/6; 全量回归 1746 passed / 15 skipped / 0 failed |
| v3.4.10 | HAC 检验 NaN 过滤 | `ledoit_wolf_hac_test` 入口成对联合 `isfinite` 掩码 (complete-case); 带宽/归一化用清洗后 n; `n<3` → `(0.0,1.0)`; debug 日志; docstring 声明 Equal Spacing 口径; `compare`/bootstrap 零改动 | — (ADR-036 评估链实现修复) | 新增 6 passed (E1-E6); `test_ablation_runner.py` 89 passed; `tests/test_backtest` 594 passed / 8 skipped; 版本统一 7 passed + 手工 6/6; 全量回归 1741 passed / 15 skipped / 0 failed |
| v3.4.9 | L1/L2 trivial 口径清扫 | `run_l2`: `L2_unified` 与 B3 同为 unified → 标 trivial; `run_l1`: 模块臂从整体替换改为合并覆盖 + 按 base 正交化状态判定 `L1_orthogonalizer_off`; 退化告警 1 条 + 外部 B3 提示 2 条; 臂数/臂名/生产管线零改动 | ADR-036 消融归因前提 | 新增 7 passed (E1-E7); `tests/test_backtest` 588 passed / 8 skipped; 版本统一 7 passed + 手工 6/6; 全量回归 1735 passed / 15 skipped / 0 failed |
| v3.4.8 | 消融 trivial 判定按实跑口径 | `run_l4_oat`: 无市值时 `industry+mktcap` 臂 `effective_option` 归一为 `industry` 后判定 trivial (退出 BH-FDR 分母 6→5) + 循环外一次退化告警 + 外部 `b3_full_result` 口径未校验提示; 臂数/臂名/生产管线零改动 | ADR-036 消融归因前提 | 新增 4 passed (T1-T4); 定向回归 113 passed; `tests/test_backtest` 580 passed / 8 skipped; 版本统一 7 passed + 手工 6/6; 全量回归 1728 passed / 15 skipped / 0 failed |
| v3.4.7 | L3/L4 旋钮接线审计 | `PipelineV2Config` / `StaticFactorPipeline` 去极值参数化; `run_l4_oat` 20→9 (outlier 4 / missing drop 1 / neutralization 3); `run_l3` 25→7 (CUSUM 诊断臂全 trivial); 新增 `_wiring_status` + 报告 `Wiring` 列 | ADR-036 消融归因前提 | 全量 1723 passed / 15 skipped; 定向 576 passed; 默认行为零变更 |
| v3.4.6 | L3/L4 市值口径对齐 | `run_l3` (B3 + 24 臂) / `run_l4_oat` (B3 + 18 臂, `industry` 臂跳过) 补齐 `market_cap_data`; L4 默认口径随数据可用性在 `industry` / `industry+mktcap` 间切换 | ADR-036 消融归因前提 | 新增 8 passed; 定向回归 113 passed; 版本统一 7 passed + 手工 5/5; 全量回归 1715 passed / 15 skipped / 0 failed |
| v3.4.5 | 市值转发断链修复 | `run_l2` (2 臂) 与 `run_baselines` (B0-B3) 补齐 `market_cap_data` 转发 (仅非 None 注入); 新增 D12/D13 | ADR-042 观察项收口 | 新增 2 passed; 定向回归 115 passed; 版本统一 7 passed + 手工 5/5; 全量回归 1707 passed / 15 skipped / 0 failed |
| v3.4.4 | AblationRunner decoupler 消融臂 | 新增 `run_l1_decoupler` (dynamic_ab 内 `L1_dynamic_ref` vs `L1_decoupler_off`, 参照可复用); ρ_step 条件采集 + 报告条件列; `run_l1`/`run_single` 修复 `market_cap_data` 转发 | ADR-045 实现补充 | 新增 11 passed; 定向回归 121 passed; 版本统一 7 passed + 手工 5/5; 全量回归 1705 passed / 15 skipped / 0 failed |
| v3.4.3 | Dynamic 组件可分离性 (O2) | `CompositeDecoupler` 新增 `enable_neutralization` / `enable_ar`; `module_enabled['decoupler']` 独立控制 AR; `neutralizer=False` 仅关中性化; 默认路径逐位不变 | ADR-045 | 新增 15 passed; 定向回归 190 passed; 版本统一 7 passed + 手工 5/5; 全量回归 1682 passed / 15 skipped / 0 failed |
| v3.4.2 | 断点监控调度 (O6) | 新增 `BreakMonitorScheduler`: daily/weekly/monthly 节拍, 周期键幂等, 失败不推进; 数值型/tz-aware 输入拒绝; `StructuralBreakMonitor` 类零改动 | ADR-044 | 调度器 22 passed; 调度器 + 断点监控 + 版本统一 + 统一路由 57 passed; 手工校验 5/5; 全量回归 1667 passed / 15 skipped / 0 failed |
| v3.4.1 | 非生产路径解耦器弃用 | `OptimizedARDecoupler` / `OptimizedCompositeDecoupler` / `TemporalDecoupler` / `decouple_*` 保留导入 + 构造 `DeprecationWarning`; 子包 1.2.1 | ADR-043 | 弃用契约 4 passed; 版本统一 + AR 因果性 27 passed; 解耦器/AR 阶数 51 passed; 手工校验 5/5 |
| v3.4.0 | 路由过度工程化治理 | 统一横截面秩管道默认替代三路指纹路由; 删 3 路由函数 + 5 配置字段; 指纹降级只读诊断; StructuralBreakMonitor; dynamic_ab 整臂 A/B | ADR-042 | T1-T14 + B1-B6 全绿; 审计 PASS (0 P0/P1); 真实数据 A/B 秩相关 ρ≥0.999999、ΔIC 不显著, 基线标签-执行错位 2/2 — 见 [实证报告](analysis/V3.4.0_UNIFIED_ROUTING_EMPIRICAL_AB.md) |
| v3.3.7 | PL-08 | AR 阶数选择统一 hold_back 样本 + 有效样本守卫 | ADR-041 | AR(1) 选阶均值 4.800 → 1.233; `n_obs` 99..95 → 95×5; 输出 93%–96% 变化; 截断 11 点 0/0 |
| v3.3.6 | PL-05 / PL-07 | Dynamic AR 三段式因果一步预测; 顶层随上游转绿 | ADR-040 | Dynamic 截断 1653/1800 + 8 NaN → 0/0/0; 顶层 1650/1.8397 → 0/0/0 |
| v3.3.5 | PL-06 | Mixed 缩尾逐日截面 3σ | ADR-039 | 257/1800, 6.98e-01 → 0/0 |
| v3.3.4 | PL-02 / PL-04 | 变换逐日截面 rank→正态 | ADR-038 | 8.51e-04 (1800 格) → 0 |
| v3.3.3 | PL-01 | 去极值逐日横截面 percentile | ADR-037 | 1.68e-01 (187 格) → 0 |
| v3.3.2 | PL-03 | 标准化 auto→z_score 逐日行内 | — | 6.18e-01 (1800 格) → 0 |
| v3.3.1 | — | 插补 P2 (向量化 + e2e + ablation) | — | — |

> 当前缺陷登记: **无未修复缺陷**。DEFECT-1 (`BreakpointDetector.detect` T<30 → 调用不存在的 `_no_breakpoint_result` → AttributeError) 已于 **v3.4.13** 修复: 补 `_no_breakpoint_result(T)` 退化结果 + 5 例边界测试 (T=10/有效29/有效30/diagnose T=20/全 NaN), 正常路径与 `diagnose` 零改动。见 [EXECUTION](EXECUTION_V3.4.13_BREAKPOINT_SHORT_SAMPLE.md) / [审计](audit/2026-11-16-v3.4.13-breakpoint-short-sample-audit.md)。无 known-xfail; 历史因果性修复链 (v3.3.1–v3.3.7) 全部闭环。

> ⚠️ **已知数据限制** (2026-11-17 诊断, 见 [数据缺口诊断](analysis/DATA_GAPS_DIAGNOSIS.md)): `market_value.csv` 止于 **2026-01-23** (独立导出批次 01-27 后停更; 仅致末月 `turnover_1m` 分母 stale, 中位偏差 3.6%、秩相关 0.997, 且末月不进入绩效); `barra_df_tl.pkl` 止于 **2023-05-31**、`stock_ind.pkl` 止于 **2023-06-13** (均 2023-07-31 后停更) — **2023-06 之后无法做风格/行业中性化**。刷新请求已登记 **P-026**（blocked：外部数据未交付；**2026-11-24 用户裁决暂时 suspend**，恢复触发=外部数据源确定并交付）。

### 🟠 P1 — 下一任务 (先后顺序)

| # | 任务 | 状态 | 依据 |
|---|------|------|------|
| 1 | 冻结模型实证回测 (真实因子 IC/Sharpe 与旧实现对比) | ✅ **完成** (v3.4.0 A/B: 2 因子/2023; v3.4.12: 4 因子/2020-2026; 2026-11-16: 12 因子 × 三分段 + Barra 中性化 40 月, 5/12 BH / 3/12 Bonferroni; **组合层: 4 因子 + 复合 × 2 池 × 4 费率 — 全市场多空 SR 0.77-1.05 / NW t 2.4-3.0, 复合 SR 0.94 / t 3.04; 但多头超额 ≈0 (t≤0.48) → 收益来自空头端; 沪深300 内失效**; **多头端落地研究 (2026-11-17, v1.1 含异构复审): Q5 毛 16.89% 但净超额 +1.34% (t 0.48), 属低风险画像溢价 (低波动 z+0.98/无暴涨 z+0.96/低换手 z+0.67; 波动+流动性双中性后超额归零) — 非选股 alpha; 负面剔除 exQ1 净超额 +3.08% (t 4.08), TE 2.44%, 30bp 后 +2.39%, 跨基准停牌口径稳健, S1/S2 均正 (S2 边际) — 落地形态是「宽基底仓 + 排除最差 20%」, 沪深300 内仍无解; 复审 8 探针 0 推翻, PASS_WITH_FIXES (归因修正 H7 + 代码修正 H3)**; **容量/冲击成本压力测试 (2026-11-17, 已异构复审 PASS_WITH_FIXES): exQ1 现实容量约 90-100 亿 (低流动性层 10% ADV), 上限 200 亿, 盈亏平衡 200-300 亿 (c=1.0); Q5 容量 5-11 亿且 10 亿冲击后净 -0.70% → 不可产品化; exQ1 S2 在 100 亿冲击后 t 1.11 (可交易 0.65) 不显著 — alpha 集中于 S1**) | [v3.4.0 实证](analysis/V3.4.0_UNIFIED_ROUTING_EMPIRICAL_AB.md) + [Layer 3 HAC 验证](analysis/LAYER3_HAC_REAL_DATA_VERIFICATION.md) + [多因子×多年验证](analysis/MULTIFACTOR_MULTIYEAR_VERIFICATION.md) + [组合层回测](analysis/PORTFOLIO_BACKTEST_VERIFICATION.md) + [多头端落地研究](analysis/LONG_SIDE_PORTFOLIO_RESEARCH.md) + [容量压力测试](analysis/PORTFOLIO_CAPACITY_IMPACT_STRESS.md) |
| 2 | v3.4.0 遗留选项: MAD 缩尾 (O1) | ✅ 实验完成 — 结论**不切换默认**, MAD 保留为可选项 | [实验报告](analysis/MAD_WINSORIZE_O1_EXPERIMENT.md) (ADR-042 已知遗留; O2 已由 v3.4.3 关闭, O6 已由 v3.4.2 关闭) |
| 3 | `BreakpointDetector.detect` T<30 → `_no_breakpoint_result` 缺失 (AttributeError) | ✅ v3.4.13 修复 (退化 6 键结果 + E1-E5 边界测试; 正常路径零改动) | [EXECUTION](EXECUTION_V3.4.13_BREAKPOINT_SHORT_SAMPLE.md) + [审计](audit/2026-11-16-v3.4.13-breakpoint-short-sample-audit.md) |
| 4 | **多日执行模型** (拆 2-3 日成交 + 延迟成本): 量化参与率下降带来的容量提升 vs 延迟 1-2 日的 alpha 衰减, 修正 exQ1「90-100 亿」口径; 前置为 P2 数据新鲜度守卫 | ✅ **完成（P-056，2026-12-16）**：独立研究脚本 `scripts/p056_multiday_capacity.py`；全样本日频 + 分钟窗标定分层披露；h=1/2/3 容量/净超额/延迟成本复算；新报告 [PORTFOLIO_CAPACITY_MULTIDAY_RECOMPUTE.md](analysis/PORTFOLIO_CAPACITY_MULTIDAY_RECOMPUTE.md)（旧报告加指针）；不改生产/不升版本（3.18.3）；证据见 [CHECKLIST](../spec/p056-multiday-capacity-recompute/CHECKLIST.md) | [容量报告 §7.2-2 / §8](analysis/PORTFOLIO_CAPACITY_IMPACT_STRESS.md); [多日执行复算报告](analysis/PORTFOLIO_CAPACITY_MULTIDAY_RECOMPUTE.md); [数据缺口诊断 §5](analysis/DATA_GAPS_DIAGNOSIS.md) |
| 5 | **流动性 regime 容量压力测试**: 按全市场成交额 regime / 极端月 (2024-02) 重算 p95 参与率与容量, 给压力情景 | ✅ **完成（P-057，2026-12-16）**：独立研究脚本 `scripts/p057_regime_capacity.py`；月末全市场 21 日 ADV 五分位 Q1~Q5 + 极端月 2024-02/2024-08 + κ∈{1.0,1.5,2.0} + AveW 4 窗 + h=2/3 容量缩放；新报告 [PORTFOLIO_CAPACITY_REGIME_STRESS.md](analysis/PORTFOLIO_CAPACITY_REGIME_STRESS.md)（Q1 cap10 p95 114 亿 vs 全样本 184 亿；2024-08 p95/p99 116/32 亿；2024-02 p99 52 亿）；不改生产/不升版本（3.18.3）；证据见 [CHECKLIST](../spec/p057-regime-capacity-stress/CHECKLIST.md) | [容量报告 §8](analysis/PORTFOLIO_CAPACITY_IMPACT_STRESS.md) (ADV 未预测 / 容量对 regime 敏感); [regime 压力测试报告](analysis/PORTFOLIO_CAPACITY_REGIME_STRESS.md) |
| 6 | **exQ1 覆盖层工程化**: 规模/流动性下限参数 + 单测 + 与研究报告逐位对账 (不新增多头选股 API) | ✅ **完成（P-058，2026-12-16）**：生产模块 [backtest/overlay.py](../../backtest/overlay.py)（`build_exq1_overlay_weights` / `exq1_overlay_universe`，不新增多头选股 API）；默认口径与研究报告 `exQ1_EW_tradable` 逐位对账（权重 max_abs_diff=0；研究工件 14 项 diff 全 0；容量锚点 base 3 项 diff 全 0）；`min_mv_rank` / `min_amt_rank` 分位下限默认 None 关闭 + 5 变体敏感性；新报告 [EXQ1_OVERLAY_ENGINEERING.md](analysis/EXQ1_OVERLAY_ENGINEERING.md)；版本 **3.19.0**（minor）；证据见 [CHECKLIST](../spec/p058-exq1-overlay-engineering/CHECKLIST.md) | [多头端研究 §10-6](analysis/LONG_SIDE_PORTFOLIO_RESEARCH.md); [exQ1 覆盖层工程化报告](analysis/EXQ1_OVERLAY_ENGINEERING.md) |
| 7 | **低风险倾斜表达研究** (Q5 替代形态): 因子倾斜/权重调整 vs 持有 Q5, 评估降波动与 TE 权衡 | [ ] 可选新方向 | [容量报告 §7.2-4](analysis/PORTFOLIO_CAPACITY_IMPACT_STRESS.md) / [多头端研究 §10-2](analysis/LONG_SIDE_PORTFOLIO_RESEARCH.md) |
| 8 | **S2 样本外跟踪**: 2026-02 起刷新 exQ1 冲击后净超额, t<2 前对外标注「S1 证据」 | ⏸ 待数据更新 (当前止于 2026-01-30) | [容量报告 §7.2-5](analysis/PORTFOLIO_CAPACITY_IMPACT_STRESS.md) / [多头端研究 §7](analysis/LONG_SIDE_PORTFOLIO_RESEARCH.md) |

> ⏸ **阻塞项 (仅记录, 暂不可执行)**: ① ~~c 系数实证校准 — 无分钟/逐笔数据~~ **数据条件已解除、口径仍受限**（2026-11-23 P-010 对账）：39 月分钟面板已校准 `c = 2.910690`（v3.9.8，月聚类 CI [2.888499, 2.935933]），因 r² = 0.5606 低于可识别门槛，`c_effective` 仍回退 0.5；`c∈{0.1,0.5,1.0}` 敏感性保留为压力对照 ([容量报告 §8](analysis/PORTFOLIO_CAPACITY_IMPACT_STRESS.md)); ② 2023-06 后风格/行业中性 — barra 与行业源 2023-07-31 后停更 ([数据缺口诊断 §3](analysis/DATA_GAPS_DIAGNOSIS.md))。

> 🧾 **台账校准（2026-11-19，v3.9.0 完成后）**: ① #4/#5 的**框架**已由 v3.8.0 交付（`backtest/execution/` 14 模块、`regime_capacity` + κ 三情景 + AveW），原 `[ ]` 属状态漂移；真实数据复算（exQ1「90-100 亿」口径修正、regime 重算）统一待 v3.8.1 分钟面板接线——证据：`out/capacity_calibration.md` 当前 `min_regime=None`、`c_calib_point=None`。② P2「数据新鲜度守卫」已由 v3.6.0 GR-2 实现（`FieldSpec.max_lag` 默认 mv=1 / 日频=0，`scripts/contract_gate.py` 前置），已勾销。

### 🟠 P1-A — 多因子治理体系底座 (路线图 P0 四项)

> 方案: [多因子治理体系深度优化路线图](analysis/MULTIFACTOR_GOVERNANCE_ROADMAP.md) §5; P1/P2 阶段不逐条登记
> 执行顺序: GR-1 → (GR-2 / GR-3 并行) → GR-4; 全部要求默认零变更
> **spec 状态（2026-11-17）**: 档位 **T1**；步骤 1-8 完成 — 调研 [RESEARCH v1.1](research/RESEARCH_GOVERNANCE_BASE.md)、
> 设计 DESIGN v1.2（`docs/private/`，本地）、实施 [EXECUTION v1.0](EXECUTION_V3.6.0_GOVERNANCE_BASE.md)（含步骤 6 review §9）、
> 验收清单 [CHECKLIST v1.0](audit/CHECKLIST_V3.6.0_GOVERNANCE_BASE.md)、
> 一致性 [CONSISTENCY_REVIEW v1.0](audit/CONSISTENCY_REVIEW_V3.6.0_GOVERNANCE_BASE.md)（PASS_WITH_FIXES）、
> 门禁接入 [spec_runner_adapter.py](../scripts/spec_runner_adapter.py)（Spec_Runner v1.11.0）。
> **步骤 9 完成**: E1 `governance.py`（11 passed）、E2 `data_contract.py`（6 passed）、E3 `golden_master.py`（5 passed）、
> E4 `multiple_testing_ledger.py` + `multiple_testing.py` 注入（12 passed）、
> E5 `benchmarks/stata_econ_crosscheck.py`（Stata 18.0 `--case all` PASS；T31-T35 6 passed）、
> E6 管线 hook（T31-T40 联合 22 passed；golden 基线 `tests/golden/govbase_v1_synth` 入库；全量回归 1907 passed / 7 skipped）、
> E7 研究入口契约（`scripts/contract_gate.py` + 容量/多头端 `--contract*` 接线；dry-run 正确拦截 mv 5 日缺口 exit 2；
> T41-T45 11 passed）、
> E8 文档闭环（版本 3.6.0 六锚点；ADR-050~054；CHANGELOG/ARCHITECTURE/README 同步）；
> §6 口径缺口补齐（T46-T50：`env_fingerprint`、qfq 锁定、tradable 代理口径与 ID 敏感性、
> `known_gap` 码表、`adj_alignment` production 升级）；
> 全量回归 **1920 passed / 7 skipped / 13 subtests**（742.43s；基线 1864 + 56，0 失败 0 新增 skip）；
> 异构复审 PASS_WITH_NOTES（P1-P8，0 推翻 / 0 重大；F1 锁等待语义、F2 注入路径 `individual_p_values` 口径已披露）；
> 批次收尾独立复审 PASS_WITH_NOTES（GLM 复审 DeepSeek 实现，RULE-5；4 项发现：1 major R1 `record_id` 默认值分裂实测复现 + 3 minor，双验证器 2/2 确认；用户裁决落档不修码 → P2-5/P3-5~P3-7，R1-R4 入 EXECUTION §9.9）；
> 步骤 10 ADD 审计完成（P1 0 / P2 5（4 处置 + P2-5 落档）/ P3 7 披露；性能 3/8 达标，P2 性能债已登记）；
> 复审修复包 R1-R4 → F1-F4 已落地（3.6.0 内折入不 bump，T51-T54 红→绿）：
> [EXECUTION_V3.6.0_FIX_PACK](EXECUTION_V3.6.0_FIX_PACK.md)；
> 修复包后全量 **1925 passed / 7 skipped / 13 subtests**（898.75s；1920 + 5，0 失败；seq 30）；
> 红→绿读数见 EXECUTION §5.3、审计见 [2026-11-18 审计](audit/2026-11-18-v3.6.0-governance-base-audit.md)。
> 性能包 P2-1 → O1-O5 已落地（3.6.0 内折入不 bump，T55-T59）：
> [EXECUTION_V3.6.0_PERF_PACK](EXECUTION_V3.6.0_PERF_PACK.md)；
> 5/5 达标（append 10k 7.605→**0.724s**、BH 100k 0.075→**0.0156s**、RW 3.123→**0.0071s**、
> White/SPA 288.85/158.95→**7.56/3.89s**、golden 0.137→**0.0586s**；O1 预算重估 0.1→1.0s）；
> 性能包后全量 **1933 passed / 7 skipped / 13 subtests**（1059.21s；1925 + 8，0 失败；seq 32）。

| # | 任务 | 可交付物 | 验收标准 | 依赖 |
|---|------|---------|---------|------|
| GR-1 | `GovernanceRecord` + 存储 | `backtest/governance.py`（`GovernanceRecord` / `GovernanceStore`, DuckDB/JSONL；emit 钩子与 SpecificationLogger 解耦） | 往返序列化一致; `record_id` 确定性; 缺字段/schema 版本校验; 口径强制项（benchmark/return/tradable/cost/sign/split）与 batch_id/experiment_id/construction_code_hash/holdout_locked_at/mode 必填（effect_size/ci 在 S3 及以后必填; 组合/复检 record 的 parent_id 必填）; append-only; 不传 store 时默认零变更 | — |
| GR-2 | 数据契约守卫 | `backtest/data_contract.py`（`check_data_contract(..., max_lag=1)`, strict 默认关/warn） | 当前 mv 5 日缺口（2026-01-23 vs 01-30）**必须被拦截**; 正常数据通过且零误报; 接入容量/多头端脚本前置 | — |
| GR-3 | Golden master 回归基线 | `backtest/golden_master.py` + `tests/golden/` | 默认路径 1e-10 零差异; 故意改参（如 percentile 2/98）→ 必须报差异; 禁跨环境 bitwise 断言 | GR-1（记录 hash） |
| GR-4 | 多重检验台账 | `backtest/multiple_testing_ledger.py` | BH 与参考实现 q/掩码 ≤1e-12; Romano-Wolf/White RC 等按各自校正 p 口径; `family_id` 预注册分组（S0 登记时定稿, 早于数据观察; 同批同 family 或显式子 family 依据）、`n_trials` 含全部已执行试验; 未登记变体不得进结论 | GR-1 |

### 🟠 P1-B — 数据层治理与 A 股偏差（专项 A/B，数据层复审）

> 方案: [数据层治理复审](analysis/DATA_LAYER_GOVERNANCE_REVIEW.md) §4; 契约词汇/枚举并入 GR-2（DESIGN §5.7）
> 版本暂定（复审 H8）; 专项 A 数据多已存在可先行, 不被专项 B 阻塞（复审 H1 深化）

| # | 任务 | 可交付物 | 验收标准 | 依赖 |
|---|------|---------|---------|------|
| DL-1 (专项 A) | 数据接入层 DataPortal | 统一数据入口 + 多格式 reader + 字段字典/单位/代码格式 + lineage | 接入已存在的 volume/open/high/low/return/suspend/name; 重建逐日停牌状态('S'/'R' 事件表); 推导历史 ST 代理(披露口径); 接入交易日历 all_dates; 字段映射/单位/时区对账 | GR-2 契约 |
| DL-2 (专项 A) | adj 数据质量修复 | adj 与 close 行数对齐 + 显著回落个案核验 | 81 日缺失根因定位并修复; 复权因子定义/配股处理核验; hfq 口径锁定(禁 qfq 防回归) | — |
| DA-1 (专项 B) | barra/行业换源 | 2023-06 后风格/行业数据 | 换源后中性化可用; **唯一阻塞 P1 风格/行业中性化项**；→ **P-026**（blocked，外部数据） | 外部采购 |
| DA-2 (专项 B) | 历史成分/公告日/退市覆盖 | 历史指数成分 + 公告日/生效日 + 退市覆盖完整性核验 | PIT 严格校验可用; 幸存者偏差披露可根治(契约只能披露不可检测) | 外部采购 |

> ⚠️ **数据质量新发现（数据层复审 H3）**: `stock_adj`(1394 行) 与 `stock_close`(1475 行) **行数不对齐, 81 个交易日缺失**;
> adj 实测为 hfq, "非单调"主要是微小数值噪声(4578 列 <0.1% 相对回落), 仅 21 列显著回落(>0.1%)需个案核验。列入 DL-2。
> 停牌/ST/退市/日历数据**已存在**（`stock_suspend`/`stock_name`/`all_dates`/list_date 覆盖 5797 只），属接入非缺口（复审 H1）。

### 📦 历史: v3.3.0 已实施 — Layer 3 溢价健康诊断双层体系

> **设计文档**: [docs/private/DESIGN_DISCUSSION_V3.3.0.md](private/DESIGN_DISCUSSION_V3.3.0.md)
> **实施文档**: [docs/EXECUTION_V3.3.0.md](../EXECUTION_V3.3.0.md)
> **完成日期**: 2026-07-15

- [x] **Task 1**: L2 Routing 消融修复 (P0) — 5 tests, 5 消融配置全部通过
- [x] **Task 2**: 更多因子测试 (P1) — 10 因子分类验证
- [x] **Task 3**: 跨市场验证 (P1) — 4 市场 544 因子 100% 一致
- [x] **Task 4**: 原则评分 92% (P1) — Dickey-Fuller τ + F-test + Bonferroni
- [x] **Task 5**: 真实数据全量消融 (P1) — B3 IC=-0.0003, Sharpe=0.111
- [x] **Task 6**: Pipeline 日志 (P2) — `_intermediate_data` + `get_intermediate_data()`
- [x] **Layer 3 FactorHealthDiagnoser**: PremiumEstimator + BreakpointDetector + FactorHealthDiagnoser
- [x] 9/9 TDD 测试 + 128/128 全量回归 + A股 3 因子真实验证
- [x] 兼容性分析: FactorHealthDiagnoser vs FactorHealthMonitor — **互补不合并**
- [x] 设计文档: [DESIGN_DISCUSSION_V3.3.0.md](private/DESIGN_DISCUSSION_V3.3.0.md) (260行, 7章)
- [x] 实施文档: [EXECUTION_V3.3.0.md](../EXECUTION_V3.3.0.md) (11章, 附录)
- [x] 文档 Review: 严格 Review 通过 (9 项问题, 全部修复)
- [x] 代码修复: 模块 docstring CUSUM→Chow F-test 修正

### 🟡 P2 — 远期

| # | 任务 | 状态 | 来源 |
|---|------|------|------|
| — | HAC 检验 NaN 过滤 (`ledoit_wolf_hac_test` 未 drop NaN → `compare` 的 HAC 静默返回 NaN) | ✅ v3.4.10 | [MAD 实验 §6 O1](analysis/MAD_WINSORIZE_O1_EXPERIMENT.md) |
| — | 内生性-溢价诊断交互 (τ 修正因子) | [x] **已关闭——不实现**（P-027 Stage 1：G1 16.7% / G2 翻转 18.8% / G3 p=0.317；Stage 2 判定 τ 仅展示） | DESIGN_DISCUSSION_V3.3.0 §6.1 + [可行性分析与治理体系核对](analysis/ENDOGENEITY_PREMIUM_GOVERNANCE_ANALYSIS.md) |
| — | 多断点支持 (Bai-Perron) | ✅ v3.5.0 (`detect_multiple` + Stata 46/46 对拍) | DESIGN_DISCUSSION_V3.3.0 §6.2 |
| — | 多断点接入 `diagnose` 标签路径 | ✅ v3.5.1 (opt-in `breakpoint_mode='multiple'` + sup-F 确认 + 材料性 suspect) | v3.5.0 ADR-046 遗留 |
| — | 多断点路径 NaN 间隙守卫 | ✅ v3.5.2 (连续性描述键 + 边界跨缺失 → ES 降级 suspect, ADR-048) | v3.5.0 H7 / v3.5.1 H5 |
| — | sup-F 自相关稳健临界值 | ✅ v3.5.3 (AR(1) sieve bootstrap, opt-in; φ=0.5 size 50%→5.3%, ADR-049) | v3.5.2 H4 / RESEARCH_V3.5.2_NAN_GAP_GUARD §8 |
| — | 组合层容量 / 冲击成本压力测试 | ✅ 2026-11-17 (exQ1 ~90-100 亿 / 上限 200 亿; Q5 5-11 亿不可产品化; 已异构复审 PASS_WITH_FIXES) | 多头端研究 §7 落地缺口 + [复审审计](audit/2026-11-17-capacity-impact-stress-audit.md) |
| — | 数据新鲜度守卫 (开跑前断言字段满覆盖日 ≥ 样本末 − N 交易日, **默认 N=1**, 按字段可配; 原 −5 口径恰好放过 mv 5 日缺口, 以路线图 §5 P0-2 为准) | ✅ v3.6.0 GR-2 (`data_contract.check_data_contract` 默认 `max_lag` 按字段配: mv=1 / 日频=0; `scripts/contract_gate.py` 前置; v3.8.0 E0 默认化) | [数据缺口诊断](analysis/DATA_GAPS_DIAGNOSIS.md) §5 P1 / [路线图 P0-2](analysis/MULTIFACTOR_GOVERNANCE_ROADMAP.md) |
| — | mv 重新导出至行情末日 / barra+行业换源 (2023-06+) | [ ] **转 P-026**（P1，blocked：外部数据） | [数据缺口诊断](analysis/DATA_GAPS_DIAGNOSIS.md) §5 P0/P2 |
| — | 复合因子池扩展 (4 因子 → 更多因子 / ML 组合) 的容量与可实施性 | [ ] 可选 | [多头端研究 §11 因子范围](analysis/LONG_SIDE_PORTFOLIO_RESEARCH.md) |
| — | 面板 HAC 稳健估计 (Newey-West) | ✅ v3.4.12 (`estimate_with_errors`) | DESIGN_DISCUSSION_V3.3.0 §6.3 |
| — | 流式处理支持 (v3.0.0 T2) | ✅ **P-018**（done，v3.18.0；`streaming.py` + T018 13 passed；不变量 I14） | §3 T2.1-T2.5；P-011 裁决 2026-11-22 |
| — | `stock_return` 百分数契约口径（decimal `[-1,10]` vs percent） | ✅ v3.11.1（P-025：unit-aware，`%` → `[-100,1000]`；误告警 2,387,218 → 15 格） | [决策锚点](research/RESEARCH_TRADABILITY_DECISION_ANCHORS.md#L129) |
| — | 反向因果诊断（lead-lag / pre-trend / PIT 审计，仅诊断） | ✅ **P-029**（done，2026-12-08 commit `5877094`，不升版本；[spec/p029-reverse-causality-diagnostics/](../spec/p029-reverse-causality-diagnostics/)） | [治理分析 §12.7 Wave 1](analysis/ENDOGENEITY_PREMIUM_GOVERNANCE_ANALYSIS.md#L545-L562) |
| — | IPCA / DML / 贝叶斯收缩研究分支 | ✅ **P-030**（done，2026-12-09；IPCA/贝叶斯收缩研究分支，DML 关闭、不接生产，不升版本 3.17.1；P-049 审计修复 done） | [治理分析 §12.7 Wave 2](analysis/ENDOGENEITY_PREMIUM_GOVERNANCE_ANALYSIS.md#L545-L562) |
| — | Claude 评审遗留 4.3/4.4/4.5（AET 死路径 / OOS NaN / 文档漂移） | ✅ **P-031**（done；全量回归 2286/36/0） | [REVIEW_V3.3.0_STRICT](private/REVIEW_V3.3.0_STRICT.md) §4.3-4.5 |
| — | Claude 评审遗留 3.1/3.2（decay 输入/符号/HAC；FM t 的 T_eff） | ✅ **P-032**（done，v3.11.4：Step 1-10 完成，CHECKLIST 53/53，全量 2316/36/0） | [REVIEW_V3.3.0_STRICT](private/REVIEW_V3.3.0_STRICT.md) §3.1-3.2 |
| — | Anderson-Rubin 后验检验 (中性化质量监控) | ✅ v3.2.0 (`enable_ar_check`, 默认关闭) | v3.2.0 Step 8；P-011 裁决：关闭 |

> 🗂 **Claude 评审遗留总索引**（[REVIEW_V3.3.0_STRICT.md](private/REVIEW_V3.3.0_STRICT.md)，2026-07-15；19 项 = 4 严重 + 7 中等 + 8 轻微；Appendix B 2026-07-22 源码复审确认）：**18/18 有处置，2026-12-16 残尾死代码清理完成**。
> - **P0（4/4）**：#1 DF τ → **P-036**（v3.11.7，MacKinnon 2010 响应面）；#2 断点 sup-F → `e6eddf1`（Andrews 1993 临界值）+ v3.4.13（短样本守卫）+ v3.5.3（ADR-049 bootstrap）；#3 Oster δ → `e6eddf1`（Oster 2019 Eq.5）；#4 Little MCAR → **P-036** + **P-043**（输入契约/N>80）。
> - **P1（7/7）**：#5 衰减显著性、#6 stable/suspect 阈值 → **P-032**（v3.11.4）+ **P-033**（v3.11.6）；#7 White 检验、#8 滚动窗口 → **P-037**（v3.17.1）；#9 E8 标准化 + Ferson-Schadt 署名 → **P-035**（v3.11.5）；#10 MNAR 标签 → `e6eddf1`（returns 相关判 MAR）；#11 软路由死代码 → **v3.4.0**（ADR-042，删 3 路由函数 + 5 配置字段）+ **2026-12-16 清理**（删 `_merge_transition_weights` / `ThresholdCalibrator`；`_ks_migration_significance` 保留 BH-FDR 测试）；#12 OOS 中性化 NaN → **P-031**（v3.11.3）。
> - **P2/轻微（§7 #13~#18 + Appendix B P2-1~P2-8）**：#13 运算符优先级 → `e6eddf1`；#14 AET 死路径 → **P-031**；#15 文档漂移 7 处 → **P-031**（3 处）+ v3.4.0/`e6eddf1`（运行期文档对齐；README/CHANGELOG/CODE_WIKI 旧版段保留历史快照）；#16 学术归属 + tox → **P-038**（7447516）+ **P-042a**（删 `volume_data`）；#17 `chow_max_stat` → `e6eddf1`；#18 VR z2 → **P-036**；Appendix B P2-7 `_manual_ljungbox` → **2026-12-16 清理**删除。

---

### v3.1.0 消融实验 (已有) — 保留历史参考

> **完成日期**: 2026-07-09

- [x] **P2-1**: Neutralizer/Imputer 未传 `enabled` 给 `super().__init__()` — PipelineStep 加 enabled 参数, 3 个 Adapter 透传
- [x] **P2-2**: bootstrap CI 仅对 IC 差，未对 Sharpe 差计算 — compare() 新增 Sharpe bootstrap CI + p_value_bootstrap_sharpe
- [x] **P2-3**: bootstrap p 值公式文字描述不一致 — circular_block_bootstrap docstring 加中心化公式 (Hall & Wilson 1991)
- [x] **P3-1**: `_processor_class is None` 未在测试中验证 — 新增 test_enabled_false_processor_class_is_none
- [x] **P3-2**: transformation ignores `enabled` 行为未验证 — 新增 test_transformation_enabled_ignored_in_processing

### 🟡 P1 — 源码 TODO

> **位置**: [modules/factor_decoupler/core/unified_decoupler.py:L264](file:///f:/Coding/factor_pipeline/modules/factor_decoupler/core/unified_decoupler.py#L264)
> **完成日期**: 2026-07-09

- [x] `method_selection='fingerprint'` 分支回退到 `ar1_median` — _select_method_by_fingerprint 用 5 维指纹 (ar1/half_life/skew/kurt/vol_cluster) 综合评分选择

### 🟢 P2 — Demo Jupyter Notebook

> **设计文档**: [docs/ANALYSIS_V3.0.0.md §9.2](docs/ANALYSIS_V3.0.0.md) (完整 10-cell 规格)
> **完成日期**: 2026-07-09

- [x] 阶段 1 MVP: 10-cell notebook — 指纹雷达图 / 分类决策树 / 分布直方图 / Spearman 排序 / IC 追溯 / W 热力图 / 迁移检测 / 输出对比 / 校验报告
- [x] Cell 11 消融实验贡献度: ablation_results.json 加载 + 水平条形图 (IC/Sharpe 双向), 13 tests

---

## §3. 远期规划

### v3.0.0 T2 — 流式处理支持

> **位置**: [DECISIONS.md:L1896](file:///f:/Coding/factor_pipeline/DECISIONS.md#L1896)
> **状态**: 📋 **已移交 P-018**（P3 远期；P-011 裁决 2026-11-22）——本清单保留为能力规格，不再作为待办追踪。5 sub-tasks: T2.1-T2.5, ~1500+ 行

- [ ] T2.1: `CachedDataLoader.iter_periods()` 生成器 (数据加载层流式化)
- [ ] T2.2: 6 Imputer + Neutralizer + EnhancedRankPreservingScaler + SmartAdaptiveWinsorizer `partial_fit()` (模块层流式)
- [ ] T2.3: RollingOrthogonalizerAdapter 流式激活 `hook.update(X_t)`
- [ ] T2.4: `FactorProcessingPipelineV2.transform_streaming(period_data)` 主入口
- [ ] T2.5: CUSUM 流式协同 (逐期 update)

> **难度评估**: 高 (全链路改造, 8+ 文件, 流式 vs 批量等价性测试)

---

### RESEARCH_NOTES 学术工程 (E1-E10)

> **规格文档**: [docs/EXECUTION_RESEARCH_NOTES.md](docs/EXECUTION_RESEARCH_NOTES.md) (~4000行)
> **预计耗时**: ~20h

#### Phase 1 — P1（可并行，~4h）

> **完成日期**: 2026-07-09

- [x] **R1 PowerCurveAnalyzer**: BH-FDR 检测力曲线对比 (Bonferroni/Holm/none), ≥10 测试
- [x] **R2 Romano-Wolf**: Stepdown 多重检验对比, ≥9 测试
- [x] **R3 White RC + Hansen SPA**: 数据窥探偏差防御, ≥12 测试

#### Phase 2 — P2（串行，~8h）

> **完成日期**: 2026-07-09

- [x] **R4 FingerprintPerformanceLogger** (依赖 T1 ✅): 21维指纹+6表现+3管道权重 DB 存储, ≥14 测试
- [x] **R5 AttributionAnalyzer** (依赖 R4): 三层归因 (L1指纹/L2方差/L3交互+BH-FDR), ≥11 测试
- [x] **R7 StateDataLoader + RegimeIdentifier**: 12个A股状态变量 + Markov 两状态, ≥15 测试
- [x] **R8 StateConditionedPerformanceMatrix** (依赖 R7): 因子×体制性能 + Ferson 双轨回归+HAC, ≥12 测试
- [x] **R9 ThreeChannelDecomposition** (依赖 R8): 四通道序列 + 5种发散模式, ≥12 测试

#### Phase 3 — P3（条件触发，~4h）

> **完成日期**: 2026-07-09

- [x] **R6 DriftAwareBandit** (依赖 R4+T3): 漂移感知 Contextual Bandit — BanditMCSandbox MC 验证沙箱, ≥11 测试
- [x] **R10 StatisticalDecisionBridge** (依赖 R8): 概率映射 + 在线凸优化 + Q2 soft-update, ≥15 测试

---

### 消融对照机制 v3.0.0 工程增强

> **规格文档**: [docs/EXECUTION_ABLATION_V3.0.0.md](docs/EXECUTION_ABLATION_V3.0.0.md) (2211行)
> **注意**: 源码和测试已完成，Tier 1+2+3 全部收尾 (Tier 3 见下)。

- [x] 消融 Tier 3 (5 项) — 已于 `afb6fea` (2026-07-09) 收尾: P2-1 enabled 透传 + P2-2 Sharpe bootstrap CI + P2-3 公式 docstring + P3-1/P3-2 测试补强 (原清单见 §2 v3.1.0 消融实验)

---

## §4. 发版文档同步清单

> **每次发版必须更新以下文件**，对照勾选防止遗漏。

| 文档 | 更新内容 | v3.4.0 发版 (v3.4.1/v3.4.2 见注) |
|------|---------|--------|
| [CHANGELOG.md](file:///f:/Coding/factor_pipeline/CHANGELOG.md) | 新版本条目 (根因/实测/兼容性/遗留) | ✅ |
| [CODE_WIKI.md](file:///f:/Coding/factor_pipeline/CODE_WIKI.md) | 版本号 + 架构/配置/模块表 (v3.4.0–v3.4.3) | ✅ 2026-11-13 同步收口 |
| [DECISIONS.md](file:///f:/Coding/factor_pipeline/DECISIONS.md) | ADR-042 + 占用表 + 路线图 | ✅ |
| [EXECUTION_V3.4.0_UNIFIED_ROUTING.md](EXECUTION_V3.4.0_UNIFIED_ROUTING.md) | 实施文档 v1.3 (含 §14 落库回填) | ✅ |
| [FACTOR_ROUTING_OVERENGINEERING_RESEARCH.md](analysis/FACTOR_ROUTING_OVERENGINEERING_RESEARCH.md) / [DESIGN](analysis/FACTOR_ROUTING_OVERENGINEERING_DESIGN.md) | 调研 v1.1 / 设计 v1.2 | ✅ |
| [CHECKLIST_V3.4.0_UNIFIED_ROUTING.md](audit/CHECKLIST_V3.4.0_UNIFIED_ROUTING.md) / [审计报告](audit/2026-11-10-code-quality-audit.md) | 验收 checklist v1.3 + 步骤 10 审计 PASS | ✅ |
| [V3.4.0_UNIFIED_ROUTING_EMPIRICAL_AB.md](analysis/V3.4.0_UNIFIED_ROUTING_EMPIRICAL_AB.md) | 真实数据 A/B 实证 (2 因子/2023) | ✅ |
| [README.md](file:///f:/Coding/factor_pipeline/README.md) | 版本信息 + 版本历史 | ✅ |
| [PROJECT_STATUS.md](file:///f:/Coding/factor_pipeline/docs/PROJECT_STATUS.md) / [DEV_PROGRESS.md](DEV_PROGRESS.md) | §1 路标 + §2 待办 + §5 执行记录 / 模块矩阵标签 | ✅ |

> **v3.4.1 (2026-11-11) 同步**: CHANGELOG / DECISIONS (ADR-043) / ARCHITECTURE / DEV_PROGRESS / README / PROJECT_STATUS 已更新; CODE_WIKI 无公开 API 变更 (仅新增构造告警), 未改动。
>
> **v3.4.2 (2026-11-12) 同步**: CHANGELOG / DECISIONS (ADR-044) / 实施文档 v1.0 / ARCHITECTURE / DEV_PROGRESS / README / PROJECT_STATUS 已更新; CODE_WIKI 欠账已于 2026-11-13 收口补齐。
>
> **v3.4.3 (2026-11-12) 同步**: CHANGELOG / DECISIONS (ADR-045) / 调研 v1.1 / 设计 v1.1 / 实施 v1.1 / ARCHITECTURE / DEV_PROGRESS / README / PROJECT_STATUS 已更新; CODE_WIKI 已于 2026-11-13 同步收口 (v3.4.0–v3.4.3 全部变更)。
>
> **v3.4.4 (2026-11-13) 同步**: CHANGELOG / DECISIONS (ADR-045 实现补充) / 调研 v1.0 / 设计 v1.0 / 实施 v1.0 / 审计报告 / README / PROJECT_STATUS / CODE_WIKI 已更新; 版本锚点 6 处统一 3.4.4。
>
> **v3.4.9 (2026-11-16) 同步**: CHANGELOG / 调研 v1.0 / 设计 v1.0 (private) / 实施 v1.0 / CHECKLIST / CONSISTENCY_REVIEW / 审计报告 / PROJECT_STATUS / DEV_PROGRESS / CODE_WIKI 已更新; 版本锚点 6 处统一 3.4.9; DECISIONS 无新 ADR (沿用 ADR-036 归因前提)。
>
> **v3.4.13 (2026-11-16) 同步**: CHANGELOG / 实施 v1.0 (小任务裁剪, 调研+设计内联) / 审计报告 / PROJECT_STATUS / DEV_PROGRESS / CODE_WIKI 已更新; 版本锚点 6 处统一 3.4.13; DECISIONS 无新 ADR (缺陷修复); README 当次未追加 (欠账见下)。
>
> **v3.5.0 (2026-11-16) 同步**: CHANGELOG / DECISIONS (ADR-046) / 调研 / 设计 / 实施 / CHECKLIST / 一致性 review / 审计 / PROJECT_STATUS / DEV_PROGRESS / CODE_WIKI 已更新; 版本锚点 6 处统一 3.5.0; README 仍欠账。
>
> **v3.5.1 (2026-11-17) 同步**: CHANGELOG / DECISIONS (ADR-047) / 调研 / 设计 / 实施 / 审计 (含 Phase 8 异构复审) / PROJECT_STATUS / DEV_PROGRESS / CODE_WIKI / **README (含 v3.4.5–v3.5.1 追溯补齐)** / **README.en.md (版本块)** / **ARCHITECTURE (v1.1)** 已更新; 版本锚点 6 处统一 3.5.1; §3 消融 Tier 3 陈旧项已按 `afb6fea` 勾销。
>
> **v3.5.2 (2026-11-17) 同步**: CHANGELOG / DECISIONS (ADR-048) / 调研 / 设计 (private) / 实施 / 审计 / PROJECT_STATUS / DEV_PROGRESS / CODE_WIKI / README / README.en.md / ARCHITECTURE 已更新; 版本锚点 6 处统一 3.5.2; 小任务裁剪 (调研+设计保留轻量版)。
>
> **v3.5.3 (2026-11-17) 同步**: CHANGELOG / DECISIONS (ADR-049) / 调研 / 设计 (private) / 实施 / 审计 / PROJECT_STATUS / DEV_PROGRESS / CODE_WIKI / README / README.en.md / ARCHITECTURE 已更新; 版本锚点 6 处统一 3.5.3; 小任务裁剪 (调研+设计保留轻量版)。
>
> **v3.5.3 (2026-11-17) 异构复审**: 5 视角 × 8 探针 → **PASS_WITH_FIXES** (H1-H8, 0 P0/P1, 实现零改动)。H8 修正 CHANGELOG β_t 表因子名誊写 (turnover/reversal_1m/size → momentum/reversal_1w/amihud); H3/H4 补披露 (趋势误设 100% 拒绝 / 近单位根临界值发散 / φ̂ 偏差); H7 澄清 `critical_method` 配置方法语义; H1/H2/P7 确认实现口径复现与默认路径零变更。同步: 审计 Phase 9 / RESEARCH §3.4+§4.6 / EXECUTION §3.2+§8 / CHANGELOG 局限 / CODE_WIKI / ADR-049。
>
> **v3.7.0 (2026-11-18) 同步**: CHANGELOG / DECISIONS (ADR-055~058) / 设计 v1.2 (private) / 实施 v1.2 / CHECKLIST v1.0 (步骤 9 回填) / 一致性 review v1.0 / PROJECT_STATUS / README 已更新; 版本锚点 6 处统一 3.7.0; 缓存代际保持 `v2.3.0-cache`; README.en.md 未改动 (其版本块为 v3.5.1 时期, 本批范围仅 README.md); CODE_WIKI 待批次收口后补记新模块。

---

## §5. 执行历史

> **全量回归基线 (2026-11-18, v3.7.0 含复审修正)**: 全仓 `pytest` → **1929 passed / 15 skipped / 0 failed** (exit 0)。
> 基线演进: v3.4.13 = 1760 / v3.5.0 = 1768 (+8) / v3.5.1 = 1777 (+9) / v3.5.2 = 1786 (+9) / v3.5.3 = 1797 (+11) / v3.6.0 = 1866 (+69) / v3.7.0 = 1929 (+63, 含异构复审修正 3 例), 均 0 新增失败。
> 外部数据测试默认跳过: `tests/test_backtest/test_p0_duckdb_pivot.py` 需 `RUN_DUCKDB_INTEGRATION=1` 且 DB 非空; `tests/verify_integration_real_data.py` 为手动运行脚本, 不参与收集。

| 日期 | Commit | 内容 |
|------|--------|------|
| 2026-11-17 | 5341514 | feat(v3.5.2): 多断点路径 NaN 间隙守卫 (ADR-048); 全量 1786 passed |
| 2026-11-17 | 35790e8 | feat(v3.5.1): 多断点接入 diagnose 标签路径 (ADR-047) + 异构复审修正; 全量 1777 passed |
| 2026-11-16 | 23e0f33 | feat(v3.5.0): 多断点支持 Bai-Perron + Stata 46/46 对拍 (ADR-046); 全量 1768 passed |
| 2026-11-16 | 7f3b3d4 | fix(v3.4.9): L1/L2 消融臂 trivial 口径清扫 (`L2_unified` / `L1_orthogonalizer_off` 退出 BH 分母 + module_enabled 合并覆盖) |
| 2026-11-13 | 26fb5e4 | feat(v3.4.4): AblationRunner decoupler 消融臂 (dynamic_ab 内 AR 开/关) + 全量 1705 passed |
| 2026-11-13 | 0e81ab0 | docs(wiki): 同步 v3.4.0-v3.4.3 架构与 API 变更 |
| 2026-11-12 | 853806c | test(v3.4.3): O2 复审 R-2 覆盖缺口补测 (12 例) |
| 2026-11-12 | fc6713d | fix(pipeline): v3.4.3 Dynamic 组件可分离性 (O2, ADR-045) |
| 2026-11-12 | ff5e4cf | test(regression): 建立 v3.4.2 全量回归基线 1667 passed / 15 skipped / 0 failed |
| 2026-11-12 | f532fd7 | feat(backtest): v3.4.2 断点监控调度器 BreakMonitorScheduler (ADR-044) |
| 2026-11-11 | e54658c | refactor(decoupler): v3.4.1 非生产路径解耦器弃用 (ADR-043) |
| 2026-11-10 | 1b5a144 | feat(pipeline): v3.4.0 统一横截面秩管道替代三路指纹路由 (ADR-042) |
| 2026-11-04 | 7c089f4 | fix(pipeline): v3.3.6 PL-05 Dynamic AR 因果三段式一步预测 (ADR-040) |
| 2026-11-04 | d04cdc1 | fix(pipeline): v3.3.5 PL-06 Mixed 缩尾逐日截面 3σ (ADR-039) |
| 2026-10-22 | 4794c6e | fix(pipeline): v3.3.4 PL-02 变换逐日截面 rank→正态 + 配置统一 |
| 2026-10-22 | 1718348 | fix(pipeline): v3.3.3 PL-01 去极值逐日横截面 + 缓存代际校验 |
| 2026-07-15 | bcf2cdc | docs(v3.3.0): architecture docs, ADR-028, changelog for Layer 3 FactorHealthDiagnoser |
| 2026-07-15 | ca7960c | feat(layer3): FactorHealthDiagnoser — LGMM premium + Bai-Perron breakpoint + multi-state diagnosis |
| 2026-07-15 | d135827 | feat(task5+6): 真实A股全量消融 + Pipeline中间数据日志 (4/4 tests) |
| 2026-07-15 | 5fb2516 | feat(task3+4): 跨市场验证 (4市场全dynamic一致性=0) + 12%迁就消除 (DF test + F-test) |
| 2026-07-15 | c40c8ec | feat(task2): 更多因子测试 — 10因子 StatisticalClassifier 分类验证 |
| 2026-07-15 | d28082a | feat(task1): P0 L2 Routing 消融修复 — 5 tests (TDD), 127/127 回归, 真实消融 L2 全部通过 |
| 2026-07-10 | add441b | feat(v3.2.0 Step 4+7): 消融重跑 + Hard Routing (StatisticalClassifier) |
| 2026-07-10 | 7e6bc08 | feat(v3.2.0 Step 3): Imputer ffill_ts 固定 (TDD) |
| 2026-07-10 | 480cb3d | feat(v3.2.0 Step 2): Transformer Shapiro-Wilk 形式检验 |
| 2026-07-10 | 38966db | feat(v3.2.0 Step 1): Winsorizer 1%/99% percentile (Bali 2016) (TDD) |
| 2026-07-10 | 2a4f181 | docs: 改进方案向量化审计 — 消除 for 循环 |
| 2026-07-10 | 85b4e45 | docs: 改进方案 — 9步执行顺序 + 代码级方案 |
| 2026-07-10 | 08264f2 | docs: 学术文献统计决策准则 — 5模块逐项分析 |
| 2026-07-09 | afb6fea | fix(v3.1.0): 消融 Tier 3 收尾 (5项) + unified_decoupler fingerprint 集成 |
| 2026-07-09 | b9066dc | docs: 文档残留学债修复 + 创建 PROJECT_STATUS.md 统一待办视图 |
| 2026-07-09 | 7993a93 | docs(v3.1.0): 项目文档同步 — CHANGELOG/DECISIONS/CODE_WIKI/README.en |
| 2026-07-09 | 6192edb | test(v3.1.0): audit P2+ 修复 — 22 非平凡测试 + 11 spec 反向对齐 |
| 2026-07-09 | 9ae1047 | feat(v3.1.0): RESEARCH_NOTES E1-E10 + V3.1.0 E1-E6 实施 + audit P0/P1 修复 |
| 2026-07-07 | 53f6cc0 | feat(v3.0.0 T3): CUSUM 在线漂移检测 + BH-FDR 共享模块 |
| 2026-07-04 | 218d166 | feat(v3.0.0 T1): 指纹维度扩展至 21 维 |
| 2026-07-04 | 92bf8ea | feat(v3.0.0 T4): KS 迁移检测 BH-FDR 替代 Bonferroni |
| 2026-07-04 | 0d23994 | feat(v2.6.0): 优化器与漂移检测增强 |
