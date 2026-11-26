
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from sklearn.cluster import DBSCAN
from sklearn.metrics import silhouette_score

ROOT = Path(__file__).resolve().parent.parent
DATA_PATH = ROOT / "data" / "processed" / "clustering_scaled.csv"
RESULTS_DIR = ROOT / "results" / "dbscan"

RESULTS_DIR.mkdir(parents=True, exist_ok=True)

RANDOM_STATE = 42
SAMPLE_SIZE = 3000


def main():
    df = pd.read_csv(DATA_PATH)

    # Same customer subset as Hierarchical Clustering
    sample = df.sample(
        n=min(SAMPLE_SIZE, len(df)),
        random_state=RANDOM_STATE
    ).sort_values("USER_ID").reset_index(drop=True)

    X = sample.drop(columns=["USER_ID"]).to_numpy()

    results = []
    candidates = []

    eps_values = [0.5, 0.8, 1.0, 1.2, 1.5, 1.8, 2.0, 2.5]
    min_samples_values = [10, 20, 30]

    for eps in eps_values:
        for min_samples in min_samples_values:
            model = DBSCAN(
                eps=eps,
                min_samples=min_samples
            )

            labels = model.fit_predict(X)

            non_noise = labels != -1
            n_clusters = len(set(labels) - {-1})
            noise_ratio = np.mean(~non_noise)

            score = np.nan

            # Silhouette requires at least two clusters
            # with fewer clusters than observations.
            valid_labels = labels[non_noise]

            if (
                n_clusters >= 2
                and n_clusters < non_noise.sum()
            ):
                score = silhouette_score(
                    X[non_noise],
                    valid_labels,
                    sample_size=min(1000, non_noise.sum()),
                    random_state=RANDOM_STATE
                )

            results.append({
                "eps": eps,
                "min_samples": min_samples,
                "n_clusters": n_clusters,
                "noise_ratio": noise_ratio,
                "silhouette_score": score
            })

            print(
                f"eps={eps:.1f} | "
                f"min_samples={min_samples} | "
                f"clusters={n_clusters} | "
                f"noise={noise_ratio:.2%} | "
                f"silhouette={score:.4f}"
            )

            if np.isfinite(score):
                candidates.append({
                    "eps": eps,
                    "min_samples": min_samples,
                    "score": score,
                    "noise_ratio": noise_ratio
                })

    results_df = pd.DataFrame(results)
    results_df.to_csv(
        RESULTS_DIR / "dbscan_comparison.csv",
        index=False
    )

    # Use a practical constraint:
    # avoid selecting a model that marks
    # almost everyone as noise.
    eligible = [
        item for item in candidates
        if item["noise_ratio"] <= 0.30
    ]

    if not eligible:
        print(
            "\nNo suitable DBSCAN configuration "
            "found with <=30% noise."
        )
        print(
            "Inspect dbscan_comparison.csv "
            "before expanding the parameter search."
        )
        return

    best = max(
        eligible,
        key=lambda item: item["score"]
    )

    best_model = DBSCAN(
        eps=best["eps"],
        min_samples=best["min_samples"]
    )

    sample["CLUSTER"] = best_model.fit_predict(X)

    sample.to_csv(
        RESULTS_DIR / "customer_clusters.csv",
        index=False
    )

    print("\nSelected parameters:")
    print(f"eps: {best['eps']}")
    print(f"min_samples: {best['min_samples']}")
    print(f"Silhouette: {best['score']:.4f}")
    print(f"Noise ratio: {best['noise_ratio']:.2%}")

    print("\nCluster sizes:")
    print(sample["CLUSTER"].value_counts().sort_index())

    # Plot parameter comparison
    plt.figure(figsize=(9, 5))

    for min_s in min_samples_values:
        subset = results_df[
            results_df["min_samples"] == min_s
        ]

        plt.plot(
            subset["eps"],
            subset["silhouette_score"],
            marker="o",
            label=f"min_samples={min_s}"
        )

    plt.xlabel("eps")
    plt.ylabel("Silhouette Score")
    plt.title("DBSCAN Parameter Comparison")
    plt.legend()
    plt.tight_layout()

    plt.savefig(
        RESULTS_DIR / "dbscan_silhouette.png",
        dpi=150
    )
    plt.close()


if __name__ == "__main__":
    main()
