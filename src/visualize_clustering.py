
from pathlib import Path

import pandas as pd
import matplotlib.pyplot as plt
from sklearn.decomposition import PCA

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "results" / "comparison"
DATA = ROOT / "data" / "processed" / "clustering_scaled.csv"

RESULTS.mkdir(parents=True, exist_ok=True)


def main():
    features = pd.read_csv(DATA)

    assignments = pd.read_csv(
        RESULTS / "cluster_assignments.csv"
    )

    # Match customers, keeping identical row order
    df = assignments[["USER_ID"]].merge(
        features,
        on="USER_ID",
        validate="one_to_one"
    )

    feature_columns = [
        c for c in features.columns if c != "USER_ID"
    ]

    X = df[feature_columns].to_numpy()

    pca = PCA(n_components=2)
    coordinates = pca.fit_transform(X)

    algorithms = [
        "K-Means",
        "Hierarchical",
        "DBSCAN",
        "GMM"
    ]

    fig, axes = plt.subplots(2, 2, figsize=(13, 10))

    for ax, algorithm in zip(axes.flat, algorithms):
        labels = assignments[algorithm].to_numpy()

        scatter = ax.scatter(
            coordinates[:, 0],
            coordinates[:, 1],
            c=labels,
            cmap="viridis",
            s=8,
            alpha=0.65
        )

        ax.set_title(algorithm)
        ax.set_xlabel("Principal Component 1")
        ax.set_ylabel("Principal Component 2")

        fig.colorbar(scatter, ax=ax, label="Cluster")

    fig.suptitle(
        "Instacart Customer Clustering Comparison",
        fontsize=16
    )

    plt.tight_layout()
    plt.savefig(
        RESULTS / "four_algorithms_pca.png",
        dpi=200
    )
    plt.close()

    print("Visualization saved successfully!")
    print(
        "PCA explained variance:",
        pca.explained_variance_ratio_.round(4)
    )


if __name__ == "__main__":
    main()
