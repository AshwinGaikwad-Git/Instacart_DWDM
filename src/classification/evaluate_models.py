
from pathlib import Path
import json

import joblib
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    average_precision_score,
    confusion_matrix,
    ConfusionMatrixDisplay,
)
from xgboost import XGBClassifier

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
RESULTS = ROOT / "results" / "classification"
RESULTS.mkdir(parents=True, exist_ok=True)

FEATURE_COLUMNS = [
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
    "AISLE_ID",
    "DEPARTMENT_ID",
]

CATEGORICAL = ["AISLE_ID", "DEPARTMENT_ID"]

MODEL_PATHS = {
    "Logistic Regression": RESULTS / "logistic_regression",
    "Random Forest": RESULTS / "random_forest",
    "XGBoost": RESULTS / "xgboost",
}


def main():
    # Compare validation results first.
    rows = []

    for name, folder in MODEL_PATHS.items():
        with open(folder / "metrics.json") as file:
            info = json.load(file)

        metrics = info["validation_metrics"]

        rows.append({
            "Model": name,
            "Accuracy": metrics["accuracy"],
            "Precision": metrics["precision"],
            "Recall": metrics["recall"],
            "F1": metrics["f1_score"],
            "Average_Precision": metrics["pr_auc"],
            "Threshold": info["threshold"],
        })

    comparison = pd.DataFrame(rows)
    comparison.to_csv(
        RESULTS / "validation_comparison.csv",
        index=False
    )

    print("\nVALIDATION MODEL COMPARISON\n")
    print(comparison.round(4).to_string(index=False))

    winner = comparison.sort_values(
        ["F1", "Average_Precision"],
        ascending=False
    ).iloc[0]

    model_name = winner["Model"]
    threshold = float(winner["Threshold"])

    print(f"\nSelected model: {model_name}")
    print(f"Locked threshold: {threshold:.4f}")

    # Load the untouched test set.
    df = pd.read_csv(
        DATA / "classification_sample.csv"
    )

    test = df[df["DATASET_SPLIT"] == "TEST"].copy()

    if len(test) != 64718:
        raise ValueError(
            f"Unexpected test size: {len(test)}"
        )

    if test[["USER_ID", "PRODUCT_ID"]].duplicated().any():
        raise ValueError("Duplicate test customer-product pairs")

    # Same input columns and types as prepare_data.py
    X_test = test[FEATURE_COLUMNS].copy()

    for column in CATEGORICAL:
        X_test[column] = X_test[column].astype(str)

    y_test = test["TARGET_REORDERED"].to_numpy()

    # Reuse the preprocessing fitted on TRAIN only.
    preprocessor = joblib.load(
        DATA / "processed" / "classification"
        / "preprocessor.joblib"
    )

    X_test = preprocessor.transform(X_test)

    # Load the selected fitted model.
    if model_name == "XGBoost":
        model = XGBClassifier()
        model.load_model(
            str(MODEL_PATHS[model_name] / "model.json")
        )
    else:
        model = joblib.load(
            MODEL_PATHS[model_name] / "model.joblib"
        )

    probabilities = model.predict_proba(X_test)[:, 1]
    predictions = (probabilities >= threshold).astype(int)

    metrics = {
        "accuracy": float(accuracy_score(
            y_test, predictions
        )),
        "precision": float(precision_score(
            y_test, predictions, zero_division=0
        )),
        "recall": float(recall_score(
            y_test, predictions, zero_division=0
        )),
        "f1_score": float(f1_score(
            y_test, predictions, zero_division=0
        )),
        "average_precision": float(
            average_precision_score(y_test, probabilities)
        ),
    }

    cm = confusion_matrix(
        y_test, predictions, labels=[0, 1]
    )

    print("\nFINAL HELD-OUT TEST RESULTS")
    print("Model:", model_name)
    print("Test records:", len(y_test))

    for name, value in metrics.items():
        print(f"{name}: {value:.4f}")

    print("\nConfusion Matrix:")
    print(cm)

    # Save results for the jury and Power BI.
    with open(RESULTS / "final_test_metrics.json", "w") as f:
        json.dump({
            "model": model_name,
            "threshold": threshold,
            "test_records": len(y_test),
            "metrics": metrics,
            "confusion_matrix": cm.tolist()
        }, f, indent=4)

    output = pd.DataFrame({
        "USER_ID": test["USER_ID"].to_numpy(),
        "PRODUCT_ID": test["PRODUCT_ID"].to_numpy(),
        "ACTUAL": y_test,
        "PREDICTED": predictions,
        "REORDER_PROBABILITY": probabilities,
    })

    output.to_csv(
        RESULTS / "test_predictions.csv",
        index=False
    )

    display = ConfusionMatrixDisplay(
        confusion_matrix=cm,
        display_labels=["Not Reordered", "Reordered"]
    )

    display.plot(cmap="Blues", values_format="d")
    plt.title(f"{model_name} - Held-Out Test Confusion Matrix")
    plt.tight_layout()
    plt.savefig(
        RESULTS / "final_test_confusion_matrix.png",
        dpi=180
    )
    plt.close()

    print("\nFinal test evaluation saved successfully.")


if __name__ == "__main__":
    main()
