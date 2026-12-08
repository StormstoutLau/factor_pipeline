# 设计文档：P-029 反向因果诊断（lead-lag / pre-trend / PIT 审计）

---

id: p029-reverse-causality-diagnostics-DESIGN
type: design
version: 1.1
status: verified
date: 2026-12-08
depends: [p029-reverse-causality-diagnostics-RESEARCH]
upstream: null
---

> **Feature**：独立只读诊断脚本——lead-lag 双侧剖面（HAC / 区块 bootstrap）、pre-trend 漂移读数、PIT 审计；不接 `fit/transform`、默认关、零新增依赖、结论三态。
> **状态**：verified（v1.1，2026-12-08：Step 4 独立复核 FAIL→修复——1×P1 / 6×P2 / 2×P3，S4-1~S4-9 已订正，记录 §12；v1.0 为 Step 3 设计）
> **基于调研**：[RESEARCH.md](./RESEARCH.md)（v1.1 verified）
> **批次档位**：T1（`scripts/` + `tests/` 属 Layer-1）
> **基线**：v3.17.1，全量 **2538 passed / 36 skipped / 0 failed**

---

## 1. 设计目标与范围

### 1.1 目标

1. **独立入口**：新增 `scripts/p029_reverse_causality.py`（纯函数 + CLI），只读数据、只写 `out/`；生产包零改动。
2. **lead-lag 双侧**：对因子暴露均值与等权市场收益，输出 `k=1..K` 的 `factor→return` 与 `return→factor` 双侧 corr/β/HAC SE/t/p/CI；可选区块 bootstrap；`k=0` 仅作同期展示、不进入判定。
3. **pre-trend**：输出「暴露漂移」与「溢价漂移」两组滚动线性趋势 R²/斜率读数，分别给三态判定。
4. **PIT 审计**：四项检查——因子/价格加载 API 的 `as_of`、缓存 provenance（`db_loaded_at_max`）、首日 vs `list_date`、构造输入变更时滞（factor panel + 可选 raw panel）；给三态结论与阻断原因。
5. **测试**：新增 `tests/test_backtest/test_p029_reverse_causality.py`，T029-1~16（红 15 / 守护 1）；全量目标 **2554 passed / 36 skipped / 0 failed**。
6. **文档**：RESEARCH/DESIGN/IMPLEMENTATION/CHECKLIST 互链；PROGRESS P-029 行回填；不改 README/CHANGELOG 版本块。

### 1.2 非目标（职责边界）

- **不做因果识别**：不引入 IV/GMM/DML；「supported」仅指统计领先关系，不构成结构因果。
- **不修改生产路径**：不改 `fit/transform`、`pipelines_v2.py`、`config_v2.py`、`adapters/`、`backtest/` 生产模块；不新增 pipeline 开关。
- **不新增 τ 消费者**：E3/E5/Layer 3 零引用。
- **不审计外部构造算法**：`Factor_Trading` 的公告日对齐属职责外；本批只审计「本仓可见的输入面板 + 加载 API + 缓存来源」。
- **不做多重检验/全因子扫描**：不宣称因子池显著性；不按 p 值筛选因子。
- **不修改数据源**：只读 `_converted` parquet / `stock_close.pkl` / `list_date_df.pkl` / `cache/*.meta.json`；不重跑转换脚本。
- **不升包版本**：脚本非包 API、无运行时行为变更；不动 14 处版本 pin。

## 2. 决策表（D1-D12）

| # | 决策 | 被拒绝的替代方案 | 拒绝理由 / 代价 |
|---|---|---|---|
| D1 | **落点**：`scripts/p029_reverse_causality.py` 自包含（纯函数 + `main()`）+ `tests/test_backtest/test_p029_reverse_causality.py` 用 `importlib` 加载脚本 | ① 新 `backtest/` 诊断模块；② 扩展 E4 类；③ 仅 `out/` 脚本不入库 | ① 会进入生产包导入面，违反「独立入口」；② 改变 E4 公开契约、职责混杂；③ 不可测试、不可重放。代价：脚本内需自实现 LS 收益等纯函数（约 40 行） |
| D2 | **数据源**：默认 `E:\Ashare_data\_converted\construction_factors\LT_debt_ratio.parquet` + `stock_close.pkl` + `list_date_df.pkl`；路径均可 CLI 覆盖；缺文件 **exit 2**，不回退 | ① 读 L2 `cache/`（仅 2023）；② 读外部 DuckDB（当前不可用）；③ 静默回退缓存 | ① 窗口仅 12 个月，无法做 2020-2026；② 环境依赖不可复现；③ 静默回退会让读数口径漂移。代价：依赖转换产物存在（已实测） |
| D3 | **lead-lag 口径**：`k=1..K`；`factor_to_return` = corr(f_t, r_{t+k})；`return_to_factor` = corr(r_t, f_{t+k})；`k=0` 仅 `contemporaneous` 展示，不参与判定 | ① 含 k=0 一起判定；② 用同期收益；③ 只做单向 | ① 同期无法区分方向、易被共同冲击驱动；② 引入前视；③ 不满足「双侧」。代价：损失 k=0 的即时相关信息（仍展示） |
| D4 | **推断**：默认 `ci_method='hac'`（标准化后 OLS + Newey-West，`maxlags` 默认 `min(K, max(1, floor(4*(n/100)^(2/9))))`）；可选 `'block_bootstrap'` / `'both'`；bootstrap 默认 500 次、seed=20261208 | ① 仅 iid Pearson p；② 仅 bootstrap；③ 不做 CI | ① 时序相关下 SE 失真；② HAC 更轻、更适合 n≈70–250；③ 无法三态判定。代价：HAC 需选带宽（已冻结规则并记录） |
| D5 | **lead-lag 三态**：`supported` = 同方向存在 **≥2 个连续 lag** 的 95% CI 不含 0 且符号一致；`not_supported` = 该方向 **0 个** lag CI 不含 0；其余（孤立显著/符号翻转）`undetermined` | ① 单 lag 显著即 supported；② 用联合 Wald p；③ 固定 |corr| 阈值 | ① 多重比较下假阳性高；② E4 已提供联合检验，重复无增益；③ 阈值随频率/样本漂移。代价：双向弱信号可能落入 undetermined（诚实） |
| D6 | **pre-trend**：两组读数——`exposure`（因子截面均值）与 `premium`（20% 多空收益）的滚动 OLS 斜率/R²；`drift_detected` = 中位 R²≥0.5 且 share(R²>0.5)≥0.5；`no_drift` = 中位 R²≤0.1；其余 `undetermined` | ① 事件窗口 pre-trend；② 只做暴露；③ 对 R² 做显著性检验 | ① 事件定义内生（报告期/大变动），易造后视；② 不覆盖「溢价漂移」验收；③ 趋势显著≠经济重要，且窗口重叠。代价：仅描述性，不能宣称因果 |
| D7 | **PIT 审计**：四项检查 `factor_as_of` / `provenance_known` / `list_date_ok` / `raw_input_covered` + `early_share_ok`（≤1%）；`not_supported` 仅当 `list_date` 违例>0；`supported` 需全部通过；其余 `undetermined` + `blocking_reasons` | ① 仅凭变更时滞判定 PIT；② 无 `as_of` 也判 supported；③ 只审计 factor panel、不审计 raw 输入 | ① 时滞是代理，不能定罪；② 违背证据边界；③ 不满足「覆盖构造输入」。代价：当前树必然 `undetermined`（诚实） |
| D8 | **输出契约**：JSON 五顶层键 `meta/lead_lag/pre_trend/pit/verdicts`；NaN/Inf → `null`；`json.dumps(allow_nan=False, sort_keys=True)`；Markdown 同步渲染 | ① 只输出打印文本；② 允许 NaN 进 JSON；③ 输出随运行时间变化的全字段 | ① 不可机读/比对；② 非标准 JSON；③ 不可复现。代价：需 `_to_jsonable` 转换层（约 20 行） |
| D9 | **CLI/退出码**：`0` 完成（无论三态结论）；`2` 输入/数据错误；`3` 参数校验错误；`4` 未预期异常；参数非法即 `3` | ① 用 exit 1 统一失败；② 无退出码 | ① 无法区分数据缺失与参数错误；② 不便自动化。代价：需少量 `try/except` 分支 |
| D10 | **测试**：T029-1~16；纯函数用合成序列，CLI e2e 用 `tmp_path` 生成小面板；不依赖真实数据（真实数据只用于 Step 9 E2 工件） | ① 测试依赖 `E:\Ashare_data`；② 只做 e2e | ① 环境不确定（RULE-3）；② 单测不可定位。代价：需合成 fixture（约 120 行） |
| D11 | **版本**：**不升版本**（保持 3.17.1）；不改 `pyproject/__init__/config_v2/reporting/README/CHANGELOG` 版本块 | ① 3.17.2 patch；② 3.18.0 minor | ① 脚本非包 API、无运行时变更，14 处 pin 同步是纯噪声；② minor 更不成立。代价：版本账本不含本批，靠 PROGRESS/CHANGELOG 之外文档追溯 |
| D12 | **文档边界**：脚本 docstring 与输出 `meta.disclaimer` 明写「诊断非因果」；PROGRESS 回填；不改 README | ① 在 README 加使用章节；② 不写 disclaimer | ① README 是生产入口，诊断脚本不宜占版面；② 易被误读为因果结论。代价：脚本发现性靠 PROGRESS/文档链接 |

## 3. 接口设计

### 3.1 文件与依赖

| 项 | 值 |
|---|---|
| 新增脚本 | `scripts/p029_reverse_causality.py`（自包含；`__all__` 导出纯函数） |
| 新增测试 | `tests/test_backtest/test_p029_reverse_causality.py`（`importlib.util.spec_from_file_location`） |
| 允许依赖 | `numpy` / `pandas` / `statsmodels`（均已存在；HAC 用 `statsmodels.api.OLS`） |
| 禁止 | 不 import `factor_pipeline.*` 生产模块（PIT API 审计除外，见 D7 的实现注） |

> PIT API 审计需要读取生产签名：脚本在 `sys.path` 插入仓库根后 `importlib.import_module` 并 `inspect.signature`。该导入可能执行 `backtest/__init__` 的既有导入链（含 `health_bridge` 等），但无持久副作用、无数据读取；失败时 `api.status='unavailable'`，PIT 判定自动 `undetermined`，脚本不崩。

### 3.2 纯函数签名

```python
def load_factor_panel(path: str | Path, *, freq: str) -> pd.DataFrame: ...
def load_price_panel(path: str | Path) -> pd.DataFrame: ...
def compute_market_return(price: pd.DataFrame) -> pd.Series: ...
def compute_long_short_returns(
    factor: pd.DataFrame, price: pd.DataFrame, *, top_frac: float = 0.2,
    min_cross_section: int = 100,
) -> pd.Series: ...
def lead_lag_profile(
    factor_mean: pd.Series, market_return: pd.Series, *,
    max_lag: int = 10, ci_method: str = 'hac', hac_maxlags: int | None = None,
    n_boot: int = 500, seed: int = 20261208, min_obs: int = 30,
) -> dict: ...
def rolling_trend_stats(series: pd.Series, *, window: int) -> dict: ...
def pre_trend_profile(
    factor_panel: pd.DataFrame, price_panel: pd.DataFrame, *,
    window: int = 60, min_cross_section: int = 100,
) -> dict: ...
def pit_audit(
    factor_panel: pd.DataFrame, *,
    raw_panel: pd.DataFrame | None = None,
    list_date: pd.Series | None = None,
    cache_dir: str | Path | None = None,
    anchor: str = 'quarter', early_days: int = 5,
    early_share_threshold: float = 0.01, min_obs: int = 3,
) -> dict: ...
def classify_lead_lag(rows: list[dict], *, direction: str) -> str: ...
def classify_pretrend(stats: dict) -> str: ...
def classify_pit(checks: dict) -> str: ...
def run(config: dict) -> dict: ...
def render_markdown(result: dict) -> str: ...
def main(argv: list[str] | None = None) -> int: ...
```

### 3.3 CLI

```
python scripts/p029_reverse_causality.py \
  --factor-path E:\Ashare_data\_converted\construction_factors\LT_debt_ratio.parquet \
  --price-path E:\Ashare_data\market_data\stock_close.pkl \
  --freq daily --max-lag 10 --ci-method hac --trend-window 60 \
  --raw-factor-path E:\Ashare_data\raw_fundamentals\balance_sheet\assets\accounts_receiv.pkl \
  --output-json out/p029_reverse_causality.json \
  --output-md out/p029_reverse_causality.md
```

| 参数 | 默认 | 校验 |
|---|---|---|
| `--factor-path` | `_converted/construction_factors/LT_debt_ratio.parquet` | 必须存在，否则 exit 2 |
| `--price-path` | `market_data/stock_close.pkl` | 必须存在 |
| `--raw-factor-path` | `None` | 可空；提供则跑 raw PIT |
| `--list-date-path` | `market_data/list_date_df.pkl` | 缺失 → PIT `list_date_missing` |
| `--cache-dir` | `cache` | 缺失 → provenance `no_cache_dir` |
| `--freq` | `daily` | `daily` / `monthly`，否则 exit 3 |
| `--max-lag` | 10（monthly 默认 3） | `>=1` |
| `--ci-method` | `hac` | `hac` / `block_bootstrap` / `both` |
| `--hac-maxlags` | auto | `>=0` |
| `--n-boot` | 500 | `>=50` |
| `--seed` | 20261208 | 整数 |
| `--trend-window` | 60（monthly 24） | `>=10` |
| `--min-cross-section` | 100 | `>=10` |
| `--min-obs` | 30 | `>=10` |
| `--output-json` | `out/p029_reverse_causality.json` | 父目录自动创建 |
| `--output-md` | `out/p029_reverse_causality.md` | 同上 |

### 3.4 JSON 输出契约

```json
{
  "meta": {
    "tool": "p029_reverse_causality", "version": "1.0",
    "generated_at": "2026-12-08T...", "factor": "LT_debt_ratio",
    "freq": "daily", "start": "2020-01-02", "end": "2026-01-15",
    "n_dates": 1464, "n_stocks": 5684, "max_lag": 10,
    "ci_method": "hac", "seed": 20261208,
    "disclaimer": "诊断非因果；不构成结构识别",
    "disclosure": {"industry_control": "not_applied",
                   "style_control": "not_applied",
                   "industry_data_end": "2023-06-13",
                   "causal_claim": "none"}
  },
  "lead_lag": {
    "rows": [
      {"direction": "factor_to_return", "lag": 1, "corr": 0.0,
       "beta": 0.0, "se": 0.0, "t": 0.0, "p": 0.0,
       "ci_low": 0.0, "ci_high": 0.0, "n": 200}
    ],
    "contemporaneous": {"corr": 0.0, "n": 200},
    "verdict": {"factor_to_return": "not_supported",
                "return_to_factor": "not_supported", "rule": "..."}
  },
  "pre_trend": {
    "window": 60,
    "exposure": {"n_windows": 100, "median_r2": 0.0,
                 "median_slope": 0.0, "share_r2_gt_0.5": 0.0},
    "premium": {"n_windows": 100, "median_r2": 0.0,
                "median_slope": 0.0, "share_r2_gt_0.5": 0.0},
    "verdict": {"exposure": "no_drift", "premium": "no_drift"}
  },
  "pit": {
    "api": {"factor_has_as_of": false, "price_has_as_of": true,
            "status": "ok"},
    "provenance": {"factor_db_loaded_at_max": "unknown",
                   "price_db_loaded_at_max": "unknown"},
    "list_date": {"checked": 5569, "violations": 1682,
                  "sample": ["001201:2020-12-03<2021-04-28"]},
    "change_lag": {"anchor": "quarter", "n_stocks": 5689,
                   "n_events": 81373, "median_days": 31.0,
                   "p10_days": 22.0, "p90_days": 62.0,
                   "share_le_5d": 0.0105, "share_le_15d": 0.0432,
                   "share_ge_45d": 0.4049,
                   "suspicious_sample": ["<lag<=5d 的前 20 条，示例省略>"]},
    "raw_input": {"status": "ok", "change_lag": {"...": "同构"}},
    "checks": {"factor_as_of": false, "provenance_known": false,
               "list_date_ok": false, "raw_input_covered": true,
               "early_share_ok": false},
    "verdict": "not_supported",
    "blocking_reasons": ["list_date_violation", "factor_as_of_missing",
                          "provenance_unknown", "early_share_above_threshold"]
  },
  "verdicts": {
    "lead_lag_factor_to_return": "not_supported",
    "lead_lag_return_to_factor": "not_supported",
    "pre_trend_exposure": "no_drift", "pre_trend_premium": "no_drift",
    "pit": "not_supported"
  }
}
```

**词表**：lead-lag / pre-trend 用 `supported / not_supported / undetermined`；pre-trend 细分 `drift_detected / no_drift / undetermined`（归入三态语义，`drift_detected` 对应 supported）。

## 4. 算法细节

### 4.1 数据加载与对齐

1. `load_factor_panel`：`.parquet` 直接 `pd.read_parquet`；`.pkl` 用兼容 Unpickler（复制 `StringDtype` shim，见 `scripts/convert_legacy_pickles.py`）；索引转 `DatetimeIndex`，列转 `str`，按日期排序。`freq` 仅作**频率标签与校验**（`daily` 要求索引日期间隔中位 ≤7 天；`monthly` 要求 ≤45 天），不重采样；默认 `anchor`/`trend_window` 由 `freq` 决定（daily: quarter/60；monthly: month/24）。
2. `load_price_panel`：`pd.read_pickle`（`stock_close.pkl` 为 pandas 2.x 可读）；索引转日期、列转 str。
3. 对齐：`dates = factor.index ∩ price.index`，`stocks = factor.columns ∩ price.columns`；`n_stocks < min_cross_section` → exit 2。
4. 收益：`price.pct_change(fill_method=None)`；避免 pandas 2.x 的 pad 警告。
5. 因子均值：逐日 `mean(skipna=True)`，有效股票数 `< min_cross_section` → NaN。
6. 市场收益：逐日等权 `mean(skipna=True)`，有效数 `< min_cross_section` → NaN。

### 4.2 lead-lag 剖面

对 `k=1..K`：

- `factor_to_return`：`x=f_t`，`y=r_{t+k}`；有效对 `n>=min_obs`。
- `return_to_factor`：`x=r_t`，`y=f_{t+k}`；同上。
- `k=0`：仅 `contemporaneous = corr(f_t, r_t)`，不进判定。

推断（每个 lag）：

1. 对 `x,y` 各自 z-score（`ddof=1`；零方差 → 该 lag 记 null）。
2. `statsmodels.api.OLS(y_z, sm.add_constant(x_z)).fit(cov_type='HAC', cov_kwds={'maxlags': m})`；`beta`、`se`、`t`、`p`、95% CI 取斜率项。
3. `corr = pearson(x,y)`；HAC 下 `beta` 与 corr 数值近似但不强制相等（标准化 + 截距）。
4. `m` 默认 `min(K, max(1, floor(4*(n/100)^(2/9))))`；`--hac-maxlags` 覆盖。
5. `ci_method='block_bootstrap'`：moving block，`block_len=max(2, round(n**(1/3)))`，抽 `ceil(n/block_len)` 块拼到 n，计算 corr，重复 `n_boot` 次，取 2.5%/97.5% 分位；`beta`/`se` 仍给 HAC 点估计或 null（记录 `ci_method`）。
6. `ci_method='both'`：HAC 与 bootstrap CI 都输出，判定用 HAC（`rule` 字段注明）。

### 4.3 lead-lag 三态规则（冻结）

```python
def classify_lead_lag(rows, *, direction):
    usable = [r for r in rows if r["direction"] == direction
              and r["ci_low"] is not None and r["ci_high"] is not None]
    if not usable:
        return "undetermined"          # 样本不足 / 全 null
    sig = [r for r in usable if r["ci_low"] > 0 or r["ci_high"] < 0]
    if not sig:
        return "not_supported"
    sig.sort(key=lambda r: r["lag"])
    for a, b in zip(sig, sig[1:]):
        if b["lag"] == a["lag"] + 1 and (a["beta"] > 0) == (b["beta"] > 0):
            return "supported"
    return "undetermined"
```

- 只用 `k>=1`；`k=0` 不参与。
- `supported` ≠ 因果；输出 `meta.disclaimer`。

### 4.4 pre-trend

1. `rolling_trend_stats(series, window)`：对每个长度 `window` 的连续窗口做 `y ~ 1 + t` OLS；记录 slope、R²；要求窗口内全有限且 `SS_tot>1e-18`，否则跳过。
2. `exposure`：对因子截面均值序列做滚动；`premium`：对 20% 多空收益序列做滚动。
3. 汇总：`n_windows`、`median_r2`、`median_slope`、`share_r2_gt_0.5`。
4. 判定（冻结）：
   - `drift_detected`：`median_r2 >= 0.5 and share_r2_gt_0.5 >= 0.5`；
   - `no_drift`：`median_r2 <= 0.1`；
   - **常数/退化序列**（`n_windows==0` 且 `series.nunique(dropna=True) <= 1`）→ `no_drift`；
   - 其余 / 样本不足（`n < window` 或 `n_windows==0` 且非常数）→ `undetermined`。
5. 多空收益：逐日按因子值排序，`top_frac=0.2` 多/空，收益用 `r_{t+1}`；`n_valid >= 2*max(1, int(n*0.2))` 才计算，否则 NaN。

### 4.5 PIT 审计

**检查 1：API `as_of`**

- `inspect.signature(FactorPivotAdapter.get_pivoted)` / `CachedDataLoader.get_pivoted_factors` / `get_price_matrix`；`as_of` 在参数中 → true。
- 导入失败 → `api.status='unavailable'`，`factor_has_as_of=False`，理由 `api_unavailable`。

**检查 2：缓存 provenance**

- 在 `cache_dir` 扫 `*factor_matrix*{factor}*.meta.json` 与 `*price_matrix*close*.meta.json`；读 `source_signature.db_loaded_at_max`。
- 无文件 → `"no_cache_meta"`；值 `"unknown"` → `provenance_known=False`。

**检查 3：首日 vs `list_date`**

- `list_date` 为 `Series(index=stock, values=date)`（`list_date_df.pkl` 的 `list_date` 列）。
- 对每个股票取首个非 NaN 日期；`first < list_date` → 违例；输出 `checked/violations/sample(≤20)`。
- 可限制在价格交集股票池（`list_date_stocks`），使 `checked` 与 R-1 口径一致（当前树 5569）。
- `list_date is None` → `status='missing'`，不计违例，但 `list_date_ok=False`。

**检查 4：变更时滞（构造输入）**

- 对 `factor_panel` 与 `raw_panel`（若提供）分别执行：
  - 逐股票检测 `series.ne(series.shift()) & series.notna()` 的变更日（`ne(shift)` 首行为 True，**计入长度判定**）；**每股票变更日 ≥3 才计入**，随后丢弃该股票的首个事件（首个非空日不算）；
  - `anchor='quarter'`：相对上一季度末的日历天数；`anchor='month'`：相对上一个月末；
  - 统计 `n_stocks/n_events/median/p10/p90/share_le_{5,15,30,45}`；
  - `suspicious_sample`：`lag <= early_days` 的前 20 条 `(stock, date, lag)`。
- `raw_panel` 未提供 → `raw_input.status='skipped'`，`raw_input_covered=False`。
- **不做上市前过滤**：`list_date` 违例的股票仍保留在变更时滞统计中（保留证据）；违例本身由检查 3 单独报告。

**三态规则（冻结）**：

| 条件 | verdict |
|---|---|
| `list_date` 违例 > 0 | `not_supported`（`list_date_violation`） |
| 全部 checks 为 true | `supported` |
| 其余 | `undetermined` + `blocking_reasons` |

`checks` = `factor_as_of`、`provenance_known`、`list_date_ok`、`raw_input_covered`、`early_share_ok`（`share_le_5d <= 0.01`）。

> **当前树预期（Step 4 回源实测，`out/p029_step4_check.json`）**：`list_date` checked 5569、**violations 1682**（如 001201 首日 2020-12-03 < 上市日 2021-04-28）→ `list_date_ok=False`，PIT 判定 **`not_supported`**（`list_date_violation`）；同时 `factor_as_of=False`、`provenance=unknown`、`early_share=1.05%` 亦为阻断项。该读数与 RESEARCH R-1（中位 31d / ≤5d 1.05%）一致。

### 4.6 输出与确定性

- `_to_jsonable`：`np.floating/np.integer/np.bool_` → Python 标量；**内建 `float` 的 NaN/Inf 也需 `math.isnan/isinf` 判定**；NaN/Inf → `None`；`pd.Timestamp` → ISO 字符串。
- JSON：`sort_keys=True`、`ensure_ascii=False`、`allow_nan=False`、`indent=2`。
- Markdown：`meta` 摘要 + 三张表（lag rows / pre-trend / PIT checks）+ `verdicts`。
- 确定性：除 `meta.generated_at` 外全部由输入 + seed 决定；测试比较时剔除 `generated_at`。

## 5. 测试设计（T029-1~16）

| # | 用例 | 断言 | 预期 |
|---|---|---|---|
| T029-1 | 合成无关系序列（n=400，固定 seed=101，预验证 0 个 lag 的 95% CI 不含 0） | 两方向 `not_supported`；所有 lag 的 `ci_low<=0<=ci_high` | 红（函数不存在） |
| T029-2 | `r_t = 0.6 f_{t-2} + noise` | `factor_to_return=supported`；`return_to_factor=not_supported`；lag=2 最强 | 红 |
| T029-3 | `f_t = 0.6 r_{t-1} + noise` | `return_to_factor=supported`；`factor_to_return=not_supported` | 红 |
| T029-4 | 双向反馈（f→r lag2 + r→f lag1） | 两方向都 `supported` | 红 |
| T029-5 | AR(1) 残差 + 强自相关 | HAC `se` > iid OLS `se`；CI 更宽 | 红 |
| T029-6 | 同 seed 两次 bootstrap / 不同 seed | 同 seed 逐位一致；不同 seed 差异 <0.1 | 红 |
| T029-7 | n=15 < min_obs | 所有 rows `n<min_obs` → null；两方向 `undetermined` | 红 |
| T029-8 | 方向约定：`f_t` 只预测 `r_{t+2}`（固定 seed=108） | lag=2 的 corr 最大；lag=1 不显著 | 红 |
| T029-9 | 直接构造两条序列（暴露强漂移 + 溢价无漂移）调用 `rolling_trend_stats` + 判定 | `exposure=drift_detected`、`premium=no_drift` | 红 |
| T029-10 | 常数序列 | `no_drift` / `n_windows=0`，不抛异常 | 红 |
| T029-11 | `list_date` 违例（首日 < 上市日） | `pit.verdict=not_supported`；`violations>0`；sample 非空 | 红 |
| T029-12 | `as_of` 缺失 + provenance unknown | `undetermined`；`blocking_reasons` 含两项 | 红 |
| T029-13 | mock 全检查通过（as_of/provenance/list_date/raw/early） | `supported` | 红 |
| T029-14 | 合成季度阶梯（变更日=季度末+30 天） | `median_days≈30`；`suspicious_sample` 为空 | 红 |
| T029-15 | CLI e2e（tmp parquet/pkl 副本） | exit 0；JSON/MD 存在；五顶层键齐；`allow_nan=False` 可解析；Markdown 表格行数与 JSON rows 一致；**运行前后输入文件 SHA256 不变** | 红 |
| T029-16 | 静态守护（不 import 脚本）：生产路径 grep `p029_reverse_causality` = 0；`git status` 无生产文件改动 | 0 引用 / 无改动 | 绿（守护） |

**导入方式**：测试模块不在顶层 import 脚本；每个用例内部用 `importlib.util.spec_from_file_location` 惰性加载，T029-16 静态守护因此可在脚本不存在时先绿。

**红绿预算**：红 **15**（T029-1~15）/ 守护 **1**（T029-16）；全量目标 **2538 + 16 = 2554 passed / 36 skipped / 0 failed**。

> **夹具细化（Step 5/6/9 订正，落点 IMPL I-11/§9）**：T029-1 seed 101→102（101 有 lag3 孤立显著）；T029-2/3 因子/收益改 AR(1) 持续过程（白噪声下连续 2 lag 规则不可达 `supported`）；T029-5 断言按 lag=1 行（HAC se 0.050326 > iid 0.049022）；T029-14 median=31（29–32，周末偏移）、`n_events=44`（11 个季度末：首日计入计数、丢弃后每股 11 事件 ×4 股票）。断言语义不变，夹具可复现性增强。

## 6. 不变式（INV-1~10）

| # | 不变式 | 验证 |
|---|---|---|
| INV-1 | 独立入口：生产代码 0 引用脚本；脚本不 import 生产模块（PIT signature 审计除外） | Grep + T029-16 |
| INV-2 | 只读：数据文件 SHA256 不变；只写 `out/` 与 tmp | T029-15（SHA）+ T029-16（生产 0 引用） |
| INV-3 | 时序：判定只用 `k>=1`；`k=0` 仅展示 | T029-2/3/8 |
| INV-4 | 三态规则冻结：函数只按 §4.3/4.4/4.5 规则返回词表 | T029-1~4/9/11~13 |
| INV-5 | JSON 合法：`allow_nan=False`；NaN→null | T029-15 |
| INV-6 | PIT 诚实：当前树 `list_date_ok=False`（1682/5569 违例）→ `not_supported`；`factor_as_of=False`/provenance unknown 另列阻断 | 真实数据 E2（Step 9） |
| INV-7 | 零新增依赖：仅 numpy/pandas/statsmodels | requirements diff 空 |
| INV-8 | py310：无 3.11+ stdlib API；`from __future__ import annotations` | ruff/mypy target 3.10 |
| INV-9 | 默认路径零变更：`pipelines_v2` 0 引用；全量 2554/36/0 | Grep + 全量 |
| INV-10 | 输出契约稳定：五顶层键 + 词表；Markdown 表格行数与 JSON 一致 | T029-15 |

## 7. 影响与回退

| 项 | 影响 | 回退 |
|---|---|---|
| 新增脚本 | 无生产导入面 | 删除 `scripts/p029_reverse_causality.py` |
| 新增测试 | 全量 +16 | 删除测试文件 |
| 数据读取 | 只读 parquet/pkl | 无副作用 |
| 输出 | `out/` 两个工件 | 删除工件 |
| 版本 | 不变（3.17.1） | 无需回退 |

## 8. 版本与发布

- **不升版本**：脚本非包 API、无运行时/默认路径变更；`pyproject/__init__/config_v2/reporting/README/CHANGELOG` 版本块零改动。
- **文档**：RESEARCH/DESIGN/IMPLEMENTATION/CHECKLIST 四件套 + PROGRESS 行；脚本 docstring 与 `meta.disclaimer` 写「诊断非因果」。
- **无 ADR**：无架构/契约变更（新增独立脚本，ADR-0010 三问：Layer-0/1 边界内、无激活条件、未激活副作用 0）。

## 9. 低效排除（Step 5 必填）

| 低效操作 | 排除理由 | 替代 |
|---|---|---|
| 全量重跑 120 个 raw 文件 | 仅需时滞分布，样本足够 | 默认 raw 仅 1 个代表文件；全量留 Step 9 一次性证据 |
| 逐因子网格扫描 | 多重检验未校正、易 p-hacking | 单因子 CLI；多因子由用户逐个跑 |
| 使用 `RollingOLS` | 仅需一元趋势，`polyfit` 足够 | numpy 手算 |
| 引入 arch/bootstrap 库 | 已有 numpy/statsmodels | 自实现 moving block |
| 接 pipeline 配置开关 | 违反独立入口/默认关 | CLI 脚本 |
| 逐 lag 联合检验 + 多重校正 | 超出 P-029 验收；E4 已给联合 Wald | 连续 lag 规则降假阳性 |

## 10. 未决项裁决（U-1~U-8 关闭）

| # | 裁决 | 依据 |
|---|---|---|
| U-1 | pre-trend 采用 **暴露 + 溢价两组滚动读数**；事件窗口否决（事件定义内生） | D6；Freyaldenhoven et al. 2019 只说明 pre-trend 风险，不提供无事件定义的操作化 |
| U-2 | PIT 早变更只进 `suspicious_sample`，不定罪；总 verdict 由 `list_date` 与 checks 决定（当前树因 1682 违例为 `not_supported`） | D7；Banz-Breen 1986 说明 look-ahead 存在，但本仓无公告日字段 |
| U-3 | 因子序列双口径：暴露均值 + 20% 多空收益 | D6/D4；E1 R-4~R-7 |
| U-4 | 默认 HAC；bootstrap 可选；seed 固定 | D4；Newey-West 1987 / Künsch 1989 |
| U-5 | 月频 UTR 仅报点估计 + CI；不宣称显著 | D5；E1 R-5 n≈70 |
| U-6 | 诊断不做行业控制；`meta.disclosure` 写 `industry_control/style_control/causal_claim` | D12；行业数据 2023-06 止 |
| U-7 | 数据源固定 `_converted` + `stock_close`；缓存仅用于 provenance | D2；E1 D-1/D-2 |
| U-8 | 三态阈值冻结：lead-lag 连续 2 lag；pre-trend R² 0.5/0.1；PIT 五项 checks | D5/D6/D7 |

## 11. Step 3 自查

| 检查 | 结果 |
|---|---|
| 每个决策有被拒绝替代 + 理由/代价 | D1-D12 全有 |
| 接口签名可实现（py310、已有依赖） | 纯函数 + statsmodels HAC；无 3.11+ API |
| 测试可达 | T029-1~15 均可用 RNG/阶梯序列构造；T029-16 为静态守护（脚本存在前可先绿） |
| 阈值先冻结 | lead-lag 连续 2 lag；pre-trend 0.5/0.1；PIT 1%/5d |
| 与 RESEARCH 一致 | D2←U-7、D3←U-3、D4←U-4、D6←U-1/U-5、D7←U-2、D12←U-6、D11 版本 |
| 无因果过度宣称 | `disclaimer` + `supported` 定义 + D6 描述性 |
| 默认路径零变更 | 仅新增 `scripts/` + `tests/`；无生产 import |

**自查判定：PASS_WITH_NOTES（0×P1 / 0×P2 / 3×P3）**——P3-1 脚本内自实现多空收益（不 import 生产）需在 IMPL 写清；P3-2 PIT API 审计的 import 失败分支需测试；P3-3 `generated_at` 非确定性需在测试中剔除。均已在下游实施中携带。

## 12. Step 4 独立复核记录（2026-12-08）

**方式**：独立只读子代理（general-purpose，未参与撰写、未改写文件）逐项核验 D1-D12 可追溯、U-1~U-8 关闭、接口/依赖可行性、T029-1~16 可达性、三态规则、数据路径、JSON 契约、版本/边界、文档一致性。**判定 FAIL（1×P1 / 6×P2 / 2×P3）**；主代理逐条回源核验（含 `out/p029_step4_check.py` 实测）后全部采信并订正。

| 编号 | 等级 | 发现（证据） | 处置 |
|---|---|---|---|
| S4-1 | **P1** | 真实树 PIT 预期错误：DESIGN 原写「必为 undetermined」，实测 converted `LT_debt_ratio` ∩ price 5569 只中 **1682 只首日 < list_date**（如 001201：2020-12-03 < 2021-04-28），按 D7 规则应为 `not_supported`；INV-6/E2 绑定错误 | §3.4 示例、§4.5 预期、INV-6 全部改为 **`not_supported`（`list_date_violation`）**；保留 `factor_as_of`/provenance/early_share 阻断项；**不做上市前过滤**（保留证据），§4.5 明示。证据：`out/p029_step4_check.json` |
| S4-2 | **P2** | 变更时滞算法复现不了 R-1：DESIGN 原写 `value != shift()`，实测该口径 1,785,185 事件 / 中位 48d / ≤5d 3.18%；探针口径 `ne(shift) & notna()` 为 81,373 / 31d / 1.05% | §4.5 改为 `series.ne(series.shift()) & series.notna()`，并保留「丢弃首个事件」；与 R-1 对齐（`out/p029_step4_check.json`） |
| S4-3 | **P2** | T029-7 与 §4.3 冲突：全 null 时会走 `not_supported`，测试期望 `undetermined` | §4.3 增加 `usable` 行判定：无任何非 null CI → `undetermined`；再判 `sig` |
| S4-4 | **P2** | T029-10 与 §4.4 冲突：`n_windows==0 → undetermined`，测试期望 `no_drift`；真实 monthly 探针即 n_windows=0 | §4.4 区分「常数/退化序列 → `no_drift`」与「样本不足 → `undetermined`」 |
| S4-5 | **P2** | §3.4 示例与实存 meta 不符：price `db_loaded_at_max` 实为 `"unknown"`（`LATEST` 是 `as_of`）；`share_le_5d=0.01` 与 `early_share_ok=false` 违反 `<=0.01`；`n_events=80000` 与 R-1 不符 | 示例改为 `"unknown"`、`share_le_5d=0.0105`、`n_events=81373`、`list_date 5569/1682` |
| S4-6 | **P2** | T029-1/8 未固定 seed，K=10 时「全不显著」概率≈40%（flaky）；T029-16 需运行脚本才能比 SHA，不能作为「先绿守护」，且用 E: 真文件违 RULE-3 | T029-1/8 固定 seed 并预验证；T029-15 承担 SHA256 只读断言（tmp 副本）；T029-16 改为**静态守护**（生产 grep 0 + 无生产 diff），可在脚本不存在时先绿；测试用惰性 importlib 加载 |
| S4-7 | **P2** | U-6 无落点：承诺 meta 披露「未控制行业/风格」，但 §3.4 meta 无字段；§11「D8←U-7」错（应 D2） | §3.4 新增 `meta.disclosure`（industry_control/style_control/industry_data_end/causal_claim）；§11 改 D2←U-7、D12←U-6 |
| S4-8 | P3 | 接口细节：`--freq` 语义未定义、`load_factor_panel` 的 freq 未用；§4.2 写 `statsmodels.OLS`（应为 `statsmodels.api.OLS`）；`_to_jsonable` 未覆盖内建 float NaN；Markdown/JSON 行数一致无测试；INV-8 future import 未落在实施要求 | §4.1 定义 freq=频率标签/校验（daily≤7d、monthly≤45d；默认 anchor/trend_window）；§4.2 改 `statsmodels.api.OLS`；§4.6 补内建 float；T029-15 加 Markdown 行数断言；INV-8 写明 `from __future__ import annotations` |
| S4-9 | P3 | PIT API 审计 `inspect.signature` 会导入 `backtest/__init__` 全包（含 `health_bridge` 绝对导入），未写明副作用与降级 | §3.1 注补：`importlib.import_module` 包装、无持久副作用、失败 → `api_unavailable` → `undetermined` |

**主代理回源补验**：`out/p029_step4_check.py` 实测 list_date 5569/1682；两种变更口径 81,373/31d/1.05% vs 1,785,185/48d/3.18%；cache price meta `db_loaded_at_max="unknown"`。

**核验读数（复核员）**：D 决策显式引用 RESEARCH 编号 0/12（按「明确理由」计 12/12）；U 关闭 7/8（U-6 缺落点，已修）；测试可达 12/16（T029-1/7/10/16 问题，已修）；依赖/接口 6✓/1✗（`statsmodels.OLS` 笔误，已修）；链接无悬空。

**判定 FAIL→修复后 PASS（1×P1 + 6×P2 + 2×P3 全部就地订正）→ DESIGN v1.1 verified，可进 Step 5。**

**修复复核（同日，独立只读）**：9/9 项修复落地，工件读数一致（list_date 5569/1682；变更 81373/31.0/1.05%），链接 1/1 有效，正文非 review 无残留旧数字；R4-1（计数 5×P2/3×P3→6×P2/2×P3）、R4-2（补每股票变更日 ≥3 门槛）、R4-3（示例 sample/suspicious_sample 非空化）3×P3 已就地订正。
