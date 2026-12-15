# -*- coding: utf-8 -*-
"""
ABLATION E2: AblationRunner 核心引擎 (v3.0.0)

实现消融实验框架, 包含:
1. Ledoit-Wolf (2008) HAC Sharpe 差检验 (手工实现, 唯一主路径)
2. Circular Block Bootstrap (Politis & Romano 1992)
3. ρ_step 排序保持性 (Spearman 秩相关)
4. AblationConfig / AblationResult / AblationComparison dataclass
5. AblationRunner: 单次/批量消融实验 + 显著性比较 + BH-FDR 校正

学术依据:
- Ledoit, O. & Wolf, M. (2008). "Robust performance hypothesis testing
  with the Sharpe ratio." J. Empirical Finance 15(5):850-859.
- Politis, D. & Romano, J. (1992). "A Circular Block Resampling Procedure
  for Stationary Data." In Exploring the Limits of Bootstrap, 263-270.
- Benjamini, Y. & Hochberg, Y. (1995). "Controlling the False Discovery
  Rate." JRSS-B 57(1):289-300.

架构: 事后诊断/评估工具, 不侵入 fit/transform 循环.
复用: factor_metrics.py (IC/ICIR/Sharpe) + multiple_testing.py (BH-FDR)
"""

import copy
import time
import logging
import numpy as np
import pandas as pd
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple, Any

from scipy import stats as sp_stats
from scipy.stats import spearmanr

# 复用共享模块
from .multiple_testing import apply_bh_fdr
from . import factor_metrics

logger = logging.getLogger(__name__)


# =============================================================================
# E2-T1: Ledoit-Wolf (2008) HAC 标准误 — Sharpe 差检验 (手工实现, 唯一主路径)
# =============================================================================

def ledoit_wolf_hac_test(
    returns_a: np.ndarray,
    returns_b: np.ndarray,
) -> Tuple[float, float]:
    """Ledoit-Wolf (2008) HAC 检验: H0: SR_a = SR_b

    手工实现 Sharpe 差检验, 基于 delta method + Newey-West HAC.
    这是 Sharpe 差检验的唯一主路径.

    Args:
        returns_a: 策略 a 的收益序列 (T,)
        returns_b: 策略 b 的收益序列 (T,)

    Returns:
        (t_stat, p_value): HAC t 统计量 + 双侧 p 值

    缺失值口径 (v3.4.10):
        两条序列按**成对联合**掩码丢弃 NaN/±Inf (等价于 Datta & Du 2012
        的 Equal Spacing 估计量), 带宽与归一化均基于清洗后样本; 有效配对
        < 3 时返回 (0.0, 1.0) = 无证据. 注意: 删除缺失会压缩时间轴,
        缺失点之后的滞后对应关系会前移; 缺失比例很低时可忽略.

    Reference:
        Ledoit, O. & Wolf, M. (2008). "Robust performance hypothesis testing
        with the Sharpe ratio." J. Empirical Finance 15(5):850-859.
        Datta, D. D. & Du, W. (2012). "Nonparametric HAC Estimation for Time
        Series Data with Missing Observations." IFDP 2012(1060):1-48.
        DOI: 10.17016/ifdp.2012.1060
    """
    returns_a = np.asarray(returns_a, dtype=float)
    returns_b = np.asarray(returns_b, dtype=float)

    # 对齐长度
    T = min(len(returns_a), len(returns_b))
    returns_a = returns_a[:T]
    returns_b = returns_b[:T]

    # v3.4.10: 成对 complete-case — 联合丢弃非有限值 (NaN/±Inf).
    # 不能逐序列独立删除: Cov(SR_a, SR_b) 的交叉矩条件要求同一时刻配对.
    # 口径等价于 Datta & Du (2012) 的 Equal Spacing 估计量.
    finite_mask = np.isfinite(returns_a) & np.isfinite(returns_b)
    n_valid = int(finite_mask.sum())
    if n_valid < T:
        logger.debug(
            "ledoit_wolf_hac_test: 丢弃 %d 个非有限配对 (原始 T=%d, 有效 n=%d)",
            T - n_valid, T, n_valid,
        )
    if n_valid < 3:
        return 0.0, 1.0
    returns_a = returns_a[finite_mask]
    returns_b = returns_b[finite_mask]
    T = n_valid  # 带宽与归一化均基于清洗后样本

    # Newey-West 自动带宽
    q = max(1, int(4 * (T / 100) ** (2 / 9)))

    def _sr_gradient_and_cov(r: np.ndarray):
        """计算 SR 梯度 + HAC 协方差矩阵 + SR 值"""
        mu = np.mean(r)
        sigma = np.std(r, ddof=1)
        if sigma < 1e-12:
            return np.array([0.0, 0.0]), np.zeros((2, 2)), 0.0

        # 矩条件 h_t = (r_t - mu, (r_t - mu)^2 - sigma^2)
        h = np.column_stack([
            r - mu,
            (r - mu) ** 2 - sigma ** 2,
        ])  # shape (T, 2)

        # Newey-West HAC 协方差 (Bartlett 核)
        S = h.T @ h / T
        for ell in range(1, q + 1):
            omega = 1 - ell / (q + 1)
            cross = h[ell:].T @ h[:-ell] / T
            S += omega * (cross + cross.T)

        # SR 梯度 (对 (μ, σ²) 参数化)
        # ∂SR/∂μ = 1/σ;  ∂SR/∂σ² = -μ/(2σ³)
        grad = np.array([1.0 / sigma, -mu / (2.0 * sigma ** 3)])

        sr = mu / sigma
        return grad, S, sr

    grad_a, S_a, sr_a = _sr_gradient_and_cov(returns_a)
    grad_b, S_b, sr_b = _sr_gradient_and_cov(returns_b)

    # 协方差 Cov(SR_a, SR_b) = grad_a^T S_ab grad_b
    mu_a, mu_b = np.mean(returns_a), np.mean(returns_b)
    sig_a, sig_b = np.std(returns_a, ddof=1), np.std(returns_b, ddof=1)

    if sig_a < 1e-12 or sig_b < 1e-12:
        return 0.0, 1.0

    h_a = np.column_stack([returns_a - mu_a, (returns_a - mu_a) ** 2 - sig_a ** 2])
    h_b = np.column_stack([returns_b - mu_b, (returns_b - mu_b) ** 2 - sig_b ** 2])

    S_ab = h_a.T @ h_b / T
    for ell in range(1, q + 1):
        omega = 1 - ell / (q + 1)
        S_ab += omega * (
            h_a[ell:].T @ h_b[:-ell] / T
            + h_a[:-ell].T @ h_b[ell:] / T
        )

    # Delta method: Var(SR_hat) = (1/T) * ∇g^T S ∇g
    # (G = -I 对 just-identified GMM, Var(θ_hat) = (1/T) S)
    cov_sr = grad_a @ S_ab @ grad_b / T
    var_a = grad_a @ S_a @ grad_a / T
    var_b = grad_b @ S_b @ grad_b / T

    var_delta = var_a + var_b - 2 * cov_sr
    if var_delta < 1e-15:
        return 0.0, 1.0

    delta_sr = sr_a - sr_b
    t_stat = delta_sr / np.sqrt(var_delta)
    p_value = 2 * (1 - sp_stats.norm.cdf(abs(t_stat)))  # 双侧

    return float(t_stat), float(p_value)


def mean_diff_hac_statsmodels(
    returns_a: np.ndarray,
    returns_b: np.ndarray,
    maxlags: Optional[int] = None,
) -> Tuple[float, float]:
    """均值差 HAC 参考检验: H0: E[r_a - r_b] = 0  (Δμ, 非 ΔSR)

    重要: 此函数检验均值差 Δμ, 不是 Ledoit-Wolf (2008) 的 Sharpe 差 ΔSR.
    Sharpe 差检验必须用 ledoit_wolf_hac_test (手工实现), 两者不可互换.
    statsmodels 路径仅作为均值差参考检验 (reference test).

    Args:
        returns_a: 策略 a 的收益序列 (T,)
        returns_b: 策略 b 的收益序列 (T,)
        maxlags: HAC 最大滞后阶数 (None = 自动)

    Returns:
        (t_stat, p_value): 均值差 HAC t 统计量 + p 值
    """
    from statsmodels.regression.linear_model import OLS

    returns_a = np.asarray(returns_a, dtype=float)
    returns_b = np.asarray(returns_b, dtype=float)
    T = min(len(returns_a), len(returns_b))
    returns_a = returns_a[:T]
    returns_b = returns_b[:T]

    # v3.4.11: 成对 complete-case, 与 ledoit_wolf_hac_test 同口径.
    finite_mask = np.isfinite(returns_a) & np.isfinite(returns_b)
    n_valid = int(finite_mask.sum())
    if n_valid < 3:
        return 0.0, 1.0
    returns_a = returns_a[finite_mask]
    returns_b = returns_b[finite_mask]
    T = n_valid

    if maxlags is None:
        maxlags = max(1, int(4 * (T / 100) ** (2 / 9)))

    diff = returns_a - returns_b
    X = np.ones((T, 1))  # 仅截距
    model = OLS(diff, X).fit(cov_type='HAC', cov_kwds={'maxlags': maxlags})
    t_stat = model.tvalues[0]
    p_value = model.pvalues[0]
    return float(t_stat), float(p_value)


# =============================================================================
# E2-T2: Circular Block Bootstrap (Politis & Romano 1992)
# =============================================================================

def circular_block_bootstrap(
    series_a: np.ndarray,
    series_b: np.ndarray,
    statistic: str = 'mean',
    n_bootstrap: int = 1000,
    block_size: Optional[int] = None,
    seed: Optional[int] = None,
) -> Tuple[float, np.ndarray]:
    """Circular block bootstrap for Δstat(a) - Δstat(b) (Politis & Romano 1992)

    固定块长 circular block bootstrap, 保留时序依赖.
    块大小默认 max(1, int(T**(1/3))) (简化版 Politis & White 2004).

    双侧 p 值 (中心化版本, Hall & Wilson 1991):
        p = fraction(|Δ* - mean(Δ*)| ≥ |Δ_obs|)
    其中 Δ* 为 bootstrap 重采样差值分布, Δ_obs 为观测差值.
    中心化版本比 naive p = fraction(|Δ*| ≥ |Δ_obs|) 更稳健:
    bootstrap 分布中心可能偏离 0, 中心化消除此偏倚.

    Args:
        series_a: 策略 a 的 IC/收益序列 (T,)
        series_b: 策略 b 的 IC/收益序列 (T,)
        statistic: 'mean' (ΔIC) 或 'sharpe' (ΔSharpe)
        n_bootstrap: bootstrap 次数 (默认 1000)
        block_size: 块大小 (None = auto, T^(1/3))
        seed: 随机种子 (None = 不固定)

    Returns:
        (p_value, bootstrap_stats): 双侧 p 值 + bootstrap 差值数组
    """
    series_a = np.asarray(series_a, dtype=float)
    series_b = np.asarray(series_b, dtype=float)
    T = min(len(series_a), len(series_b))
    series_a = series_a[:T]
    series_b = series_b[:T]

    if block_size is None:
        block_size = max(1, int(T ** (1 / 3)))

    rng = np.random.default_rng(seed)

    def _stat(s: np.ndarray) -> float:
        s_clean = s[~np.isnan(s)]
        if len(s_clean) < 3:
            return np.nan
        if statistic == 'sharpe':
            std = np.std(s_clean, ddof=1)
            return np.mean(s_clean) / std if std > 1e-12 else 0.0
        return np.mean(s_clean)

    # 观测差值
    delta_obs = _stat(series_a) - _stat(series_b)

    # Circular block bootstrap
    n_blocks = int(np.ceil(T / block_size))
    deltas_boot = np.empty(n_bootstrap)
    deltas_boot.fill(np.nan)

    for b in range(n_bootstrap):
        # 随机起始点, 环形采样
        starts = rng.integers(0, T, size=n_blocks)
        idx = np.concatenate([
            (np.arange(block_size) + s) % T for s in starts
        ])[:T]

        boot_a = series_a[idx]
        boot_b = series_b[idx]
        deltas_boot[b] = _stat(boot_a) - _stat(boot_b)

    # 过滤 NaN
    valid_mask = ~np.isnan(deltas_boot)
    deltas_boot = deltas_boot[valid_mask]

    if len(deltas_boot) < 10:
        return 1.0, deltas_boot

    # p 值: fraction(|delta_boot - mean(delta_boot)| >= |delta_obs|)
    p_value = float(np.mean(
        np.abs(deltas_boot - np.mean(deltas_boot)) >= np.abs(delta_obs)
    ))

    return p_value, deltas_boot


# =============================================================================
# E2-T3: ρ_step 排序保持性 (Spearman 秩相关)
# =============================================================================

def compute_rho_step(
    factor_before: pd.DataFrame,
    factor_after: pd.DataFrame,
) -> float:
    """计算单步骤的排序保持性 ρ_step（P-051：逐日截面口径）

    对每个日期（index 的一行）计算股票间的 Spearman 秩相关，再对有效日期取均值。

    Args:
        factor_before: 步骤前的因子面板 (dates × stocks)
        factor_after: 步骤后的因子面板 (dates × stocks)

    Returns:
        ρ_step: 逐日截面 Spearman 的时间平均 [-1, 1]；无有效日期 → NaN
    """
    # 对齐
    common = factor_before.index.intersection(factor_after.index)
    cols = factor_before.columns.intersection(factor_after.columns)
    fb = factor_before.loc[common, cols]
    fa = factor_after.loc[common, cols]

    rhos = []
    for dt in fb.index:
        b = fb.loc[dt].dropna()
        if b.empty:
            continue
        a = fa.loc[dt].reindex(b.index).dropna()
        common_idx = b.index.intersection(a.index)
        if len(common_idx) < 3:
            continue
        rho, _ = spearmanr(b.loc[common_idx].to_numpy(),
                           a.loc[common_idx].to_numpy())
        if not np.isnan(rho):
            rhos.append(rho)

    return float(np.mean(rhos)) if rhos else float('nan')


# =============================================================================
# E2-T4: Dataclass 定义
# =============================================================================

@dataclass
class AblationConfig:
    """消融实验配置 — 定义一次消融实验的全部开关"""

    # ── 标识 ──
    name: str = "baseline"
    layer: str = "baseline"             # 'L1' | 'L2' | 'L3' | 'L4' | 'baseline'

    # ── L1 组件开关 ──
    module_enabled: Optional[Dict[str, bool]] = None
    # None = 全启用; {'imputer': False, ...} = 指定关闭

    # ── L2 路由模式 ──
    routing_mode: str = 'full'          # v3.4.0 ADR-042: 'full'(默认) | 'unified' | 'dynamic'
    random_seed: Optional[int] = None   # v3.4.0: 字段保留 (无消费者), 避免破坏外部构造

    # ── L3 参数覆盖 ──
    # v3.4.7: 仅 cusum_k/cusum_h 有消费者 (诊断层); 其余字段保留但不再注入
    cusum_k: Optional[float] = None
    cusum_h: Optional[float] = None
    correction_method: Optional[str] = None    # 保留字段, 本版起无消费者 (属 compare 层)
    winsorize_ratio: Optional[float] = None    # 保留字段, 本版起无消费者 (归口 L4 outlier)
    ewma_halflife: Optional[int] = None        # 保留字段, 本版起无消费者 (度量层口径)
    ewma_alpha: Optional[float] = None         # 保留字段, 本版起无消费者 (与 halflife 共线)
    routing_threshold_scale: Optional[float] = None  # 保留字段, 无消费者 (ADR-042 已删路由)

    # ── L4 前置处理 OAT ──
    outlier_method: Optional[str] = None       # v3.4.7: 真实接线到 static_outlier_*
    scaler_method: Optional[str] = None        # 保留字段, 本版起无消费者
    missing_method: Optional[str] = None       # 仅 'drop' 有效 (关闭 imputer)
    neutralization: Optional[str] = None
    time_align: Optional[str] = None           # 保留字段, 本版起无消费者 (ADR-040)
    data_window: Optional[Tuple[str, str]] = None  # 保留字段, 本版起无消费者

    # ── L1 ortho 开关 ──
    ortho_enabled: Optional[bool] = None

    # ── Baseline ──
    baseline_level: Optional[str] = None    # 'B0' | 'B1' | 'B2' | 'B3'

    # ── M5 修正: 平凡比较标记 ──
    # True = 此配置与 baseline 相同 (默认选项), 比较结果 trivial, 不参与 BH-FDR
    _is_trivial: bool = False

    # ── v3.4.7: 接线状态 ──
    # 'wired' = 作用于处理链, 可能改变指标; 'diagnostic' = 只改诊断输出, 指标恒等
    _wiring_status: str = 'wired'


@dataclass
class AblationResult:
    """单次消融实验结果"""
    config: AblationConfig
    metrics: Dict[str, float]
    ic_series: np.ndarray
    ls_return_series: np.ndarray
    rho_step: Dict[str, float]
    ortho_diagnostics: Dict[str, float]
    n_factors: int
    n_periods: int
    runtime_sec: float
    # P-052: 逐因子 ρ_step 明细 (factor → step → ρ); B0 为全因子恒等 1.0
    rho_step_by_factor: Optional[Dict[str, Dict[str, float]]] = None


@dataclass
class AblationComparison:
    """两个 AblationResult 的显著性比较"""
    experiment: str
    reference: str
    delta_ic: float
    delta_sharpe: float
    t_stat_hac: float
    p_value_hac: float
    bootstrap_ci_low: float
    bootstrap_ci_high: float
    p_value_bootstrap: float
    is_significant: bool
    sharpe_bootstrap_ci_low: float = float('nan')
    sharpe_bootstrap_ci_high: float = float('nan')
    p_value_bootstrap_sharpe: float = float('nan')
    # M5 修正: trivial 标记从 experiment config 传播而来, 不参与 BH-FDR
    _is_trivial: bool = False


# =============================================================================
# P-052: JSON 安全导出（NaN/Inf → null，RFC 8259）
# =============================================================================

def to_json_safe(obj: Any) -> Any:
    """递归把 NaN/±Inf/np 标量转为 JSON 安全值（非有限浮点 → None）。"""
    if isinstance(obj, dict):
        return {str(k): to_json_safe(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [to_json_safe(v) for v in obj]
    if obj is None or isinstance(obj, str):
        return obj
    if isinstance(obj, (bool, np.bool_)):
        return bool(obj)
    if isinstance(obj, np.integer):
        return int(obj)
    if isinstance(obj, (float, np.floating)):
        val = float(obj)
        return val if np.isfinite(val) else None
    if isinstance(obj, int):
        return obj
    if isinstance(obj, np.ndarray):
        return [to_json_safe(v) for v in obj.tolist()]
    logger.debug("to_json_safe 未识别类型 %r → str 兜底", type(obj))
    return str(obj)


def build_rho_step_payload(
    results: List[AblationResult],
) -> Dict[str, Dict[str, Any]]:
    """config_name → {rho_step, rho_step_by_factor}（已 JSON 安全化）。"""
    return {
        r.config.name: {
            'rho_step': to_json_safe(r.rho_step),
            'rho_step_by_factor': to_json_safe(r.rho_step_by_factor),
        }
        for r in results
    }


# =============================================================================
# v3.4.9: L1/L2 trivial 口径判定辅助 (只读 base_config, 无副作用)
# =============================================================================

def _base_module_switches(base_config: Any) -> Dict[str, bool]:
    """读取 base_config 的模块开关 (None = 全启用)."""
    return dict(getattr(base_config, 'module_enabled', None) or {})


def _base_ortho_active(base_config: Any) -> bool:
    """base_config 是否真正启用正交化 (有配置且 enabled=True)."""
    ortho = getattr(base_config, 'orthogonalization', None)
    return bool(ortho is not None and getattr(ortho, 'enabled', False))


# =============================================================================
# E2-T5 ~ E2-T8: AblationRunner 核心引擎
# =============================================================================

class AblationRunner:
    """消融实验运行器 — 独立于 fit/transform 循环

    架构: 与 CUSUMDriftMonitor 一致, 作为事后诊断/评估工具, 不侵入管线.
    复用: factor_metrics.py (IC/ICIR/Sharpe) + multiple_testing.py (BH-FDR)

    Usage:
        runner = AblationRunner(base_config=PipelineV2Config())
        results = runner.run_l1(factor_data, fwd_returns, industry_data)
        comparison = runner.compare(results[0], reference=results[-1])
    """

    # 5 个可消融模块 (unified 口径)
    L1_MODULES = ['imputer', 'winsorizer', 'scaler', 'neutralizer', 'orthogonalizer']

    # v3.4.4: 仅在 dynamic_ab 下可测的 L1 步骤; 不并入 L1_MODULES,
    # 以保持 unified/B0 的 rho_step 键集合不变 (ADR-042 / ADR-045).
    DYNAMIC_L1_MODULES = ['decoupler']

    # P-051: 逻辑模块 → 管线中间数据键 (before_key, after_key)
    #   - None 值 = 该模块在该管线类型下不可测（ρ_step 记 NaN）
    #   - before_key 为元组时按序取首个存在的键（如 static 的 garch_whiten/transform）
    #   - '__final__' = hooks 前的最终输出（有 hooks 用 pre_hook_data，否则 processed_data）
    RHO_INTERMEDIATE_KEYS = {
        'static': {
            'imputer': (None, 'imputer'),
            'winsorizer': ('imputer', 'outlier'),
            'neutralizer': ('outlier', 'neutralize'),
            'scaler': (('garch_whiten', 'transform'), 'standardize'),
        },
        'dynamic': {
            'imputer': (None, 'imputation'),
            'winsorizer': None,
            'neutralizer': None,
            'scaler': ('decoupling', '__final__'),
            'decoupler': ('imputation', 'decoupling'),
        },
        'mixed': {
            'imputer': (None, 'imputation'),
            'winsorizer': ('imputation', 'outlier'),
            'neutralizer': ('outlier', 'neutralize'),
            'scaler': ('transform', '__final__'),
        },
    }

    # ρ_step 参照值
    RHO_REF = {
        'identity': 1.0, 'imputer': 0.99, 'winsorizer': 0.95,
        'scaler': 0.99, 'neutralizer': 0.85, 'orthogonalizer': 0.70,
    }

    def __init__(
        self,
        base_config: Any,
        alpha: float = 0.05,
        n_bootstrap: int = 1000,
        block_size: Optional[int] = None,
        n_jobs: int = 1,
        random_seed: int = 42,
    ):
        self.base_config = base_config
        self.alpha = alpha
        self.n_bootstrap = n_bootstrap
        self.block_size = block_size
        self.n_jobs = n_jobs
        self.random_seed = random_seed
        self._results: List[AblationResult] = []

    # -------------------------------------------------------------------------
    # run_single: 单次消融实验
    # -------------------------------------------------------------------------

    def run_single(
        self,
        config: AblationConfig,
        factor_data: Dict[str, pd.DataFrame],
        fwd_returns: pd.DataFrame,
        industry_data: Optional[pd.Series] = None,
        market_cap_data: Optional[pd.DataFrame] = None,
    ) -> AblationResult:
        """运行单次消融实验

        流程:
        1. 从 base_config 构建消融后的 config (覆盖 module_enabled/routing/参数)
        2. B0: 无管线, dropna; B3: 完整管线; 其他: 按配置运行
        3. 计算指标 (IC/ICIR/Sharpe/turnover/drawdown/ρ_step/ortho)
        4. 返回 AblationResult
        """
        start_time = time.time()

        baseline_level = config.baseline_level

        if baseline_level == 'B0':
            # B0: 原始因子 + dropna (最小处理, 无管线)
            processed_data = {name: df.dropna() for name, df in factor_data.items()}
            rho_step = {step: 1.0 for step in self.L1_MODULES}
            # P-052: B0 无管线, 全因子按恒等语义填 1.0 明细
            rho_step_by_factor = {
                name: {step: 1.0 for step in self.L1_MODULES}
                for name in factor_data
            }
            ortho_diagnostics = {'condition_number': float('nan'), 'vrr_mean': float('nan')}
        elif baseline_level == 'B1':
            # B1: 仅 imputer
            processed_data, rho_step, rho_step_by_factor, ortho_diagnostics = self._run_pipeline(
                config, factor_data, fwd_returns, industry_data,
                module_override={'imputer': True, 'winsorizer': False,
                                 'scaler': False, 'neutralizer': False},
                ortho_enabled=False,
            )
        elif baseline_level == 'B2':
            # B2: imputer + Z-score (scaler)
            processed_data, rho_step, rho_step_by_factor, ortho_diagnostics = self._run_pipeline(
                config, factor_data, fwd_returns, industry_data,
                module_override={'imputer': True, 'winsorizer': False,
                                 'scaler': True, 'neutralizer': False},
                ortho_enabled=False,
            )
        else:
            # B3 / 默认: 完整管线
            # v3.4.4 R-1: 转发市值数据 (此前在此处丢失, 中性化只用行业);
            # 仅非 None 时注入, 保持既有 monkeypatch 调用签名兼容.
            pipeline_kwargs = {}
            if market_cap_data is not None:
                pipeline_kwargs['market_cap_data'] = market_cap_data
            processed_data, rho_step, rho_step_by_factor, ortho_diagnostics = self._run_pipeline(
                config, factor_data, fwd_returns, industry_data,
                **pipeline_kwargs,
            )

        # 计算指标
        metrics, ic_series, ls_returns = self._compute_metrics(
            processed_data, fwd_returns,
        )

        runtime = time.time() - start_time

        # 推断 n_periods
        n_periods = 0
        for df in factor_data.values():
            n_periods = max(n_periods, len(df))
            break

        result = AblationResult(
            config=config,
            metrics=metrics,
            ic_series=ic_series,
            ls_return_series=ls_returns,
            rho_step=rho_step,
            rho_step_by_factor=rho_step_by_factor,
            ortho_diagnostics=ortho_diagnostics,
            n_factors=len(processed_data),
            n_periods=n_periods,
            runtime_sec=runtime,
        )
        self._results.append(result)
        return result

    def _run_pipeline(
        self,
        config: AblationConfig,
        factor_data: Dict[str, pd.DataFrame],
        fwd_returns: pd.DataFrame,
        industry_data: Optional[pd.Series] = None,
        market_cap_data: Optional[pd.DataFrame] = None,
        module_override: Optional[Dict[str, bool]] = None,
        ortho_enabled: Optional[bool] = None,
    ) -> Tuple[Dict[str, pd.DataFrame], Dict[str, float],
               Dict[str, Dict[str, float]], Dict[str, float]]:
        """运行 FactorProcessingPipelineV2 并收集诊断

        Returns:
            (processed_data, rho_step, rho_step_by_factor, ortho_diagnostics)
        """
        from factor_pipeline.pipelines_v2 import (
            FactorProcessingPipelineV2,
        )

        # 构建修改后的 config
        modified_config = copy.deepcopy(self.base_config)

        # 应用 module_enabled
        module_enabled = config.module_enabled or module_override
        if module_enabled is not None:
            modified_config.module_enabled = module_enabled

        # 应用 ortho_enabled
        effective_ortho = ortho_enabled if ortho_enabled is not None else config.ortho_enabled
        if effective_ortho is False and modified_config.orthogonalization is not None:
            try:
                modified_config.orthogonalization.enabled = False
            except (AttributeError, TypeError):
                pass  # Pydantic model 可能需要不同处理

        # P0-3/P0-4 (spec §6.4/§5.4): 实例化管线前注入 L3/L4 参数
        # (config 必须在 pipeline 构造前就绪, 因 Adapter 在 __init__ 读 config)
        self._apply_l3_overrides(modified_config, config)
        self._apply_l4_overrides(modified_config, config)

        # v3.4.0 ADR-042: L2 路由模式 → 统一管道注入 (fit 前, 整臂 A/B)
        if config.routing_mode not in ('full', 'unified', 'dynamic'):
            raise ValueError(
                f"未知 routing_mode={config.routing_mode!r}; "
                f"合法值: 'full' | 'unified' | 'dynamic'"
            )
        if config.routing_mode == 'dynamic':
            modified_config.pipeline_mode = 'dynamic_ab'
        else:
            modified_config.pipeline_mode = 'unified'

        # 运行管线
        pipeline = FactorProcessingPipelineV2(modified_config)
        pipeline.fit(factor_data, industry_data=industry_data,
                     market_cap_data=market_cap_data)

        processed_data = pipeline.transform(factor_data)

        # P-051: 正交化反事实 — hooks 非空时关闭 hooks 重跑一次取前值
        pre_hook_data: Optional[Dict[str, pd.DataFrame]] = None
        hooks = getattr(pipeline, 'post_transform_hooks', None) or []
        if hooks:
            pipeline.post_transform_hooks = []
            try:
                pre_hook_data = pipeline.transform(factor_data)
            except Exception as e:
                logger.warning(
                    "正交化反事实重跑失败, orthogonalizer ρ_step 记 NaN: %s", e,
                )
            finally:
                pipeline.post_transform_hooks = hooks

        # 收集 ρ_step（逐因子 + 聚合）
        rho_step, rho_step_by_factor = self._collect_rho_steps(
            pipeline, factor_data, processed_data, pre_hook_data=pre_hook_data,
        )

        # 收集正交化诊断
        ortho_diagnostics = self._collect_ortho_diagnostics(pipeline)

        return processed_data, rho_step, rho_step_by_factor, ortho_diagnostics

    # -------------------------------------------------------------------------
    # P0-2/P0-3/P0-4: 参数注入方法 (audit 修复)
    # -------------------------------------------------------------------------
    def _apply_l3_overrides(
        self,
        modified_config: Any,
        ablation_config: AblationConfig,
    ) -> None:
        """P0-3: L3 参数覆盖, 注入 modified_config.

        v3.4.7 接线审计后 L3 只保留 CUSUM 诊断维度:
            cusum_k / cusum_h → 直接字段 + enable_cusum_drift_monitor=True

        其余 L3 字段 (ewma_* / routing_threshold_scale / winsorize_ratio /
        correction_method) 已在臂集合中移除, 不再注入任何 `_l3_*` 属性.
        None 值跳过 (不覆盖).
        """
        # 直接字段: cusum_k / cusum_h (PipelineV2Config 已有)
        if ablation_config.cusum_k is not None:
            modified_config.cusum_k = ablation_config.cusum_k
            modified_config.enable_cusum_drift_monitor = True
        if ablation_config.cusum_h is not None:
            modified_config.cusum_h = ablation_config.cusum_h
            modified_config.enable_cusum_drift_monitor = True

    # v3.4.7: L4 outlier 臂名 → (method, percentile_lower, percentile_upper)
    L4_OUTLIER_MAP = {
        '3sigma': ('z_score', None, None),
        'mad': ('mad', None, None),
        'winsorize_1pct': ('percentile', 1.0, 99.0),
        'winsorize_5pct': ('percentile', 5.0, 95.0),
    }

    def _apply_l4_overrides(
        self,
        modified_config: Any,
        ablation_config: AblationConfig,
    ) -> None:
        """P0-4: L4 OAT 参数覆盖, 注入 modified_config.

        v3.4.7 接线审计后字段映射:
            - outlier_method  → static_outlier_method (+ percentile 分位点)
            - missing_method  → 'drop' 关闭 imputer (其余值不再支持)
            - neutralization  → 'none' 关闭 neutralizer; 其他值由 runner 控制市值传递

        scaler_method / time_align / data_window 已从臂集合移除, 不再注入.
        None 值跳过 (不覆盖).
        """
        if ablation_config.outlier_method is not None:
            try:
                method, lower, upper = self.L4_OUTLIER_MAP[
                    ablation_config.outlier_method]
            except KeyError:
                raise ValueError(
                    "未知的 L4 outlier_method: "
                    f"{ablation_config.outlier_method!r}; "
                    f"合法值: {sorted(self.L4_OUTLIER_MAP)}"
                ) from None
            modified_config.static_outlier_method = method
            if lower is not None:
                modified_config.static_outlier_percentile_lower = lower
                modified_config.static_outlier_percentile_upper = upper

        if ablation_config.missing_method is not None:
            if ablation_config.missing_method == 'drop':
                # 'drop' → 关闭 imputer (保留 NaN, IC 计算时 dropna)
                if modified_config.module_enabled is None:
                    modified_config.module_enabled = {}
                modified_config.module_enabled['imputer'] = False
            else:
                raise ValueError(
                    "L4 missing_method 仅支持 'drop', 实际: "
                    f"{ablation_config.missing_method!r}"
                )

        if ablation_config.neutralization is not None:
            if ablation_config.neutralization == 'none':
                # 'none' → 关闭 neutralizer
                if modified_config.module_enabled is None:
                    modified_config.module_enabled = {}
                modified_config.module_enabled['neutralizer'] = False
            # else ('industry' / 'industry+mktcap'): 无需改 config —
            # 口径完全由 runner 层的 market_cap_data 转发控制
            # (v3.4.7 异构复审收口: 原 _l4_neutralization 死注入已删除)

    def _collect_rho_steps(
        self,
        pipeline: Any,
        original_data: Dict[str, pd.DataFrame],
        processed_data: Dict[str, pd.DataFrame],
        pre_hook_data: Optional[Dict[str, pd.DataFrame]] = None,
    ) -> Tuple[Dict[str, float], Dict[str, Dict[str, float]]]:
        """收集 ρ_step（P-052：逐因子计算 + 因子近似等权均值 + 明细）。

        - 每个因子使用自身 ``(pipe_type, data)`` 解析 before/after；
        - 缺键 / 计算异常 / 无有效截面 → ``NaN``（不再伪造 1.0）；
        - ``orthogonalizer``：无 hook → 1.0；有 hook → ``pre_hook_data`` 反事实比较；
        - ``decoupler`` 键在任一因子为 dynamic 时追加（非 dynamic 因子记 NaN）；
        - 返回 ``(聚合 rho_step, factor → step → ρ 明细)``。
        """
        nan = float('nan')
        intermediate: Dict[str, Tuple[str, Dict[str, pd.DataFrame]]] = {}
        if hasattr(pipeline, 'factor_pipelines'):
            for name, pipes in pipeline.factor_pipelines.items():
                for pipe_type, pipe in pipes.items():
                    if hasattr(pipe, 'get_intermediate_data'):
                        try:
                            data = pipe.get_intermediate_data()
                        except Exception as e:  # P-051: 采集失败不再静默
                            logger.warning("rho_step 中间数据采集失败 %s: %s", name, e)
                            data = {}
                        intermediate[name] = (pipe_type, data)
                        break

        steps = list(self.L1_MODULES)
        if any(pipe_type == 'dynamic' for pipe_type, _ in intermediate.values()):
            steps += list(self.DYNAMIC_L1_MODULES)

        def _resolve(
            key: Any, name: str, data: Dict[str, pd.DataFrame],
        ) -> Optional[pd.DataFrame]:
            if key is None:
                return original_data.get(name)
            if key == '__final__':
                src = pre_hook_data if pre_hook_data is not None else processed_data
                return src.get(name)
            if isinstance(key, tuple):
                for candidate in key:
                    if candidate in data:
                        return data[candidate]
                return None
            return data.get(key)

        hooks = getattr(pipeline, 'post_transform_hooks', None) or []
        detail: Dict[str, Dict[str, float]] = {}
        per_step: Dict[str, List[float]] = {step: [] for step in steps}

        for name, (pipe_type, data) in intermediate.items():
            key_map = self.RHO_INTERMEDIATE_KEYS.get(pipe_type)
            if key_map is None:
                # 未知管线类型：不猜测映射，该因子不参与聚合
                detail[name] = {}
                continue
            factor_rho: Dict[str, float] = {}
            for step in steps:
                rho = nan
                if step == 'orthogonalizer':
                    if not hooks:
                        rho = 1.0
                    else:
                        before = (None if pre_hook_data is None
                                  else pre_hook_data.get(name))
                        after = processed_data.get(name)
                        if before is not None and after is not None:
                            try:
                                rho = compute_rho_step(before, after)
                            except Exception as e:
                                logger.warning(
                                    "rho_step orthogonalizer/%s 计算失败: %s",
                                    name, e)
                else:
                    spec = key_map.get(step)
                    if spec is not None:
                        before = _resolve(spec[0], name, data)
                        after = _resolve(spec[1], name, data)
                        if before is not None and after is not None:
                            try:
                                rho = compute_rho_step(before, after)
                            except Exception as e:
                                logger.warning(
                                    "rho_step %s/%s 计算失败: %s", name, step, e)
                factor_rho[step] = rho
                if np.isfinite(rho):
                    per_step[step].append(rho)
            detail[name] = factor_rho

        rho_step = {
            step: (float(np.mean(vals)) if vals else nan)
            for step, vals in per_step.items()
        }
        return rho_step, detail

    def _collect_ortho_diagnostics(self, pipeline: Any) -> Dict[str, float]:
        """收集正交化诊断: condition_number + VRR

        复用 OrthogonalizerAdapter.get_diagnostics() (v2.5.0 ADR-020)
        """
        for hook in getattr(pipeline, 'post_transform_hooks', []):
            if hasattr(hook, 'get_diagnostics'):
                diag = hook.get_diagnostics()
                if 'F_stacked' in diag and 'T_stacked' in diag:
                    F = diag['F_stacked']
                    T = diag['T_stacked']
                    # condition_number: Gram 矩阵的条件数
                    try:
                        gram = F.T @ F / max(F.shape[0], 1)
                        cond = float(np.linalg.cond(gram))
                    except (np.linalg.LinAlgError, ValueError):
                        cond = float('nan')
                    # VRR: Variance Retention Ratio
                    try:
                        var_f = np.var(F, axis=0, ddof=1)
                        var_t = np.var(T, axis=0, ddof=1)
                        mask = var_f > 1e-12
                        vrr = float(np.mean(var_t[mask] / var_f[mask])) if mask.any() else float('nan')
                    except (ValueError, IndexError):
                        vrr = float('nan')
                    return {'condition_number': cond, 'vrr_mean': vrr}

        return {'condition_number': float('nan'), 'vrr_mean': float('nan')}

    def _compute_metrics(
        self,
        processed_data: Dict[str, pd.DataFrame],
        fwd_returns: pd.DataFrame,
    ) -> Tuple[Dict[str, float], np.ndarray, np.ndarray]:
        """计算聚合指标 (复用 factor_metrics.py)

        Returns:
            (metrics, ic_series, ls_return_series)
        """
        all_ic_series = []
        all_ls_returns = []

        for name, factor_df in processed_data.items():
            # 对齐 fwd_returns 与 factor_df
            common_dates = factor_df.index.intersection(fwd_returns.index)
            common_stocks = factor_df.columns.intersection(fwd_returns.columns)
            if len(common_dates) < 3 or len(common_stocks) < 3:
                continue

            f_aligned = factor_df.loc[common_dates, common_stocks]
            r_aligned = fwd_returns.loc[common_dates, common_stocks]

            # factor_metrics 期望 (n_stocks, n_periods)
            factor_arr = f_aligned.values.T  # (n_stocks, n_periods)
            returns_arr = r_aligned.values.T

            # IC 序列
            ic_series = factor_metrics.compute_ic_series(
                factor_arr, returns_arr, method='rank',
            )
            all_ic_series.append(ic_series)

            # 多空收益
            ls_returns = factor_metrics.compute_long_short_returns(
                factor_arr, returns_arr,
            )
            all_ls_returns.append(ls_returns)

        if not all_ic_series:
            # 无有效数据
            nan_metrics = {
                'ic_mean': float('nan'), 'ic_std': float('nan'),
                'icir': float('nan'), 'sharpe_ls': float('nan'),
                'sharpe_lo': float('nan'), 'turnover_mean': float('nan'),
                'max_drawdown': float('nan'), 'hit_rate': float('nan'),
            }
            return nan_metrics, np.array([]), np.array([])

        # 对齐长度并平均
        min_len_ic = min(len(s) for s in all_ic_series)
        ic_stack = np.column_stack([s[:min_len_ic] for s in all_ic_series])
        avg_ic = np.nanmean(ic_stack, axis=1)

        min_len_ls = min(len(s) for s in all_ls_returns)
        ls_stack = np.column_stack([s[:min_len_ls] for s in all_ls_returns])
        avg_ls = np.nanmean(ls_stack, axis=1)

        # 计算聚合指标
        clean_ic = avg_ic[~np.isnan(avg_ic)]
        clean_ls = avg_ls[~np.isnan(avg_ls)]

        ic_mean = float(np.mean(clean_ic)) if len(clean_ic) > 0 else float('nan')
        ic_std = float(np.std(clean_ic, ddof=1)) if len(clean_ic) > 1 else float('nan')
        icir = factor_metrics.compute_icir(avg_ic)
        sharpe_ls = factor_metrics.compute_spread(avg_ls)
        hit_rate = factor_metrics.compute_hit_rate(avg_ic)

        # max_drawdown (多空收益的累积收益最大回撤)
        if len(clean_ls) > 0:
            cum = np.cumsum(clean_ls)
            running_max = np.maximum.accumulate(cum)
            drawdown = cum - running_max
            max_dd = float(np.min(drawdown)) if len(drawdown) > 0 else float('nan')
        else:
            max_dd = float('nan')

        metrics = {
            'ic_mean': ic_mean,
            'ic_std': ic_std,
            'icir': icir,
            'sharpe_ls': sharpe_ls,
            'sharpe_lo': float('nan'),  # long-only Sharpe (未计算)
            'turnover_mean': float('nan'),  # 未计算 (需持仓数据)
            'max_drawdown': max_dd,
            'hit_rate': hit_rate,
        }

        return metrics, avg_ic, avg_ls

    # -------------------------------------------------------------------------
    # 批量运行方法
    # -------------------------------------------------------------------------

    def run_l1(
        self,
        factor_data: Dict[str, pd.DataFrame],
        fwd_returns: pd.DataFrame,
        industry_data: Optional[pd.Series] = None,
        market_cap_data: Optional[pd.DataFrame] = None,
        b3_full_result: Optional[AblationResult] = None,
    ) -> List[AblationResult]:
        """L1 组件消融: 5 模块逐个关闭 + B3 完整管线参照

        返回 6 个 AblationResult:
        - B3_full (全部启用, 参照; 若 b3_full_result 提供, 引用复用)
        - L1_imputer_off
        - L1_winsorizer_off
        - L1_scaler_off
        - L1_neutralizer_off
        - L1_orthogonalizer_off (M3 修正: 走 ortho_enabled, 不走 module_enabled)

        v3.4.9: trivial 按 base_config 实跑口径判定; 外部 b3_full_result
        的开关口径由调用方负责, runner 只提示不校验.
        """
        results = []

        # v3.4.4 R-1: 参数已声明但此前未转发; 仅在调用方提供时注入,
        # 以保持既有 monkeypatch 调用签名兼容.
        extra_kwargs = {}
        if market_cap_data is not None:
            extra_kwargs['market_cap_data'] = market_cap_data

        # v3.4.9: trivial 按 base_config 实跑口径判定 —
        # base 已关闭的模块 / 未启用正交化时, 对应臂与 B3 同口径,
        # 必须退出 BH-FDR 分母.
        base_modules = _base_module_switches(self.base_config)
        base_ortho = _base_ortho_active(self.base_config)
        degraded_arms = [
            f'L1_{module}_off'
            for module in ('imputer', 'winsorizer', 'scaler', 'neutralizer')
            if not base_modules.get(module, True)
        ]
        if not base_ortho:
            degraded_arms.append('L1_orthogonalizer_off')
        if degraded_arms:
            logger.warning(
                "run_l1: 以下臂与 B3 同口径 (base_config 未启用正交化或已关闭"
                "对应模块), 已标记为 trivial: %s", ", ".join(degraded_arms))
        if b3_full_result is not None:
            logger.warning(
                "run_l1: 传入外部 b3_full_result — 其 module_enabled / "
                "orthogonalization 未校验 (由调用方负责); 若与 base_config "
                "口径不同, trivial 标记可能反转")

        # B3_full 参照
        if b3_full_result is not None:
            results.append(b3_full_result)
        else:
            b3_config = AblationConfig(name='B3_full', layer='baseline', baseline_level='B3')
            results.append(self.run_single(
                b3_config, factor_data, fwd_returns, industry_data,
                **extra_kwargs))

        # 4 个模块逐个关闭 (走 module_enabled)
        # M3 修正: orthogonalizer 不走 module_enabled, 单独通过 ortho_enabled 控制
        for module in ['imputer', 'winsorizer', 'scaler', 'neutralizer']:
            config = AblationConfig(
                name=f'L1_{module}_off',
                layer='L1',
                # v3.4.9: 在 base 之上合并覆盖, 不再整体替换 —
                # 避免把 base 已关闭的其他模块重新打开 (归因污染).
                module_enabled={**base_modules, module: False},
                baseline_level='B3',  # 基于 B3 管线
                _is_trivial=not base_modules.get(module, True),
            )
            results.append(self.run_single(
                config, factor_data, fwd_returns, industry_data,
                **extra_kwargs))

        # ortho 关闭: M3 修正 — OrthogonalizerAdapter 读 OrthogonalizationConfig.enabled,
        # 不走 module_enabled['orthogonalizer'] (adapters/orthogonalizer.py, ADR-020).
        # 通过 ortho_enabled=False 在 run_single/_run_pipeline 中关闭正交化.
        # v3.4.9: base 未启用正交化时该臂与 B3 同口径 → trivial.
        ortho_config = AblationConfig(
            name='L1_orthogonalizer_off',
            layer='L1',
            ortho_enabled=False,
            baseline_level='B3',
            _is_trivial=not base_ortho,
        )
        results.append(self.run_single(
            ortho_config, factor_data, fwd_returns, industry_data,
            **extra_kwargs))

        return results

    def run_l1_decoupler(
        self,
        factor_data: Dict[str, pd.DataFrame],
        fwd_returns: pd.DataFrame,
        industry_data: Optional[pd.Series] = None,
        market_cap_data: Optional[pd.DataFrame] = None,
        dynamic_ref_result: Optional[AblationResult] = None,
    ) -> List[AblationResult]:
        """L1 decoupler 消融: AR 解耦开 vs 关 (仅 dynamic_ab, v3.4.4)

        `decoupler` 只在 pipeline_mode='dynamic_ab' 下存在 (ADR-042/ADR-045),
        因此参照臂与实验臂都必须走 dynamic; 不得与 run_l1 的 B3_full
        (unified) 参照跨模式比较.

        返回 2 个 AblationResult:
        - L1_dynamic_ref:   dynamic_ab, 中性化 + AR 全开 (参照)
        - L1_decoupler_off: dynamic_ab, module_enabled=base 开关合并 'decoupler': False

        dynamic_ref_result 提供时按 identity 复用, 只运行实验臂.

        v3.4.9 R-1: off 臂在 base 之上合并覆盖 (不再整体替换) —
        与参照臂 (继承 base_config.module_enabled) 除 decoupler 外
        口径一致, 避免把 base 已关闭的其他模块重新打开 (归因污染).
        """
        results: List[AblationResult] = []

        # 仅非 None 时注入, 与 run_l1 一致, 保持既有 monkeypatch 签名兼容
        extra_kwargs = {}
        if market_cap_data is not None:
            extra_kwargs['market_cap_data'] = market_cap_data

        if dynamic_ref_result is not None:
            results.append(dynamic_ref_result)
        else:
            ref_config = AblationConfig(
                name='L1_dynamic_ref',
                layer='L1',
                routing_mode='dynamic',
                baseline_level='B3',
            )
            results.append(self.run_single(
                ref_config, factor_data, fwd_returns, industry_data,
                **extra_kwargs))

        off_config = AblationConfig(
            name='L1_decoupler_off',
            layer='L1',
            routing_mode='dynamic',
            # v3.4.9 R-1: 合并 base 开关 (与 run_l1 模块臂同语义)
            module_enabled={
                **_base_module_switches(self.base_config), 'decoupler': False},
            baseline_level='B3',
        )
        results.append(self.run_single(
            off_config, factor_data, fwd_returns, industry_data,
            **extra_kwargs))

        return results

    def run_l2(
        self,
        factor_data: Dict[str, pd.DataFrame],
        fwd_returns: pd.DataFrame,
        industry_data: Optional[pd.Series] = None,
        market_cap_data: Optional[pd.DataFrame] = None,
        b3_full_result: Optional[AblationResult] = None,
    ) -> List[AblationResult]:
        """L2 路由消融: 2 臂 (v3.4.0 ADR-042)

        返回 2 个 AblationResult (b3_full_result 提供时追加为第 3 个参照):
        - L2_unified (统一横截面秩管道, 默认)
        - L2_dynamic (整臂 A/B 动态管道)

        v3.4.9: L2_unified 与 B3 同口径 (routing_mode='full' 与 'unified'
        均注入 pipeline_mode='unified'), 标记 trivial 退出 BH-FDR 分母.
        """
        results = []
        # v3.4.9: (臂名, routing_mode, trivial) — 默认口径臂不计入 BH 分母.
        routing_configs = [
            ('L2_unified', 'unified', True),
            ('L2_dynamic', 'dynamic', False),
        ]

        # v3.4.5: 转发市值数据 (此前参数被静默丢弃, 中性化只用行业);
        # 仅非 None 时注入, 保持既有 monkeypatch 调用签名兼容.
        extra_kwargs = {}
        if market_cap_data is not None:
            extra_kwargs['market_cap_data'] = market_cap_data

        if b3_full_result is not None:
            logger.warning(
                "run_l2: 传入外部 b3_full_result — 其 pipeline_mode 未校验 "
                "(由调用方负责); 若不为 unified, L2_unified 与 L2_dynamic "
                "的 trivial 标记均可能反转")

        for name, mode, is_trivial in routing_configs:
            config = AblationConfig(
                name=name,
                layer='L2',
                routing_mode=mode,
                baseline_level='B3',
                _is_trivial=is_trivial,
            )
            results.append(self.run_single(
                config, factor_data, fwd_returns, industry_data,
                **extra_kwargs))

        # 参照: M6 修正 — 引用复用 B3_full, 不重复 run_single
        if b3_full_result is not None:
            results.append(b3_full_result)

        return results

    def run_baselines(
        self,
        factor_data: Dict[str, pd.DataFrame],
        fwd_returns: pd.DataFrame,
        industry_data: Optional[pd.Series] = None,
        market_cap_data: Optional[pd.DataFrame] = None,
    ) -> List[AblationResult]:
        """B0-B3 Baseline 阶梯

        - B0: 原始因子 + dropna (最小处理)
        - B1: 仅 imputer
        - B2: imputer + Z-score
        - B3: 完整管线 (默认配置, 参照)
        """
        results = []

        # v3.4.5: 转发市值数据, 否则 B3 参照与 L1/L2 实验臂的中性化口径不一致
        # (参照臂与实验臂仅目标组件不同 — 消融归因前提).
        extra_kwargs = {}
        if market_cap_data is not None:
            extra_kwargs['market_cap_data'] = market_cap_data

        for level in ['B0', 'B1', 'B2', 'B3']:
            config = AblationConfig(
                name=f'{level}_baseline',
                layer='baseline',
                baseline_level=level,
            )
            results.append(self.run_single(
                config, factor_data, fwd_returns, industry_data,
                **extra_kwargs))
        return results

    def run_l4_oat(
        self,
        factor_data: Dict[str, pd.DataFrame],
        fwd_returns: pd.DataFrame,
        industry_data: Optional[pd.Series] = None,
        market_cap_data: Optional[pd.DataFrame] = None,
        b3_full_result: Optional[AblationResult] = None,
    ) -> List[AblationResult]:
        """L4 前置处理 OAT 单维消融: 3 自由度

        每个自由度单独消融, 其余固定为默认.
        返回 9 个 AblationResult (B3 + 8 臂)

        v3.4.7 接线审计: 只保留真实可控的自由度
          - outlier_method (4): 真实接线到 static_outlier_method / 分位点
          - missing_method (1): 'drop' 关闭 imputer
          - neutralization (3): none / industry / industry+mktcap
        删除 scaler_method / time_align / data_window 与 missing median/knn
        (不可接线或会改写历史数值).

        v3.4.6: 支持市值口径 (与 L1/L2/B3 对齐); `neutralization='industry'`
        臂不注入市值 — 管线收到市值会自动切 `industry_marketcap`
        (pipelines_v2.py `_build_neutralizer_params`), 否则该自由度失效.
        """
        results = []

        # v3.4.6: 统一转发市值 (仅非 None 注入, 保持既有 monkeypatch 签名兼容)
        market_cap_available = market_cap_data is not None
        extra_kwargs = {}
        if market_cap_available:
            extra_kwargs['market_cap_data'] = market_cap_data

        # v3.4.8: 无市值时 'industry+mktcap' 臂退化为仅行业中性化,
        # 与无市值默认口径一致 — 明确告警, 避免使用者误读为「该自由度无效应」.
        if not market_cap_available:
            logger.warning(
                "run_l4_oat: 未提供 market_cap_data — "
                "L4_neutralization_industry+mktcap 臂退化为仅行业中性化 "
                "(与无市值默认口径一致), 已标记为 trivial")
            # v3.4.8: 外部 B3 口径由调用方负责 (v3.4.6 O3), runner 无法反推.
            # 若外部 B3 按市值口径计算, 该臂相对 B3 存在真实差异, trivial 标记
            # 会把这一比较排除出 BH-FDR 分母 — 显式提示调用方对齐口径.
            if b3_full_result is not None:
                logger.warning(
                    "run_l4_oat: 传入外部 b3_full_result 且未提供 market_cap_data — "
                    "外部 B3 口径未校验 (由调用方负责); 若其按市值口径计算, "
                    "trivial 判定会把真实差异排除出 BH-FDR 分母, "
                    "请同时传入 market_cap_data 以对齐口径")

        # B3_full 参照
        if b3_full_result is not None:
            results.append(b3_full_result)
        else:
            b3_config = AblationConfig(name='B3_full', layer='baseline', baseline_level='B3')
            results.append(self.run_single(
                b3_config, factor_data, fwd_returns, industry_data,
                **extra_kwargs))

        # 3 个自由度的 OAT 选项 (v3.4.7 接线审计)
        oat_specs = [
            ('outlier_method', [
                '3sigma', 'mad', 'winsorize_1pct', 'winsorize_5pct',
            ]),
            ('missing_method', [
                'drop',
            ]),
            ('neutralization', [
                'none', 'industry', 'industry+mktcap',
            ]),
        ]

        # M5 修正: 各自由度的默认选项 (与 baseline 相同, 标记为 trivial)
        # v3.4.7: 按实跑口径 —
        #   outlier 默认 percentile 1/99, 故 winsorize_1pct 为 trivial;
        #   neutralization 默认随市值可用性切换.
        defaults = {
            'outlier_method': 'winsorize_1pct',
            'neutralization': (
                'industry+mktcap' if market_cap_data is not None else 'industry'),
        }

        for param_name, options in oat_specs:
            for option in options:
                # v3.4.8: trivial 按**实跑口径**判定 —
                # 无市值时 'industry+mktcap' 臂不注入市值, 管线回落至仅行业,
                # 与无市值默认口径一致, 必须从 BH-FDR 分母中排除.
                effective_option = option
                if (param_name == 'neutralization'
                        and option == 'industry+mktcap'
                        and not market_cap_available):
                    effective_option = 'industry'
                is_trivial = (effective_option == defaults.get(param_name))
                config = AblationConfig(
                    name=f'L4_{param_name}_{option}',
                    layer='L4',
                    baseline_level='B3',
                    _is_trivial=is_trivial,
                    **{param_name: option},
                )
                # v3.4.6: 'industry' 臂要求「仅行业」, 必须不传市值;
                # 若传市值, 管线会自动切 industry_marketcap, 该自由度即失效.
                arm_kwargs = extra_kwargs
                if param_name == 'neutralization' and option == 'industry':
                    arm_kwargs = {}
                results.append(self.run_single(
                    config, factor_data, fwd_returns, industry_data,
                    **arm_kwargs))

        return results

    def run_l3(
        self,
        factor_data: Dict[str, pd.DataFrame],
        fwd_returns: pd.DataFrame,
        industry_data: Optional[pd.Series] = None,
        market_cap_data: Optional[pd.DataFrame] = None,
        b3_full_result: Optional[AblationResult] = None,
    ) -> List[AblationResult]:
        """L3 参数消融 (依赖 T3 CUSUM 已完成)

        v3.4.7 接线审计: 只保留 CUSUM 诊断维度
        - CUSUM k/h (OAT: 3 k + 3 h = 6 配置)
        返回 7 个 AblationResult (1 baseline + 6 诊断臂)

        删除 (不可接线/重复覆盖):
        - EWMA halflife/alpha: 属度量层口径, 接入会破坏消融序列比较
        - 5 叉阈值缩放: ADR-042 已删除路由, 无语义
        - winsorize/MAD: 归口到 L4 outlier_method
        - correction_method: 属 compare 层, 不改变臂 IC 序列

        全部 CUSUM 臂只改诊断输出 (cusum_monitors/drift_alerts), ΔIC/ΔSharpe
        恒为 0 — 标记 `_is_trivial=True` 且 `_wiring_status='diagnostic'`.

        v3.4.6: 支持市值口径 (与 L1/L2/B3 对齐); 全部臂统一注入,
        因 L3 不消融中性化方式, 只消融处理参数 — 口径应与 B3 参照一致.
        """
        results = []

        # v3.4.6: 统一转发市值 (仅非 None 注入, 保持既有 monkeypatch 签名兼容)
        extra_kwargs = {}
        if market_cap_data is not None:
            extra_kwargs['market_cap_data'] = market_cap_data

        # B3_full 参照
        if b3_full_result is not None:
            results.append(b3_full_result)
        else:
            b3_config = AblationConfig(name='B3_full', layer='baseline', baseline_level='B3')
            results.append(self.run_single(
                b3_config, factor_data, fwd_returns, industry_data,
                **extra_kwargs))

        # CUSUM k 参数 (OAT: h 固定 5.5, P1-4 修正 — 原组合对改为 OAT)
        # spec §6.2: k ∈ {0.25, 0.5, 0.75}, h=5.5 fixed
        # 命名 L3_cusum_oat_k{k} 以区分 k-OAT 与 h-OAT (避免测试过滤混淆)
        for k in [0.25, 0.5, 0.75]:
            config = AblationConfig(
                name=f'L3_cusum_oat_k{k}',
                layer='L3', baseline_level='B3', cusum_k=k, cusum_h=5.5,
                _is_trivial=True, _wiring_status='diagnostic',
            )
            results.append(self.run_single(
                config, factor_data, fwd_returns, industry_data,
                **extra_kwargs))

        # CUSUM h 参数 (OAT: k 固定 0.5, P1-4 修正)
        # spec §6.2: h ∈ {4.0, 5.5, 7.0}, k=0.5 fixed
        # 命名 L3_cusum_oat_h{h} 以区分 h-OAT 与 k-OAT
        for h in [4.0, 5.5, 7.0]:
            config = AblationConfig(
                name=f'L3_cusum_oat_h{h}',
                layer='L3', baseline_level='B3', cusum_k=0.5, cusum_h=h,
                _is_trivial=True, _wiring_status='diagnostic',
            )
            results.append(self.run_single(
                config, factor_data, fwd_returns, industry_data,
                **extra_kwargs))

        return results

    # -------------------------------------------------------------------------
    # 比较与 BH-FDR
    # -------------------------------------------------------------------------

    def compare(
        self,
        experiment: AblationResult,
        reference: AblationResult,
    ) -> AblationComparison:
        """Ledoit-Wolf HAC + bootstrap 双侧显著性比较

        Sharpe 差: HAC 检验 (主路径) + bootstrap 验证 (辅助).
        IC 差: bootstrap 检验 (主路径).
        综合判定: HAC 显著 AND bootstrap(IC) 显著 → is_significant=True
        """
        # ΔIC 和 ΔSharpe
        delta_ic = (
            experiment.metrics.get('ic_mean', float('nan'))
            - reference.metrics.get('ic_mean', float('nan'))
        )
        delta_sharpe = (
            experiment.metrics.get('sharpe_ls', float('nan'))
            - reference.metrics.get('sharpe_ls', float('nan'))
        )

        # Ledoit-Wolf HAC: Sharpe 差检验 (唯一主路径)
        exp_ls = experiment.ls_return_series
        ref_ls = reference.ls_return_series
        if len(exp_ls) > 0 and len(ref_ls) > 0:
            t_stat_hac, p_value_hac = ledoit_wolf_hac_test(exp_ls, ref_ls)
        else:
            t_stat_hac, p_value_hac = 0.0, 1.0

        # Circular block bootstrap: IC 序列差
        exp_ic = experiment.ic_series
        ref_ic = reference.ic_series
        if len(exp_ic) > 0 and len(ref_ic) > 0:
            p_value_boot, boot_stats = circular_block_bootstrap(
                exp_ic, ref_ic,
                statistic='mean',
                n_bootstrap=self.n_bootstrap,
                block_size=self.block_size,
                seed=self.random_seed,
            )
            if len(boot_stats) > 0:
                ci_low = float(np.percentile(boot_stats, 2.5))
                ci_high = float(np.percentile(boot_stats, 97.5))
            else:
                ci_low, ci_high = float('nan'), float('nan')
        else:
            p_value_boot = 1.0
            ci_low, ci_high = float('nan'), float('nan')

        # Circular block bootstrap: Sharpe 序列差 (P2-2 补全)
        if len(exp_ls) > 0 and len(ref_ls) > 0:
            p_sharpe_boot, sharpe_boot_stats = circular_block_bootstrap(
                exp_ls, ref_ls,
                statistic='sharpe',
                n_bootstrap=self.n_bootstrap,
                block_size=self.block_size,
                seed=self.random_seed,
            )
            if len(sharpe_boot_stats) > 0:
                sharpe_ci_low = float(np.percentile(sharpe_boot_stats, 2.5))
                sharpe_ci_high = float(np.percentile(sharpe_boot_stats, 97.5))
            else:
                sharpe_ci_low, sharpe_ci_high = float('nan'), float('nan')
        else:
            p_sharpe_boot = float('nan')
            sharpe_ci_low, sharpe_ci_high = float('nan'), float('nan')

        # 综合判定: 双侧 p < alpha (P0-1 audit fix: HAC NaN 时仅用 bootstrap)
        # 原逻辑: is_significant = (p_hac < α) AND (p_boot < α)
        # 问题: p_hac=NaN 时 NaN<α=False → 否决 → 全 false
        # 修复: p_hac NaN → 仅用 bootstrap; 两侧都 NaN → False
        hac_ok = (not np.isnan(p_value_hac)) and (p_value_hac < self.alpha)
        boot_ok = (not np.isnan(p_value_boot)) and (p_value_boot < self.alpha)
        if np.isnan(p_value_hac):
            is_significant = boot_ok
        else:
            is_significant = hac_ok and boot_ok

        return AblationComparison(
            experiment=experiment.config.name,
            reference=reference.config.name,
            delta_ic=float(delta_ic) if not np.isnan(delta_ic) else 0.0,
            delta_sharpe=float(delta_sharpe) if not np.isnan(delta_sharpe) else 0.0,
            t_stat_hac=t_stat_hac,
            p_value_hac=p_value_hac,
            bootstrap_ci_low=ci_low,
            bootstrap_ci_high=ci_high,
            p_value_bootstrap=p_value_boot,
            sharpe_bootstrap_ci_low=sharpe_ci_low,
            sharpe_bootstrap_ci_high=sharpe_ci_high,
            p_value_bootstrap_sharpe=p_sharpe_boot,
            is_significant=is_significant,
            # M5 修正: 从 experiment config 传播 trivial 标记
            _is_trivial=getattr(experiment.config, '_is_trivial', False),
        )

    def compare_all(
        self,
        results: List[AblationResult],
        reference: AblationResult,
    ) -> List[AblationComparison]:
        """批量比较 + BH-FDR 校正

        对所有 results vs reference 做 compare, 然后对 p 值列表做 BH-FDR 校正.
        复用 backtest/multiple_testing.py apply_bh_fdr.

        M5 修正: _is_trivial=True 的比较 (默认选项, 与 baseline 相同)
        不参与 BH-FDR 校正, 但仍保留在结果列表中用于完整性报告.
        """
        comparisons = [self.compare(r, reference) for r in results]

        # M5 修正: BH-FDR 仅校正非平凡比较 (排除 _is_trivial)
        non_trivial_indices = [i for i, c in enumerate(comparisons)
                               if not getattr(c, '_is_trivial', False)]
        non_trivial_p_values = []
        for i in non_trivial_indices:
            p = comparisons[i].p_value_bootstrap
            non_trivial_p_values.append(p if not np.isnan(p) else 1.0)

        _, is_sig_bh_non_trivial = apply_bh_fdr(non_trivial_p_values, self.alpha)

        # 更新 is_significant: HAC 显著 AND BH-FDR 校正后 bootstrap 显著
        # trivial 比较的 is_significant 强制为 False (与 baseline 相同, 无显著差异)
        # P0-1ext audit fix: HAC NaN 时仅用 bootstrap (compare_all 同步修复)
        for i, c in enumerate(comparisons):
            if getattr(c, '_is_trivial', False):
                c.is_significant = False
            else:
                nt_idx = non_trivial_indices.index(i)
                sig_bh = is_sig_bh_non_trivial[nt_idx]
                hac_ok = (not np.isnan(c.p_value_hac)) and (c.p_value_hac < self.alpha)
                if np.isnan(c.p_value_hac):
                    c.is_significant = sig_bh
                else:
                    c.is_significant = hac_ok and sig_bh

        return comparisons

    # -------------------------------------------------------------------------
    # 诊断与报告
    # -------------------------------------------------------------------------

    def get_diagnostics(self) -> Dict[str, Any]:
        """获取诊断信息

        Returns:
            {
                'n_experiments': int,
                'total_runtime_sec': float,
                'base_config': dict,
                'alpha': float,
                'n_bootstrap': int,
                'block_size': int,
                'results_summary': List[dict],
            }
        """
        total_runtime = sum(r.runtime_sec for r in self._results)

        results_summary = []
        for r in self._results:
            results_summary.append({
                'name': r.config.name,
                'layer': r.config.layer,
                'ic_mean': r.metrics.get('ic_mean', float('nan')),
                'icir': r.metrics.get('icir', float('nan')),
                'sharpe_ls': r.metrics.get('sharpe_ls', float('nan')),
                'runtime_sec': r.runtime_sec,
            })

        return {
            'n_experiments': len(self._results),
            'total_runtime_sec': total_runtime,
            'base_config': str(self.base_config),
            'alpha': self.alpha,
            'n_bootstrap': self.n_bootstrap,
            'block_size': self.block_size,
            'results_summary': results_summary,
        }

    def generate_report(
        self,
        results: List[AblationResult],
        comparisons: List[AblationComparison],
    ) -> str:
        """生成 Markdown 消融报告

        报告结构 (规格 §7.4):
        1. 标题 + 元信息 (alpha, n_bootstrap, 实验数)
        2. Baseline 阶梯表 (B0-B3 + IC/ICIR/Sharpe/MaxDD/HitRate)
        3. L1 组件消融表 (5 模块 + ΔIC + ΔSharpe + p_HAC + p_Boot + 显著性)
        4. L2 路由消融表 (2 臂 + 可选参照)
        5. L3 参数消融表 (~25 配置)
        6. L4 前置处理 OAT 表 (~20 配置)
        7. 排序保持性 ρ_step 表 (5 步骤)
        8. 正交化诊断表 (condition_number + VRR)
        9. 诚实立场声明
        10. 学术依据
        """
        from datetime import datetime

        lines: List[str] = []
        lines.append("# Ablation Study Report")
        lines.append("")
        lines.append(f"> **生成时间**: {datetime.now().isoformat()}")
        lines.append(f"> **alpha**: {self.alpha}, **n_bootstrap**: {self.n_bootstrap}")
        lines.append(f"> **Experiments**: {len(results)}, **Comparisons**: {len(comparisons)}")
        lines.append("")

        # 比较结果按实验名索引
        comp_by_exp: Dict[str, AblationComparison] = {
            c.experiment: c for c in comparisons
        }

        def _fmt(val: Any, prec: int = 4) -> str:
            """格式化浮点数, 处理 NaN/None"""
            if val is None:
                return "N/A"
            try:
                f = float(val)
            except (TypeError, ValueError):
                return "N/A"
            if np.isnan(f):
                return "N/A"
            return f"{f:.{prec}f}"

        def _sig_mark(c: Optional[AblationComparison]) -> str:
            """显著性标记 (BH-FDR 校正后)"""
            if c is None:
                return ""
            return "✓" if c.is_significant else "✗"

        # ── 1. Baseline 阶梯 ──
        baseline_results = [r for r in results if r.config.layer == 'baseline']
        if baseline_results:
            lines.append("## 1. Baseline 阶梯 (B0-B3)")
            lines.append("")
            lines.append("| Name | IC Mean | ICIR | Sharpe | MaxDD | HitRate |")
            lines.append("|------|---------|------|--------|-------|---------|")
            for r in baseline_results:
                m = r.metrics
                lines.append(
                    f"| {r.config.name} | {_fmt(m.get('ic_mean'))} | "
                    f"{_fmt(m.get('icir'), 3)} | {_fmt(m.get('sharpe_ls'), 3)} | "
                    f"{_fmt(m.get('max_drawdown'), 3)} | {_fmt(m.get('hit_rate'), 3)} |"
                )
            lines.append("")

        # ── 2-5. L1-L4 消融表 ──
        layer_titles = {
            'L1': '2. L1 组件消融',
            'L2': '3. L2 路由消融',
            'L3': '4. L3 参数消融',
            'L4': '5. L4 前置处理 OAT',
        }
        for layer, title in layer_titles.items():
            layer_results = [r for r in results if r.config.layer == layer]
            if not layer_results:
                continue
            lines.append(f"## {title}")
            lines.append("")
            lines.append(
                "| Name | IC Mean | ICIR | Sharpe | "
                "ΔIC | ΔSharpe | p_HAC | p_Boot | Sig | Wiring |"
            )
            lines.append(
                "|------|---------|------|--------|"
                "-----|---------|-------|--------|-----|--------|"
            )
            for r in layer_results:
                m = r.metrics
                c = comp_by_exp.get(r.config.name)
                lines.append(
                    f"| {r.config.name} | {_fmt(m.get('ic_mean'))} | "
                    f"{_fmt(m.get('icir'), 3)} | {_fmt(m.get('sharpe_ls'), 3)} | "
                    f"{_fmt(c.delta_ic) if c else 'N/A'} | "
                    f"{_fmt(c.delta_sharpe) if c else 'N/A'} | "
                    f"{_fmt(c.p_value_hac) if c else 'N/A'} | "
                    f"{_fmt(c.p_value_bootstrap) if c else 'N/A'} | "
                    f"{_sig_mark(c)} | "
                    f"{getattr(r.config, '_wiring_status', 'wired')} |"
                )
            lines.append("")

        # ── 6. 排序保持性 ρ_step ──
        # v3.4.4: decoupler 列仅在结果含该步骤时追加 (dynamic_ab)
        rho_steps = list(self.L1_MODULES)
        if any('decoupler' in r.rho_step for r in results):
            rho_steps.extend(self.DYNAMIC_L1_MODULES)

        lines.append("## 6. 排序保持性 ρ_step")
        lines.append("")
        lines.append("| Experiment | " + " | ".join(rho_steps) + " |")
        lines.append(
            "|------------|" + "|".join("--------" for _ in rho_steps) + "|"
        )
        for r in results:
            rho = r.rho_step
            values = " | ".join(
                _fmt(rho.get(step, float('nan')), 3) for step in rho_steps
            )
            lines.append(f"| {r.config.name} | {values} |")
        lines.append("")
        if 'decoupler' in rho_steps:
            lines.append(
                "> 注: `decoupler` 列为 Dynamic 管道「插补后 → 解耦后」的合并排序"
                "变化 (含截面中性化 + AR); AR 的独立贡献以 `L1_decoupler_off` vs "
                "`L1_dynamic_ref` 的 ΔIC/ΔSharpe 为准。"
            )
            lines.append("")
        if any(r.n_factors > 1 for r in results):
            # P-052: 多因子聚合口径注记 (不改表头/列)
            lines.append(
                "> 注: 多因子 ρ_step 为因子近似等权均值（跳过不可测因子；"
                "有效因子数见逐因子明细）；明细见 `rho_step_by_factor` / JSON 工件，"
                "最坏链可由明细取 min。"
            )
            lines.append("")

        # ── 7. 正交化诊断 ──
        lines.append("## 7. 正交化诊断")
        lines.append("")
        lines.append("| Experiment | condition_number | VRR |")
        lines.append("|------------|-----------------|-----|")
        for r in results:
            diag = r.ortho_diagnostics
            lines.append(
                f"| {r.config.name} | "
                f"{_fmt(diag.get('condition_number', float('nan')), 3)} | "
                f"{_fmt(diag.get('vrr_mean', float('nan')), 3)} |"
            )
        lines.append("")

        # ── 8. 诚实立场声明 ──
        lines.append("## 8. 诚实立场声明")
        lines.append("")
        lines.append("- 消融可能暴露负面结果 (路由无效/模块无贡献/参数不敏感)")
        lines.append("- 若消融发现模块无贡献, §6.4.2 评定将诚实降级")
        lines.append("- 若消融发现模块有正贡献, §6.4.2 评定将升级")
        lines.append("- BH-FDR 校正已应用于多重比较, 控制假发现率 (FDR)")
        lines.append("")

        # ── 9. 学术依据 ──
        lines.append("## 9. 学术依据")
        lines.append("")
        lines.append(
            "- Ledoit, O. & Wolf, M. (2008). Robust performance hypothesis "
            "testing with the Sharpe ratio. J. Empirical Finance 15(5):850-859."
        )
        lines.append(
            "- Politis, D. & Romano, J. (1992). A Circular Block Resampling "
            "Procedure for Stationary Data."
        )
        lines.append(
            "- Benjamini, Y. & Hochberg, Y. (1995). Controlling the False "
            "Discovery Rate. JRSS-B 57(1):289-300."
        )

        return '\n'.join(lines)
