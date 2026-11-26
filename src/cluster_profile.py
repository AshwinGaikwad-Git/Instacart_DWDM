
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent

original = pd.read_csv(
    ROOT / "data" / "customer_clustering_10k.csv"
)

clustered = pd.read_csv(
    ROOT / "results" / "kmeans" / "customer_clusters.csv",
    usecols=["USER_ID", "CLUSTER"]
)

# Validate customer identifiers before merging
assert original["USER_ID"].is_unique
assert clustered["USER_ID"].is_unique

df = original.merge(
    clustered,
    on="USER_ID",
    how="inner",
    validate="one_to_one"
)

assert len(df) == len(original), "Missing cluster assignments"

profile = df.groupby("CLUSTER").agg(
    CUSTOMERS=("USER_ID", "count"),
    AVG_ORDERS=("TOTAL_ORDERS", "mean"),
    AVG_ITEMS=("TOTAL_ITEMS", "mean"),
    AVG_UNIQUE_PRODUCTS=("UNIQUE_PRODUCTS", "mean"),
    AVG_REORDER_RATIO=("REORDER_RATIO", "mean"),
    AVG_BASKET_SIZE=("AVG_BASKET_SIZE", "mean"),
    AVG_DAYS_BETWEEN_ORDERS=(
        "AVG_DAYS_BETWEEN_ORDERS", "mean"
    )
).round(3)

print("\nK-Means Cluster Profiles:\n")
print(profile.to_string())

output = ROOT / "results" / "kmeans" / "cluster_profile.csv"
profile.to_csv(output)

print(f"\nSaved: {output}")
