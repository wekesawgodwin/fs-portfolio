"""
Serves live forecasts from the trained attention-pooling models. Fetches
fresh market/macro data (short TTL cache), computes the same features
used at training time, runs the saved model on the most recent window,
and combines that with the saved backtest artifacts for the historical
chart. Heavy imports (torch) happen inside the lru_cache-loaded functions,
never at module import time.
"""

from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

from app.config import get_settings
from app.ml import market_data as md
from app.ml.market.dataset import FeatureScaler, build_gold_panel, build_stock_panel

CHECKPOINT_ROOT = Path(get_settings().ml_checkpoint_dir) / "market"

STOCK_METADATA = {
    "AAPL": {"name": "Apple Inc.", "sector": "Technology"},
    "MSFT": {"name": "Microsoft Corp.", "sector": "Technology"},
    "NVDA": {"name": "NVIDIA Corp.", "sector": "Semiconductors"},
    "JPM": {"name": "JPMorgan Chase", "sector": "Financials"},
    "XOM": {"name": "Exxon Mobil", "sector": "Energy"},
}

_LIVE_DATA_TTL = 5 * 60
_live_cache: dict[str, tuple[float, object]] = {}


def _cached(key: str, ttl: float, loader):
    now = time.time()
    hit = _live_cache.get(key)
    if hit and now - hit[0] < ttl:
        return hit[1]
    value = loader()
    _live_cache[key] = (now, value)
    return value


def _cached_history(symbol: str, asset_class: str) -> dict:
    def loader():
        rows, source, warning = md.fetch_market_history(symbol, asset_class)
        return {"rows": rows, "source": source, "warning": warning}

    return _cached(f"history:{asset_class}:{symbol}", _LIVE_DATA_TTL, loader)


def _cached_yields() -> pd.DataFrame:
    return _cached("yields", _LIVE_DATA_TTL, lambda: md.fetch_treasury_yields(2019))


def _cached_vix() -> pd.DataFrame:
    return _cached("vix", _LIVE_DATA_TTL, md.fetch_vix_history)


def _cached_dxy() -> pd.DataFrame:
    return _cached("dxy", _LIVE_DATA_TTL, md.fetch_dxy_history)


def _cached_wti() -> pd.DataFrame:
    return _cached("wti", _LIVE_DATA_TTL, md.fetch_wti_history)


def _cached_quote(symbol: str, asset_class: str) -> dict:
    return _cached(f"quote:{asset_class}:{symbol}", _LIVE_DATA_TTL, lambda: md.fetch_current_quote(symbol, asset_class))


def _cached_spot() -> dict:
    return _cached("gold-spot", _LIVE_DATA_TTL, md.fetch_gold_spot)


@lru_cache(maxsize=None)
def _load_config(symbol_dir: str) -> dict:
    return json.loads((CHECKPOINT_ROOT / symbol_dir / "config.json").read_text())


@lru_cache(maxsize=None)
def _load_scaler(symbol_dir: str) -> FeatureScaler:
    return FeatureScaler.from_dict(json.loads((CHECKPOINT_ROOT / symbol_dir / "scaler.json").read_text()))


@lru_cache(maxsize=None)
def _load_context_scaler(symbol_dir: str) -> FeatureScaler:
    return FeatureScaler.from_dict(json.loads((CHECKPOINT_ROOT / symbol_dir / "context_scaler.json").read_text()))


@lru_cache(maxsize=None)
def _load_backtest(symbol_dir: str) -> dict:
    return json.loads((CHECKPOINT_ROOT / symbol_dir / "backtest.json").read_text())


@lru_cache(maxsize=None)
def _load_model(symbol_dir: str):
    import torch

    from app.ml.market.model import AttentionPoolingForecaster

    config = _load_config(symbol_dir)
    model = AttentionPoolingForecaster(
        n_features=len(config["feature_columns"]), head_names=config["head_names"],
        n_context=len(config["context_columns"]), seq_len=config["seq_len"],
        d_model=config["d_model"], num_heads=config["num_heads"], ff_dim=config["ff_dim"],
        num_layers=config["num_layers"], dropout=config["dropout"],
    )
    model.load_state_dict(torch.load(CHECKPOINT_ROOT / symbol_dir / "model.pt", map_location="cpu"))
    model.eval()
    return model


def _predict_latest(symbol_dir: str, panel: pd.DataFrame) -> tuple[dict, list[float]]:
    import torch

    config = _load_config(symbol_dir)
    feature_cols, context_cols = config["feature_columns"], config["context_columns"]
    seq_len = config["seq_len"]

    tail = panel.dropna(subset=feature_cols + context_cols).tail(seq_len)
    if len(tail) < seq_len:
        raise ValueError("Not enough recent data for a live forecast window")

    feat_scaler = _load_scaler(symbol_dir)
    seq = feat_scaler.transform(tail[feature_cols].to_numpy(dtype=np.float64)).astype(np.float32)
    seq_t = torch.tensor(seq).unsqueeze(0)

    ctx_t = None
    if context_cols:
        ctx_scaler = _load_context_scaler(symbol_dir)
        ctx = ctx_scaler.transform(tail[context_cols].to_numpy(dtype=np.float64)[-1:]).astype(np.float32)
        ctx_t = torch.tensor(ctx)

    model = _load_model(symbol_dir)
    with torch.no_grad():
        pred, attn, _ = model(seq_t, ctx_t, return_attention=True)
    pred = pred.numpy()[0]
    attention = attn.numpy()[0].tolist()
    return {name: float(pred[i]) for i, name in enumerate(config["head_names"])}, attention


def _macro_point(df: pd.DataFrame, value_col: str, id_: str, name: str, unit: str, influence: str, provider: str) -> dict | None:
    d = df.rename(columns={value_col: "value"})[["date", "value"]].dropna().sort_values("date")
    if d.empty:
        return None
    latest = d.iloc[-1]
    comparison = d.iloc[-6] if len(d) > 6 else d.iloc[0]
    change = float(latest["value"] - comparison["value"])
    return {
        "id": id_, "name": name, "unit": unit, "influence": influence, "provider": provider,
        "value": float(latest["value"]), "date": str(latest["date"]), "change": change,
        "direction": "up" if change > 0 else "down" if change < 0 else "flat",
    }


def macro_snapshot(yields: pd.DataFrame, vix: pd.DataFrame, dxy: pd.DataFrame, wti: pd.DataFrame | None = None) -> list[dict]:
    slope = yields.assign(value=yields["yield_10y"] - yields["yield_2y"])
    points = [
        _macro_point(yields, "yield_10y", "UST10Y", "US 10Y yield", "%", "Discount rate", "U.S. Treasury"),
        _macro_point(slope, "value", "UST10Y2Y", "10Y-2Y spread", "%", "Growth cycle", "U.S. Treasury"),
        _macro_point(vix, "vix", "VIX", "VIX", "", "Risk appetite", "Cboe"),
        _macro_point(dxy, "dxy", "DXY", "US Dollar Index", "", "USD conditions", "Yahoo Finance"),
    ]
    if wti is not None:
        points.append(_macro_point(wti, "wti", "WTI", "WTI crude futures", " USD/bbl", "Inflation input", "Yahoo Finance"))
    return [p for p in points if p]


def _qlike(series: list[dict], key: str = "predicted") -> float:
    actual = np.array([s["actual"] for s in series])
    predicted = np.maximum(np.array([s[key] for s in series]), 1e-6)
    ratio = actual / predicted
    return float(np.mean(ratio - np.log(ratio) - 1))


def get_gold_snapshot() -> dict:
    history = _cached_history("GLD", "etf")
    yields, vix, dxy, wti = _cached_yields(), _cached_vix(), _cached_dxy(), _cached_wti()
    spot = _cached_spot()
    proxy_quote = _cached_quote("GLD", "etf")

    panel = build_gold_panel(history["rows"], yields, vix, dxy, wti)
    predictions, attention = _predict_latest("gold", panel)
    backtest = _load_backtest("gold")
    config = _load_config("gold")
    latest = panel.iloc[-1]

    return {
        "symbol": "GLD",
        "model": "Attention-pooling Transformer (2-head: daily + weekly return)",
        "source": history["source"], "as_of": str(latest["date"]),
        "observations": config["raw_observations"], "train_samples": config["train_samples"],
        "test_samples": config["test_samples"],
        "spot": spot,
        "proxy": {"symbol": "GLD", "last_close": float(latest["close"]), "quote": proxy_quote},
        "daily": {
            "predicted_return": predictions["daily_return"],
            "predicted_proxy_price": float(latest["close"] * np.exp(predictions["daily_return"])),
            "metrics": backtest["metrics"]["daily_return"],
            "series": backtest["series"]["daily_return"],
        },
        "weekly": {
            "predicted_return": predictions["weekly_return"],
            "predicted_proxy_price": float(latest["close"] * np.exp(predictions["weekly_return"])),
            "metrics": backtest["metrics"]["weekly_return"],
            "series": backtest["series"]["weekly_return"],
        },
        "macros": macro_snapshot(yields, vix, dxy, wti),
        "attention": attention,
        "data_warnings": [w for w in [history["warning"]] if w],
        "refreshed_at": datetime.now(timezone.utc).isoformat(),
    }


def get_stock_snapshot(symbol: str) -> dict:
    symbol = symbol.upper()
    if symbol not in STOCK_METADATA:
        raise ValueError(f"Unsupported symbol: {symbol}. Supported: {', '.join(STOCK_METADATA)}")

    history = _cached_history(symbol, "stocks")
    yields, vix, dxy = _cached_yields(), _cached_vix(), _cached_dxy()
    quote = _cached_quote(symbol, "stocks")

    panel = build_stock_panel(history["rows"])
    predictions, attention = _predict_latest(symbol, panel)
    backtest = _load_backtest(symbol)
    config = _load_config(symbol)
    latest = panel.iloc[-1]

    vol_series = backtest["series"]["vol_5"]
    vol_metrics = {
        **backtest["metrics"]["vol_5"],
        "qlike": _qlike(vol_series, "predicted"),
        "baseline_qlike": _qlike(vol_series, "baseline"),
    }
    predicted_vol = float(np.clip(predictions["vol_5"], 0.01, 2.0))
    trailing_vol = float(latest["rv_5d"]) if not np.isnan(latest["rv_5d"]) else None

    return {
        "symbol": symbol, **STOCK_METADATA[symbol],
        "model": "Attention-pooling Transformer (2-head: next-day return + 5-day volatility)",
        "source": history["source"], "as_of": str(latest["date"]),
        "observations": config["raw_observations"], "train_samples": config["train_samples"],
        "test_samples": config["test_samples"],
        "quote": quote,
        "last_close": float(latest["close"]),
        "predicted_return": predictions["next_return"],
        "predicted_close": float(latest["close"] * np.exp(predictions["next_return"])),
        "trailing_volatility": trailing_vol,
        "predicted_volatility": predicted_vol,
        "price_metrics": backtest["metrics"]["next_return"],
        "volatility_metrics": vol_metrics,
        "price_series": backtest["series"]["next_return"],
        "volatility_series": vol_series,
        "recent_prices": [{"label": str(row["date"]), "actual": float(row["close"])} for _, row in panel.tail(60).iterrows()],
        "macros": macro_snapshot(yields, vix, dxy),
        "attention": attention,
        "data_warnings": [w for w in [history["warning"]] if w],
        "refreshed_at": datetime.now(timezone.utc).isoformat(),
    }
