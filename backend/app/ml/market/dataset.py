"""
Feature engineering and windowing shared by the gold and per-stock
forecasters. Ported from samplemodels/gold-forecast and
samplemodels/stock-vol-forecast's dataset.py modules, adapted to source
data from app.ml.market_data (the same live providers app/api/market/route.ts
used) instead of the reference projects' static/stale bundled CSVs.

Why returns, not price level: gold and equities are both close to a random
walk, so "tomorrow = today" gets a deceptively small RMSE on the raw price
-- not because it's a good forecast, but because day-to-day changes are
small relative to the price itself. Forecasting the log return instead
means the honest naive baseline is "predict zero" and directional accuracy
(% of days the sign is right, 50% = coin flip) is a meaningful metric.

Feature definitions are backward-looking only (no leakage) -- see
build_gold_panel / build_stock_panel.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

TRADING_DAYS_PER_YEAR = 252
SEQ_LEN = 30

GOLD_FEATURE_COLUMNS = [
    "gold_log_return", "gold_hl_range", "dxy_log_return_1d",
    "yield_change_1d", "oil_log_return", "vix_log_return",
]
GOLD_CONTEXT_COLUMNS = ["yield_curve_slope", "vix_level_log"]
GOLD_HEADS = ["daily_return", "weekly_return"]

STOCK_FEATURE_COLUMNS = ["log_return", "hl_range", "volume_z"]
STOCK_CONTEXT_COLUMNS: list[str] = []
STOCK_HEADS = ["next_return", "vol_5"]


@dataclass
class FeatureScaler:
    mean: list[float] = field(default_factory=list)
    std: list[float] = field(default_factory=list)

    @classmethod
    def fit(cls, values: np.ndarray) -> "FeatureScaler":
        if values.size == 0:
            return cls([], [])
        mean = values.mean(axis=0)
        std = values.std(axis=0)
        std = np.where(std < 1e-8, 1.0, std)
        return cls(mean.tolist(), std.tolist())

    def transform(self, values: np.ndarray) -> np.ndarray:
        if not self.mean:
            return values
        return (values - np.array(self.mean)) / np.array(self.std)

    def to_dict(self) -> dict:
        return {"mean": self.mean, "std": self.std}

    @classmethod
    def from_dict(cls, d: dict) -> "FeatureScaler":
        return cls(d["mean"], d["std"])


def log_return(series: pd.Series) -> pd.Series:
    return np.log(series / series.shift(1))


def trailing_realized_vol(returns: pd.Series, window: int) -> pd.Series:
    return np.sqrt(TRADING_DAYS_PER_YEAR * returns.pow(2).rolling(window).mean())


def build_gold_panel(
    gold_rows: pd.DataFrame,
    yields_df: pd.DataFrame,
    vix_df: pd.DataFrame,
    dxy_df: pd.DataFrame,
    wti_df: pd.DataFrame,
) -> pd.DataFrame:
    df = gold_rows.sort_values("date").reset_index(drop=True).copy()
    df["gold_log_return"] = log_return(df["close"])
    df["gold_hl_range"] = np.log(df["high"] / df["low"])

    macro = yields_df.merge(vix_df, on="date", how="outer").merge(dxy_df, on="date", how="outer").merge(wti_df, on="date", how="outer")
    macro = macro.sort_values("date").reset_index(drop=True)
    macro_cols = ["yield_10y", "yield_2y", "vix", "dxy", "wti"]
    macro[macro_cols] = macro[macro_cols].ffill()

    df = df.merge(macro, on="date", how="left").sort_values("date").reset_index(drop=True)
    df[macro_cols] = df[macro_cols].ffill()

    df["yield_change_1d"] = df["yield_10y"].diff()
    df["dxy_log_return_1d"] = log_return(df["dxy"])
    df["oil_log_return"] = log_return(df["wti"])
    df["vix_log_return"] = log_return(df["vix"])
    df["yield_curve_slope"] = df["yield_10y"] - df["yield_2y"]
    df["vix_level_log"] = np.log(df["vix"])

    df["daily_return"] = log_return(df["close"]).shift(-1)
    df["weekly_return"] = np.log(df["close"].shift(-5) / df["close"])
    df["rv_5d"] = trailing_realized_vol(log_return(df["close"]), 5)
    df["rv_21d"] = trailing_realized_vol(log_return(df["close"]), 21)
    return df


def build_stock_panel(rows: pd.DataFrame) -> pd.DataFrame:
    df = rows.sort_values("date").reset_index(drop=True).copy()
    ret = log_return(df["close"])
    df["log_return"] = ret
    df["hl_range"] = np.log(df["high"] / df["low"])

    log_vol = np.log1p(df["volume"])
    roll_mean = log_vol.rolling(63, min_periods=20).mean()
    roll_std = log_vol.rolling(63, min_periods=20).std().replace(0, np.nan)
    df["volume_z"] = (log_vol - roll_mean) / roll_std

    df["next_return"] = ret.shift(-1)
    future_sq_mean = sum(ret.shift(-h).pow(2) for h in range(1, 6)) / 5
    df["vol_5"] = np.sqrt(TRADING_DAYS_PER_YEAR * future_sq_mean)

    df["rv_5d"] = trailing_realized_vol(ret, 5)
    df["rv_21d"] = trailing_realized_vol(ret, 21)
    return df


def build_samples(
    df: pd.DataFrame,
    feature_cols: list[str],
    context_cols: list[str],
    target_cols: list[str],
    seq_len: int = SEQ_LEN,
) -> dict:
    """
    Slides a `seq_len`-day window across `df` and keeps every window whose
    features (and, for the sample at the window's last day, whose targets)
    are fully populated. Targets must already be forward-looking columns
    computed by the caller (e.g. `daily_return` at row t = the return
    realized AFTER day t) -- this function does no shifting itself, only
    validity filtering and windowing.
    """
    n = len(df)
    feat = df[feature_cols].to_numpy(dtype=np.float64)
    ctx = df[context_cols].to_numpy(dtype=np.float64) if context_cols else None
    target_arrays = {name: df[name].to_numpy(dtype=np.float64) for name in target_cols}
    close = df["close"].to_numpy(dtype=np.float64)
    dates = df["date"].to_numpy()
    baseline_vol = df["rv_5d"].to_numpy(dtype=np.float64) if "rv_5d" in df.columns else np.full(n, np.nan)

    valid = ~np.isnan(feat).any(axis=1)
    if ctx is not None:
        valid &= ~np.isnan(ctx).any(axis=1)

    sequences, contexts, out_dates, base_prices, base_vols = [], [], [], [], []
    targets_out: dict[str, list[float]] = {name: [] for name in target_cols}

    for end in range(seq_len - 1, n):
        window = slice(end - seq_len + 1, end + 1)
        if not valid[window].all():
            continue
        target_vals = {name: target_arrays[name][end] for name in target_cols}
        if any(np.isnan(v) for v in target_vals.values()):
            continue
        sequences.append(feat[window])
        contexts.append(ctx[end] if ctx is not None else np.zeros(0))
        out_dates.append(dates[end])
        base_prices.append(close[end])
        base_vols.append(baseline_vol[end])
        for name in target_cols:
            targets_out[name].append(target_vals[name])

    return {
        "sequence": np.stack(sequences).astype(np.float32),
        "context": np.stack(contexts).astype(np.float32) if context_cols else None,
        "targets": {name: np.array(vals, dtype=np.float32) for name, vals in targets_out.items()},
        "dates": np.array(out_dates),
        "base_price": np.array(base_prices, dtype=np.float64),
        "baseline_vol": np.array(base_vols, dtype=np.float64),
    }
