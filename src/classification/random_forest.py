
from pathlib import Path
import json

import joblib
import numpy as np
import matplotlib.pyplot as plt

from scipy.sparse import load_npz
from sklearn.ensemble import RandomForestClassifier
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
OUTPUT = ROOT / "results" / "classification" / "random_forest"
OUTPUT.mkdir(parents=True, exist_ok=True)


def main():
    X_train = load_npz(DATA / "X_train.npz")
    X_val = load_npz(DATA / "X_validation.npz")
    y_train = np.load(DATA / "y_train.npy")
    y_val = np.load(DATA / "y_validation.npy")

    print("Training records:", len(y_train))
    print("Validation records:", len(y_val))

    model = RandomForestClassifier(
        n_estimators=120,
        max_depth=16,
        min_samples_leaf=10,
        max_features="sqrt",
        max_samples=0.8,
        class_weight="balanced_subsample",
        random_state=42,
        n_jobs=2,
    )

    print("\nTraining Random Forest...")
    model.fit(X_train, y_train)

    probabilities = model.predict_proba(X_val)[:, 1]

    precision, recall, thresholds = precision_recall_curve(
        y_val, probabilities
    )

    f1_values = (
        2 * precision[:-1] * recall[:-1]
        / np.maximum(precision[:-1] + recall[:-1], 1e-12)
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

    cm = confusion_matrix(y_val, predictions, labels=[0, 1])

    print("\nRANDOM FOREST RESULTS")
    print(f"Selected validation threshold: {threshold:.4f}")

    for metric, value in metrics.items():
        print(f"{metric}: {value:.4f}")

    print("\nConfusion Matrix:")
    print(cm)

    joblib.dump(model, OUTPUT / "model.joblib")

    with open(OUTPUT / "metrics.json", "w") as file:
        json.dump({
            "model": "Random Forest",
            "threshold": threshold,
            "validation_metrics": metrics,
            "confusion_matrix": cm.tolist(),
        }, file, indent=4)

    display = ConfusionMatrixDisplay(
        confusion_matrix=cm,
        display_labels=["Not Reordered", "Reordered"]
    )

    display.plot(cmap="Blues", values_format="d")
    plt.title("Random Forest - Validation Confusion Matrix")
    plt.tight_layout()
    plt.savefig(OUTPUT / "confusion_matrix.png", dpi=160)
    plt.close()

    plt.figure(figsize=(8, 5))
    plt.plot(recall, precision)
    plt.xlabel("Recall")
    plt.ylabel("Precision")
    plt.title("Random Forest - Precision Recall Curve")
    plt.tight_layout()
    plt.savefig(
        OUTPUT / "precision_recall_curve.png",
        dpi=160
    )
    plt.close()

    print("\nRandom Forest completed successfully.")


if __name__ == "__main__":
    main()
