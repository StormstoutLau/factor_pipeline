# -*- coding: utf-8 -*-
"""v3.8.1 分钟面板编排（E1 日频层 / E2 分钟层）。

设计依据：DESIGN_V3.8.1 W1-W10；实施依据：EXECUTION_V3.8.1 §2.3。
禁止边：本模块不 import ``scripts``；日频组合面板由脚本注入。
"""
import hashlib
import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

import numpy as np
import pandas as pd

from ..core.decay import estimate_rho
from ..core.impact import (C_R2_MIN, C_RANGE, LinearImpact, LogImpact,
                           PowerImpact, SqrtImpact, cross_val_rmse, fit_r2,
                           select_models, temporary_share)
from ..ports import CalibrationUnavailable
from .loaders import (MAX_STOCK_CODE, MIN_STOCK_CODE, MinuteDayAggregate,
                      MinuteLoader, has_pyarrow)
from .runner import fit_lambda_hac

__all__ = ["DailyRef", "PanelCoverage", "MinutePanelBuilder",
           "build_daily_panels", "assemble_panels", "coverage_gate",
           "force_coverage_warning", "daily_sigma", "rolling_adv",
           "PARTIAL_MIN_DAYS", "SAMPLE_CAP", "FEE_BPS", "COST_HORIZONS",
           "COMMISSION_BPS", "STAMP_BPS", "TRANSFER_BPS"]

PARTIAL_MIN_DAYS = 20          # 文件数 < 交易日数但 >= 20 -> partial
SAMPLE_CAP = 200000            # 观测样本上限
FEE_BPS = 10.0                 # 双边费率近似（bps/边；v3.14.0 分项见下）
COST_HORIZONS = (5, 10, 20)    # cost(h) 输出口径（与报告一致）
# v3.14.0 P-046 D14：FEE_BPS 分项（与 INV-1 恒等，T046-7 锁定）
COMMISSION_BPS = 2.5           # 佣金 bps/边（典型协商费率万 2.5）
STAMP_BPS = 5.0                # 印花税 bps，卖出单边（2023-08-28 减半后）
TRANSFER_BPS = 0.1             # 过户费 bps/边（2022-04-29 起 0.01‰ 双向）


def daily_sigma(price, open_, window=21):
    """日内收益（price/open-1）的滚动 std（P-046 D2，与标定 ret_day 同源）。"""
    ret = price / open_ - 1.0
    return ret.rolling(int(window),
                       min_periods=max(1, int(window) // 2)).std()


def rolling_adv(amount, window=21):
    """ADV 滚动均额（P-046 D9，窗口由 cfg.adv_window_days 接线）。"""
    return amount.where(amount > 0).rolling(
        int(window), min_periods=max(1, int(window) // 2)).mean()


def _predict_bps(model, params, p, sigma):
    """单点冲击预测 → bps；异常/非有限回退 0.0（与旧实现逐位一致）。"""
    try:
        prediction = model.predict(np.array([float(p)]), float(sigma), params)
        value = float(np.asarray(prediction, dtype=float).ravel()[0])
    except (ValueError, TypeError, IndexError):
        return 0.0
    return abs(value) * 1e4 if np.isfinite(value) else 0.0
IMPL_MIN = 0.95                # 覆盖度门禁：月中位
MONTH_MIN = 0.90               # 覆盖度门禁：单月最差
MODELS = (SqrtImpact(), LinearImpact(), LogImpact(), PowerImpact())


@dataclass
class DailyRef(object):
    """日频参考（由脚本注入；panels 不读盘）。"""

    adv: Optional[pd.DataFrame] = None            # 月频 ADV（元）
    universe: Optional[pd.DataFrame] = None       # 月频非空股票
    industry: Optional[pd.DataFrame] = None       # 月频行业
    mv_rank: Optional[pd.DataFrame] = None        # 月频规模五分位 1..5
    days_by_month: Optional[Dict[str, int]] = None
    # v399 P-008（D1/D3）：逐日行数与交易日列表；默认 None 保持向后兼容
    rows_by_day: Optional[Dict[str, int]] = None
    dates_by_month: Optional[Dict[str, List[str]]] = None


@dataclass
class PanelCoverage(object):
    """覆盖度门禁工件（W6）。"""

    window: tuple
    months: list
    partial_months: list
    missing_months: list
    stock_median: float
    universe_ratio: dict
    limit_lock_ratio: float
    board_counts: dict
    ratio_raw: dict = field(default_factory=dict)   # v3.9.4：原式披露（可 >1）

    def as_dict(self):
        return {"window": list(self.window),
                "months": list(self.months),
                "partial_months": list(self.partial_months),
                "missing_months": list(self.missing_months),
                "stock_median": float(self.stock_median),
                "universe_ratio": dict(self.universe_ratio),
                "ratio_raw": dict(self.ratio_raw),
                "limit_lock_ratio": float(self.limit_lock_ratio),
                "board_counts": dict(self.board_counts)}


def _month_range(lo, hi):
    y, m = int(lo[:4]), int(lo[5:7])
    ey, em = int(hi[:4]), int(hi[5:7])
    out = []
    while (y, m) <= (ey, em):
        out.append("%04d-%02d" % (y, m))
        m += 1
        if m > 12:
            y, m = y + 1, 1
    return out


def _board(code6):
    if code6.startswith(("600", "601", "603", "605")):
        return "沪主板"
    if code6.startswith(("000", "001", "002", "003")):
        return "深主板"
    if code6.startswith(("300", "301")):
        return "创业板"
    if code6.startswith("688"):
        return "科创板"
    return "其他"


def _cell(row, key):
    if row is None:
        return None
    try:
        value = row.get(key)
    except AttributeError:
        return None
    if value is None:
        return None
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    return value


def _pct(a, b):
    """(a - b) / b * 100，保留 2 位；b<=0 返回 None。"""
    if b is None or b <= 0:
        return None
    return round((float(a) - float(b)) / float(b) * 100.0, 2)


def _alignment_warnings(align):
    """P-008 非阻断 warning（纯函数；DESIGN §4.4 token 契约）。"""
    if not align:
        return []
    if not align.get("daily_rows_available"):
        return ["data_alignment_partial: 缺少日频逐日行数，仅记录分钟侧"]
    out = []
    outliers = align.get("outlier_days") or []
    if outliers:
        out.append("data_alignment_truncation: " + "; ".join(
            "%s (%+.2f%%)" % (o["date"], o["diff_pct"]) for o in outliers))
    missing = align.get("missing_minute_days") or []
    if missing:
        out.append("data_alignment_missing_day: " + "; ".join(
            "%s (daily=%d)" % (m["date"], m["daily"]) for m in missing))
    return out


def _sample_indices(p, sigma, cap):
    if p.size <= cap:
        return np.arange(p.size)
    order = np.lexsort((sigma, p))
    take = np.linspace(0, order.size - 1, int(cap)).astype(np.int64)
    return order[np.unique(take)]


def _fit_impact(p, impact, sigma):
    """与 runner 同一观测样本、同一 ``fit`` 实现（S1）。"""
    cv = cross_val_rmse(list(MODELS), p, impact, sigma)
    primary, tied = select_models(cv)
    fitted = {}
    for model in MODELS:
        try:
            fitted[model.name] = model.fit(p, impact, sigma)
        except ValueError:
            fitted[model.name] = None
    model = dict((m.name, m) for m in MODELS).get(primary)
    params = fitted.get(primary)
    r2 = None
    ident = True
    if primary == "sqrt" and params and model is not None:
        try:
            pred = model.predict(p, sigma, params)
            r2 = float(fit_r2(pred, impact))
            c_val = float(params["c"])
            ident = bool(r2 >= C_R2_MIN
                         and C_RANGE[0] <= c_val <= C_RANGE[1])
        except (ValueError, TypeError, KeyError):
            r2, ident = None, False
    return {"primary": primary,
            "params": params,
            "r2": r2,
            "identifiable": ident,
            "sigma_median": float(np.median(sigma)),
            "cv_rmse": {k: (None if not np.isfinite(v) else float(v))
                        for k, v in cv.items()},
            "tied": list(tied)}


class MinutePanelBuilder(object):
    """分钟层面板构建（λ 回归 / 填充 / 观测样本 / 覆盖度 / panel_hash）。"""

    def __init__(self, cfg, loader=None, daily=None, cache_dir=None):
        self.cfg = cfg
        self.cache_dir = Path(cache_dir) if cache_dir else None
        if loader is None:
            if not getattr(cfg, "minute_root", None):
                raise CalibrationUnavailable("minute_root 未配置")
            loader = MinuteLoader(cfg.minute_root,
                                  sigma_bars=cfg.bvc_sigma_bars)
        self.loader = loader
        self.daily = daily
        self._samples = []  # type: List[tuple]

    # ------------------------------------------------------------ 窗口
    def months(self):
        lo, hi = self.cfg.minute_start[:7], self.cfg.minute_end[:7]
        return [m for m in self.loader.available_months() if lo <= m <= hi]

    def _expected_months(self):
        lo, hi = self.cfg.minute_start[:7], self.cfg.minute_end[:7]
        days = self.daily.days_by_month if self.daily is not None else None
        if days:
            return sorted(m for m in days if lo <= m <= hi)
        return _month_range(lo, hi)

    def _file_count(self, ym):
        root = getattr(self.loader, "root", None)
        if root is None:
            want = None
            if self.daily is not None:
                want = (self.daily.days_by_month or {}).get(ym)
            return int(want) if want else PARTIAL_MIN_DAYS
        return len(list(Path(root).glob("%s-*.feather" % ym)))

    @staticmethod
    def _month_row(frame, ym):
        if frame is None or frame.empty:
            return None
        labels = [str(i)[:7] for i in frame.index]
        selected = None
        for i, label in enumerate(labels):
            if label <= ym:
                selected = i
            else:
                break
        if selected is None:
            return None
        return frame.iloc[selected]

    def _adv_lookup(self, ym):
        if self.daily is None or self.daily.adv is None:
            return {}
        row = self._month_row(self.daily.adv, ym)
        if row is None:
            return {}
        out = {}
        for key, value in row.items():
            try:
                code = int(str(key))
            except (TypeError, ValueError):
                continue
            try:
                number = float(value)
            except (TypeError, ValueError):
                continue
            if np.isfinite(number):
                out[code] = number
        return out

    def _universe_codes(self, ym):
        """日频可投资域码集（int 归一，与 _adv_lookup 同款）。"""
        if self.daily is None or self.daily.universe is None:
            return set()
        row = self._month_row(self.daily.universe, ym)
        if row is None:
            return set()
        keep = np.asarray(row.fillna(False).to_numpy(), dtype=bool)
        codes = set()
        for key in row.index[keep]:
            try:
                codes.add(int(str(key)))
            except (TypeError, ValueError):
                continue
        return codes

    def _universe_count(self, ym):
        return len(self._universe_codes(ym))

    # ------------------------------------------------- P-008 数据行数对齐
    def _align_month(self, ym, agg):
        """单月 counts-only 对齐；复用已加载 agg，不读盘（D5/INV-7）。"""
        dates = [str(x) for x in np.asarray(agg.date, dtype=object)]
        frame = pd.DataFrame({"d": dates,
                              "c": np.asarray(agg.stock_code,
                                              dtype=np.int64)})
        day_counts = frame.groupby("d", sort=True)["c"].nunique()
        has_daily = (self.daily is not None
                     and self.daily.rows_by_day is not None)
        rows_by_day = (self.daily.rows_by_day or {}) if self.daily else {}
        month_dates = ((self.daily.dates_by_month or {}).get(ym, [])
                       if self.daily else [])
        days_by_month = (self.daily.days_by_month or {}) if self.daily else {}
        matched = ([d for d in day_counts.index if d in rows_by_day]
                   if has_daily else list(day_counts.index))
        minute_sd = int(day_counts.loc[matched].sum()) if matched else 0
        daily_sd = (int(sum(int(rows_by_day[d]) for d in matched))
                    if has_daily else 0)
        diff = ((minute_sd - daily_sd) / float(daily_sd) * 100.0
                if daily_sd else None)
        outliers = []
        for d in matched:
            n = int(rows_by_day.get(d, 0))
            if not n:
                continue
            dev = (int(day_counts.loc[d]) - n) / float(n) * 100.0
            if abs(dev) > 5.0:
                outliers.append({"date": d,
                                 "minute": int(day_counts.loc[d]),
                                 "daily": n, "diff_pct": round(dev, 2)})
        missing = ([{"date": d, "daily": int(rows_by_day[d])}
                    for d in month_dates
                    if d in rows_by_day and d not in day_counts.index]
                   if has_daily else [])
        return {"month": ym, "minute": minute_sd, "daily": daily_sd,
                "diff_pct": (round(diff, 2) if diff is not None else None),
                "minute_days": int(day_counts.size),
                "daily_days": (int(len(month_dates)) if month_dates
                               else int(days_by_month.get(ym,
                                                          day_counts.size))),
                "zero_amount": int((np.asarray(agg.amount_day, dtype=float)
                                    == 0.0).sum()),
                "_outliers": outliers, "_missing": missing,
                "_unmatched": (int(sum(1 for d in day_counts.index
                                       if d not in rows_by_day))
                               if has_daily else 0)}

    def _finalize_alignment(self, rows, unmatched_minute):
        """月行汇总为 data_alignment（DESIGN §4.2 schema）。"""
        has = bool(self.daily is not None
                   and self.daily.rows_by_day is not None)
        public = [dict((k, v) for k, v in r.items() if not k.startswith("_"))
                  for r in rows]
        total_minute = int(sum(r["minute"] for r in rows))
        total_daily = int(sum(r["daily"] for r in rows))
        missing = [m for r in rows for m in r["_missing"]]
        daily_full = int(total_daily + sum(m["daily"] for m in missing))
        zero = int(sum(r["zero_amount"] for r in rows))
        peak = max(rows,
                   key=lambda r: (r["zero_amount"] / float(r["minute"])
                                  if r["minute"] else 0.0),
                   default=None)
        return {
            "scope": "matched_days",
            "window": [self.cfg.minute_start[:7],
                       self.cfg.minute_end[:7]],
            "months": len(rows),
            "matched_days": (int(sum(r["minute_days"] for r in rows)
                                 - unmatched_minute) if has else None),
            "daily_days": (int(sum(r["daily_days"] for r in rows))
                           if has else None),
            "total": {"minute": total_minute,
                      "daily": total_daily if has else None,
                      "diff_pct": (_pct(total_minute, total_daily)
                                   if has else None),
                      "daily_full": daily_full if has else None,
                      "diff_full_pct": (_pct(total_minute, daily_full)
                                        if has else None)},
            "monthly": public,
            "outlier_days": sorted(
                [o for r in rows for o in r["_outliers"]],
                key=lambda x: x["date"]),
            "missing_minute_days": sorted(missing,
                                          key=lambda x: x["date"]),
            "unmatched_minute_days": int(unmatched_minute),
            "daily_rows_available": has,
            "zero_amount": {
                "pairs": zero,
                "share_pct": (round(zero / float(total_minute) * 100.0, 4)
                              if total_minute else 0.0),
                "peak_month": (peak["month"]
                               if peak and peak["minute"] and zero > 0
                               else None),
                "peak_share_pct": (round(
                    peak["zero_amount"] / float(peak["minute"]) * 100.0, 4)
                    if peak and peak["minute"] and zero > 0 else 0.0)},
            "thresholds": {"outlier_abs_pct": 5.0},
        }

    # ------------------------------------------------------------ 缓存
    def _read_cache(self, ym):
        if self.cache_dir is None:
            return None
        npz = self.cache_dir / ("%s.npz" % ym)
        meta = self.cache_dir / ("%s.meta.json" % ym)
        if not (npz.exists() and meta.exists()):
            return None
        try:
            info = json.loads(meta.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            return None
        if info.get("config_hash") != self.cfg.config_hash():
            return None
        try:
            with np.load(str(npz), allow_pickle=True) as data:
                return MinuteDayAggregate(
                    date=data["date"].astype(object),
                    stock_code=data["stock_code"].astype(np.int64),
                    signed_day=data["signed_day"].astype(float),
                    amount_day=data["amount_day"].astype(float),
                    ret_day=data["ret_day"].astype(float),
                    sigma=data["sigma"].astype(float),
                    n_bars=data["n_bars"].astype(np.int64),
                    limit_lock=data["limit_lock"].astype(bool))
        except (OSError, KeyError, ValueError):
            return None

    def _write_cache(self, ym, agg):
        if self.cache_dir is None:
            return
        try:
            self.cache_dir.mkdir(parents=True, exist_ok=True)
            npz = self.cache_dir / ("%s.npz" % ym)
            tmp = self.cache_dir / ("%s.tmp.npz" % ym)
            np.savez(str(tmp), date=agg.date, stock_code=agg.stock_code,
                     signed_day=agg.signed_day, amount_day=agg.amount_day,
                     ret_day=agg.ret_day, sigma=agg.sigma,
                     n_bars=agg.n_bars, limit_lock=agg.limit_lock)
            os.replace(str(tmp), str(npz))
            meta = self.cache_dir / ("%s.meta.json" % ym)
            tmp_meta = self.cache_dir / ("%s.tmp.meta.json" % ym)
            tmp_meta.write_text(json.dumps(
                {"config_hash": self.cfg.config_hash(),
                 "panel_version": "v381"}, sort_keys=True), encoding="utf-8")
            os.replace(str(tmp_meta), str(meta))
        except OSError:
            return

    def _load_month(self, ym):
        cached = self._read_cache(ym)
        if cached is not None:
            return cached, True
        agg = self.loader.load_month_regression(ym)
        self._write_cache(ym, agg)
        return agg, False

    # ------------------------------------------------------------ λ
    def _month_lambda(self, ym, agg):
        adv = self._adv_lookup(ym)
        lo, hi = float(self.cfg.sigma_clip[0]), float(self.cfg.sigma_clip[1])
        ind_row = (self._month_row(self.daily.industry, ym)
                   if self.daily is not None else None)
        mv_row = (self._month_row(self.daily.mv_rank, ym)
                  if self.daily is not None else None)
        pvalues = []
        rows = []
        signed = np.asarray(agg.signed_day, dtype=float)
        ret_day = np.asarray(agg.ret_day, dtype=float)
        grouped = pd.Series(np.arange(agg.stock_code.size)).groupby(
            agg.stock_code).indices
        for code, pos in grouped.items():
            pos = np.asarray(pos, dtype=np.int64)
            amount = adv.get(int(code))
            if amount is None or not np.isfinite(amount):
                continue
            if pos.size < int(self.cfg.lambda_min_days):
                continue
            x = signed[pos] / amount
            r = ret_day[pos]
            ok = np.isfinite(x) & np.isfinite(r)
            if int(ok.sum()) < int(self.cfg.lambda_min_days):
                continue
            try:
                fit = fit_lambda_hac(x[ok], r[ok])
            except ValueError:
                continue
            pvalues.append(float(fit["p"]))
            key6 = str(int(code)).zfill(6)
            rows.append({"code": int(code), "month": ym,
                         "lambda": float(fit["lambda"]),
                         "p": float(fit["p"]), "n_days": int(ok.sum()),
                         "industry": _cell(ind_row, key6),
                         "mv_bucket": _cell(mv_row, key6)})
            sd = float(np.std(r[ok], ddof=1)) if int(ok.sum()) >= 2 else 0.0
            if not np.isfinite(sd) or sd <= 0.0:
                sd = lo
            sigma_d = float(np.clip(sd, lo, hi))
            for xi, ri in zip(x[ok], r[ok]):
                self._samples.append((float(np.clip(abs(xi), 1e-6, 1.0)),
                                      float(abs(ri)), sigma_d,
                                      int(code), ym))
        return pvalues, rows

    def _fill_lambda(self, rows):
        sig = [r for r in rows
               if r["p"] < self.cfg.lambda_p_threshold and r["lambda"] > 0.0]
        n_total = len(rows)
        n_sig = len(sig)
        n_neg = sum(1 for r in rows if r["lambda"] <= 0.0)
        groups = {}  # type: Dict[tuple, list]
        for r in sig:
            key = (r["month"], r["industry"], r["mv_bucket"])
            groups.setdefault(key, []).append(r)
        by_group = {}
        for key, items in groups.items():
            vals = np.asarray([it["lambda"] for it in items], dtype=float)
            if vals.size > 1:
                low, high = np.percentile(vals, 1.0), np.percentile(vals, 99.0)
                vals = np.clip(vals, low, high)
            median = float(np.median(vals))
            by_group["%s|%s|%s" % (key[0], key[1], key[2])] = median
            for item in items:
                item["lambda_filled"] = median
        fill_ratio = 1.0 - (n_sig / float(n_total)) if n_total else 1.0
        warnings = []
        c_interval_only = bool(fill_ratio > 0.30)
        if c_interval_only:
            warnings.append("lambda_fill_ratio=%.3f > 0.30，c 仅报区间（[区间]）"
                            % fill_ratio)
        stats = {"n_total": n_total, "n_sig": n_sig, "n_neg": n_neg,
                 "fill_ratio": float(fill_ratio),
                 "median_lambda": (float(np.median(
                     [r["lambda"] for r in sig])) if sig else None),
                 "c_interval_only": c_interval_only,
                 "by_group": by_group}
        panel = dict((int(r["code"]), float(r["lambda"])) for r in sig)
        return {"lambda_stats": stats, "panel": panel,
                "evidence_warnings": warnings}

    # ------------------------------------------------------------ 组装
    def _coverage(self, usable, partial, missing, counts, locks):
        ratio, raw = {}, {}
        for ym in usable:
            universe = self._universe_codes(ym)
            denom = len(universe)
            if denom <= 0:
                ratio[ym] = None
                raw[ym] = None
                continue
            codes = set(int(c) for c in self._month_codes.get(ym, ()))
            ratio[ym] = float(len(codes & universe)) / float(denom)
            raw[ym] = float(counts[ym]) / float(denom)
        boards = {"沪主板": 0, "深主板": 0, "创业板": 0, "科创板": 0, "其他": 0}
        for ym in usable:
            for code in self._month_codes.get(ym, []):
                boards[_board(str(int(code)).zfill(6))] += 1
        values = [float(v) for v in counts.values() if v]
        lock_values = [locks[m] for m in usable if m in locks]
        return PanelCoverage(
            window=(self.cfg.minute_start[:7], self.cfg.minute_end[:7]),
            months=list(usable), partial_months=list(partial),
            missing_months=list(missing),
            stock_median=float(np.median(values)) if values else 0.0,
            universe_ratio=ratio,
            ratio_raw=raw,
            limit_lock_ratio=(float(np.mean(lock_values))
                              if lock_values else 0.0),
            board_counts=boards)

    def _panel_hash(self, usable, n_lambda, n_samples):
        payload = {
            "adv_window_days": int(self.cfg.adv_window_days),
            "code_range": [MIN_STOCK_CODE, MAX_STOCK_CODE],
            "granularity": "daily",
            "lambda_min_days": int(self.cfg.lambda_min_days),
            "minute_window": [self.cfg.minute_start[:7],
                              self.cfg.minute_end[:7]],
            "months": list(usable),
            "n_lambda": int(n_lambda),
            "n_samples": int(n_samples),
            "sigma_clip": [float(self.cfg.sigma_clip[0]),
                           float(self.cfg.sigma_clip[1])],
            "windows": [int(w) for w in self.cfg.windows],
        }
        text = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(text.encode("utf-8")).hexdigest()

    def build(self, months=None):
        """构建分钟层；窗口内无可用月份抛 ``CalibrationUnavailable``。"""
        if self.daily is None:
            raise CalibrationUnavailable("缺少日频参考面板（ADV/行业/规模）")
        if not has_pyarrow():
            raise CalibrationUnavailable("pyarrow 未安装（pip install .[calib]）")
        warnings = []  # type: List[str]
        avail = set(self.loader.available_months())
        if months is None:
            expected = self._expected_months()
            target = [m for m in expected if m in avail]
            missing = [m for m in expected if m not in avail]
        else:
            target = [m for m in months if m in avail]
            missing = [m for m in months if m not in avail]

        usable, partial = [], []
        for ym in target:
            n_files = self._file_count(ym)
            want = None
            if self.daily is not None:
                want = (self.daily.days_by_month or {}).get(ym)
            if want and n_files < int(want):
                if n_files >= PARTIAL_MIN_DAYS:
                    partial.append(ym)
                else:
                    warnings.append(
                        "月份 %s 仅 %d 个文件（< %d），整月剔除"
                        % (ym, n_files, PARTIAL_MIN_DAYS))
                    continue
            usable.append(ym)
        if not usable:
            raise CalibrationUnavailable("分钟窗口内无可用月份")

        self._samples = []
        self._month_codes = {}
        pvalues, rows = [], []
        counts, locks = {}, {}
        align_rows, align_unmatched = [], 0
        hits = misses = 0
        cap_month = int(np.ceil(SAMPLE_CAP / float(max(len(usable), 1))))
        for ym in usable:
            agg, cached = self._load_month(ym)
            if cached:
                hits += 1
            else:
                misses += 1
            codes = np.unique(agg.stock_code)
            self._month_codes[ym] = codes
            counts[ym] = int(codes.size)
            align_row = self._align_month(ym, agg)
            align_rows.append(align_row)
            align_unmatched += int(align_row["_unmatched"])
            locks[ym] = (float(np.mean(agg.limit_lock))
                         if agg.limit_lock.size else 0.0)
            start = len(self._samples)
            pv, mr = self._month_lambda(ym, agg)
            pvalues.extend(pv)
            rows.extend(mr)
            chunk = self._samples[start:]
            if len(chunk) > cap_month:
                idx = _sample_indices(
                    np.asarray([c[0] for c in chunk], dtype=float),
                    np.asarray([c[2] for c in chunk], dtype=float), cap_month)
                self._samples[start:] = [chunk[int(i)] for i in idx]

        p = np.asarray([s[0] for s in self._samples], dtype=float)
        impact = np.asarray([s[1] for s in self._samples], dtype=float)
        sigma = np.asarray([s[2] for s in self._samples], dtype=float)
        # P-010 D1：月簇标签与三数组同索引切片，禁止二次重排
        month = np.asarray([s[4] for s in self._samples], dtype=object)
        if p.size > SAMPLE_CAP:
            idx = _sample_indices(p, sigma, SAMPLE_CAP)
            p, impact, sigma, month = (p[idx], impact[idx],
                                       sigma[idx], month[idx])
        if p.size < 3 or float(np.ptp(impact)) == 0.0:
            warnings.append("impact_samples 不足（n=%d），c 沿用默认" % p.size)

        filled = self._fill_lambda(rows)
        warnings.extend(filled["evidence_warnings"])

        impact_fit = None
        if p.size >= 3 and float(np.ptp(impact)) > 0.0:
            try:
                impact_fit = _fit_impact(p, impact, sigma)
            except ValueError as exc:
                warnings.append("impact_fit 不可用: %s" % exc)

        coverage = self._coverage(usable, partial, missing, counts, locks)
        alignment = self._finalize_alignment(align_rows, align_unmatched)
        warnings.extend(_alignment_warnings(alignment))
        panel_hash = self._panel_hash(usable, len(rows), p.size)
        return {
            "lambda_pvalues": pvalues,
            "lambda_stats": filled["lambda_stats"],
            "panel": filled["panel"],
            "impact_samples": {"p": p, "impact": impact,
                               "sigma": sigma, "month": month},
            "impact_samples_meta": {"n": int(p.size), "cap": int(SAMPLE_CAP),
                                    "granularity": "daily",
                                    "sampling": "equal_distance",
                                    "cluster": "month",
                                    "n_clusters": int(np.unique(month).size),
                                    "ci": "month_cluster_pairs"},
            "impact_fit": impact_fit,
            "sigma_median": (float(np.median(sigma)) if sigma.size else None),
            "coverage": coverage,
            "data_alignment": alignment,
            "panel_hash": panel_hash,
            "evidence_level": "minutes",
            "evidence_warnings": warnings,
            "cache": {"hits": hits, "misses": misses},
        }


def _has_reversal_events(portfolio):
    """portfolio['reversal'] 五键齐备且等长且有样本 → True。"""
    ev = portfolio.get("reversal") or {}
    keys = ("rt", "rt1", "side", "weight", "month")
    try:
        sizes = {len(ev[k]) for k in keys}
    except (KeyError, TypeError):
        return False
    return len(sizes) == 1 and sizes.pop() > 0


def build_daily_panels(cfg, daily, portfolio, impact_fit=None,
                       impact_samples=None):
    """日频层统计映射（E1）：temporary / rho / alpha0 / cost(h) / plateau_sd。

    v3.14.0 P-046：``impact_samples`` 仅供标定支撑分位（p_support）现算。
    """
    out = {"evidence_warnings": []}
    aum_ref = float(portfolio.get("aum_ref", 1e10))
    ex_m = pd.Series(portfolio.get("excess_m", []), dtype=float).dropna()
    ex_d = pd.Series(portfolio.get("excess_d", []), dtype=float).dropna()

    r1 = ex_d.to_numpy()[:-1]
    rev1 = ex_d.to_numpy()[1:]
    proxy = None
    if r1.size >= 3:
        try:
            proxy = [float(v) for v in temporary_share(r1, rev1)]
        except ValueError:
            proxy = None
    if _has_reversal_events(portfolio):
        ev = portfolio["reversal"]
        out["temporary"] = {
            "rt": [float(v) for v in ev["rt"]],
            "rt1": [float(v) for v in ev["rt1"]],
            "side": [int(v) for v in ev["side"]],
            "weight": [float(v) for v in ev["weight"]],
            "month": [int(v) for v in ev["month"]],
            "price_basis": ev.get("price_basis"),
        }
        out["temporary_basis"] = "cross_section_t1"
        out["evidence_warnings"].append(
            "temporary_share 为截面 T+1 反转（事件级），证据层，不进入容量")
    else:
        out["temporary"] = ({"r1": [float(v) for v in r1],
                             "rev1": [float(v) for v in rev1]}
                            if r1.size else {})
        out["temporary_basis"] = "portfolio_ar1_proxy"
        if r1.size:
            out["evidence_warnings"].append(
                "temporary_share 为组合日超额 AR(1) 代理，非 T+1 反转，不进入容量")
    if proxy is not None:
        out["temporary_proxy_ar1"] = proxy
        out["temporary_proxy_basis"] = "portfolio_ar1_proxy"
    out["reversal_counts"] = portfolio.get("reversal_counts") or {}
    if out["reversal_counts"].get("n_limit_down_unavailable"):
        out["evidence_warnings"].append("limit_down_unavailable")

    rho, lo, hi = 1.0, 1.0, 1.0
    if ex_d.size >= 3:
        try:
            rho, lo, hi = estimate_rho(ex_d.to_numpy())
        except ValueError as exc:
            out["evidence_warnings"].append("rho 不可估（%s），按 1.0" % exc)
    if float(rho) <= 0.0:
        rho, lo, hi = 1.0, 1.0, 1.0
        out["evidence_warnings"].append("rho<=0（无正持续性），按无衰减处理")
    out["rho"] = float(rho)
    out["rho_series"] = [float(v) for v in ex_d.to_numpy()]
    out["rho_freq"] = "daily"
    out["rho_n"] = int(ex_d.size)
    out["alpha0"] = float(ex_m.mean()) if ex_m.size else None

    # v3.9.3 衰减曲线（FO-1）：仅校准分支由 build_portfolio_panels 提供 A 矩阵
    rows = portfolio.get('a_by_period')
    if rows:
        mat = np.asarray(rows, dtype=float)
        if mat.ndim == 2 and mat.shape[0] and mat.shape[1]:
            out["decay_a_by_period"] = [
                [None if not np.isfinite(v) else float(v) for v in row]
                for row in mat]
            out["decay_h_max"] = int(mat.shape[1])
            if mat.shape[1] >= 20:
                col = mat[:, 19]
                ok = np.isfinite(col)
                out["alpha0_anchored"] = (float(col[ok].mean())
                                          if ok.any() else None)
            else:
                out["alpha0_anchored"] = None

    turnover = pd.Series(portfolio.get("turnover_m", []), dtype=float).dropna()
    turnover_m = float(turnover.mean()) if turnover.size else 0.0
    if not np.isfinite(turnover_m):
        turnover_m = 0.0
        out["evidence_warnings"].append("月换手缺失，cost(h) 按 0 处理")
    out["turnover_m"] = turnover_m
    out["regime_p95"] = dict(portfolio.get("regime_p95") or {})
    out["window_capacity"] = dict(portfolio.get("window_capacity") or {})
    out["aum_ref"] = aum_ref
    if portfolio.get("notional") is not None:
        out["notional"] = np.asarray(portfolio["notional"], dtype=float)
    if portfolio.get("adv") is not None:
        out["adv"] = np.asarray(portfolio["adv"], dtype=float)

    q = str(getattr(cfg, "cost_quantile", "p95"))
    if q not in ("p95", "median"):
        raise ValueError("cost_quantile 仅支持 'p95' | 'median'")
    exec_days = int(getattr(cfg, "execution_days", 1))
    if exec_days < 1:
        raise ValueError("execution_days 必须 >= 1")

    def _pick(primary, fallback):
        for key in (primary, fallback):
            try:
                value = float(portfolio.get(key))
            except (TypeError, ValueError):
                continue
            if np.isfinite(value) and value > 0:
                return value
        return None

    p_sel = _pick("p_cost_p95" if q == "p95" else "p_cost_median", "p_cost")
    s_sel = _pick("sigma_p95" if q == "p95" else "sigma_median", "sigma_port")
    p_med = _pick("p_cost_median", "p_cost")
    s_med = _pick("sigma_median", "sigma_port")
    if p_sel is None:
        p_sel, p_med = 0.01, 0.01
        out["evidence_warnings"].append("cost_input_fallback: p")
    if s_sel is None:
        s_sel, s_med = 0.02, 0.02
        out["evidence_warnings"].append("cost_input_fallback: sigma")
    if p_med is None:
        p_med = p_sel
    if s_med is None:
        s_med = s_sel

    impact_bps = 0.0
    impact_bps_median = 0.0
    out["impact_bps_source"] = "calibrated"
    params = impact_fit.get("params") if impact_fit else None
    primary = impact_fit.get("primary") if impact_fit else None
    if params and primary == "sqrt" and not impact_fit.get("identifiable",
                                                           True):
        out["impact_bps_source"] = "default_fallback"
        out["evidence_warnings"].append(
            "c 不可识别（r2<%.2f 或超出 %s），成本回退 c=0.5"
            % (C_R2_MIN, C_RANGE))
        params = {"c": 0.5}
    p_exec = float(p_sel) / float(exec_days)
    p_exec_med = float(p_med) / float(exec_days)
    if params:
        model = dict((m.name, m) for m in MODELS).get(primary)
        if model is not None:
            impact_bps = _predict_bps(model, params, p_exec, float(s_sel))
            impact_bps_median = _predict_bps(model, params, p_exec_med,
                                             float(s_med))
    else:
        out["impact_bps_source"] = "unavailable"
        out["evidence_warnings"].append("cost_impact_unavailable")

    p_support = None
    if impact_samples is not None:
        arr = np.asarray(impact_samples.get("p", []), dtype=float)
        arr = arr[np.isfinite(arr) & (arr > 0.0)]
        if arr.size >= 3:
            p99 = float(np.percentile(arr, 99))
            ratio = (float(p_exec) / p99) if p99 > 0.0 else None
            p_support = {"p50": float(np.percentile(arr, 50)),
                         "p95": float(np.percentile(arr, 95)),
                         "p99": p99, "ratio": ratio,
                         "extrapolated": bool(ratio is not None
                                              and ratio > 3.0)}
            if p_support["extrapolated"]:
                out["evidence_warnings"].append("p_support_extrapolated")
    out["p_support"] = p_support

    stamp_symmetric = STAMP_BPS / 2.0
    out["cost_breakdown_bps"] = {
        "commission": COMMISSION_BPS,
        "stamp_symmetric": stamp_symmetric,
        "transfer": TRANSFER_BPS,
        "spread_buffer": FEE_BPS - (COMMISSION_BPS + stamp_symmetric
                                    + TRANSFER_BPS),
        "impact": float(impact_bps),
    }
    out["cost_per_side_bps"] = float(FEE_BPS + impact_bps)
    out["cost_quantile"] = q
    out["cost_saturated"] = bool(p_exec > 1.0)
    if out["cost_saturated"]:
        out["evidence_warnings"].append("cost_p_saturated")
    out["spread_included"] = False
    out["limit_lock_excluded"] = False
    out["evidence_warnings"].append("limit_lock_not_excluded")

    cost_by_h = {}
    cost_by_h_median = {}
    for h in COST_HORIZONS:
        cost_by_h[int(h)] = float(
            (20.0 / float(h)) * aum_ref * turnover_m * 2.0
            * (FEE_BPS + impact_bps) / 1e4)
        cost_by_h_median[int(h)] = float(
            (20.0 / float(h)) * aum_ref * turnover_m * 2.0
            * (FEE_BPS + impact_bps_median) / 1e4)
    out["cost_by_h"] = cost_by_h
    out["cost_by_h_median"] = cost_by_h_median
    out["plateau_sd"] = (float(aum_ref * float(ex_m.std(ddof=1)))
                         if ex_m.size > 1 else 0.0)
    return out


def assemble_panels(minute, daily_panels, evidence_level):
    """合并分钟层 + 日频层为 runner 消费的面板（S3）。"""
    merged = dict(daily_panels or {})
    for key, value in (minute or {}).items():
        if key == "evidence_warnings":
            merged.setdefault("evidence_warnings", []).extend(value or [])
        else:
            merged[key] = value
    merged["evidence_level"] = evidence_level
    return merged


def force_coverage_warning(messages):
    """--force-coverage 放行留痕文案（token 化，便于 grep 与断言）。"""
    return "coverage_gate_forced: " + "; ".join(str(m) for m in messages)


def coverage_gate(cov):
    """覆盖度门禁（W6）：月中位 >= 0.95、最差 >= 0.90、深主板 > 0。"""
    if hasattr(cov, "as_dict"):
        cov = cov.as_dict()
    cov = dict(cov or {})
    if not cov:
        return False, ["覆盖度工件缺失"]
    ratio = cov.get("universe_ratio") or {}
    values = [float(v) for v in ratio.values() if v is not None]
    messages = []
    if values:
        median = float(np.median(values))
        worst = float(min(values))
        if median < IMPL_MIN:
            messages.append("覆盖度中位 %.3f < %.2f" % (median, IMPL_MIN))
        if worst < MONTH_MIN:
            messages.append("覆盖度最差 %.3f < %.2f" % (worst, MONTH_MIN))
    else:
        messages.append("覆盖度未产出（universe_ratio 为空）")
    boards = cov.get("board_counts") or {}
    if int(boards.get("深主板", 0)) <= 0:
        messages.append("深市主板股票数为 0")
    return (len(messages) == 0), messages
