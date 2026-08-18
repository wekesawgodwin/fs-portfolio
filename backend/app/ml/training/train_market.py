"""
Trains the attention-pooling forecaster for the gold proxy (GLD; 2 heads:
daily + weekly return) and for each of the site's five equity tickers
(AAPL, MSFT, NVDA, JPM, XOM; 2 heads: next-day return + 5-day realized
vol), using real historical data pulled live from the same providers
app/api/market/route.ts used to use (Nasdaq/Yahoo OHLCV, treasury.gov
yields, Cboe VIX, Yahoo DXY/WTI).

Usage:
    backend/.venv/Scripts/python -m app.ml.training.train_market
    backend/.venv/Scripts/python -m app.ml.training.train_market --skip-gold --symbols AAPL

Produces, per symbol, in app/ml/checkpoints/market/<SYMBOL>/:
    model.pt, config.json, scaler.json, context_scaler.json, backtest.json
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import torch
from torch import nn

from app.ml import market_data as md
from app.ml.market.dataset import (
    GOLD_CONTEXT_COLUMNS,
    GOLD_FEATURE_COLUMNS,
    GOLD_HEADS,
    SEQ_LEN,
    STOCK_CONTEXT_COLUMNS,
    STOCK_FEATURE_COLUMNS,
    STOCK_HEADS,
    FeatureScaler,
    build_gold_panel,
    build_samples,
    build_stock_panel,
)
from app.ml.market.model import AttentionPoolingForecaster

CHECKPOINT_ROOT = Path(__file__).resolve().parents[2] / "ml" / "checkpoints" / "market"
STOCK_TICKERS = ["AAPL", "MSFT", "NVDA", "JPM", "XOM"]
RETURN_HEADS = {"daily_return", "weekly_return", "next_return"}
RANDOM_STATE = 42


def chronological_split(n: int, test_frac: float = 0.2, val_frac: float = 0.1):
    test_start = int(n * (1 - test_frac))
    train_end = int(test_start * (1 - val_frac))
    return slice(0, train_end), slice(train_end, test_start), slice(test_start, n)


def train_forecaster(sequence, context, targets: dict, head_names, n_context, seq_len, epochs=150, patience=15):
    torch.manual_seed(RANDOM_STATE)
    n = sequence.shape[0]
    train_idx, val_idx, test_idx = chronological_split(n)

    feat_scaler = FeatureScaler.fit(sequence[train_idx].reshape(-1, sequence.shape[-1]))
    seq_scaled = feat_scaler.transform(sequence.reshape(-1, sequence.shape[-1])).reshape(sequence.shape).astype(np.float32)

    if n_context > 0:
        ctx_scaler = FeatureScaler.fit(context[train_idx])
        ctx_scaled = ctx_scaler.transform(context).astype(np.float32)
    else:
        ctx_scaler = FeatureScaler([], [])
        ctx_scaled = None

    target_stack = np.stack([targets[name] for name in head_names], axis=1).astype(np.float32)

    def subset(sl):
        seq_t = torch.tensor(seq_scaled[sl])
        ctx_t = torch.tensor(ctx_scaled[sl]) if ctx_scaled is not None else None
        y_t = torch.tensor(target_stack[sl])
        return seq_t, ctx_t, y_t

    x_seq_train, x_ctx_train, y_train = subset(train_idx)
    x_seq_val, x_ctx_val, y_val = subset(val_idx)

    model = AttentionPoolingForecaster(
        n_features=sequence.shape[-1], head_names=head_names, n_context=n_context,
        seq_len=seq_len, d_model=32, num_heads=4, ff_dim=64, num_layers=2, dropout=0.15,
    )
    optimizer = torch.optim.Adam(model.parameters(), lr=1e-3, weight_decay=1e-5)
    loss_fn = nn.MSELoss()

    best_val, best_state, patience_left = float("inf"), None, patience
    batch_size = 32
    n_train = x_seq_train.shape[0]

    for epoch in range(epochs):
        model.train()
        perm = torch.randperm(n_train)
        for start in range(0, n_train, batch_size):
            idx = perm[start:start + batch_size]
            optimizer.zero_grad()
            pred = model(x_seq_train[idx], x_ctx_train[idx] if x_ctx_train is not None else None)
            loss = loss_fn(pred, y_train[idx])
            loss.backward()
            optimizer.step()

        model.eval()
        with torch.no_grad():
            val_pred = model(x_seq_val, x_ctx_val)
            val_loss = loss_fn(val_pred, y_val).item()

        if val_loss < best_val - 1e-6:
            best_val = val_loss
            best_state = {k: v.clone() for k, v in model.state_dict().items()}
            patience_left = patience
        else:
            patience_left -= 1
            if patience_left <= 0:
                print(f"    early stopping at epoch {epoch + 1} (best val_loss={best_val:.6f})")
                break
    else:
        print(f"    completed {epochs} epochs (best val_loss={best_val:.6f})")

    if best_state is not None:
        model.load_state_dict(best_state)
    model.eval()
    return model, feat_scaler, ctx_scaler, (train_idx, val_idx, test_idx), seq_scaled, ctx_scaled, target_stack


def evaluate(model, seq_scaled, ctx_scaled, target_stack, head_names, test_idx, base_price, baseline_vol, dates):
    with torch.no_grad():
        seq_t = torch.tensor(seq_scaled[test_idx])
        ctx_t = torch.tensor(ctx_scaled[test_idx]) if ctx_scaled is not None else None
        pred, attn, _ = model(seq_t, ctx_t, return_attention=True)
    pred = pred.numpy()
    attn = attn.numpy()
    actual = target_stack[test_idx]
    test_dates = dates[test_idx]
    test_base_price = base_price[test_idx]
    test_baseline_vol = baseline_vol[test_idx]

    metrics, series = {}, {}
    for i, name in enumerate(head_names):
        p, a = pred[:, i], actual[:, i]
        baseline = np.zeros_like(a) if name in RETURN_HEADS else test_baseline_vol
        rmse = float(np.sqrt(np.mean((p - a) ** 2)))
        baseline_rmse = float(np.sqrt(np.mean((baseline - a) ** 2)))
        entry = {"rmse": rmse, "baseline_rmse": baseline_rmse, "mae": float(np.mean(np.abs(p - a)))}
        if name in RETURN_HEADS:
            entry["direction"] = float(np.mean(np.sign(p) == np.sign(a)))
        metrics[name] = entry

        if name in RETURN_HEADS:
            series[name] = [
                {
                    "label": str(test_dates[j]),
                    "actual": float(test_base_price[j] * np.exp(a[j])),
                    "predicted": float(test_base_price[j] * np.exp(p[j])),
                    "baseline": float(test_base_price[j]),
                }
                for j in range(len(a))
            ]
        else:
            series[name] = [
                {"label": str(test_dates[j]), "actual": float(a[j]), "predicted": float(p[j]), "baseline": float(baseline[j])}
                for j in range(len(a))
            ]

    return metrics, series, attn[-1].tolist()


def save_checkpoint(symbol: str, model, feat_scaler, ctx_scaler, config, metrics, series, attention):
    out_dir = CHECKPOINT_ROOT / symbol
    out_dir.mkdir(parents=True, exist_ok=True)
    torch.save(model.state_dict(), out_dir / "model.pt")
    (out_dir / "config.json").write_text(json.dumps(config, indent=2))
    (out_dir / "scaler.json").write_text(json.dumps(feat_scaler.to_dict()))
    (out_dir / "context_scaler.json").write_text(json.dumps(ctx_scaler.to_dict()))
    (out_dir / "backtest.json").write_text(json.dumps({"metrics": metrics, "series": series, "attention": attention}, indent=2))
    print(f"  saved {out_dir}")


def train_gold():
    print("\n=== Gold (GLD proxy) ===")
    print("Fetching gold + macro data...")
    gld_rows, gld_source, gld_warning = md.fetch_market_history("GLD", "etf")
    yields = md.fetch_treasury_yields(2019)
    vix = md.fetch_vix_history()
    dxy = md.fetch_dxy_history()
    wti = md.fetch_wti_history()
    print(f"  GLD: {len(gld_rows)} rows from {gld_source}")

    panel = build_gold_panel(gld_rows, yields, vix, dxy, wti)
    samples = build_samples(panel, GOLD_FEATURE_COLUMNS, GOLD_CONTEXT_COLUMNS, GOLD_HEADS, SEQ_LEN)
    print(f"  {samples['sequence'].shape[0]} windowed samples")

    model, feat_scaler, ctx_scaler, (train_idx, val_idx, test_idx), seq_scaled, ctx_scaled, target_stack = train_forecaster(
        samples["sequence"], samples["context"], samples["targets"], GOLD_HEADS,
        n_context=len(GOLD_CONTEXT_COLUMNS), seq_len=SEQ_LEN,
    )
    metrics, series, attention = evaluate(
        model, seq_scaled, ctx_scaled, target_stack, GOLD_HEADS, test_idx,
        samples["base_price"], samples["baseline_vol"], samples["dates"],
    )
    print("  metrics:", json.dumps(metrics, indent=2))

    config = {
        "symbol": "GLD", "feature_columns": GOLD_FEATURE_COLUMNS, "context_columns": GOLD_CONTEXT_COLUMNS,
        "head_names": GOLD_HEADS, "seq_len": SEQ_LEN, "d_model": 32, "num_heads": 4, "ff_dim": 64,
        "num_layers": 2, "dropout": 0.15,
        "raw_observations": len(gld_rows), "total_samples": int(samples["sequence"].shape[0]),
        "train_samples": train_idx.stop - train_idx.start,
        "val_samples": val_idx.stop - val_idx.start,
        "test_samples": test_idx.stop - test_idx.start,
        "last_date": str(samples["dates"][-1]),
    }
    save_checkpoint("gold", model, feat_scaler, ctx_scaler, config, metrics, series, attention)


def train_stock(symbol: str):
    print(f"\n=== {symbol} ===")
    rows, source, warning = md.fetch_market_history(symbol, "stocks")
    print(f"  {symbol}: {len(rows)} rows from {source}")

    panel = build_stock_panel(rows)
    samples = build_samples(panel, STOCK_FEATURE_COLUMNS, STOCK_CONTEXT_COLUMNS, STOCK_HEADS, SEQ_LEN)
    print(f"  {samples['sequence'].shape[0]} windowed samples")

    model, feat_scaler, ctx_scaler, (train_idx, val_idx, test_idx), seq_scaled, ctx_scaled, target_stack = train_forecaster(
        samples["sequence"], samples["context"], samples["targets"], STOCK_HEADS,
        n_context=len(STOCK_CONTEXT_COLUMNS), seq_len=SEQ_LEN,
    )
    metrics, series, attention = evaluate(
        model, seq_scaled, ctx_scaled, target_stack, STOCK_HEADS, test_idx,
        samples["base_price"], samples["baseline_vol"], samples["dates"],
    )
    print("  metrics:", json.dumps(metrics, indent=2))

    config = {
        "symbol": symbol, "feature_columns": STOCK_FEATURE_COLUMNS, "context_columns": STOCK_CONTEXT_COLUMNS,
        "head_names": STOCK_HEADS, "seq_len": SEQ_LEN, "d_model": 32, "num_heads": 4, "ff_dim": 64,
        "num_layers": 2, "dropout": 0.15,
        "raw_observations": len(rows), "total_samples": int(samples["sequence"].shape[0]),
        "train_samples": train_idx.stop - train_idx.start,
        "val_samples": val_idx.stop - val_idx.start,
        "test_samples": test_idx.stop - test_idx.start,
        "last_date": str(samples["dates"][-1]),
    }
    save_checkpoint(symbol, model, feat_scaler, ctx_scaler, config, metrics, series, attention)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--symbols", nargs="*", default=STOCK_TICKERS)
    parser.add_argument("--skip-gold", action="store_true")
    parser.add_argument("--skip-stocks", action="store_true")
    args = parser.parse_args()

    CHECKPOINT_ROOT.mkdir(parents=True, exist_ok=True)

    if not args.skip_gold:
        train_gold()

    if not args.skip_stocks:
        for symbol in args.symbols:
            train_stock(symbol)

    print("\nDone.")


if __name__ == "__main__":
    main()
