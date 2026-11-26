
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from scipy.sparse import save_npz
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler


ROOT = Path(__file__).resolve().parents[2]
INPUT = ROOT / "data" / "classification_sample.csv"
OUTPUT = ROOT / "data" / "processed" / "classification"

TARGET = "TARGET_REORDERED"

NUMERIC_FEATURES = [
    "USER_PRODUCT_PURCHASE_COUNT",
    "AVG_CART_POSITION",
    "FIRST_PURCHASE_ORDER",
    "LAST_PURCHASE_ORDER",
    "TOTAL_PRIOR_ORDERS",
    "TOTAL_PRIOR_ITEMS",
    "USER_REORDER_RATE",
    "PRODUCT_TOTAL_PURCHASES",
    "PRODUCT_REORDER_RATE",
    "PRODUCT_HISTORY_MISSING",
    "ORDERS_SINCE_LAST_PURCHASE",
    "USER_PRODUCT_FREQUENCY",
]

CATEGORICAL_FEATURES = [
    "AISLE_ID",
    "DEPARTMENT_ID",
]

FEATURES = NUMERIC_FEATURES + CATEGORICAL_FEATURES


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)

    df = pd.read_csv(INPUT)
    print(f"Loaded {len(df):,} records")

    required = [
        "USER_ID",
        "PRODUCT_ID",
        "DATASET_SPLIT",
        TARGET,
    ] + FEATURES

    missing = set(required) - set(df.columns)
    if missing:
        raise ValueError(f"Missing columns: {missing}")

    if df.duplicated(["USER_ID", "PRODUCT_ID"]).any():
        raise ValueError("Duplicate customer-product pairs")

    if df[required].isna().any().any():
        raise ValueError("Missing values detected")

    if not df[TARGET].isin([0, 1]).all():
        raise ValueError("Invalid classification labels")

    expected = {"TRAIN", "VALIDATION", "TEST"}
    if set(df["DATASET_SPLIT"]) != expected:
        raise ValueError("Unexpected dataset split")

    # Check customer-level separation
    split_counts = df.groupby("USER_ID")[
        "DATASET_SPLIT"
    ].nunique()

    if (split_counts > 1).any():
        raise ValueError(
            "DATA LEAKAGE: Customers overlap across splits"
        )

    print("Customer overlap check: PASSED")

    # Never include IDs or target as predictors
    for column in NUMERIC_FEATURES:
        df[column] = pd.to_numeric(
            df[column], errors="raise"
        )

    if not np.isfinite(
        df[NUMERIC_FEATURES].to_numpy()
    ).all():
        raise ValueError("Non-finite numerical values")

    for column in CATEGORICAL_FEATURES:
        df[column] = df[column].astype(str)

    train = df[df["DATASET_SPLIT"] == "TRAIN"]
    val = df[df["DATASET_SPLIT"] == "VALIDATION"]
    test = df[df["DATASET_SPLIT"] == "TEST"]

    numeric_pipeline = Pipeline([
        ("imputer", SimpleImputer(strategy="median")),
        ("scaler", StandardScaler()),
    ])

    categorical_pipeline = Pipeline([
        ("imputer", SimpleImputer(strategy="most_frequent")),
        ("encoder", OneHotEncoder(
            handle_unknown="ignore",
            sparse_output=True
        )),
    ])

    preprocessor = ColumnTransformer(
        transformers=[
            ("num", numeric_pipeline, NUMERIC_FEATURES),
            ("cat", categorical_pipeline, CATEGORICAL_FEATURES),
        ],
        sparse_threshold=1.0
    )

    # Fit only on training data
    X_train = preprocessor.fit_transform(train[FEATURES])
    X_val = preprocessor.transform(val[FEATURES])

    y_train = train[TARGET].to_numpy(dtype=np.int8)
    y_val = val[TARGET].to_numpy(dtype=np.int8)

    # Keep TEST untouched until final model evaluation

    save_npz(OUTPUT / "X_train.npz", X_train)
    save_npz(OUTPUT / "X_validation.npz", X_val)

    np.save(OUTPUT / "y_train.npy", y_train)
    np.save(OUTPUT / "y_validation.npy", y_val)

    joblib.dump(
        preprocessor,
        OUTPUT / "preprocessor.joblib"
    )

    print("\nDataset split summary:")
    for name, subset in [
        ("TRAIN", train),
        ("VALIDATION", val),
        ("TEST", test)
    ]:
        print(
            f"{name}: {len(subset):,} records | "
            f"Positive rate: {subset[TARGET].mean():.2%}"
        )

    print(f"\nTraining feature shape: {X_train.shape}")
    print(f"Validation feature shape: {X_val.shape}")
    print("Preprocessing completed successfully")
    print(f"Files saved to: {OUTPUT}")


if __name__ == "__main__":
    main()
