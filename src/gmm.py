
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from sklearn.mixture import GaussianMixture
from sklearn.metrics import silhouette_score

ROOT = Path(__file__).resolve().parent.parent
DATA_PATH = ROOT / "data" / "processed" / "clustering_scaled.csv"
RESULTS_DIR = ROOT / "results" / "gmm"

RESULTS_DIR.mkdir(parents=True, exist_ok=True)

RANDOM_STATE = 42
SAMPLE_SIZE = 3000


def main():
    df = pd.read_csv(DATA_PATH)

    # Same 3,000-customer subset as
    # Hierarchical Clustering and DBSCAN
    sample = df.sample(
        n=min(SAMPLE_SIZE, len(df)),
        random_state=RANDOM_STATE
    ).sort_values("USER_ID").reset_index(drop=True)

    X = sample.drop(columns=["USER_ID"]).to_numpy()

    results = []

    for k in range(2, 9):
        model = GaussianMixture(
            n_components=k,
            covariance_type="full",
            reg_covar=1e-5,
            random_state=RANDOM_STATE,
            n_init=3,
            max_iter=300
        )

        labels = model.fit_predict(X)
        n_clusters = len(np.unique(labels))

        score = np.nan
        if 1 < n_clusters < len(X):
            score = silhouette_score(
                X,
                labels,
                sample_size=min(1000, len(X)),
                random_state=RANDOM_STATE
            )

        results.append({
            "k": k,
            "actual_clusters": n_clusters,
            "silhouette_score": score,
            "bic": model.bic(X),
            "aic": model.aic(X)
        })

        print(
            f"k={k} | "
            f"Clusters={n_clusters} | "
            f"Silhouette={score:.4f} | "
            f"BIC={model.bic(X):.2f}"
        )

    comparison = pd.DataFrame(results)

    comparison.to_csv(
        RESULTS_DIR / "gmm_comparison.csv",
        index=False
    )

    valid = comparison.dropna(
        subset=["silhouette_score"]
    )

    if valid.empty:
        print("No valid GMM clustering found.")
        return

    # Select by silhouette for initial comparison
    best_k = int(
        valid.loc[
            valid["silhouette_score"].idxmax(),
            "k"
        ]
    )

    best_model = GaussianMixture(
        n_components=best_k,
        covariance_type="full",
        reg_covar=1e-5,
        random_state=RANDOM_STATE,
        n_init=3,
        max_iter=300
    )

    sample["CLUSTER"] = best_model.fit_predict(X)

    # Maximum cluster-assignment probability
    sample["CLUSTER_CONFIDENCE"] = (
        best_model.predict_proba(X).max(axis=1)
    )

    sample.to_csv(
        RESULTS_DIR / "customer_clusters.csv",
        index=False
    )

    # Plot silhouette scores
    plt.figure(figsize=(8, 5))
    plt.plot(
        comparison["k"],
        comparison["silhouette_score"],
        marker="o"
    )
    plt.xlabel("Number of Components")
    plt.ylabel("Silhouette Score")
    plt.title("GMM Silhouette Comparison")
    plt.tight_layout()
    plt.savefig(
        RESULTS_DIR / "gmm_silhouette.png",
        dpi=150
    )
    plt.close()

    # Plot BIC (lower is preferred)
    plt.figure(figsize=(8, 5))
    plt.plot(
        comparison["k"],
        comparison["bic"],
        marker="o"
    )
    plt.xlabel("Number of Components")
    plt.ylabel("BIC")
    plt.title("GMM Bayesian Information Criterion")
    plt.tight_layout()
    plt.savefig(
        RESULTS_DIR / "gmm_bic.png",
        dpi=150
    )
    plt.close()

    print(f"\nSelected components: {best_k}")
    print("\nCluster sizes:")
    print(sample["CLUSTER"].value_counts().sort_index())

    print(
        "\nAverage assignment confidence:",
        round(sample["CLUSTER_CONFIDENCE"].mean(), 4)
    )


if __name__ == "__main__":
    main()
