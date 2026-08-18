"""
Trains and evaluates the fraud-detection pipeline on the real "carclaims"
auto insurance dataset (15,420 real 1994-96 US claims), replicating:

    Aslam, F., Hunjra, A.I., Ftiti, Z., Louhichi, W., Shams, T. (2022).
    "Insurance fraud detection: Evidence from artificial intelligence and
    machine learning." Research in International Business and Finance,
    62, 101744.

...as a baseline (Boruta + Logistic Regression / SVM / Naive Bayes), then
extends it with a feature-attention Transformer classifier (this project's
own extension, not in the paper). Every model's classification threshold
is chosen by maximizing F1 on a held-out VALIDATION split (never the test
set) -- the default 0.5 threshold makes both the SVM and the neural net
degenerate into "predict everyone innocent" on this ~6% fraud-rate data.

Usage:
    backend/.venv/Scripts/python -m app.ml.training.train_fraud

Produces (in app/ml/checkpoints/fraud/):
    scaler.pkl, token_scaler.pkl, feature_names.json
    boruta_results.json
    model_comparison.json
    logreg.pkl, svm.pkl, nb.pkl
    dl_model.pt, dl_config.json
    test_claims.json
"""

from __future__ import annotations

import io
import json
import pickle
import time
from pathlib import Path

import numpy as np
import pandas as pd
import requests
import torch
from sklearn.calibration import CalibratedClassifierCV
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    matthews_corrcoef,
    precision_score,
    recall_score,
)
from sklearn.model_selection import train_test_split
from sklearn.naive_bayes import GaussianNB
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC
from torch import nn

from app.ml.fraud.boruta import run_boruta
from app.ml.fraud.model import FeatureAttentionClassifier
from app.ml.fraud.preprocess import build_feature_matrix, build_token_matrix, load_raw

CARCLAIMS_URL = "https://raw.githubusercontent.com/Rashmi-77/Vehicle-Insurance-Fraud-Detection/main/carclaims.csv"
DATA_DIR = Path(__file__).resolve().parents[2] / "ml" / "checkpoints" / "fraud" / "data"
CHECKPOINT_DIR = Path(__file__).resolve().parents[2] / "ml" / "checkpoints" / "fraud"

RANDOM_STATE = 42
TEST_SIZE = 0.2
VAL_SIZE = 0.15


def fetch_carclaims() -> Path:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    out_path = DATA_DIR / "carclaims.csv"
    print("Fetching carclaims.csv...")
    text = requests.get(CARCLAIMS_URL, timeout=30).text
    out_path.write_text(text)
    df = pd.read_csv(io.StringIO(text))
    n_fraud = (df["FraudFound"] == "Yes").sum()
    print(f"  {len(df)} rows, {len(df.columns)} columns, {n_fraud} fraudulent ({n_fraud / len(df):.2%})")
    return out_path


def compute_metrics(y_true, y_pred) -> dict:
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred).ravel()
    return {
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "precision": float(precision_score(y_true, y_pred, zero_division=0)),
        "recall": float(recall_score(y_true, y_pred, zero_division=0)),
        "specificity": float(tn / (tn + fp)) if (tn + fp) > 0 else 0.0,
        "f1": float(f1_score(y_true, y_pred, zero_division=0)),
        "mcc": float(matthews_corrcoef(y_true, y_pred)),
        "confusion_matrix": {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)},
    }


def best_f1_threshold(y_true, probs) -> float:
    best_t, best_f1 = 0.5, -1.0
    for t in np.arange(0.01, 1.0, 0.01):
        pred = (probs >= t).astype(int)
        f1 = f1_score(y_true, pred, zero_division=0)
        if f1 > best_f1:
            best_f1, best_t = f1, t
    return float(best_t)


def train_dl_model(
    num_ord_train, nom_codes_train, y_train,
    num_ord_val, nom_codes_val, y_val,
    vocab_sizes: list[int],
) -> tuple[FeatureAttentionClassifier, dict]:
    torch.manual_seed(RANDOM_STATE)

    model = FeatureAttentionClassifier(
        n_numeric_ordinal=num_ord_train.shape[1],
        nominal_vocab_sizes=vocab_sizes,
        d_model=24, num_heads=4, ff_dim=48, num_layers=2, dropout=0.2,
    )
    optimizer = torch.optim.Adam(model.parameters(), lr=1e-3)
    bce = nn.BCEWithLogitsLoss(reduction="none")

    n_pos = int(y_train.sum())
    n_neg = len(y_train) - n_pos
    w0, w1 = len(y_train) / (2 * n_neg), len(y_train) / (2 * n_pos)

    def to_tensors(num_ord, nom_codes, y=None):
        t_num = torch.tensor(num_ord, dtype=torch.float32)
        t_nom = torch.tensor(nom_codes, dtype=torch.long)
        if y is None:
            return t_num, t_nom
        return t_num, t_nom, torch.tensor(y, dtype=torch.float32)

    x_num_tr, x_nom_tr, y_tr = to_tensors(num_ord_train, nom_codes_train, y_train)
    x_num_val, x_nom_val, y_val_t = to_tensors(num_ord_val, nom_codes_val, y_val)
    sample_weight = torch.where(y_tr == 1, torch.tensor(w1), torch.tensor(w0))

    batch_size = 64
    n = x_num_tr.shape[0]
    best_val_loss = float("inf")
    best_state = None
    patience, patience_left = 8, 8

    for epoch in range(60):
        model.train()
        perm = torch.randperm(n)
        epoch_loss = 0.0
        for start in range(0, n, batch_size):
            idx = perm[start:start + batch_size]
            optimizer.zero_grad()
            logits = model(x_num_tr[idx], x_nom_tr[idx])
            loss = (bce(logits, y_tr[idx]) * sample_weight[idx]).mean()
            loss.backward()
            optimizer.step()
            epoch_loss += loss.item() * len(idx)
        epoch_loss /= n

        model.eval()
        with torch.no_grad():
            val_logits = model(x_num_val, x_nom_val)
            val_loss = nn.functional.binary_cross_entropy_with_logits(val_logits, y_val_t).item()

        print(f"    epoch {epoch + 1:2d}  train_loss={epoch_loss:.4f}  val_loss={val_loss:.4f}")
        if val_loss < best_val_loss - 1e-5:
            best_val_loss = val_loss
            best_state = {k: v.clone() for k, v in model.state_dict().items()}
            patience_left = patience
        else:
            patience_left -= 1
            if patience_left <= 0:
                print(f"    early stopping at epoch {epoch + 1}")
                break

    if best_state is not None:
        model.load_state_dict(best_state)
    model.eval()
    return model, {"best_val_loss": best_val_loss}


def main():
    CHECKPOINT_DIR.mkdir(parents=True, exist_ok=True)
    np.random.seed(RANDOM_STATE)

    carclaims_path = fetch_carclaims()
    df = load_raw(carclaims_path.parent)
    X, y, feature_names, display_df = build_feature_matrix(df)
    print(f"  {X.shape[0]} claims, {X.shape[1]} encoded features, {y.mean():.2%} fraud rate")

    X_trainval, X_test, y_trainval, y_test, display_trainval, display_test = train_test_split(
        X, y, display_df, test_size=TEST_SIZE, stratify=y, random_state=RANDOM_STATE
    )
    X_train, X_val, y_train, y_val = train_test_split(
        X_trainval, y_trainval, test_size=VAL_SIZE, stratify=y_trainval, random_state=RANDOM_STATE
    )
    print(f"  {len(X_train)} train / {len(X_val)} val (threshold tuning) / {len(X_test)} test")

    scaler = StandardScaler().fit(X_train)
    X_train_s = scaler.transform(X_train)
    X_val_s = scaler.transform(X_val)
    X_test_s = scaler.transform(X_test)

    print("\nRunning Boruta feature selection...")
    t0 = time.time()
    boruta_results = run_boruta(pd.DataFrame(X_train_s, columns=feature_names), y_train.reset_index(drop=True))
    print(f"  Boruta took {time.time() - t0:.1f}s")
    confirmed = [r for r in boruta_results if r.confirmed]
    print(f"  {len(confirmed)} of {len(feature_names)} features confirmed important")
    print(f"  Top 3: {[r.feature for r in boruta_results[:3]]} (paper claims Fault, BasePolicy, AgeOfPolicyHolder)")

    print("\nTraining classical models...")
    models_results, thresholds = {}, {}

    logreg = LogisticRegression(max_iter=2000, class_weight="balanced", random_state=RANDOM_STATE)
    logreg.fit(X_train_s, y_train)
    t = best_f1_threshold(y_val, logreg.predict_proba(X_val_s)[:, 1])
    pred = (logreg.predict_proba(X_test_s)[:, 1] >= t).astype(int)
    models_results["logistic_regression"] = compute_metrics(y_test, pred)
    thresholds["logistic_regression"] = t
    print(f"  Logistic Regression: threshold={t:.2f} acc={models_results['logistic_regression']['accuracy']:.3f} f1={models_results['logistic_regression']['f1']:.3f}")

    svm = CalibratedClassifierCV(SVC(kernel="rbf", class_weight="balanced", random_state=RANDOM_STATE), ensemble=False, cv=3)
    svm.fit(X_train_s, y_train)
    t = best_f1_threshold(y_val, svm.predict_proba(X_val_s)[:, 1])
    pred = (svm.predict_proba(X_test_s)[:, 1] >= t).astype(int)
    models_results["svm"] = compute_metrics(y_test, pred)
    thresholds["svm"] = t
    print(f"  SVM: threshold={t:.2f} acc={models_results['svm']['accuracy']:.3f} f1={models_results['svm']['f1']:.3f}")

    nb = GaussianNB()
    nb.fit(X_train_s, y_train)
    t = best_f1_threshold(y_val, nb.predict_proba(X_val_s)[:, 1])
    pred = (nb.predict_proba(X_test_s)[:, 1] >= t).astype(int)
    models_results["naive_bayes"] = compute_metrics(y_test, pred)
    thresholds["naive_bayes"] = t
    print(f"  Naive Bayes: threshold={t:.2f} acc={models_results['naive_bayes']['accuracy']:.3f} f1={models_results['naive_bayes']['f1']:.3f}")

    print("\nTraining feature-attention Transformer...")
    num_ord, nom_codes, vocab_sizes, y_full = build_token_matrix(df)
    token_names = list(num_ord.columns) + list(nom_codes.columns)

    num_ord_train, num_ord_val, num_ord_test = num_ord.loc[X_train.index], num_ord.loc[X_val.index], num_ord.loc[X_test.index]
    nom_codes_train, nom_codes_val, nom_codes_test = nom_codes.loc[X_train.index], nom_codes.loc[X_val.index], nom_codes.loc[X_test.index]

    token_scaler = StandardScaler().fit(num_ord_train)
    num_ord_train_s = token_scaler.transform(num_ord_train)
    num_ord_val_s = token_scaler.transform(num_ord_val)
    num_ord_test_s = token_scaler.transform(num_ord_test)

    dl_model, _ = train_dl_model(
        num_ord_train_s, nom_codes_train.to_numpy(), y_train.to_numpy(),
        num_ord_val_s, nom_codes_val.to_numpy(), y_val.to_numpy(),
        list(vocab_sizes.values()),
    )

    def dl_probs_for(num_s, nom):
        with torch.no_grad():
            logits = dl_model(torch.tensor(num_s, dtype=torch.float32), torch.tensor(nom.to_numpy(), dtype=torch.long))
        return torch.sigmoid(logits).numpy()

    dl_val_probs = dl_probs_for(num_ord_val_s, nom_codes_val)
    t = best_f1_threshold(y_val, dl_val_probs)
    dl_test_probs = dl_probs_for(num_ord_test_s, nom_codes_test)
    dl_pred = (dl_test_probs >= t).astype(int)
    models_results["feature_attention_nn"] = compute_metrics(y_test, dl_pred)
    thresholds["feature_attention_nn"] = t
    print(f"  Feature-Attention NN: threshold={t:.2f} acc={models_results['feature_attention_nn']['accuracy']:.3f} f1={models_results['feature_attention_nn']['f1']:.3f}")

    best_acc_model = max(models_results, key=lambda m: models_results[m]["accuracy"])
    best_f1_model = max(models_results, key=lambda m: models_results[m]["f1"])
    print(f"\nBest accuracy: {best_acc_model} (paper claims svm)")
    print(f"Best F1: {best_f1_model} (paper claims logistic_regression)")

    sample_n = min(500, num_ord_test_s.shape[0])
    with torch.no_grad():
        _, dl_attn, _ = dl_model(
            torch.tensor(num_ord_test_s[:sample_n], dtype=torch.float32),
            torch.tensor(nom_codes_test.to_numpy()[:sample_n], dtype=torch.long),
            return_attention=True,
        )
    dl_attn = dl_attn.numpy().mean(axis=0)
    dl_feature_ranking = sorted(zip(token_names, dl_attn.tolist()), key=lambda t: -t[1])
    print("\nFeature-Attention NN's top 10 columns:")
    for name, w in dl_feature_ranking[:10]:
        print(f"    {name:35s} attn={w:.4f}")

    with open(CHECKPOINT_DIR / "scaler.pkl", "wb") as f:
        pickle.dump(scaler, f)
    with open(CHECKPOINT_DIR / "logreg.pkl", "wb") as f:
        pickle.dump(logreg, f)
    with open(CHECKPOINT_DIR / "svm.pkl", "wb") as f:
        pickle.dump(svm, f)
    with open(CHECKPOINT_DIR / "nb.pkl", "wb") as f:
        pickle.dump(nb, f)
    with open(CHECKPOINT_DIR / "token_scaler.pkl", "wb") as f:
        pickle.dump(token_scaler, f)

    torch.save(dl_model.state_dict(), CHECKPOINT_DIR / "dl_model.pt")
    with open(CHECKPOINT_DIR / "dl_config.json", "w") as f:
        json.dump({
            "n_numeric_ordinal": num_ord.shape[1],
            "nominal_vocab_sizes": list(vocab_sizes.values()),
            "numeric_ordinal_columns": list(num_ord.columns),
            "nominal_columns": list(nom_codes.columns),
            "nominal_categories": {col: sorted(df[col].astype(str).unique().tolist()) for col in nom_codes.columns},
            "d_model": 24, "num_heads": 4, "ff_dim": 48, "num_layers": 2, "dropout": 0.2,
        }, f, indent=2)

    with open(CHECKPOINT_DIR / "feature_names.json", "w") as f:
        json.dump(feature_names, f)

    with open(CHECKPOINT_DIR / "boruta_results.json", "w") as f:
        json.dump({
            "results": [{"feature": r.feature, "hit_rate": r.hit_rate, "p_value": r.p_value, "confirmed": r.confirmed} for r in boruta_results],
            "dl_attention_ranking": [{"feature": n, "attention_weight": w} for n, w in dl_feature_ranking],
            "paper_claimed_top_features": ["Fault", "BasePolicy", "AgeOfPolicyHolder"],
        }, f, indent=2)

    with open(CHECKPOINT_DIR / "model_comparison.json", "w") as f:
        json.dump({
            "models": models_results,
            "thresholds": thresholds,
            "paper_claims": {"best_accuracy_model": "svm", "best_f1_model": "logistic_regression"},
            "this_run": {"best_accuracy_model": best_acc_model, "best_f1_model": best_f1_model},
        }, f, indent=2)

    all_probs = {
        "logistic_regression": logreg.predict_proba(X_test_s)[:, 1],
        "svm": svm.predict_proba(X_test_s)[:, 1],
        "naive_bayes": nb.predict_proba(X_test_s)[:, 1],
        "feature_attention_nn": dl_test_probs,
    }
    claims_out = []
    display_test_reset = display_test.reset_index(drop=True)
    y_test_reset = y_test.reset_index(drop=True)
    for i in range(len(X_test)):
        row = display_test_reset.iloc[i].to_dict()
        row = {k: (v if not isinstance(v, (np.integer, np.floating)) else v.item()) for k, v in row.items()}
        claims_out.append({
            "claim_id": i, **row,
            "actual_fraud": bool(y_test_reset.iloc[i]),
            "predicted_probability": {m: float(all_probs[m][i]) for m in all_probs},
        })
    with open(CHECKPOINT_DIR / "test_claims.json", "w") as f:
        json.dump(claims_out, f)

    print(f"\nDone. Artifacts saved to {CHECKPOINT_DIR}")


if __name__ == "__main__":
    main()
