
from pathlib import Path

import numpy as np
import pandas as pd

from sklearn.cluster import KMeans
from sklearn.metrics import adjusted_rand_score

ROOT = Path(__file__).resolve().parent.parent
DATA_PATH = ROOT / "data" / "processed" / "clustering_scaled.csv"
RESULTS_DIR = ROOT / "results" / "comparison"

RESULTS_DIR.mkdir(parents=True, exist_ok=True)

df = pd.read_csv(DATA_PATH)

sample = (
    df.sample(n=3000, random_state=42)
    .sort_values("USER_ID")
    .reset_index(drop=True)
)

X = sample.drop(columns=["USER_ID"]).to_numpy()

seeds = [0, 7, 21, 42, 99]

reference = KMeans(
    n_clusters=2,
    random_state=42,
    n_init=10
).fit_predict(X)

results = []

for seed in seeds:
    labels = KMeans(
        n_clusters=2,
        random_state=seed,
        n_init=10
    ).fit_predict(X)

    ari = adjusted_rand_score(reference, labels)

    results.append({
        "seed": seed,
        "adjusted_rand_index": ari
    })

comparison = pd.DataFrame(results)

comparison.to_csv(
    RESULTS_DIR / "kmeans_stability.csv",
    index=False
)

print("\nK-Means Stability Results:\n")
print(comparison.to_string(index=False))
print(
    "\nAverage ARI:",
    comparison["adjusted_rand_index"].mean()
)
