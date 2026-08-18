"""
A from-scratch implementation of the core Boruta mechanism (Kursa &
Rudnicki, 2010), used because it's the exact feature-selection method the
paper this project replicates uses -- reaching for a generic
"feature_importances_" ranking instead would not actually be testing
whether this project's data and pipeline reproduce the paper's findings.

Mechanism: for each real feature, create a "shadow" copy with its values
randomly permuted (destroying any real relationship with the target while
preserving its distribution). Train a Random Forest on [real + shadow]
features together. A real feature only counts as a "hit" in that round if
its importance beats the MAX importance among all shadow features --
i.e. it has to outperform pure noise shaped like itself. Repeat many
rounds and use a binomial test on the hit rate to decide which features
are "Confirmed" as genuinely informative.

This is a simplified version of the reference algorithm (it skips the
reference implementation's iterative early-rejection of confirmed/rejected
features across rounds), but the core statistical mechanism -- shadow
permutation + importance comparison + significance testing -- is the same
one the paper used.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.stats import binomtest
from sklearn.ensemble import RandomForestClassifier


@dataclass
class BorutaResult:
    feature: str
    hits: int
    n_iterations: int
    hit_rate: float
    p_value: float
    confirmed: bool


def run_boruta(
    X: pd.DataFrame,
    y: pd.Series,
    n_iterations: int = 60,
    n_estimators: int = 100,
    alpha: float = 0.01,
    random_state: int = 42,
) -> list[BorutaResult]:
    rng = np.random.default_rng(random_state)
    feature_names = list(X.columns)
    n_features = len(feature_names)
    X_values = X.to_numpy(dtype=np.float32)
    y_values = y.to_numpy()

    hits = np.zeros(n_features, dtype=int)

    for i in range(n_iterations):
        shadow = np.column_stack(
            [rng.permutation(X_values[:, j]) for j in range(n_features)]
        )
        combined = np.hstack([X_values, shadow])

        rf = RandomForestClassifier(
            n_estimators=n_estimators,
            max_depth=8,
            class_weight="balanced",
            n_jobs=-1,
            random_state=int(rng.integers(0, 1_000_000)),
        )
        rf.fit(combined, y_values)

        importances = rf.feature_importances_
        real_importances = importances[:n_features]
        shadow_max = importances[n_features:].max()
        hits += (real_importances > shadow_max).astype(int)

    results = []
    for j, name in enumerate(feature_names):
        # one-sided binomial test: is the hit rate significantly above the
        # 50% expected under "this feature is indistinguishable from its
        # own shuffled shadow"?
        p = binomtest(int(hits[j]), n_iterations, 0.5, alternative="greater").pvalue
        results.append(
            BorutaResult(
                feature=name,
                hits=int(hits[j]),
                n_iterations=n_iterations,
                hit_rate=float(hits[j] / n_iterations),
                p_value=float(p),
                confirmed=bool(p < alpha),
            )
        )

    results.sort(key=lambda r: -r.hit_rate)
    return results
