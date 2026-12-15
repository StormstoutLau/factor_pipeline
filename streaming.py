# -*- coding: utf-8 -*-
"""P-018 因子管线流式通道（opt-in，默认不启用）。

设计契约见 ``spec/p018-factor-pipeline-streaming/DESIGN.md`` v1.3。

能力边界：
    - 仅支持 static 五步（``ffill_ts`` / ``percentile`` / 中性化 / ``rank`` / ``z_score``）；
    - 正交化、GARCH 白化、dynamic 管线、``robust|min_max|quantile`` 一律显式拒绝
      （抛 :class:`StreamingUnsupportedError`，不静默降级为批量）。

诊断边界：
    - 本通道**不写** ``_intermediate_data``，不供 ``_collect_rho_steps`` / CUSUM 使用；
    - 需要中间数据诊断时请走批量入口 ``fit()`` + ``transform()``。

数值契约：
    - 入参 ``panel`` 为 **dates × stocks**（索引为交易日，唯一且单调递增）；
    - 输出与批量 ``transform`` 逐位一致（见 ``tests/test_p018_streaming.py``）；
    - ``keep_intermediate=False`` 时 fit 侧零中间副本（``pipelines_v2.py`` 的开关）。

已知非数值差异：
    - ``NeutralizerAdapter.transform`` 每次调用会重置 ``_ar_r2_history`` 并在调用末尾做
      一次跨日聚合的 AR F-test 判定；逐期调用会把该聚合窗口降为「块内」，因此
      **告警频率/口径与批量路径不同**，但数值输出不受影响（INV-3 仍成立）。
    - ``dynamic_ab`` 模式下传 ``keep_intermediate=False`` 会被 ``**kwargs`` 静默吞掉
      （不报错、不生效）；本通道在入口按 ``pipe_type != 'static'`` 拒绝，故不会产出错误结果。
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Dict, Iterator, Optional, Tuple

import numpy as np
import pandas as pd

from .adapters.imputer import ImputerAdapter
from .adapters.neutralizer import NeutralizerAdapter
from .adapters.processing import ProcessingAdapter


class StreamingUnsupportedError(ValueError):
    """配置命中流式通道不支持项（显式失败，禁止静默降级为批量）。"""


@dataclass(frozen=True)
class StreamingLimits:
    """流式通道的能力边界（DESIGN §6；六字段）。"""

    allowed_imputer: str = 'ffill_ts'
    allowed_outlier: str = 'percentile'
    allowed_transform: str = 'rank'
    allowed_standardize: str = 'z_score'
    allow_garch: bool = False
    allow_orthogonalization: bool = False


@dataclass
class StreamingReport:
    """逐期执行的轻量诊断（只存计数，不驻留面板）。"""

    n_periods: int = 0
    window: int = 0
    n_stocks: int = 0
    ffill_filled_cells: int = 0
    median_filled_cells: int = 0
    zero_filled_cells: int = 0
    peak_block_bytes: int = 0  # 理论值 window × N × 8（非实测峰值）
    input_dtype_cast: bool = False


def iter_periods(
    panel: pd.DataFrame,
    window: int = 1,
) -> Iterator[Tuple[pd.Timestamp, pd.DataFrame]]:
    """按行逐期切分面板（连续、不重叠，保留原 index/columns）。

    Args:
        panel: dates × stocks 面板。
        window: 每批行数（1 = 严格逐期；W > 1 = 按 W 行分批）。

    Yields:
        ``(末行日期, 行块)``。

    Raises:
        StreamingUnsupportedError: 入参非 DataFrame、``window < 1``、
            index 非唯一或非单调递增。
    """
    if not isinstance(panel, pd.DataFrame):
        raise StreamingUnsupportedError(
            f"panel 必须是 pandas.DataFrame（dates × stocks），实际 {type(panel).__name__}"
        )
    if not isinstance(window, int) or window < 1:
        raise StreamingUnsupportedError(f"window 必须为 >= 1 的整数，实际 {window!r}")
    if not panel.index.is_unique:
        raise StreamingUnsupportedError("panel.index 存在重复标签，流式通道要求唯一索引")
    if not panel.index.is_monotonic_increasing:
        raise StreamingUnsupportedError("panel.index 必须单调递增（dates × stocks 契约）")

    n_rows = len(panel)
    for start in range(0, n_rows, window):
        stop = min(start + window, n_rows)
        yield panel.index[stop - 1], panel.iloc[start:stop]


@dataclass
class FfillCarry:
    """``ffill_ts`` 的跨期状态：每股「最近一个非 NaN 的**原始**值」。

    只存原始值，不存中位数/0 填充后的值 —— 否则会把插补值当作历史值传播，
    与批量 ``X.ffill(axis=0)``（``adapters/imputer.py#L143``）不等价。

    前置：行块按时间升序、carry 行置于块首（``ffill`` 为位置序）；
    由 :func:`iter_periods` 保证。
    """

    imputer: Optional[ImputerAdapter] = None
    last_valid: Optional[pd.Series] = None

    def apply(self, block: pd.DataFrame, report: Optional[StreamingReport] = None) -> pd.DataFrame:
        """块内 ffill → 用 carry 补块首缺失 → 当期截面中位数 → 0。"""
        if self.imputer is None:
            raise StreamingUnsupportedError("FfillCarry 未绑定 ImputerAdapter 实例")

        has_carry = self.last_valid is not None and bool(self.last_valid.notna().any())
        if not has_carry:
            filled = self.imputer._transform_ffill_ts(block)
        else:
            carry_row = pd.DataFrame(
                [self.last_valid.reindex(block.columns).to_numpy()],
                columns=block.columns,
            )
            # ignore_index=True：避免 carry 行与块首行标签重复（重复标签会破坏
            # _transform_ffill_ts 内部 `.T.fillna(row_medians)` 的标签对齐）
            combined = pd.concat([carry_row, block], ignore_index=True)
            filled = self.imputer._transform_ffill_ts(combined).iloc[1:].copy()
            filled.index = block.index

        if report is not None:
            self._count(block, report)
        return filled

    def update(self, raw_block: pd.DataFrame) -> None:
        """用**原始**（未填充）块更新状态：每股取块内最后一个非 NaN，缺则保留旧值。"""
        if raw_block is None or raw_block.empty:
            return
        tail = raw_block.ffill().iloc[-1]
        if self.last_valid is None:
            self.last_valid = tail
        else:
            self.last_valid = tail.combine_first(self.last_valid.reindex(tail.index))

    def _count(self, raw_block: pd.DataFrame, report: StreamingReport) -> None:
        """统计三类填充格数（仅诊断，不参与数值计算）。"""
        na_before = int(raw_block.isna().sum().sum())
        within = raw_block.ffill()
        na_after_within = int(within.isna().sum().sum())
        report.ffill_filled_cells += na_before - na_after_within

        if self.last_valid is not None and bool(self.last_valid.notna().any()):
            carried = within.fillna(self.last_valid.reindex(within.columns))
        else:
            carried = within
        report.ffill_filled_cells += na_after_within - int(carried.isna().sum().sum())

        na_mask = carried.isna().to_numpy()
        row_has_value = carried.notna().any(axis=1).to_numpy()[:, None]
        report.median_filled_cells += int((na_mask & row_has_value).sum())
        report.zero_filled_cells += int((na_mask & ~row_has_value).sum())


def _assert_supported(
    sub_pipeline: object,
    limits: Optional[StreamingLimits] = None,
) -> Optional[ImputerAdapter]:
    """校验 steps 白名单，返回需要 carry 的 imputer 实例（无则 ``None``）。

    判定一律读 **adapter 实例属性**（``ProcessingAdapter`` 在构造期已把
    standardization 的 ``'auto'`` 归一为 ``'z_score'``）；``NeutralizerAdapter``
    没有 ``method``/``strategy``，故按 ``isinstance`` 识别。
    """
    limits = limits or StreamingLimits()
    imputer: Optional[ImputerAdapter] = None

    for name, step in sub_pipeline.steps:
        if name == 'imputer':
            if not isinstance(step, ImputerAdapter):
                raise StreamingUnsupportedError(
                    f"step 'imputer' 类型不支持：{type(step).__name__}"
                )
            if getattr(step, 'enabled', True):
                if getattr(step, 'strategy', None) != limits.allowed_imputer:
                    raise StreamingUnsupportedError(
                        f"插补策略不支持：{getattr(step, 'strategy', None)!r}"
                        f"（仅支持 {limits.allowed_imputer!r}）"
                    )
                imputer = step
        elif name == 'outlier':
            if not isinstance(step, ProcessingAdapter) or step.method != limits.allowed_outlier:
                raise StreamingUnsupportedError(
                    f"去极值方法不支持：{getattr(step, 'method', None)!r}"
                    f"（仅支持 {limits.allowed_outlier!r}）"
                )
        elif name == 'neutralize':
            if not isinstance(step, NeutralizerAdapter):
                raise StreamingUnsupportedError(
                    f"step 'neutralize' 类型不支持：{type(step).__name__}"
                )
        elif name == 'transform':
            if not isinstance(step, ProcessingAdapter) or step.method != limits.allowed_transform:
                raise StreamingUnsupportedError(
                    f"变换方法不支持：{getattr(step, 'method', None)!r}"
                    f"（仅支持 {limits.allowed_transform!r}）"
                )
        elif name == 'standardize':
            if not isinstance(step, ProcessingAdapter) or step.method != limits.allowed_standardize:
                raise StreamingUnsupportedError(
                    f"标准化方法不支持：{getattr(step, 'method', None)!r}"
                    f"（仅支持 {limits.allowed_standardize!r}）"
                )
        else:
            raise StreamingUnsupportedError(
                f"流式通道不支持 step {name!r}（支持：imputer/outlier/neutralize/transform/standardize）"
            )

    return imputer


def transform_static_streaming(
    sub_pipeline: object,
    panel: pd.DataFrame,
    *,
    window: int = 60,
    sink: Optional[Callable[[pd.Timestamp, pd.DataFrame], None]] = None,
    report: Optional[StreamingReport] = None,
) -> pd.DataFrame:
    """在已 fit 的 ``StaticFactorPipeline`` 上逐期执行五步。

    Args:
        sub_pipeline: 已 fit 的 StaticFactorPipeline（steps 需通过白名单）。
        panel: dates × stocks 面板。
        window: 每批行数（内存上界 O(window × N)）。
        sink: 可选落盘回调；提供时逐块写出并返回空 DataFrame。
        report: 可选诊断容器（只累计计数）。

    Returns:
        与 ``sub_pipeline.transform(panel)`` 逐位一致的输出；``sink`` 模式下为空表。

    Raises:
        StreamingUnsupportedError: 未 fit、steps 命中不支持项。
        RuntimeError: 输出列与输入列不一致（内部一致性断言）。
    """
    if not getattr(sub_pipeline, 'is_fitted', False):
        raise StreamingUnsupportedError("子管线未 fit：请先 fit(...) 再走流式通道")

    imputer = _assert_supported(sub_pipeline)
    rep = report if report is not None else StreamingReport()
    rep.window = int(window)

    df = panel
    if not all(dtype == np.float64 for dtype in df.dtypes):
        # 批量路径在「全步骤停用」时可能保留输入 dtype；流式输出恒为 float64，
        # 故先显式转换并记录（INV-5 第二支）
        df = df.astype(np.float64)
        rep.input_dtype_cast = True

    n_rows, n_cols = df.shape
    rep.n_stocks = int(n_cols)
    rep.peak_block_bytes = int(min(window, max(n_rows, 1)) * n_cols * 8)

    carry = FfillCarry(imputer=imputer) if imputer is not None else None
    out = None if sink is not None else np.empty((n_rows, n_cols), dtype=np.float64)

    offset = 0
    for end_date, block in iter_periods(df, window):
        raw_block = block
        current = block
        for name, step in sub_pipeline.steps:
            if name == 'imputer' and carry is not None:
                current = carry.apply(current, report=rep)
            else:
                current = step.transform(current)

        if list(current.columns) != list(df.columns):
            raise RuntimeError(
                "流式输出列与输入列不一致："
                f"{list(current.columns)[:5]} vs {list(df.columns)[:5]}"
            )

        if sink is not None:
            sink(end_date, current)
        else:
            stop = offset + len(current)
            out[offset:stop, :] = current.to_numpy(dtype=np.float64)
            offset = stop

        if carry is not None:
            carry.update(raw_block)
        rep.n_periods += 1

    if sink is not None:
        return pd.DataFrame(index=df.index[:0], columns=df.columns)

    return pd.DataFrame(out, index=df.index, columns=df.columns)


def transform_pipeline_streaming(
    pipeline: object,
    factor_data: Dict[str, pd.DataFrame],
    *,
    window: int = 60,
    sink: Optional[Callable[[str, pd.Timestamp, pd.DataFrame], None]] = None,
    reports: Optional[Dict[str, StreamingReport]] = None,
) -> Dict[str, pd.DataFrame]:
    """多因子流式编排（仅 static 子管线，且要求无 ``post_transform_hooks``）。

    Raises:
        StreamingUnsupportedError: ``post_transform_hooks`` 非空（正交化不在通道内）、
            子管线缺失或非 ``static``。
    """
    hooks = getattr(pipeline, 'post_transform_hooks', None)
    if hooks:
        raise StreamingUnsupportedError(
            "流式通道不支持 post_transform_hooks（正交化接口未就绪，见 RESEARCH F-3）"
        )

    results: Dict[str, pd.DataFrame] = {}
    for name, data in factor_data.items():
        pipes = getattr(pipeline, 'factor_pipelines', {}).get(name)
        if not pipes:
            raise StreamingUnsupportedError(
                f"因子 {name!r} 无已 fit 的子管线：请先用 pipeline_mode='unified' 调 fit()"
            )
        if len(pipes) != 1 or 'static' not in pipes:
            raise StreamingUnsupportedError(
                f"因子 {name!r} 的子管线类型为 {sorted(pipes)}，流式通道仅支持 static"
            )

        rep = StreamingReport()
        if reports is not None:
            reports[name] = rep

        factor_sink = None
        if sink is not None:
            def factor_sink(end_date, block, _name=name):  # noqa: E306 - 闭包绑定因子名
                sink(_name, end_date, block)

        results[name] = transform_static_streaming(
            pipes['static'], data, window=window, sink=factor_sink, report=rep,
        )

    return results
