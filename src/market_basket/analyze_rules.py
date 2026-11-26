
from pathlib import Path

import pandas as pd
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "results" / "market_basket"
RESULTS.mkdir(parents=True, exist_ok=True)

def main():
    apriori = pd.read_csv(RESULTS / "apriori_rules.csv")
    fpgrowth = pd.read_csv(RESULTS / "fpgrowth_rules.csv")

    print("Apriori rules:", len(apriori))
    print("FP-Growth rules:", len(fpgrowth))

    # Verify rule identities and metric values
    keys = ["ANTECEDENTS", "CONSEQUENTS"]
    metrics = ["support", "confidence", "lift"]

    a = apriori.set_index(keys)[metrics].sort_index()
    f = fpgrowth.set_index(keys)[metrics].sort_index()

    if not a.index.is_unique or not f.index.is_unique:
        raise ValueError("Duplicate product-name rules found")

    if not a.index.equals(f.index):
        raise ValueError("Algorithm rule sets differ")

    if not a.round(10).equals(f.round(10)):
        raise ValueError("Association rule metrics differ")

    print("Both algorithms generated matching rules.")

    # Focus on actionable association rules
    strong = apriori[
        (apriori["support"] >= 0.005)
        & (apriori["confidence"] >= 0.20)
        & (apriori["lift"] > 1.0)
    ].copy()

    strong = strong.sort_values(
        ["lift", "confidence", "support"],
        ascending=False
    )

    print("\nSTRONG PRODUCT ASSOCIATIONS")
    print("Rules meeting stricter criteria:", len(strong))

    if strong.empty:
        print("No rules meet the stricter thresholds.")
        print("Review the original Apriori rules CSV.")
        return

    columns = [
        "ANTECEDENTS", "CONSEQUENTS",
        "support", "confidence", "lift"
    ]

    print(
        strong[columns].head(15).to_string(index=False)
    )

    strong[columns].to_csv(
        RESULTS / "strong_association_rules.csv",
        index=False
    )

    # Support vs confidence, with lift represented by color
    plt.figure(figsize=(9, 6))
    scatter = plt.scatter(
        strong["support"],
        strong["confidence"],
        c=strong["lift"],
        cmap="viridis",
        s=55,
        alpha=0.75
    )
    plt.colorbar(scatter, label="Lift")
    plt.xlabel("Support")
    plt.ylabel("Confidence")
    plt.title("Instacart Product Association Rules")
    plt.tight_layout()
    plt.savefig(
        RESULTS / "association_scatter.png",
        dpi=180
    )
    plt.close()

    # Show the strongest 10 rules
    top = strong.head(10).iloc[::-1].copy()

    labels = [
        f"{a[:28]} -> {b[:28]}"
        for a, b in zip(
            top["ANTECEDENTS"],
            top["CONSEQUENTS"]
        )
    ]

    plt.figure(figsize=(12, 7))
    plt.barh(labels, top["lift"])
    plt.xlabel("Lift")
    plt.title("Top 10 Product Association Rules")
    plt.tight_layout()
    plt.savefig(
        RESULTS / "top_10_rules.png",
        dpi=180
    )
    plt.close()

    print("\nAnalysis completed successfully.")
    print("Visualizations and CSV saved to:", RESULTS)


if __name__ == "__main__":
    main()
