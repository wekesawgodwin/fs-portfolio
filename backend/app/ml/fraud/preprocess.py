"""
Preprocessing for the carclaims auto insurance fraud dataset.

Key design decision: several columns are stored as strings but are
genuinely ORDINAL (AgeOfPolicyHolder's bins have a real order: "16 to 17"
< "18 to 20" < ... < "over 65"). One-hot encoding these would throw away
that order information and make the model re-learn something it's handed
for free with ordinal encoding. Nominal categoricals (Make, MaritalStatus,
etc., which have no inherent order) are one-hot encoded as usual.

Known data quirk: DayOfWeekClaimed and MonthClaimed have a literal "0"
value for exactly one row (a known data-entry artifact in this dataset,
also noted in other public analyses of it) -- treated as a missing-value
placeholder rather than a real category.
"""

from pathlib import Path

import numpy as np
import pandas as pd

TARGET_COLUMN = "FraudFound"
DROP_COLUMNS = ["PolicyNumber"]  # unique row identifier, not predictive

# Ordinal columns with their natural order, low to high.
ORDINAL_ORDERS = {
    "VehiclePrice": [
        "less than 20,000",
        "20,000 to 29,000",
        "30,000 to 39,000",
        "40,000 to 59,000",
        "60,000 to 69,000",
        "more than 69,000",
    ],
    "Days:Policy-Accident": ["none", "1 to 7", "8 to 15", "15 to 30", "more than 30"],
    "Days:Policy-Claim": ["none", "8 to 15", "15 to 30", "more than 30"],
    "PastNumberOfClaims": ["none", "1", "2 to 4", "more than 4"],
    "AgeOfVehicle": ["new", "2 years", "3 years", "4 years", "5 years", "6 years", "7 years", "more than 7"],
    "AgeOfPolicyHolder": [
        "16 to 17", "18 to 20", "21 to 25", "26 to 30", "31 to 35",
        "36 to 40", "41 to 50", "51 to 65", "over 65",
    ],
    "NumberOfSuppliments": ["none", "1 to 2", "3 to 5", "more than 5"],
    "AddressChange-Claim": ["no change", "under 6 months", "1 year", "2 to 3 years", "4 to 8 years"],
    "NumberOfCars": ["1 vehicle", "2 vehicles", "3 to 4", "5 to 8", "more than 8"],
}

NOMINAL_COLUMNS = [
    "Month", "DayOfWeek", "Make", "AccidentArea", "DayOfWeekClaimed",
    "MonthClaimed", "Sex", "MaritalStatus", "Fault", "PolicyType",
    "VehicleCategory", "PoliceReportFiled", "WitnessPresent", "AgentType",
    "BasePolicy",
]

NUMERIC_COLUMNS = [
    "WeekOfMonth", "WeekOfMonthClaimed", "Age", "RepNumber",
    "Deductible", "DriverRating", "Year",
]


def load_raw(data_dir: Path) -> pd.DataFrame:
    df = pd.read_csv(data_dir / "carclaims.csv")
    # The one row with a literal "0" placeholder for claimed-day fields --
    # treat as missing rather than a real Sunday/January-style category.
    df["DayOfWeekClaimed"] = df["DayOfWeekClaimed"].replace("0", np.nan)
    df["MonthClaimed"] = df["MonthClaimed"].replace("0", np.nan)
    df["DayOfWeekClaimed"] = df["DayOfWeekClaimed"].fillna(df["DayOfWeekClaimed"].mode()[0])
    df["MonthClaimed"] = df["MonthClaimed"].fillna(df["MonthClaimed"].mode()[0])
    return df


def build_feature_matrix(df: pd.DataFrame, ordinal_orders: dict = None):
    """Returns (X, y, feature_names, display_df). display_df keeps the
    original human-readable values for the dashboard's claim review list.

    This one-hot-expanded matrix (104 columns) is used for the classical
    sklearn models and Boruta, matching how those methods expect input.
    """
    ordinal_orders = ordinal_orders or ORDINAL_ORDERS
    display_df = df.drop(columns=DROP_COLUMNS).copy()

    work = df.drop(columns=DROP_COLUMNS).copy()
    y = (work[TARGET_COLUMN] == "Yes").astype(int)
    work = work.drop(columns=[TARGET_COLUMN])

    pieces = [work[NUMERIC_COLUMNS].astype(float)]

    ordinal_frame = {}
    for col, order in ordinal_orders.items():
        mapping = {v: i for i, v in enumerate(order)}
        ordinal_frame[col] = work[col].map(mapping).astype(float)
    pieces.append(pd.DataFrame(ordinal_frame, index=work.index))

    nominal_dummies = pd.get_dummies(work[NOMINAL_COLUMNS], prefix=NOMINAL_COLUMNS)
    pieces.append(nominal_dummies.astype(float))

    X = pd.concat(pieces, axis=1)
    feature_names = list(X.columns)
    return X, y, feature_names, display_df


def build_token_matrix(df: pd.DataFrame, ordinal_orders: dict = None):
    """
    A SECOND, more compact encoding used only by the feature-attention
    neural network: one token per ORIGINAL column (~31 tokens) instead of
    one token per one-hot-expanded column (104). Splitting a single
    categorical field like Make into 9 separate binary "feature" tokens
    for attention to run over doesn't correspond to anything meaningful --
    each nominal column gets its own learned embedding table instead
    (the standard TabTransformer-style approach), which is both more
    principled and, since self-attention cost scales with the square of
    sequence length, roughly 10x cheaper to train.

    Returns (numeric_ordinal_df, nominal_codes_df, vocab_sizes, y).
    """
    ordinal_orders = ordinal_orders or ORDINAL_ORDERS
    work = df.drop(columns=DROP_COLUMNS).copy()
    y = (work[TARGET_COLUMN] == "Yes").astype(int)
    work = work.drop(columns=[TARGET_COLUMN])

    numeric_ordinal = work[NUMERIC_COLUMNS].astype(float).copy()
    for col, order in ordinal_orders.items():
        mapping = {v: i for i, v in enumerate(order)}
        numeric_ordinal[col] = work[col].map(mapping).astype(float)

    nominal_codes = {}
    vocab_sizes = {}
    for col in NOMINAL_COLUMNS:
        categories = sorted(work[col].astype(str).unique())
        mapping = {v: i for i, v in enumerate(categories)}
        nominal_codes[col] = work[col].astype(str).map(mapping).astype(int)
        vocab_sizes[col] = len(categories)
    nominal_codes = pd.DataFrame(nominal_codes, index=work.index)

    return numeric_ordinal, nominal_codes, vocab_sizes, y
