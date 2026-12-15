"""Layer 3 真实 A 股数据验证 — FactorHealthDiagnoser on 3 real factors"""
import os, sys, numpy as np, pandas as pd

_HERE = os.path.dirname(os.path.abspath(__file__))
_PROJECT_ROOT = os.path.dirname(_HERE)          # 仓库根（也是包目录）
_REPO_PARENT = os.path.dirname(_PROJECT_ROOT)   # 包父目录，供 import factor_pipeline
for _path in (_PROJECT_ROOT, _REPO_PARENT):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from factor_pipeline.modules.factor_health import FactorHealthDiagnoser

DATA_ROOT = r"E:\Ashare_data"
CONVERTED_ROOT = os.path.join(DATA_ROOT, "_converted")
N_PERIODS, TOP_N = 231, 100


def _read_pickle_with_guidance(path, label="换手率数据"):
    if not os.path.exists(path):
        print(f"[ERROR] {label} 不存在: {path}")
        print("        处理: 请确认数据目录与文件名；本脚本不会跳过该因子。")
        sys.exit(2)
    try:
        return pd.read_pickle(path)
    except Exception as exc:
        print(f"[ERROR] {label} 读取失败: {path}")
        print(f"        异常: {type(exc).__name__}: {exc}")
        print(f"        诊断: 若该 pickle 由更高版本 pandas 写出（疑似 pandas>=3），当前 pandas {pd.__version__} "
              "仅保证读取当前或上一主版本写出的 pickle。")
        print("        处理: 可先运行 python scripts/convert_legacy_pickles.py（默认输出 parquet 到 _converted/，"
              "--format pickle 可生成兼容 pickle），或用 pandas>=3 重新导出 / 提供等价 CSV/pickle 后重跑；"
              "本脚本不会静默跳过 turnover 因子。")
        sys.exit(2)


def load_turnover(converted_root=CONVERTED_ROOT, data_root=DATA_ROOT):
    """优先读 _converted parquet；不存在回退原 pkl；缺失/不可读 exit 2。"""
    parquet_path = os.path.join(converted_root, "price_volume_factors",
                                "UTR_turnover.parquet")
    if os.path.exists(parquet_path):
        try:
            return pd.read_parquet(parquet_path)
        except Exception as exc:
            print(f"[ERROR] 换手率数据 读取失败: {parquet_path}")
            print(f"        异常: {type(exc).__name__}: {exc}")
            print("        处理: 可运行 python scripts/convert_legacy_pickles.py --force 重新生成 _converted parquet；"
                  "本脚本不会静默跳过 turnover 因子。")
            sys.exit(2)
    return _read_pickle_with_guidance(
        os.path.join(data_root, "price_volume_factors", "UTR_turnover.pkl"),
        "换手率数据",
    )


def main():
    print("Loading A-share data...")
    returns = pd.read_pickle(os.path.join(DATA_ROOT, "market_data", "stock_return.pkl"))
    mv = pd.read_csv(os.path.join(DATA_ROOT, "market_data", "market_value.csv"), index_col=0)
    if len(returns) > N_PERIODS:
        returns = returns.iloc[-N_PERIODS:]
        mv = mv.iloc[-N_PERIODS:]
    latest_mv = mv.iloc[-1]
    top_stocks = latest_mv.dropna().sort_values(ascending=False).head(TOP_N).index.tolist()
    available = returns.columns.intersection(top_stocks).tolist()
    returns = returns[available]

    # Build 3 factors
    ret_filled = returns.ffill(limit=5)
    log_ret = np.log(1 + ret_filled.clip(-0.5, 0.5))
    fw = returns.shift(-1)

    factors = {
        'momentum_1m': log_ret.rolling(21, min_periods=10).sum().iloc[21:],
        'volatility_1m': returns.rolling(21).std().iloc[21:] * np.sqrt(252),
        'turnover': load_turnover().pipe(
            lambda d: d.sort_index() if hasattr(d.index, 'sort_values') else d
        ).reindex(columns=available).reindex(returns.index, method='ffill').iloc[21:],
    }

    # Align
    common_idx = None
    for v in factors.values():
        common_idx = v.index if common_idx is None else common_idx.intersection(v.index)
    fw = fw.loc[common_idx, available]
    for k in factors:
        factors[k] = factors[k].loc[common_idx, available]

    print(f"\n{'='*75}")
    print("Layer 3 Factor Health Diagnosis — Real A-share (3 factors)")
    print(f"{'='*75}")

    diag = FactorHealthDiagnoser(bandwidth=24, alpha=0.05)

    for name in sorted(factors.keys()):
        factor_df = factors[name]
        fwd_df = fw
        result = diag.diagnose(factor_df, fwd_df, return_type='unknown')
        print(f"\n{name}:")
        print(f"  Combined diagnosis:  {result['diagnosis']}")
        print(f"  Premium health:      {result['premium_health']}")
        print(f"  Premium mean:        {result['premium_mean']:.6f}")
        print(f"  Premium std:         {result['premium_std']:.6f}")
        print(f"  Breakpoint detected: {result['has_breakpoint']}")
        if result.get('breakpoint_idx'):
            print(f"  Breakpoint at t=     {result['breakpoint_idx']}")
            print(f"  Pre-BP mean:         {result['mean_premium_pre_bp']:.6f}")
            print(f"  Post-BP mean:        {result['mean_premium_post_bp']:.6f}")
        if result.get('half_life'):
            print(f"  Half-life:           {result['half_life']:.1f} months")
        print(f"  F_max:               {result['chow_max_stat']:.1f}")

    print(f"\n{'='*75}")
    print("Verification complete.")


if __name__ == '__main__':
    main()
