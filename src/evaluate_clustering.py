
from pathlib import Path

import numpy as np
import pandas as pd

from sklearn.cluster import KMeans, AgglomerativeClustering, DBSCAN
from sklearn.mixture import GaussianMixture
from sklearn.metrics import (
    silhouette_score,
    davies_bouldin_score,
    calinski_harabasz_score,
)

ROOT = Path(__file__).resolve().parent.parent
DATA_PATH = ROOT / "data" / "processed" / "clustering_scaled.csv"
RESULTS = ROOT / "results" / "comparison"
RESULTS.mkdir(parents=True, exist_ok=True)

SEED = 42


def evaluate(name, X, labels):
    labels = np.asarray(labels)
    mask = labels != -1
    used = X[mask]
    valid_labels = labels[mask]

    n_clusters = len(np.unique(valid_labels))
    noise_pct = 100 * (~mask).mean()

    result = {
        "Algorithm": name,
        "Clusters": n_clusters,
        "Noise_Percent": round(noise_pct, 2),
        "Silhouette": np.nan,
        "Davies_Bouldin": np.nan,
        "Calinski_Harabasz": np.nan,
    }

    if 2 <= n_clusters < len(used):
        result["Silhouette"] = silhouette_score(
            used, valid_labels
        )
        result["Davies_Bouldin"] = davies_bouldin_score(
            used, valid_labels
        )
        result["Calinski_Harabasz"] = (
            calinski_harabasz_score(
                used, valid_labels
            )
        )

    return result


def main():
    df = pd.read_csv(DATA_PATH)

    sample = (
        df.sample(n=3000, random_state=SEED)
        .sort_values("USER_ID")
        .reset_index(drop=True)
    )

    X = sample.drop(columns=["USER_ID"]).to_numpy()

    models = {
        "K-Means": KMeans(
            n_clusters=2,
            random_state=SEED,
            n_init=10,
        ),
        "Hierarchical": AgglomerativeClustering(
            n_clusters=2,
            linkage="ward",
        ),
        "DBSCAN": DBSCAN(
            eps=0.8,
            min_samples=10,
        ),
        "GMM": GaussianMixture(
            n_components=3,
            covariance_type="full",
            reg_covar=1e-5,
            random_state=SEED,
            n_init=3,
            max_iter=300,
        ),
    }

    results = []
    assignments = sample[["USER_ID"]].copy()

    for name, model in models.items():
        labels = model.fit_predict(X)

        results.append(evaluate(name, X, labels))
        assignments[name] = labels

        print(f"\n{name}")
        print(
            pd.Series(labels)
            .value_counts()
            .sort_index()
            .to_string()
        )

    comparison = pd.DataFrame(results)

    comparison.to_csv(
        RESULTS / "clustering_comparison.csv",
        index=False,
    )

    assignments.to_csv(
        RESULTS / "cluster_assignments.csv",
        index=False,
    )

    print("\nFINAL COMPARISON:\n")
    print(
        comparison.round(4).to_string(index=False)
    )

    print("\nResults saved in:", RESULTS)


if __name__ == "__main__":
    main()
