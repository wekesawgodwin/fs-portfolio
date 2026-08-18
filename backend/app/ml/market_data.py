"""
Real market/macro data fetchers, ported from the Next.js API route this
project used to run its (fake, request-time-trained) ridge regression in:
app/api/market/route.ts. Same providers, same endpoints -- reused here so
training data and live inference data come from the exact same sources
(no train/serve skew) and no new third-party dependency is introduced.

All functions return pandas DataFrames sorted ascending by date. Network
calls are plain synchronous `requests` -- this module is used both by
one-off training scripts and, wrapped with a short TTL cache in
app/ml/market/inference.py, by live request handlers.
"""

from __future__ import annotations

import io
import re
from datetime import datetime, timezone

import pandas as pd
import requests

USER_AGENT = "Mozilla/5.0 (compatible; MLPortfolio/2.0; educational)"
_HEADERS_JSON = {"Accept": "application/json, text/plain, */*", "User-Agent": USER_AGENT}
_HEADERS_XML = {"Accept": "application/xml,text/xml", "User-Agent": USER_AGENT}
_HEADERS_CSV = {"Accept": "text/csv", "User-Agent": USER_AGENT}

NASDAQ_BASE = "https://api.nasdaq.com/api/quote"


def _num(value) -> float:
    if value is None:
        return float("nan")
    text = re.sub(r"[$,%]", "", str(value)).strip()
    try:
        return float(text)
    except ValueError:
        return float("nan")


def fetch_nasdaq_history(symbol: str, asset_class: str = "stocks") -> pd.DataFrame:
    url = f"{NASDAQ_BASE}/{symbol}/historical"
    params = {"assetclass": asset_class, "limit": "5000", "fromdate": "2019-01-01"}
    response = requests.get(url, params=params, headers=_HEADERS_JSON, timeout=20)
    response.raise_for_status()
    rows = response.json().get("data", {}).get("tradesTable", {}).get("rows") or []
    if not rows:
        raise ValueError(f"No Nasdaq history returned for {symbol}")

    records = []
    for row in rows:
        month, day, year = row["date"].split("/")
        records.append(
            {
                "date": f"{year}-{month.zfill(2)}-{day.zfill(2)}",
                "open": _num(row.get("open")),
                "high": _num(row.get("high")),
                "low": _num(row.get("low")),
                "close": _num(row.get("close")),
                "volume": _num(row.get("volume")),
            }
        )
    df = pd.DataFrame(records).dropna()
    return df.sort_values("date").reset_index(drop=True)


def fetch_yahoo_history(symbol: str, start: str = "2019-01-01") -> pd.DataFrame:
    period1 = int(datetime.strptime(start, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp())
    period2 = int(datetime.now(timezone.utc).timestamp()) + 86400
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
    params = {"period1": period1, "period2": period2, "interval": "1d", "events": "history"}
    response = requests.get(url, params=params, headers=_HEADERS_JSON, timeout=20)
    response.raise_for_status()
    payload = response.json()
    result = (payload.get("chart") or {}).get("result") or [None]
    result = result[0]
    if not result:
        raise ValueError(f"No Yahoo Finance history returned for {symbol}")

    timestamps = result.get("timestamp") or []
    quote = ((result.get("indicators") or {}).get("quote") or [{}])[0]
    records = []
    for i, ts in enumerate(timestamps):
        o, h, l, c, v = (
            (quote.get("open") or [])[i] if i < len(quote.get("open") or []) else None,
            (quote.get("high") or [])[i] if i < len(quote.get("high") or []) else None,
            (quote.get("low") or [])[i] if i < len(quote.get("low") or []) else None,
            (quote.get("close") or [])[i] if i < len(quote.get("close") or []) else None,
            (quote.get("volume") or [])[i] if i < len(quote.get("volume") or []) else None,
        )
        if None in (o, h, l, c) or c <= 0 or o <= 0 or h <= 0 or l <= 0:
            continue
        records.append(
            {
                "date": datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d"),
                "open": float(o), "high": float(h), "low": float(l), "close": float(c),
                "volume": float(v or 0),
            }
        )
    if len(records) < 150:
        raise ValueError(f"Insufficient Yahoo Finance history for {symbol}")
    return pd.DataFrame(records).sort_values("date").reset_index(drop=True)


def fetch_market_history(symbol: str, asset_class: str = "stocks") -> tuple[pd.DataFrame, str, str | None]:
    """Nasdaq first, Yahoo Finance fallback -- matches route.ts's fetchMarketHistory."""
    try:
        return fetch_nasdaq_history(symbol, asset_class), "Nasdaq historical OHLCV", None
    except Exception as nasdaq_error:  # noqa: BLE001 - deliberately broad, mirrors TS fallback
        rows = fetch_yahoo_history(symbol)
        return rows, "Yahoo Finance historical fallback", str(nasdaq_error)


def fetch_treasury_yields(start_year: int = 2019) -> pd.DataFrame:
    """US 10Y and 2Y nominal par yields, daily, from the Treasury's own XML feed."""
    current_year = datetime.now(timezone.utc).year
    frames = []
    for year in range(start_year, current_year + 1):
        url = (
            "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/"
            "pages/xml?data=daily_treasury_yield_curve&field_tdr_date_value=" + str(year)
        )
        try:
            response = requests.get(url, headers=_HEADERS_XML, timeout=20)
            response.raise_for_status()
        except requests.RequestException:
            continue
        blocks = re.findall(r"<m:properties>[\s\S]*?</m:properties>", response.text, flags=re.IGNORECASE)
        for block in blocks:
            date_match = re.search(r"<d:NEW_DATE[^>]*>([^<]+)</d:NEW_DATE>", block, re.IGNORECASE)
            ten_match = re.search(r"<d:BC_10YEAR[^>]*>([^<]+)</d:BC_10YEAR>", block, re.IGNORECASE)
            two_match = re.search(r"<d:BC_2YEAR[^>]*>([^<]+)</d:BC_2YEAR>", block, re.IGNORECASE)
            if not (date_match and ten_match and two_match):
                continue
            frames.append(
                {
                    "date": date_match.group(1)[:10],
                    "yield_10y": _num(ten_match.group(1)),
                    "yield_2y": _num(two_match.group(1)),
                }
            )
    if not frames:
        raise ValueError("US Treasury yield data unavailable")
    df = pd.DataFrame(frames).dropna()
    return df.sort_values("date").drop_duplicates("date").reset_index(drop=True)


def fetch_vix_history() -> pd.DataFrame:
    url = "https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv"
    response = requests.get(url, headers=_HEADERS_CSV, timeout=20)
    response.raise_for_status()
    df = pd.read_csv(io.StringIO(response.text))
    df.columns = [c.strip().upper() for c in df.columns]
    df["date"] = pd.to_datetime(df["DATE"]).dt.strftime("%Y-%m-%d")
    df = df.rename(columns={"CLOSE": "vix"})[["date", "vix"]]
    return df.dropna().sort_values("date").reset_index(drop=True)


def fetch_dxy_history() -> pd.DataFrame:
    rows = fetch_yahoo_history("DX-Y.NYB")
    return rows[["date", "close"]].rename(columns={"close": "dxy"})


def fetch_wti_history() -> pd.DataFrame:
    rows = fetch_yahoo_history("CL=F")
    return rows[["date", "close"]].rename(columns={"close": "wti"})


def fetch_gold_spot() -> dict:
    """Live XAU/USD spot, for display only -- not used as a model feature."""
    try:
        response = requests.get("https://api.gold-api.com/price/XAU", headers=_HEADERS_JSON, timeout=10)
        response.raise_for_status()
        payload = response.json()
        return {
            "symbol": "XAU/USD", "price": float(payload["price"]), "currency": payload.get("currency", "USD"),
            "updated_at": payload.get("updatedAt", datetime.now(timezone.utc).isoformat()),
            "source": "Gold-API spot", "is_proxy": False,
        }
    except Exception:  # noqa: BLE001
        rows = fetch_yahoo_history("GC=F")
        last = rows.iloc[-1]
        return {
            "symbol": "GC=F", "price": float(last["close"]), "currency": "USD",
            "updated_at": str(last["date"]), "source": "Yahoo Finance COMEX futures fallback", "is_proxy": True,
        }


def fetch_current_quote(symbol: str, asset_class: str = "stocks") -> dict:
    try:
        url = f"{NASDAQ_BASE}/{symbol}/info"
        response = requests.get(url, params={"assetclass": asset_class}, headers=_HEADERS_JSON, timeout=15)
        response.raise_for_status()
        primary = (response.json().get("data") or {}).get("primaryData") or {}
        price = _num(primary.get("lastSalePrice"))
        if price != price:  # NaN check
            raise ValueError("no price")
        return {
            "price": price,
            "change": _num(primary.get("netChange")),
            "percent_change": _num(primary.get("percentageChange")),
            "as_of": primary.get("lastTradeTimestamp") or datetime.now(timezone.utc).isoformat(),
            "market_status": (response.json().get("data") or {}).get("marketStatus") or "Unknown",
            "is_real_time": primary.get("isRealTime") is True,
            "source": "Nasdaq Last Sale",
        }
    except Exception:  # noqa: BLE001
        rows = fetch_yahoo_history(symbol)
        last = rows.iloc[-1]
        return {
            "price": float(last["close"]), "change": None, "percent_change": None,
            "as_of": str(last["date"]), "market_status": "Fallback close", "is_real_time": False,
            "source": "Yahoo Finance historical fallback",
        }
