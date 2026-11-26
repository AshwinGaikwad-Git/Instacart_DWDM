
from pathlib import Path

import joblib
import pandas as pd
import matplotlib.pyplot as plt

from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score

ROOT = Path(__file__).resolve().parent.parent

DATA_PATH = ROOT / "data" / "processed" / "clustering_scaled.csv"
RESULTS_DIR = ROOT / "results" / "kmeans"

RESULTS_DIR.mkdir(parents=True, exist_ok=True)


def main():
    df = pd.read_csv(DATA_PATH)

    X = df.drop(columns=["USER_ID"])

    results = []

    for k in range(2, 9):
        model = KMeans(
            n_clusters=k,
            random_state=42,
            n_init=10
        )

        labels = model.fit_predict(X)

        # Sampling reduces silhouette computation cost
        silhouette = silhouette_score(
            X,
            labels,
            sample_size=3000,
            random_state=42
        )

        results.append({
            "k": k,
            "inertia": model.inertia_,
            "silhouette_score": silhouette
        })

        print(
            f"k={k} | "
            f"Inertia={model.inertia_:.2f} | "
            f"Silhouette={silhouette:.4f}"
        )

    results_df = pd.DataFrame(results)

    results_df.to_csv(
        RESULTS_DIR / "kmeans_comparison.csv",
        index=False
    )

    # Elbow plot
    plt.figure(figsize=(8, 5))
    plt.plot(
        results_df["k"],
        results_df["inertia"],
        marker="o"
    )
    plt.xlabel("Number of Clusters (k)")
    plt.ylabel("Inertia")
    plt.title("K-Means Elbow Method")
    plt.tight_layout()
    plt.savefig(RESULTS_DIR / "elbow.png", dpi=150)
    plt.close()

    # Silhouette plot
    plt.figure(figsize=(8, 5))
    plt.plot(
        results_df["k"],
        results_df["silhouette_score"],
        marker="o"
    )
    plt.xlabel("Number of Clusters (k)")
    plt.ylabel("Silhouette Score")
    plt.title("K-Means Silhouette Comparison")
    plt.tight_layout()
    plt.savefig(RESULTS_DIR / "silhouette.png", dpi=150)
    plt.close()

    best_k = int(
        results_df.loc[
            results_df["silhouette_score"].idxmax(),
            "k"
        ]
    )

    best_model = KMeans(
        n_clusters=best_k,
        random_state=42,
        n_init=10
    )

    df["CLUSTER"] = best_model.fit_predict(X)

    df.to_csv(
        RESULTS_DIR / "customer_clusters.csv",
        index=False
    )

    joblib.dump(
        best_model,
        RESULTS_DIR / "kmeans_model.joblib"
    )

    print(f"\nSelected k: {best_k}")
    print("\nCluster sizes:")
    print(df["CLUSTER"].value_counts().sort_index())


if __name__ == "__main__":
    main()
