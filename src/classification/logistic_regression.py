
from pathlib import Path
import json

import joblib
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from scipy.sparse import load_npz
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    average_precision_score,
    confusion_matrix,
    ConfusionMatrixDisplay,
    precision_recall_curve,
)

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "data" / "processed" / "classification"
RESULTS_DIR = ROOT / "results" / "classification" / "logistic_regression"

RESULTS_DIR.mkdir(parents=True, exist_ok=True)


def calculate_metrics(y_true, probabilities, threshold):
    predictions = (probabilities >= threshold).astype(int)

    return {
        "accuracy": float(accuracy_score(y_true, predictions)),
        "precision": float(precision_score(
            y_true, predictions, zero_division=0
        )),
        "recall": float(recall_score(
            y_true, predictions, zero_division=0
        )),
        "f1_score": float(f1_score(
            y_true, predictions, zero_division=0
        )),
        "pr_auc": float(average_precision_score(
            y_true, probabilities
        )),
    }


def main():
    print("Loading preprocessed classification data...")

    X_train = load_npz(DATA_DIR / "X_train.npz")
    X_val = load_npz(DATA_DIR / "X_validation.npz")

    y_train = np.load(DATA_DIR / "y_train.npy")
    y_val = np.load(DATA_DIR / "y_validation.npy")

    print("Training shape:", X_train.shape)
    print("Validation shape:", X_val.shape)

    # Baseline: predict every record as class 0.
    baseline = np.zeros_like(y_val)
    print("\nMajority-class baseline:")
    print("Accuracy:", round(accuracy_score(y_val, baseline), 4))
    print("Positive-class F1:", round(
        f1_score(y_val, baseline, zero_division=0), 4
    ))

    print("\nTraining Logistic Regression...")

    model = LogisticRegression(
        max_iter=1000,
        solver="lbfgs",
        class_weight="balanced",
        C=1.0,
        random_state=42,
    )

    model.fit(X_train, y_train)

    probabilities = model.predict_proba(X_val)[:, 1]

    # Select decision threshold using validation data only.
    precision, recall, thresholds = precision_recall_curve(
        y_val, probabilities
    )

    f1_values = (
        2 * precision[:-1] * recall[:-1]
        / np.maximum(
            precision[:-1] + recall[:-1],
            1e-12
        )
    )

    best_index = int(np.argmax(f1_values))
    best_threshold = float(thresholds[best_index])

    metrics = calculate_metrics(
        y_val, probabilities, best_threshold
    )

    print("\nLOGISTIC REGRESSION RESULTS")
    print("Selected validation threshold:", round(best_threshold, 4))

    for name, value in metrics.items():
        print(f"{name}: {value:.4f}")

    predictions = (
        probabilities >= best_threshold
    ).astype(int)

    cm = confusion_matrix(y_val, predictions, labels=[0, 1])

    print("\nConfusion Matrix:")
    print(cm)

    # Save results
    joblib.dump(
        model,
        RESULTS_DIR / "model.joblib"
    )

    with open(
        RESULTS_DIR / "metrics.json", "w", encoding="utf-8"
    ) as file:
        json.dump(
            {
                "model": "Logistic Regression",
                "threshold": best_threshold,
                "validation_metrics": metrics,
                "confusion_matrix": cm.tolist(),
            },
            file,
            indent=4
        )

    # Confusion matrix visualization
    disp = ConfusionMatrixDisplay(
        confusion_matrix=cm,
        display_labels=["Not Reordered", "Reordered"],
    )

    disp.plot(cmap="Blues", values_format="d")
    plt.title("Logistic Regression - Validation Confusion Matrix")
    plt.tight_layout()
    plt.savefig(
        RESULTS_DIR / "confusion_matrix.png",
        dpi=160
    )
    plt.close()

    # Precision-recall curve
    plt.figure(figsize=(8, 5))
    plt.plot(recall, precision)
    plt.xlabel("Recall")
    plt.ylabel("Precision")
    plt.title("Logistic Regression - Precision Recall Curve")
    plt.tight_layout()
    plt.savefig(
        RESULTS_DIR / "precision_recall_curve.png",
        dpi=160
    )
    plt.close()

    print("\nModel and evaluation results saved successfully.")


if __name__ == "__main__":
    main()

