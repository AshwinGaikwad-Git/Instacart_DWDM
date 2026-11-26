
from pathlib import Path
import json

import numpy as np
import matplotlib.pyplot as plt

from scipy.sparse import load_npz
from xgboost import XGBClassifier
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
DATA = ROOT / "data" / "processed" / "classification"
OUTPUT = ROOT / "results" / "classification" / "xgboost"
OUTPUT.mkdir(parents=True, exist_ok=True)


def main():
    X_train = load_npz(DATA / "X_train.npz")
    X_val = load_npz(DATA / "X_validation.npz")

    y_train = np.load(DATA / "y_train.npy")
    y_val = np.load(DATA / "y_validation.npy")

    print("Training records:", len(y_train))
    print("Validation records:", len(y_val))

    # Account for the minority reorder class.
    negatives = np.sum(y_train == 0)
    positives = np.sum(y_train == 1)

    scale_pos_weight = negatives / positives

    print(f"Class weight ratio: {scale_pos_weight:.4f}")
    print("\nTraining XGBoost...")

    model = XGBClassifier(
        n_estimators=300,
        max_depth=5,
        learning_rate=0.05,
        subsample=0.8,
        colsample_bytree=0.8,
        objective="binary:logistic",
        eval_metric="aucpr",
        tree_method="hist",
        scale_pos_weight=scale_pos_weight,
        reg_lambda=2.0,
        random_state=42,
        n_jobs=2,
        early_stopping_rounds=25,
    )

    model.fit(
        X_train,
        y_train,
        eval_set=[(X_val, y_val)],
        verbose=False,
    )

    probabilities = model.predict_proba(X_val)[:, 1]

    precision, recall, thresholds = precision_recall_curve(
        y_val, probabilities
    )

    f1_values = (
        2 * precision[:-1] * recall[:-1]
        / np.maximum(
            precision[:-1] + recall[:-1], 1e-12
        )
    )

    best_index = int(np.argmax(f1_values))
    threshold = float(thresholds[best_index])
    predictions = (probabilities >= threshold).astype(int)

    metrics = {
        "accuracy": float(accuracy_score(y_val, predictions)),
        "precision": float(precision_score(
            y_val, predictions, zero_division=0
        )),
        "recall": float(recall_score(
            y_val, predictions, zero_division=0
        )),
        "f1_score": float(f1_score(
            y_val, predictions, zero_division=0
        )),
        "pr_auc": float(average_precision_score(
            y_val, probabilities
        )),
    }

    cm = confusion_matrix(
        y_val, predictions, labels=[0, 1]
    )

    print("\nXGBOOST RESULTS")
    print("Best boosting iteration:", model.best_iteration)
    print(f"Selected validation threshold: {threshold:.4f}")

    for metric, value in metrics.items():
        print(f"{metric}: {value:.4f}")

    print("\nConfusion Matrix:")
    print(cm)

    # Save model and validation results
    model.save_model(str(OUTPUT / "model.json"))

    with open(
        OUTPUT / "metrics.json", "w", encoding="utf-8"
    ) as file:
        json.dump({
            "model": "XGBoost",
            "threshold": threshold,
            "validation_metrics": metrics,
            "confusion_matrix": cm.tolist(),
            "best_iteration": model.best_iteration,
        }, file, indent=4)

    display = ConfusionMatrixDisplay(
        confusion_matrix=cm,
        display_labels=["Not Reordered", "Reordered"],
    )

    display.plot(cmap="Blues", values_format="d")
    plt.title("XGBoost - Validation Confusion Matrix")
    plt.tight_layout()
    plt.savefig(
        OUTPUT / "confusion_matrix.png", dpi=160
    )
    plt.close()

    plt.figure(figsize=(8, 5))
    plt.plot(recall, precision)
    plt.xlabel("Recall")
    plt.ylabel("Precision")
    plt.title("XGBoost - Precision Recall Curve")
    plt.tight_layout()
    plt.savefig(
        OUTPUT / "precision_recall_curve.png",
        dpi=160,
    )
    plt.close()

    print("\nXGBoost completed successfully.")


if __name__ == "__main__":
    main()
