
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.preprocessing import StandardScaler
import joblib


PROJECT_ROOT = Path(__file__).resolve().parent.parent

INPUT_FILE = (
    PROJECT_ROOT / "data" / "customer_clustering_10k.csv"
)

OUTPUT_DIR = PROJECT_ROOT / "data" / "processed"

FEATURE_COLUMNS = [
    "TOTAL_ORDERS",
    "TOTAL_ITEMS",
    "UNIQUE_PRODUCTS",
    "REORDER_RATIO",
    "AVG_BASKET_SIZE",
    "AVG_DAYS_BETWEEN_ORDERS",
    "AVG_ORDER_HOUR",
]

LOG_COLUMNS = [
    "TOTAL_ORDERS",
    "TOTAL_ITEMS",
    "UNIQUE_PRODUCTS",
    "AVG_BASKET_SIZE",
]


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    df = pd.read_csv(INPUT_FILE)

    print(f"Loaded {len(df):,} customers")

    required = ["USER_ID"] + FEATURE_COLUMNS
    missing = [c for c in required if c not in df.columns]

    if missing:
        raise ValueError(f"Missing columns: {missing}")

    if df["USER_ID"].isna().any():
        raise ValueError("Missing USER_ID values found")

    if df["USER_ID"].duplicated().any():
        raise ValueError("Duplicate customers found")

    X = df[FEATURE_COLUMNS].copy()

    # Validate numerical features
    X = X.apply(pd.to_numeric, errors="raise")

    if X.isna().any().any():
        raise ValueError("Missing feature values found")

    if not np.isfinite(X.to_numpy()).all():
        raise ValueError("Infinite values found")

    if (X[LOG_COLUMNS] < 0).any().any():
        raise ValueError("Negative values in log features")

    # Reduce skew in count-based features
    X[LOG_COLUMNS] = np.log1p(X[LOG_COLUMNS])

    # Standardize all selected features
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    processed = pd.DataFrame(
        X_scaled,
        columns=FEATURE_COLUMNS,
    )

    processed.insert(0, "USER_ID", df["USER_ID"])

    processed.to_csv(
        OUTPUT_DIR / "clustering_scaled.csv",
        index=False,
    )

    joblib.dump(
        scaler,
        OUTPUT_DIR / "clustering_scaler.joblib",
    )

    print("Preprocessing completed successfully")
    print(f"Output shape: {X_scaled.shape}")
    print(f"Saved files to: {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
