"""
Loads the trained fraud-detection artifacts once (lru_cache) and serves
predictions, the model-comparison table, Boruta results, and the held-out
claims queue. Heavy imports (torch) happen inside the loader functions,
never at module import time, so importing this module is cheap until a
fraud endpoint is actually hit.
"""

from __future__ import annotations

import json
import pickle
from functools import lru_cache
from pathlib import Path

import numpy as np

from app.config import get_settings
from app.ml.fraud.preprocess import NOMINAL_COLUMNS, NUMERIC_COLUMNS, ORDINAL_ORDERS

CHECKPOINT_DIR = Path(get_settings().ml_checkpoint_dir) / "fraud"

# A fairly unremarkable, low-risk-looking claim -- lets the scoring form
# work without the caller having to supply all ~30 fields.
DEFAULT_CLAIM = {
    "Month": "Jan", "WeekOfMonth": 2, "DayOfWeek": "Monday", "Make": "Honda",
    "AccidentArea": "Urban", "DayOfWeekClaimed": "Tuesday", "MonthClaimed": "Jan",
    "WeekOfMonthClaimed": 2, "Sex": "Male", "MaritalStatus": "Married", "Age": 35,
    "Fault": "Third Party", "PolicyType": "Sedan - Liability", "VehicleCategory": "Sedan",
    "VehiclePrice": "20,000 to 29,000", "RepNumber": 8, "Deductible": 400, "DriverRating": 2,
    "Days:Policy-Accident": "more than 30", "Days:Policy-Claim": "more than 30",
    "PastNumberOfClaims": "none", "AgeOfVehicle": "3 years", "AgeOfPolicyHolder": "31 to 35",
    "PoliceReportFiled": "No", "WitnessPresent": "No", "AgentType": "External",
    "NumberOfSuppliments": "none", "AddressChange-Claim": "no change", "NumberOfCars": "1 vehicle",
    "Year": 1995, "BasePolicy": "Liability",
}


@lru_cache(maxsize=1)
def _load_scaler():
    with open(CHECKPOINT_DIR / "scaler.pkl", "rb") as f:
        return pickle.load(f)


@lru_cache(maxsize=1)
def _load_token_scaler():
    with open(CHECKPOINT_DIR / "token_scaler.pkl", "rb") as f:
        return pickle.load(f)


@lru_cache(maxsize=1)
def _load_feature_names() -> list[str]:
    return json.loads((CHECKPOINT_DIR / "feature_names.json").read_text())


@lru_cache(maxsize=1)
def _load_classical_models() -> dict:
    models = {}
    for name, filename in [("logistic_regression", "logreg.pkl"), ("svm", "svm.pkl"), ("naive_bayes", "nb.pkl")]:
        with open(CHECKPOINT_DIR / filename, "rb") as f:
            models[name] = pickle.load(f)
    return models


@lru_cache(maxsize=1)
def _load_dl_config() -> dict:
    return json.loads((CHECKPOINT_DIR / "dl_config.json").read_text())


@lru_cache(maxsize=1)
def _load_dl_model():
    import torch

    from app.ml.fraud.model import FeatureAttentionClassifier

    config = _load_dl_config()
    model = FeatureAttentionClassifier(
        n_numeric_ordinal=config["n_numeric_ordinal"],
        nominal_vocab_sizes=config["nominal_vocab_sizes"],
        d_model=config["d_model"], num_heads=config["num_heads"],
        ff_dim=config["ff_dim"], num_layers=config["num_layers"], dropout=config["dropout"],
    )
    model.load_state_dict(torch.load(CHECKPOINT_DIR / "dl_model.pt", map_location="cpu"))
    model.eval()
    return model


@lru_cache(maxsize=1)
def load_model_comparison() -> dict:
    return json.loads((CHECKPOINT_DIR / "model_comparison.json").read_text())


@lru_cache(maxsize=1)
def load_boruta_results() -> dict:
    return json.loads((CHECKPOINT_DIR / "boruta_results.json").read_text())


@lru_cache(maxsize=1)
def load_test_claims() -> list[dict]:
    return json.loads((CHECKPOINT_DIR / "test_claims.json").read_text())


def _merged(claim: dict) -> dict:
    return {**DEFAULT_CLAIM, **{k: v for k, v in claim.items() if v is not None}}


def vectorize_onehot(claim: dict) -> np.ndarray:
    merged = _merged(claim)
    feature_names = _load_feature_names()
    row = {col: float(merged[col]) for col in NUMERIC_COLUMNS}
    for col, order in ORDINAL_ORDERS.items():
        mapping = {v: i for i, v in enumerate(order)}
        row[col] = float(mapping.get(merged[col], 0))

    vector = np.array([row.get(name, 0.0) for name in feature_names], dtype=np.float32)
    for col in NOMINAL_COLUMNS:
        onehot_name = f"{col}_{merged[col]}"
        if onehot_name in feature_names:
            vector[feature_names.index(onehot_name)] = 1.0
    return vector.reshape(1, -1)


def vectorize_tokens(claim: dict) -> tuple[np.ndarray, np.ndarray]:
    merged = _merged(claim)
    config = _load_dl_config()
    numeric_ordinal = []
    for col in config["numeric_ordinal_columns"]:
        if col in ORDINAL_ORDERS:
            mapping = {v: i for i, v in enumerate(ORDINAL_ORDERS[col])}
            numeric_ordinal.append(float(mapping.get(merged[col], 0)))
        else:
            numeric_ordinal.append(float(merged[col]))

    nominal_codes = []
    for col in config["nominal_columns"]:
        categories = config["nominal_categories"][col]
        value = str(merged[col])
        nominal_codes.append(categories.index(value) if value in categories else 0)

    return np.array([numeric_ordinal], dtype=np.float32), np.array([nominal_codes], dtype=np.int64)


def predict(claim: dict) -> dict:
    import torch

    scaler = _load_scaler()
    x = scaler.transform(vectorize_onehot(claim))

    classical = _load_classical_models()
    probabilities = {
        "logistic_regression": float(classical["logistic_regression"].predict_proba(x)[0, 1]),
        "svm": float(classical["svm"].predict_proba(x)[0, 1]),
        "naive_bayes": float(classical["naive_bayes"].predict_proba(x)[0, 1]),
    }

    token_scaler = _load_token_scaler()
    num_ord, nom_codes = vectorize_tokens(claim)
    num_ord_s = token_scaler.transform(num_ord)
    dl_model = _load_dl_model()
    with torch.no_grad():
        logit, pool_weights, _ = dl_model(
            torch.tensor(num_ord_s, dtype=torch.float32), torch.tensor(nom_codes, dtype=torch.long),
            return_attention=True,
        )
    probabilities["feature_attention_nn"] = float(torch.sigmoid(logit).item())

    thresholds = load_model_comparison()["thresholds"]
    flagged = {name: probabilities[name] >= thresholds[name] for name in probabilities}

    token_names = list(_load_dl_config()["numeric_ordinal_columns"]) + list(_load_dl_config()["nominal_columns"])
    attention = sorted(
        zip(token_names, pool_weights[0].tolist()), key=lambda t: -t[1]
    )[:8]

    return {
        "probabilities": probabilities,
        "thresholds": thresholds,
        "flagged": flagged,
        "top_attention_features": [{"feature": n, "weight": w} for n, w in attention],
    }
