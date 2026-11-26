
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from scipy.cluster.hierarchy import linkage, dendrogram
from sklearn.cluster import AgglomerativeClustering
from sklearn.metrics import silhouette_score

ROOT = Path(__file__).resolve().parent.parent
DATA_PATH = ROOT / "data" / "processed" / "clustering_scaled.csv"
RESULTS_DIR = ROOT / "results" / "hierarchical"

RESULTS_DIR.mkdir(parents=True, exist_ok=True)

RANDOM_STATE = 42
SAMPLE_SIZE = 3000


def main():
    df = pd.read_csv(DATA_PATH)

    # Fixed, reproducible sample
    sample = df.sample(
        n=min(SAMPLE_SIZE, len(df)),
        random_state=RANDOM_STATE
    ).sort_values("USER_ID").reset_index(drop=True)

    X = sample.drop(columns=["USER_ID"]).to_numpy()

    results = []

    for k in range(2, 9):
        model = AgglomerativeClustering(
            n_clusters=k,
            linkage="ward"
        )

        labels = model.fit_predict(X)

        score = silhouette_score(
            X,
            labels,
            sample_size=min(1000, len(X)),
            random_state=RANDOM_STATE
        )

        results.append({
            "k": k,
            "silhouette_score": score
        })

        print(f"k={k} | Silhouette={score:.4f}")

    comparison = pd.DataFrame(results)
    comparison.to_csv(
        RESULTS_DIR / "hierarchical_comparison.csv",
        index=False
    )

    best_k = int(
        comparison.loc[
            comparison["silhouette_score"].idxmax(), "k"
        ]
    )

    model = AgglomerativeClustering(
        n_clusters=best_k,
        linkage="ward"
    )

    sample["CLUSTER"] = model.fit_predict(X)

    sample.to_csv(
        RESULTS_DIR / "customer_clusters.csv",
        index=False
    )

    # Silhouette comparison
    plt.figure(figsize=(8, 5))
    plt.plot(
        comparison["k"],
        comparison["silhouette_score"],
        marker="o"
    )
    plt.xlabel("Number of Clusters")
    plt.ylabel("Silhouette Score")
    plt.title("Hierarchical Clustering Comparison")
    plt.tight_layout()
    plt.savefig(
        RESULTS_DIR / "silhouette.png",
        dpi=150
    )
    plt.close()

    # Dendrogram using a smaller subset
    dendrogram_sample = X[:500]
    Z = linkage(dendrogram_sample, method="ward")

    plt.figure(figsize=(12, 6))
    dendrogram(
        Z,
        truncate_mode="lastp",
        p=20,
        show_leaf_counts=True
    )

    plt.title("Hierarchical Clustering Dendrogram")
    plt.xlabel("Merged Customer Groups")
    plt.ylabel("Ward Linkage Distance")
    plt.tight_layout()
    plt.savefig(
        RESULTS_DIR / "dendrogram.png",
        dpi=150
    )
    plt.close()

    print(f"\nSelected k: {best_k}")
    print("\nCluster sizes:")
    print(sample["CLUSTER"].value_counts().sort_index())


if __name__ == "__main__":
    main()
