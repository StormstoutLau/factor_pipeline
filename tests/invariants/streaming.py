# -*- coding: utf-8 -*-
"""I14：streaming 通道与批量 transform 逐位等价（P-018）。"""
import numpy as np
import pandas as pd

from factor_pipeline.pipelines_v2 import FactorProcessingPipelineV2, PipelineV2Config
from factor_pipeline.streaming import transform_static_streaming

from .registry import Invariant, register


def check_i14(panel):
    T, N = panel.close.shape
    t_sub = min(60, T)
    n_sub = min(15, N)
    dates = pd.to_datetime(panel.dates[:t_sub])
    codes = panel.codes[:n_sub]
    df = pd.DataFrame(panel.factor[:t_sub, :n_sub], index=dates, columns=codes)
    industry = pd.Series(panel.industry[:n_sub], index=codes)
    mktcap = pd.DataFrame(
        np.tile(panel.mktcap[:n_sub], (t_sub, 1)), index=dates, columns=codes)
    pipe = FactorProcessingPipelineV2(PipelineV2Config())
    pipe.fit({'f1': df}, industry_data=industry, market_cap_data=mktcap,
             keep_intermediate=False)
    sub = pipe.factor_pipelines['f1']['static']
    a = sub.transform(df).to_numpy(dtype=float)
    b = transform_static_streaming(sub, df, window=20).to_numpy(dtype=float)
    if not np.isfinite(a).any():
        return False, "vacuous: batch transform 全 NaN"
    same = (a == b) | (np.isnan(a) & np.isnan(b))
    if not same.all():
        r, c = (int(v) for v in np.argwhere(~same)[0])
        return False, "first_diff=(%d,%d) expected=%r actual=%r" % (
            r, c, a[r, c], b[r, c])
    return True, "streaming == batch (T=%d,N=%d,window=20)" % (t_sub, n_sub)


register(Invariant("I14_streaming_batch_equivalence", "streaming",
                   "equivalence", "clean", check_i14))
